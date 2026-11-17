"""Unit and Integration tests for Phase 7: Backend FastAPI Server & MQTT Ingestion."""

import io
from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.app import app
from backend.database import Base, engine, SessionLocal
from backend import crud


@pytest.fixture(autouse=True)
def setup_test_db():
    """Ensure database tables and seeded batches exist before each test."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # Clear transient data between tests to ensure clean state
        db.query(crud.models.NotificationLog).delete()
        db.query(crud.models.Prediction).delete()
        db.query(crud.models.VisionAssessment).delete()
        db.query(crud.models.WeightReading).delete()
        db.query(crud.models.AmbientTelemetry).delete()
        db.commit()

        # Ensure B1, B2, B3 exist
        crud.create_batch(db, "B1", "Robusta Batch", 1050.0, "simulated")
        crud.create_batch(db, "B2", "Cavendish Batch", 1200.0, "simulated")
        crud.create_batch(db, "B3", "Grand Naine", 950.0, "simulated")
    finally:
        db.close()
    yield


@pytest.fixture
def client():
    """FastAPI TestClient fixture."""
    with TestClient(app) as test_client:
        yield test_client


def test_api_status(client):
    """Test system status endpoint."""
    response = client.get("/api/status")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"
    assert data["active_batches_count"] >= 3
    assert "simulation" in data


def test_list_and_create_batches(client):
    """Test listing batches and creating a new batch."""
    # List initial batches
    res = client.get("/api/batches")
    assert res.status_code == 200
    batches = res.json()
    assert len(batches) >= 3
    batch_ids = [b["id"] for b in batches]
    assert "B1" in batch_ids
    assert "B2" in batch_ids
    assert "B3" in batch_ids

    # Create new batch B4
    new_batch = {
        "id": "B4",
        "name": "Red Dacca Cluster",
        "initial_weight_g": 1100.0,
        "source_type": "simulated",
        "status": "active",
    }
    post_res = client.post("/api/batches", json=new_batch)
    assert post_res.status_code == 200
    assert post_res.json()["message"] == "Batch saved"

    # Verify B4 is listed
    res2 = client.get("/api/batches")
    batches2 = res2.json()
    assert any(b["id"] == "B4" for b in batches2)


def test_telemetry_ingestion_and_history(client):
    """Test ambient telemetry ingestion and retrieval."""
    now_iso = datetime.now(timezone.utc).isoformat()
    telemetry_payload = {
        "ts": now_iso,
        "temp_c": 29.5,
        "rh_pct": 74.0,
        "gas_res_ohm": 38000.0,
        "co2_ppm": 520.0,
        "source": "simulated",
    }
    post_res = client.post("/api/telemetry", json=telemetry_payload)
    assert post_res.status_code == 200

    # Retrieve latest
    get_res = client.get("/api/telemetry/latest")
    assert get_res.status_code == 200
    latest = get_res.json()
    assert latest["temp_c"] == 29.5
    assert latest["rh_pct"] == 74.0

    # Retrieve history
    hist_res = client.get("/api/telemetry/history?hours=1.0")
    assert hist_res.status_code == 200
    assert len(hist_res.json()) >= 1


def test_weight_ingestion(client):
    """Test load cell weight ingestion."""
    now_iso = datetime.now(timezone.utc).isoformat()
    weight_payload = {
        "batch_id": "B1",
        "ts": now_iso,
        "weight_g": 1020.0,
    }
    post_res = client.post("/api/weight", json=weight_payload)
    assert post_res.status_code == 200

    # Check that batch list shows updated weight and weight loss percentage
    batch_res = client.get("/api/batches")
    b1 = next(b for b in batch_res.json() if b["id"] == "B1")
    assert b1["current_weight_g"] == 1020.0
    assert b1["weight_loss_pct"] > 0.0


def test_image_upload_endpoint(client):
    """Test multipart image upload endpoint."""
    # Generate a small test JPEG in memory
    img_byte_arr = io.BytesIO()
    img = Image.new("RGB", (100, 100), color=(255, 230, 0))
    img.save(img_byte_arr, format="JPEG")
    img_byte_arr.seek(0)

    files = {"image": ("test_banana.jpg", img_byte_arr, "image/jpeg")}
    response = client.post("/upload/B2", files=files)

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["batch_id"] == "B2"
    assert "predicted_rsl_days" in data
    assert "ripeness_stage" in data


def test_notification_endpoints(client):
    """Test triggering a test alert and querying notifications."""
    post_res = client.post("/api/notifications/test?batch_id=B2")
    assert post_res.status_code == 200
    data = post_res.json()
    assert "[URGENT ACTION]" in data["subject"]
    assert data["urgency_level"] == "CRITICAL"

    # Query list
    get_res = client.get("/api/notifications")
    assert get_res.status_code == 200
    logs = get_res.json()
    assert len(logs) >= 1
    assert any("[URGENT ACTION]" in log["subject"] for log in logs)


def test_simulation_controls_and_step(client):
    """Test adjusting digital twin sliders and stepping the simulation."""
    # Adjust sliders
    ctrl_res = client.post("/api/simulation/control?temp_offset_c=5.0&rh_offset_pct=-8.0&time_multiplier=120.0")
    assert ctrl_res.status_code == 200
    ctrl_data = ctrl_res.json()
    assert ctrl_data["temp_offset_c"] == 5.0
    assert ctrl_data["time_multiplier"] == 120.0

    # Step simulation
    step_res = client.post("/api/simulation/step")
    assert step_res.status_code == 200
    step_data = step_res.json()
    assert step_data["status"] == "success"
    assert "telemetry" in step_data
    assert "batches" in step_data

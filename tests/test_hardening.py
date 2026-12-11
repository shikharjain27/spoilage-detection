"""Phase 1 tests: schema bounds, server-side provenance, recorded protection, and MQTT rejection."""

import io
import json
from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import ValidationError

from backend.app import app, mqtt_worker
from backend.config import settings
from backend.database import Base, engine, SessionLocal
from backend import crud, schemas


@pytest.fixture(autouse=True)
def setup_clean_db():
    Base.metadata.create_all(bind=engine)
    mqtt_worker.reset_rejected_readings()
    db = SessionLocal()
    try:
        db.query(crud.models.NotificationLog).delete()
        db.query(crud.models.Prediction).delete()
        db.query(crud.models.VisionAssessment).delete()
        db.query(crud.models.WeightReading).delete()
        db.query(crud.models.AmbientTelemetry).delete()
        db.commit()
        crud.create_batch(db, "B1", "Robusta Batch", 1050.0, "simulated")
        crud.create_batch(db, "B2", "Cavendish Batch", 1200.0, "simulated")
        crud.create_batch(db, "B3", "Grand Naine", 950.0, "simulated")
    finally:
        db.close()
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_schema_physical_bounds_and_hx711_tare_clamp(client):
    now_iso = datetime.now(timezone.utc).isoformat()

    # Out-of-bounds temperature, pressure, gas -> HTTP 422
    for bad_payload in [
        {"ts": now_iso, "temp_c": -15.0, "pressure_hpa": 1013.0, "gas_res_ohm": 40000.0},
        {"ts": now_iso, "temp_c": 75.0, "pressure_hpa": 1013.0, "gas_res_ohm": 40000.0},
        {"ts": now_iso, "temp_c": 25.0, "pressure_hpa": 1200.0, "gas_res_ohm": 40000.0},
        {"ts": now_iso, "temp_c": 25.0, "pressure_hpa": 200.0, "gas_res_ohm": 40000.0},
        {"ts": now_iso, "temp_c": 25.0, "pressure_hpa": 1013.0, "gas_res_ohm": 0.0},
    ]:
        res = client.post("/api/telemetry", json=bad_payload)
        assert res.status_code == 422

    # HX711 tare noise in [-20.0, 0.0) clamps to 0.0
    bw_noise = schemas.BatchWeight(batch_id="B1", ts=datetime.now(timezone.utc), weight_g=-12.5)
    assert bw_noise.weight_g == 0.0

    # Below -20.0 is rejected with 422
    res_bad_w = client.post("/api/weight", json={"batch_id": "B1", "ts": now_iso, "weight_g": -25.0})
    assert res_bad_w.status_code == 422


def test_server_side_provenance_enforcement(client):
    now_iso = datetime.now(timezone.utc).isoformat()

    # Client spoofs source="simulated" on /api/telemetry -> server enforces "live"
    res1 = client.post("/api/telemetry", json={
        "ts": now_iso, "temp_c": 24.0, "pressure_hpa": 1013.2, "gas_res_ohm": 41000.0, "source": "simulated",
    })
    assert res1.status_code == 200
    assert res1.json()["source"] == "live"
    assert client.get("/api/telemetry/latest").json()["source"] == "live"

    # Client spoofs source="live" on /api/telemetry/simulated -> server enforces "simulated"
    res2 = client.post("/api/telemetry/simulated", json={
        "ts": now_iso, "temp_c": 26.0, "pressure_hpa": 1012.8, "gas_res_ohm": 39000.0, "source": "live",
    })
    assert res2.status_code == 200
    assert res2.json()["source"] == "simulated"
    assert client.get("/api/telemetry/latest").json()["source"] == "simulated"


def test_recorded_data_immutability_against_device_routes(client):
    db = SessionLocal()
    try:
        crud.create_batch(db, "B_REC", "Recorded Reference", 1000.0, "recorded")
    finally:
        db.close()

    # Attempt to relabel via POST /api/batches
    res_batch = client.post("/api/batches", json={
        "id": "B_REC", "name": "Hijacked", "initial_weight_g": 1000.0, "source_type": "live",
    })
    assert res_batch.status_code == 409

    # Attempt to overwrite via /api/weight
    res_weight = client.post("/api/weight", json={
        "batch_id": "B_REC", "ts": datetime.now(timezone.utc).isoformat(), "weight_g": 990.0,
    })
    assert res_weight.status_code == 409

    # Attempt to overwrite via /upload/{batch_id}
    buf = io.BytesIO()
    Image.new("RGB", (50, 50), color=(255, 220, 0)).save(buf, format="JPEG")
    buf.seek(0)
    res_upload = client.post("/upload/B_REC", files={"image": ("img.jpg", buf, "image/jpeg")})
    assert res_upload.status_code == 409

    # Verify batch remained recorded
    db = SessionLocal()
    try:
        b = crud.get_batch(db, "B_REC")
        assert b is not None
        assert b.source_type == "recorded"
        db.delete(b)
        db.commit()
    finally:
        db.close()


def test_optional_device_token_auth_flag(client, monkeypatch):
    now_iso = datetime.now(timezone.utc).isoformat()
    payload = {"ts": now_iso, "temp_c": 23.0, "pressure_hpa": 1013.5, "gas_res_ohm": 42000.0}

    # Off by default
    assert settings.ENABLE_DEVICE_TOKEN_AUTH is False
    assert client.post("/api/telemetry/physical", json=payload).status_code == 200

    # Enabled: rejects missing/invalid token, accepts valid token
    monkeypatch.setattr(settings, "ENABLE_DEVICE_TOKEN_AUTH", True)
    assert client.post("/api/telemetry/physical", json=payload).status_code == 401
    assert client.post(
        "/api/telemetry/physical", json=payload, headers={"X-Device-Token": "wrong"}
    ).status_code == 401
    assert client.post(
        "/api/telemetry/physical", json=payload, headers={"X-Device-Token": settings.DEVICE_TOKEN_SECRET}
    ).status_code == 200


def test_mqtt_invalid_message_rejection_counter_and_meta(client):
    assert client.get("/api/meta").json()["rejected_readings"] == 0

    # Malformed UTF-8, bad JSON, out-of-bounds telemetry, extreme negative weight
    assert mqtt_worker.ingest_raw_mqtt_message("spoilage/ambient/telemetry", b"\xff\xfe") is False
    assert mqtt_worker.ingest_raw_mqtt_message("spoilage/ambient/telemetry", b"{bad json") is False
    assert mqtt_worker.ingest_raw_mqtt_message(
        "spoilage/ambient/telemetry",
        json.dumps({"ts": datetime.now(timezone.utc).isoformat(), "temp_c": 99.0, "pressure_hpa": 1013.0, "gas_res_ohm": 40000.0}),
    ) is False
    assert mqtt_worker.ingest_raw_mqtt_message(
        "spoilage/B1/weight",
        json.dumps({"batch_id": "B1", "ts": datetime.now(timezone.utc).isoformat(), "weight_g": -50.0}),
    ) is False

    # Valid message still processes cleanly afterwards
    assert mqtt_worker.ingest_raw_mqtt_message(
        "spoilage/ambient/telemetry",
        json.dumps({"ts": datetime.now(timezone.utc).isoformat(), "temp_c": 25.0, "pressure_hpa": 1013.0, "gas_res_ohm": 42000.0}),
    ) is True

    meta = client.get("/api/meta").json()
    assert meta["rejected_readings"] == 4

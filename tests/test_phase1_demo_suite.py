"""Phase 1 Integration & Isolation Tests for Demonstration Suite (Section A & B)."""

import base64
import io
import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend import crud, models
from backend.app import app
from backend.database import Base, get_db
from backend.demo_hw_store import hardware_session_store
from backend.sim_database import SimBase, get_sim_db
from simulator.run_package import (
    DEFAULT_RUN_ID,
    RUNS_DIR,
    generate_default_run_package,
    load_run_manifest,
)
from tools.serial_bridge import parse_serial_line


@pytest.fixture
def isolated_clients(tmp_path):
    """Provide a FastAPI TestClient wired to isolated temp Core DB and temp Sim DB."""
    core_db_url = f"sqlite:///{tmp_path / 'core_test.db'}"
    sim_db_url = f"sqlite:///{tmp_path / 'sim_test.db'}"

    core_engine = create_engine(core_db_url, connect_args={"check_same_thread": False})
    sim_engine_tmp = create_engine(sim_db_url, connect_args={"check_same_thread": False})

    Base.metadata.create_all(bind=core_engine)
    SimBase.metadata.create_all(bind=sim_engine_tmp)

    CoreSession = sessionmaker(autocommit=False, autoflush=False, bind=core_engine)
    SimSession = sessionmaker(autocommit=False, autoflush=False, bind=sim_engine_tmp)

    def override_core_db():
        db = CoreSession()
        try:
            yield db
        finally:
            db.close()

    def override_sim_db():
        db = SimSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_core_db
    app.dependency_overrides[get_sim_db] = override_sim_db
    hardware_session_store.reset()

    with patch("backend.routes_demo_sim.init_sim_db", lambda: SimBase.metadata.create_all(bind=sim_engine_tmp)):
        with TestClient(app) as client:
            yield client, CoreSession, SimSession

    app.dependency_overrides.clear()
    hardware_session_store.reset()


def test_core_db_starts_empty_without_auto_seeding(tmp_path):
    """Verify Core Product startup does NOT auto-seed B1-B3 simulated batches."""
    core_engine = create_engine(f"sqlite:///{tmp_path / 'empty_core.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=core_engine)
    CoreSession = sessionmaker(autocommit=False, autoflush=False, bind=core_engine)

    with patch("backend.app.init_db", lambda: Base.metadata.create_all(bind=core_engine)):
        with TestClient(app):
            db = CoreSession()
            try:
                assert crud.get_all_batches(db) == []
                assert crud.get_latest_ambient(db) is None
            finally:
                db.close()


def test_section_a_in_memory_and_zero_core_db_writes(isolated_clients):
    """Section A evaluates single-batch telemetry + photo in memory without touching Core DB."""
    client, CoreSession, _ = isolated_clients

    # 1. Send telemetry via Section A endpoint
    res_tel = client.post(
        "/api/demo/hardware/telemetry",
        json={
            "temp_c": 29.0,
            "pressure_hpa": 1012.8,
            "gas_res_ohm": 36000.0,
            "weight_g": -5.0,  # HX711 tare noise -> clamps to 0.0
            "source_mode": "usb_serial",
        },
    )
    assert res_tel.status_code == 200
    snap1 = res_tel.json()
    assert snap1["latest_reading"]["weight_g"] == 0.0
    assert snap1["readings_count"] == 1
    assert snap1["latest_prediction"]["assessment_completeness"] == "INCOMPLETE_VISION_PENDING"
    assert snap1["environment_only"]["temperature_factor"] is not None
    assert snap1["environment_only"]["total_decay_multiplier"] >= 1.0
    assert snap1["latest_vision"] is None

    # 2. Upload a yellow banana test photo
    buf = io.BytesIO()
    Image.new("RGB", (120, 120), color=(245, 210, 45)).save(buf, format="JPEG")
    buf.seek(0)
    res_img = client.post(
        "/api/demo/hardware/image?source_mode=virtual_ui",
        files={"image": ("banana.jpg", buf, "image/jpeg")},
    )
    assert res_img.status_code == 200
    snap2 = res_img.json()
    assert snap2["has_image"] is True
    assert snap2["latest_vision"]["ripeness_stage"] >= 1.0
    assert snap2["latest_vision"]["vision_only_rsl_days"] is not None
    assert isinstance(snap2["latest_vision"]["color_breakdown"], dict)
    assert snap2["environment_only"]["total_decay_multiplier"] == snap1["environment_only"]["total_decay_multiplier"]
    assert snap2["latest_prediction"]["assessment_completeness"] == "COMPLETE"
    assert snap2["latest_prediction"]["predicted_rsl_days"] is not None

    # Image file endpoint serves cleanly
    assert client.get("/api/demo/hardware/image/latest").status_code == 200

    # 3. Verify Core DB has ZERO rows
    db = CoreSession()
    try:
        assert crud.get_all_batches(db) == []
        assert crud.get_latest_ambient(db) is None
        assert db.query(models.VisionAssessment).count() == 0
        assert db.query(models.Prediction).count() == 0
    finally:
        db.close()

    # 4. Reset clears in-memory session
    res_reset = client.post("/api/demo/hardware/reset")
    assert res_reset.status_code == 200
    assert res_reset.json()["readings_count"] == 0
    assert res_reset.json()["has_image"] is False


def test_serial_bridge_packet_parsing():
    """Verify USB Serial JSON line parsing for telemetry, base64 images, and boot logs."""
    # Non-JSON ESP32 boot line ignored
    assert parse_serial_line("[NODE] Booting Smart Post-Harvest Node...") == (None, None)

    pkt_type, tel = parse_serial_line(
        '{"type":"telemetry","temp_c":27.5,"pressure_hpa":1013.2,"gas_res_ohm":42000,"weight_g":1050.5}'
    )
    assert pkt_type == "telemetry"
    assert tel["pressure_hpa"] == 1013.2
    assert tel["weight_g"] == 1050.5
    assert tel["source_mode"] == "usb_serial"

    b64 = base64.b64encode(b"\xff\xd8\xff\xe0TESTJPEG").decode("ascii")
    pkt_type2, img = parse_serial_line(
        json.dumps({"type": "image", "encoding": "base64", "format": "jpeg", "data": b64})
    )
    assert pkt_type2 == "image"
    assert img["bytes"].startswith(b"\xff\xd8")


def test_section_b_raw_package_replay_isolation_and_alerts(isolated_clients):
    """Section B replays raw checkpoints through live pipeline, isolates from Core DB, and caps live SMTP."""
    client, CoreSession, SimSession = isolated_clients

    generate_default_run_package(DEFAULT_RUN_ID, days=5, step_hours=3)
    manifest = load_run_manifest(DEFAULT_RUN_ID)
    cp0 = manifest["checkpoints"][0]
    assert "predicted_rsl_days" not in cp0["batches"]["B1"]
    assert "image_file" in cp0["batches"]["B1"]

    # Initialize & read state (Tick 0)
    res_state = client.get("/api/demo/sim/state")
    assert res_state.status_code == 200
    s0 = res_state.json()
    assert s0["initialized"] is True
    assert s0["run_state"]["current_tick_idx"] == 0
    assert s0["run_state"]["total_ticks"] == 40
    assert len(s0["batches"]) == 2
    assert s0["batches"][0]["photo_url"].startswith("/api/demo/sim/runs/")

    # Serve actual synchronized photo
    photo_res = client.get(s0["batches"][0]["photo_url"])
    assert photo_res.status_code == 200
    assert "image/jpeg" in photo_res.headers["content-type"]

    # Scrub forward to tick 25 (around day 3.1) -> triggers simulated-clock alerts
    res_scrub = client.post("/api/demo/sim/scrub", json={"tick_idx": 25})
    assert res_scrub.status_code == 200
    s25 = res_scrub.json()
    assert s25["run_state"]["current_tick_idx"] == 25
    assert len(s25["alerts"]) >= 1
    assert s25["alerts"][0]["delivery_status"] == "PREVIEW_INBOX"
    assert "<html>" in s25["alerts"][0]["html_body"].lower()

    # Core DB remains completely untouched!
    core_db = CoreSession()
    try:
        assert crud.get_all_batches(core_db) == []
        assert crud.get_latest_ambient(core_db) is None
        assert core_db.query(models.NotificationLog).count() == 0
    finally:
        core_db.close()

    # Reset rewinds cleanly
    res_reset = client.post("/api/demo/sim/reset")
    assert res_reset.status_code == 200
    assert res_reset.json()["run_state"]["current_tick_idx"] == 0
    assert all(a["tick_idx"] == 0 for a in res_reset.json()["alerts"])


def test_section_b_live_smtp_cap_enforced(isolated_clients, monkeypatch):
    """Verify optional live demo SMTP is strictly capped at 2 emails per simulation run."""
    client, _, _ = isolated_clients
    generate_default_run_package(DEFAULT_RUN_ID, days=5, step_hours=3)

    monkeypatch.setenv("SMTP_HOST", "smtp.example.local")
    monkeypatch.setenv("SMTP_USER", "bot@example.local")
    monkeypatch.setenv("SMTP_PASSWORD", "secret")

    sent_calls = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=5):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self):
            pass

        def login(self, user, pwd):
            pass

        def sendmail(self, frm, to, msg):
            sent_calls.append((frm, to))

    monkeypatch.setattr("simulator.run_package.smtplib.SMTP", FakeSMTP)

    client.get("/api/demo/sim/state")
    res_cfg = client.post(
        "/api/demo/sim/alert-settings",
        json={"live_smtp_enabled": True, "demo_recipient_email": "judge@example.local"},
    )
    assert res_cfg.status_code == 200

    # Scrub through all 40 ticks (0..39) -> multiple alerts trigger, at most 2 real SMTP dispatches
    res_end = client.post("/api/demo/sim/scrub", json={"tick_idx": 39})
    assert res_end.status_code == 200
    data = res_end.json()
    assert data["run_state"]["current_tick_idx"] == 39
    assert data["run_state"]["elapsed_days"] == 5.0
    assert len(data["alerts"]) >= 3
    assert data["run_state"]["live_smtp_sent_count"] == 2
    assert len(sent_calls) == 2
    statuses = [a["delivery_status"] for a in data["alerts"]]
    assert "LIVE_SMTP_SENT" in statuses
    assert "RATE_LIMITED_PREVIEW" in statuses

    # Verify monotonic stage/weight/VOC progression and Sell-First ordering (B1 spoiled ahead of B2)
    by_id = {b["batch_id"]: b for b in data["batches"]}
    assert data["batches"][0]["batch_id"] == "B1"
    assert by_id["B1"]["days_left"] < by_id["B2"]["days_left"]
    for b_id in ("B1", "B2"):
        losses = [pt["value"] for pt in by_id[b_id]["history"]["weight_loss"]]
        assert len(losses) == 40
        assert all(losses[i] <= losses[i + 1] for i in range(len(losses) - 1))
    stages_b1 = [p["stage"] for p in by_id["B1"]["history"]["photos"]]
    stages_b2 = [p["stage"] for p in by_id["B2"]["history"]["photos"]]
    assert all(stages_b1[i] <= stages_b1[i + 1] for i in range(len(stages_b1) - 1))
    assert all(stages_b2[i] <= stages_b2[i + 1] for i in range(len(stages_b2) - 1))
    assert data["ambient"]["air_quality"] == "High"


def test_firmware_usb_serial_mode_preserves_uart0():
    """Verify firmware supports TRANSPORT_USB_SERIAL without colliding with GPIO 1/3."""
    ini_text = Path("firmware/platformio.ini").read_text(encoding="utf-8")
    cpp_text = Path("firmware/src/main.cpp").read_text(encoding="utf-8")
    assert "[env:esp32cam_usb_serial]" in ini_text
    assert "-DTRANSPORT_USB_SERIAL" in ini_text
    assert "#ifdef TRANSPORT_USB_SERIAL" in cpp_text
    assert "mbedtls/base64.h" in cpp_text

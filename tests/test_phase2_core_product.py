"""Phase 2 Integration Tests: Multi-Vendor Auth, Tenant Isolation, Device Tokens & Hybrid Alerts."""

from datetime import datetime, timezone
import io
from PIL import Image
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend import notifier
from backend.app import app
from backend.database import Base, get_db


@pytest.fixture
def core_clients(tmp_path):
    """Create isolated Core SQLite DB and helper factory for independent vendor TestClients."""
    db_url = f"sqlite:///{tmp_path / 'core_p2.db'}"
    test_engine = create_engine(db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=test_engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestingSession
    app.dependency_overrides.clear()


def test_unauthenticated_core_v1_routes_rejected(core_clients):
    """Verify all /api/v1/* protected endpoints reject unauthenticated callers with 401."""
    with TestClient(app) as client:
        for method, path in [
            ("GET", "/api/v1/auth/me"),
            ("GET", "/api/v1/ranking"),
            ("GET", "/api/v1/ambient"),
            ("GET", "/api/v1/alerts"),
            ("GET", "/api/v1/settings/notifications"),
            ("POST", "/api/v1/batches"),
        ]:
            res = client.request(method, path)
            assert res.status_code == 401, f"{method} {path} should require auth"


def test_multi_vendor_isolation_and_device_token_rotation(core_clients):
    """Verify Vendor A and Vendor B are strictly isolated across batches, telemetry, alerts, and device tokens."""
    with TestClient(app) as client_a, TestClient(app) as client_b:
        # 1. Register Vendor A & Vendor B
        reg_a = client_a.post(
            "/api/v1/auth/register",
            json={"email": "a@market.com", "password": "secretA1", "business_name": "Alpha Bananas"},
        )
        assert reg_a.status_code == 200
        token_a = reg_a.json()["device_token"]
        assert token_a.startswith("sf_dev_")

        reg_b = client_b.post(
            "/api/v1/auth/register",
            json={"email": "b@market.com", "password": "secretB1", "business_name": "Beta Crates"},
        )
        assert reg_b.status_code == 200
        token_b = reg_b.json()["device_token"]

        # 2. Vendor A starts empty, creates a batch, and ingests via X-Device-Token
        assert client_a.get("/api/v1/ranking").json() == []
        res_b1 = client_a.post("/api/v1/batches", json={"name": "Alpha Crate 1", "initial_weight_g": 1100.0})
        assert res_b1.status_code == 200
        batch_a_id = res_b1.json()["batch"]["id"]

        # Vendor B cannot see or mark Vendor A's batch sold
        assert client_b.get("/api/v1/ranking").json() == []
        assert client_b.get(f"/api/v1/batches/{batch_a_id}").status_code == 404
        assert client_b.post(f"/api/v1/batches/{batch_a_id}/sold").status_code == 404
        assert client_b.delete(f"/api/v1/batches/{batch_a_id}").status_code == 404

        # 3. Hardware ingestion via Vendor A device token scopes strictly to Vendor A
        now_iso = datetime.now(timezone.utc).isoformat()
        ing_tel = client_a.post(
            "/api/v1/ingest/telemetry",
            headers={"X-Device-Token": token_a},
            json={"ts": now_iso, "temp_c": 29.0, "pressure_hpa": 1012.4, "gas_res_ohm": 38000.0},
        )
        assert ing_tel.status_code == 200
        assert client_a.get("/api/v1/ambient").json()["temp_c"] == 29.0
        assert client_b.get("/api/v1/ambient").json()["temp_c"] is None

        # 4. Device token rotation invalidates old token immediately
        rot = client_a.post("/api/v1/settings/device-token/rotate")
        assert rot.status_code == 200
        new_token_a = rot.json()["device_token"]
        assert new_token_a != token_a

        old_try = client_a.post(
            "/api/v1/ingest/telemetry",
            headers={"X-Device-Token": token_a},
            json={"ts": now_iso, "temp_c": 28.0, "pressure_hpa": 1013.0, "gas_res_ohm": 39000.0},
        )
        assert old_try.status_code == 401

        new_try = client_a.post(
            "/api/v1/ingest/telemetry",
            headers={"X-Device-Token": new_token_a},
            json={"ts": now_iso, "temp_c": 28.0, "pressure_hpa": 1013.0, "gas_res_ohm": 39000.0},
        )
        assert new_try.status_code == 200
        assert token_b != new_token_a


def test_configurable_hybrid_alerts_and_daily_digest(core_clients, monkeypatch):
    """Verify Option C customizable Hybrid rules (immediate threshold + idempotent daily digest)."""
    SessionLocal = core_clients
    sent_emails = []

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
            sent_emails.append((frm, to, msg))

    monkeypatch.setenv("SMTP_HOST", "smtp.example.local")
    monkeypatch.setenv("SMTP_USER", "alerts@sellfirst.local")
    monkeypatch.setenv("SMTP_PASSWORD", "secret")
    monkeypatch.setattr("backend.notifier.smtplib.SMTP", FakeSMTP)

    with TestClient(app) as client:
        reg = client.post(
            "/api/v1/auth/register",
            json={"email": "owner@fruit.com", "password": "password123", "business_name": "Fruit Co"},
        )
        dev_token = reg.json()["device_token"]

        # Verify Hybrid defaults
        rules = client.get("/api/v1/settings/notifications").json()
        assert rules["immediate_alerts_enabled"] is True
        assert rules["rsl_alert_threshold_days"] == 1.0
        assert rules["daily_digest_enabled"] is True

        # Customize rules: raise threshold to 3.0 days, set digest hour to 9 UTC
        upd = client.put(
            "/api/v1/settings/notifications",
            json={
                "recipient_email": "custom@fruit.com",
                "immediate_alerts_enabled": True,
                "rsl_alert_threshold_days": 3.0,
                "cooldown_hours": 12.0,
                "daily_digest_enabled": True,
                "daily_digest_hour_utc": 9,
            },
        )
        assert upd.status_code == 200
        assert upd.json()["recipient_email"] == "custom@fruit.com"

        # Upload hot telemetry + brown/overripe image -> triggers immediate alert to custom@fruit.com
        now_iso = datetime.now(timezone.utc).isoformat()
        client.post(
            "/api/v1/ingest/telemetry",
            headers={"X-Device-Token": dev_token},
            json={"ts": now_iso, "temp_c": 34.0, "pressure_hpa": 1011.8, "gas_res_ohm": 18000.0},
        )
        buf = io.BytesIO()
        Image.new("RGB", (100, 100), color=(115, 75, 50)).save(buf, format="JPEG")
        buf.seek(0)
        up_res = client.post(
            "/api/v1/ingest/upload/B1",
            headers={"X-Device-Token": dev_token},
            files={"image": ("overripe.jpg", buf, "image/jpeg")},
        )
        assert up_res.status_code == 200
        assert len(sent_emails) == 1
        assert sent_emails[0][1] == "custom@fruit.com"

        # Run daily digest at matching UTC hour (09:00) -> sends 1 digest, idempotent on second call
        db = SessionLocal()
        try:
            due_time = datetime(2026, 12, 2, 9, 15, tzinfo=timezone.utc)
            assert notifier.run_due_daily_digests(db, now_utc=due_time, force_mock=False) == 1
            assert notifier.run_due_daily_digests(db, now_utc=due_time, force_mock=False) == 0
        finally:
            db.close()

        assert len(sent_emails) == 2
        alerts = client.get("/api/v1/alerts").json()
        assert len(alerts) == 2
        assert any("Daily Digest" in a["message"] for a in alerts)

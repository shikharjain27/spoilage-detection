"""Phase 5 tests: RFC 4180 streaming CSV export, filters, large ranges, and dashboard surfacing."""

import csv
import io
import time
from datetime import datetime, timezone, timedelta
import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.database import Base, engine, SessionLocal
from backend import crud, models


@pytest.fixture(autouse=True)
def setup_clean_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        db.query(models.GasBaselineState).delete()
        db.query(models.NotificationLog).delete()
        db.query(models.Prediction).delete()
        db.query(models.VisionAssessment).delete()
        db.query(models.WeightReading).delete()
        db.query(models.AmbientTelemetry).delete()
        db.query(models.Batch).delete()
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


def test_csv_export_headers_columns_and_filters(client):
    t0 = datetime(2026, 11, 20, 10, 0, tzinfo=timezone.utc)
    t1 = t0 + timedelta(hours=2)
    t2 = t0 + timedelta(hours=4)

    db = SessionLocal()
    try:
        db.add_all([
            models.AmbientTelemetry(ts=t0, temp_c=22.0, pressure_hpa=1013.2, gas_res_ohm=45000.0, source="simulated"),
            models.AmbientTelemetry(ts=t1, temp_c=24.0, pressure_hpa=1012.8, gas_res_ohm=36000.0, source="live"),
            models.AmbientTelemetry(ts=t2, temp_c=26.0, pressure_hpa=1012.1, gas_res_ohm=30000.0, source="recorded"),
        ])
        db.add(models.WeightReading(batch_id="B1", ts=t0, weight_g=1045.0, weight_loss_pct=0.48))
        db.commit()
    finally:
        db.close()

    # Full export
    res_all = client.get("/api/telemetry/export/csv")
    assert res_all.status_code == 200
    assert "text/csv" in res_all.headers["content-type"]
    assert res_all.headers["x-content-type-options"] == "nosniff"
    rows = list(csv.DictReader(io.StringIO(res_all.text)))
    assert len(rows) == 3
    assert set(["timestamp", "source", "mode", "temp_c", "pressure_hpa", "gas_res_ohm", "gas_deviation_pct", "weight_B1_g"]).issubset(rows[0].keys())
    assert rows[0]["weight_B1_g"] == "1045.0"

    # Source filter
    res_sim = client.get("/api/telemetry/export/csv?source=simulated")
    rows_sim = list(csv.DictReader(io.StringIO(res_sim.text)))
    assert len(rows_sim) == 1
    assert rows_sim[0]["source"] == "simulated"
    assert rows_sim[0]["mode"] == "simulation"

    # Time range filter (?from=&to=)
    res_range = client.get(
        "/api/telemetry/export/csv",
        params={"from": t1.isoformat(), "to": t1.isoformat()},
    )
    rows_range = list(csv.DictReader(io.StringIO(res_range.text)))
    assert len(rows_range) == 1
    assert rows_range[0]["source"] == "live"

    # Invalid timestamp returns 400
    res_bad = client.get("/api/telemetry/export/csv?from=not-a-date")
    assert res_bad.status_code == 400


def test_csv_export_rfc4180_quoting_and_large_streaming(client):
    db = SessionLocal()
    try:
        # Batch ID with comma and quotes to exercise RFC 4180 header quoting
        crud.create_batch(db, 'B,"SPECIAL"', "Special Batch", 1000.0, "simulated")
        t0 = datetime(2026, 11, 1, 0, 0, tzinfo=timezone.utc)
        rows = [
            models.AmbientTelemetry(
                ts=t0 + timedelta(minutes=i),
                temp_c=23.0 + (i % 5) * 0.2,
                pressure_hpa=1013.0,
                gas_res_ohm=45000.0 - i * 10.0,
                source="simulated",
            )
            for i in range(1500)
        ]
        db.bulk_save_objects(rows)
        db.commit()
    finally:
        db.close()

    t_start = time.perf_counter()
    res = client.get("/api/telemetry/export/csv?source=simulated")
    elapsed = time.perf_counter() - t_start

    assert res.status_code == 200
    assert elapsed < 5.0
    parsed = list(csv.DictReader(io.StringIO(res.text)))
    assert len(parsed) == 1500
    assert 'weight_B,"SPECIAL"_g' in parsed[0]


def test_dashboard_surfacing_keys_and_assets(client):
    meta = client.get("/api/meta").json()
    assert "rejected_readings" in meta

    ranking = client.get("/api/ranking").json()
    assert len(ranking) >= 1
    for item in ranking:
        assert "assessment_completeness" in item
        assert "is_stale" in item
        assert "telemetry_is_stale" in item
        assert "vision_is_stale" in item

    app_js = client.get("/static/js/app.js").text
    i18n_js = client.get("/static/js/i18n.js").text
    assert "waiting_for_data" in app_js
    assert "incomplete_data_warning" in app_js
    assert "data_old_warning" in app_js
    assert "Waiting for data" in i18n_js
    assert "Incomplete data" in i18n_js
    assert "Data is old" in i18n_js

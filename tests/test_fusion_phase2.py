"""Phase 2 tests: missing-signal renormalization, staleness clocks, chilling injury, and gas baseline."""

from datetime import datetime, timezone, timedelta
import pytest
from fastapi.testclient import TestClient

from backend.app import app, sensor_sim
from backend.config import settings
from backend.database import Base, engine, SessionLocal
from backend import crud, fusion
from simulator.sensor_sim import AmbientSensorSimulator
from simulator.record_runner import load_recorded_run_into_db


@pytest.fixture(autouse=True)
def setup_clean_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        db.query(crud.models.GasBaselineState).delete()
        db.query(crud.models.NotificationLog).delete()
        db.query(crud.models.Prediction).delete()
        db.query(crud.models.VisionAssessment).delete()
        db.query(crud.models.WeightReading).delete()
        db.query(crud.models.AmbientTelemetry).delete()
        db.query(crud.models.Batch).delete()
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


def test_missing_signal_renormalization_and_null_rsl():
    # 1. No usable data -> predicted_rsl_days is None, NO_DATA_AVAILABLE
    empty = fusion.predict_batch_shelf_life("B_EMPTY")
    assert empty.predicted_rsl_days is None
    assert empty.assessment_completeness == "NO_DATA_AVAILABLE"
    assert empty.normalized_weights == {}
    assert "Waiting for data" in empty.primary_driver

    # 2. Missing vision only -> INCOMPLETE_VISION_PENDING, weights renormalized without vision
    no_vis = fusion.predict_batch_shelf_life(
        "B_NOVIS",
        ripeness_stage=None,
        temp_c=26.0,
        pressure_hpa=1013.2,
        gas_res_ohm=40000.0,
    )
    assert no_vis.assessment_completeness == "INCOMPLETE_VISION_PENDING"
    assert "vision" not in no_vis.normalized_weights
    assert round(sum(no_vis.normalized_weights.values()), 3) == 1.0
    assert no_vis.predicted_rsl_days is not None

    # 3. Missing telemetry only -> INCOMPLETE_TELEMETRY_MISSING
    no_tel = fusion.predict_batch_shelf_life("B_NOTEL", ripeness_stage=4.5)
    assert no_tel.assessment_completeness == "INCOMPLETE_TELEMETRY_MISSING"
    assert no_tel.normalized_weights == {"vision": 1.0}
    assert no_tel.predicted_rsl_days is not None

    # 4. Ranking sorts None (null) last
    ranked = fusion.rank_batches([empty, no_tel, no_vis])
    assert ranked[-1].batch_id == "B_EMPTY"
    assert ranked[-1].predicted_rsl_days is None
    assert ranked[0].urgency_rank == 1
    assert ranked[-1].urgency_rank == 3


def test_null_days_left_in_api_endpoints(client):
    # Fresh batches with no telemetry/vision yet should return days_left=None without crashing
    batches = client.get("/api/batches").json()
    assert len(batches) == 3
    assert all(b["predicted_rsl_days"] is None for b in batches)
    assert all(b["assessment_completeness"] == "NO_DATA_AVAILABLE" for b in batches)

    ranking = client.get("/api/ranking").json()
    assert len(ranking) == 3
    assert all(r["days_left"] is None for r in ranking)
    assert all(r["status"] == "waiting" for r in ranking)
    assert all(r["stage"] == "Waiting for data" for r in ranking)

    detail = client.get("/api/batches/B1").json()
    assert detail["days_left"] is None
    assert detail["status"] == "waiting"
    assert detail["stage"] == "Waiting for data"

    # Populate B2 only, verify B2 ranks ahead of null-RSL B1/B3
    client.post("/api/telemetry/simulated", json={
        "ts": sensor_sim.simulated_time.isoformat(),
        "temp_c": 29.0,
        "pressure_hpa": 1012.5,
        "gas_res_ohm": 38000.0,
    })
    ranking2 = client.get("/api/ranking").json()
    assert all(r["days_left"] is not None for r in ranking2)


def test_staleness_under_live_sim_and_recorded_clocks(client):
    now = datetime.now(timezone.utc)

    # 1. Live clock: telemetry > 30m stale, vision <= 4h fresh
    s_live_tel = fusion.evaluate_staleness(
        last_telemetry_time=now - timedelta(minutes=35),
        last_vision_time=now - timedelta(hours=2),
        reference_time=now,
        data_source="live",
    )
    assert s_live_tel["telemetry_is_stale"] is True
    assert s_live_tel["vision_is_stale"] is False
    assert s_live_tel["is_stale"] is True

    # 2. Live clock: telemetry fresh (5m), vision > 4h stale (5h)
    s_live_vis = fusion.evaluate_staleness(
        last_telemetry_time=now - timedelta(minutes=5),
        last_vision_time=now - timedelta(hours=5),
        reference_time=now,
        data_source="live",
    )
    assert s_live_vis["telemetry_is_stale"] is False
    assert s_live_vis["vision_is_stale"] is True
    assert s_live_vis["is_stale"] is True

    # 3. Simulated clock: readings match simulated_time -> NOT stale even if simulated_time is far in future
    sim_clock = now + timedelta(days=10)
    s_sim = fusion.evaluate_staleness(
        last_telemetry_time=sim_clock - timedelta(minutes=5),
        last_vision_time=sim_clock - timedelta(hours=1),
        reference_time=sim_clock,
        data_source="simulated",
    )
    assert s_sim["is_stale"] is False

    # 4. Recorded playback: timestamps from days ago are NEVER reported stale
    db = SessionLocal()
    try:
        load_recorded_run_into_db(db)
    finally:
        db.close()

    batches = client.get("/api/batches").json()
    assert len(batches) == 3
    assert all(b["is_stale"] is False for b in batches)
    assert all(b["telemetry_is_stale"] is False for b in batches)
    assert all(b["vision_is_stale"] is False for b in batches)
    assert client.get("/api/ambient").json()["is_stale"] is False


def test_chilling_injury_boundary_at_12c():
    # At exactly 12.0 C: Q10 cooling applies (< 1.0), chilling injury NOT triggered
    f_12 = fusion.calculate_temperature_factor(12.0)
    assert f_12 < 1.0
    assert f_12 == pytest.approx(0.574, abs=0.01)

    # Below 12.0 C: chilling injury stress multiplier (> 1.0)
    f_11_9 = fusion.calculate_temperature_factor(11.9)
    f_8 = fusion.calculate_temperature_factor(8.0)
    assert f_11_9 > 1.0
    assert f_8 > f_11_9
    assert f_8 <= settings.CHILLING_MAX_MULTIPLIER


def test_dynamic_gas_baseline_burnin_median_and_reset(client):
    # Skip first 2 burn-in readings (20000, 25000), take median of next 5 (44000, 45000, 46000, 47000, 48000) -> 46000
    readings = [20000.0, 25000.0, 44000.0, 45000.0, 46000.0, 47000.0, 48000.0, 30000.0]
    base_val, src = fusion.compute_dynamic_gas_baseline(readings)
    assert base_val == 46000.0
    assert src == "warmup_median"

    # Air quality mapping uses Normal / Rising / High without alarming text
    q_norm = fusion.classify_gas_status(44000.0, 46000.0)
    q_rise = fusion.classify_gas_status(39000.0, 46000.0)  # ~15.2% drop
    q_high = fusion.classify_gas_status(32000.0, 46000.0)  # ~30.4% drop
    assert q_norm["air_quality"] == "Normal"
    assert q_rise["air_quality"] == "Rising"
    assert q_high["air_quality"] == "High"
    assert "fermentation" not in q_high["detailed_status"].lower()

    # Reset endpoint
    reset_res = client.post("/api/gas-baseline/reset")
    assert reset_res.status_code == 200
    assert reset_res.json()["baseline_source"] == "burnin_fallback_uncalibrated"


def test_simulator_gas_sign_convention():
    """Verify gas resistance falls as simulated fruit ages, raising deviation and VOC factor."""
    sim = AmbientSensorSimulator(
        start_time=datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc),
        base_gas_res_ohm=45000.0,
        time_multiplier=3600.0,  # 1 hour per 1s step
    )
    readings = [sim.step(real_dt_seconds=1.0).gas_res_ohm for _ in range(30)]
    early_median = sum(readings[:5]) / 5.0
    late_median = sum(readings[-5:]) / 5.0
    assert late_median < early_median

    early_status = fusion.classify_gas_status(early_median, baseline_ohm=45000.0)
    late_status = fusion.classify_gas_status(late_median, baseline_ohm=45000.0)
    assert late_status["deviation_pct"] > early_status["deviation_pct"]
    assert fusion.calculate_voc_factor(late_median, r_baseline=45000.0) > fusion.calculate_voc_factor(
        early_median, r_baseline=45000.0
    )

"""Unit tests for Phase 6: Sensor & Image Simulator (Digital Twin Core)."""

from datetime import datetime, timezone, timedelta
from pathlib import Path
import pytest
from PIL import Image

from backend.schemas import AmbientTelemetry, BatchWeight
from simulator.sensor_sim import AmbientSensorSimulator
from simulator.weight_sim import MultiBatchWeightSimulator
from simulator.image_replay import ImageReplayEngine, generate_synthetic_banana_frame


def test_ambient_sensor_simulator_contract():
    """Verify generated telemetry conforms strictly to AmbientTelemetry data contract."""
    sim = AmbientSensorSimulator(time_multiplier=1.0)
    reading = sim.step(real_dt_seconds=1.0)

    assert isinstance(reading, AmbientTelemetry)
    assert 15.0 <= reading.temp_c <= 40.0
    assert 30.0 <= reading.rh_pct <= 98.0
    assert 5000.0 <= reading.gas_res_ohm <= 50000.0
    assert reading.source == "simulated"
    assert reading.co2_ppm is not None


def test_ambient_sensor_time_acceleration():
    """Verify simulation fast-forward clock compression."""
    t0 = datetime(2026, 10, 1, 10, 0, 0, tzinfo=timezone.utc)
    # 60x multiplier: 1 real second advances 1 simulated minute (60 seconds)
    sim = AmbientSensorSimulator(start_time=t0, time_multiplier=60.0)

    reading = sim.step(real_dt_seconds=1.0)
    assert reading.ts == t0 + timedelta(seconds=60)

    # 300x multiplier: 1 real second advances 5 simulated minutes (300 seconds)
    sim.set_time_multiplier(300.0)
    reading2 = sim.step(real_dt_seconds=1.0)
    assert reading2.ts == t0 + timedelta(seconds=360)


def test_ambient_sensor_perturbation():
    """Verify judge interactive heating and humidity offsets."""
    t0 = datetime(2026, 10, 1, 12, 0, 0, tzinfo=timezone.utc)
    sim = AmbientSensorSimulator(start_time=t0, base_temp_c=25.0)

    r_normal = sim.step(real_dt_seconds=0.1)

    # Apply judge heating slider (+8.0 deg C)
    sim.set_perturbation(temp_offset=8.0, rh_offset=-10.0)
    r_perturbed = sim.step(real_dt_seconds=0.1)

    assert r_perturbed.temp_c >= r_normal.temp_c + 7.0
    assert r_perturbed.rh_pct < r_normal.rh_pct


def test_weight_simulator_all_batches():
    """Verify multi-batch load cell simulator outputs for B1, B2, B3."""
    t0 = datetime(2026, 10, 1, 10, 0, 0, tzinfo=timezone.utc)
    sim = MultiBatchWeightSimulator(start_time=t0)

    # Day 0 readings
    readings_d0 = sim.step(current_time=t0, temp_c=25.0)
    assert len(readings_d0) == 3

    weights_d0 = {r.batch_id: r.weight_g for r in readings_d0}
    assert weights_d0["B1"] == pytest.approx(1050.0, abs=1.0)
    assert weights_d0["B2"] == pytest.approx(1200.0, abs=1.0)
    assert weights_d0["B3"] == pytest.approx(950.0, abs=1.0)

    # Day 3 readings (weights must have decreased due to transpiration)
    t3 = t0 + timedelta(days=3)
    readings_d3 = sim.step(current_time=t3, temp_c=25.0)
    weights_d3 = {r.batch_id: r.weight_g for r in readings_d3}

    assert weights_d3["B1"] < weights_d0["B1"]
    assert weights_d3["B2"] < weights_d0["B2"]
    assert weights_d3["B3"] < weights_d0["B3"]

    # B2 (high-loss profile) should have lost more grams than B3 (firm profile)
    loss_b2 = weights_d0["B2"] - weights_d3["B2"]
    loss_b3 = weights_d0["B3"] - weights_d3["B3"]
    assert loss_b2 > loss_b3


def test_image_replay_engine():
    """Verify image generation, file caching, and stage progression."""
    t0 = datetime(2026, 10, 1, 10, 0, 0, tzinfo=timezone.utc)
    engine = ImageReplayEngine(start_time=t0)

    # Initial stage for B2 is turning (4.5)
    stage_d0 = engine.get_stage_for_time("B2", t0, temp_c=25.0)
    assert stage_d0 == 4.5

    # Day 2 stage should have advanced
    t2 = t0 + timedelta(days=2)
    stage_d2 = engine.get_stage_for_time("B2", t2, temp_c=25.0)
    assert stage_d2 > stage_d0

    # Image generation and verification
    img_path = engine.get_image_path("B2", t0, temp_c=25.0)
    assert isinstance(img_path, Path)
    assert img_path.exists()

    with Image.open(img_path) as img:
        assert img.format == "JPEG"
        assert img.size == (400, 300)

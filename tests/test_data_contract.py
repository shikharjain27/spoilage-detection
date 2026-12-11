"""Unit tests validating data contract schemas against Section 4.2 of PROJECT_CONTEXT.md."""

from datetime import datetime
import pytest
from pydantic import ValidationError
from backend.schemas import AmbientTelemetry, BatchWeight, PredictionOutput


def test_ambient_telemetry_valid():
    """Test valid ambient telemetry payload conforming to Section 4.2."""
    raw = {
        "ts": "2026-10-05T10:30:00Z",
        "temp_c": 27.4,
        "pressure_hpa": 1013.2,
        "gas_res_ohm": 41250,
    }
    model = AmbientTelemetry(**raw)
    assert model.temp_c == 27.4
    assert model.pressure_hpa == 1013.2
    assert model.gas_res_ohm == 41250
    assert model.co2_ppm is None


def test_ambient_telemetry_simulated_extension():
    """Test telemetry with simulated demo-only extensions."""
    raw = {
        "ts": "2026-10-05T10:30:00Z",
        "temp_c": 31.5,
        "pressure_hpa": 1012.8,
        "gas_res_ohm": 28400,
        "co2_ppm": 650,
        "source": "simulated",
    }
    model = AmbientTelemetry(**raw)
    assert model.co2_ppm == 650
    assert model.source == "simulated"


def test_ambient_telemetry_invalid():
    """Test invalid payloads missing required fields."""
    with pytest.raises(ValidationError):
        AmbientTelemetry(ts=datetime.now(), temp_c=25.0)  # missing gas_res_ohm


def test_batch_weight_valid():
    """Test valid per-batch weight payload conforming to Section 4.2."""
    raw = {
        "batch_id": "B1",
        "ts": "2026-10-05T10:30:00Z",
        "weight_g": 1043.6,
    }
    model = BatchWeight(**raw)
    assert model.batch_id == "B1"
    assert model.weight_g == 1043.6


def test_prediction_output():
    """Test valid prediction and Sell-First recommendation structure."""
    raw = {
        "batch_id": "B1",
        "ts": "2026-10-05T10:30:00Z",
        "predicted_rsl_days": 1.2,
        "urgency_rank": 1,
        "recommendation_code": "DISCOUNT",
        "recommendation_text": "Priority Sale — Move to display shelf; schedule 20% discount if unsold in 24h.",
    }
    model = PredictionOutput(**raw)
    assert model.predicted_rsl_days == 1.2
    assert model.urgency_rank == 1

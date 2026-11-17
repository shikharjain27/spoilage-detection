"""Unit tests for Phase 4: Explainable AI (XAI) Shelf-Life Fusion & Recommendation Engine."""

import pytest
from backend.fusion import (
    calculate_temperature_factor,
    calculate_humidity_factor,
    calculate_transpiration_factor,
    calculate_voc_factor,
    predict_batch_shelf_life,
    rank_batches,
)


def test_temperature_factor_q10():
    """Verify Q10 biological temperature acceleration."""
    # Baseline at 20 deg C should be 1.0
    f_20 = calculate_temperature_factor(20.0)
    assert f_20 == 1.0

    # 30 deg C (+10 deg) should double the decay rate (~2.0)
    f_30 = calculate_temperature_factor(30.0)
    assert f_30 == 2.0

    # 40 deg C (+20 deg) should quadruple the rate (~4.0)
    f_40 = calculate_temperature_factor(40.0)
    assert f_40 == 4.0

    # Cool storage at 15 deg C should slow down decay (<1.0)
    f_15 = calculate_temperature_factor(15.0)
    assert 0.65 <= f_15 <= 0.75


def test_humidity_factor():
    """Verify humidity stress curve."""
    # Optimal 85% RH -> factor 1.0
    assert calculate_humidity_factor(85.0) == 1.0

    # Excessive 95% RH (mold risk) -> factor > 1.0
    f_high = calculate_humidity_factor(95.0)
    assert f_high > 1.0

    # Dry 60% RH (peel desiccation) -> factor > 1.0
    f_low = calculate_humidity_factor(60.0)
    assert f_low > 1.0


def test_transpiration_factor():
    """Verify moisture loss acceleration."""
    # Normal transpiration (<= 1.5%/day) -> factor 1.0
    assert calculate_transpiration_factor(1.0) == 1.0
    assert calculate_transpiration_factor(1.5) == 1.0

    # Severe transpiration (3.5%/day) -> factor > 1.0
    f_severe = calculate_transpiration_factor(3.5)
    assert f_severe > 1.0
    assert f_severe == pytest.approx(1.2, abs=0.01)


def test_voc_factor():
    """Verify VOC/ethylene emission response from gas resistance."""
    # Clean air (45,000 Ohm) -> factor 1.0
    assert calculate_voc_factor(45000.0) == 1.0
    assert calculate_voc_factor(50000.0) == 1.0

    # Ethylene presence (15,000 Ohm) -> factor > 1.0
    f_voc = calculate_voc_factor(15000.0)
    assert f_voc > 1.0


def test_physical_sanity_rules():
    """Assert physical decay rules strictly hold true."""
    # 1. Temperature sanity: hotter ambient -> strictly shorter shelf life
    cool = predict_batch_shelf_life("B1", ripeness_stage=3.0, temp_c=20.0, rh_pct=85.0, gas_res_ohm=45000)
    warm = predict_batch_shelf_life("B1", ripeness_stage=3.0, temp_c=32.0, rh_pct=85.0, gas_res_ohm=45000)
    assert cool.predicted_rsl_days > warm.predicted_rsl_days

    # 2. Ripeness sanity: more ripe -> strictly shorter shelf life
    green = predict_batch_shelf_life("B1", ripeness_stage=2.0, temp_c=25.0, rh_pct=85.0, gas_res_ohm=45000)
    yellow = predict_batch_shelf_life("B1", ripeness_stage=5.5, temp_c=25.0, rh_pct=85.0, gas_res_ohm=45000)
    assert green.predicted_rsl_days > yellow.predicted_rsl_days

    # 3. Moisture sanity: rapid weight loss -> shorter shelf life
    normal_loss = predict_batch_shelf_life("B1", ripeness_stage=3.0, temp_c=25.0, rh_pct=85.0, gas_res_ohm=45000, daily_weight_loss_pct=0.8)
    heavy_loss = predict_batch_shelf_life("B1", ripeness_stage=3.0, temp_c=25.0, rh_pct=85.0, gas_res_ohm=45000, daily_weight_loss_pct=4.0)
    assert normal_loss.predicted_rsl_days > heavy_loss.predicted_rsl_days


def test_sell_first_ranking_order():
    """Verify that batches are ranked by ascending RSL (most urgent = Rank 1)."""
    # Batch A: Ripe Stage 6.2, hot room (32 deg C) -> Highly urgent
    b_a = predict_batch_shelf_life("Batch_A", ripeness_stage=6.2, temp_c=32.0, rh_pct=75.0, gas_res_ohm=20000)

    # Batch B: Turning Stage 4.0, moderate room (25 deg C) -> Moderate
    b_b = predict_batch_shelf_life("Batch_B", ripeness_stage=4.0, temp_c=25.0, rh_pct=85.0, gas_res_ohm=40000)

    # Batch C: Green Stage 2.0, cool room (18 deg C) -> Stable
    b_c = predict_batch_shelf_life("Batch_C", ripeness_stage=2.0, temp_c=18.0, rh_pct=85.0, gas_res_ohm=48000)

    ranked = rank_batches([b_b, b_c, b_a])

    assert ranked[0].batch_id == "Batch_A"
    assert ranked[0].urgency_rank == 1
    assert ranked[0].urgency_level == "CRITICAL"
    assert ranked[0].recommendation_code == "SELL_NOW"

    assert ranked[1].batch_id == "Batch_B"
    assert ranked[1].urgency_rank == 2

    assert ranked[2].batch_id == "Batch_C"
    assert ranked[2].urgency_rank == 3
    assert ranked[2].urgency_level == "LOW"
    assert ranked[2].recommendation_code == "HOLD"


def test_explainable_ai_breakdown_structure():
    """Verify structured explainability attributes."""
    result = predict_batch_shelf_life(
        batch_id="B_TEST",
        ripeness_stage=6.1,
        temp_c=31.5,
        rh_pct=70.0,
        gas_res_ohm=22000,
        daily_weight_loss_pct=2.8,
    )

    assert "Advanced Ripeness Stage" in result.primary_driver
    assert "ripeness_stage" in result.factor_breakdown
    assert "temperature" in result.factor_breakdown
    assert "humidity" in result.factor_breakdown
    assert "weight_loss" in result.factor_breakdown
    assert "voc_gas" in result.factor_breakdown
    assert result.factor_breakdown["total_decay_multiplier"] > 1.5
    assert len(result.recommendation_text) > 10

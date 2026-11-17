"""Explainable AI (XAI) Shelf-Life Fusion & Recommendation Engine.

Fuses multi-modal inputs:
- Ambient temperature (Q10 biological decay acceleration)
- Relative humidity (desiccation vs. fungal risk stress)
- Moisture transpiration rate (weight loss velocity in %/day)
- VOC / gas sensor resistance (ethylene surge proxy)
- Computer vision ripeness stage (continuous 1.0 to 7.0)

Generates remaining shelf life (days), urgency ranking, retail directives,
and structured 'Why this rank?' factor breakdowns.
"""

import math
from typing import Dict, Any, List, Optional
from pydantic import BaseModel


class ExplainabilityBreakdown(BaseModel):
    """Structured rationale explaining the prediction."""
    primary_driver: str
    factor_breakdown: Dict[str, Any]
    action_directive: str


class FusionResult(BaseModel):
    """Result of multi-modal shelf life evaluation for a batch."""
    batch_id: str
    predicted_rsl_days: float
    urgency_rank: int = 1
    urgency_level: str  # "CRITICAL", "HIGH", "MODERATE", "LOW"
    recommendation_code: str  # "SELL_NOW", "DISCOUNT", "NORMAL", "HOLD"
    recommendation_text: str
    primary_driver: str
    factor_breakdown: Dict[str, Any]


def calculate_temperature_factor(temp_c: float, q10: float = 2.0, t_ref: float = 20.0) -> float:
    """Calculate biological temperature acceleration factor using Q10 model.

    Decay velocity roughly doubles for every 10 deg C increase above reference.
    """
    exponent = (temp_c - t_ref) / 10.0
    factor = math.pow(q10, exponent)
    # Clamp between 0.4 (cold storage ~8 deg C) and 4.0 (extreme heat >40 deg C)
    return round(max(0.4, min(4.0, factor)), 3)


def calculate_humidity_factor(rh_pct: float) -> float:
    """Calculate humidity stress factor.

    Optimal range for bananas is 80% - 90% RH.
    - RH > 90%: accelerates surface molds and microbial decay.
    - RH < 80%: accelerates peel dehydration and peel blackening.
    """
    if rh_pct > 90.0:
        factor = 1.0 + 0.02 * (rh_pct - 90.0)
    elif rh_pct < 80.0:
        factor = 1.0 + 0.015 * (80.0 - rh_pct)
    else:
        factor = 1.0
    return round(max(1.0, min(1.8, factor)), 3)


def calculate_transpiration_factor(daily_weight_loss_pct: float) -> float:
    """Calculate moisture loss acceleration factor.

    Normal transpiration rate is under 1.5% per day.
    Excessive loss accelerates peel shrinkage, pulp softening, and senescence.
    """
    excess = max(0.0, daily_weight_loss_pct - 1.5)
    factor = 1.0 + 0.1 * excess
    return round(max(1.0, min(2.0, factor)), 3)


def calculate_voc_factor(gas_res_ohm: float, r_baseline: float = 45000.0) -> float:
    """Calculate VOC/ethylene emission factor from BME680 gas resistance.

    As bananas ripen and senesce, VOC emissions increase, lowering sensor resistance.
    """
    clamped_res = max(1000.0, gas_res_ohm)
    if clamped_res >= r_baseline:
        return 1.0

    ratio = r_baseline / clamped_res
    factor = 1.0 + 0.5 * math.log(ratio)
    return round(max(1.0, min(2.5, factor)), 3)


def determine_primary_driver(
    stage: float,
    f_temp: float,
    temp_c: float,
    f_transpiration: float,
    weight_loss_rate: float,
    f_voc: float,
) -> str:
    """Identify the dominant biological or environmental stressor driving decay."""
    if stage >= 5.8:
        return f"Advanced Ripeness Stage ({round(stage, 1)}/7.0)"
    if f_temp >= 1.7:
        return f"High Ambient Heat ({round(temp_c, 1)}°C - {f_temp}x decay rate)"
    if f_transpiration >= 1.3:
        return f"Severe Moisture Loss ({round(weight_loss_rate, 1)}%/day)"
    if f_voc >= 1.4:
        return "High Ethylene/VOC Concentration Detected"
    if stage >= 4.5:
        return f"Turning Maturity (Stage {round(stage, 1)})"
    return "Standard Storage Maturation"


def determine_recommendation(rsl_days: float) -> Dict[str, str]:
    """Map remaining shelf life (days) to urgency level, code, and vendor advice."""
    if rsl_days <= 1.0:
        return {
            "urgency_level": "CRITICAL",
            "code": "SELL_NOW",
            "text": "Sell Immediately — Place at front checkout counter; apply 30%–40% clearance discount or divert to puree/processing within 24 hours.",
        }
    if rsl_days <= 2.5:
        return {
            "urgency_level": "HIGH",
            "code": "DISCOUNT",
            "text": "Priority Sale — Move to prime retail display; schedule 20% discount if unsold by end of business today.",
        }
    if rsl_days <= 4.5:
        return {
            "urgency_level": "MODERATE",
            "code": "NORMAL",
            "text": "Normal Rotation — Maintain current shelf placement; ensure adequate air circulation and monitor temperature.",
        }
    return {
        "urgency_level": "LOW",
        "code": "HOLD",
        "text": "Hold in Storage — Produce is firm and stable; keep in cool, dark storage.",
    }


def predict_batch_shelf_life(
    batch_id: str,
    ripeness_stage: float,
    temp_c: float,
    rh_pct: float,
    gas_res_ohm: float,
    daily_weight_loss_pct: float = 0.5,
    k_nominal: float = 0.85,
) -> FusionResult:
    """Predict remaining shelf life in days with explainable multi-modal attribution.

    Parameters:
    - batch_id: Unique batch identifier (e.g. "B1")
    - ripeness_stage: Continuous vision stage from 1.0 (hard green) to 7.0 (senescent)
    - temp_c: Ambient temperature in degrees Celsius
    - rh_pct: Relative humidity percentage
    - gas_res_ohm: BME680 gas resistance in Ohms
    - daily_weight_loss_pct: Measured weight loss rate in %/day
    - k_nominal: Base ripening velocity in stages/day at standard 20°C and 85% RH
    """
    clamped_stage = max(1.0, min(7.0, ripeness_stage))

    # Ripeness deficit remaining until total spoilage (Stage 7.0)
    delta_s = max(0.1, 7.0 - clamped_stage)

    # Calculate stress/acceleration multipliers
    f_temp = calculate_temperature_factor(temp_c)
    f_rh = calculate_humidity_factor(rh_pct)
    f_transpiration = calculate_transpiration_factor(daily_weight_loss_pct)
    f_voc = calculate_voc_factor(gas_res_ohm)

    total_acceleration = f_temp * f_rh * f_transpiration * f_voc

    # Remaining Shelf Life in days
    raw_rsl = delta_s / (k_nominal * total_acceleration)
    predicted_rsl_days = round(max(0.1, min(14.0, raw_rsl)), 1)

    # Recommendation and explainability
    rec = determine_recommendation(predicted_rsl_days)
    primary_driver = determine_primary_driver(
        stage=clamped_stage,
        f_temp=f_temp,
        temp_c=temp_c,
        f_transpiration=f_transpiration,
        weight_loss_rate=daily_weight_loss_pct,
        f_voc=f_voc,
    )

    factor_breakdown = {
        "ripeness_stage": {
            "value": round(clamped_stage, 1),
            "remaining_stage_deficit": round(delta_s, 2),
            "status": "Green/Firm" if clamped_stage < 3.0 else ("Turning/Ripe" if clamped_stage < 5.5 else "Overripe"),
        },
        "temperature": {
            "value_c": round(temp_c, 1),
            "acceleration_factor": f_temp,
            "impact_summary": f"{round((f_temp - 1.0) * 100)}% faster decay vs 20°C" if f_temp > 1.0 else "Cool storage baseline",
        },
        "humidity": {
            "value_pct": round(rh_pct, 1),
            "stress_factor": f_rh,
            "status": "Optimal" if 80.0 <= rh_pct <= 90.0 else ("Mold Risk" if rh_pct > 90.0 else "Peel Dehydration"),
        },
        "weight_loss": {
            "rate_pct_day": round(daily_weight_loss_pct, 1),
            "factor": f_transpiration,
            "status": "Normal" if daily_weight_loss_pct <= 1.5 else "Elevated Shrinkage",
        },
        "voc_gas": {
            "resistance_ohm": int(gas_res_ohm),
            "factor": f_voc,
            "status": "Low VOC" if f_voc <= 1.1 else "Ethylene Surge Detected",
        },
        "total_decay_multiplier": round(total_acceleration, 2),
    }

    return FusionResult(
        batch_id=batch_id,
        predicted_rsl_days=predicted_rsl_days,
        urgency_rank=1,  # Set by rank_batches()
        urgency_level=rec["urgency_level"],
        recommendation_code=rec["code"],
        recommendation_text=rec["text"],
        primary_driver=primary_driver,
        factor_breakdown=factor_breakdown,
    )


def rank_batches(results: List[FusionResult]) -> List[FusionResult]:
    """Rank multiple batch results by urgency (shortest RSL first) and assign sequential ranks."""
    sorted_results = sorted(results, key=lambda x: x.predicted_rsl_days)
    for rank_idx, item in enumerate(sorted_results, start=1):
        item.urgency_rank = rank_idx
    return sorted_results

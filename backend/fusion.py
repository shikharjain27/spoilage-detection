"""Explainable AI (XAI) Shelf-Life Fusion & Recommendation Engine.

Missing-signal weight renormalization, staleness tracking, chilling-injury stress
modeling, and relative gas baseline tracking concepts adapted from
GouravS-07/banana-spoilage-prototype (`app/services/risk_engine.py`,
`app/services/gas_monitor.py`), used with permission (see THIRD_PARTY.md).

Fuses multi-modal inputs (each optional; missing signals are excluded without
fabricating defaults):
- Ambient temperature from BMP280 (Q10 biological decay acceleration + <12°C chilling injury)
- Barometric pressure from BMP280 (telemetry context; non-decay multiplier)
- Moisture transpiration rate from HX711 load cell (weight loss velocity in %/day)
- VOC / gas sensor resistance from MQ-135 (dynamic Rs/R0 baseline tracking)
- Computer vision ripeness stage from ESP32-CAM OV2640 (continuous 1.0 to 7.0)
"""

from datetime import datetime, timezone
import math
from statistics import median
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field

from backend.config import settings


class ExplainabilityBreakdown(BaseModel):
    """Structured rationale explaining the prediction."""
    primary_driver: str
    factor_breakdown: Dict[str, Any]
    action_directive: str


class FusionResult(BaseModel):
    """Result of multi-modal shelf life evaluation for a batch."""
    batch_id: str
    predicted_rsl_days: Optional[float] = None
    urgency_rank: int = 1
    urgency_level: str  # "CRITICAL", "HIGH", "MODERATE", "LOW", "UNKNOWN"
    recommendation_code: str  # "SELL_NOW", "DISCOUNT", "NORMAL", "HOLD"
    recommendation_text: str
    primary_driver: str
    factor_breakdown: Dict[str, Any]
    assessment_completeness: str = "COMPLETE"
    telemetry_is_stale: bool = False
    vision_is_stale: bool = False
    is_stale: bool = False
    normalized_weights: Dict[str, float] = Field(default_factory=dict)


def calculate_temperature_factor(
    temp_c: float,
    q10: float = settings.Q10_FACTOR,
    t_ref: float = settings.TEMP_REF_C,
) -> float:
    """Calculate biological temperature acceleration factor using Q10 + chilling injury.

    - For temp_c >= 12.0°C: Q10 biological decay acceleration (doubles every +10°C).
    - For temp_c < 12.0°C: literature-based chilling injury stress assumption
      (NOT fitted to our data; uncalibrated).
    """
    if temp_c < settings.CHILLING_THRESHOLD_C:
        chilling_delta = settings.CHILLING_THRESHOLD_C - temp_c
        chilling_factor = 1.0 + settings.CHILLING_SLOPE_PER_DEG_C * chilling_delta
        return round(min(settings.CHILLING_MAX_MULTIPLIER, chilling_factor), 3)

    exponent = (temp_c - t_ref) / 10.0
    factor = math.pow(q10, exponent)
    return round(max(0.4, min(4.0, factor)), 3)


def calculate_transpiration_factor(daily_weight_loss_pct: float) -> float:
    """Calculate moisture loss acceleration factor.

    Normal transpiration rate is under 1.5% per day (uncalibrated assumption).
    """
    excess = max(0.0, daily_weight_loss_pct - settings.TRANSPIRATION_NOMINAL_PCT_DAY)
    factor = 1.0 + 0.1 * excess
    return round(max(1.0, min(2.0, factor)), 3)


def calculate_voc_factor(
    gas_res_ohm: float,
    r_baseline: float = settings.GAS_FALLBACK_BASELINE_OHM,
) -> float:
    """Calculate VOC/ethylene emission factor from MQ-135 sensor resistance Rs.

    Sign convention: gas resistance Rs falls as VOC emissions rise.
    """
    clamped_res = max(1000.0, gas_res_ohm)
    effective_baseline = max(1000.0, r_baseline)
    if clamped_res >= effective_baseline:
        return 1.0

    ratio = effective_baseline / clamped_res
    factor = 1.0 + 0.5 * math.log(ratio)
    return round(max(1.0, min(2.5, factor)), 3)


def compute_dynamic_gas_baseline(
    readings_ohms: List[float],
    fallback_ohm: float = settings.GAS_FALLBACK_BASELINE_OHM,
    manual_baseline_ohm: Optional[float] = None,
) -> Tuple[float, str]:
    """Compute robust ambient gas baseline (median after heater burn-in exclusion).

    Skips `GAS_BURN_IN_SKIP_READINGS` initial readings, then takes median of up to
    `GAS_BASELINE_WINDOW_READINGS` readings.
    """
    if manual_baseline_ohm is not None and manual_baseline_ohm > 0:
        return round(float(manual_baseline_ohm), 1), "manual_override"

    valid = [float(r) for r in readings_ohms if r is not None and r > 0]
    post_burnin = valid[settings.GAS_BURN_IN_SKIP_READINGS:]
    if not post_burnin:
        return round(float(fallback_ohm), 1), "burnin_fallback_uncalibrated"

    window = post_burnin[:settings.GAS_BASELINE_WINDOW_READINGS]
    base_val = float(median(window))
    if len(window) >= settings.GAS_BASELINE_WINDOW_READINGS:
        return round(base_val, 1), "warmup_median"
    return round(base_val, 1), "partial_warmup_median"


def classify_gas_status(
    current_ohm: Optional[float],
    baseline_ohm: float,
) -> Dict[str, Any]:
    """Classify relative gas resistance drop (Rs/R0) into Normal / Rising / High."""
    if current_ohm is None or baseline_ohm <= 0:
        return {
            "air_quality": "Normal",
            "detailed_status": "NO_DATA",
            "deviation_pct": 0.0,
            "rs_r0_ratio": None,
        }

    rs_r0_ratio = round(float(current_ohm) / float(baseline_ohm), 3)
    if current_ohm < baseline_ohm:
        deviation_pct = round(((baseline_ohm - current_ohm) / baseline_ohm) * 100.0, 1)
    else:
        deviation_pct = 0.0

    if deviation_pct >= settings.GAS_AIR_QUALITY_HIGH_DEV_PCT:
        air_quality = "High"
        detailed_status = "HIGH_VOC_ACTIVITY"
    elif deviation_pct >= settings.GAS_AIR_QUALITY_RISING_DEV_PCT:
        air_quality = "Rising"
        detailed_status = "ELEVATED_VOC_ACTIVITY"
    else:
        air_quality = "Normal"
        detailed_status = "BASELINE_STABLE"

    return {
        "air_quality": air_quality,
        "detailed_status": detailed_status,
        "deviation_pct": deviation_pct,
        "rs_r0_ratio": rs_r0_ratio,
    }


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def evaluate_staleness(
    last_telemetry_time: Optional[datetime] = None,
    last_vision_time: Optional[datetime] = None,
    reference_time: Optional[datetime] = None,
    data_source: str = "live",
) -> Dict[str, bool]:
    """Evaluate telemetry (30m) and vision (4h) staleness using source-appropriate clock."""
    if data_source == "recorded":
        # Recorded playback is anchored to playback time and is never stale
        return {
            "telemetry_is_stale": False,
            "vision_is_stale": False,
            "is_stale": False,
        }

    ref_utc = _ensure_utc(reference_time) or datetime.now(timezone.utc)
    tel_utc = _ensure_utc(last_telemetry_time)
    vis_utc = _ensure_utc(last_vision_time)

    telemetry_is_stale = False
    if tel_utc is not None:
        elapsed_tel = (ref_utc - tel_utc).total_seconds()
        telemetry_is_stale = elapsed_tel > settings.TELEMETRY_STALE_SECONDS

    vision_is_stale = False
    if vis_utc is not None:
        elapsed_vis = (ref_utc - vis_utc).total_seconds()
        vision_is_stale = elapsed_vis > settings.VISION_STALE_SECONDS

    return {
        "telemetry_is_stale": telemetry_is_stale,
        "vision_is_stale": vision_is_stale,
        "is_stale": telemetry_is_stale or vision_is_stale,
    }


def determine_primary_driver(
    stage: Optional[float],
    f_temp: Optional[float],
    temp_c: Optional[float],
    f_transpiration: Optional[float],
    weight_loss_rate: Optional[float],
    f_voc: Optional[float],
    completeness: str,
) -> str:
    """Identify the dominant biological or environmental stressor driving decay."""
    if completeness == "NO_DATA_AVAILABLE":
        return "Waiting for data (no sensor or camera readings yet)"
    if stage is not None and stage >= 5.8:
        return f"Advanced Ripeness Stage ({round(stage, 1)}/7.0)"
    if temp_c is not None and temp_c < settings.CHILLING_THRESHOLD_C and f_temp is not None:
        return f"Chilling Injury Risk ({round(temp_c, 1)}°C < {settings.CHILLING_THRESHOLD_C}°C)"
    if f_temp is not None and temp_c is not None and f_temp >= 1.7:
        return f"High Ambient Heat ({round(temp_c, 1)}°C - {f_temp}x decay rate)"
    if f_transpiration is not None and weight_loss_rate is not None and f_transpiration >= 1.3:
        return f"Severe Moisture Loss ({round(weight_loss_rate, 1)}%/day)"
    if f_voc is not None and f_voc >= 1.4:
        return "High VOC Concentration Detected"
    if stage is not None and stage >= 4.5:
        return f"Turning Maturity (Stage {round(stage, 1)})"
    if completeness != "COMPLETE":
        return f"Partial Assessment ({completeness.replace('_', ' ').title()})"
    return "Standard Storage Maturation"


def determine_recommendation(rsl_days: Optional[float]) -> Dict[str, str]:
    """Map remaining shelf life (days) to urgency level, code, and vendor advice."""
    if rsl_days is None:
        return {
            "urgency_level": "UNKNOWN",
            "code": "HOLD",
            "text": "Waiting for data — capture a batch photo or connect ambient sensors to assess shelf life.",
        }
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


def compute_vision_only_rsl(
    ripeness_stage: Optional[float],
    k_nominal: float = settings.K_NOMINAL_STAGES_PER_DAY,
) -> Optional[float]:
    """Compute baseline remaining shelf life (days) from camera stage alone at nominal 20°C."""
    if ripeness_stage is None:
        return None
    clamped = max(1.0, min(7.0, float(ripeness_stage)))
    delta_s = max(0.1, 7.0 - clamped)
    return round(max(0.1, min(14.0, delta_s / k_nominal)), 1)


def compute_environment_only_summary(
    temp_c: Optional[float] = None,
    pressure_hpa: Optional[float] = None,
    gas_res_ohm: Optional[float] = None,
    daily_weight_loss_pct: Optional[float] = None,
    k_nominal: float = settings.K_NOMINAL_STAGES_PER_DAY,
    r_baseline_ohm: float = settings.GAS_FALLBACK_BASELINE_OHM,
) -> Dict[str, Any]:
    """Evaluate environmental (BMP280 + MQ-135) and load-cell (HX711) decay multipliers without vision."""
    total_acceleration = 1.0
    has_any = False

    f_temp: Optional[float] = None
    if temp_c is not None:
        f_temp = calculate_temperature_factor(float(temp_c))
        total_acceleration *= f_temp
        has_any = True

    if pressure_hpa is not None:
        has_any = True

    f_transpiration: Optional[float] = None
    if daily_weight_loss_pct is not None:
        f_transpiration = calculate_transpiration_factor(float(daily_weight_loss_pct))
        total_acceleration *= f_transpiration
        has_any = True

    f_voc: Optional[float] = None
    gas_status_info: Dict[str, Any] = classify_gas_status(gas_res_ohm, r_baseline_ohm)
    if gas_res_ohm is not None:
        f_voc = calculate_voc_factor(float(gas_res_ohm), r_baseline=r_baseline_ohm)
        total_acceleration *= f_voc
        has_any = True

    env_baseline_rsl_days: Optional[float] = None
    if has_any:
        unassessed_delta_s = 3.5
        env_baseline_rsl_days = round(
            max(0.1, min(14.0, unassessed_delta_s / (k_nominal * total_acceleration))),
            1,
        )

    return {
        "has_sensors": has_any,
        "temperature_factor": f_temp,
        "pressure_hpa": round(float(pressure_hpa), 1) if pressure_hpa is not None else None,
        "transpiration_factor": f_transpiration,
        "voc_factor": f_voc,
        "gas_status_info": gas_status_info,
        "total_decay_multiplier": round(total_acceleration, 3) if has_any else None,
        "env_baseline_rsl_days": env_baseline_rsl_days,
    }


def predict_batch_shelf_life(
    batch_id: str,
    ripeness_stage: Optional[float] = None,
    temp_c: Optional[float] = None,
    pressure_hpa: Optional[float] = None,
    gas_res_ohm: Optional[float] = None,
    daily_weight_loss_pct: Optional[float] = None,
    k_nominal: float = settings.K_NOMINAL_STAGES_PER_DAY,
    r_baseline_ohm: float = settings.GAS_FALLBACK_BASELINE_OHM,
    last_telemetry_time: Optional[datetime] = None,
    last_vision_time: Optional[datetime] = None,
    reference_time: Optional[datetime] = None,
    data_source: str = "live",
) -> FusionResult:
    """Predict remaining shelf life in days with missing-signal renormalization and staleness flags."""
    has_vision = ripeness_stage is not None
    has_telemetry = (temp_c is not None) or (gas_res_ohm is not None) or (pressure_hpa is not None)
    has_weight = daily_weight_loss_pct is not None

    if has_vision and has_telemetry:
        completeness = "COMPLETE"
    elif (not has_vision) and (has_telemetry or has_weight):
        completeness = "INCOMPLETE_VISION_PENDING"
    elif has_vision and (not has_telemetry):
        completeness = "INCOMPLETE_TELEMETRY_MISSING"
    else:
        completeness = "NO_DATA_AVAILABLE"

    staleness = evaluate_staleness(
        last_telemetry_time=last_telemetry_time,
        last_vision_time=last_vision_time,
        reference_time=reference_time,
        data_source=data_source,
    )

    active_base_weights: Dict[str, float] = {}
    total_acceleration = 1.0

    # 1. Vision
    clamped_stage: Optional[float] = None
    delta_s: Optional[float] = None
    if ripeness_stage is not None:
        clamped_stage = max(1.0, min(7.0, float(ripeness_stage)))
        delta_s = max(0.1, 7.0 - clamped_stage)
        active_base_weights["vision"] = settings.FUSION_WEIGHT_VISION

    # 2–4. Environmental & Weight Factors (shared pure evaluation helper)
    env_summary = compute_environment_only_summary(
        temp_c=temp_c,
        pressure_hpa=pressure_hpa,
        gas_res_ohm=gas_res_ohm,
        daily_weight_loss_pct=daily_weight_loss_pct,
        k_nominal=k_nominal,
        r_baseline_ohm=r_baseline_ohm,
    )
    f_temp = env_summary["temperature_factor"]
    f_transpiration = env_summary["transpiration_factor"]
    f_voc = env_summary["voc_factor"]
    gas_status_info = env_summary["gas_status_info"]
    total_acceleration = env_summary["total_decay_multiplier"] or 1.0

    for k, flag, weight in (
        ("temperature", f_temp is not None, settings.FUSION_WEIGHT_TEMPERATURE),
        ("transpiration", f_transpiration is not None, settings.FUSION_WEIGHT_TRANSPIRATION),
        ("voc_gas", f_voc is not None, settings.FUSION_WEIGHT_VOC),
    ):
        if flag:
            active_base_weights[k] = weight

    # Dynamic weight renormalization across active signals
    weight_sum = sum(active_base_weights.values())
    normalized_weights: Dict[str, float] = (
        {k: round(w / weight_sum, 4) for k, w in active_base_weights.items()}
        if weight_sum > 0
        else {}
    )

    # Calculate RSL without fabricating missing signals
    if completeness == "NO_DATA_AVAILABLE":
        predicted_rsl_days: Optional[float] = None
    elif delta_s is not None:
        raw_rsl = delta_s / (k_nominal * total_acceleration)
        predicted_rsl_days = round(max(0.1, min(14.0, raw_rsl)), 1)
    else:
        # Vision is pending: estimate environmental shelf-life window from mid-cycle remaining delta
        # without pretending a specific ripeness stage was observed.
        unassessed_delta_s = 3.5
        raw_rsl = unassessed_delta_s / (k_nominal * total_acceleration)
        predicted_rsl_days = round(max(0.1, min(14.0, raw_rsl)), 1)

    rec = determine_recommendation(predicted_rsl_days)
    primary_driver = determine_primary_driver(
        stage=clamped_stage,
        f_temp=f_temp,
        temp_c=temp_c,
        f_transpiration=f_transpiration,
        weight_loss_rate=daily_weight_loss_pct,
        f_voc=f_voc,
        completeness=completeness,
    )

    temp_status = "Unavailable"
    if temp_c is not None and f_temp is not None:
        if temp_c < settings.CHILLING_THRESHOLD_C:
            temp_status = "Chilling injury risk (literature-based assumption)"
        elif f_temp > 1.0:
            temp_status = f"{round((f_temp - 1.0) * 100)}% faster decay vs 20°C"
        else:
            temp_status = "Cool storage baseline"

    factor_breakdown: Dict[str, Any] = {
        "ripeness_stage": {
            "value": round(clamped_stage, 1) if clamped_stage is not None else None,
            "remaining_stage_deficit": round(delta_s, 2) if delta_s is not None else None,
            "status": (
                "Unavailable"
                if clamped_stage is None
                else ("Green/Firm" if clamped_stage < 3.0 else ("Turning/Ripe" if clamped_stage < 5.5 else "Overripe"))
            ),
        },
        "temperature": {
            "value_c": round(temp_c, 1) if temp_c is not None else None,
            "acceleration_factor": f_temp,
            "impact_summary": temp_status,
        },
        "pressure": {
            "value_hpa": round(pressure_hpa, 1) if pressure_hpa is not None else None,
            "sensor": "BMP280",
        },
        "weight_loss": {
            "rate_pct_day": round(daily_weight_loss_pct, 1) if daily_weight_loss_pct is not None else None,
            "factor": f_transpiration,
            "status": (
                "Unavailable"
                if daily_weight_loss_pct is None
                else ("Normal" if daily_weight_loss_pct <= settings.TRANSPIRATION_NOMINAL_PCT_DAY else "Elevated Shrinkage")
            ),
        },
        "voc_gas": {
            "resistance_ohm": int(gas_res_ohm) if gas_res_ohm is not None else None,
            "baseline_ohm": round(r_baseline_ohm, 1),
            "deviation_pct": gas_status_info["deviation_pct"],
            "air_quality": gas_status_info["air_quality"],
            "detailed_status": gas_status_info["detailed_status"],
            "factor": f_voc,
            "status": "Unavailable" if gas_res_ohm is None else gas_status_info["air_quality"],
        },
        "total_decay_multiplier": round(total_acceleration, 2) if completeness != "NO_DATA_AVAILABLE" else None,
        "assessment_completeness": completeness,
        "normalized_weights": normalized_weights,
        "telemetry_is_stale": staleness["telemetry_is_stale"],
        "vision_is_stale": staleness["vision_is_stale"],
        "is_stale": staleness["is_stale"],
    }

    return FusionResult(
        batch_id=batch_id,
        predicted_rsl_days=predicted_rsl_days,
        urgency_rank=1,
        urgency_level=rec["urgency_level"],
        recommendation_code=rec["code"],
        recommendation_text=rec["text"],
        primary_driver=primary_driver,
        factor_breakdown=factor_breakdown,
        assessment_completeness=completeness,
        telemetry_is_stale=staleness["telemetry_is_stale"],
        vision_is_stale=staleness["vision_is_stale"],
        is_stale=staleness["is_stale"],
        normalized_weights=normalized_weights,
    )


def rank_batches(results: List[FusionResult]) -> List[FusionResult]:
    """Rank multiple batch results by urgency (shortest RSL first; None/null sorts last)."""
    sorted_results = sorted(
        results,
        key=lambda x: (
            x.predicted_rsl_days is None,
            x.predicted_rsl_days if x.predicted_rsl_days is not None else float("inf"),
        ),
    )
    for rank_idx, item in enumerate(sorted_results, start=1):
        item.urgency_rank = rank_idx
    return sorted_results

"""Centralized Configuration & Tunable Constants.

Every tunable constant across validation, hardware auth, fusion, gas baseline
tracking, and vision inference lives here with an explicit origin comment
(literature / friend's repo / our assumption) and 'uncalibrated' notice where
applicable.
"""

import os
from dataclasses import dataclass, field
from typing import Dict, Tuple


@dataclass
class Settings:
    """Centralized configuration for spoilage-detection backend and vision."""

    # --- Input Validation Bounds ---
    # Origin: friend's repo (GouravS-07/banana-spoilage-prototype app/schemas/telemetry.py)
    TEMP_MIN_C: float = -10.0
    TEMP_MAX_C: float = 60.0
    # Origin: physical definition of relative humidity percentage
    RH_MIN_PCT: float = 0.0
    RH_MAX_PCT: float = 100.0
    # Origin: friend's repo (strictly positive resistance/ratio); adapted to BME680 Ohms
    GAS_RES_MIN_OHM: float = 0.0  # enforced strictly > 0.0
    # Origin: our assumption (integration-instructions.md 3d) — HX711 tare noise tolerance;
    # values in [-20.0, 0.0) are clamped to 0.0 and logged; below -20.0 are rejected.
    WEIGHT_NEGATIVE_TOLERANCE_G: float = -20.0

    # --- Hardware Provenance & Auth Safeguard ---
    # Origin: integration-instructions.md 3d & friend's repo (app/config.py);
    # defaults to False so existing firmware works unchanged until bench-tested.
    ENABLE_DEVICE_TOKEN_AUTH: bool = os.getenv("ENABLE_DEVICE_TOKEN_AUTH", "false").lower() == "true"
    # Origin: friend's repo (RegisteredDevice default token), overridable via env var.
    DEVICE_TOKEN_SECRET: str = os.getenv("SPOILAGE_DEVICE_TOKEN", "dev-esp32-secret-token-123")

    # --- Staleness Thresholds ---
    # Origin: our assumption matching PROJECT_CONTEXT.md Section 4.2 cadences:
    # telemetry ~1 min -> 30 min stale threshold (also matches friend's 1800s);
    # camera frames ~1-3 h -> 4 h stale threshold.
    TELEMETRY_STALE_SECONDS: int = 1800
    VISION_STALE_SECONDS: int = 14400

    # --- Fusion & Biological Decay Constants ---
    # Origin: our assumption (Q10=2.0 biological rule of thumb at T_ref=20°C; uncalibrated)
    Q10_FACTOR: float = 2.0
    TEMP_REF_C: float = 20.0
    K_NOMINAL_STAGES_PER_DAY: float = 0.85

    # Origin: literature-based assumption (Cavendish bananas suffer chilling injury < 12°C;
    # NOT fitted to our data — uncalibrated)
    CHILLING_THRESHOLD_C: float = 12.0
    CHILLING_MAX_MULTIPLIER: float = 2.0
    CHILLING_SLOPE_PER_DEG_C: float = 0.25  # uncalibrated literature-based assumption

    # Origin: our assumption (Cavendish optimal 80-90% RH; uncalibrated)
    RH_OPTIMAL_MIN: float = 80.0
    RH_OPTIMAL_MAX: float = 90.0

    # Origin: our assumption (normal transpiration < 1.5%/day; uncalibrated)
    TRANSPIRATION_NOMINAL_PCT_DAY: float = 1.5

    # Origin: our assumption for missing-signal renormalization across active signals (uncalibrated)
    FUSION_WEIGHT_TEMPERATURE: float = 0.25
    FUSION_WEIGHT_HUMIDITY: float = 0.20
    FUSION_WEIGHT_TRANSPIRATION: float = 0.20
    FUSION_WEIGHT_VOC: float = 0.15
    FUSION_WEIGHT_VISION: float = 0.20

    # --- Dynamic Ambient Gas Baseline (BME680 Rs/R0) ---
    # Origin: our assumption (BME680 heater burn-in exclusion + median warm-up window; uncalibrated)
    GAS_BURN_IN_SKIP_READINGS: int = 2
    GAS_BASELINE_WINDOW_READINGS: int = 5
    GAS_FALLBACK_BASELINE_OHM: float = 45000.0  # uncalibrated fallback when no baseline window yet
    # Origin: our assumption (uncalibrated thresholds; will be recalibrated from recorded run)
    GAS_AIR_QUALITY_RISING_DEV_PCT: float = 10.0  # uncalibrated
    GAS_AIR_QUALITY_HIGH_DEV_PCT: float = 25.0  # uncalibrated

    # --- Vision Model & Smoothing ---
    # Origin: GATE 1 decision (rf primary + hsv fallback, configurable via VISION_MODEL)
    VISION_MODEL: str = os.getenv("VISION_MODEL", "rf").lower()  # "rf" | "hsv"
    # Origin: our assumption (integration-instructions.md Q1.4); anchor stages for 4 RF classes
    VISION_CLASS_ANCHORS: Dict[str, float] = field(
        default_factory=lambda: {
            "UNDER_RIPE": 1.5,
            "HALF_RIPE": 3.0,
            "RIPE": 5.0,
            "OVER_RIPE": 6.5,
        }
    )
    # Origin: our assumption (integration-instructions.md Q2.3); EMA + monotonic floor tolerance
    VISION_EMA_ALPHA: float = 0.6
    VISION_MONOTONIC_TOLERANCE: float = 0.3
    # Origin: our assumption (LightingNormalizer highlight preservation for white tray background)
    LIGHTING_TARGET_GRAY_VAL: float = 128.0
    LIGHTING_PRESERVE_HIGHLIGHTS: bool = True

    # --- ROI Layout ---
    DEFAULT_ROI_LAYOUT: Dict[str, Tuple[float, float, float, float]] = field(
        default_factory=lambda: {
            "B1": (0.05, 0.20, 0.35, 0.85),
            "B2": (0.35, 0.20, 0.65, 0.85),
            "B3": (0.65, 0.20, 0.95, 0.85),
            "REF": (0.82, 0.04, 0.96, 0.18),
        }
    )


settings = Settings()

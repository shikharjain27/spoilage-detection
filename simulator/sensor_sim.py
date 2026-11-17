"""Parametric Ambient Climate Simulator (Digital Twin Core).

Generates realistic telemetry for BME680:
- Temperature with diurnal day/night cycles + perturbation sliders
- Relative humidity inversely correlated with afternoon temperature
- Gas resistance with progressive VOC accumulation
- Optional simulated CO2 ppm for judge demonstrations

Supports fast-forward time compression (1x, 10x, 60x, 300x).
Synchronized with docs/data-contract.md and schemas.AmbientTelemetry.
"""

import math
import random
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any
import json

from backend.schemas import AmbientTelemetry


class AmbientSensorSimulator:
    """Simulates the BME680 environmental sensor with diurnal patterns and accelerated time."""

    def __init__(
        self,
        start_time: Optional[datetime] = None,
        base_temp_c: float = 26.0,
        base_rh_pct: float = 72.0,
        base_gas_res_ohm: float = 45000.0,
        time_multiplier: float = 60.0,
    ):
        """Initialize simulation parameters.

        - time_multiplier: 1.0 (realtime), 60.0 (1 hour per minute), 300.0 (5 days in 24 seconds).
        """
        self.simulated_time = start_time or datetime.now(timezone.utc)
        self.start_time = self.simulated_time
        self.base_temp_c = base_temp_c
        self.base_rh_pct = base_rh_pct
        self.base_gas_res_ohm = base_gas_res_ohm
        self.time_multiplier = time_multiplier

        # Interactive judge perturbation offsets
        self.temp_offset_c: float = 0.0
        self.rh_offset_pct: float = 0.0

        # VOC accumulation rate (Ohms dropped per simulated elapsed hour)
        self.gas_decay_per_hour: float = 120.0

    def set_perturbation(self, temp_offset: float = 0.0, rh_offset: float = 0.0):
        """Apply dynamic temperature or humidity shifts (e.g. from UI sliders)."""
        self.temp_offset_c = temp_offset
        self.rh_offset_pct = rh_offset

    def set_time_multiplier(self, multiplier: float):
        """Update simulation fast-forward factor."""
        self.time_multiplier = max(1.0, multiplier)

    def elapsed_simulated_hours(self) -> float:
        """Total simulated hours elapsed since start."""
        return (self.simulated_time - self.start_time).total_seconds() / 3600.0

    def step(self, real_dt_seconds: float = 1.0) -> AmbientTelemetry:
        """Advance simulation by `real_dt_seconds * time_multiplier` and generate next reading."""
        sim_dt_seconds = real_dt_seconds * self.time_multiplier
        self.simulated_time += timedelta(seconds=sim_dt_seconds)

        # Diurnal diurnal sinusoidal cycle based on time-of-day
        # Peak temperature at 15:00 (3 PM), minimum at 03:00 (3 AM)
        hour = self.simulated_time.hour + (self.simulated_time.minute / 60.0)
        diurnal_phase = (hour - 9.0) * (math.pi / 12.0)

        temp_oscillation = 3.5 * math.sin(diurnal_phase)
        rh_oscillation = -6.0 * math.sin(diurnal_phase)

        # Small sensor jitter
        noise_temp = random.uniform(-0.15, 0.15)
        noise_rh = random.uniform(-0.4, 0.4)
        noise_gas = random.uniform(-250.0, 250.0)

        # Calculate final readings with perturbation
        temp_c = round(self.base_temp_c + temp_oscillation + self.temp_offset_c + noise_temp, 2)
        rh_pct = round(max(30.0, min(98.0, self.base_rh_pct + rh_oscillation + self.rh_offset_pct + noise_rh)), 2)

        # Gas resistance drops as simulated fruit ages
        hours = self.elapsed_simulated_hours()
        gas_drop = min(30000.0, hours * self.gas_decay_per_hour)
        gas_res = round(max(5000.0, self.base_gas_res_ohm - gas_drop + noise_gas), 1)

        # Demo extension: CO2 ppm
        co2_ppm = round(450.0 + (temp_c - 20.0) * 15.0 + random.uniform(-10.0, 10.0), 1)

        return AmbientTelemetry(
            ts=self.simulated_time,
            temp_c=temp_c,
            rh_pct=rh_pct,
            gas_res_ohm=gas_res,
            co2_ppm=co2_ppm,
            source="simulated",
        )

    def generate_batch(self, count: int, real_dt_seconds: float = 1.0) -> list[AmbientTelemetry]:
        """Generate a series of successive simulated readings."""
        return [self.step(real_dt_seconds) for _ in range(count)]

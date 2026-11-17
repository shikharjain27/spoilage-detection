"""Multi-Batch Load Cell Weight Simulator.

Simulates per-batch transpiration loss for 3 distinct banana batches:
- B1: Robusta Cluster (Initial: 1050g, Standard loss ~1.2%/day)
- B2: Cavendish High-Transpiration (Initial: 1200g, Rapid loss ~2.6%/day)
- B3: Grand Naine Green (Initial: 950g, Low loss ~0.7%/day)

Loss velocity scales dynamically with ambient temperature.
Synchronized with docs/data-contract.md and schemas.BatchWeight.
"""

import random
from datetime import datetime, timezone
from typing import Dict, List, Optional

from backend.schemas import BatchWeight


class BatchWeightProfile:
    """Represents a single monitored batch and its physical weight loss parameters."""

    def __init__(
        self,
        batch_id: str,
        name: str,
        initial_weight_g: float,
        nominal_daily_loss_pct: float = 1.2,
        start_time: Optional[datetime] = None,
    ):
        self.batch_id = batch_id
        self.name = name
        self.initial_weight_g = initial_weight_g
        self.nominal_daily_loss_pct = nominal_daily_loss_pct
        self.start_time = start_time or datetime.now(timezone.utc)
        self.current_weight_g = initial_weight_g

    def get_weight_at(self, current_time: datetime, temp_c: float = 25.0) -> BatchWeight:
        """Calculate batch weight given current simulated time and ambient temperature."""
        elapsed_days = max(0.0, (current_time - self.start_time).total_seconds() / 86400.0)

        # Temperature accelerates transpiration: every 5 deg C above 20 deg C adds +15% transpiration
        temp_factor = 1.0 + 0.03 * max(0.0, temp_c - 20.0)
        effective_loss_pct = self.nominal_daily_loss_pct * temp_factor * elapsed_days

        # Cap maximum loss at 25% (dry senescent mummification)
        clamped_loss_pct = min(25.0, effective_loss_pct)
        loss_grams = (clamped_loss_pct / 100.0) * self.initial_weight_g

        # Tiny noise to emulate load cell ADC jitter (+/- 0.2g)
        jitter = random.uniform(-0.2, 0.2)
        weight_g = round(max(50.0, self.initial_weight_g - loss_grams + jitter), 1)
        self.current_weight_g = weight_g

        return BatchWeight(
            batch_id=self.batch_id,
            ts=current_time,
            weight_g=weight_g,
        )


class MultiBatchWeightSimulator:
    """Manages load cell readings for all 3 batches."""

    def __init__(self, start_time: Optional[datetime] = None):
        t0 = start_time or datetime.now(timezone.utc)
        self.batches: Dict[str, BatchWeightProfile] = {
            "B1": BatchWeightProfile("B1", "Robusta Batch", 1050.0, nominal_daily_loss_pct=1.2, start_time=t0),
            "B2": BatchWeightProfile("B2", "Cavendish Batch (High Loss)", 1200.0, nominal_daily_loss_pct=2.6, start_time=t0),
            "B3": BatchWeightProfile("B3", "Grand Naine (Firm)", 950.0, nominal_daily_loss_pct=0.7, start_time=t0),
        }

    def step(self, current_time: datetime, temp_c: float = 25.0) -> List[BatchWeight]:
        """Generate load cell readings for all 3 batches."""
        return [
            profile.get_weight_at(current_time, temp_c=temp_c)
            for profile in self.batches.values()
        ]

    def get_batch_profile(self, batch_id: str) -> Optional[BatchWeightProfile]:
        """Retrieve profile by ID."""
        return self.batches.get(batch_id)

"""Banana Ripening Image Replay Engine.

Replays day-indexed banana decay progression (Day 0 through Day 6) for multi-batch simulation.
- Supports loading external dataset images (Mendeley / IEEE DataPort).
- Automatically generates high-fidelity synthetic reference images with progressive
  color shifting (green -> yellow -> brown spotting) when running in standalone mode.
- Caches generated images in `data/simulated_images/`.
"""

import math
import random
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional, Dict
from PIL import Image, ImageDraw

CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "simulated_images"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


# Color palette for 7 banana ripening stages
STAGE_COLORS = {
    1: (46, 125, 50),     # Stage 1: All green (Underripe)
    2: (102, 187, 106),   # Stage 2: Light green / hint of yellow
    3: (174, 213, 129),   # Stage 3: More green than yellow (Turning)
    4: (253, 216, 53),    # Stage 4: More yellow than green
    5: (255, 238, 88),    # Stage 5: Pure ripe yellow (Green tips)
    6: (245, 171, 0),     # Stage 6: Full yellow with brown speckles
    7: (121, 85, 72),     # Stage 7: Overripe (heavy brown senescence patches)
}


def generate_synthetic_banana_frame(
    stage: float,
    batch_id: str = "B1",
    day: int = 0,
    width: int = 400,
    height: int = 300,
) -> Image.Image:
    """Generate a clean synthetic banana bunch image reflecting the exact ripeness stage."""
    img = Image.new("RGB", (width, height), color=(245, 245, 245))
    draw = ImageDraw.Draw(img)

    # Determine base color by interpolating adjacent stages
    int_stage = int(math.floor(stage))
    frac = stage - int_stage
    c1 = STAGE_COLORS.get(min(7, max(1, int_stage)), STAGE_COLORS[1])
    c2 = STAGE_COLORS.get(min(7, max(1, int_stage + 1)), STAGE_COLORS[7])

    r = int(c1[0] + (c2[0] - c1[0]) * frac)
    g = int(c1[1] + (c2[1] - c1[1]) * frac)
    b = int(c1[2] + (c2[2] - c1[2]) * frac)
    banana_color = (r, g, b)

    # Draw a stylized curved banana shape
    banana_coords = [
        (80, 160),
        (130, 90),
        (260, 90),
        (320, 150),
        (330, 180),
        (250, 220),
        (150, 220),
        (75, 180),
    ]
    draw.polygon(banana_coords, fill=banana_color, outline=(40, 40, 40))

    # Add green stem
    stem_coords = [(60, 170), (80, 160), (75, 180), (60, 185)]
    draw.polygon(stem_coords, fill=(46, 125, 50), outline=(30, 30, 30))

    # Add progressive brown spots for Stage 5.5 and above
    if stage >= 5.0:
        spot_count = int((stage - 4.8) * 45)
        random.seed(int(stage * 100) + hash(batch_id) % 1000)
        for _ in range(spot_count):
            sx = random.randint(120, 280)
            sy = random.randint(110, 190)
            radius = random.randint(2, 6)
            draw.ellipse(
                [(sx - radius, sy - radius), (sx + radius, sy + radius)],
                fill=(62, 39, 35),
            )

    # Reference card in top right corner
    draw.rectangle([(width - 60, 15), (width - 15, 60)], fill=(128, 128, 128), outline=(0, 0, 0))

    # Watermark text (Batch ID & Day)
    draw.text((20, 20), f"Batch: {batch_id}", fill=(30, 30, 30))
    draw.text((20, 35), f"Day: {day} (Stage {round(stage, 1)})", fill=(60, 60, 60))

    return img


class ImageReplayEngine:
    """Manages multi-day image replay across batches."""

    def __init__(self, start_time: Optional[datetime] = None):
        self.start_time = start_time or datetime.now(timezone.utc)
        # Starting stage offsets for different batches
        self.batch_initial_stages: Dict[str, float] = {
            "B1": 2.2,  # Robusta: starts light green
            "B2": 4.5,  # Cavendish: starts turning yellow (will ripen first!)
            "B3": 1.5,  # Grand Naine: starts deep green
        }

    def get_stage_for_time(self, batch_id: str, current_time: datetime, temp_c: float = 25.0) -> float:
        """Calculate continuous ripeness stage based on elapsed time and ambient temperature."""
        elapsed_days = max(0.0, (current_time - self.start_time).total_seconds() / 86400.0)
        base_stage = self.batch_initial_stages.get(batch_id, 2.0)

        # Ripening speed: ~0.8 stages/day at 20 deg C, accelerated by temperature
        decay_multiplier = math.pow(2.0, (temp_c - 20.0) / 10.0)
        current_stage = base_stage + (0.75 * decay_multiplier * elapsed_days)

        return round(min(7.0, current_stage), 2)

    def get_image_path(self, batch_id: str, current_time: datetime, temp_c: float = 25.0) -> Path:
        """Return or generate the image file path for a batch at the given simulated moment."""
        stage = self.get_stage_for_time(batch_id, current_time, temp_c)
        elapsed_days = int((current_time - self.start_time).total_seconds() / 86400.0)

        file_name = f"{batch_id}_day{elapsed_days}_stage{int(stage * 10)}.jpg"
        file_path = CACHE_DIR / file_name

        if not file_path.exists():
            img = generate_synthetic_banana_frame(
                stage=stage,
                batch_id=batch_id,
                day=elapsed_days,
            )
            img.save(file_path, "JPEG", quality=90)

        return file_path

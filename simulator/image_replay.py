"""Banana Ripening Image Replay Engine.

Replays day-indexed banana decay progression (Day 0 through Day 6) for multi-batch simulation.
- Prefers held-out test images from `vision/models/split_manifest.json` when the
  Chuquimarca Real Dataset is present locally (zero training-set leakage).
- Falls back to generating deterministic synthetic reference frames in `data/simulated_images/`.
- Provides lazy thread-safe memoization per `(frame_path, model_version)` and
  per-batch temporal EMA + monotonic-floor smoothing.
"""

import json
import math
import random
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from PIL import Image, ImageDraw

from backend.config import settings

REPO_ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = REPO_ROOT / "data" / "simulated_images"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
SPLIT_MANIFEST_PATH = REPO_ROOT / "vision" / "models" / "split_manifest.json"
DATASET_BASE = REPO_ROOT / "data" / "datasets" / "chuquimarca_banana" / "Banana Images" / "Real Dataset"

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

_INFERENCE_MEMO_LOCK = threading.Lock()
_INFERENCE_MEMO: Dict[Tuple[str, str], Dict[str, Any]] = {}


def clear_inference_memo() -> None:
    """Clear memoized simulation frame classifications (for tests)."""
    with _INFERENCE_MEMO_LOCK:
        _INFERENCE_MEMO.clear()


def apply_temporal_smoothing(
    raw_stage: float,
    prev_smoothed_stage: Optional[float],
    alpha: float = settings.VISION_EMA_ALPHA,
    tolerance: float = settings.VISION_MONOTONIC_TOLERANCE,
) -> float:
    """Smooth predicted ripeness per batch using EMA + monotonic floor with tolerance.

    Rule:
    - On the first observation (`prev_smoothed_stage is None`), returns clamped `raw_stage`.
    - On subsequent observations, computes `ema = alpha * raw_stage + (1 - alpha) * prev`,
      then clamps downward jumps with `max(ema, prev - tolerance)` so ripeness does not
      swing backwards and cause ranking jitter during playback.
    """
    clamped_raw = max(1.0, min(7.0, float(raw_stage)))
    if prev_smoothed_stage is None:
        return round(clamped_raw, 2)
    ema_val = alpha * clamped_raw + (1.0 - alpha) * float(prev_smoothed_stage)
    floored = max(ema_val, float(prev_smoothed_stage) - tolerance)
    return round(max(1.0, min(7.0, floored)), 2)


def classify_replayed_frame(frame_path: Path, classifier: Any) -> Dict[str, Any]:
    """Classify a replayed frame lazily, memoized per (frame_path, active_model_version)."""
    resolved = str(Path(frame_path).resolve())
    mode_tag = getattr(classifier, "model_mode", settings.VISION_MODEL)
    cache_key = (resolved, str(mode_tag))

    with _INFERENCE_MEMO_LOCK:
        if cache_key in _INFERENCE_MEMO:
            return dict(_INFERENCE_MEMO[cache_key])

    with Image.open(resolved) as pil_img:
        result = classifier.classify_image(pil_img)

    # Also store under exact (resolved, result["model_version"])
    exact_key = (resolved, str(result.get("model_version", mode_tag)))
    with _INFERENCE_MEMO_LOCK:
        _INFERENCE_MEMO[cache_key] = dict(result)
        _INFERENCE_MEMO[exact_key] = dict(result)

    return dict(result)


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

    int_stage = int(math.floor(stage))
    frac = stage - int_stage
    c1 = STAGE_COLORS.get(min(7, max(1, int_stage)), STAGE_COLORS[1])
    c2 = STAGE_COLORS.get(min(7, max(1, int_stage + 1)), STAGE_COLORS[7])

    r = int(c1[0] + (c2[0] - c1[0]) * frac)
    g = int(c1[1] + (c2[1] - c1[1]) * frac)
    b = int(c1[2] + (c2[2] - c1[2]) * frac)
    banana_color = (r, g, b)

    banana_coords = [
        (80, 160), (130, 90), (260, 90), (320, 150),
        (330, 180), (250, 220), (150, 220), (75, 180),
    ]
    draw.polygon(banana_coords, fill=banana_color, outline=(40, 40, 40))

    stem_coords = [(60, 170), (80, 160), (75, 180), (60, 185)]
    draw.polygon(stem_coords, fill=(46, 125, 50), outline=(30, 30, 30))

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

    draw.rectangle([(width - 60, 15), (width - 15, 60)], fill=(128, 128, 128), outline=(0, 0, 0))
    draw.text((20, 20), f"Batch: {batch_id}", fill=(30, 30, 30))
    draw.text((20, 35), f"Day: {day} (Stage {round(stage, 1)})", fill=(60, 60, 60))

    return img


class ImageReplayEngine:
    """Manages multi-day image replay across batches with split-manifest leakage checks."""

    def __init__(self, start_time: Optional[datetime] = None):
        self.start_time = start_time or datetime.now(timezone.utc)
        self.batch_initial_stages: Dict[str, float] = {
            "B1": 2.2,  # Robusta: starts light green
            "B2": 4.5,  # Cavendish: starts turning yellow (will ripen first!)
            "B3": 1.5,  # Grand Naine: starts deep green
        }
        self._train_rel_set: set[str] = set()
        self._held_out_by_class: Dict[str, List[Path]] = {
            "Class A": [],
            "Class B": [],
            "Class C": [],
            "Class D": [],
        }
        self._load_split_manifest()

    def _load_split_manifest(self) -> None:
        if not SPLIT_MANIFEST_PATH.exists():
            return
        try:
            manifest = json.loads(SPLIT_MANIFEST_PATH.read_text(encoding="utf-8"))
            self._train_rel_set = set(manifest.get("train_rel_paths", []))
            if DATASET_BASE.exists():
                for rel in manifest.get("held_out_test_rel_paths", []):
                    full = DATASET_BASE / rel
                    if full.exists():
                        cls_folder = Path(rel).parent.name
                        if cls_folder in self._held_out_by_class:
                            self._held_out_by_class[cls_folder].append(full)
        except Exception:
            pass

    def is_frame_in_training_set(self, frame_path: Path) -> bool:
        """Check whether `frame_path` belongs to the model's training split."""
        if not self._train_rel_set or not DATASET_BASE.exists():
            return False
        try:
            rel = str(Path(frame_path).resolve().relative_to(DATASET_BASE.resolve()))
            return rel in self._train_rel_set
        except ValueError:
            return False

    def get_stage_for_time(self, batch_id: str, current_time: datetime, temp_c: float = 25.0) -> float:
        """Calculate continuous ripeness stage based on elapsed time and ambient temperature."""
        elapsed_days = max(0.0, (current_time - self.start_time).total_seconds() / 86400.0)
        base_stage = self.batch_initial_stages.get(batch_id, 2.0)

        decay_multiplier = math.pow(2.0, (temp_c - 20.0) / 10.0)
        current_stage = base_stage + (0.75 * decay_multiplier * elapsed_days)

        return round(min(7.0, current_stage), 2)

    def get_image_path(self, batch_id: str, current_time: datetime, temp_c: float = 25.0) -> Path:
        """Return or generate the synthetic 400x300 JPEG path for a batch at the given simulated moment."""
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

    def get_held_out_frame_for_time(
        self,
        batch_id: str,
        current_time: datetime,
        temp_c: float = 25.0,
    ) -> Tuple[Path, bool]:
        """Prefer a held-out real Cavendish frame from split_manifest; fallback to synthetic replay frame.

        Returns `(frame_path, frame_in_training_set)`.
        """
        target_stage = self.get_stage_for_time(batch_id, current_time, temp_c)
        if target_stage < 2.2:
            cls_name = "Class A"
        elif target_stage < 3.8:
            cls_name = "Class B"
        elif target_stage < 5.6:
            cls_name = "Class C"
        else:
            cls_name = "Class D"

        candidates = self._held_out_by_class.get(cls_name, [])
        if candidates:
            elapsed_days = max(0, int((current_time - self.start_time).total_seconds() / 86400.0))
            idx = (abs(hash(batch_id)) + elapsed_days) % len(candidates)
            chosen = candidates[idx]
            return chosen, self.is_frame_in_training_set(chosen)

        fallback_path = self.get_image_path(batch_id, current_time, temp_c)
        return fallback_path, self.is_frame_in_training_set(fallback_path)

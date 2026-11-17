"""Banana Ripeness Vision Classifier.

Maps banana peel images to the standard 7-stage commercial ripening rubric:
- Stage 1: All green (Underripe)
- Stage 2: Light green
- Stage 3: Turning (More green than yellow)
- Stage 4: More yellow than green
- Stage 5: Pure yellow with green tips
- Stage 6: Full yellow with sugar spots
- Stage 7: Overripe (Brown senescence patches)

Employs colorimetric hue segmentation and brown spot area quantification.
"""

from typing import Dict, Any
import numpy as np
from PIL import Image

STAGE_LABELS = {
    1: "Stage 1: All Green (Underripe)",
    2: "Stage 2: Light Green (Trace Yellow)",
    3: "Stage 3: Turning (More Green than Yellow)",
    4: "Stage 4: More Yellow than Green",
    5: "Stage 5: Firm Ripe Yellow (Green Tips)",
    6: "Stage 6: Full Yellow (Sugar Spotting)",
    7: "Stage 7: Overripe (Senescent Brown)",
}


class BananaRipenessClassifier:
    """Classifies banana ripeness stage and detects brown spotting."""

    def classify_image(self, image: Image.Image) -> Dict[str, Any]:
        """Analyze image pixels and return continuous ripeness stage and metrics."""
        # Convert image to RGB then to HSV
        rgb_img = image.convert("RGB")
        hsv_img = rgb_img.convert("HSV")

        rgb_arr = np.array(rgb_img, dtype=np.float32) / 255.0
        hsv_arr = np.array(hsv_img, dtype=np.float32)

        # In PIL HSV: H in [0, 255], S in [0, 255], V in [0, 255]
        h = hsv_arr[:, :, 0] / 255.0
        s = hsv_arr[:, :, 1] / 255.0
        v = hsv_arr[:, :, 2] / 255.0

        # Mask fruit foreground (ignore neutral background)
        # Background is typically gray/white (low saturation or very bright/dark)
        foreground_mask = (s > 0.15) & (v > 0.15)
        total_fg_pixels = int(np.sum(foreground_mask))

        if total_fg_pixels < 50:
            # Fallback if no prominent foreground fruit detected
            return {
                "ripeness_stage": 2.5,
                "confidence": 0.50,
                "brown_spot_ratio": 0.0,
                "stage_label": STAGE_LABELS[2],
                "color_breakdown": {"green_ratio": 0.5, "yellow_ratio": 0.5, "brown_ratio": 0.0},
            }

        # Green hue range: H roughly in [0.18, 0.45] (approx 65 deg to 160 deg)
        green_mask = foreground_mask & (h >= 0.18) & (h <= 0.45) & (v > 0.20)
        # Yellow hue range: H roughly in [0.08, 0.18) (approx 30 deg to 65 deg)
        yellow_mask = foreground_mask & (h >= 0.08) & (h < 0.18) & (s > 0.25) & (v > 0.40)
        # Brown / Necrotic spots: low saturation or dark orange/brown
        brown_mask = foreground_mask & (
            ((h < 0.12) & (s > 0.20) & (v < 0.45)) |
            ((s < 0.35) & (v < 0.30))
        )

        n_green = float(np.sum(green_mask))
        n_yellow = float(np.sum(yellow_mask))
        n_brown = float(np.sum(brown_mask))

        green_ratio = n_green / total_fg_pixels
        yellow_ratio = n_yellow / total_fg_pixels
        brown_ratio = n_brown / total_fg_pixels

        # Calculate continuous stage
        if (n_green + n_yellow) > 0:
            yellow_fraction = n_yellow / (n_green + n_yellow)
        else:
            yellow_fraction = 0.5

        # Base progression from green (1.0) to pure yellow (5.2)
        base_stage = 1.0 + (4.2 * yellow_fraction)

        # Brown spot bonus: pushes stage from 5.2 up to 7.0
        # 15% brown spots reaches Stage 7
        brown_bonus = 1.8 * min(1.0, brown_ratio / 0.15)

        raw_stage = base_stage + brown_bonus
        final_stage = round(max(1.0, min(7.0, raw_stage)), 2)

        discrete_stage = int(round(final_stage))
        discrete_stage = max(1, min(7, discrete_stage))

        # Confidence metric based on sample clarity
        confidence = round(0.85 + 0.10 * min(1.0, total_fg_pixels / 5000.0), 2)

        return {
            "ripeness_stage": final_stage,
            "confidence": confidence,
            "brown_spot_ratio": round(brown_ratio, 3),
            "stage_label": STAGE_LABELS[discrete_stage],
            "color_breakdown": {
                "green_ratio": round(green_ratio, 2),
                "yellow_ratio": round(yellow_ratio, 2),
                "brown_ratio": round(brown_ratio, 2),
            },
        }

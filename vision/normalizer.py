"""Color Calibration & Lighting Normalizer using Reference Card.

Employs gray-card reference calibration to neutralize ambient color temperature shifts
(e.g. warm incandescent lamps vs fluorescent vs daylight) before ripeness classification.
"""

from typing import Tuple
import numpy as np
from PIL import Image


class LightingNormalizer:
    """Adjusts image white-balance and gain against an 18% gray reference card."""

    def __init__(self, target_gray_val: float = 128.0):
        self.target_gray_val = target_gray_val

    def compute_gains(self, ref_card_crop: Image.Image) -> Tuple[float, float, float]:
        """Compute R, G, B scaling gains from the reference card patch."""
        ref_arr = np.array(ref_card_crop.convert("RGB"), dtype=np.float32)
        if ref_arr.size == 0:
            return 1.0, 1.0, 1.0

        mean_r = float(np.mean(ref_arr[:, :, 0]))
        mean_g = float(np.mean(ref_arr[:, :, 1]))
        mean_b = float(np.mean(ref_arr[:, :, 2]))

        # Avoid divide-by-zero
        gain_r = self.target_gray_val / max(10.0, mean_r)
        gain_g = self.target_gray_val / max(10.0, mean_g)
        gain_b = self.target_gray_val / max(10.0, mean_b)

        # Clamp gains to sensible range [0.5, 2.0]
        gain_r = max(0.5, min(2.0, gain_r))
        gain_g = max(0.5, min(2.0, gain_g))
        gain_b = max(0.5, min(2.0, gain_b))

        return gain_r, gain_g, gain_b

    def normalize(self, batch_crop: Image.Image, gains: Tuple[float, float, float]) -> Image.Image:
        """Apply computed gains to normalize a batch crop."""
        gain_r, gain_g, gain_b = gains
        arr = np.array(batch_crop.convert("RGB"), dtype=np.float32)

        arr[:, :, 0] = np.clip(arr[:, :, 0] * gain_r, 0, 255)
        arr[:, :, 1] = np.clip(arr[:, :, 1] * gain_g, 0, 255)
        arr[:, :, 2] = np.clip(arr[:, :, 2] * gain_b, 0, 255)

        return Image.fromarray(arr.astype(np.uint8))

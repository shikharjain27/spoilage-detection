"""Color Calibration & Lighting Normalizer using Reference Card.

Employs gray-card reference calibration to neutralize ambient color temperature shifts
(e.g. warm incandescent lamps vs fluorescent vs daylight) before ripeness classification.
Includes highlight preservation so bright white tray backgrounds are not dimmed below
the foreground-mask luminance threshold (V > 0.88).
"""

from typing import Tuple
import numpy as np
from PIL import Image

from backend.config import settings


class LightingNormalizer:
    """Adjusts image white-balance and gain against an 18% gray reference card."""

    def __init__(
        self,
        target_gray_val: float = settings.LIGHTING_TARGET_GRAY_VAL,
        preserve_highlights: bool = settings.LIGHTING_PRESERVE_HIGHLIGHTS,
    ):
        self.target_gray_val = target_gray_val
        self.preserve_highlights = preserve_highlights

    def compute_gains(self, ref_card_crop: Image.Image) -> Tuple[float, float, float]:
        """Compute R, G, B scaling gains from the reference card patch."""
        ref_arr = np.array(ref_card_crop.convert("RGB"), dtype=np.float32)
        if ref_arr.size == 0:
            return 1.0, 1.0, 1.0

        mean_r = float(np.mean(ref_arr[:, :, 0]))
        mean_g = float(np.mean(ref_arr[:, :, 1]))
        mean_b = float(np.mean(ref_arr[:, :, 2]))

        # Preserve bright highlights so white tray backgrounds are not dimmed below V=0.88
        mean_luma = (mean_r + mean_g + mean_b) / 3.0
        effective_target = (
            max(self.target_gray_val, mean_luma)
            if self.preserve_highlights
            else self.target_gray_val
        )

        # Avoid divide-by-zero
        gain_r = effective_target / max(10.0, mean_r)
        gain_g = effective_target / max(10.0, mean_g)
        gain_b = effective_target / max(10.0, mean_b)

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

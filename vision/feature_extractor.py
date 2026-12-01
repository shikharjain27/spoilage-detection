"""Shared Feature Extraction for Banana Ripeness Classification.

Adapted from GouravS-07/banana-spoilage-prototype (`app/services/vision_feature_extractor.py`),
used with permission from the repository author (see THIRD_PARTY.md).

Extracts 12 explainable HSV color distribution and morphological dark-spot features
with mathematical RGB-to-HSV conversion to degrees [0, 360) and background masking.
Used identically across training/evaluation in vision/evaluate_baseline.py and inference.
"""

from pathlib import Path
from typing import Dict, Tuple, Union
import numpy as np
from PIL import Image

FEATURE_NAMES = [
    "mean_h", "std_h",
    "mean_s", "std_s",
    "mean_v", "std_v",
    "green_ratio", "yellow_ratio", "brown_ratio",
    "dark_spot_ratio", "bright_ratio", "green_to_yellow",
]


def _rgb_to_hsv_and_foreground_mask(
    img_input: Union[str, Path, Image.Image],
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Convert image to degree-scale HSV arrays and compute studio-background foreground mask."""
    if isinstance(img_input, (str, Path)):
        img = Image.open(str(img_input)).convert("RGB")
    elif isinstance(img_input, Image.Image):
        img = img_input.convert("RGB")
    else:
        raise ValueError(f"Unsupported image input type: {type(img_input)}")

    arr = np.array(img, dtype=np.float32) / 255.0
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    df = mx - mn

    v = mx
    s = np.zeros_like(mx)
    mask_nz = mx > 0
    s[mask_nz] = df[mask_nz] / mx[mask_nz]

    h = np.zeros_like(mx)
    rc = (mx - r) / (df + 1e-7)
    gc = (mx - g) / (df + 1e-7)
    bc = (mx - b) / (df + 1e-7)

    mask_r = (r == mx) & (df > 0)
    mask_g = (g == mx) & (df > 0)
    mask_b = (b == mx) & (df > 0)

    h[mask_r] = (bc[mask_r] - gc[mask_r]) * 60.0
    h[mask_g] = (2.0 + rc[mask_g] - bc[mask_g]) * 60.0
    h[mask_b] = (4.0 + gc[mask_b] - rc[mask_b]) * 60.0
    h = h % 360.0

    # Studio white/bright-gray background filter from original implementation
    fg = ~((v > 0.88) & (s < 0.15))
    if int(np.sum(fg)) < 50:
        fg = np.ones_like(v, dtype=bool)

    return h, s, v, fg


def inspect_foreground_mask(img_input: Union[str, Path, Image.Image]) -> Dict[str, float]:
    """Return foreground mask coverage statistics for domain-shift diagnostics."""
    _, s, v, fg = _rgb_to_hsv_and_foreground_mask(img_input)
    raw_fg = ~((v > 0.88) & (s < 0.15))
    total_px = int(v.size)
    raw_fg_px = int(np.sum(raw_fg))
    return {
        "total_pixels": float(total_px),
        "raw_fg_pixels": float(raw_fg_px),
        "fg_fraction": float(raw_fg_px / total_px) if total_px > 0 else 0.0,
        "used_fallback_full_frame": float(raw_fg_px < 50),
    }


def extract_features_from_image(img_input: Union[str, Path, Image.Image]) -> np.ndarray:
    """Extract 12 explainable HSV color and dark-spot morphological features from an image."""
    h, s, v, fg = _rgb_to_hsv_and_foreground_mask(img_input)

    h_fg = h[fg]
    s_fg = s[fg]
    v_fg = v[fg]

    mean_h = float(np.mean(h_fg))
    std_h = float(np.std(h_fg))
    mean_s = float(np.mean(s_fg))
    std_s = float(np.std(s_fg))
    mean_v = float(np.mean(v_fg))
    std_v = float(np.std(v_fg))

    green_ratio = float(np.mean((h_fg >= 60.0) & (h_fg <= 140.0)))
    yellow_ratio = float(np.mean((h_fg >= 25.0) & (h_fg < 60.0)))
    brown_ratio = float(np.mean((h_fg < 25.0) | (h_fg >= 330.0)))
    dark_spot_ratio = float(np.mean(v_fg < 0.35))
    bright_ratio = float(np.mean(v_fg > 0.85))
    green_to_yellow = float(green_ratio / (yellow_ratio + 1e-5))

    return np.array(
        [
            mean_h, std_h,
            mean_s, std_s,
            mean_v, std_v,
            green_ratio, yellow_ratio, brown_ratio,
            dark_spot_ratio, bright_ratio, green_to_yellow,
        ],
        dtype=np.float32,
    )

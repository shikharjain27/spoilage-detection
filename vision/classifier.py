"""Banana Ripeness Vision Classifier (RF Primary + HSV Heuristic Fallback).

Color-feature Random Forest inference pattern adapted from
GouravS-07/banana-spoilage-prototype (`app/services/vision_service.py`),
used with permission (see THIRD_PARTY.md).

Maps banana peel images to the standard 7-stage commercial ripening rubric:
- Stage 1: All green (Underripe)
- Stage 2: Light green
- Stage 3: Turning (More green than yellow)
- Stage 4: More yellow than green
- Stage 5: Pure yellow with green tips
- Stage 6: Full yellow with sugar spots
- Stage 7: Overripe (Brown senescence patches)
"""

import logging
import threading
from pathlib import Path
from typing import Any, Dict, Optional
import joblib
import numpy as np
import sklearn
from PIL import Image

from backend.config import settings
from vision.feature_extractor import extract_features_from_image

logger = logging.getLogger("vision_classifier")

STAGE_LABELS = {
    1: "Stage 1: All Green (Underripe)",
    2: "Stage 2: Light Green (Trace Yellow)",
    3: "Stage 3: Turning (More Green than Yellow)",
    4: "Stage 4: More Yellow than Green",
    5: "Stage 5: Firm Ripe Yellow (Green Tips)",
    6: "Stage 6: Full Yellow (Sugar Spotting)",
    7: "Stage 7: Overripe (Senescent Brown)",
}

# Only load artifacts committed inside our own repository (never user-supplied paths)
DEFAULT_RF_ARTIFACT_PATH = Path(__file__).resolve().parent / "models" / "rf_cavendish_v1.joblib"
HSV_FALLBACK_VERSION = "hsv-heuristic-v0"

_MODEL_LOCK = threading.Lock()
_CACHED_ARTIFACT: Optional[Dict[str, Any]] = None
_ARTIFACT_LOAD_FAILED = False
_FALLBACK_WARNED = False


def reset_model_cache() -> None:
    """Reset lazy model cache (for testing)."""
    global _CACHED_ARTIFACT, _ARTIFACT_LOAD_FAILED, _FALLBACK_WARNED
    with _MODEL_LOCK:
        _CACHED_ARTIFACT = None
        _ARTIFACT_LOAD_FAILED = False
        _FALLBACK_WARNED = False


def _warn_fallback_once(reason: str) -> None:
    global _FALLBACK_WARNED
    if not _FALLBACK_WARNED:
        logger.warning("Falling back to %s: %s", HSV_FALLBACK_VERSION, reason)
        _FALLBACK_WARNED = True


def load_rf_artifact(artifact_path: Path = DEFAULT_RF_ARTIFACT_PATH) -> Optional[Dict[str, Any]]:
    """Lazily load and verify the committed RF model artifact once (thread-safe)."""
    global _CACHED_ARTIFACT, _ARTIFACT_LOAD_FAILED

    if _CACHED_ARTIFACT is not None:
        return _CACHED_ARTIFACT
    if _ARTIFACT_LOAD_FAILED:
        return None

    with _MODEL_LOCK:
        if _CACHED_ARTIFACT is not None:
            return _CACHED_ARTIFACT
        if _ARTIFACT_LOAD_FAILED:
            return None

        # Pickle safety: strictly constrain to committed repo artifact directory
        resolved = artifact_path.resolve()
        models_dir = (Path(__file__).resolve().parent / "models").resolve()
        if models_dir not in resolved.parents and resolved.parent != models_dir:
            _ARTIFACT_LOAD_FAILED = True
            _warn_fallback_once(f"Refused untrusted artifact path outside {models_dir}")
            return None

        if not resolved.exists():
            _ARTIFACT_LOAD_FAILED = True
            _warn_fallback_once(f"Model artifact missing at {resolved}")
            return None

        try:
            bundle = joblib.load(resolved)
            expected_sk = bundle.get("sklearn_version")
            if expected_sk and expected_sk != sklearn.__version__:
                raise RuntimeError(
                    f"scikit-learn version mismatch: artifact trained on {expected_sk}, "
                    f"runtime has {sklearn.__version__}"
                )
            if "model" not in bundle or "class_codes" not in bundle:
                raise RuntimeError("Invalid model artifact bundle structure")
            _CACHED_ARTIFACT = bundle
            logger.info("Loaded vision RF artifact %s (%s)", bundle.get("model_version"), resolved)
            return _CACHED_ARTIFACT
        except Exception as exc:
            _ARTIFACT_LOAD_FAILED = True
            _warn_fallback_once(str(exc))
            return None


class BananaRipenessClassifier:
    """Classifies banana ripeness stage (RF primary + HSV heuristic fallback)."""

    def __init__(
        self,
        model_mode: Optional[str] = None,
        artifact_path: Path = DEFAULT_RF_ARTIFACT_PATH,
    ):
        self.model_mode = (model_mode or settings.VISION_MODEL).lower()
        self.artifact_path = artifact_path

    def _classify_hsv_heuristic(
        self,
        image: Image.Image,
        inference_source: str = "heuristic_fallback",
    ) -> Dict[str, Any]:
        """Deterministic HSV color segmentation & brown spot area fallback."""
        rgb_img = image.convert("RGB")
        hsv_img = rgb_img.convert("HSV")
        hsv_arr = np.array(hsv_img, dtype=np.float32)

        h = hsv_arr[:, :, 0] / 255.0
        s = hsv_arr[:, :, 1] / 255.0
        v = hsv_arr[:, :, 2] / 255.0

        foreground_mask = (s > 0.15) & (v > 0.15)
        total_fg_pixels = int(np.sum(foreground_mask))

        if total_fg_pixels < 50:
            return {
                "ripeness_stage": 2.5,
                "confidence": 0.50,
                "confidence_label": "heuristic_pixel_coverage",
                "model_version": HSV_FALLBACK_VERSION,
                "inference_source": inference_source,
                "is_mock_inference": False,
                "top_class": None,
                "top_class_prob": None,
                "stage_uncertainty": None,
                "brown_spot_ratio": 0.0,
                "stage_label": STAGE_LABELS[2],
                "color_breakdown": {"green_ratio": 0.5, "yellow_ratio": 0.5, "brown_ratio": 0.0},
            }

        green_mask = foreground_mask & (h >= 0.18) & (h <= 0.45) & (v > 0.20)
        yellow_mask = foreground_mask & (h >= 0.08) & (h < 0.18) & (s > 0.25) & (v > 0.40)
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

        if (n_green + n_yellow) > 0:
            yellow_fraction = n_yellow / (n_green + n_yellow)
        else:
            yellow_fraction = 0.5

        base_stage = 1.0 + (4.2 * yellow_fraction)
        brown_bonus = 1.8 * min(1.0, brown_ratio / 0.15)
        final_stage = round(max(1.0, min(7.0, base_stage + brown_bonus)), 2)

        discrete_stage = max(1, min(7, int(round(final_stage))))
        confidence = round(0.85 + 0.10 * min(1.0, total_fg_pixels / 5000.0), 2)

        return {
            "ripeness_stage": final_stage,
            "confidence": confidence,
            "confidence_label": "heuristic_pixel_coverage",
            "model_version": HSV_FALLBACK_VERSION,
            "inference_source": inference_source,
            "is_mock_inference": False,
            "top_class": None,
            "top_class_prob": None,
            "stage_uncertainty": None,
            "brown_spot_ratio": round(brown_ratio, 3),
            "stage_label": STAGE_LABELS[discrete_stage],
            "color_breakdown": {
                "green_ratio": round(green_ratio, 2),
                "yellow_ratio": round(yellow_ratio, 2),
                "brown_ratio": round(brown_ratio, 2),
            },
        }

    def classify_image(self, image: Image.Image) -> Dict[str, Any]:
        """Classify banana ripeness stage using RF primary (if enabled) or HSV fallback."""
        if self.model_mode == "hsv":
            return self._classify_hsv_heuristic(image, inference_source="heuristic_fallback")

        bundle = load_rf_artifact(self.artifact_path)
        if bundle is None:
            return self._classify_hsv_heuristic(image, inference_source="heuristic_fallback")

        try:
            model = bundle["model"]
            class_codes = bundle["class_codes"]
            anchors = np.array(
                [settings.VISION_CLASS_ANCHORS[c] for c in class_codes],
                dtype=np.float32,
            )

            feats = extract_features_from_image(image)
            probs = model.predict_proba(feats.reshape(1, -1))[0]

            expected_stage = float(np.dot(probs, anchors))
            top_idx = int(np.argmax(probs))
            top_class = class_codes[top_idx]
            top_class_prob = round(float(probs[top_idx]), 3)
            stage_uncertainty = round(
                float(np.sqrt(np.dot(probs, (anchors - expected_stage) ** 2))),
                3,
            )

            green_ratio = float(feats[6])
            yellow_ratio = float(feats[7])
            brown_ratio = float(feats[8])
            dark_spot_ratio = float(feats[9])

            # Apply brown-spot nuance only when OVER_RIPE is argmax, bounded into [6.0, 7.0]
            if top_class == "OVER_RIPE":
                nudge = 0.5 * min(1.0, dark_spot_ratio / 0.15)
                final_stage = min(7.0, max(6.0, expected_stage + nudge))
            else:
                final_stage = expected_stage

            final_stage = round(max(1.0, min(7.0, final_stage)), 2)
            discrete_stage = max(1, min(7, int(round(final_stage))))

            return {
                "ripeness_stage": final_stage,
                "confidence": top_class_prob,
                "confidence_label": "uncalibrated_model_agreement",
                "model_version": bundle.get("model_version", "color-rf-cavendish-v1"),
                "inference_source": "model",
                "is_mock_inference": False,
                "top_class": top_class,
                "top_class_prob": top_class_prob,
                "stage_uncertainty": stage_uncertainty,
                "brown_spot_ratio": round(dark_spot_ratio, 3),
                "stage_label": STAGE_LABELS[discrete_stage],
                "color_breakdown": {
                    "green_ratio": round(green_ratio, 2),
                    "yellow_ratio": round(yellow_ratio, 2),
                    "brown_ratio": round(brown_ratio, 2),
                },
            }
        except Exception as exc:
            _warn_fallback_once(f"RF inference failed: {exc}")
            return self._classify_hsv_heuristic(image, inference_source="heuristic_fallback")

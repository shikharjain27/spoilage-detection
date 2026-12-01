"""Phase 0 tests for ported HSV/spot feature extractor and grouped-split model artifact."""

import json
from pathlib import Path
import joblib
import numpy as np
from PIL import Image

from vision.feature_extractor import FEATURE_NAMES, extract_features_from_image, inspect_foreground_mask

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_feature_extractor_shape_and_bounds():
    img = Image.new("RGB", (224, 224), color=(245, 245, 245))
    arr = np.array(img)
    arr[40:180, 40:180] = (255, 215, 20)
    feats = extract_features_from_image(Image.fromarray(arr))

    assert isinstance(feats, np.ndarray)
    assert feats.shape == (len(FEATURE_NAMES),)
    assert feats.dtype == np.float32
    # Mean hue should lie in banana yellow range [25, 65] degrees
    assert 25.0 <= feats[0] <= 65.0
    # Yellow ratio should dominate
    assert feats[7] > 0.70

    stats = inspect_foreground_mask(Image.fromarray(arr))
    assert 0.30 <= stats["fg_fraction"] <= 0.50
    assert stats["used_fallback_full_frame"] == 0.0


def test_local_rf_artifact_and_zero_leakage_manifest():
    artifact_path = REPO_ROOT / "vision" / "models" / "rf_cavendish_v1.joblib"
    manifest_path = REPO_ROOT / "vision" / "models" / "split_manifest.json"

    assert artifact_path.exists()
    assert manifest_path.exists()

    bundle = joblib.load(artifact_path)
    assert bundle["feature_names"] == FEATURE_NAMES
    assert bundle["class_codes"] == ["UNDER_RIPE", "HALF_RIPE", "RIPE", "OVER_RIPE"]
    assert bundle["sklearn_version"] == "1.8.0"

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    train_set = set(manifest["train_rel_paths"])
    val_set = set(manifest["val_rel_paths"])
    test_set = set(manifest["held_out_test_rel_paths"])
    assert len(train_set & test_set) == 0
    assert len(train_set & val_set) == 0
    assert len(val_set & test_set) == 0

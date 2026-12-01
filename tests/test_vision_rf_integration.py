"""Phase 3 tests: RF primary + HSV fallback, version-mismatch/pickle safety, and white-bg normalizer."""

import io
from pathlib import Path
import joblib
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from backend.app import app
from backend.database import Base, engine, SessionLocal
from backend import crud
from vision import classifier as clf_mod
from vision.classifier import BananaRipenessClassifier, HSV_FALLBACK_VERSION, reset_model_cache
from vision.cropper import MultiBatchCropper
from vision.feature_extractor import inspect_foreground_mask
from vision.normalizer import LightingNormalizer


@pytest.fixture(autouse=True)
def setup_clean():
    reset_model_cache()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        crud.create_batch(db, "B1", "Robusta Batch", 1050.0, "simulated")
        crud.create_batch(db, "B2", "Cavendish Batch", 1200.0, "simulated")
        crud.create_batch(db, "B3", "Grand Naine", 950.0, "simulated")
    finally:
        db.close()
    yield
    reset_model_cache()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_rf_primary_outputs_and_uncertainty():
    img = Image.new("RGB", (224, 224), color=(245, 245, 245))
    draw = ImageDraw.Draw(img)
    draw.polygon([(40, 110), (80, 50), (170, 50), (190, 110), (170, 160), (80, 160)], fill=(250, 215, 30))

    clf = BananaRipenessClassifier(model_mode="rf")
    res = clf.classify_image(img)

    assert res["model_version"] == "color-rf-cavendish-v1"
    assert res["inference_source"] == "model"
    assert res["confidence_label"] == "uncalibrated_model_agreement"
    assert res["is_mock_inference"] is False
    assert res["top_class"] in ("UNDER_RIPE", "HALF_RIPE", "RIPE", "OVER_RIPE")
    assert 0.0 <= res["top_class_prob"] <= 1.0
    assert res["stage_uncertainty"] >= 0.0
    assert 1.0 <= res["ripeness_stage"] <= 7.0


def test_hsv_mode_and_missing_artifact_fallback(tmp_path):
    img = Image.new("RGB", (200, 200), color=(245, 245, 245))
    draw = ImageDraw.Draw(img)
    draw.rectangle([(40, 40), (160, 160)], fill=(255, 220, 30))

    # Explicit HSV mode
    clf_hsv = BananaRipenessClassifier(model_mode="hsv")
    r_hsv = clf_hsv.classify_image(img)
    assert r_hsv["model_version"] == HSV_FALLBACK_VERSION
    assert r_hsv["inference_source"] == "heuristic_fallback"

    # Missing artifact inside models dir -> fallback
    missing = Path(__file__).resolve().parent.parent / "vision" / "models" / "does_not_exist.joblib"
    reset_model_cache()
    clf_miss = BananaRipenessClassifier(model_mode="rf", artifact_path=missing)
    r_miss = clf_miss.classify_image(img)
    assert r_miss["model_version"] == HSV_FALLBACK_VERSION
    assert r_miss["inference_source"] == "heuristic_fallback"

    # Untrusted path outside vision/models/ -> refused cleanly (pickle safety)
    outside = tmp_path / "untrusted.joblib"
    outside.write_bytes(b"not_a_real_model")
    reset_model_cache()
    clf_out = BananaRipenessClassifier(model_mode="rf", artifact_path=outside)
    r_out = clf_out.classify_image(img)
    assert r_out["model_version"] == HSV_FALLBACK_VERSION
    assert r_out["inference_source"] == "heuristic_fallback"


def test_sklearn_version_mismatch_fallback(monkeypatch):
    reset_model_cache()
    orig_load = joblib.load

    def fake_load(path):
        bundle = orig_load(path)
        bundle = dict(bundle)
        bundle["sklearn_version"] = "0.0.1-mismatch"
        return bundle

    monkeypatch.setattr(clf_mod.joblib, "load", fake_load)

    img = Image.new("RGB", (200, 200), color=(245, 245, 245))
    draw = ImageDraw.Draw(img)
    draw.rectangle([(40, 40), (160, 160)], fill=(46, 125, 50))

    clf = BananaRipenessClassifier(model_mode="rf")
    res = clf.classify_image(img)
    assert res["model_version"] == HSV_FALLBACK_VERSION
    assert res["inference_source"] == "heuristic_fallback"


def test_lighting_normalizer_preserves_white_tray_background():
    """Verify white tray background stays above V=0.88 even when REF overlaps bright area."""
    comp = Image.new("RGB", (1200, 800), color=(240, 240, 240))
    draw = ImageDraw.Draw(comp)
    # Gray card inside REF region, surrounded by white background (mean > 128)
    draw.rectangle([(1020, 45), (1120, 130)], fill=(128, 128, 128))
    # Yellow banana inside B1 ROI (occupying part of crop so white tray stays visible)
    draw.rectangle([(140, 260), (320, 560)], fill=(250, 220, 35))

    cropper = MultiBatchCropper()
    normalizer = LightingNormalizer()
    crops = cropper.crop_frame(comp)
    gains = normalizer.compute_gains(crops["REF"])
    norm_b1 = normalizer.normalize(crops["B1"], gains)

    stats = inspect_foreground_mask(norm_b1)
    # White background must be masked out cleanly (fg_fraction < 0.50, not 1.0!)
    assert stats["fg_fraction"] < 0.50


def test_upload_endpoints_expose_vision_provenance(client):
    buf = io.BytesIO()
    im = Image.new("RGB", (200, 200), color=(245, 245, 245))
    ImageDraw.Draw(im).rectangle([(40, 40), (160, 160)], fill=(250, 220, 35))
    im.save(buf, format="JPEG")
    buf.seek(0)

    res = client.post("/upload/B1", files={"image": ("banana.jpg", buf, "image/jpeg")})
    assert res.status_code == 200
    data = res.json()
    assert data["model_version"] == "color-rf-cavendish-v1"
    assert data["inference_source"] == "model"
    assert data["confidence_label"] == "uncalibrated_model_agreement"
    assert data["is_mock_inference"] is False
    assert data["top_class_prob"] is not None
    assert data["stage_uncertainty"] is not None

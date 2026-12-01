"""Phase 4 tests: real vision inference in /api/simulation/step, memoization, leakage check, and smoothing."""

import json
from datetime import datetime, timezone
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from backend.app import app, image_replay, vision_classifier
from backend.database import Base, engine, SessionLocal
from backend import crud
from simulator.image_replay import (
    DATASET_BASE,
    SPLIT_MANIFEST_PATH,
    apply_temporal_smoothing,
    classify_replayed_frame,
    clear_inference_memo,
)


@pytest.fixture(autouse=True)
def setup_clean():
    clear_inference_memo()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        db.query(crud.models.NotificationLog).delete()
        db.query(crud.models.Prediction).delete()
        db.query(crud.models.VisionAssessment).delete()
        db.query(crud.models.WeightReading).delete()
        db.query(crud.models.AmbientTelemetry).delete()
        db.commit()
        crud.create_batch(db, "B1", "Robusta Batch", 1050.0, "simulated")
        crud.create_batch(db, "B2", "Cavendish Batch", 1200.0, "simulated")
        crud.create_batch(db, "B3", "Grand Naine", 950.0, "simulated")
    finally:
        db.close()
    yield
    clear_inference_memo()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_simulation_frame_memoization(monkeypatch):
    calls = {"count": 0}
    orig_classify = vision_classifier.classify_image

    def counted_classify(img):
        calls["count"] += 1
        return orig_classify(img)

    monkeypatch.setattr(vision_classifier, "classify_image", counted_classify)

    frame_path, _ = image_replay.get_held_out_frame_for_time("B1", datetime.now(timezone.utc), temp_c=25.0)
    r1 = classify_replayed_frame(frame_path, vision_classifier)
    r2 = classify_replayed_frame(frame_path, vision_classifier)
    r3 = classify_replayed_frame(frame_path, vision_classifier)

    assert calls["count"] == 1
    assert r1["ripeness_stage"] == r2["ripeness_stage"] == r3["ripeness_stage"]


def test_temporal_smoothing_monotonic_floor():
    # First reading initializes directly
    s0 = apply_temporal_smoothing(4.5, None)
    assert s0 == 4.5

    # Sharp noisy drop should be bounded by prev - tolerance (0.3)
    s1 = apply_temporal_smoothing(2.0, prev_smoothed_stage=4.5, alpha=0.6, tolerance=0.3)
    assert s1 == 4.2  # max(0.6*2.0 + 0.4*4.5 = 3.0, 4.5 - 0.3 = 4.2)

    # Forward progression advances smoothly
    s2 = apply_temporal_smoothing(6.0, prev_smoothed_stage=4.5, alpha=0.6, tolerance=0.3)
    assert s2 == 5.4


def test_split_manifest_leakage_flag():
    frame_path, in_train = image_replay.get_held_out_frame_for_time("B2", datetime.now(timezone.utc), temp_c=25.0)
    assert frame_path.exists()
    assert in_train is False

    if SPLIT_MANIFEST_PATH.exists() and DATASET_BASE.exists():
        manifest = json.loads(SPLIT_MANIFEST_PATH.read_text(encoding="utf-8"))
        sample_train = DATASET_BASE / manifest["train_rel_paths"][0]
        if sample_train.exists():
            assert image_replay.is_frame_in_training_set(sample_train) is True


def test_simulation_step_real_inference_and_missing_frame_fallback(client, monkeypatch):
    # 1. Normal step uses real RF inference
    res = client.post("/api/simulation/step")
    assert res.status_code == 200
    data = res.json()
    assert "vision_meta" in data
    for b_id in ("B1", "B2", "B3"):
        vm = data["vision_meta"][b_id]
        assert vm["model_version"] == "color-rf-cavendish-v1"
        assert vm["inference_source"] == "model"
        assert vm["frame_in_training_set"] is False
        assert 1.0 <= vm["ripeness_stage_raw"] <= 7.0
        assert 1.0 <= vm["ripeness_stage"] <= 7.0

    # 2. Missing frame fallback uses dataset_label
    monkeypatch.setattr(
        image_replay,
        "get_held_out_frame_for_time",
        lambda batch_id, t, temp_c=25.0: (Path("/tmp/does_not_exist_frame.jpg"), False),
    )
    res_fb = client.post("/api/simulation/step")
    assert res_fb.status_code == 200
    fb_data = res_fb.json()
    for b_id in ("B1", "B2", "B3"):
        assert fb_data["vision_meta"][b_id]["inference_source"] == "dataset_label"
        assert fb_data["vision_meta"][b_id]["model_version"] == "dataset-replay-schedule"

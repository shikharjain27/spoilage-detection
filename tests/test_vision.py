"""Unit tests for Phase 8: Vision Pipeline & Multi-Batch Crop Segmentation."""

import io
from pathlib import Path
import pytest
from PIL import Image, ImageDraw
from fastapi.testclient import TestClient

from vision.cropper import MultiBatchCropper
from vision.normalizer import LightingNormalizer
from vision.classifier import BananaRipenessClassifier
from backend.app import app
from backend.database import Base, engine, SessionLocal
from backend import crud


@pytest.fixture(autouse=True)
def setup_test_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        crud.create_batch(db, "B1", "Robusta", 1000.0, "simulated")
        crud.create_batch(db, "B2", "Cavendish", 1000.0, "simulated")
        crud.create_batch(db, "B3", "Grand Naine", 1000.0, "simulated")
    finally:
        db.close()
    yield


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_multi_batch_cropper():
    """Verify cropping of wide overhead composite image into 3 batches + reference card."""
    wide_img = Image.new("RGB", (1200, 800), color=(240, 240, 240))
    cropper = MultiBatchCropper()
    crops = cropper.crop_frame(wide_img)

    assert "B1" in crops
    assert "B2" in crops
    assert "B3" in crops
    assert "REF" in crops

    # Check that crops have valid dimensions
    assert crops["B1"].size[0] > 100 and crops["B1"].size[1] > 100
    assert crops["B2"].size[0] > 100 and crops["B2"].size[1] > 100
    assert crops["B3"].size[0] > 100 and crops["B3"].size[1] > 100
    assert crops["REF"].size[0] > 20 and crops["REF"].size[1] > 20


def test_lighting_normalizer():
    """Verify gray-card white-balance gain calculation and normalization."""
    # Create reference card with warm color cast (more red than blue)
    ref_card = Image.new("RGB", (50, 50), color=(150, 120, 100))
    normalizer = LightingNormalizer(target_gray_val=128.0)

    gains = normalizer.compute_gains(ref_card)
    gain_r, gain_g, gain_b = gains

    # Since red was 150 > 128, gain_r should be < 1.0 to reduce red
    # Since blue was 100 < 128, gain_b should be > 1.0 to boost blue
    assert gain_r < 1.0
    assert gain_b > 1.0

    # Normalize a test patch
    test_patch = Image.new("RGB", (100, 100), color=(150, 120, 100))
    normalized = normalizer.normalize(test_patch, gains)
    norm_arr = list(normalized.getpixel((50, 50)))

    # Colors should now be much closer to neutral gray (128, 128, 128)
    assert abs(norm_arr[0] - 128) <= 5
    assert abs(norm_arr[1] - 128) <= 5
    assert abs(norm_arr[2] - 128) <= 5


def test_classifier_green_stage():
    """Verify that an underripe green banana image classifies into Stage 1–2."""
    img = Image.new("RGB", (200, 200), color=(240, 240, 240))
    draw = ImageDraw.Draw(img)
    # Draw green banana shape
    draw.polygon([(40, 100), (80, 50), (160, 50), (180, 100), (160, 140), (80, 140)], fill=(46, 125, 50))

    classifier = BananaRipenessClassifier()
    result = classifier.classify_image(img)

    assert result["ripeness_stage"] <= 3.0
    assert result["color_breakdown"]["green_ratio"] > 0.4
    assert result["brown_spot_ratio"] == 0.0


def test_classifier_yellow_stage():
    """Verify that a ripe yellow banana image classifies into Stage 4–5."""
    img = Image.new("RGB", (200, 200), color=(240, 240, 240))
    draw = ImageDraw.Draw(img)
    # Draw ripe yellow banana shape
    draw.polygon([(40, 100), (80, 50), (160, 50), (180, 100), (160, 140), (80, 140)], fill=(255, 220, 30))

    classifier = BananaRipenessClassifier()
    result = classifier.classify_image(img)

    assert result["ripeness_stage"] >= 4.0
    assert result["color_breakdown"]["yellow_ratio"] > 0.5


def test_classifier_spotted_overripe_stage():
    """Verify that a yellow banana with brown spots classifies into Stage 6–7."""
    img = Image.new("RGB", (200, 200), color=(240, 240, 240))
    draw = ImageDraw.Draw(img)
    # Draw yellow banana
    draw.polygon([(40, 100), (80, 50), (160, 50), (180, 100), (160, 140), (80, 140)], fill=(245, 200, 30))

    # Add dark brown spots
    for cx, cy in [(80, 80), (100, 90), (120, 80), (140, 100), (90, 110), (130, 110), (110, 70), (150, 70)]:
        draw.ellipse([(cx - 8, cy - 8), (cx + 8, cy + 8)], fill=(50, 30, 20))

    classifier = BananaRipenessClassifier()
    result = classifier.classify_image(img)

    assert result["ripeness_stage"] >= 5.2
    assert result["brown_spot_ratio"] > 0.03


def test_upload_composite_endpoint(client):
    """Test endpoint POST /upload/composite."""
    # Create simulated wide composite frame
    wide_img = Image.new("RGB", (1000, 600), color=(240, 240, 240))
    draw = ImageDraw.Draw(wide_img)

    # Reference card in top right
    draw.rectangle([(850, 30), (950, 100)], fill=(128, 128, 128))

    # B1 (Green), B2 (Yellow with spots), B3 (Yellow)
    draw.polygon([(80, 200), (150, 150), (280, 150), (320, 200), (280, 300), (150, 300)], fill=(46, 125, 50))
    draw.polygon([(400, 200), (470, 150), (600, 150), (640, 200), (600, 300), (470, 300)], fill=(250, 210, 20))
    draw.polygon([(700, 200), (770, 150), (900, 150), (940, 200), (900, 300), (770, 300)], fill=(255, 230, 40))

    img_byte_arr = io.BytesIO()
    wide_img.save(img_byte_arr, format="JPEG")
    img_byte_arr.seek(0)

    files = {"image": ("composite.jpg", img_byte_arr, "image/jpeg")}
    response = client.post("/upload/composite", files=files)

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "crops_processed" in data
    assert "B1" in data["crops_processed"]
    assert "B2" in data["crops_processed"]
    assert "B3" in data["crops_processed"]

"""Unit tests for Phase 11: Real Multi-Day Banana Run Playback & Recorded Reference."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app import app
from backend.database import Base
from backend import models, crud
from simulator.record_runner import get_recorded_run_manifest, load_recorded_run_into_db


@pytest.fixture
def test_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_recorded_run_manifest_generation():
    """Verify that the 5-day reference run manifest generates with required checkpoints."""
    manifest = get_recorded_run_manifest()
    assert manifest["duration_days"] == 5
    assert "B1" in manifest["batches"]
    assert "B2" in manifest["batches"]
    assert "B3" in manifest["batches"]
    assert len(manifest["checkpoints"]) > 10

    first_cp = manifest["checkpoints"][0]
    assert "ambient" in first_cp
    assert "batches" in first_cp
    assert first_cp["batches"]["B1"]["weight_g"] > 900.0


def test_load_recorded_run_into_db(test_db):
    """Verify loading the recorded run into an active database."""
    count = load_recorded_run_into_db(test_db)
    assert count > 10

    batches = crud.get_all_batches(test_db)
    assert len(batches) == 3
    for b in batches:
        assert b.source_type == "recorded"

    latest_ambient = crud.get_latest_ambient(test_db)
    assert latest_ambient is not None
    assert latest_ambient.source == "recorded"


def test_api_recorded_run_endpoints(client):
    """Verify GET /api/recorded-run and POST /api/recorded-run/load endpoints."""
    # 1. Fetch manifest
    res_manifest = client.get("/api/recorded-run")
    assert res_manifest.status_code == 200
    data = res_manifest.json()
    assert "checkpoints" in data
    assert data["duration_days"] == 5

    # 2. Trigger loading into active database
    res_load = client.post("/api/recorded-run/load")
    assert res_load.status_code == 200
    load_data = res_load.json()
    assert load_data["status"] == "success"
    assert "Loaded" in load_data["message"]

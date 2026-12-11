"""Unit tests for Phase 3: Database Models & SQLite Storage Engine."""

from datetime import datetime, timezone, timedelta
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base
from backend import models, crud, schemas


@pytest.fixture
def test_db():
    """In-memory SQLite database fixture for isolated testing."""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_create_and_get_batch(test_db):
    """Test creating and retrieving batch metadata."""
    batch = crud.create_batch(
        db=test_db,
        batch_id="B1",
        name="Robusta Cluster A",
        initial_weight_g=1200.0,
        source_type="simulated",
    )
    assert batch.id == "B1"
    assert batch.name == "Robusta Cluster A"
    assert batch.initial_weight_g == 1200.0
    assert batch.status == "active"

    retrieved = crud.get_batch(test_db, "B1")
    assert retrieved is not None
    assert retrieved.name == "Robusta Cluster A"


def test_log_ambient_telemetry(test_db):
    """Test ambient telemetry insertion and history queries."""
    now = datetime.now(timezone.utc)
    t1 = schemas.AmbientTelemetry(
        ts=now - timedelta(minutes=15),
        temp_c=26.5,
        pressure_hpa=1013.0,
        gas_res_ohm=45000,
    )
    t2 = schemas.AmbientTelemetry(
        ts=now,
        temp_c=27.2,
        pressure_hpa=1012.4,
        gas_res_ohm=42000,
        co2_ppm=550.0,
        source="simulated",
    )
    crud.log_ambient_telemetry(test_db, t1)
    crud.log_ambient_telemetry(test_db, t2)

    latest = crud.get_latest_ambient(test_db)
    assert latest is not None
    assert latest.temp_c == 27.2
    assert latest.co2_ppm == 550.0

    history = crud.get_ambient_history(test_db, hours=1.0)
    assert len(history) == 2


def test_weight_readings_and_loss_rate(test_db):
    """Test weight logging, automatic loss percentage, and daily loss rate calculation."""
    crud.create_batch(test_db, "B1", "Batch 1", initial_weight_g=1000.0)

    t0 = datetime.now(timezone.utc) - timedelta(hours=24)
    t1 = datetime.now(timezone.utc)

    # Initial reading (Day 0): 1000g -> 0% loss
    crud.log_weight_reading(
        test_db,
        schemas.BatchWeight(batch_id="B1", ts=t0, weight_g=1000.0),
    )
    # Reading 24h later: 970g -> 30g lost = 3.0% loss
    w2 = crud.log_weight_reading(
        test_db,
        schemas.BatchWeight(batch_id="B1", ts=t1, weight_g=970.0),
    )
    assert w2.weight_loss_pct == 3.0

    rate = crud.calculate_weight_loss_rate(test_db, "B1", hours=48.0)
    # Lost 3% over 24h -> 3.0 %/day
    assert rate == 3.0


def test_vision_assessments(test_db):
    """Test recording and retrieving camera vision assessments."""
    crud.create_batch(test_db, "B2", "Batch 2", initial_weight_g=800.0)
    now = datetime.now(timezone.utc)

    crud.log_vision_assessment(
        db=test_db,
        batch_id="B2",
        ts=now,
        image_path="/data/images/b2_day1.jpg",
        ripeness_stage=3.5,
        confidence=0.92,
        brown_spot_ratio=0.04,
    )

    assessment = crud.get_latest_vision(test_db, "B2")
    assert assessment is not None
    assert assessment.ripeness_stage == 3.5
    assert assessment.confidence == 0.92
    assert assessment.brown_spot_ratio == 0.04


def test_save_and_rank_predictions(test_db):
    """Test saving predictions with Explainable AI factor breakdown and ranking query."""
    crud.create_batch(test_db, "B1", "Batch 1", initial_weight_g=1000.0)
    crud.create_batch(test_db, "B2", "Batch 2", initial_weight_g=1000.0)
    now = datetime.now(timezone.utc)

    # B2 is critical: 0.8 days left (Rank 1)
    crud.save_prediction(
        db=test_db,
        batch_id="B2",
        ts=now,
        predicted_rsl_days=0.8,
        urgency_rank=1,
        recommendation_code="SELL_NOW",
        recommendation_text="Immediate sale required; 25% discount.",
        primary_driver="Visual Ripeness (Stage 6.2)",
        factor_breakdown={"temperature": "+1.8x", "stage": 6.2},
    )

    # B1 is stable: 4.5 days left (Rank 2)
    crud.save_prediction(
        db=test_db,
        batch_id="B1",
        ts=now,
        predicted_rsl_days=4.5,
        urgency_rank=2,
        recommendation_code="HOLD",
        recommendation_text="Stock stable; maintain cool storage.",
        primary_driver="Low Ripeness (Stage 2.1)",
        factor_breakdown={"temperature": "1.0x", "stage": 2.1},
    )

    rankings = crud.get_latest_predictions(test_db)
    assert len(rankings) == 2
    assert rankings[0].batch_id == "B2"
    assert rankings[0].urgency_rank == 1
    assert rankings[0].primary_driver == "Visual Ripeness (Stage 6.2)"
    assert rankings[1].batch_id == "B1"
    assert rankings[1].urgency_rank == 2


def test_notification_logging(test_db):
    """Test logging and retrieving vendor notifications."""
    crud.create_batch(test_db, "B1", "Batch 1", initial_weight_g=1000.0)
    now = datetime.now(timezone.utc)

    crud.log_notification(
        db=test_db,
        batch_id="B1",
        ts=now,
        urgency_level="CRITICAL",
        subject="[URGENT] Sell Batch B1 Immediately",
        body="Batch B1 has reached Stage 6.5. Sell within 24 hours.",
        recipient="manager@market.local",
        status="MOCK_DISPLAYED",
    )

    logs = crud.get_recent_notifications(test_db, limit=10)
    assert len(logs) == 1
    assert logs[0].urgency_level == "CRITICAL"
    assert logs[0].batch_id == "B1"

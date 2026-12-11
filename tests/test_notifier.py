"""Unit tests for Phase 5: Vendor Notification & Email Alert System."""

from datetime import datetime, timezone, timedelta
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base
from backend import models, crud, fusion, notifier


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


def test_format_vendor_alert_critical():
    """Verify formatting of Critical spoilage alerts."""
    alert = notifier.format_vendor_alert(
        batch_id="B1",
        batch_name="Cavendish Bananas",
        rsl_days=0.8,
        urgency_level="CRITICAL",
        recommendation_code="SELL_NOW",
        recommendation_text="Sell immediately; apply 30% discount.",
        primary_driver="High Ambient Heat (32°C)",
        factor_breakdown={
            "temperature": {"value_c": 32.0, "impact_summary": "120% faster decay"},
            "ripeness_stage": {"value": 5.9, "status": "Overripe"},
            "weight_loss": {"rate_pct_day": 2.5},
        },
    )

    # Subject line must be direct and actionable
    assert "[URGENT ACTION]" in alert["subject"]
    assert "Within 19 Hours" in alert["subject"] or "Hours" in alert["subject"]

    # Plain text must include essential directives
    assert "RECOMMENDED VENDOR ACTION:" in alert["plain_text"]
    assert "High Ambient Heat (32°C)" in alert["plain_text"]
    assert "Stage 5.9" in alert["plain_text"]

    # HTML must render styling and metric card
    assert "<!DOCTYPE html>" in alert["html_body"]
    assert "#dc2626" in alert["html_body"]  # Red urgency badge
    assert "0.8 Days" in alert["html_body"]


def test_format_vendor_alert_high_priority():
    """Verify formatting of High priority (Warning) alerts."""
    alert = notifier.format_vendor_alert(
        batch_id="B2",
        batch_name="Robusta Batch",
        rsl_days=2.1,
        urgency_level="HIGH",
        recommendation_code="DISCOUNT",
        recommendation_text="Move to front display; 20% discount if unsold today.",
        primary_driver="Turning Maturity (Stage 4.5)",
    )

    assert "[ACTION REQUIRED]" in alert["subject"]
    assert "EXPEDITED SALE REQUIRED" in alert["plain_text"]
    assert "#ea580c" in alert["html_body"]  # Orange urgency badge


def test_should_send_alert_cooldown_and_escalation(test_db):
    """Verify notification cooldown logic and critical escalation override."""
    crud.create_batch(test_db, "B1", "Batch 1", 1000.0)

    # 1. No prior alert -> should send
    assert notifier.should_send_alert(test_db, "B1", "HIGH", cooldown_hours=6.0) is True

    # Dispatch an alert at HIGH priority
    notifier.dispatch_notification(
        db=test_db,
        batch_id="B1",
        batch_name="Batch 1",
        rsl_days=2.0,
        urgency_level="HIGH",
        recommendation_code="DISCOUNT",
        recommendation_text="Move to display.",
        primary_driver="Turning",
        force_mock=True,
    )

    # 2. Sent just now at HIGH priority -> should be suppressed by cooldown
    assert notifier.should_send_alert(test_db, "B1", "HIGH", cooldown_hours=6.0) is False

    # 3. Urgency escalates to CRITICAL -> should override cooldown and send!
    assert notifier.should_send_alert(test_db, "B1", "CRITICAL", cooldown_hours=6.0) is True


def test_evaluate_and_notify_batches(test_db):
    """Test batch scan and selective alert dispatch."""
    crud.create_batch(test_db, "B_CRIT", "Critical Batch", 1000.0)
    crud.create_batch(test_db, "B_STABLE", "Stable Batch", 1000.0)

    # Prepare fusion outputs
    res_crit = fusion.predict_batch_shelf_life(
        "B_CRIT", ripeness_stage=6.2, temp_c=31.0, pressure_hpa=1012.0, gas_res_ohm=20000
    )
    res_stable = fusion.predict_batch_shelf_life(
        "B_STABLE", ripeness_stage=2.0, temp_c=18.0, pressure_hpa=1014.0, gas_res_ohm=45000
    )

    ranked = fusion.rank_batches([res_crit, res_stable])

    # First scan -> B_CRIT should trigger an alert, B_STABLE should NOT
    alerts = notifier.evaluate_and_notify_batches(test_db, ranked, force_mock=True)
    assert len(alerts) == 1
    assert alerts[0].batch_id == "B_CRIT"
    assert alerts[0].urgency_level == "CRITICAL"
    assert alerts[0].status == "MOCK_DISPLAYED"

    # Immediate second scan -> Cooldown should suppress duplicate alert
    alerts_repeat = notifier.evaluate_and_notify_batches(test_db, ranked, force_mock=True)
    assert len(alerts_repeat) == 0

    # Verify audit log in database
    logs = crud.get_recent_notifications(test_db)
    assert len(logs) == 1
    assert "[URGENT ACTION]" in logs[0].subject

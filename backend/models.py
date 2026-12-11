"""SQLAlchemy relational models for the Post-Harvest Spoilage Prediction system."""

from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import (
    Boolean,
    Column,
    Integer,
    String,
    Float,
    DateTime,
    ForeignKey,
    Text,
    Index,
)
from sqlalchemy.orm import relationship
from backend.database import Base


def utc_now() -> datetime:
    """Return current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


class Vendor(Base):
    """Registered vendor workspace account for Core Product."""
    __tablename__ = "vendors"

    id = Column(String(36), primary_key=True, index=True)
    email = Column(String(256), unique=True, nullable=False, index=True)
    password_hash = Column(String(256), nullable=False)
    business_name = Column(String(128), nullable=False)
    device_token_hash = Column(String(128), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    batches = relationship("Batch", back_populates="vendor", cascade="all, delete-orphan")
    notification_rule = relationship(
        "VendorNotificationRule",
        back_populates="vendor",
        uselist=False,
        cascade="all, delete-orphan",
    )


class VendorNotificationRule(Base):
    """Per-vendor configurable Hybrid email alert & daily digest rules."""
    __tablename__ = "vendor_notification_rules"

    vendor_id = Column(String(36), ForeignKey("vendors.id", ondelete="CASCADE"), primary_key=True)
    recipient_email = Column(String(256), nullable=False)
    immediate_alerts_enabled = Column(Boolean, default=True, nullable=False)
    rsl_alert_threshold_days = Column(Float, default=1.0, nullable=False)
    cooldown_hours = Column(Float, default=6.0, nullable=False)
    daily_digest_enabled = Column(Boolean, default=True, nullable=False)
    daily_digest_hour_utc = Column(Integer, default=2, nullable=False)
    last_digest_sent_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    vendor = relationship("Vendor", back_populates="notification_rule")


class Batch(Base):
    """Monitored produce batch metadata (e.g. Batch B1, B2)."""
    __tablename__ = "batches"

    id = Column(String(64), primary_key=True, index=True)
    vendor_id = Column(String(36), ForeignKey("vendors.id", ondelete="CASCADE"), nullable=True, index=True)
    name = Column(String(128), nullable=False)  # e.g., "Cavendish Cluster A"
    initial_weight_g = Column(Float, nullable=False)
    source_type = Column(String(16), default="simulated", nullable=False)  # "live", "simulated", "recorded"
    status = Column(String(16), default="active", nullable=False)  # "active", "sold", "discarded"
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    # Relationships
    vendor = relationship("Vendor", back_populates="batches")
    weight_readings = relationship("WeightReading", back_populates="batch", cascade="all, delete-orphan")
    vision_assessments = relationship("VisionAssessment", back_populates="batch", cascade="all, delete-orphan")
    predictions = relationship("Prediction", back_populates="batch", cascade="all, delete-orphan")
    notifications = relationship("NotificationLog", back_populates="batch", cascade="all, delete-orphan")


class AmbientTelemetry(Base):
    """Shared ambient environmental readings (BMP280 temp/pressure + MQ-135 gas resistance)."""
    __tablename__ = "ambient_telemetry"

    id = Column(Integer, primary_key=True, autoincrement=True)
    vendor_id = Column(String(36), ForeignKey("vendors.id", ondelete="CASCADE"), nullable=True, index=True)
    ts = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    temp_c = Column(Float, nullable=False)
    pressure_hpa = Column(Float, nullable=True)
    gas_res_ohm = Column(Float, nullable=False)
    co2_ppm = Column(Float, nullable=True)  # Demo/simulated extension
    source = Column(String(16), default="live", nullable=True)

    __table_args__ = (
        Index("idx_ambient_ts", "ts"),
        Index("idx_ambient_vendor_ts", "vendor_id", "ts"),
    )


class WeightReading(Base):
    """Per-batch weight measurements from load cells."""
    __tablename__ = "weight_readings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    batch_id = Column(String(32), ForeignKey("batches.id", ondelete="CASCADE"), nullable=False, index=True)
    ts = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    weight_g = Column(Float, nullable=False)
    weight_loss_pct = Column(Float, default=0.0, nullable=False)

    batch = relationship("Batch", back_populates="weight_readings")

    __table_args__ = (
        Index("idx_weight_batch_ts", "batch_id", "ts"),
    )


class VisionAssessment(Base):
    """Visual ripeness evaluation from the camera pipeline."""
    __tablename__ = "vision_assessments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    batch_id = Column(String(32), ForeignKey("batches.id", ondelete="CASCADE"), nullable=False, index=True)
    ts = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    image_path = Column(String(256), nullable=False)
    ripeness_stage = Column(Float, nullable=False)  # Continuous stage (1.0 to 7.0)
    ripeness_stage_raw = Column(Float, nullable=True)  # Unsmoothed stage before temporal EMA
    confidence = Column(Float, default=1.0, nullable=False)
    brown_spot_ratio = Column(Float, default=0.0, nullable=True)
    model_version = Column(String(64), nullable=True)
    inference_source = Column(String(32), nullable=True)

    batch = relationship("Batch", back_populates="vision_assessments")

    __table_args__ = (
        Index("idx_vision_batch_ts", "batch_id", "ts"),
    )


class Prediction(Base):
    """Remaining Shelf Life (RSL) and Sell-First recommendations."""
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    batch_id = Column(String(32), ForeignKey("batches.id", ondelete="CASCADE"), nullable=False, index=True)
    ts = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    predicted_rsl_days = Column(Float, nullable=True)
    urgency_rank = Column(Integer, nullable=False)  # 1 = Most urgent
    recommendation_code = Column(String(32), nullable=False)  # SELL_NOW, DISCOUNT, NORMAL, HOLD
    recommendation_text = Column(Text, nullable=False)
    primary_driver = Column(String(128), nullable=True)
    factor_breakdown_json = Column(Text, nullable=True)  # JSON-encoded reasoning breakdown

    batch = relationship("Batch", back_populates="predictions")

    __table_args__ = (
        Index("idx_pred_batch_ts", "batch_id", "ts"),
    )


class GasBaselineState(Base):
    """Persisted shared ambient gas-sensor baseline (MQ-135 Rs/R0 reference)."""
    __tablename__ = "gas_baseline_state"

    id = Column(Integer, primary_key=True, autoincrement=True)
    vendor_id = Column(String(36), ForeignKey("vendors.id", ondelete="CASCADE"), nullable=True, index=True)
    baseline_ohm = Column(Float, nullable=True)
    baseline_source = Column(String(64), default="burnin_fallback_uncalibrated", nullable=False)
    reset_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class NotificationLog(Base):
    """Audit log of automated alerts dispatched to vendors/managers."""
    __tablename__ = "notification_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    vendor_id = Column(String(36), ForeignKey("vendors.id", ondelete="CASCADE"), nullable=True, index=True)
    batch_id = Column(String(64), ForeignKey("batches.id", ondelete="CASCADE"), nullable=True, index=True)
    ts = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    urgency_level = Column(String(16), nullable=False)  # CRITICAL, WARNING, INFO
    subject = Column(String(256), nullable=False)
    body = Column(Text, nullable=False)
    recipient = Column(String(128), default="vendor@local", nullable=False)
    status = Column(String(16), default="MOCK_DISPLAYED", nullable=False)  # SENT, MOCK_DISPLAYED, FAILED

    batch = relationship("Batch", back_populates="notifications")

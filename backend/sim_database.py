"""Isolated SQLite database and ORM models for Section B (Accelerated Multi-Batch Simulation).

Strictly separated from `data/spoilage.db` so simulated replay timelines,
predictions, and email alert previews never touch Core Product vendor tables.
"""

import os
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    create_engine,
    text,
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

DEFAULT_SIM_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "sim_replay.db"
DEFAULT_SIM_DB_PATH.parent.mkdir(parents=True, exist_ok=True)

SIM_DATABASE_URL = os.getenv("SIM_DATABASE_URL", f"sqlite:///{DEFAULT_SIM_DB_PATH}")

_connect_args = {"check_same_thread": False} if SIM_DATABASE_URL.startswith("sqlite") else {}

sim_engine = create_engine(SIM_DATABASE_URL, connect_args=_connect_args)
SimSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=sim_engine)
SimBase = declarative_base()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SimRunState(SimBase):
    """Persisted playback state for the active Section B simulation session."""

    __tablename__ = "sim_run_state"

    id = Column(Integer, primary_key=True, default=1)
    run_id = Column(String(64), nullable=False)
    current_tick_idx = Column(Integer, default=-1, nullable=False)
    total_ticks = Column(Integer, default=0, nullable=False)
    status = Column(String(16), default="idle", nullable=False)  # idle | playing | paused | completed
    speed_multiplier = Column(Float, default=10.0, nullable=False)
    temp_offset_c = Column(Float, default=0.0, nullable=False)
    live_smtp_enabled = Column(Boolean, default=False, nullable=False)
    demo_recipient_email = Column(String(128), default="vendor@demo.local", nullable=False)
    live_smtp_sent_count = Column(Integer, default=0, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)


class SimBatch(SimBase):
    """Isolated simulated/replayed banana batch."""

    __tablename__ = "sim_batches"

    id = Column(String(32), primary_key=True, index=True)
    name = Column(String(128), nullable=False)
    initial_weight_g = Column(Float, nullable=False)
    status = Column(String(16), default="active", nullable=False)

    weights = relationship("SimWeightReading", back_populates="batch", cascade="all, delete-orphan")
    visions = relationship("SimVisionAssessment", back_populates="batch", cascade="all, delete-orphan")
    predictions = relationship("SimPrediction", back_populates="batch", cascade="all, delete-orphan")
    notifications = relationship("SimNotificationLog", back_populates="batch", cascade="all, delete-orphan")


class SimAmbientTelemetry(SimBase):
    """Ambient sensor log replayed at each simulation tick."""

    __tablename__ = "sim_ambient_telemetry"

    id = Column(Integer, primary_key=True, autoincrement=True)
    tick_idx = Column(Integer, nullable=False, index=True)
    ts = Column(DateTime(timezone=True), nullable=False, index=True)
    temp_c = Column(Float, nullable=False)
    pressure_hpa = Column(Float, nullable=True)
    gas_res_ohm = Column(Float, nullable=False)


class SimWeightReading(SimBase):
    """Per-batch weight measurement replayed at each simulation tick."""

    __tablename__ = "sim_weight_readings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    batch_id = Column(String(32), ForeignKey("sim_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    tick_idx = Column(Integer, nullable=False, index=True)
    ts = Column(DateTime(timezone=True), nullable=False, index=True)
    weight_g = Column(Float, nullable=False)
    weight_loss_pct = Column(Float, default=0.0, nullable=False)

    batch = relationship("SimBatch", back_populates="weights")

    __table_args__ = (Index("idx_sim_weight_batch_tick", "batch_id", "tick_idx"),)


class SimVisionAssessment(SimBase):
    """Live vision classification outputs on real dataset photos during replay."""

    __tablename__ = "sim_vision_assessments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    batch_id = Column(String(32), ForeignKey("sim_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    tick_idx = Column(Integer, nullable=False, index=True)
    ts = Column(DateTime(timezone=True), nullable=False, index=True)
    image_rel_path = Column(String(256), nullable=False)
    ripeness_stage = Column(Float, nullable=False)
    ripeness_stage_raw = Column(Float, nullable=True)
    confidence = Column(Float, default=1.0, nullable=False)
    brown_spot_ratio = Column(Float, default=0.0, nullable=True)
    model_version = Column(String(64), nullable=True)
    inference_source = Column(String(32), nullable=True)

    batch = relationship("SimBatch", back_populates="visions")

    __table_args__ = (Index("idx_sim_vision_batch_tick", "batch_id", "tick_idx"),)


class SimPrediction(SimBase):
    """Live fusion & ranking output computed at each simulation tick."""

    __tablename__ = "sim_predictions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    batch_id = Column(String(32), ForeignKey("sim_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    tick_idx = Column(Integer, nullable=False, index=True)
    ts = Column(DateTime(timezone=True), nullable=False, index=True)
    predicted_rsl_days = Column(Float, nullable=True)
    urgency_rank = Column(Integer, nullable=False)
    urgency_level = Column(String(16), nullable=False)
    recommendation_code = Column(String(32), nullable=False)
    recommendation_text = Column(Text, nullable=False)
    primary_driver = Column(String(128), nullable=True)
    factor_breakdown_json = Column(Text, nullable=True)

    batch = relationship("SimBatch", back_populates="predictions")

    __table_args__ = (Index("idx_sim_pred_batch_tick", "batch_id", "tick_idx"),)


class SimGasBaseline(SimBase):
    """Dynamic gas baseline state isolated to the active replay run."""

    __tablename__ = "sim_gas_baseline"

    id = Column(Integer, primary_key=True, default=1)
    baseline_ohm = Column(Float, nullable=True)
    baseline_source = Column(String(64), default="burnin_fallback_uncalibrated", nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)


class SimNotificationLog(SimBase):
    """Simulated email alert preview & optional rate-limited live demo SMTP log."""

    __tablename__ = "sim_notification_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    batch_id = Column(String(32), ForeignKey("sim_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    tick_idx = Column(Integer, nullable=False)
    sim_ts = Column(DateTime(timezone=True), nullable=False)
    urgency_level = Column(String(16), nullable=False)
    subject = Column(String(256), nullable=False)
    plain_text = Column(Text, nullable=False)
    html_body = Column(Text, nullable=False)
    recipient = Column(String(128), nullable=False)
    delivery_status = Column(String(32), default="PREVIEW_INBOX", nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)

    batch = relationship("SimBatch", back_populates="notifications")


def get_sim_db():
    """Yield an isolated SQLAlchemy session for Section B simulation."""
    db = SimSessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_sim_db() -> None:
    """Create Section B tables in `data/sim_replay.db`, recreating if legacy humidity schema exists."""
    if str(sim_engine.url).startswith("sqlite"):
        with sim_engine.begin() as conn:
            amb_cols = {c[1] for c in conn.execute(text("PRAGMA table_info(sim_ambient_telemetry)")).fetchall()}
            state_cols = {c[1] for c in conn.execute(text("PRAGMA table_info(sim_run_state)")).fetchall()}
            if ("rh_pct" in amb_cols) or ("rh_offset_pct" in state_cols):
                SimBase.metadata.drop_all(bind=conn)
    SimBase.metadata.create_all(bind=sim_engine)


def reset_sim_tables(db) -> None:
    """Clear all replay data rows from Section B tables cleanly."""
    db.query(SimNotificationLog).delete()
    db.query(SimPrediction).delete()
    db.query(SimVisionAssessment).delete()
    db.query(SimWeightReading).delete()
    db.query(SimAmbientTelemetry).delete()
    db.query(SimGasBaseline).delete()
    db.query(SimBatch).delete()
    db.query(SimRunState).delete()
    db.commit()

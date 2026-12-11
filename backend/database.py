"""Database connection and session management using SQLAlchemy 2.0 and SQLite."""

import os
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker, Session

# Default SQLite database path
DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "spoilage.db"
DEFAULT_DB_PATH.parent.mkdir(parents=True, exist_ok=True)

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH}")

# Connect args needed for SQLite foreign key enforcement and multi-threading
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI dependency to yield a database session."""
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _migrate_predictions_nullable_rsl(engine_to_use) -> None:
    """Allow NULL predicted_rsl_days in existing SQLite predictions tables."""
    if not str(engine_to_use.url).startswith("sqlite"):
        return
    with engine_to_use.begin() as conn:
        cols = conn.execute(text("PRAGMA table_info(predictions)")).fetchall()
        # column tuple: (cid, name, type, notnull, dflt_value, pk)
        rsl_col = next((c for c in cols if c[1] == "predicted_rsl_days"), None)
        if rsl_col and rsl_col[3] == 1:
            conn.execute(text(
                """
                CREATE TABLE predictions_new (
                    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
                    batch_id VARCHAR(32) NOT NULL REFERENCES batches(id) ON DELETE CASCADE,
                    ts DATETIME NOT NULL,
                    predicted_rsl_days FLOAT,
                    urgency_rank INTEGER NOT NULL,
                    recommendation_code VARCHAR(32) NOT NULL,
                    recommendation_text TEXT NOT NULL,
                    primary_driver VARCHAR(128),
                    factor_breakdown_json TEXT
                )
                """
            ))
            conn.execute(text(
                """
                INSERT INTO predictions_new (
                    id, batch_id, ts, predicted_rsl_days, urgency_rank,
                    recommendation_code, recommendation_text, primary_driver, factor_breakdown_json
                )
                SELECT
                    id, batch_id, ts, predicted_rsl_days, urgency_rank,
                    recommendation_code, recommendation_text, primary_driver, factor_breakdown_json
                FROM predictions
                """
            ))
            conn.execute(text("DROP TABLE predictions"))
            conn.execute(text("ALTER TABLE predictions_new RENAME TO predictions"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_predictions_batch_id ON predictions (batch_id)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_predictions_ts ON predictions (ts)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS idx_pred_batch_ts ON predictions (batch_id, ts)"))


def _migrate_vision_assessment_columns(engine_to_use) -> None:
    """Add additive vision provenance/raw-stage columns to existing SQLite databases."""
    if not str(engine_to_use.url).startswith("sqlite"):
        return
    with engine_to_use.begin() as conn:
        cols = {c[1] for c in conn.execute(text("PRAGMA table_info(vision_assessments)")).fetchall()}
        if "ripeness_stage_raw" not in cols:
            conn.execute(text("ALTER TABLE vision_assessments ADD COLUMN ripeness_stage_raw FLOAT"))
        if "model_version" not in cols:
            conn.execute(text("ALTER TABLE vision_assessments ADD COLUMN model_version VARCHAR(64)"))
        if "inference_source" not in cols:
            conn.execute(text("ALTER TABLE vision_assessments ADD COLUMN inference_source VARCHAR(32)"))


def _migrate_vendor_scoping_columns(engine_to_use) -> None:
    """Add multi-vendor tenant scoping (`vendor_id`) columns to existing SQLite databases."""
    if not str(engine_to_use.url).startswith("sqlite"):
        return
    with engine_to_use.begin() as conn:
        for table_name in ("batches", "ambient_telemetry", "gas_baseline_state", "notification_logs"):
            cols = {c[1] for c in conn.execute(text(f"PRAGMA table_info({table_name})")).fetchall()}
            if cols and "vendor_id" not in cols:
                conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN vendor_id VARCHAR(36)"))


def _migrate_ambient_telemetry_bmp280_mq135(engine_to_use) -> None:
    """Migrate existing SQLite `ambient_telemetry` from BME680 (rh_pct) to BMP280+MQ135 (pressure_hpa)."""
    if not str(engine_to_use.url).startswith("sqlite"):
        return
    with engine_to_use.begin() as conn:
        cols = {c[1] for c in conn.execute(text("PRAGMA table_info(ambient_telemetry)")).fetchall()}
        if not cols:
            return
        if "rh_pct" in cols:
            has_vendor = "vendor_id" in cols
            has_pressure = "pressure_hpa" in cols
            conn.execute(text(
                """
                CREATE TABLE ambient_telemetry_new (
                    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
                    vendor_id VARCHAR(36) REFERENCES vendors(id) ON DELETE CASCADE,
                    ts DATETIME NOT NULL,
                    temp_c FLOAT NOT NULL,
                    pressure_hpa FLOAT,
                    gas_res_ohm FLOAT NOT NULL,
                    co2_ppm FLOAT,
                    source VARCHAR(16)
                )
                """
            ))
            vendor_expr = "vendor_id" if has_vendor else "NULL"
            pressure_expr = "pressure_hpa" if has_pressure else "NULL"
            conn.execute(text(
                f"""
                INSERT INTO ambient_telemetry_new (
                    id, vendor_id, ts, temp_c, pressure_hpa, gas_res_ohm, co2_ppm, source
                )
                SELECT
                    id, {vendor_expr}, ts, temp_c, {pressure_expr}, gas_res_ohm, co2_ppm, source
                FROM ambient_telemetry
                """
            ))
            conn.execute(text("DROP TABLE ambient_telemetry"))
            conn.execute(text("ALTER TABLE ambient_telemetry_new RENAME TO ambient_telemetry"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_ambient_telemetry_ts ON ambient_telemetry (ts)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_ambient_telemetry_vendor_id ON ambient_telemetry (vendor_id)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS idx_ambient_ts ON ambient_telemetry (ts)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS idx_ambient_vendor_ts ON ambient_telemetry (vendor_id, ts)"))
        elif "pressure_hpa" not in cols:
            conn.execute(text("ALTER TABLE ambient_telemetry ADD COLUMN pressure_hpa FLOAT"))


def init_db(engine_to_use=engine):
    """Create all tables in the database if they do not exist and apply lightweight migrations."""
    import backend.models  # noqa: F401 — ensure ORM tables are registered on Base.metadata

    Base.metadata.create_all(bind=engine_to_use)
    _migrate_predictions_nullable_rsl(engine_to_use)
    _migrate_vision_assessment_columns(engine_to_use)
    _migrate_vendor_scoping_columns(engine_to_use)
    _migrate_ambient_telemetry_bmp280_mq135(engine_to_use)

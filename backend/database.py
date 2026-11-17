"""Database connection and session management using SQLAlchemy 2.0 and SQLite."""

import os
from pathlib import Path
from sqlalchemy import create_engine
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


def init_db(engine_to_use=engine):
    """Create all tables in the database if they do not exist."""
    Base.metadata.create_all(bind=engine_to_use)

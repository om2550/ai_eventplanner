"""Database session and connection management using SQLAlchemy 2.x and SQLite."""
import logging
import os
import sqlite3
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import declarative_base, sessionmaker, Session

logger = logging.getLogger(__name__)

# Project data directory for local SQLite database
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_DB_PATH = DATA_DIR / "event_planner.db"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH.as_posix()}")

# Create SQLAlchemy engine with thread safety and lock timeout for SQLite
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 30} if DATABASE_URL.startswith("sqlite") else {},
    echo=False,
)


# Enforce foreign key constraints, WAL mode, and busy timeout in SQLite
@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=5000")
            # Enable WAL mode only on file-backed SQLite databases (skip :memory:)
            db_list = cursor.execute("PRAGMA database_list").fetchall()
            db_file = db_list[0][2] if db_list and len(db_list[0]) > 2 else ""
            if db_file:
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.execute("PRAGMA synchronous=NORMAL")
        finally:
            cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """Dependency injection generator yielding an active database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(target_engine: Engine = None) -> None:
    """Initialize database tables. Safe to call multiple times with automatic schema migration."""
    from database import models  # noqa: F401 - ensure models are registered
    active_engine = target_engine or engine
    Base.metadata.create_all(bind=active_engine)

    # Safe backward-compatible schema evolution for existing SQLite tables
    try:
        from sqlalchemy import inspect, text
        inspector = inspect(active_engine)
        if "events" in inspector.get_table_names():
            columns = [c["name"] for c in inspector.get_columns("events")]
            new_columns = [
                ("user_id", "VARCHAR(36) REFERENCES users(id) ON DELETE CASCADE"),
                ("duration_hours", "FLOAT DEFAULT 4.0"),
                ("budget_tier", "VARCHAR(50) DEFAULT 'balanced'"),
                ("accessibility_requirements", "JSON"),
                ("category_data", "JSON"),
                ("budget_priorities", "JSON"),
            ]
            with active_engine.connect() as conn:
                for col_name, col_type in new_columns:
                    if col_name not in columns:
                        conn.execute(text(f"ALTER TABLE events ADD COLUMN {col_name} {col_type}"))
                conn.commit()

        if "event_plans" in inspector.get_table_names():
            plan_columns = [c["name"] for c in inspector.get_columns("event_plans")]
            new_plan_columns = [
                ("detailed_schedule", "JSON"),
                ("detailed_catering", "JSON"),
                ("detailed_decoration", "JSON"),
                ("scenarios", "JSON"),
                ("rag_sources", "JSON"),
                ("retrieved_chunks", "JSON"),
                ("grounded_with_rag", "BOOLEAN DEFAULT 0"),
                ("raw_plan_data", "JSON"),
            ]
            with active_engine.connect() as conn:
                for col_name, col_type in new_plan_columns:
                    if col_name not in plan_columns:
                        conn.execute(text(f"ALTER TABLE event_plans ADD COLUMN {col_name} {col_type}"))
                conn.commit()
    except Exception as exc:
        logger.warning("SQLite schema evolution notice: %s", exc)


# Auto-initialize default tables on engine load
init_db(engine)

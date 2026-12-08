"""Database engine and session lifecycle management."""

from collections.abc import Generator
from functools import lru_cache
import logging
from typing import Optional

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def build_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine with pool_pre_ping enabled."""
    return create_engine(
        database_url,
        pool_pre_ping=True,
        future=True,
    )


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Return the singleton SQLAlchemy engine configured from environment variables."""
    settings = get_settings()
    if not settings.database_url:
        raise RuntimeError(
            "DATABASE_URL is not configured. Set it in environment or backend/.env."
        )
    return build_engine(settings.database_url)


def get_session_factory(engine: Optional[Engine] = None) -> sessionmaker[Session]:
    """Build a sessionmaker bound to the provided or default engine."""
    bound_engine = engine or get_engine()
    return sessionmaker(
        bind=bound_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
        class_=Session,
    )


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that provides a database session per request."""
    session_factory = get_session_factory()
    db = session_factory()
    try:
        yield db
    finally:
        db.close()


def check_database_connection(db: Session) -> bool:
    """Execute a lightweight query to verify PostgreSQL connectivity."""
    try:
        db.execute(text("SELECT 1"))
        return True
    except Exception:
        logger.exception("Database connectivity check failed.")
        return False


def ensure_schema_upgrades(engine: Engine) -> None:
    """Apply idempotent additive column upgrades for existing databases."""
    statements = (
        "ALTER TABLE comparisons ADD COLUMN IF NOT EXISTS review_required_changes INTEGER NOT NULL DEFAULT 0;",
        "ALTER TABLE changes ADD COLUMN IF NOT EXISTS severity VARCHAR(20) NOT NULL DEFAULT 'LOW';",
    )
    with engine.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))

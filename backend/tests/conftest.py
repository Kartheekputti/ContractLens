"""Shared pytest fixtures for ContractLens unit and PostgreSQL integration tests."""

from collections.abc import Generator
import os
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.database.base import Base
from app.database.session import build_engine, get_db
from app.main import create_app
import app.models  # noqa: F401

SAMPLE_SPECS_DIR = Path(__file__).resolve().parents[1] / "sample_specs"


def _resolve_test_database_url() -> str:
    """Resolve test PostgreSQL URL from environment variables without hardcoding secrets."""
    settings = get_settings()
    test_url = os.getenv("TEST_DATABASE_URL") or settings.test_database_url
    if not test_url:
        raise RuntimeError(
            "TEST_DATABASE_URL is required to run PostgreSQL integration tests."
        )
    return test_url


@pytest.fixture(scope="session")
def test_engine() -> Generator[Engine, None, None]:
    """Create a dedicated PostgreSQL test engine and schema for the test session."""
    db_url = _resolve_test_database_url()
    engine = build_engine(db_url)
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture(autouse=False)
def db_session(test_engine: Engine) -> Generator[Session, None, None]:
    """Provide a clean PostgreSQL session and truncate tables after each integration test."""
    testing_session_local = sessionmaker(
        bind=test_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
        class_=Session,
    )
    session = testing_session_local()
    try:
        yield session
    finally:
        session.close()
        with test_engine.begin() as conn:
            conn.execute(
                text("TRUNCATE TABLE changes, comparisons, specifications RESTART IDENTITY CASCADE")
            )


@pytest.fixture()
def test_settings() -> Settings:
    """Return Settings configured for integration tests."""
    return Settings(
        database_url=_resolve_test_database_url(),
        test_database_url=_resolve_test_database_url(),
        environment="test",
    )


@pytest.fixture()
def client(db_session: Session, test_settings: Settings) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the isolated PostgreSQL test session."""
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_settings] = lambda: test_settings
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture(scope="session")
def sample_specs_dir() -> Path:
    """Return path to sample OpenAPI specifications."""
    return SAMPLE_SPECS_DIR

"""FastAPI application entrypoint for ContractLens."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.database.base import Base
from app.database.session import ensure_schema_upgrades, get_engine
import app.models  # noqa: F401 - ensures ORM models are registered on Base.metadata

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize database schema on startup when DATABASE_URL is configured."""
    settings = get_settings()
    if settings.database_url:
        try:
            engine = get_engine()
            Base.metadata.create_all(bind=engine)
            ensure_schema_upgrades(engine)
            logger.info("Database tables verified/created successfully.")
        except Exception:
            logger.exception("Failed to initialize database tables on startup.")
    yield


def create_app() -> FastAPI:
    """Build and configure the ContractLens FastAPI application."""
    settings = get_settings()
    configure_logging(settings.log_level)

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="API Change Impact & Intelligence Platform (Day 1 Core Analysis Engine)",
        debug=settings.debug,
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)
    application.include_router(api_router)
    return application


app = create_app()

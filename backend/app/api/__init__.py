"""FastAPI router registration."""

from fastapi import APIRouter

from app.api.analyses import router as analyses_router
from app.api.health import router as health_router
from app.api.specifications import router as specifications_router

api_router = APIRouter(prefix="/api")
api_router.include_router(health_router, tags=["Health"])
api_router.include_router(
    specifications_router, prefix="/specifications", tags=["Specifications"]
)
api_router.include_router(analyses_router, prefix="/analyses", tags=["Analyses"])

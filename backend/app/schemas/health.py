"""Health check response schema."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Structured health check response."""

    status: str
    app_name: str
    app_version: str
    database: str

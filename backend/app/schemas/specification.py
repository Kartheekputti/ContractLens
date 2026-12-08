"""Pydantic schemas for OpenAPI specifications."""

from datetime import datetime
from typing import Any, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field


class ParsedEndpointSummary(BaseModel):
    """Summary of an extracted endpoint and its HTTP methods."""

    path: str
    normalized_path: str
    methods: list[str]


class ParsedSpecificationSummary(BaseModel):
    """Summary of parsed OpenAPI specification structure."""

    openapi_version: str
    api_title: str
    api_version: str
    endpoint_count: int
    operation_count: int
    component_schema_count: int
    security_schemes: list[str] = Field(default_factory=list)
    endpoints: list[ParsedEndpointSummary]
    warnings: list[str] = Field(default_factory=list)


class SpecificationSummaryResponse(BaseModel):
    """Metadata representation of a stored specification."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    api_title: str
    api_version: str
    format: str
    created_at: datetime


class SpecificationUploadResponse(SpecificationSummaryResponse):
    """Response returned after uploading and parsing an OpenAPI specification."""

    parsed_summary: ParsedSpecificationSummary


class SpecificationDetailResponse(SpecificationSummaryResponse):
    """Full specification record including stored JSONB document and parsed summary."""

    specification_content: dict[str, Any]
    parsed_summary: Optional[ParsedSpecificationSummary] = None

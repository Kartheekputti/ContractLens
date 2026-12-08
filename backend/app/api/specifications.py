"""Specification upload, listing, retrieval, and deletion endpoints."""

from typing import Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import FileTooLargeError
from app.database.session import get_db
from app.schemas.specification import (
    SpecificationDetailResponse,
    SpecificationSummaryResponse,
    SpecificationUploadResponse,
)
from app.services.spec_manager import SpecificationManager

router = APIRouter()


@router.post(
    "/upload",
    response_model=SpecificationUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and validate an OpenAPI 3.x specification",
)
async def upload_specification(
    file: UploadFile = File(..., description="OpenAPI 3.x JSON or YAML file"),
    name: Optional[str] = Form(None, description="Optional custom display name"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SpecificationUploadResponse:
    """Upload a JSON or YAML OpenAPI 3.x specification, validate it, and store it."""
    max_bytes = settings.max_upload_size_bytes
    raw_bytes = await file.read(max_bytes + 1)
    if len(raw_bytes) > max_bytes:
        raise FileTooLargeError(max_bytes=max_bytes)

    manager = SpecificationManager(db=db, settings=settings)
    record, parsed = manager.upload_specification(
        raw_filename=file.filename,
        raw_bytes=raw_bytes,
        custom_name=name,
    )
    return SpecificationUploadResponse(
        id=record.id,
        name=record.name,
        api_title=record.api_title,
        api_version=record.api_version,
        format=record.format,
        created_at=record.created_at,
        parsed_summary=parsed.to_summary(),
    )


@router.get(
    "",
    response_model=list[SpecificationSummaryResponse],
    summary="List uploaded specifications",
)
def list_specifications(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[SpecificationSummaryResponse]:
    """List stored OpenAPI specifications ordered newest first."""
    manager = SpecificationManager(db=db, settings=settings)
    records = manager.list_specifications(limit=limit, offset=offset)
    return [SpecificationSummaryResponse.model_validate(item) for item in records]


@router.get(
    "/{spec_id}",
    response_model=SpecificationDetailResponse,
    summary="Retrieve a stored specification by ID",
)
def get_specification(
    spec_id: uuid.UUID,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SpecificationDetailResponse:
    """Retrieve stored specification content and parsed metadata."""
    manager = SpecificationManager(db=db, settings=settings)
    record = manager.get_specification(spec_id)
    parsed = manager.parse_stored_specification(record)
    return SpecificationDetailResponse(
        id=record.id,
        name=record.name,
        api_title=record.api_title,
        api_version=record.api_version,
        format=record.format,
        created_at=record.created_at,
        specification_content=record.specification_content,
        parsed_summary=parsed.to_summary(),
    )


@router.delete(
    "/{spec_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a stored specification by ID",
)
def delete_specification(
    spec_id: uuid.UUID,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Delete an OpenAPI specification and its associated comparisons."""
    manager = SpecificationManager(db=db, settings=settings)
    manager.delete_specification(spec_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

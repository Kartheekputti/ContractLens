"""Comparison analysis execution, change retrieval, compatibility, and risk endpoints."""

from typing import Optional
import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.database.session import get_db
from app.schemas.analysis import (
    ChangeResponse,
    CompatibilitySummaryResponse,
    ComparisonCreateRequest,
    ComparisonDetailResponse,
    ComparisonSummaryResponse,
    RiskReportResponse,
)
from app.services.analysis_service import AnalysisService

router = APIRouter()


@router.post(
    "/compare",
    response_model=ComparisonDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Compare two stored OpenAPI specifications",
)
def compare_specifications(
    payload: ComparisonCreateRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ComparisonDetailResponse:
    """Compare old and new specifications, compute compatibility/risk, and persist the report."""
    service = AnalysisService(db=db, settings=settings)
    return service.compare_specifications(
        old_spec_id=payload.old_spec_id,
        new_spec_id=payload.new_spec_id,
    )


@router.get(
    "",
    response_model=list[ComparisonSummaryResponse],
    summary="List previous specification comparisons",
)
def list_analyses(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[ComparisonSummaryResponse]:
    """List saved comparison summaries ordered newest first."""
    service = AnalysisService(db=db, settings=settings)
    return service.list_comparisons(limit=limit, offset=offset)


@router.get(
    "/{analysis_id}",
    response_model=ComparisonDetailResponse,
    summary="Retrieve a stored comparison report",
)
def get_analysis(
    analysis_id: uuid.UUID,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ComparisonDetailResponse:
    """Retrieve a persisted comparison report and its detailed detected changes."""
    service = AnalysisService(db=db, settings=settings)
    return service.get_comparison(analysis_id)


@router.get(
    "/{analysis_id}/changes",
    response_model=list[ChangeResponse],
    summary="Retrieve detected changes for a comparison",
)
def get_analysis_changes(
    analysis_id: uuid.UUID,
    compatibility_status: Optional[str] = Query(
        default=None,
        description="Optional filter: BREAKING, NON_BREAKING, or REVIEW_REQUIRED",
    ),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[ChangeResponse]:
    """Retrieve detected changes for a stored comparison, optionally filtered by status."""
    service = AnalysisService(db=db, settings=settings)
    return service.get_changes(analysis_id, status_filter=compatibility_status)


@router.get(
    "/{analysis_id}/compatibility",
    response_model=CompatibilitySummaryResponse,
    summary="Retrieve compatibility analysis for a comparison",
)
def get_analysis_compatibility(
    analysis_id: uuid.UUID,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CompatibilitySummaryResponse:
    """Retrieve compatibility classification counts and changes for a stored comparison."""
    service = AnalysisService(db=db, settings=settings)
    return service.get_compatibility_report(analysis_id)


@router.get(
    "/{analysis_id}/risk",
    response_model=RiskReportResponse,
    summary="Retrieve overall risk report for a comparison",
)
def get_analysis_risk(
    analysis_id: uuid.UUID,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RiskReportResponse:
    """Retrieve overall risk score, risk level, and severity distribution for a comparison."""
    service = AnalysisService(db=db, settings=settings)
    return service.get_risk_report(analysis_id)

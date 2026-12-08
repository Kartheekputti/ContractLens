"""Pydantic schemas for specification comparison, compatibility, and risk analysis."""

from datetime import datetime
from typing import Any, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field

CompatibilityStatus = Literal["BREAKING", "NON_BREAKING", "REVIEW_REQUIRED", "UNKNOWN"]
RiskLevel = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]


class ComparisonCreateRequest(BaseModel):
    """Request payload for comparing two stored specifications."""

    old_spec_id: uuid.UUID
    new_spec_id: uuid.UUID


class ChangeResponse(BaseModel):
    """Detailed representation of a single detected API change."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    comparison_id: uuid.UUID
    endpoint: Optional[str] = None
    http_method: Optional[str] = None
    change_type: str
    category: str
    old_value: Optional[Any] = None
    new_value: Optional[Any] = None
    is_breaking: bool
    compatibility_status: str
    risk_score: int
    severity: str = "LOW"
    explanation: str


class RiskAggregationInfo(BaseModel):
    """Transparent summary of how comparison-level risk score was computed."""

    method: str
    description: str
    max_change_score: int
    computed_score: int
    risk_level: RiskLevel
    severity_counts: dict[str, int] = Field(default_factory=dict)


class ComparisonSummaryResponse(BaseModel):
    """Summary metadata for a stored comparison report."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    old_spec_id: uuid.UUID
    new_spec_id: uuid.UUID
    total_changes: int
    breaking_changes: int
    non_breaking_changes: int
    review_required_changes: int = 0
    unknown_changes: int = 0
    risk_score: int
    risk_level: RiskLevel
    created_at: datetime


class ComparisonDetailResponse(ComparisonSummaryResponse):
    """Full comparison report including all detected changes and risk breakdown."""

    old_spec_name: Optional[str] = None
    new_spec_name: Optional[str] = None
    old_api_version: Optional[str] = None
    new_api_version: Optional[str] = None
    risk_aggregation: Optional[RiskAggregationInfo] = None
    changes: list[ChangeResponse] = Field(default_factory=list)


class CompatibilitySummaryResponse(BaseModel):
    """Focused compatibility analysis report for a comparison."""

    comparison_id: uuid.UUID
    total_changes: int
    breaking_changes: int
    non_breaking_changes: int
    review_required_changes: int
    is_backward_compatible: bool
    changes: list[ChangeResponse] = Field(default_factory=list)


class RiskReportResponse(BaseModel):
    """Focused risk report for a comparison."""

    comparison_id: uuid.UUID
    total_changes: int
    breaking_changes: int
    non_breaking_changes: int
    review_required_changes: int
    risk_score: int
    risk_level: RiskLevel
    severity_counts: dict[str, int] = Field(default_factory=dict)
    aggregation: RiskAggregationInfo

"""Service orchestrating specification comparison, analysis, and persistence."""

import logging
from typing import Optional
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.core.exceptions import ResourceNotFoundError
from app.models.change import Change
from app.models.comparison import Comparison
from app.schemas.analysis import (
    ChangeResponse,
    CompatibilitySummaryResponse,
    ComparisonDetailResponse,
    ComparisonSummaryResponse,
    RiskAggregationInfo,
    RiskLevel,
    RiskReportResponse,
)
from app.services.compatibility import CompatibilityAnalyzer
from app.services.diff_engine import DiffEngine
from app.services.risk_engine import ComparisonRiskSummary, RiskEngine, classify_risk_level
from app.services.spec_manager import SpecificationManager

logger = logging.getLogger(__name__)


def _is_review_required_status(status: str) -> bool:
    return status in ("REVIEW_REQUIRED", "UNKNOWN")


class AnalysisService:
    """Coordinates diffing, compatibility classification, risk scoring, and report storage."""

    def __init__(self, db: Session, settings: Settings) -> None:
        self._db = db
        self._settings = settings
        self._spec_manager = SpecificationManager(db=db, settings=settings)
        self._diff_engine = DiffEngine()
        self._compatibility_analyzer = CompatibilityAnalyzer()
        self._risk_engine = RiskEngine(weights=settings.risk_weights)

    def compare_specifications(
        self, old_spec_id: uuid.UUID, new_spec_id: uuid.UUID
    ) -> ComparisonDetailResponse:
        """Compare two stored specifications, persist the report transactionally, and return it."""
        old_spec = self._spec_manager.get_specification(old_spec_id)
        new_spec = self._spec_manager.get_specification(new_spec_id)

        parsed_old = self._spec_manager.parse_stored_specification(old_spec)
        parsed_new = self._spec_manager.parse_stored_specification(new_spec)

        detected_changes = self._diff_engine.compare(parsed_old, parsed_new)
        classified_changes = self._compatibility_analyzer.analyze(detected_changes)
        scored_changes, risk_summary = self._risk_engine.score_changes(classified_changes)

        breaking_count = sum(
            1 for c in scored_changes if c.compatibility_status == "BREAKING"
        )
        non_breaking_count = sum(
            1 for c in scored_changes if c.compatibility_status == "NON_BREAKING"
        )
        review_count = sum(
            1 for c in scored_changes if _is_review_required_status(c.compatibility_status)
        )

        comparison = Comparison(
            old_spec_id=old_spec.id,
            new_spec_id=new_spec.id,
            total_changes=len(scored_changes),
            breaking_changes=breaking_count,
            non_breaking_changes=non_breaking_count,
            review_required_changes=review_count,
            risk_score=risk_summary.risk_score,
            risk_level=risk_summary.risk_level,
        )

        try:
            self._db.add(comparison)
            self._db.flush()

            change_models = [
                Change(
                    comparison_id=comparison.id,
                    endpoint=item.endpoint,
                    http_method=item.http_method,
                    change_type=item.change_type,
                    category=item.category,
                    old_value=item.old_value,
                    new_value=item.new_value,
                    is_breaking=item.is_breaking,
                    compatibility_status=item.compatibility_status,
                    risk_score=item.risk_score,
                    severity=item.severity,
                    explanation=item.explanation,
                )
                for item in scored_changes
            ]
            if change_models:
                self._db.add_all(change_models)

            self._db.commit()
            self._db.refresh(comparison)
        except Exception:
            self._db.rollback()
            raise

        logger.info(
            "Saved comparison id=%s old_spec=%s new_spec=%s total=%d breaking=%d review=%d risk=%d (%s)",
            comparison.id,
            old_spec.id,
            new_spec.id,
            comparison.total_changes,
            comparison.breaking_changes,
            comparison.review_required_changes,
            comparison.risk_score,
            comparison.risk_level,
        )

        return self._to_detail_response(
            comparison=comparison,
            review_count=review_count,
            risk_summary=risk_summary,
        )

    def list_comparisons(
        self, limit: int = 100, offset: int = 0
    ) -> list[ComparisonSummaryResponse]:
        """Return stored comparisons ordered newest first."""
        stmt = (
            select(Comparison)
            .options(joinedload(Comparison.changes))
            .order_by(Comparison.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = list(self._db.scalars(stmt).unique().all())
        results: list[ComparisonSummaryResponse] = []
        for row in rows:
            review_count = self._resolve_review_count(row)
            results.append(
                ComparisonSummaryResponse(
                    id=row.id,
                    old_spec_id=row.old_spec_id,
                    new_spec_id=row.new_spec_id,
                    total_changes=row.total_changes,
                    breaking_changes=row.breaking_changes,
                    non_breaking_changes=row.non_breaking_changes,
                    review_required_changes=review_count,
                    unknown_changes=review_count,
                    risk_score=row.risk_score,
                    risk_level=row.risk_level,  # type: ignore[arg-type]
                    created_at=row.created_at,
                )
            )
        return results

    def _load_comparison_or_404(self, analysis_id: uuid.UUID) -> Comparison:
        stmt = (
            select(Comparison)
            .options(
                joinedload(Comparison.changes),
                joinedload(Comparison.old_spec),
                joinedload(Comparison.new_spec),
            )
            .where(Comparison.id == analysis_id)
        )
        comparison = self._db.scalars(stmt).unique().first()
        if comparison is None:
            raise ResourceNotFoundError("Comparison", str(analysis_id))
        return comparison

    def _resolve_review_count(self, comparison: Comparison) -> int:
        if comparison.review_required_changes:
            return comparison.review_required_changes
        return sum(
            1 for ch in comparison.changes if _is_review_required_status(ch.compatibility_status)
        )

    def _build_risk_summary_from_record(self, comparison: Comparison) -> ComparisonRiskSummary:
        severity_counts = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}
        for ch in comparison.changes:
            sev = ch.severity or classify_risk_level(ch.risk_score)
            severity_counts[sev] = severity_counts.get(sev, 0) + 1
        max_change_score = max((ch.risk_score for ch in comparison.changes), default=0)
        return ComparisonRiskSummary(
            risk_score=comparison.risk_score,
            risk_level=comparison.risk_level,  # type: ignore[arg-type]
            max_change_score=max_change_score,
            method="severity_count_anchored",
            description=(
                "Anchored at max change severity score plus configurable bounded adjustments "
                "for breaking, review-required, and non-breaking change counts, capped at 100."
            ),
            severity_counts=severity_counts,
        )

    def get_comparison(self, analysis_id: uuid.UUID) -> ComparisonDetailResponse:
        """Retrieve a full comparison report by UUID or raise ResourceNotFoundError."""
        comparison = self._load_comparison_or_404(analysis_id)
        review_count = self._resolve_review_count(comparison)
        risk_summary = self._build_risk_summary_from_record(comparison)
        return self._to_detail_response(
            comparison=comparison,
            review_count=review_count,
            risk_summary=risk_summary,
        )

    def get_changes(
        self,
        analysis_id: uuid.UUID,
        status_filter: Optional[str] = None,
    ) -> list[ChangeResponse]:
        """Retrieve detected changes for a comparison, optionally filtered by status."""
        comparison = self._load_comparison_or_404(analysis_id)
        sorted_changes = sorted(
            comparison.changes, key=lambda c: c.risk_score, reverse=True
        )
        if status_filter:
            normalized = status_filter.strip().upper()
            if normalized == "REVIEW_REQUIRED":
                sorted_changes = [
                    ch for ch in sorted_changes if _is_review_required_status(ch.compatibility_status)
                ]
            else:
                sorted_changes = [
                    ch for ch in sorted_changes if ch.compatibility_status == normalized
                ]
        return [ChangeResponse.model_validate(ch) for ch in sorted_changes]

    def get_compatibility_report(
        self, analysis_id: uuid.UUID
    ) -> CompatibilitySummaryResponse:
        """Retrieve focused compatibility classification summary for a comparison."""
        comparison = self._load_comparison_or_404(analysis_id)
        review_count = self._resolve_review_count(comparison)
        sorted_changes = sorted(
            comparison.changes, key=lambda c: c.risk_score, reverse=True
        )
        return CompatibilitySummaryResponse(
            comparison_id=comparison.id,
            total_changes=comparison.total_changes,
            breaking_changes=comparison.breaking_changes,
            non_breaking_changes=comparison.non_breaking_changes,
            review_required_changes=review_count,
            is_backward_compatible=(comparison.breaking_changes == 0 and review_count == 0),
            changes=[ChangeResponse.model_validate(ch) for ch in sorted_changes],
        )

    def get_risk_report(self, analysis_id: uuid.UUID) -> RiskReportResponse:
        """Retrieve focused risk scoring report for a comparison."""
        comparison = self._load_comparison_or_404(analysis_id)
        review_count = self._resolve_review_count(comparison)
        risk_summary = self._build_risk_summary_from_record(comparison)
        level: RiskLevel = comparison.risk_level  # type: ignore[assignment]
        aggregation = RiskAggregationInfo(
            method=risk_summary.method,
            description=risk_summary.description,
            max_change_score=risk_summary.max_change_score,
            computed_score=risk_summary.risk_score,
            risk_level=level,
            severity_counts=risk_summary.severity_counts,
        )
        return RiskReportResponse(
            comparison_id=comparison.id,
            total_changes=comparison.total_changes,
            breaking_changes=comparison.breaking_changes,
            non_breaking_changes=comparison.non_breaking_changes,
            review_required_changes=review_count,
            risk_score=comparison.risk_score,
            risk_level=level,
            severity_counts=risk_summary.severity_counts,
            aggregation=aggregation,
        )

    def _to_detail_response(
        self,
        comparison: Comparison,
        review_count: int,
        risk_summary: ComparisonRiskSummary,
    ) -> ComparisonDetailResponse:
        sorted_changes = sorted(
            comparison.changes, key=lambda c: c.risk_score, reverse=True
        )
        return ComparisonDetailResponse(
            id=comparison.id,
            old_spec_id=comparison.old_spec_id,
            new_spec_id=comparison.new_spec_id,
            old_spec_name=comparison.old_spec.name if comparison.old_spec else None,
            new_spec_name=comparison.new_spec.name if comparison.new_spec else None,
            old_api_version=comparison.old_spec.api_version if comparison.old_spec else None,
            new_api_version=comparison.new_spec.api_version if comparison.new_spec else None,
            total_changes=comparison.total_changes,
            breaking_changes=comparison.breaking_changes,
            non_breaking_changes=comparison.non_breaking_changes,
            review_required_changes=review_count,
            unknown_changes=review_count,
            risk_score=comparison.risk_score,
            risk_level=comparison.risk_level,  # type: ignore[arg-type]
            created_at=comparison.created_at,
            risk_aggregation=RiskAggregationInfo(
                method=risk_summary.method,
                description=risk_summary.description,
                max_change_score=risk_summary.max_change_score,
                computed_score=risk_summary.risk_score,
                risk_level=risk_summary.risk_level,
                severity_counts=risk_summary.severity_counts,
            ),
            changes=[ChangeResponse.model_validate(ch) for ch in sorted_changes],
        )

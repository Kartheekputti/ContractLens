"""Deterministic, configurable rule-based risk scoring engine for API changes."""

from dataclasses import dataclass, field
from typing import Literal

from app.core.config import RiskWeightsConfig
from app.services.compatibility import ClassifiedChange

RiskLevel = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]


@dataclass
class ScoredChange:
    """ClassifiedChange enriched with deterministic risk score, severity, and rationale."""

    change_type: str
    category: str
    endpoint: str | None
    http_method: str | None
    old_value: object
    new_value: object
    is_breaking: bool
    compatibility_status: str
    risk_score: int
    severity: RiskLevel
    explanation: str


@dataclass
class ComparisonRiskSummary:
    """Aggregated comparison-level risk score, level, and transparent calculation metadata."""

    risk_score: int
    risk_level: RiskLevel
    max_change_score: int
    method: str
    description: str
    severity_counts: dict[str, int] = field(default_factory=dict)


def classify_risk_level(score: int) -> RiskLevel:
    """Map numeric risk score (0-100) to LOW, MEDIUM, HIGH, or CRITICAL.

    Thresholds:
        - 0-29: LOW
        - 30-59: MEDIUM
        - 60-84: HIGH
        - 85-100: CRITICAL
    """
    if score >= 85:
        return "CRITICAL"
    if score >= 60:
        return "HIGH"
    if score >= 30:
        return "MEDIUM"
    return "LOW"


class RiskEngine:
    """Assigns transparent, deterministic risk scores based on configurable rule weights.

    Note:
        Scores reflect deterministic severity weights configured for change categories,
        NOT statistical probabilities of production failure.

    Comparison Aggregation Method ('severity_count_anchored'):
        - If total_changes == 0, overall risk_score = 0 (LOW).
        - Otherwise, baseline = max(change.risk_score for all changes), ensuring a high-
          or critical-severity breaking change is never diluted by non-breaking additions.
        - Additional counts contribute configurable bounded adjustments:
          * extra_breaking_bonus = min(max_extra_breaking_bonus, max(0, breaking - 1) * per_extra_breaking_bonus)
          * review_bonus = min(max_review_required_bonus, review_required * per_review_required_bonus)
          * non_breaking_bonus = min(max_non_breaking_bonus, int(non_breaking * per_non_breaking_bonus))
        - If no breaking or review-required changes exist, total is capped at 29 (LOW).
        - Otherwise, overall score is clamped to [0, 100].
    """

    def __init__(self, weights: RiskWeightsConfig) -> None:
        self._weights = weights

    def score_changes(
        self, classified_changes: list[ClassifiedChange]
    ) -> tuple[list[ScoredChange], ComparisonRiskSummary]:
        """Score all classified changes and compute the overall comparison risk summary."""
        scored: list[ScoredChange] = []

        for item in classified_changes:
            weight = int(getattr(self._weights, item.risk_rule_key, self._weights.unknown_change))
            clamped_score = max(0, min(100, weight))
            severity = classify_risk_level(clamped_score)
            scored_explanation = (
                f"{item.explanation} [Risk score {clamped_score}/100 ({severity}) "
                f"from deterministic rule '{item.risk_rule_key}' with weight={weight}.]"
            )
            scored.append(
                ScoredChange(
                    change_type=item.change_type,
                    category=item.category,
                    endpoint=item.endpoint,
                    http_method=item.http_method,
                    old_value=item.old_value,
                    new_value=item.new_value,
                    is_breaking=item.is_breaking,
                    compatibility_status=item.compatibility_status,
                    risk_score=clamped_score,
                    severity=severity,
                    explanation=scored_explanation,
                )
            )

        summary = self._aggregate_comparison_risk(scored)
        return scored, summary

    def _aggregate_comparison_risk(
        self, scored_changes: list[ScoredChange]
    ) -> ComparisonRiskSummary:
        severity_counts: dict[str, int] = {
            "LOW": 0,
            "MEDIUM": 0,
            "HIGH": 0,
            "CRITICAL": 0,
        }
        if not scored_changes:
            return ComparisonRiskSummary(
                risk_score=0,
                risk_level="LOW",
                max_change_score=0,
                method="severity_count_anchored",
                description="No changes detected between specifications; risk score is 0 (LOW).",
                severity_counts=severity_counts,
            )

        for change in scored_changes:
            severity_counts[change.severity] = severity_counts.get(change.severity, 0) + 1

        max_score = max(change.risk_score for change in scored_changes)
        breaking_count = sum(1 for c in scored_changes if c.compatibility_status == "BREAKING")
        review_count = sum(
            1 for c in scored_changes if c.compatibility_status == "REVIEW_REQUIRED"
        )
        non_breaking_count = sum(
            1 for c in scored_changes if c.compatibility_status == "NON_BREAKING"
        )

        extra_breaking_bonus = min(
            self._weights.max_extra_breaking_bonus,
            max(0, breaking_count - 1) * self._weights.per_extra_breaking_bonus,
        )
        review_bonus = min(
            self._weights.max_review_required_bonus,
            review_count * self._weights.per_review_required_bonus,
        )
        non_breaking_bonus = min(
            self._weights.max_non_breaking_bonus,
            int(non_breaking_count * self._weights.per_non_breaking_bonus),
        )

        raw_score = max_score + extra_breaking_bonus + review_bonus + non_breaking_bonus
        if breaking_count == 0 and review_count == 0:
            overall_score = min(29, max(0, raw_score))
        else:
            overall_score = max(0, min(100, raw_score))

        risk_level = classify_risk_level(overall_score)

        return ComparisonRiskSummary(
            risk_score=overall_score,
            risk_level=risk_level,
            max_change_score=max_score,
            method="severity_count_anchored",
            description=(
                f"Anchored at max change severity score ({max_score}) + "
                f"breaking-count bonus (+{extra_breaking_bonus} across {breaking_count} breaking) + "
                f"review-required bonus (+{review_bonus} across {review_count} review-required) + "
                f"non-breaking volume bonus (+{non_breaking_bonus} across {non_breaking_count} non-breaking), "
                "capped at 100 (or 29 when no breaking/review-required changes exist)."
            ),
            severity_counts=severity_counts,
        )

"""Unit tests for deterministic 4-tier risk scoring engine."""

from app.core.config import RiskWeightsConfig
from app.services.compatibility import ClassifiedChange
from app.services.risk_engine import RiskEngine, classify_risk_level


def test_risk_level_thresholds() -> None:
    assert classify_risk_level(0) == "LOW"
    assert classify_risk_level(29) == "LOW"
    assert classify_risk_level(30) == "MEDIUM"
    assert classify_risk_level(59) == "MEDIUM"
    assert classify_risk_level(60) == "HIGH"
    assert classify_risk_level(84) == "HIGH"
    assert classify_risk_level(85) == "CRITICAL"
    assert classify_risk_level(100) == "CRITICAL"


def test_risk_scoring_is_deterministic_and_uses_configurable_weights() -> None:
    weights = RiskWeightsConfig(
        removed_endpoint=100,
        added_endpoint=5,
        added_optional_response_property=10,
    )
    engine = RiskEngine(weights=weights)

    changes = [
        ClassifiedChange(
            change_type="removed_endpoint",
            category="endpoint",
            endpoint="/legacy",
            http_method=None,
            old_value={"path": "/legacy"},
            new_value=None,
            is_breaking=True,
            compatibility_status="BREAKING",
            risk_rule_key="removed_endpoint",
            explanation="Removed endpoint.",
        ),
        ClassifiedChange(
            change_type="added_endpoint",
            category="endpoint",
            endpoint="/v2/items",
            http_method=None,
            old_value=None,
            new_value={"path": "/v2/items"},
            is_breaking=False,
            compatibility_status="NON_BREAKING",
            risk_rule_key="added_endpoint",
            explanation="Added endpoint.",
        ),
    ]

    scored_1, summary_1 = engine.score_changes(changes)
    scored_2, summary_2 = engine.score_changes(changes)

    assert scored_1 == scored_2
    assert summary_1 == summary_2
    assert scored_1[0].risk_score == 100
    assert scored_1[0].severity == "CRITICAL"
    assert scored_1[1].risk_score == 5
    assert scored_1[1].severity == "LOW"
    assert summary_1.risk_score == 100
    assert summary_1.risk_level == "CRITICAL"
    assert summary_1.severity_counts == {"LOW": 1, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 1}


def test_high_severity_change_not_diluted_by_low_risk_additions() -> None:
    engine = RiskEngine(weights=RiskWeightsConfig())
    changes = [
        ClassifiedChange(
            change_type="removed_response_property",
            category="response",
            endpoint="/users",
            http_method="GET",
            old_value={"property": "email"},
            new_value=None,
            is_breaking=True,
            compatibility_status="BREAKING",
            risk_rule_key="removed_response_property",
            explanation="Removed email.",
        )
    ] + [
        ClassifiedChange(
            change_type="added_response_property",
            category="response",
            endpoint="/users",
            http_method="GET",
            old_value=None,
            new_value={"property": f"extra_{idx}", "required": False},
            is_breaking=False,
            compatibility_status="NON_BREAKING",
            risk_rule_key="added_optional_response_property",
            explanation="Added optional field.",
        )
        for idx in range(20)
    ]

    _, summary = engine.score_changes(changes)
    assert summary.risk_score >= 85
    assert summary.risk_level == "CRITICAL"


def test_no_changes_produces_zero_low_risk() -> None:
    engine = RiskEngine(weights=RiskWeightsConfig())
    scored, summary = engine.score_changes([])
    assert scored == []
    assert summary.risk_score == 0
    assert summary.risk_level == "LOW"

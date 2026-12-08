"""Unit tests for deterministic modular compatibility classification rules."""

from pathlib import Path

from app.services.compatibility import CompatibilityAnalyzer
from app.services.diff_engine import DetectedChange, DiffEngine
from app.services.spec_parser import parse_and_validate_specification


def test_compatible_spec_produces_zero_breaking_changes(sample_specs_dir: Path) -> None:
    _, old_spec = parse_and_validate_specification(
        (sample_specs_dir / "original_api.json").read_bytes(), "json"
    )
    _, new_spec = parse_and_validate_specification(
        (sample_specs_dir / "compatible_api.json").read_bytes(), "json"
    )

    diffs = DiffEngine().compare(old_spec, new_spec)
    classified = CompatibilityAnalyzer().analyze(diffs)

    assert len(classified) > 0
    assert all(not item.is_breaking for item in classified)
    assert all(item.compatibility_status == "NON_BREAKING" for item in classified)


def test_breaking_spec_classifies_all_expected_breaking_rules(
    sample_specs_dir: Path,
) -> None:
    _, old_spec = parse_and_validate_specification(
        (sample_specs_dir / "original_api.json").read_bytes(), "json"
    )
    _, new_spec = parse_and_validate_specification(
        (sample_specs_dir / "breaking_api.json").read_bytes(), "json"
    )

    diffs = DiffEngine().compare(old_spec, new_spec)
    classified = CompatibilityAnalyzer().analyze(diffs)
    breaking = [c for c in classified if c.compatibility_status == "BREAKING"]
    breaking_types = {c.change_type for c in breaking}

    assert "removed_endpoint" in breaking_types
    assert "removed_http_operation" in breaking_types
    assert "removed_response_property" in breaking_types
    assert "changed_response_type" in breaking_types
    assert "changed_request_parameter_required" in breaking_types
    assert "removed_request_parameter" in breaking_types
    assert "added_request_body_property" in breaking_types


def test_ambiguous_changes_classified_as_review_required() -> None:
    diffs = [
        DetectedChange(
            change_type="path_parameter_renamed",
            category="endpoint",
            endpoint="/users/{userId}",
            http_method=None,
            old_value={"path_parameters": ["id"]},
            new_value={"path_parameters": ["userId"]},
        ),
        DetectedChange(
            change_type="unresolved_reference",
            category="response",
            endpoint="/users",
            http_method="GET",
            old_value={"property": "profile", "ref": None},
            new_value={"property": "profile", "ref": "external.yaml#/Profile"},
        ),
    ]

    classified = CompatibilityAnalyzer().analyze(diffs)
    assert all(c.compatibility_status == "REVIEW_REQUIRED" for c in classified)
    assert all(not c.is_breaking for c in classified)


def test_security_compatibility_rules() -> None:
    diffs = [
        DetectedChange(
            change_type="added_security_requirement",
            category="security",
            endpoint="/items",
            http_method="GET",
            old_value={"security": []},
            new_value={"security": [{"BearerAuth": []}]},
        ),
        DetectedChange(
            change_type="added_security_alternative",
            category="security",
            endpoint="/items",
            http_method="POST",
            old_value={"security": [{"BearerAuth": []}]},
            new_value={"security": [{"BearerAuth": []}, {"ApiKeyAuth": []}]},
        ),
        DetectedChange(
            change_type="removed_security_requirement",
            category="security",
            endpoint="/public",
            http_method="GET",
            old_value={"security": [{"BearerAuth": []}]},
            new_value={"security": []},
        ),
    ]

    classified = CompatibilityAnalyzer().analyze(diffs)
    assert classified[0].compatibility_status == "BREAKING"
    assert classified[1].compatibility_status == "NON_BREAKING"
    assert classified[2].compatibility_status == "REVIEW_REQUIRED"


def test_request_vs_response_type_directionality() -> None:
    diffs = [
        # Widening integer -> number in request is NON_BREAKING
        DetectedChange(
            change_type="changed_request_parameter_type",
            category="request_parameter",
            endpoint="/items",
            http_method="GET",
            old_value={"property": "query.price", "type": "integer", "format": None, "nullable": False},
            new_value={"property": "query.price", "type": "number", "format": None, "nullable": False},
        ),
        # Widening integer -> number in response is BREAKING
        DetectedChange(
            change_type="changed_response_type",
            category="response",
            endpoint="/items",
            http_method="GET",
            old_value={"property": "price", "type": "integer", "format": None, "nullable": False, "status_code": "200"},
            new_value={"property": "price", "type": "number", "format": None, "nullable": False, "status_code": "200"},
        ),
    ]

    classified = CompatibilityAnalyzer().analyze(diffs)
    assert classified[0].compatibility_status == "NON_BREAKING"
    assert classified[1].compatibility_status == "BREAKING"

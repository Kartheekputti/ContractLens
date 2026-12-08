"""Unit tests for the OpenAPI specification comparison (diff) engine."""

import json
from pathlib import Path

from app.services.diff_engine import DiffEngine
from app.services.spec_parser import parse_and_validate_specification


def _parse_file(path: Path, fmt: str = "json"):
    _, parsed = parse_and_validate_specification(path.read_bytes(), fmt)
    return parsed


def _parse_dict(spec: dict):
    _, parsed = parse_and_validate_specification(json.dumps(spec).encode("utf-8"), "json")
    return parsed


def test_diff_compatible_changes(sample_specs_dir: Path) -> None:
    old_spec = _parse_file(sample_specs_dir / "original_api.json")
    new_spec = _parse_file(sample_specs_dir / "compatible_api.json")

    changes = DiffEngine().compare(old_spec, new_spec)
    change_types = {c.change_type for c in changes}

    assert "added_endpoint" in change_types
    assert "added_request_parameter" in change_types
    assert "added_response_property" in change_types
    assert "added_request_body_property" in change_types
    assert "added_response_status" in change_types
    assert "removed_endpoint" not in change_types
    assert "removed_response_property" not in change_types


def test_diff_breaking_changes(sample_specs_dir: Path) -> None:
    old_spec = _parse_file(sample_specs_dir / "original_api.json")
    new_spec = _parse_file(sample_specs_dir / "breaking_api.json")

    changes = DiffEngine().compare(old_spec, new_spec)
    pairs = {(c.change_type, c.endpoint, c.http_method) for c in changes}

    assert ("removed_endpoint", "/orders", None) in pairs
    assert ("removed_http_operation", "/users/{id}", "DELETE") in pairs
    assert ("removed_request_parameter", "/users", "GET") in pairs
    assert ("changed_request_parameter_required", "/users", "GET") in pairs
    assert ("changed_response_type", "/users", "GET") in pairs
    assert ("removed_response_property", "/users", "GET") in pairs
    assert ("added_request_body_property", "/users", "POST") in pairs


def test_diff_path_parameter_rename_and_nested_schema(sample_specs_dir: Path) -> None:
    old_spec = _parse_file(sample_specs_dir / "original_api.json")
    new_spec = _parse_file(sample_specs_dir / "modified_api.json")

    changes = DiffEngine().compare(old_spec, new_spec)

    # /users/{id} -> /users/{userId} must be matched as path_parameter_renamed, not removed+added
    renamed = [c for c in changes if c.change_type == "path_parameter_renamed"]
    assert len(renamed) == 1
    assert renamed[0].old_value["path_parameters"] == ["id"]
    assert renamed[0].new_value["path_parameters"] == ["userId"]

    removed_endpoints = [c for c in changes if c.change_type == "removed_endpoint"]
    assert removed_endpoints == []

    # Nested array item property addition: orders[].currency on GET /orders
    added_order_props = [
        c
        for c in changes
        if c.change_type == "added_response_property"
        and c.endpoint == "/orders"
        and c.new_value.get("property") == "orders[].currency"
    ]
    assert len(added_order_props) == 1

    # Nested object property type change: address.postalCode string -> integer
    postal_type_changes = [
        c
        for c in changes
        if c.change_type == "changed_response_type"
        and c.endpoint == "/users/{userId}"
        and c.new_value.get("property") == "address.postalCode"
    ]
    assert len(postal_type_changes) == 1
    assert postal_type_changes[0].old_value["type"] == "string"
    assert postal_type_changes[0].new_value["type"] == "integer"


def test_diff_does_not_guess_property_renames() -> None:
    base = {
        "openapi": "3.0.3",
        "info": {"title": "Rename Test", "version": "1.0.0"},
        "paths": {
            "/items": {
                "get": {
                    "responses": {
                        "200": {
                            "description": "ok",
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {"fullName": {"type": "string"}},
                                    }
                                }
                            },
                        }
                    }
                }
            }
        },
    }
    updated = {
        "openapi": "3.0.3",
        "info": {"title": "Rename Test", "version": "2.0.0"},
        "paths": {
            "/items": {
                "get": {
                    "responses": {
                        "200": {
                            "description": "ok",
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {"name": {"type": "string"}},
                                    }
                                }
                            },
                        }
                    }
                }
            }
        },
    }

    changes = DiffEngine().compare(_parse_dict(base), _parse_dict(updated))
    assert any(
        c.change_type == "removed_response_property"
        and c.old_value["property"] == "fullName"
        for c in changes
    )
    assert any(
        c.change_type == "added_response_property"
        and c.new_value["property"] == "name"
        for c in changes
    )


def test_diff_security_changes() -> None:
    old_spec = {
        "openapi": "3.0.3",
        "info": {"title": "Auth API", "version": "1.0.0"},
        "components": {
            "securitySchemes": {
                "ApiKeyAuth": {"type": "apiKey", "in": "header", "name": "X-API-Key"}
            }
        },
        "paths": {
            "/items": {
                "get": {"responses": {"200": {"description": "ok"}}},
                "post": {
                    "security": [{"ApiKeyAuth": []}],
                    "responses": {"201": {"description": "created"}},
                },
            }
        },
    }
    new_spec = {
        "openapi": "3.0.3",
        "info": {"title": "Auth API", "version": "2.0.0"},
        "components": {
            "securitySchemes": {
                "ApiKeyAuth": {"type": "apiKey", "in": "header", "name": "Authorization"}
            }
        },
        "paths": {
            "/items": {
                "get": {
                    "security": [{"ApiKeyAuth": []}],
                    "responses": {"200": {"description": "ok"}},
                },
                "post": {
                    "security": [],
                    "responses": {"201": {"description": "created"}},
                },
            }
        },
    }

    changes = DiffEngine().compare(_parse_dict(old_spec), _parse_dict(new_spec))
    types_by_method = {(c.change_type, c.http_method) for c in changes}

    assert ("added_security_requirement", "GET") in types_by_method
    assert ("removed_security_requirement", "POST") in types_by_method
    assert ("changed_security_scheme", None) in types_by_method

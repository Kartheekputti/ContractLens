"""Unit tests for OpenAPI specification parsing, validation, and file safety."""

import json
from pathlib import Path

import pytest

from app.core.exceptions import InvalidSpecificationError, UnsupportedFileFormatError
from app.services.spec_parser import parse_and_validate_specification
from app.utils.file_utils import detect_spec_format, sanitize_filename


def test_parse_valid_json_specification(sample_specs_dir: Path) -> None:
    raw = (sample_specs_dir / "original_api.json").read_bytes()
    spec_dict, parsed = parse_and_validate_specification(raw, "json")

    assert spec_dict["openapi"] == "3.0.3"
    assert parsed.api_title == "User & Order Service API"
    assert parsed.api_version == "1.0.0"
    assert "/users" in parsed.endpoints
    assert "/users/{param_0}" in parsed.endpoints
    assert "/orders" in parsed.endpoints
    assert "GET" in parsed.endpoints["/users"].operations
    assert "POST" in parsed.endpoints["/users"].operations

    user_schema = parsed.component_schemas["User"]
    assert "address" in user_schema.properties
    assert "city" in user_schema.properties["address"].properties
    assert {"id", "email", "age"} == user_schema.required


def test_parse_valid_yaml_specification(sample_specs_dir: Path) -> None:
    raw = (sample_specs_dir / "original_api.yaml").read_bytes()
    spec_dict, parsed = parse_and_validate_specification(raw, "yaml")

    assert spec_dict["openapi"] == "3.0.3"
    assert parsed.api_title == "User & Order Service API"
    assert parsed.api_version == "1.0.0"
    assert "/users" in parsed.endpoints
    assert "/users/{param_0}" in parsed.endpoints


def test_reject_invalid_openapi_specification(sample_specs_dir: Path) -> None:
    raw = (sample_specs_dir / "invalid_api.json").read_bytes()
    with pytest.raises(InvalidSpecificationError):
        parse_and_validate_specification(raw, "json")


def test_reject_swagger_2_specification() -> None:
    swagger_2 = json.dumps(
        {
            "swagger": "2.0",
            "info": {"title": "Legacy", "version": "1.0.0"},
            "paths": {},
        }
    ).encode("utf-8")
    with pytest.raises(InvalidSpecificationError, match="OpenAPI 2.0"):
        parse_and_validate_specification(swagger_2, "json")


def test_reject_malformed_json_and_yaml() -> None:
    with pytest.raises(InvalidSpecificationError, match="Invalid JSON"):
        parse_and_validate_specification(b"{bad json", "json")

    with pytest.raises(InvalidSpecificationError, match="Invalid YAML"):
        parse_and_validate_specification(b"openapi: [unclosed", "yaml")


def test_circular_ref_does_not_recurse_infinitely() -> None:
    circular_spec = {
        "openapi": "3.0.3",
        "info": {"title": "Tree API", "version": "1.0.0"},
        "paths": {
            "/tree": {
                "get": {
                    "responses": {
                        "200": {
                            "description": "Tree root",
                            "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/TreeNode"}
                                }
                            },
                        }
                    }
                }
            }
        },
        "components": {
            "schemas": {
                "TreeNode": {
                    "type": "object",
                    "properties": {
                        "value": {"type": "string"},
                        "child": {"$ref": "#/components/schemas/TreeNode"},
                    },
                }
            }
        },
    }
    raw = json.dumps(circular_spec).encode("utf-8")
    _, parsed = parse_and_validate_specification(raw, "json")
    node_schema = parsed.component_schemas["TreeNode"]
    assert node_schema.properties["child"].recursive_ref == "#/components/schemas/TreeNode"


def test_filename_sanitization_and_extension_validation() -> None:
    assert sanitize_filename("my_api.yaml") == "my_api.yaml"
    assert detect_spec_format("my_api.yaml") == "yaml"
    assert detect_spec_format("my_api.YML") == "yaml"
    assert detect_spec_format("my_api.json") == "json"

    with pytest.raises(UnsupportedFileFormatError):
        sanitize_filename("../secret/api.json")

    with pytest.raises(UnsupportedFileFormatError):
        sanitize_filename("dir\\api.json")

    with pytest.raises(UnsupportedFileFormatError):
        detect_spec_format("notes.txt")


def test_parse_security_schemes_and_operation_requirements() -> None:
    secured_spec = {
        "openapi": "3.0.3",
        "info": {"title": "Secured API", "version": "1.0.0"},
        "security": [{"BearerAuth": []}],
        "components": {
            "securitySchemes": {
                "BearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "bearerFormat": "JWT",
                }
            }
        },
        "paths": {
            "/private": {
                "get": {
                    "responses": {"200": {"description": "ok"}},
                }
            },
            "/public": {
                "get": {
                    "security": [],
                    "responses": {"200": {"description": "ok"}},
                }
            },
        },
    }
    raw = json.dumps(secured_spec).encode("utf-8")
    _, parsed = parse_and_validate_specification(raw, "json")

    assert "BearerAuth" in parsed.security_schemes
    assert parsed.security_schemes["BearerAuth"].scheme_type == "http"
    assert parsed.security_schemes["BearerAuth"].scheme == "bearer"
    assert parsed.endpoints["/private"].operations["GET"].security_requirements == [
        {"BearerAuth": []}
    ]
    assert parsed.endpoints["/public"].operations["GET"].security_requirements == []

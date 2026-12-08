"""OpenAPI 3.x specification parser, validator, and schema extractor."""

from dataclasses import dataclass, field
from datetime import date, datetime
import json
import logging
from typing import Any, Optional

from openapi_spec_validator import validate as validate_openapi_spec
from openapi_spec_validator.validation.exceptions import OpenAPIValidationError
import yaml

from app.core.exceptions import InvalidSpecificationError
from app.schemas.specification import ParsedEndpointSummary, ParsedSpecificationSummary
from app.utils.path_utils import extract_path_parameter_names, normalize_endpoint_path

logger = logging.getLogger(__name__)

HTTP_METHODS: tuple[str, ...] = (
    "get",
    "put",
    "post",
    "delete",
    "options",
    "head",
    "patch",
    "trace",
)


@dataclass
class ParsedSchema:
    """Normalized recursive representation of an OpenAPI Schema Object."""

    schema_type: Optional[str] = None
    schema_format: Optional[str] = None
    nullable: bool = False
    enum_values: Optional[list[Any]] = None
    properties: dict[str, "ParsedSchema"] = field(default_factory=dict)
    required: set[str] = field(default_factory=set)
    items: Optional["ParsedSchema"] = None
    additional_properties: Optional[Any] = None
    composition: Optional[str] = None
    variants: list["ParsedSchema"] = field(default_factory=list)
    unresolved_ref: Optional[str] = None
    recursive_ref: Optional[str] = None
    unsupported_features: list[str] = field(default_factory=list)

    def type_descriptor(self) -> dict[str, Any]:
        """Return a JSON-serializable summary of this schema's type signature."""
        descriptor: dict[str, Any] = {
            "type": self.schema_type or "any",
        }
        if self.schema_format:
            descriptor["format"] = self.schema_format
        if self.nullable:
            descriptor["nullable"] = True
        if self.enum_values is not None:
            descriptor["enum"] = self.enum_values
        if self.composition:
            descriptor["composition"] = self.composition
        if self.unresolved_ref:
            descriptor["unresolved_ref"] = self.unresolved_ref
        if self.recursive_ref:
            descriptor["recursive_ref"] = self.recursive_ref
        if self.schema_type == "array" and self.items is not None:
            descriptor["items"] = self.items.type_descriptor()
        return descriptor


@dataclass
class ParsedParameter:
    """Normalized OpenAPI parameter (path, query, header, cookie)."""

    name: str
    location: str
    required: bool
    schema: ParsedSchema


@dataclass
class ParsedMediaType:
    """Normalized media type schema wrapper."""

    media_type: str
    schema: Optional[ParsedSchema] = None


@dataclass
class ParsedRequestBody:
    """Normalized OpenAPI requestBody."""

    required: bool
    content: dict[str, ParsedMediaType] = field(default_factory=dict)


@dataclass
class ParsedResponse:
    """Normalized OpenAPI response for a status code."""

    status_code: str
    description: str
    content: dict[str, ParsedMediaType] = field(default_factory=dict)


@dataclass
class ParsedSecurityScheme:
    """Normalized OpenAPI Security Scheme Object."""

    name: str
    scheme_type: str
    scheme: Optional[str] = None
    bearer_format: Optional[str] = None
    location: Optional[str] = None
    param_name: Optional[str] = None
    flows: Optional[dict[str, Any]] = None
    open_id_connect_url: Optional[str] = None

    def descriptor(self) -> dict[str, Any]:
        """Return a JSON-serializable summary of this security scheme."""
        data: dict[str, Any] = {"name": self.name, "type": self.scheme_type}
        if self.scheme:
            data["scheme"] = self.scheme
        if self.bearer_format:
            data["bearerFormat"] = self.bearer_format
        if self.location:
            data["in"] = self.location
        if self.param_name:
            data["paramName"] = self.param_name
        if self.flows is not None:
            data["flows"] = self.flows
        if self.open_id_connect_url:
            data["openIdConnectUrl"] = self.open_id_connect_url
        return data


@dataclass
class ParsedOperation:
    """Normalized HTTP operation under a path."""

    method: str
    operation_id: Optional[str] = None
    summary: Optional[str] = None
    parameters: dict[tuple[str, str], ParsedParameter] = field(default_factory=dict)
    request_body: Optional[ParsedRequestBody] = None
    responses: dict[str, ParsedResponse] = field(default_factory=dict)
    security_requirements: list[dict[str, list[str]]] = field(default_factory=list)


@dataclass
class ParsedEndpoint:
    """Normalized OpenAPI path item."""

    raw_path: str
    normalized_path: str
    path_parameter_names: list[str]
    operations: dict[str, ParsedOperation] = field(default_factory=dict)


@dataclass
class ParsedSpecification:
    """Complete parsed representation of an OpenAPI 3.x specification."""

    openapi_version: str
    api_title: str
    api_version: str
    endpoints: dict[str, ParsedEndpoint] = field(default_factory=dict)
    component_schemas: dict[str, ParsedSchema] = field(default_factory=dict)
    security_schemes: dict[str, ParsedSecurityScheme] = field(default_factory=dict)
    global_security: list[dict[str, list[str]]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_summary(self) -> ParsedSpecificationSummary:
        """Convert parsed specification into an API response summary."""
        endpoint_summaries = [
            ParsedEndpointSummary(
                path=ep.raw_path,
                normalized_path=ep.normalized_path,
                methods=sorted(ep.operations.keys()),
            )
            for ep in sorted(self.endpoints.values(), key=lambda item: item.raw_path)
        ]
        op_count = sum(len(ep.operations) for ep in self.endpoints.values())
        return ParsedSpecificationSummary(
            openapi_version=self.openapi_version,
            api_title=self.api_title,
            api_version=self.api_version,
            endpoint_count=len(self.endpoints),
            operation_count=op_count,
            component_schema_count=len(self.component_schemas),
            security_schemes=sorted(self.security_schemes.keys()),
            endpoints=endpoint_summaries,
            warnings=list(dict.fromkeys(self.warnings)),
        )


def _normalize_yaml_value(value: Any) -> Any:
    """Convert YAML-native types (e.g., date/datetime, int keys) into JSON-safe structures."""
    if isinstance(value, dict):
        return {str(k): _normalize_yaml_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_normalize_yaml_value(item) for item in value]
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    raise InvalidSpecificationError(
        f"Unsupported YAML data type '{type(value).__name__}' in specification."
    )


def parse_raw_document(raw_bytes: bytes, spec_format: str) -> dict[str, Any]:
    """Safely parse raw JSON or YAML bytes into a JSON-compatible dictionary."""
    if not raw_bytes or not raw_bytes.strip():
        raise InvalidSpecificationError("Specification file is empty.")

    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise InvalidSpecificationError(
            "Specification file must be valid UTF-8 text."
        ) from exc

    if spec_format == "json":
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise InvalidSpecificationError(
                f"Invalid JSON syntax at line {exc.lineno}, column {exc.colno}: {exc.msg}."
            ) from exc
    elif spec_format == "yaml":
        try:
            parsed = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise InvalidSpecificationError(f"Invalid YAML syntax: {exc}") from exc
        if isinstance(parsed, dict):
            parsed = _normalize_yaml_value(parsed)
    else:
        raise InvalidSpecificationError(f"Unsupported specification format '{spec_format}'.")

    if not isinstance(parsed, dict):
        raise InvalidSpecificationError(
            "OpenAPI specification root must be a JSON/YAML object."
        )

    return parsed


def validate_openapi_document(spec_dict: dict[str, Any]) -> None:
    """Validate that a parsed dictionary is a compliant OpenAPI 3.x specification."""
    if "swagger" in spec_dict and "openapi" not in spec_dict:
        raise InvalidSpecificationError(
            "Swagger / OpenAPI 2.0 specifications are not supported. Please provide an OpenAPI 3.x document.",
            details={"detected_swagger_version": str(spec_dict.get("swagger"))},
        )

    openapi_version = spec_dict.get("openapi")
    if not isinstance(openapi_version, str) or not openapi_version.strip():
        raise InvalidSpecificationError(
            "Missing or invalid 'openapi' version field. Expected OpenAPI 3.x (e.g., '3.0.3' or '3.1.0')."
        )

    if not openapi_version.strip().startswith("3."):
        raise InvalidSpecificationError(
            f"Unsupported OpenAPI version '{openapi_version}'. Only OpenAPI 3.x is supported.",
            details={"openapi_version": openapi_version},
        )

    try:
        validate_openapi_spec(spec_dict)
    except OpenAPIValidationError as exc:
        raise InvalidSpecificationError(
            f"OpenAPI 3.x validation failed: {exc}",
            details={"validation_error": str(exc)},
        ) from exc
    except Exception as exc:
        raise InvalidSpecificationError(
            f"OpenAPI 3.x validation failed: {exc}",
            details={"validation_error": str(exc)},
        ) from exc


class OpenAPISpecParser:
    """Parses a validated OpenAPI 3.x dictionary into structured domain models."""

    def __init__(self, spec_dict: dict[str, Any]) -> None:
        self._spec = spec_dict
        self._warnings: list[str] = []

    def parse(self) -> ParsedSpecification:
        """Extract metadata, component schemas, paths, operations, parameters, and schemas."""
        info = self._spec.get("info", {})
        if not isinstance(info, dict):
            info = {}

        openapi_version = str(self._spec.get("openapi", ""))
        api_title = str(info.get("title", "Untitled API"))
        api_version = str(info.get("version", "0.0.0"))

        component_schemas: dict[str, ParsedSchema] = {}
        security_schemes: dict[str, ParsedSecurityScheme] = {}
        components = self._spec.get("components", {})
        if isinstance(components, dict):
            raw_schemas = components.get("schemas", {})
            if isinstance(raw_schemas, dict):
                for schema_name, schema_obj in raw_schemas.items():
                    if isinstance(schema_obj, dict):
                        ref = f"#/components/schemas/{schema_name}"
                        component_schemas[str(schema_name)] = self._parse_schema(
                            schema_obj, visited_refs=frozenset({ref})
                        )
            raw_sec_schemes = components.get("securitySchemes", {})
            if isinstance(raw_sec_schemes, dict):
                for sec_name, sec_obj in raw_sec_schemes.items():
                    if isinstance(sec_obj, dict):
                        security_schemes[str(sec_name)] = self._parse_security_scheme(
                            str(sec_name), sec_obj
                        )

        global_security = self._parse_security_requirements(self._spec.get("security"))

        endpoints: dict[str, ParsedEndpoint] = {}
        raw_paths = self._spec.get("paths", {})
        if isinstance(raw_paths, dict):
            for raw_path, path_item in raw_paths.items():
                if not isinstance(path_item, dict):
                    continue
                resolved_path_item = self._resolve_object(path_item, frozenset())
                if not isinstance(resolved_path_item, dict):
                    continue

                normalized = normalize_endpoint_path(str(raw_path))
                path_param_names = extract_path_parameter_names(str(raw_path))
                path_level_params = self._parse_parameters(
                    resolved_path_item.get("parameters", [])
                )

                operations: dict[str, ParsedOperation] = {}
                for method_lower in HTTP_METHODS:
                    raw_op = resolved_path_item.get(method_lower)
                    if not isinstance(raw_op, dict):
                        continue

                    op_params = dict(path_level_params)
                    op_params.update(self._parse_parameters(raw_op.get("parameters", [])))

                    request_body = self._parse_request_body(raw_op.get("requestBody"))
                    responses = self._parse_responses(raw_op.get("responses", {}))
                    op_security = (
                        self._parse_security_requirements(raw_op.get("security"))
                        if "security" in raw_op
                        else list(global_security)
                    )

                    operations[method_lower.upper()] = ParsedOperation(
                        method=method_lower.upper(),
                        operation_id=raw_op.get("operationId"),
                        summary=raw_op.get("summary"),
                        parameters=op_params,
                        request_body=request_body,
                        responses=responses,
                        security_requirements=op_security,
                    )

                if normalized in endpoints:
                    self._warnings.append(
                        f"Multiple paths normalized to '{normalized}': "
                        f"'{endpoints[normalized].raw_path}' and '{raw_path}'."
                    )

                endpoints[normalized] = ParsedEndpoint(
                    raw_path=str(raw_path),
                    normalized_path=normalized,
                    path_parameter_names=path_param_names,
                    operations=operations,
                )

        return ParsedSpecification(
            openapi_version=openapi_version,
            api_title=api_title,
            api_version=api_version,
            endpoints=endpoints,
            component_schemas=component_schemas,
            security_schemes=security_schemes,
            global_security=global_security,
            warnings=list(dict.fromkeys(self._warnings)),
        )

    def _parse_security_scheme(
        self, name: str, raw_scheme: dict[str, Any]
    ) -> ParsedSecurityScheme:
        """Parse an OpenAPI Security Scheme Object."""
        resolved = self._resolve_object(raw_scheme, frozenset())
        flows = resolved.get("flows")
        return ParsedSecurityScheme(
            name=name,
            scheme_type=str(resolved.get("type", "unknown")),
            scheme=str(resolved["scheme"]) if resolved.get("scheme") is not None else None,
            bearer_format=(
                str(resolved["bearerFormat"])
                if resolved.get("bearerFormat") is not None
                else None
            ),
            location=str(resolved["in"]) if resolved.get("in") is not None else None,
            param_name=str(resolved["name"]) if resolved.get("name") is not None else None,
            flows=dict(flows) if isinstance(flows, dict) else None,
            open_id_connect_url=(
                str(resolved["openIdConnectUrl"])
                if resolved.get("openIdConnectUrl") is not None
                else None
            ),
        )

    def _parse_security_requirements(
        self, raw_security: Any
    ) -> list[dict[str, list[str]]]:
        """Parse and normalize an OpenAPI security requirement list."""
        if not isinstance(raw_security, list):
            return []
        normalized: list[dict[str, list[str]]] = []
        for req in raw_security:
            if not isinstance(req, dict):
                continue
            entry = {
                str(scheme_name): sorted(str(scope) for scope in scopes)
                if isinstance(scopes, list)
                else []
                for scheme_name, scopes in sorted(req.items())
            }
            normalized.append(entry)
        return normalized

    def _resolve_json_pointer(self, ref: str) -> Optional[Any]:
        """Resolve a local JSON pointer reference such as '#/components/schemas/User'."""
        if not ref.startswith("#/"):
            self._warnings.append(
                f"External or non-local reference '{ref}' is not supported and was left unresolved."
            )
            return None

        parts = ref[2:].split("/")
        current: Any = self._spec
        for raw_part in parts:
            part = raw_part.replace("~1", "/").replace("~0", "~")
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                self._warnings.append(f"Unresolved local reference '{ref}'.")
                return None
        return current

    def _resolve_object(
        self, obj: dict[str, Any], visited_refs: frozenset[str]
    ) -> dict[str, Any]:
        """Resolve a single-level or chained $ref on an OpenAPI object."""
        current = obj
        seen = set(visited_refs)
        while isinstance(current, dict) and "$ref" in current:
            ref = str(current["$ref"])
            if ref in seen:
                return {"$recursive_ref": ref}
            seen.add(ref)
            resolved = self._resolve_json_pointer(ref)
            if not isinstance(resolved, dict):
                return {"$unresolved_ref": ref}
            # In OpenAPI 3.1, sibling keywords alongside $ref are allowed
            merged = dict(resolved)
            for key, value in current.items():
                if key != "$ref" and key not in merged:
                    merged[key] = value
            current = merged
        return current

    def _parse_parameters(
        self, raw_params: Any
    ) -> dict[tuple[str, str], ParsedParameter]:
        """Parse parameter list into a dict keyed by (name, location)."""
        params: dict[tuple[str, str], ParsedParameter] = {}
        if not isinstance(raw_params, list):
            return params

        for raw_param in raw_params:
            if not isinstance(raw_param, dict):
                continue
            resolved = self._resolve_object(raw_param, frozenset())
            if "$unresolved_ref" in resolved:
                self._warnings.append(
                    f"Skipping parameter with unresolved reference '{resolved['$unresolved_ref']}'."
                )
                continue
            name = resolved.get("name")
            location = resolved.get("in")
            if not isinstance(name, str) or not isinstance(location, str):
                continue

            required = bool(resolved.get("required", False))
            if location == "path":
                required = True

            raw_schema = resolved.get("schema")
            if isinstance(raw_schema, dict):
                schema = self._parse_schema(raw_schema, frozenset())
            else:
                schema = ParsedSchema(schema_type="any")

            params[(name, location)] = ParsedParameter(
                name=name,
                location=location,
                required=required,
                schema=schema,
            )
        return params

    def _parse_request_body(self, raw_body: Any) -> Optional[ParsedRequestBody]:
        """Parse operation requestBody and all media-type schemas."""
        if not isinstance(raw_body, dict):
            return None
        resolved = self._resolve_object(raw_body, frozenset())
        if "$unresolved_ref" in resolved:
            return ParsedRequestBody(
                required=False,
                content={
                    "_unresolved": ParsedMediaType(
                        media_type="_unresolved",
                        schema=ParsedSchema(
                            schema_type="unresolved",
                            unresolved_ref=str(resolved["$unresolved_ref"]),
                        ),
                    )
                },
            )

        required = bool(resolved.get("required", False))
        content = self._parse_content_map(resolved.get("content", {}))
        return ParsedRequestBody(required=required, content=content)

    def _parse_responses(self, raw_responses: Any) -> dict[str, ParsedResponse]:
        """Parse operation responses mapped by status code."""
        responses: dict[str, ParsedResponse] = {}
        if not isinstance(raw_responses, dict):
            return responses

        for status_code, raw_resp in raw_responses.items():
            if not isinstance(raw_resp, dict):
                continue
            resolved = self._resolve_object(raw_resp, frozenset())
            if "$unresolved_ref" in resolved:
                responses[str(status_code)] = ParsedResponse(
                    status_code=str(status_code),
                    description="",
                    content={
                        "_unresolved": ParsedMediaType(
                            media_type="_unresolved",
                            schema=ParsedSchema(
                                schema_type="unresolved",
                                unresolved_ref=str(resolved["$unresolved_ref"]),
                            ),
                        )
                    },
                )
                continue

            description = str(resolved.get("description", ""))
            content = self._parse_content_map(resolved.get("content", {}))
            responses[str(status_code)] = ParsedResponse(
                status_code=str(status_code),
                description=description,
                content=content,
            )
        return responses

    def _parse_content_map(self, raw_content: Any) -> dict[str, ParsedMediaType]:
        """Parse OpenAPI content map (media type -> schema)."""
        content_map: dict[str, ParsedMediaType] = {}
        if not isinstance(raw_content, dict):
            return content_map

        for media_type, media_obj in raw_content.items():
            if not isinstance(media_obj, dict):
                continue
            raw_schema = media_obj.get("schema")
            parsed_schema = (
                self._parse_schema(raw_schema, frozenset())
                if isinstance(raw_schema, dict)
                else None
            )
            content_map[str(media_type)] = ParsedMediaType(
                media_type=str(media_type),
                schema=parsed_schema,
            )
        return content_map

    def _parse_schema(
        self, raw_schema: dict[str, Any], visited_refs: frozenset[str]
    ) -> ParsedSchema:
        """Recursively parse an OpenAPI schema object, handling $ref, allOf, oneOf, anyOf, objects, and arrays."""
        if "$ref" in raw_schema:
            ref = str(raw_schema["$ref"])
            if ref in visited_refs:
                return ParsedSchema(
                    schema_type="object",
                    recursive_ref=ref,
                )
            resolved = self._resolve_json_pointer(ref)
            if not isinstance(resolved, dict):
                return ParsedSchema(
                    schema_type="unresolved",
                    unresolved_ref=ref,
                )
            next_visited = frozenset(visited_refs | {ref})
            # Merge OpenAPI 3.1 siblings if any
            if len(raw_schema) > 1:
                merged = dict(resolved)
                for k, v in raw_schema.items():
                    if k != "$ref" and k not in merged:
                        merged[k] = v
                return self._parse_schema(merged, next_visited)
            return self._parse_schema(resolved, next_visited)

        if "allOf" in raw_schema and isinstance(raw_schema["allOf"], list):
            return self._parse_all_of(raw_schema, visited_refs)

        for composition_key in ("oneOf", "anyOf"):
            if composition_key in raw_schema and isinstance(raw_schema[composition_key], list):
                variants = [
                    self._parse_schema(item, visited_refs)
                    for item in raw_schema[composition_key]
                    if isinstance(item, dict)
                ]
                self._warnings.append(
                    f"Schema uses '{composition_key}' composition; variant-level changes may be classified as UNKNOWN."
                )
                return ParsedSchema(
                    schema_type="union",
                    nullable=bool(raw_schema.get("nullable", False)),
                    composition=composition_key,
                    variants=variants,
                    unsupported_features=[composition_key],
                )

        raw_type = raw_schema.get("type")
        nullable = bool(raw_schema.get("nullable", False))
        schema_type: Optional[str] = None

        if isinstance(raw_type, list):
            non_null_types = [str(t) for t in raw_type if t != "null"]
            if "null" in raw_type:
                nullable = True
            if len(non_null_types) == 1:
                schema_type = non_null_types[0]
            elif len(non_null_types) > 1:
                schema_type = "|".join(sorted(non_null_types))
            else:
                schema_type = "null"
        elif isinstance(raw_type, str):
            schema_type = raw_type
        elif "properties" in raw_schema:
            schema_type = "object"
        elif "items" in raw_schema:
            schema_type = "array"

        schema_format = raw_schema.get("format")
        if schema_format is not None:
            schema_format = str(schema_format)

        enum_values = raw_schema.get("enum")
        if isinstance(enum_values, list):
            enum_list: Optional[list[Any]] = list(enum_values)
        else:
            enum_list = None

        properties: dict[str, ParsedSchema] = {}
        raw_props = raw_schema.get("properties")
        if isinstance(raw_props, dict):
            for prop_name, prop_schema in raw_props.items():
                if isinstance(prop_schema, dict):
                    properties[str(prop_name)] = self._parse_schema(
                        prop_schema, visited_refs
                    )

        required_set: set[str] = set()
        raw_required = raw_schema.get("required")
        if isinstance(raw_required, list):
            required_set = {str(item) for item in raw_required}

        items_schema: Optional[ParsedSchema] = None
        raw_items = raw_schema.get("items")
        if isinstance(raw_items, dict):
            items_schema = self._parse_schema(raw_items, visited_refs)

        additional_props = raw_schema.get("additionalProperties")
        parsed_additional: Optional[Any] = None
        if isinstance(additional_props, bool):
            parsed_additional = additional_props
        elif isinstance(additional_props, dict):
            parsed_additional = self._parse_schema(additional_props, visited_refs)

        return ParsedSchema(
            schema_type=schema_type,
            schema_format=schema_format,
            nullable=nullable,
            enum_values=enum_list,
            properties=properties,
            required=required_set,
            items=items_schema,
            additional_properties=parsed_additional,
        )

    def _parse_all_of(
        self, raw_schema: dict[str, Any], visited_refs: frozenset[str]
    ) -> ParsedSchema:
        """Merge properties and required fields across an allOf schema composition."""
        merged_properties: dict[str, ParsedSchema] = {}
        merged_required: set[str] = set()
        nullable = bool(raw_schema.get("nullable", False))
        schema_type: Optional[str] = "object"

        for sub in raw_schema.get("allOf", []):
            if not isinstance(sub, dict):
                continue
            parsed_sub = self._parse_schema(sub, visited_refs)
            if parsed_sub.nullable:
                nullable = True
            if parsed_sub.schema_type and parsed_sub.schema_type != "object":
                schema_type = parsed_sub.schema_type
            merged_properties.update(parsed_sub.properties)
            merged_required.update(parsed_sub.required)

        if isinstance(raw_schema.get("properties"), dict):
            for prop_name, prop_schema in raw_schema["properties"].items():
                if isinstance(prop_schema, dict):
                    merged_properties[str(prop_name)] = self._parse_schema(
                        prop_schema, visited_refs
                    )

        if isinstance(raw_schema.get("required"), list):
            merged_required.update(str(item) for item in raw_schema["required"])

        return ParsedSchema(
            schema_type=schema_type,
            nullable=nullable,
            properties=merged_properties,
            required=merged_required,
        )


def parse_and_validate_specification(
    raw_bytes: bytes, spec_format: str
) -> tuple[dict[str, Any], ParsedSpecification]:
    """Parse, validate as OpenAPI 3.x, and extract structured representation."""
    spec_dict = parse_raw_document(raw_bytes, spec_format)
    validate_openapi_document(spec_dict)
    parsed = OpenAPISpecParser(spec_dict).parse()
    return spec_dict, parsed

"""Deterministic OpenAPI 3.x specification comparison (diff) engine."""

from dataclasses import dataclass, field
from typing import Any, Optional

from app.services.spec_parser import (
    ParsedEndpoint,
    ParsedMediaType,
    ParsedOperation,
    ParsedParameter,
    ParsedSchema,
    ParsedSpecification,
)


@dataclass
class DetectedChange:
    """Raw structural difference detected between old and new OpenAPI specifications."""

    change_type: str
    category: str
    endpoint: Optional[str]
    http_method: Optional[str]
    old_value: Optional[Any]
    new_value: Optional[Any]
    context_details: dict[str, Any] = field(default_factory=dict)


class DiffEngine:
    """Compares two ParsedSpecification instances and emits factual structural diffs.

    Design principles:
    - Endpoints are matched using normalized paths so path parameter renames
      (e.g. '/users/{id}' vs '/users/{userId}') are detected rather than treated
      as unrelated endpoints.
    - Removed and added properties are reported separately; renames are never guessed.
    - Nested objects, arrays, and resolved $ref schemas are compared recursively.
    - Unresolved references and unsupported compositions (oneOf/anyOf) are reported explicitly.
    """

    def compare(
        self, old_spec: ParsedSpecification, new_spec: ParsedSpecification
    ) -> list[DetectedChange]:
        """Compare old and new parsed OpenAPI specifications."""
        changes: list[DetectedChange] = []
        changes.extend(self._diff_endpoints(old_spec, new_spec))
        changes.extend(self._diff_security_schemes(old_spec, new_spec))
        changes.extend(self._diff_component_schemas(old_spec, new_spec))
        return changes

    def _diff_endpoints(
        self, old_spec: ParsedSpecification, new_spec: ParsedSpecification
    ) -> list[DetectedChange]:
        changes: list[DetectedChange] = []
        old_paths = set(old_spec.endpoints.keys())
        new_paths = set(new_spec.endpoints.keys())

        for norm_path in sorted(old_paths - new_paths):
            old_ep = old_spec.endpoints[norm_path]
            changes.append(
                DetectedChange(
                    change_type="removed_endpoint",
                    category="endpoint",
                    endpoint=old_ep.raw_path,
                    http_method=None,
                    old_value={
                        "path": old_ep.raw_path,
                        "methods": sorted(old_ep.operations.keys()),
                    },
                    new_value=None,
                )
            )

        for norm_path in sorted(new_paths - old_paths):
            new_ep = new_spec.endpoints[norm_path]
            changes.append(
                DetectedChange(
                    change_type="added_endpoint",
                    category="endpoint",
                    endpoint=new_ep.raw_path,
                    http_method=None,
                    old_value=None,
                    new_value={
                        "path": new_ep.raw_path,
                        "methods": sorted(new_ep.operations.keys()),
                    },
                )
            )

        for norm_path in sorted(old_paths & new_paths):
            old_ep = old_spec.endpoints[norm_path]
            new_ep = new_spec.endpoints[norm_path]

            if old_ep.path_parameter_names != new_ep.path_parameter_names:
                changes.append(
                    DetectedChange(
                        change_type="path_parameter_renamed",
                        category="endpoint",
                        endpoint=new_ep.raw_path,
                        http_method=None,
                        old_value={
                            "path": old_ep.raw_path,
                            "path_parameters": old_ep.path_parameter_names,
                        },
                        new_value={
                            "path": new_ep.raw_path,
                            "path_parameters": new_ep.path_parameter_names,
                        },
                    )
                )

            changes.extend(self._diff_operations(old_ep, new_ep))

        return changes

    def _diff_operations(
        self, old_ep: ParsedEndpoint, new_ep: ParsedEndpoint
    ) -> list[DetectedChange]:
        changes: list[DetectedChange] = []
        old_methods = set(old_ep.operations.keys())
        new_methods = set(new_ep.operations.keys())

        for method in sorted(old_methods - new_methods):
            changes.append(
                DetectedChange(
                    change_type="removed_http_operation",
                    category="operation",
                    endpoint=old_ep.raw_path,
                    http_method=method,
                    old_value={"method": method},
                    new_value=None,
                )
            )

        for method in sorted(new_methods - old_methods):
            changes.append(
                DetectedChange(
                    change_type="added_http_operation",
                    category="operation",
                    endpoint=new_ep.raw_path,
                    http_method=method,
                    old_value=None,
                    new_value={"method": method},
                )
            )

        for method in sorted(old_methods & new_methods):
            old_op = old_ep.operations[method]
            new_op = new_ep.operations[method]
            endpoint_label = new_ep.raw_path

            changes.extend(
                self._diff_parameters(
                    endpoint_label, method, old_ep, new_ep, old_op, new_op
                )
            )
            changes.extend(
                self._diff_request_body(endpoint_label, method, old_op, new_op)
            )
            changes.extend(
                self._diff_responses(endpoint_label, method, old_op, new_op)
            )
            changes.extend(
                self._diff_operation_security(endpoint_label, method, old_op, new_op)
            )

        return changes

    def _diff_parameters(
        self,
        endpoint: str,
        method: str,
        old_ep: ParsedEndpoint,
        new_ep: ParsedEndpoint,
        old_op: ParsedOperation,
        new_op: ParsedOperation,
    ) -> list[DetectedChange]:
        changes: list[DetectedChange] = []

        # Compare path parameters positionally so renames don't emit false add/remove pairs
        old_path_params = [
            old_op.parameters.get((name, "path")) for name in old_ep.path_parameter_names
        ]
        new_path_params = [
            new_op.parameters.get((name, "path")) for name in new_ep.path_parameter_names
        ]

        for idx, (old_p, new_p) in enumerate(zip(old_path_params, new_path_params)):
            if old_p is not None and new_p is not None:
                changes.extend(
                    self._compare_single_parameter(
                        endpoint, method, old_p, new_p, param_label=new_p.name
                    )
                )
            elif old_p is None and new_p is not None:
                changes.append(self._added_parameter_change(endpoint, method, new_p))
            elif old_p is not None and new_p is None:
                changes.append(self._removed_parameter_change(endpoint, method, old_p))

        # Compare non-path parameters by (name, location)
        old_non_path = {
            key: param
            for key, param in old_op.parameters.items()
            if key[1] != "path"
        }
        new_non_path = {
            key: param
            for key, param in new_op.parameters.items()
            if key[1] != "path"
        }

        for key in sorted(set(old_non_path.keys()) - set(new_non_path.keys())):
            changes.append(
                self._removed_parameter_change(endpoint, method, old_non_path[key])
            )

        for key in sorted(set(new_non_path.keys()) - set(old_non_path.keys())):
            changes.append(
                self._added_parameter_change(endpoint, method, new_non_path[key])
            )

        for key in sorted(set(old_non_path.keys()) & set(new_non_path.keys())):
            changes.extend(
                self._compare_single_parameter(
                    endpoint,
                    method,
                    old_non_path[key],
                    new_non_path[key],
                    param_label=key[0],
                )
            )

        return changes

    def _added_parameter_change(
        self, endpoint: str, method: str, param: ParsedParameter
    ) -> DetectedChange:
        return DetectedChange(
            change_type="added_request_parameter",
            category="request_parameter",
            endpoint=endpoint,
            http_method=method,
            old_value=None,
            new_value={
                "name": param.name,
                "in": param.location,
                "required": param.required,
                "schema": param.schema.type_descriptor(),
            },
        )

    def _removed_parameter_change(
        self, endpoint: str, method: str, param: ParsedParameter
    ) -> DetectedChange:
        return DetectedChange(
            change_type="removed_request_parameter",
            category="request_parameter",
            endpoint=endpoint,
            http_method=method,
            old_value={
                "name": param.name,
                "in": param.location,
                "required": param.required,
                "schema": param.schema.type_descriptor(),
            },
            new_value=None,
        )

    def _compare_single_parameter(
        self,
        endpoint: str,
        method: str,
        old_p: ParsedParameter,
        new_p: ParsedParameter,
        param_label: str,
    ) -> list[DetectedChange]:
        changes: list[DetectedChange] = []

        if old_p.required != new_p.required:
            changes.append(
                DetectedChange(
                    change_type="changed_request_parameter_required",
                    category="request_parameter",
                    endpoint=endpoint,
                    http_method=method,
                    old_value={
                        "name": old_p.name,
                        "in": old_p.location,
                        "required": old_p.required,
                    },
                    new_value={
                        "name": new_p.name,
                        "in": new_p.location,
                        "required": new_p.required,
                    },
                )
            )

        changes.extend(
            self._diff_schemas(
                old_schema=old_p.schema,
                new_schema=new_p.schema,
                context="request_parameter",
                category="request_parameter",
                endpoint=endpoint,
                http_method=method,
                property_path=f"{new_p.location}.{param_label}",
                extra_meta={"parameter_name": param_label, "in": new_p.location},
            )
        )
        return changes

    def _diff_request_body(
        self,
        endpoint: str,
        method: str,
        old_op: ParsedOperation,
        new_op: ParsedOperation,
    ) -> list[DetectedChange]:
        changes: list[DetectedChange] = []
        old_body = old_op.request_body
        new_body = new_op.request_body

        if old_body is None and new_body is None:
            return changes

        if old_body is None and new_body is not None:
            changes.append(
                DetectedChange(
                    change_type="added_request_body",
                    category="request_body",
                    endpoint=endpoint,
                    http_method=method,
                    old_value=None,
                    new_value={
                        "required": new_body.required,
                        "media_types": sorted(new_body.content.keys()),
                    },
                )
            )
            return changes

        if old_body is not None and new_body is None:
            changes.append(
                DetectedChange(
                    change_type="removed_request_body",
                    category="request_body",
                    endpoint=endpoint,
                    http_method=method,
                    old_value={
                        "required": old_body.required,
                        "media_types": sorted(old_body.content.keys()),
                    },
                    new_value=None,
                )
            )
            return changes

        assert old_body is not None and new_body is not None

        if old_body.required != new_body.required:
            changes.append(
                DetectedChange(
                    change_type="changed_request_body_required",
                    category="request_body",
                    endpoint=endpoint,
                    http_method=method,
                    old_value={"required": old_body.required},
                    new_value={"required": new_body.required},
                )
            )

        changes.extend(
            self._diff_content_maps(
                old_content=old_body.content,
                new_content=new_body.content,
                context="request_body",
                category="request_body",
                endpoint=endpoint,
                http_method=method,
                extra_meta={},
            )
        )
        return changes

    def _diff_responses(
        self,
        endpoint: str,
        method: str,
        old_op: ParsedOperation,
        new_op: ParsedOperation,
    ) -> list[DetectedChange]:
        changes: list[DetectedChange] = []
        old_codes = set(old_op.responses.keys())
        new_codes = set(new_op.responses.keys())

        for code in sorted(old_codes - new_codes):
            changes.append(
                DetectedChange(
                    change_type="removed_response_status",
                    category="response",
                    endpoint=endpoint,
                    http_method=method,
                    old_value={"status_code": code},
                    new_value=None,
                )
            )

        for code in sorted(new_codes - old_codes):
            changes.append(
                DetectedChange(
                    change_type="added_response_status",
                    category="response",
                    endpoint=endpoint,
                    http_method=method,
                    old_value=None,
                    new_value={"status_code": code},
                )
            )

        for code in sorted(old_codes & new_codes):
            old_resp = old_op.responses[code]
            new_resp = new_op.responses[code]
            changes.extend(
                self._diff_content_maps(
                    old_content=old_resp.content,
                    new_content=new_resp.content,
                    context="response",
                    category="response",
                    endpoint=endpoint,
                    http_method=method,
                    extra_meta={"status_code": code},
                )
            )

        return changes

    def _diff_content_maps(
        self,
        old_content: dict[str, ParsedMediaType],
        new_content: dict[str, ParsedMediaType],
        context: str,
        category: str,
        endpoint: Optional[str],
        http_method: Optional[str],
        extra_meta: dict[str, Any],
    ) -> list[DetectedChange]:
        changes: list[DetectedChange] = []
        old_types = set(old_content.keys())
        new_types = set(new_content.keys())

        for media_type in sorted(old_types - new_types):
            changes.append(
                DetectedChange(
                    change_type=f"removed_{context}_media_type",
                    category=category,
                    endpoint=endpoint,
                    http_method=http_method,
                    old_value={"media_type": media_type, **extra_meta},
                    new_value=None,
                )
            )

        for media_type in sorted(new_types - old_types):
            changes.append(
                DetectedChange(
                    change_type=f"added_{context}_media_type",
                    category=category,
                    endpoint=endpoint,
                    http_method=http_method,
                    old_value=None,
                    new_value={"media_type": media_type, **extra_meta},
                )
            )

        for media_type in sorted(old_types & new_types):
            old_schema = old_content[media_type].schema
            new_schema = new_content[media_type].schema

            if old_schema is None and new_schema is None:
                continue
            if old_schema is None and new_schema is not None:
                changes.append(
                    DetectedChange(
                        change_type=f"added_{context}_schema",
                        category=category,
                        endpoint=endpoint,
                        http_method=http_method,
                        old_value=None,
                        new_value={
                            "media_type": media_type,
                            "schema": new_schema.type_descriptor(),
                            **extra_meta,
                        },
                    )
                )
                continue
            if old_schema is not None and new_schema is None:
                changes.append(
                    DetectedChange(
                        change_type=f"removed_{context}_schema",
                        category=category,
                        endpoint=endpoint,
                        http_method=http_method,
                        old_value={
                            "media_type": media_type,
                            "schema": old_schema.type_descriptor(),
                            **extra_meta,
                        },
                        new_value=None,
                    )
                )
                continue

            assert old_schema is not None and new_schema is not None
            changes.extend(
                self._diff_schemas(
                    old_schema=old_schema,
                    new_schema=new_schema,
                    context=context,
                    category=category,
                    endpoint=endpoint,
                    http_method=http_method,
                    property_path="",
                    extra_meta={"media_type": media_type, **extra_meta},
                )
            )

        return changes

    def _diff_operation_security(
        self,
        endpoint: str,
        method: str,
        old_op: ParsedOperation,
        new_op: ParsedOperation,
    ) -> list[DetectedChange]:
        """Compare effective authentication/security requirements on an operation."""
        old_reqs = [req for req in old_op.security_requirements if req]
        new_reqs = [req for req in new_op.security_requirements if req]

        # OpenAPI allows '{}' in security list to indicate optional/anonymous access
        old_allows_anonymous = not old_reqs or any(req == {} for req in old_op.security_requirements)
        new_allows_anonymous = not new_reqs or any(req == {} for req in new_op.security_requirements)

        if old_allows_anonymous and not new_allows_anonymous and new_reqs:
            return [
                DetectedChange(
                    change_type="added_security_requirement",
                    category="security",
                    endpoint=endpoint,
                    http_method=method,
                    old_value={"security": old_op.security_requirements},
                    new_value={"security": new_op.security_requirements},
                )
            ]

        if not old_allows_anonymous and new_allows_anonymous:
            return [
                DetectedChange(
                    change_type="removed_security_requirement",
                    category="security",
                    endpoint=endpoint,
                    http_method=method,
                    old_value={"security": old_op.security_requirements},
                    new_value={"security": new_op.security_requirements},
                )
            ]

        if old_op.security_requirements != new_op.security_requirements:
            # In OpenAPI, security is a list of OR-alternatives; if every old requirement
            # remains accepted in the new list, only an alternative was added.
            if all(req in new_op.security_requirements for req in old_op.security_requirements):
                return [
                    DetectedChange(
                        change_type="added_security_alternative",
                        category="security",
                        endpoint=endpoint,
                        http_method=method,
                        old_value={"security": old_op.security_requirements},
                        new_value={"security": new_op.security_requirements},
                    )
                ]
            return [
                DetectedChange(
                    change_type="changed_operation_security",
                    category="security",
                    endpoint=endpoint,
                    http_method=method,
                    old_value={"security": old_op.security_requirements},
                    new_value={"security": new_op.security_requirements},
                )
            ]

        return []

    def _diff_security_schemes(
        self, old_spec: ParsedSpecification, new_spec: ParsedSpecification
    ) -> list[DetectedChange]:
        """Compare components.securitySchemes definitions between specifications."""
        changes: list[DetectedChange] = []
        old_names = set(old_spec.security_schemes.keys())
        new_names = set(new_spec.security_schemes.keys())

        for name in sorted(old_names - new_names):
            changes.append(
                DetectedChange(
                    change_type="removed_security_scheme",
                    category="security",
                    endpoint=None,
                    http_method=None,
                    old_value=old_spec.security_schemes[name].descriptor(),
                    new_value=None,
                )
            )

        for name in sorted(new_names - old_names):
            changes.append(
                DetectedChange(
                    change_type="added_security_scheme",
                    category="security",
                    endpoint=None,
                    http_method=None,
                    old_value=None,
                    new_value=new_spec.security_schemes[name].descriptor(),
                )
            )

        for name in sorted(old_names & new_names):
            old_desc = old_spec.security_schemes[name].descriptor()
            new_desc = new_spec.security_schemes[name].descriptor()
            if old_desc != new_desc:
                changes.append(
                    DetectedChange(
                        change_type="changed_security_scheme",
                        category="security",
                        endpoint=None,
                        http_method=None,
                        old_value=old_desc,
                        new_value=new_desc,
                    )
                )

        return changes

    def _diff_component_schemas(
        self, old_spec: ParsedSpecification, new_spec: ParsedSpecification
    ) -> list[DetectedChange]:
        changes: list[DetectedChange] = []
        old_names = set(old_spec.component_schemas.keys())
        new_names = set(new_spec.component_schemas.keys())

        for name in sorted(old_names - new_names):
            changes.append(
                DetectedChange(
                    change_type="removed_schema",
                    category="schema",
                    endpoint=None,
                    http_method=None,
                    old_value={
                        "schema_name": name,
                        "schema": old_spec.component_schemas[name].type_descriptor(),
                    },
                    new_value=None,
                )
            )

        for name in sorted(new_names - old_names):
            changes.append(
                DetectedChange(
                    change_type="added_schema",
                    category="schema",
                    endpoint=None,
                    http_method=None,
                    old_value=None,
                    new_value={
                        "schema_name": name,
                        "schema": new_spec.component_schemas[name].type_descriptor(),
                    },
                )
            )

        for name in sorted(old_names & new_names):
            changes.extend(
                self._diff_schemas(
                    old_schema=old_spec.component_schemas[name],
                    new_schema=new_spec.component_schemas[name],
                    context="schema",
                    category="schema",
                    endpoint=None,
                    http_method=None,
                    property_path="",
                    extra_meta={"schema_name": name},
                )
            )

        return changes

    def _diff_schemas(
        self,
        old_schema: ParsedSchema,
        new_schema: ParsedSchema,
        context: str,
        category: str,
        endpoint: Optional[str],
        http_method: Optional[str],
        property_path: str,
        extra_meta: dict[str, Any],
    ) -> list[DetectedChange]:
        """Recursively compare two ParsedSchema trees."""
        changes: list[DetectedChange] = []
        path_label = property_path or "<root>"

        if old_schema.unresolved_ref or new_schema.unresolved_ref:
            if old_schema.unresolved_ref != new_schema.unresolved_ref:
                changes.append(
                    DetectedChange(
                        change_type="unresolved_reference",
                        category=category,
                        endpoint=endpoint,
                        http_method=http_method,
                        old_value={
                            "property": path_label,
                            "ref": old_schema.unresolved_ref,
                            **extra_meta,
                        },
                        new_value={
                            "property": path_label,
                            "ref": new_schema.unresolved_ref,
                            **extra_meta,
                        },
                    )
                )
            return changes

        if old_schema.recursive_ref or new_schema.recursive_ref:
            if old_schema.recursive_ref != new_schema.recursive_ref:
                changes.append(
                    DetectedChange(
                        change_type=f"changed_{context}_type",
                        category=category,
                        endpoint=endpoint,
                        http_method=http_method,
                        old_value={
                            "property": path_label,
                            **old_schema.type_descriptor(),
                            **extra_meta,
                        },
                        new_value={
                            "property": path_label,
                            **new_schema.type_descriptor(),
                            **extra_meta,
                        },
                        context_details={"context": context},
                    )
                )
            return changes

        if old_schema.composition or new_schema.composition:
            old_variants = [v.type_descriptor() for v in old_schema.variants]
            new_variants = [v.type_descriptor() for v in new_schema.variants]
            if (
                old_schema.composition != new_schema.composition
                or old_variants != new_variants
                or old_schema.schema_type != new_schema.schema_type
            ):
                changes.append(
                    DetectedChange(
                        change_type="unsupported_schema_composition",
                        category=category,
                        endpoint=endpoint,
                        http_method=http_method,
                        old_value={
                            "property": path_label,
                            **old_schema.type_descriptor(),
                            "variants": old_variants,
                            **extra_meta,
                        },
                        new_value={
                            "property": path_label,
                            **new_schema.type_descriptor(),
                            "variants": new_variants,
                            **extra_meta,
                        },
                    )
                )
            return changes

        old_type = old_schema.schema_type or "any"
        new_type = new_schema.schema_type or "any"

        type_changed = (
            old_type != new_type
            or old_schema.schema_format != new_schema.schema_format
            or old_schema.nullable != new_schema.nullable
        )
        if type_changed:
            changes.append(
                DetectedChange(
                    change_type=f"changed_{context}_type",
                    category=category,
                    endpoint=endpoint,
                    http_method=http_method,
                    old_value={
                        "property": path_label,
                        "type": old_type,
                        "format": old_schema.schema_format,
                        "nullable": old_schema.nullable,
                        **extra_meta,
                    },
                    new_value={
                        "property": path_label,
                        "type": new_type,
                        "format": new_schema.schema_format,
                        "nullable": new_schema.nullable,
                        **extra_meta,
                    },
                    context_details={"context": context},
                )
            )
            if old_type != new_type:
                return changes

        if old_schema.enum_values != new_schema.enum_values:
            changes.append(
                DetectedChange(
                    change_type=f"changed_{context}_enum",
                    category=category,
                    endpoint=endpoint,
                    http_method=http_method,
                    old_value={
                        "property": path_label,
                        "enum": old_schema.enum_values,
                        **extra_meta,
                    },
                    new_value={
                        "property": path_label,
                        "enum": new_schema.enum_values,
                        **extra_meta,
                    },
                    context_details={"context": context},
                )
            )

        if old_type == "array" and new_type == "array":
            if old_schema.items is not None and new_schema.items is not None:
                item_path = f"{property_path}[]" if property_path else "[]"
                changes.extend(
                    self._diff_schemas(
                        old_schema=old_schema.items,
                        new_schema=new_schema.items,
                        context=context,
                        category=category,
                        endpoint=endpoint,
                        http_method=http_method,
                        property_path=item_path,
                        extra_meta=extra_meta,
                    )
                )
            elif old_schema.items != new_schema.items:
                changes.append(
                    DetectedChange(
                        change_type=f"changed_{context}_type",
                        category=category,
                        endpoint=endpoint,
                        http_method=http_method,
                        old_value={
                            "property": path_label,
                            **old_schema.type_descriptor(),
                            **extra_meta,
                        },
                        new_value={
                            "property": path_label,
                            **new_schema.type_descriptor(),
                            **extra_meta,
                        },
                        context_details={"context": context},
                    )
                )
            return changes

        if (
            old_type == "object"
            or new_type == "object"
            or old_schema.properties
            or new_schema.properties
        ):
            old_prop_names = set(old_schema.properties.keys())
            new_prop_names = set(new_schema.properties.keys())

            for prop_name in sorted(old_prop_names - new_prop_names):
                full_prop = f"{property_path}.{prop_name}" if property_path else prop_name
                prop_schema = old_schema.properties[prop_name]
                changes.append(
                    DetectedChange(
                        change_type=f"removed_{context}_property",
                        category=category,
                        endpoint=endpoint,
                        http_method=http_method,
                        old_value={
                            "property": full_prop,
                            "required": prop_name in old_schema.required,
                            "schema": prop_schema.type_descriptor(),
                            **extra_meta,
                        },
                        new_value=None,
                        context_details={"context": context},
                    )
                )

            for prop_name in sorted(new_prop_names - old_prop_names):
                full_prop = f"{property_path}.{prop_name}" if property_path else prop_name
                prop_schema = new_schema.properties[prop_name]
                changes.append(
                    DetectedChange(
                        change_type=f"added_{context}_property",
                        category=category,
                        endpoint=endpoint,
                        http_method=http_method,
                        old_value=None,
                        new_value={
                            "property": full_prop,
                            "required": prop_name in new_schema.required,
                            "schema": prop_schema.type_descriptor(),
                            **extra_meta,
                        },
                        context_details={"context": context},
                    )
                )

            for prop_name in sorted(old_prop_names & new_prop_names):
                full_prop = f"{property_path}.{prop_name}" if property_path else prop_name
                was_req = prop_name in old_schema.required
                is_req = prop_name in new_schema.required
                if was_req != is_req:
                    changes.append(
                        DetectedChange(
                            change_type=f"changed_{context}_property_required",
                            category=category,
                            endpoint=endpoint,
                            http_method=http_method,
                            old_value={
                                "property": full_prop,
                                "required": was_req,
                                **extra_meta,
                            },
                            new_value={
                                "property": full_prop,
                                "required": is_req,
                                **extra_meta,
                            },
                            context_details={"context": context},
                        )
                    )

                changes.extend(
                    self._diff_schemas(
                        old_schema=old_schema.properties[prop_name],
                        new_schema=new_schema.properties[prop_name],
                        context=context,
                        category=category,
                        endpoint=endpoint,
                        http_method=http_method,
                        property_path=full_prop,
                        extra_meta=extra_meta,
                    )
                )

        return changes

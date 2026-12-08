"""Deterministic, modular rule-based API compatibility analyzer.

Compatibility Direction Assumptions (Backward Compatibility for Existing Consumers):
- Existing API consumers send requests shaped by the OLD specification and expect
  responses shaped by the OLD specification.
- Request changes are evaluated contravariantly:
  - Requiring something new, narrowing accepted types/enums, or introducing mandatory
    authentication where none was previously needed -> BREAKING.
  - Relaxing requirements or adding optional parameters/fields -> NON_BREAKING.
  - Removing a supported request parameter breaks clients that pass/rely on it -> BREAKING.
- Response changes are evaluated covariantly:
  - Removing endpoints, operations, status codes, or response fields -> BREAKING.
  - Widening or incompatibly changing response types -> BREAKING.
  - Adding optional response fields or new status codes -> NON_BREAKING.
- Ambiguous changes (e.g., path parameter renames affecting SDKs vs HTTP wire,
  standalone component schema modifications, oneOf/anyOf unions, unresolved $refs,
  or removed authentication posture) -> REVIEW_REQUIRED.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from app.services.diff_engine import DetectedChange

CompatibilityStatus = Literal["BREAKING", "NON_BREAKING", "REVIEW_REQUIRED"]


@dataclass
class ClassifiedChange:
    """A DetectedChange enriched with deterministic compatibility classification."""

    change_type: str
    category: str
    endpoint: str | None
    http_method: str | None
    old_value: Any
    new_value: Any
    is_breaking: bool
    compatibility_status: CompatibilityStatus
    risk_rule_key: str
    explanation: str


@dataclass(frozen=True)
class RuleDecision:
    """Result returned by an individual compatibility rule handler."""

    status: CompatibilityStatus
    rule_key: str
    explanation: str


RuleHandler = Callable[[DetectedChange, dict[str, Any], dict[str, Any]], RuleDecision]


def _is_type_compatible_for_request(old_val: dict[str, Any], new_val: dict[str, Any]) -> bool:
    """Return True if changing a request field's type stays backward-compatible."""
    old_type = old_val.get("type", "any")
    new_type = new_val.get("type", "any")
    old_fmt = old_val.get("format")
    new_fmt = new_val.get("format")
    old_null = bool(old_val.get("nullable", False))
    new_null = bool(new_val.get("nullable", False))

    if old_null and not new_null:
        return False
    if new_fmt and new_fmt != old_fmt:
        return False
    if old_type == new_type:
        return True
    if old_type == "integer" and new_type == "number":
        return True
    return False


def _is_type_compatible_for_response(old_val: dict[str, Any], new_val: dict[str, Any]) -> bool:
    """Return True if changing a response field's type stays backward-compatible."""
    old_type = old_val.get("type", "any")
    new_type = new_val.get("type", "any")
    old_fmt = old_val.get("format")
    new_fmt = new_val.get("format")
    old_null = bool(old_val.get("nullable", False))
    new_null = bool(new_val.get("nullable", False))

    if not old_null and new_null:
        return False
    if old_fmt != new_fmt:
        return False
    if old_type == new_type:
        return True
    if old_type == "number" and new_type == "integer":
        return True
    return False


# --- Modular Compatibility Rule Handlers ---


def _rule_removed_endpoint(c: DetectedChange, _o: dict[str, Any], _n: dict[str, Any]) -> RuleDecision:
    return RuleDecision(
        "BREAKING",
        "removed_endpoint",
        f"Endpoint '{c.endpoint}' was removed. Existing consumers calling this endpoint will receive 404/Not Found errors.",
    )


def _rule_added_endpoint(c: DetectedChange, _o: dict[str, Any], _n: dict[str, Any]) -> RuleDecision:
    return RuleDecision(
        "NON_BREAKING",
        "added_endpoint",
        f"New endpoint '{c.endpoint}' was added without modifying existing endpoints.",
    )


def _rule_path_param_renamed(c: DetectedChange, o: dict[str, Any], n: dict[str, Any]) -> RuleDecision:
    return RuleDecision(
        "REVIEW_REQUIRED",
        "path_parameter_renamed",
        f"Path parameter(s) on '{c.endpoint}' changed from {o.get('path_parameters', [])} to {n.get('path_parameters', [])}. "
        "HTTP requests remain wire-compatible, but OpenAPI-generated client SDKs or named parameter bindings may break.",
    )


def _rule_removed_operation(c: DetectedChange, _o: dict[str, Any], _n: dict[str, Any]) -> RuleDecision:
    return RuleDecision(
        "BREAKING",
        "removed_http_operation",
        f"HTTP operation '{c.http_method} {c.endpoint}' was removed. Consumers invoking this method will fail.",
    )


def _rule_added_operation(c: DetectedChange, _o: dict[str, Any], _n: dict[str, Any]) -> RuleDecision:
    return RuleDecision(
        "NON_BREAKING",
        "added_http_operation",
        f"New HTTP operation '{c.http_method} {c.endpoint}' was added.",
    )


def _rule_added_request_param(c: DetectedChange, _o: dict[str, Any], n: dict[str, Any]) -> RuleDecision:
    name, loc = n.get("name", "<unknown>"), n.get("in", "query")
    if n.get("required"):
        return RuleDecision(
            "BREAKING",
            "newly_required_request_parameter",
            f"New required {loc} parameter '{name}' was added to '{c.http_method} {c.endpoint}'. Existing requests omitting it will fail.",
        )
    return RuleDecision(
        "NON_BREAKING",
        "added_optional_request_parameter",
        f"Optional {loc} parameter '{name}' was added to '{c.http_method} {c.endpoint}'.",
    )


def _rule_removed_request_param(c: DetectedChange, o: dict[str, Any], _n: dict[str, Any]) -> RuleDecision:
    name, loc = o.get("name", "<unknown>"), o.get("in", "query")
    return RuleDecision(
        "BREAKING",
        "removed_request_parameter",
        f"Previously supported {loc} parameter '{name}' was removed from '{c.http_method} {c.endpoint}'.",
    )


def _rule_changed_request_param_required(c: DetectedChange, o: dict[str, Any], n: dict[str, Any]) -> RuleDecision:
    name, loc = n.get("name", "<unknown>"), n.get("in", "query")
    if not o.get("required") and n.get("required"):
        return RuleDecision(
            "BREAKING",
            "newly_required_request_parameter",
            f"Request {loc} parameter '{name}' on '{c.http_method} {c.endpoint}' changed from optional to required.",
        )
    return RuleDecision(
        "NON_BREAKING",
        "relaxed_request_requirement",
        f"Request {loc} parameter '{name}' on '{c.http_method} {c.endpoint}' changed from required to optional.",
    )


def _rule_changed_request_param_type(_c: DetectedChange, o: dict[str, Any], n: dict[str, Any]) -> RuleDecision:
    name = n.get("parameter_name", n.get("property", "<unknown>"))
    if _is_type_compatible_for_request(o, n):
        return RuleDecision(
            "NON_BREAKING",
            "relaxed_request_requirement",
            f"Request parameter '{name}' type widened compatibly from {o.get('type')} to {n.get('type')}.",
        )
    return RuleDecision(
        "BREAKING",
        "incompatible_request_parameter_type",
        f"Request parameter '{name}' type changed incompatibly from '{o.get('type')}' (format={o.get('format')}, nullable={o.get('nullable')}) "
        f"to '{n.get('type')}' (format={n.get('format')}, nullable={n.get('nullable')}).",
    )


def _rule_added_request_body(c: DetectedChange, _o: dict[str, Any], n: dict[str, Any]) -> RuleDecision:
    if n.get("required"):
        return RuleDecision(
            "BREAKING",
            "newly_required_request_body",
            f"A required request body was added to '{c.http_method} {c.endpoint}'.",
        )
    return RuleDecision(
        "NON_BREAKING",
        "added_optional_request_property",
        f"An optional request body was added to '{c.http_method} {c.endpoint}'.",
    )


def _rule_removed_request_body(c: DetectedChange, _o: dict[str, Any], _n: dict[str, Any]) -> RuleDecision:
    return RuleDecision(
        "BREAKING",
        "removed_request_body",
        f"Request body was removed from '{c.http_method} {c.endpoint}'.",
    )


def _rule_changed_request_body_required(c: DetectedChange, o: dict[str, Any], n: dict[str, Any]) -> RuleDecision:
    if not o.get("required") and n.get("required"):
        return RuleDecision(
            "BREAKING",
            "newly_required_request_body",
            f"Request body on '{c.http_method} {c.endpoint}' changed from optional to required.",
        )
    return RuleDecision(
        "NON_BREAKING",
        "relaxed_request_requirement",
        f"Request body on '{c.http_method} {c.endpoint}' changed from required to optional.",
    )


def _rule_added_request_body_prop(c: DetectedChange, _o: dict[str, Any], n: dict[str, Any]) -> RuleDecision:
    prop = n.get("property", "<unknown>")
    if n.get("required"):
        return RuleDecision(
            "BREAKING",
            "newly_required_request_body_property",
            f"New required request body property '{prop}' was added to '{c.http_method} {c.endpoint}'.",
        )
    return RuleDecision(
        "NON_BREAKING",
        "added_optional_request_property",
        f"Optional request body property '{prop}' was added to '{c.http_method} {c.endpoint}'.",
    )


def _rule_removed_request_body_prop(c: DetectedChange, o: dict[str, Any], _n: dict[str, Any]) -> RuleDecision:
    prop = o.get("property", "<unknown>")
    return RuleDecision(
        "BREAKING",
        "removed_request_body_property",
        f"Request body property '{prop}' was removed from '{c.http_method} {c.endpoint}'. Clients still sending this field may be rejected.",
    )


def _rule_changed_request_body_prop_required(c: DetectedChange, o: dict[str, Any], n: dict[str, Any]) -> RuleDecision:
    prop = n.get("property", "<unknown>")
    if not o.get("required") and n.get("required"):
        return RuleDecision(
            "BREAKING",
            "newly_required_request_body_property",
            f"Request body property '{prop}' on '{c.http_method} {c.endpoint}' changed from optional to required.",
        )
    return RuleDecision(
        "NON_BREAKING",
        "relaxed_request_requirement",
        f"Request body property '{prop}' on '{c.http_method} {c.endpoint}' changed from required to optional.",
    )


def _rule_changed_request_body_type(_c: DetectedChange, o: dict[str, Any], n: dict[str, Any]) -> RuleDecision:
    prop = n.get("property", "<root>")
    if _is_type_compatible_for_request(o, n):
        return RuleDecision(
            "NON_BREAKING",
            "relaxed_request_requirement",
            f"Request body property '{prop}' type widened compatibly from '{o.get('type')}' to '{n.get('type')}'.",
        )
    return RuleDecision(
        "BREAKING",
        "incompatible_request_body_property_type",
        f"Request body property '{prop}' type changed incompatibly from '{o.get('type')}' (format={o.get('format')}, nullable={o.get('nullable')}) "
        f"to '{n.get('type')}' (format={n.get('format')}, nullable={n.get('nullable')}).",
    )


def _rule_removed_response_status(c: DetectedChange, o: dict[str, Any], _n: dict[str, Any]) -> RuleDecision:
    code = o.get("status_code", "<unknown>")
    return RuleDecision(
        "BREAKING",
        "removed_response_status",
        f"Response status code '{code}' was removed from '{c.http_method} {c.endpoint}'.",
    )


def _rule_added_response_status(c: DetectedChange, _o: dict[str, Any], n: dict[str, Any]) -> RuleDecision:
    code = n.get("status_code", "<unknown>")
    return RuleDecision(
        "NON_BREAKING",
        "added_response_status",
        f"New response status code '{code}' was added to '{c.http_method} {c.endpoint}' while preserving existing status codes.",
    )


def _rule_removed_response_prop(c: DetectedChange, o: dict[str, Any], _n: dict[str, Any]) -> RuleDecision:
    prop, code = o.get("property", "<unknown>"), o.get("status_code", "")
    return RuleDecision(
        "BREAKING",
        "removed_response_property",
        f"Response property '{prop}' (status {code}) was removed from '{c.http_method} {c.endpoint}'. Consumers reading this field will break.",
    )


def _rule_added_response_prop(c: DetectedChange, _o: dict[str, Any], n: dict[str, Any]) -> RuleDecision:
    prop, code = n.get("property", "<unknown>"), n.get("status_code", "")
    if n.get("required"):
        return RuleDecision(
            "NON_BREAKING",
            "added_required_response_property",
            f"New required response property '{prop}' (status {code}) was added to '{c.http_method} {c.endpoint}'.",
        )
    return RuleDecision(
        "NON_BREAKING",
        "added_optional_response_property",
        f"New optional response property '{prop}' (status {code}) was added to '{c.http_method} {c.endpoint}'.",
    )


def _rule_changed_response_prop_required(_c: DetectedChange, o: dict[str, Any], n: dict[str, Any]) -> RuleDecision:
    prop, code = n.get("property", "<unknown>"), n.get("status_code", "")
    if o.get("required") and not n.get("required"):
        return RuleDecision(
            "BREAKING",
            "response_property_made_optional",
            f"Response property '{prop}' (status {code}) changed from required to optional, so consumers expecting it may fail.",
        )
    return RuleDecision(
        "NON_BREAKING",
        "added_required_response_property",
        f"Response property '{prop}' (status {code}) changed from optional to required, providing a stronger guarantee.",
    )


def _rule_changed_response_type(_c: DetectedChange, o: dict[str, Any], n: dict[str, Any]) -> RuleDecision:
    prop, code = n.get("property", "<root>"), n.get("status_code", "")
    if _is_type_compatible_for_response(o, n):
        return RuleDecision(
            "NON_BREAKING",
            "added_optional_response_property",
            f"Response property '{prop}' (status {code}) narrowed compatibly from '{o.get('type')}' to '{n.get('type')}'.",
        )
    return RuleDecision(
        "BREAKING",
        "incompatible_response_type",
        f"Response property '{prop}' (status {code}) type changed incompatibly from '{o.get('type')}' (format={o.get('format')}, nullable={o.get('nullable')}) "
        f"to '{n.get('type')}' (format={n.get('format')}, nullable={n.get('nullable')}).",
    )


def _rule_added_security_requirement(c: DetectedChange, _o: dict[str, Any], _n: dict[str, Any]) -> RuleDecision:
    return RuleDecision(
        "BREAKING",
        "added_security_requirement",
        f"Mandatory authentication requirement was added to '{c.http_method} {c.endpoint}' where unauthenticated access was previously permitted.",
    )


def _rule_removed_security_requirement(c: DetectedChange, _o: dict[str, Any], _n: dict[str, Any]) -> RuleDecision:
    return RuleDecision(
        "REVIEW_REQUIRED",
        "removed_security_requirement",
        f"Authentication requirement was removed from '{c.http_method} {c.endpoint}'. Review security posture and verify whether legacy Authorization headers are ignored.",
    )


def _rule_added_security_alternative(c: DetectedChange, _o: dict[str, Any], _n: dict[str, Any]) -> RuleDecision:
    return RuleDecision(
        "NON_BREAKING",
        "added_security_scheme",
        f"An additional authentication alternative was added to '{c.http_method} {c.endpoint}' while keeping existing schemes valid.",
    )


def _rule_changed_operation_security(c: DetectedChange, _o: dict[str, Any], _n: dict[str, Any]) -> RuleDecision:
    return RuleDecision(
        "BREAKING",
        "changed_security_scheme",
        f"Required authentication schemes or scopes changed on '{c.http_method} {c.endpoint}'. Existing credentials may fail with 401/403.",
    )


def _rule_added_security_scheme(_c: DetectedChange, _o: dict[str, Any], n: dict[str, Any]) -> RuleDecision:
    return RuleDecision(
        "NON_BREAKING",
        "added_security_scheme",
        f"Security scheme '{n.get('name', '<unknown>')}' was added to components.securitySchemes.",
    )


def _rule_removed_security_scheme(_c: DetectedChange, o: dict[str, Any], _n: dict[str, Any]) -> RuleDecision:
    return RuleDecision(
        "REVIEW_REQUIRED",
        "removed_security_scheme",
        f"Security scheme '{o.get('name', '<unknown>')}' was removed from components.securitySchemes.",
    )


def _rule_changed_security_scheme(_c: DetectedChange, o: dict[str, Any], n: dict[str, Any]) -> RuleDecision:
    return RuleDecision(
        "BREAKING",
        "changed_security_scheme",
        f"Security scheme '{n.get('name', o.get('name', '<unknown>'))}' definition changed (e.g., type, header/location, or OAuth flows).",
    )


def _rule_unresolved_reference(_c: DetectedChange, o: dict[str, Any], n: dict[str, Any]) -> RuleDecision:
    prop = n.get("property", o.get("property", "<unknown>"))
    return RuleDecision(
        "REVIEW_REQUIRED",
        "unknown_change",
        f"Unresolved $ref encountered at '{prop}' (old={o.get('ref')}, new={n.get('ref')}). Manual review required.",
    )


def _rule_unsupported_composition(_c: DetectedChange, o: dict[str, Any], n: dict[str, Any]) -> RuleDecision:
    prop = n.get("property", o.get("property", "<unknown>"))
    return RuleDecision(
        "REVIEW_REQUIRED",
        "unknown_change",
        f"Schema at '{prop}' uses oneOf/anyOf composition whose compatibility cannot be conclusively determined by deterministic rules.",
    )


DEFAULT_RULE_REGISTRY: dict[str, RuleHandler] = {
    "removed_endpoint": _rule_removed_endpoint,
    "added_endpoint": _rule_added_endpoint,
    "path_parameter_renamed": _rule_path_param_renamed,
    "removed_http_operation": _rule_removed_operation,
    "added_http_operation": _rule_added_operation,
    "added_request_parameter": _rule_added_request_param,
    "removed_request_parameter": _rule_removed_request_param,
    "changed_request_parameter_required": _rule_changed_request_param_required,
    "changed_request_parameter_type": _rule_changed_request_param_type,
    "added_request_body": _rule_added_request_body,
    "removed_request_body": _rule_removed_request_body,
    "changed_request_body_required": _rule_changed_request_body_required,
    "added_request_body_property": _rule_added_request_body_prop,
    "removed_request_body_property": _rule_removed_request_body_prop,
    "changed_request_body_property_required": _rule_changed_request_body_prop_required,
    "changed_request_body_type": _rule_changed_request_body_type,
    "removed_response_status": _rule_removed_response_status,
    "added_response_status": _rule_added_response_status,
    "removed_response_property": _rule_removed_response_prop,
    "added_response_property": _rule_added_response_prop,
    "changed_response_property_required": _rule_changed_response_prop_required,
    "changed_response_type": _rule_changed_response_type,
    "added_security_requirement": _rule_added_security_requirement,
    "removed_security_requirement": _rule_removed_security_requirement,
    "added_security_alternative": _rule_added_security_alternative,
    "changed_operation_security": _rule_changed_operation_security,
    "added_security_scheme": _rule_added_security_scheme,
    "removed_security_scheme": _rule_removed_security_scheme,
    "changed_security_scheme": _rule_changed_security_scheme,
    "unresolved_reference": _rule_unresolved_reference,
    "unsupported_schema_composition": _rule_unsupported_composition,
}


class CompatibilityAnalyzer:
    """Classifies structural API diffs into BREAKING, NON_BREAKING, or REVIEW_REQUIRED."""

    def __init__(self, extra_rules: dict[str, RuleHandler] | None = None) -> None:
        self._rules = dict(DEFAULT_RULE_REGISTRY)
        if extra_rules:
            self._rules.update(extra_rules)

    def register_rule(self, change_type: str, handler: RuleHandler) -> None:
        """Register or override a modular compatibility rule handler."""
        self._rules[change_type] = handler

    def analyze(self, changes: list[DetectedChange]) -> list[ClassifiedChange]:
        """Classify every detected change deterministically."""
        return [self._classify_one(change) for change in changes]

    def _classify_one(self, change: DetectedChange) -> ClassifiedChange:
        ct = change.change_type
        old_val = change.old_value if isinstance(change.old_value, dict) else {}
        new_val = change.new_value if isinstance(change.new_value, dict) else {}

        handler = self._rules.get(ct)
        if handler is not None:
            decision = handler(change, old_val, new_val)
        else:
            decision = self._classify_fallback(change, old_val, new_val)

        return ClassifiedChange(
            change_type=change.change_type,
            category=change.category,
            endpoint=change.endpoint,
            http_method=change.http_method,
            old_value=change.old_value,
            new_value=change.new_value,
            is_breaking=(decision.status == "BREAKING"),
            compatibility_status=decision.status,
            risk_rule_key=decision.rule_key,
            explanation=decision.explanation,
        )

    def _classify_fallback(
        self, change: DetectedChange, old_val: dict[str, Any], new_val: dict[str, Any]
    ) -> RuleDecision:
        """Handle grouped media-type, enum, and component-schema change types."""
        ct = change.change_type

        if ct in (
            "removed_request_body_media_type",
            "removed_response_media_type",
            "removed_request_body_schema",
            "removed_response_schema",
        ):
            return RuleDecision(
                "BREAKING",
                "removed_response_status" if "response" in ct else "removed_request_body",
                f"Removed content schema or media type on '{change.http_method} {change.endpoint}'.",
            )

        if ct in (
            "added_request_body_media_type",
            "added_response_media_type",
            "added_request_body_schema",
            "added_response_schema",
        ):
            return RuleDecision(
                "NON_BREAKING",
                "added_response_status" if "response" in ct else "added_optional_request_property",
                f"Added content schema or media type on '{change.http_method} {change.endpoint}'.",
            )

        if ct in ("changed_request_parameter_enum", "changed_request_body_enum"):
            old_enum = set(old_val.get("enum") or [])
            new_enum = set(new_val.get("enum") or [])
            if old_enum and (not new_enum or not old_enum.issubset(new_enum)):
                return RuleDecision(
                    "BREAKING",
                    "incompatible_request_body_property_type",
                    f"Request enum values for '{new_val.get('property')}' removed previously accepted values.",
                )
            return RuleDecision(
                "NON_BREAKING",
                "added_optional_request_property",
                f"Request enum values for '{new_val.get('property')}' expanded without removing existing values.",
            )

        if ct == "changed_response_enum":
            old_enum = set(old_val.get("enum") or [])
            new_enum = set(new_val.get("enum") or [])
            if new_enum and (not old_enum or not new_enum.issubset(old_enum)):
                return RuleDecision(
                    "BREAKING",
                    "incompatible_response_type",
                    f"Response enum values for '{new_val.get('property')}' introduced values unknown to existing consumers.",
                )
            return RuleDecision(
                "NON_BREAKING",
                "added_optional_response_property",
                f"Response enum values for '{new_val.get('property')}' narrowed to a subset of prior values.",
            )

        if ct == "added_schema":
            return RuleDecision(
                "NON_BREAKING",
                "added_schema",
                f"Component schema '{new_val.get('schema_name')}' was added.",
            )
        if ct == "added_schema_property" and not new_val.get("required"):
            return RuleDecision(
                "NON_BREAKING",
                "added_schema",
                f"Optional property '{new_val.get('property', '<unknown>')}' was added to component schema '{new_val.get('schema_name', '<unknown>')}'.",
            )
        if ct == "removed_schema":
            return RuleDecision(
                "REVIEW_REQUIRED",
                "schema_removed",
                f"Component schema '{old_val.get('schema_name')}' was removed. Impact depends on whether operations still expose it.",
            )
        if ct.startswith(("added_schema_", "removed_schema_", "changed_schema_")):
            schema_name = (new_val or old_val).get("schema_name", "<unknown>")
            prop_name = (new_val or old_val).get("property", "<root>")
            return RuleDecision(
                "REVIEW_REQUIRED",
                "schema_modified",
                f"Component schema '{schema_name}' property '{prop_name}' changed ({ct}). Endpoint-level impact is evaluated separately on referencing operations.",
            )

        return RuleDecision(
            "REVIEW_REQUIRED",
            "unknown_change",
            f"Detected change '{ct}' requires manual compatibility review.",
        )

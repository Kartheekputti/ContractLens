"""Endpoint path normalization and path parameter extraction helpers."""

import re

PATH_PARAM_PATTERN = re.compile(r"\{([^{}]+)\}")


def normalize_endpoint_path(path: str) -> str:
    """Normalize an OpenAPI path template so path parameter renames share a canonical key.

    Example:
        '/users/{id}' -> '/users/{param_0}'
        '/users/{userId}' -> '/users/{param_0}'
        '/orgs/{orgId}/users/{id}' -> '/orgs/{param_0}/users/{param_1}'
    """
    counter = 0

    def _replace(_match: re.Match[str]) -> str:
        nonlocal counter
        token = f"{{param_{counter}}}"
        counter += 1
        return token

    return PATH_PARAM_PATTERN.sub(_replace, path)


def extract_path_parameter_names(path: str) -> list[str]:
    """Return ordered list of path parameter names in an OpenAPI path template."""
    return [match.group(1).strip() for match in PATH_PARAM_PATTERN.finditer(path)]

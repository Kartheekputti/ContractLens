"""Safe file validation and sanitization helpers."""

from pathlib import Path, PurePosixPath, PureWindowsPath

from app.core.exceptions import UnsupportedFileFormatError

ALLOWED_EXTENSIONS: dict[str, str] = {
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
}


def sanitize_filename(raw_filename: str | None) -> str:
    """Extract a safe single-segment filename and reject path traversal attempts."""
    if not raw_filename or not raw_filename.strip():
        raise UnsupportedFileFormatError("Uploaded file must have a non-empty filename.")

    cleaned = raw_filename.strip()
    if "\x00" in cleaned:
        raise UnsupportedFileFormatError("Invalid null byte in filename.")

    # Extract leaf name across both POSIX and Windows separators
    posix_name = PurePosixPath(cleaned).name
    win_name = PureWindowsPath(posix_name).name

    if not win_name or win_name in {".", ".."}:
        raise UnsupportedFileFormatError("Invalid filename.")

    if "/" in cleaned or "\\" in cleaned or ".." in Path(cleaned).parts:
        # Reject explicit traversal patterns instead of silently accepting suspicious paths
        if ".." in cleaned or "/" in cleaned or "\\" in cleaned:
            raise UnsupportedFileFormatError(
                "Filename must not contain directory paths or traversal sequences."
            )

    return win_name


def detect_spec_format(filename: str) -> str:
    """Validate file extension and return canonical format ('json' or 'yaml')."""
    suffix = Path(filename).suffix.lower()
    spec_format = ALLOWED_EXTENSIONS.get(suffix)
    if spec_format is None:
        raise UnsupportedFileFormatError(
            f"Unsupported file extension '{suffix or '(none)'}'. Allowed extensions: .json, .yaml, .yml.",
            details={"filename": filename, "allowed_extensions": sorted(ALLOWED_EXTENSIONS)},
        )
    return spec_format

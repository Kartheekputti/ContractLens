"""Centralized domain exceptions and FastAPI exception handlers."""

import logging
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger(__name__)


class ContractLensError(Exception):
    """Base domain exception for ContractLens."""

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        error_code: str = "CONTRACTLENS_ERROR",
        details: Optional[Any] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details


class InvalidSpecificationError(ContractLensError):
    """Raised when an uploaded specification cannot be parsed or fails OpenAPI validation."""

    def __init__(self, message: str, details: Optional[Any] = None) -> None:
        super().__init__(
            message=message,
            status_code=422,
            error_code="INVALID_SPECIFICATION",
            details=details,
        )


class FileTooLargeError(ContractLensError):
    """Raised when an uploaded file exceeds the configured maximum size."""

    def __init__(self, max_bytes: int, actual_bytes: Optional[int] = None) -> None:
        details: dict[str, Any] = {"max_bytes": max_bytes}
        if actual_bytes is not None:
            details["actual_bytes"] = actual_bytes
        super().__init__(
            message=f"Uploaded file exceeds maximum allowed size of {max_bytes} bytes.",
            status_code=413,
            error_code="FILE_TOO_LARGE",
            details=details,
        )


class UnsupportedFileFormatError(ContractLensError):
    """Raised when an uploaded file extension or content type is unsupported."""

    def __init__(self, message: str, details: Optional[Any] = None) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="UNSUPPORTED_FILE_FORMAT",
            details=details,
        )


class ResourceNotFoundError(ContractLensError):
    """Raised when a requested specification or comparison is not found."""

    def __init__(self, resource_type: str, resource_id: str) -> None:
        super().__init__(
            message=f"{resource_type} with id '{resource_id}' was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="RESOURCE_NOT_FOUND",
            details={"resource_type": resource_type, "id": resource_id},
        )


class DatabaseError(ContractLensError):
    """Raised when a database operation fails."""

    def __init__(self, message: str = "A database error occurred.") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="DATABASE_ERROR",
        )


def _error_payload(
    error_code: str,
    message: str,
    details: Optional[Any] = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "error": {
            "code": error_code,
            "message": message,
        }
    }
    if details is not None:
        payload["error"]["details"] = details
    return payload


def register_exception_handlers(app: FastAPI) -> None:
    """Register centralized exception handlers on the FastAPI application."""

    @app.exception_handler(ContractLensError)
    async def handle_domain_error(request: Request, exc: ContractLensError) -> JSONResponse:
        logger.warning(
            "Domain error on %s %s [%s]: %s",
            request.method,
            request.url.path,
            exc.error_code,
            exc.message,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(exc.error_code, exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        logger.warning(
            "Request validation error on %s %s: %s",
            request.method,
            request.url.path,
            exc.errors(),
        )
        return JSONResponse(
            status_code=422,
            content=_error_payload(
                "VALIDATION_ERROR",
                "Request validation failed.",
                exc.errors(),
            ),
        )

    @app.exception_handler(HTTPException)
    async def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload("HTTP_ERROR", str(exc.detail)),
        )

    @app.exception_handler(SQLAlchemyError)
    async def handle_sqlalchemy_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        logger.exception("Database error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload("DATABASE_ERROR", "A database error occurred."),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload("INTERNAL_SERVER_ERROR", "An unexpected error occurred."),
        )

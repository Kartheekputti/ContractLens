"""Service layer for uploading, listing, retrieving, and deleting OpenAPI specifications."""

import logging
from typing import Optional
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import FileTooLargeError, ResourceNotFoundError
from app.models.specification import Specification
from app.services.spec_parser import (
    OpenAPISpecParser,
    ParsedSpecification,
    parse_and_validate_specification,
)
from app.utils.file_utils import detect_spec_format, sanitize_filename

logger = logging.getLogger(__name__)


class SpecificationManager:
    """Manages lifecycle and persistence of OpenAPI specifications."""

    def __init__(self, db: Session, settings: Settings) -> None:
        self._db = db
        self._settings = settings

    def upload_specification(
        self,
        raw_filename: str | None,
        raw_bytes: bytes,
        custom_name: Optional[str] = None,
    ) -> tuple[Specification, ParsedSpecification]:
        """Validate, parse, and store an uploaded OpenAPI specification in PostgreSQL."""
        safe_filename = sanitize_filename(raw_filename)
        spec_format = detect_spec_format(safe_filename)

        if len(raw_bytes) > self._settings.max_upload_size_bytes:
            raise FileTooLargeError(
                max_bytes=self._settings.max_upload_size_bytes,
                actual_bytes=len(raw_bytes),
            )

        spec_dict, parsed = parse_and_validate_specification(raw_bytes, spec_format)

        display_name = (
            custom_name.strip()
            if custom_name and custom_name.strip()
            else safe_filename
        )

        record = Specification(
            name=display_name[:255],
            api_title=parsed.api_title[:255],
            api_version=parsed.api_version[:100],
            format=spec_format,
            specification_content=spec_dict,
        )
        self._db.add(record)
        self._db.commit()
        self._db.refresh(record)

        logger.info(
            "Stored specification id=%s name=%s title=%s version=%s format=%s",
            record.id,
            record.name,
            record.api_title,
            record.api_version,
            record.format,
        )
        return record, parsed

    def list_specifications(self, limit: int = 100, offset: int = 0) -> list[Specification]:
        """Return stored specifications ordered newest first."""
        stmt = (
            select(Specification)
            .order_by(Specification.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self._db.scalars(stmt).all())

    def get_specification(self, spec_id: uuid.UUID) -> Specification:
        """Retrieve a specification by UUID or raise ResourceNotFoundError."""
        record = self._db.get(Specification, spec_id)
        if record is None:
            raise ResourceNotFoundError("Specification", str(spec_id))
        return record

    def parse_stored_specification(self, spec: Specification) -> ParsedSpecification:
        """Parse an already-validated stored specification JSONB document."""
        return OpenAPISpecParser(spec.specification_content).parse()

    def delete_specification(self, spec_id: uuid.UUID) -> None:
        """Delete a specification (and cascaded comparisons) by UUID."""
        record = self.get_specification(spec_id)
        self._db.delete(record)
        self._db.commit()
        logger.info("Deleted specification id=%s", spec_id)

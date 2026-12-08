"""Specification ORM model storing uploaded OpenAPI 3.x documents."""

from datetime import datetime
from typing import TYPE_CHECKING, Any
import uuid

from sqlalchemy import DateTime, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.models.comparison import Comparison


class Specification(Base):
    """Represents an uploaded OpenAPI 3.x specification."""

    __tablename__ = "specifications"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    api_title: Mapped[str] = mapped_column(String(255), nullable=False)
    api_version: Mapped[str] = mapped_column(String(100), nullable=False)
    format: Mapped[str] = mapped_column(String(20), nullable=False)
    specification_content: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    comparisons_as_old: Mapped[list["Comparison"]] = relationship(
        "Comparison",
        foreign_keys="Comparison.old_spec_id",
        back_populates="old_spec",
        cascade="all, delete-orphan",
    )
    comparisons_as_new: Mapped[list["Comparison"]] = relationship(
        "Comparison",
        foreign_keys="Comparison.new_spec_id",
        back_populates="new_spec",
        cascade="all, delete-orphan",
    )

"""Comparison ORM model storing analysis summaries between two specifications."""

from datetime import datetime
from typing import TYPE_CHECKING
import uuid

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.models.change import Change
    from app.models.specification import Specification


class Comparison(Base):
    """Represents a compatibility comparison between two OpenAPI specifications."""

    __tablename__ = "comparisons"
    __table_args__ = (
        Index("ix_comparisons_old_new_spec", "old_spec_id", "new_spec_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    old_spec_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("specifications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    new_spec_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("specifications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    total_changes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    breaking_changes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    non_breaking_changes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    review_required_changes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    risk_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    risk_level: Mapped[str] = mapped_column(String(20), nullable=False, default="LOW")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    old_spec: Mapped["Specification"] = relationship(
        "Specification",
        foreign_keys=[old_spec_id],
        back_populates="comparisons_as_old",
    )
    new_spec: Mapped["Specification"] = relationship(
        "Specification",
        foreign_keys=[new_spec_id],
        back_populates="comparisons_as_new",
    )
    changes: Mapped[list["Change"]] = relationship(
        "Change",
        back_populates="comparison",
        cascade="all, delete-orphan",
        order_by="Change.risk_score.desc()",
    )

"""Change ORM model storing individual detected specification changes."""

from typing import TYPE_CHECKING, Any, Optional
import uuid

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.models.comparison import Comparison


class Change(Base):
    """Represents a single detected change within a specification comparison."""

    __tablename__ = "changes"
    __table_args__ = (
        Index("ix_changes_comparison_breaking", "comparison_id", "is_breaking"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    comparison_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("comparisons.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    endpoint: Mapped[Optional[str]] = mapped_column(String(500), nullable=True, index=True)
    http_method: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    change_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    old_value: Mapped[Optional[Any]] = mapped_column(JSONB, nullable=True)
    new_value: Mapped[Optional[Any]] = mapped_column(JSONB, nullable=True)
    is_breaking: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, index=True
    )
    compatibility_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="REVIEW_REQUIRED", index=True
    )
    risk_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="LOW", index=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)

    comparison: Mapped["Comparison"] = relationship(
        "Comparison",
        back_populates="changes",
    )

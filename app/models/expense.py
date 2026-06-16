from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import ExpenseCategory


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Expense(Base):
    """Clinic expenses — visible to admins only (enforced at the route layer)."""

    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(primary_key=True)
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    category: Mapped[ExpenseCategory] = mapped_column(
        Enum(ExpenseCategory), default=ExpenseCategory.other, index=True
    )
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    spent_on: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    recorded_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    recorded_by = relationship("User")

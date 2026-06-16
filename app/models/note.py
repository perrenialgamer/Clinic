from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ClinicalNote(Base):
    """A timestamped clinical note, optionally tied to a specific tooth.

    Tooth numbers follow the FDI two-digit notation (e.g. ``11`` = upper-right
    central incisor). A ``None`` tooth means a general/whole-mouth note.
    """

    __tablename__ = "clinical_notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    doctor_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    tooth_number: Mapped[str | None] = mapped_column(String(4), nullable=True, index=True)
    note: Mapped[str] = mapped_column(Text, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, index=True
    )

    patient = relationship("Patient", back_populates="notes")
    doctor = relationship("User")

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import FileType


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PatientFile(Base):
    __tablename__ = "patient_files"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    uploaded_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    file_type: Mapped[FileType] = mapped_column(Enum(FileType), nullable=False, index=True)
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    # Storage key (relative path for local backend, object key for S3).
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    content_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    patient = relationship("Patient", back_populates="files")
    uploaded_by = relationship("User")

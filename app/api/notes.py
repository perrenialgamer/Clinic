"""Clinical notes with tooth mapping (FDI notation)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record
from app.core.database import get_db
from app.core.deps import require_doctor, require_staff
from app.models.note import ClinicalNote
from app.models.patient import Patient
from app.models.user import User
from app.schemas.clinical import NoteCreate, NoteOut

router = APIRouter(prefix="/api/notes", tags=["notes"])


@router.get("", response_model=list[NoteOut])
def list_notes(
    patient_id: int,
    tooth_number: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    stmt = select(ClinicalNote).where(ClinicalNote.patient_id == patient_id)
    if tooth_number:
        stmt = stmt.where(ClinicalNote.tooth_number == tooth_number)
    return list(db.scalars(stmt.order_by(ClinicalNote.created_at.desc())))


@router.post("", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
def create_note(
    payload: NoteCreate,
    db: Session = Depends(get_db),
    doctor: User = Depends(require_doctor),
):
    if not db.get(Patient, payload.patient_id):
        raise HTTPException(status_code=404, detail="Patient not found.")
    note = ClinicalNote(
        patient_id=payload.patient_id,
        doctor_id=payload.doctor_id or doctor.id,
        tooth_number=payload.tooth_number,
        note=payload.note,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    record(db, user_id=doctor.id, action="note_create", entity="note", entity_id=note.id)
    return note

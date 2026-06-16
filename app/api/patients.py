"""Patient records — staff (any role) may read/write; deletion is doctor+."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.audit import record
from app.core.database import get_db
from app.core.deps import require_doctor, require_staff
from app.models.patient import Patient
from app.models.user import User
from app.schemas.patient import PatientCreate, PatientList, PatientOut, PatientUpdate

router = APIRouter(prefix="/api/patients", tags=["patients"])


@router.get("", response_model=PatientList)
def list_patients(
    q: str | None = Query(default=None, description="search name/contact/email"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    stmt = select(Patient)
    count_stmt = select(func.count(Patient.id))
    if q:
        like = f"%{q.strip()}%"
        cond = or_(
            Patient.name.ilike(like),
            Patient.contact.ilike(like),
            Patient.email.ilike(like),
        )
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    total = db.scalar(count_stmt) or 0
    items = list(
        db.scalars(stmt.order_by(Patient.created_at.desc()).limit(limit).offset(offset))
    )
    return PatientList(total=total, items=items)


@router.post("", response_model=PatientOut, status_code=status.HTTP_201_CREATED)
def create_patient(
    payload: PatientCreate,
    request: Request,
    db: Session = Depends(get_db),
    staff: User = Depends(require_staff),
):
    patient = Patient(**payload.model_dump())
    db.add(patient)
    db.commit()
    db.refresh(patient)
    record(db, user_id=staff.id, action="patient_create", entity="patient",
           entity_id=patient.id)
    return patient


@router.get("/{patient_id}", response_model=PatientOut)
def get_patient(
    patient_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)
):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    return patient


@router.patch("/{patient_id}", response_model=PatientOut)
def update_patient(
    patient_id: int,
    payload: PatientUpdate,
    db: Session = Depends(get_db),
    staff: User = Depends(require_staff),
):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(patient, key, value)
    db.commit()
    db.refresh(patient)
    record(db, user_id=staff.id, action="patient_update", entity="patient",
           entity_id=patient.id)
    return patient


@router.delete("/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_patient(
    patient_id: int, db: Session = Depends(get_db), doctor: User = Depends(require_doctor)
):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    db.delete(patient)
    db.commit()
    record(db, user_id=doctor.id, action="patient_delete", entity="patient",
           entity_id=patient_id)

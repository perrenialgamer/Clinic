"""Prescriptions + PDF export. Doctors create; staff may view/print."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record
from app.core.database import get_db
from app.core.deps import require_doctor, require_staff
from app.models.patient import Patient
from app.models.prescription import Prescription
from app.models.user import User
from app.schemas.clinical import PrescriptionCreate, PrescriptionOut
from app.services import pdf as pdf_service
from app.services.storage import get_storage

router = APIRouter(prefix="/api/prescriptions", tags=["prescriptions"])


@router.get("", response_model=list[PrescriptionOut])
def list_prescriptions(
    patient_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    stmt = select(Prescription)
    if patient_id:
        stmt = stmt.where(Prescription.patient_id == patient_id)
    return list(db.scalars(stmt.order_by(Prescription.created_at.desc())))


@router.post("", response_model=PrescriptionOut, status_code=status.HTTP_201_CREATED)
def create_prescription(
    payload: PrescriptionCreate,
    db: Session = Depends(get_db),
    doctor: User = Depends(require_doctor),
):
    if not db.get(Patient, payload.patient_id):
        raise HTTPException(status_code=404, detail="Patient not found.")
    rx = Prescription(
        patient_id=payload.patient_id,
        doctor_id=payload.doctor_id or doctor.id,
        diagnosis=payload.diagnosis,
        body=payload.body,
    )
    db.add(rx)
    db.commit()
    db.refresh(rx)
    record(db, user_id=doctor.id, action="prescription_create", entity="prescription",
           entity_id=rx.id)
    return rx


@router.get("/{rx_id}/pdf")
def prescription_pdf(
    rx_id: int, db: Session = Depends(get_db), staff: User = Depends(require_staff)
):
    rx = db.get(Prescription, rx_id)
    if not rx:
        raise HTTPException(status_code=404, detail="Prescription not found.")
    patient = db.get(Patient, rx.patient_id)
    doctor = db.get(User, rx.doctor_id) if rx.doctor_id else None
    data = pdf_service.prescription_pdf(
        patient_name=patient.name if patient else "Unknown",
        doctor_name=doctor.name if doctor else "—",
        diagnosis=rx.diagnosis,
        body=rx.body,
        rx_id=rx.id,
    )
    # Persist a copy via the storage backend for the record, then stream it.
    key = f"patients/{rx.patient_id}/prescription_{rx.id}.pdf"
    get_storage().save(key, data, "application/pdf")
    if not rx.pdf_path:
        rx.pdf_path = key
        db.commit()
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="prescription_{rx.id}.pdf"'},
    )

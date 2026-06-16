"""Appointment scheduling."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record
from app.core.database import get_db
from app.core.deps import require_staff
from app.models.appointment import Appointment
from app.models.patient import Patient
from app.models.user import User
from app.schemas.clinical import AppointmentCreate, AppointmentOut, AppointmentUpdate

router = APIRouter(prefix="/api/appointments", tags=["appointments"])


@router.get("", response_model=list[AppointmentOut])
def list_appointments(
    patient_id: int | None = None,
    start: datetime | None = Query(default=None),
    end: datetime | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    stmt = select(Appointment)
    if patient_id:
        stmt = stmt.where(Appointment.patient_id == patient_id)
    if start:
        stmt = stmt.where(Appointment.scheduled_at >= start)
    if end:
        stmt = stmt.where(Appointment.scheduled_at <= end)
    return list(db.scalars(stmt.order_by(Appointment.scheduled_at)))


@router.post("", response_model=AppointmentOut, status_code=status.HTTP_201_CREATED)
def create_appointment(
    payload: AppointmentCreate,
    db: Session = Depends(get_db),
    staff: User = Depends(require_staff),
):
    if not db.get(Patient, payload.patient_id):
        raise HTTPException(status_code=404, detail="Patient not found.")
    appt = Appointment(**payload.model_dump())
    db.add(appt)
    db.commit()
    db.refresh(appt)
    record(db, user_id=staff.id, action="appointment_create", entity="appointment",
           entity_id=appt.id)
    return appt


@router.patch("/{appointment_id}", response_model=AppointmentOut)
def update_appointment(
    appointment_id: int,
    payload: AppointmentUpdate,
    db: Session = Depends(get_db),
    staff: User = Depends(require_staff),
):
    appt = db.get(Appointment, appointment_id)
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(appt, key, value)
    db.commit()
    db.refresh(appt)
    return appt


@router.delete("/{appointment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_appointment(
    appointment_id: int, db: Session = Depends(get_db), staff: User = Depends(require_staff)
):
    appt = db.get(Appointment, appointment_id)
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    db.delete(appt)
    db.commit()
    record(db, user_id=staff.id, action="appointment_delete", entity="appointment",
           entity_id=appointment_id)

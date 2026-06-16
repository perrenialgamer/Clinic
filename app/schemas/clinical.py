"""Schemas for appointments, prescriptions, invoices, notes, files, expenses."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    AppointmentStatus,
    ExpenseCategory,
    FileType,
    InvoiceStatus,
)


# ---------------------------------------------------------------- Appointments
class AppointmentBase(BaseModel):
    patient_id: int
    doctor_id: int | None = None
    scheduled_at: datetime
    duration_minutes: int = Field(default=30, ge=5, le=480)
    reason: str | None = Field(default=None, max_length=255)
    notes: str | None = None


class AppointmentCreate(AppointmentBase):
    pass


class AppointmentUpdate(BaseModel):
    doctor_id: int | None = None
    scheduled_at: datetime | None = None
    duration_minutes: int | None = Field(default=None, ge=5, le=480)
    status: AppointmentStatus | None = None
    reason: str | None = None
    notes: str | None = None


class AppointmentOut(AppointmentBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: AppointmentStatus
    created_at: datetime


# --------------------------------------------------------------- Prescriptions
class PrescriptionCreate(BaseModel):
    patient_id: int
    doctor_id: int | None = None
    diagnosis: str | None = None
    body: str = Field(default="")


class PrescriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    patient_id: int
    doctor_id: int | None
    diagnosis: str | None
    body: str
    pdf_path: str | None
    created_at: datetime


# -------------------------------------------------------------------- Invoices
class InvoiceLineItem(BaseModel):
    name: str
    qty: int = Field(default=1, ge=1)
    price: float = Field(ge=0)


class InvoiceCreate(BaseModel):
    patient_id: int
    items: list[InvoiceLineItem] = Field(default_factory=list)
    amount_paid: float = Field(default=0, ge=0)


class InvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    patient_id: int
    amount: float
    amount_paid: float
    status: InvoiceStatus
    services: str | None
    pdf_path: str | None
    created_at: datetime


# ----------------------------------------------------------------------- Notes
class NoteCreate(BaseModel):
    patient_id: int
    doctor_id: int | None = None
    tooth_number: str | None = Field(default=None, max_length=4)
    note: str = Field(min_length=1)


class NoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    patient_id: int
    doctor_id: int | None
    tooth_number: str | None
    note: str
    created_at: datetime


# ----------------------------------------------------------------------- Files
class FileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    patient_id: int
    file_type: FileType
    original_name: str
    content_type: str | None
    size_bytes: int | None
    created_at: datetime


# -------------------------------------------------------------------- Expenses
class ExpenseCreate(BaseModel):
    amount: float = Field(gt=0)
    category: ExpenseCategory = ExpenseCategory.other
    description: str | None = Field(default=None, max_length=255)
    spent_on: date


class ExpenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    amount: float
    category: ExpenseCategory
    description: str | None
    spent_on: date
    created_at: datetime

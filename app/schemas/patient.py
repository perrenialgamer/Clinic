from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import Gender


class PatientBase(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    age: int | None = Field(default=None, ge=0, le=130)
    gender: Gender | None = None
    contact: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=255)
    address: str | None = None
    medical_history: str | None = None
    allergies: str | None = None


class PatientCreate(PatientBase):
    pass


class PatientUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=160)
    age: int | None = Field(default=None, ge=0, le=130)
    gender: Gender | None = None
    contact: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=255)
    address: str | None = None
    medical_history: str | None = None
    allergies: str | None = None


class PatientOut(PatientBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime


class PatientList(BaseModel):
    total: int
    items: list[PatientOut]

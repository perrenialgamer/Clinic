"""Enumerations shared across models and schemas."""

from __future__ import annotations

import enum


class UserRole(str, enum.Enum):
    admin = "admin"
    doctor = "doctor"
    receptionist = "receptionist"


class Gender(str, enum.Enum):
    male = "male"
    female = "female"
    other = "other"


class AppointmentStatus(str, enum.Enum):
    scheduled = "scheduled"
    completed = "completed"
    cancelled = "cancelled"
    no_show = "no_show"


class InvoiceStatus(str, enum.Enum):
    unpaid = "unpaid"
    partial = "partial"
    paid = "paid"


class FileType(str, enum.Enum):
    xray = "xray"          # RVG / IOPA / OPG / CBCT
    photo = "photo"        # clinical / intra-oral photos
    prescription = "prescription"
    document = "document"  # scanned forms, consent, misc.


class ExpenseCategory(str, enum.Enum):
    salary = "salary"
    rent = "rent"
    materials = "materials"
    equipment = "equipment"
    utilities = "utilities"
    marketing = "marketing"
    other = "other"

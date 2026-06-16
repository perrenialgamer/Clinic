"""SQLAlchemy ORM models.

Importing this package registers every model on ``Base.metadata`` so that
``init_db()`` can create all tables in one call.
"""

from app.models.appointment import Appointment
from app.models.audit import AuditLog
from app.models.enums import (
    AppointmentStatus,
    ExpenseCategory,
    FileType,
    Gender,
    InvoiceStatus,
    UserRole,
)
from app.models.expense import Expense
from app.models.file import PatientFile
from app.models.invoice import Invoice
from app.models.note import ClinicalNote
from app.models.patient import Patient
from app.models.prescription import Prescription
from app.models.user import User

__all__ = [
    "Appointment",
    "AuditLog",
    "AppointmentStatus",
    "ExpenseCategory",
    "FileType",
    "Gender",
    "InvoiceStatus",
    "UserRole",
    "Expense",
    "PatientFile",
    "Invoice",
    "ClinicalNote",
    "Patient",
    "Prescription",
    "User",
]

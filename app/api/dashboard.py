"""Aggregated stats for the dashboard / admin insights."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_admin, require_staff
from app.models.appointment import Appointment
from app.models.enums import AppointmentStatus, UserRole
from app.models.expense import Expense
from app.models.invoice import Invoice
from app.models.patient import Patient
from app.models.user import User

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/stats")
def stats(db: Session = Depends(get_db), user: User = Depends(require_staff)):
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = today_start.replace(day=1)

    total_patients = db.scalar(select(func.count(Patient.id))) or 0
    new_patients_30d = (
        db.scalar(
            select(func.count(Patient.id)).where(
                Patient.created_at >= now - timedelta(days=30)
            )
        )
        or 0
    )
    todays_appts = (
        db.scalar(
            select(func.count(Appointment.id)).where(
                Appointment.scheduled_at >= today_start,
                Appointment.scheduled_at < today_start + timedelta(days=1),
            )
        )
        or 0
    )
    upcoming_appts = (
        db.scalar(
            select(func.count(Appointment.id)).where(
                Appointment.scheduled_at >= now,
                Appointment.status == AppointmentStatus.scheduled,
            )
        )
        or 0
    )

    data = {
        "total_patients": total_patients,
        "new_patients_30d": new_patients_30d,
        "todays_appointments": todays_appts,
        "upcoming_appointments": upcoming_appts,
    }

    # Financial figures are admin-only.
    if user.role == UserRole.admin:
        revenue_month = (
            db.scalar(
                select(func.coalesce(func.sum(Invoice.amount_paid), 0)).where(
                    Invoice.created_at >= month_start
                )
            )
            or 0
        )
        expenses_month = (
            db.scalar(
                select(func.coalesce(func.sum(Expense.amount), 0)).where(
                    Expense.spent_on >= month_start.date()
                )
            )
            or 0
        )
        outstanding = (
            db.scalar(
                select(func.coalesce(func.sum(Invoice.amount - Invoice.amount_paid), 0))
            )
            or 0
        )
        data["finance"] = {
            "revenue_this_month": float(revenue_month),
            "expenses_this_month": float(expenses_month),
            "net_this_month": float(revenue_month) - float(expenses_month),
            "outstanding_balance": float(outstanding),
        }
    return data


@router.get("/patient-inflow")
def patient_inflow(
    days: int = 30, db: Session = Depends(get_db), _: User = Depends(require_admin)
):
    """Daily new-patient counts for the last N days (for charts/insights)."""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = db.execute(
        select(func.date(Patient.created_at), func.count(Patient.id))
        .where(Patient.created_at >= since)
        .group_by(func.date(Patient.created_at))
        .order_by(func.date(Patient.created_at))
    ).all()
    return [{"date": str(d), "count": c} for d, c in rows]

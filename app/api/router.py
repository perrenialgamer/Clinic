"""Aggregate every API sub-router into one mountable router."""

from __future__ import annotations

from fastapi import APIRouter

from app.api import (
    ai,
    appointments,
    auth,
    dashboard,
    expenses,
    files,
    invoices,
    messaging,
    notes,
    patients,
    prescriptions,
    users,
)

api_router = APIRouter()
for module in (
    auth,
    users,
    patients,
    appointments,
    prescriptions,
    invoices,
    notes,
    files,
    expenses,
    ai,
    messaging,
    dashboard,
):
    api_router.include_router(module.router)

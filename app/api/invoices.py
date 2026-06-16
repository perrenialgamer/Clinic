"""Invoices + PDF export."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record
from app.core.database import get_db
from app.core.deps import require_staff
from app.models.enums import InvoiceStatus
from app.models.invoice import Invoice
from app.models.patient import Patient
from app.models.user import User
from app.schemas.clinical import InvoiceCreate, InvoiceOut
from app.services import pdf as pdf_service
from app.services.storage import get_storage

router = APIRouter(prefix="/api/invoices", tags=["invoices"])


def _status_for(amount: float, paid: float) -> InvoiceStatus:
    if paid <= 0:
        return InvoiceStatus.unpaid
    if paid >= amount:
        return InvoiceStatus.paid
    return InvoiceStatus.partial


@router.get("", response_model=list[InvoiceOut])
def list_invoices(
    patient_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
):
    stmt = select(Invoice)
    if patient_id:
        stmt = stmt.where(Invoice.patient_id == patient_id)
    return list(db.scalars(stmt.order_by(Invoice.created_at.desc())))


@router.post("", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
def create_invoice(
    payload: InvoiceCreate,
    db: Session = Depends(get_db),
    staff: User = Depends(require_staff),
):
    if not db.get(Patient, payload.patient_id):
        raise HTTPException(status_code=404, detail="Patient not found.")
    amount = sum(i.qty * i.price for i in payload.items)
    invoice = Invoice(
        patient_id=payload.patient_id,
        created_by_id=staff.id,
        amount=amount,
        amount_paid=payload.amount_paid,
        status=_status_for(amount, payload.amount_paid),
        services=json.dumps([i.model_dump() for i in payload.items]),
    )
    db.add(invoice)
    db.commit()
    db.refresh(invoice)
    record(db, user_id=staff.id, action="invoice_create", entity="invoice",
           entity_id=invoice.id)
    return invoice


@router.get("/{invoice_id}/pdf")
def invoice_pdf(
    invoice_id: int, db: Session = Depends(get_db), staff: User = Depends(require_staff)
):
    invoice = db.get(Invoice, invoice_id)
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found.")
    patient = db.get(Patient, invoice.patient_id)
    data = pdf_service.invoice_pdf(
        patient_name=patient.name if patient else "Unknown",
        items=pdf_service.parse_items(invoice.services),
        amount=float(invoice.amount),
        amount_paid=float(invoice.amount_paid),
        inv_id=invoice.id,
    )
    key = f"patients/{invoice.patient_id}/invoice_{invoice.id}.pdf"
    get_storage().save(key, data, "application/pdf")
    if not invoice.pdf_path:
        invoice.pdf_path = key
        db.commit()
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="invoice_{invoice.id}.pdf"'},
    )

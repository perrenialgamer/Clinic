"""PDF generation for prescriptions and invoices using fpdf2 (pure-Python)."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from fpdf import FPDF

from app.core.config import settings


def _clean(text: str) -> str:
    """fpdf2's core fonts are latin-1; replace anything outside it safely."""
    return (text or "").encode("latin-1", "replace").decode("latin-1")


class _ClinicPDF(FPDF):
    def header(self) -> None:
        self.set_font("Helvetica", "B", 16)
        self.cell(0, 9, _clean(settings.clinic_name), ln=True, align="C")
        self.set_font("Helvetica", "", 9)
        self.cell(0, 5, _clean(settings.clinic_address), ln=True, align="C")
        self.cell(
            0,
            5,
            _clean(f"Phone: {settings.clinic_phone}   Email: {settings.clinic_email}"),
            ln=True,
            align="C",
        )
        self.set_draw_color(180, 180, 180)
        self.line(10, self.get_y() + 2, 200, self.get_y() + 2)
        self.ln(6)

    def footer(self) -> None:
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        self.set_text_color(120, 120, 120)
        self.cell(0, 10, _clean(f"Generated {stamp} - Page {self.page_no()}"), align="C")


def _kv(pdf: FPDF, label: str, value: str) -> None:
    # Always start the row at the left margin and use explicit widths so the
    # value column never collapses to zero (which fpdf rejects).
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(35, 6, _clean(label), new_x="RIGHT", new_y="TOP")
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(pdf.epw - 35, 6, _clean(value or "-"), new_x="LMARGIN", new_y="NEXT")


def prescription_pdf(
    *, patient_name: str, doctor_name: str, diagnosis: str | None, body: str, rx_id: int
) -> bytes:
    pdf = _ClinicPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, "PRESCRIPTION", ln=True)
    pdf.ln(2)
    _kv(pdf, "Rx No:", str(rx_id))
    _kv(pdf, "Patient:", patient_name)
    _kv(pdf, "Doctor:", doctor_name)
    if diagnosis:
        _kv(pdf, "Diagnosis:", diagnosis)
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "Rx", ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(0, 6, _clean(body or "-"))
    pdf.ln(16)
    pdf.cell(0, 6, _clean(f"____________________"), ln=True, align="R")
    pdf.cell(0, 6, _clean(f"Dr. {doctor_name}"), ln=True, align="R")
    return bytes(pdf.output())


def invoice_pdf(
    *, patient_name: str, items: list[dict], amount: float, amount_paid: float, inv_id: int
) -> bytes:
    pdf = _ClinicPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, "INVOICE", ln=True)
    pdf.ln(2)
    _kv(pdf, "Invoice No:", str(inv_id))
    _kv(pdf, "Patient:", patient_name)
    _kv(pdf, "Date:", datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    pdf.ln(4)

    # Table header
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_fill_color(235, 235, 235)
    pdf.cell(95, 8, "Service", border=1, fill=True)
    pdf.cell(20, 8, "Qty", border=1, align="C", fill=True)
    pdf.cell(35, 8, "Price", border=1, align="R", fill=True)
    pdf.cell(35, 8, "Total", border=1, align="R", fill=True, ln=True)

    pdf.set_font("Helvetica", "", 10)
    for it in items:
        qty = int(it.get("qty", 1))
        price = float(it.get("price", 0))
        line_total = qty * price
        pdf.cell(95, 8, _clean(str(it.get("name", "-"))), border=1)
        pdf.cell(20, 8, str(qty), border=1, align="C")
        pdf.cell(35, 8, f"{price:,.2f}", border=1, align="R")
        pdf.cell(35, 8, f"{line_total:,.2f}", border=1, align="R", ln=True)

    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 10)
    balance = amount - amount_paid
    for label, val in [
        ("Total", amount),
        ("Paid", amount_paid),
        ("Balance Due", balance),
    ]:
        pdf.cell(150, 7, _clean(label), align="R")
        pdf.cell(35, 7, f"{val:,.2f}", align="R", ln=True)
    return bytes(pdf.output())


def parse_items(services_json: str | None) -> list[dict]:
    if not services_json:
        return []
    try:
        data = json.loads(services_json)
        return data if isinstance(data, list) else []
    except (ValueError, TypeError):
        return []

"""Server-rendered web UI (cookie-authenticated, CSRF-protected).

This is a thin presentation layer: it authenticates via the same JWT cookie,
enforces the same RBAC ranks, and reuses the service/model layer. Heavy logic
lives in ``app/services`` and ``app/api`` — pages mostly read & render.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Form, Request, UploadFile, File
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.audit import record
from app.core.config import settings
from app.core.csrf import CSRF_COOKIE, _valid, issue_token, verify_csrf
from app.core.database import get_db
from app.core.deps import COOKIE_NAME, get_optional_user
from app.core.security import create_access_token, verify_password
from app.core.templates import templates
from app.models.appointment import Appointment
from app.models.enums import FileType, Gender, UserRole
from app.models.expense import Expense
from app.models.file import PatientFile
from app.models.invoice import Invoice
from app.models.note import ClinicalNote
from app.models.patient import Patient
from app.models.prescription import Prescription
from app.models.user import User
from app.schemas.ai import (
    AICaseSuggestionRequest,
    AIContentRequest,
    AIPrescriptionValidateRequest,
)
from app.schemas.messaging import MessageRequest
from app.services.ai import service as ai_service
from app.services.ai.providers import get_provider
from app.services.messaging import get_backend, send_message
from app.services.storage import build_key, get_storage

router = APIRouter(include_in_schema=False)

_RANK = {UserRole.receptionist: 1, UserRole.doctor: 2, UserRole.admin: 3}


class RedirectToLogin(Exception):
    """Raised by web dependencies when no valid session cookie is present."""


def web_user(request: Request, db: Session = Depends(get_db)) -> User:
    user = get_optional_user(request, db)
    if not user:
        raise RedirectToLogin()
    return user


def _can_see(user: User):
    def check(min_role: str) -> bool:
        return _RANK[user.role] >= _RANK[UserRole(min_role)]
    return check


def render(request: Request, template: str, user: User | None, **ctx):
    token = request.cookies.get(CSRF_COOKIE)
    if not _valid(token):
        token = issue_token()
    context = {
        "current_user": user,
        "csrf_token": token,
        "can_see": _can_see(user) if user else (lambda *_: False),
        **ctx,
    }
    resp = templates.TemplateResponse(request, template, context)
    resp.set_cookie(
        CSRF_COOKIE, token, httponly=True, samesite="lax", secure=settings.cookie_secure
    )
    return resp


def _redirect(path: str) -> RedirectResponse:
    # 303 so a POST redirects to a GET (Post/Redirect/Get pattern).
    return RedirectResponse(path, status_code=303)


# --------------------------------------------------------------- Auth & root
@router.get("/")
def root(request: Request, db: Session = Depends(get_db)):
    return _redirect("/dashboard" if get_optional_user(request, db) else "/login")


@router.get("/login")
def login_page(request: Request, db: Session = Depends(get_db)):
    if get_optional_user(request, db):
        return _redirect("/dashboard")
    return render(request, "login.html", None)


@router.post("/login")
async def login_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    await verify_csrf(request)
    user = db.scalar(select(User).where(User.email == email.lower().strip()))
    if not user or not verify_password(password, user.password_hash) or not user.is_active:
        record(db, user_id=user.id if user else None, action="login_failed",
               detail=email, ip_address=request.client.host if request.client else None)
        return render(request, "login.html", None, error="Invalid email or password.")
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    record(db, user_id=user.id, action="login",
           ip_address=request.client.host if request.client else None)
    token = create_access_token(subject=user.id, role=user.role.value)
    resp = _redirect("/dashboard")
    resp.set_cookie(
        COOKIE_NAME, token, httponly=True, samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.access_token_expire_minutes * 60,
    )
    return resp


@router.post("/logout")
async def logout(request: Request):
    await verify_csrf(request)
    resp = _redirect("/login")
    resp.delete_cookie(COOKIE_NAME)
    return resp


# ----------------------------------------------------------------- Dashboard
@router.get("/dashboard")
def dashboard(request: Request, user: User = Depends(web_user), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = today.replace(day=1)

    stats = {
        "total_patients": db.scalar(select(func.count(Patient.id))) or 0,
        "new_patients_30d": db.scalar(
            select(func.count(Patient.id)).where(Patient.created_at >= now - timedelta(days=30))
        ) or 0,
        "todays_appointments": db.scalar(
            select(func.count(Appointment.id)).where(
                Appointment.scheduled_at >= today,
                Appointment.scheduled_at < today + timedelta(days=1))
        ) or 0,
        "upcoming_appointments": db.scalar(
            select(func.count(Appointment.id)).where(Appointment.scheduled_at >= now)
        ) or 0,
    }
    if user.role == UserRole.admin:
        revenue = db.scalar(select(func.coalesce(func.sum(Invoice.amount_paid), 0))
                            .where(Invoice.created_at >= month_start)) or 0
        expenses = db.scalar(select(func.coalesce(func.sum(Expense.amount), 0))
                             .where(Expense.spent_on >= month_start.date())) or 0
        outstanding = db.scalar(select(func.coalesce(
            func.sum(Invoice.amount - Invoice.amount_paid), 0))) or 0
        stats["finance"] = {
            "revenue_this_month": float(revenue),
            "expenses_this_month": float(expenses),
            "net_this_month": float(revenue) - float(expenses),
            "outstanding_balance": float(outstanding),
        }
    todays = list(db.scalars(
        select(Appointment).where(
            Appointment.scheduled_at >= today,
            Appointment.scheduled_at < today + timedelta(days=1)
        ).order_by(Appointment.scheduled_at)
    ))
    return render(request, "dashboard.html", user, stats=stats, todays=todays)


# ------------------------------------------------------------------ Patients
@router.get("/patients")
def patients_page(
    request: Request, q: str | None = None,
    user: User = Depends(web_user), db: Session = Depends(get_db),
):
    stmt = select(Patient)
    count = select(func.count(Patient.id))
    if q:
        like = f"%{q.strip()}%"
        from sqlalchemy import or_
        cond = or_(Patient.name.ilike(like), Patient.contact.ilike(like),
                   Patient.email.ilike(like))
        stmt, count = stmt.where(cond), count.where(cond)
    patients = list(db.scalars(stmt.order_by(Patient.created_at.desc()).limit(100)))
    total = db.scalar(count) or 0
    return render(request, "patients_list.html", user, patients=patients, total=total, q=q)


@router.post("/patients/new")
async def patient_create(
    request: Request,
    name: str = Form(...), contact: str = Form(""), age: str = Form(""),
    gender: str = Form(""), email: str = Form(""), address: str = Form(""),
    allergies: str = Form(""), medical_history: str = Form(""),
    user: User = Depends(web_user), db: Session = Depends(get_db),
):
    await verify_csrf(request)
    patient = Patient(
        name=name.strip(),
        contact=contact or None,
        age=int(age) if age.strip().isdigit() else None,
        gender=Gender(gender) if gender in Gender._value2member_map_ else None,
        email=email or None, address=address or None,
        allergies=allergies or None, medical_history=medical_history or None,
    )
    db.add(patient)
    db.commit()
    record(db, user_id=user.id, action="patient_create", entity="patient", entity_id=patient.id)
    return _redirect(f"/patients/{patient.id}")


@router.get("/patients/{patient_id}")
def patient_detail(
    request: Request, patient_id: int,
    user: User = Depends(web_user), db: Session = Depends(get_db),
):
    patient = db.get(Patient, patient_id)
    if not patient:
        return _redirect("/patients")
    notes = list(db.scalars(select(ClinicalNote).where(ClinicalNote.patient_id == patient_id)
                            .order_by(ClinicalNote.created_at.desc())))
    noted_teeth = {n.tooth_number for n in notes if n.tooth_number}
    # FDI quadrant layout (upper 18..28, lower 48..38).
    upper = [str(x) for x in range(18, 10, -1)] + [str(x) for x in range(21, 29)]
    lower = [str(x) for x in range(48, 40, -1)] + [str(x) for x in range(31, 39)]
    return render(
        request, "patient_detail.html", user,
        patient=patient, notes=notes, noted_teeth=noted_teeth,
        upper=upper, lower=lower,
        appointments=list(db.scalars(select(Appointment)
            .where(Appointment.patient_id == patient_id)
            .order_by(Appointment.scheduled_at.desc()))),
        prescriptions=list(db.scalars(select(Prescription)
            .where(Prescription.patient_id == patient_id)
            .order_by(Prescription.created_at.desc()))),
        invoices=list(db.scalars(select(Invoice)
            .where(Invoice.patient_id == patient_id)
            .order_by(Invoice.created_at.desc()))),
        files=list(db.scalars(select(PatientFile)
            .where(PatientFile.patient_id == patient_id)
            .order_by(PatientFile.created_at.desc()))),
    )


@router.post("/patients/{patient_id}/notes")
async def add_note(
    request: Request, patient_id: int,
    note: str = Form(...), tooth_number: str = Form(""),
    user: User = Depends(web_user), db: Session = Depends(get_db),
):
    await verify_csrf(request)
    if _RANK[user.role] < _RANK[UserRole.doctor]:
        return _redirect(f"/patients/{patient_id}")
    db.add(ClinicalNote(patient_id=patient_id, doctor_id=user.id,
                        tooth_number=tooth_number or None, note=note))
    db.commit()
    return _redirect(f"/patients/{patient_id}")


@router.post("/patients/{patient_id}/appointments")
async def add_appointment(
    request: Request, patient_id: int,
    scheduled_at: str = Form(...), reason: str = Form(""),
    user: User = Depends(web_user), db: Session = Depends(get_db),
):
    await verify_csrf(request)
    try:
        when = datetime.fromisoformat(scheduled_at)
    except ValueError:
        return _redirect(f"/patients/{patient_id}")
    db.add(Appointment(patient_id=patient_id, doctor_id=user.id,
                       scheduled_at=when, reason=reason or None))
    db.commit()
    return _redirect(f"/patients/{patient_id}")


@router.post("/patients/{patient_id}/prescriptions")
async def add_prescription(
    request: Request, patient_id: int,
    body: str = Form(...), diagnosis: str = Form(""),
    user: User = Depends(web_user), db: Session = Depends(get_db),
):
    await verify_csrf(request)
    if _RANK[user.role] < _RANK[UserRole.doctor]:
        return _redirect(f"/patients/{patient_id}")
    db.add(Prescription(patient_id=patient_id, doctor_id=user.id,
                        diagnosis=diagnosis or None, body=body))
    db.commit()
    return _redirect(f"/patients/{patient_id}")


@router.post("/patients/{patient_id}/invoices")
async def add_invoice(
    request: Request, patient_id: int,
    service: str = Form(""), qty: str = Form("1"), price: str = Form("0"),
    amount_paid: str = Form("0"),
    user: User = Depends(web_user), db: Session = Depends(get_db),
):
    await verify_csrf(request)
    from app.api.invoices import _status_for
    q = int(qty) if qty.isdigit() else 1
    p = float(price) if price.replace(".", "", 1).isdigit() else 0.0
    paid = float(amount_paid) if amount_paid.replace(".", "", 1).isdigit() else 0.0
    amount = q * p
    items = [{"name": service or "Service", "qty": q, "price": p}]
    db.add(Invoice(patient_id=patient_id, created_by_id=user.id, amount=amount,
                   amount_paid=paid, status=_status_for(amount, paid),
                   services=json.dumps(items)))
    db.commit()
    return _redirect(f"/patients/{patient_id}")


@router.post("/patients/{patient_id}/files")
async def add_file(
    request: Request, patient_id: int,
    file_type: str = Form("document"), file: UploadFile = File(...),
    user: User = Depends(web_user), db: Session = Depends(get_db),
):
    await verify_csrf(request)
    from app.models.file import PatientFile
    data = await file.read()
    if len(data) > settings.max_upload_bytes:
        return _redirect(f"/patients/{patient_id}")
    key = build_key(patient_id, file.filename or "upload")
    get_storage().save(key, data, file.content_type)
    ft = FileType(file_type) if file_type in FileType._value2member_map_ else FileType.document
    db.add(PatientFile(patient_id=patient_id, uploaded_by_id=user.id, file_type=ft,
                       original_name=file.filename or "upload", storage_key=key,
                       content_type=file.content_type, size_bytes=len(data)))
    db.commit()
    return _redirect(f"/patients/{patient_id}")


# -------------------------------------------------------------- Appointments
@router.get("/appointments")
def appointments_page(
    request: Request, user: User = Depends(web_user), db: Session = Depends(get_db)
):
    appts = list(db.scalars(
        select(Appointment).where(
            Appointment.scheduled_at >= datetime.now(timezone.utc) - timedelta(days=1)
        ).order_by(Appointment.scheduled_at)
    ))
    return render(request, "appointments.html", user, appointments=appts)


# -------------------------------------------------------------------- Users
def _require_admin_web(user: User) -> bool:
    return user.role == UserRole.admin


@router.get("/users")
def users_page(request: Request, user: User = Depends(web_user), db: Session = Depends(get_db)):
    if not _require_admin_web(user):
        return _redirect("/dashboard")
    users = list(db.scalars(select(User).order_by(User.created_at.desc())))
    return render(request, "users.html", user, users=users)


@router.post("/users/new")
async def users_create(
    request: Request,
    name: str = Form(...), email: str = Form(...), password: str = Form(...),
    role: str = Form("receptionist"), phone: str = Form(""),
    user: User = Depends(web_user), db: Session = Depends(get_db),
):
    await verify_csrf(request)
    if not _require_admin_web(user):
        return _redirect("/dashboard")
    from app.core.security import hash_password
    if db.scalar(select(User).where(User.email == email.lower())):
        users = list(db.scalars(select(User).order_by(User.created_at.desc())))
        return render(request, "users.html", user, users=users,
                      error="That email is already registered.")
    db.add(User(name=name, email=email.lower(),
                role=UserRole(role) if role in UserRole._value2member_map_ else UserRole.receptionist,
                phone=phone or None, password_hash=hash_password(password)))
    db.commit()
    record(db, user_id=user.id, action="user_create")
    return _redirect("/users")


@router.post("/users/{user_id}/deactivate")
async def users_deactivate(
    request: Request, user_id: int,
    user: User = Depends(web_user), db: Session = Depends(get_db),
):
    await verify_csrf(request)
    if not _require_admin_web(user):
        return _redirect("/dashboard")
    target = db.get(User, user_id)
    if target and target.id != user.id:
        target.is_active = False
        db.commit()
        record(db, user_id=user.id, action="user_deactivate", entity="user", entity_id=user_id)
    return _redirect("/users")


# ------------------------------------------------------------------ Expenses
@router.get("/expenses")
def expenses_page(request: Request, user: User = Depends(web_user), db: Session = Depends(get_db)):
    if not _require_admin_web(user):
        return _redirect("/dashboard")
    expenses = list(db.scalars(select(Expense).order_by(Expense.spent_on.desc())))
    rows = db.execute(select(Expense.category, func.sum(Expense.amount))
                      .group_by(Expense.category)).all()
    summary = {
        "total": float(db.scalar(select(func.coalesce(func.sum(Expense.amount), 0))) or 0),
        "by_category": {c.value: float(a) for c, a in rows},
    }
    return render(request, "expenses.html", user, expenses=expenses, summary=summary)


@router.post("/expenses/new")
async def expenses_create(
    request: Request,
    amount: str = Form(...), category: str = Form("other"),
    description: str = Form(""), spent_on: str = Form(...),
    user: User = Depends(web_user), db: Session = Depends(get_db),
):
    await verify_csrf(request)
    if not _require_admin_web(user):
        return _redirect("/dashboard")
    from app.models.enums import ExpenseCategory
    try:
        amt = float(amount)
        when = date.fromisoformat(spent_on)
    except ValueError:
        return _redirect("/expenses")
    cat = ExpenseCategory(category) if category in ExpenseCategory._value2member_map_ \
        else ExpenseCategory.other
    db.add(Expense(amount=amt, category=cat, description=description or None,
                   spent_on=when, recorded_by_id=user.id))
    db.commit()
    return _redirect("/expenses")


# ----------------------------------------------------------------------- AI
@router.get("/ai")
def ai_page(request: Request, user: User = Depends(web_user)):
    if _RANK[user.role] < _RANK[UserRole.doctor]:
        return _redirect("/dashboard")
    return render(request, "ai.html", user, provider=get_provider().name, result=None)


def _ai_render(request, user, result):
    return render(request, "ai.html", user, provider=get_provider().name, result=result)


@router.post("/ai/case")
async def ai_case(
    request: Request, symptoms: str = Form(...), findings: str = Form(""),
    user: User = Depends(web_user),
):
    await verify_csrf(request)
    if _RANK[user.role] < _RANK[UserRole.doctor]:
        return _redirect("/dashboard")
    result = ai_service.case_suggestion(
        AICaseSuggestionRequest(symptoms=symptoms, findings=findings or None))
    return _ai_render(request, user, result)


@router.post("/ai/validate")
async def ai_validate(
    request: Request, prescription_text: str = Form(...), patient_context: str = Form(""),
    user: User = Depends(web_user),
):
    await verify_csrf(request)
    if _RANK[user.role] < _RANK[UserRole.doctor]:
        return _redirect("/dashboard")
    result = ai_service.validate_prescription(
        AIPrescriptionValidateRequest(prescription_text=prescription_text,
                                      patient_context=patient_context or None))
    return _ai_render(request, user, result)


@router.post("/ai/content")
async def ai_content(
    request: Request, topic: str = Form(...), channel: str = Form("instagram"),
    user: User = Depends(web_user),
):
    await verify_csrf(request)
    if user.role != UserRole.admin:
        return _redirect("/dashboard")
    result = ai_service.generate_content(AIContentRequest(topic=topic, channel=channel))
    return _ai_render(request, user, result)


# ------------------------------------------------------------------ Messaging
@router.get("/messaging")
def messaging_page(request: Request, user: User = Depends(web_user)):
    from app.api.messaging import TEMPLATES
    return render(request, "messaging.html", user,
                  templates=TEMPLATES, backend=get_backend().name, result=None)


@router.post("/messaging/send")
async def messaging_send(
    request: Request, to: str = Form(...), body: str = Form(...),
    channel: str = Form("whatsapp"),
    user: User = Depends(web_user), db: Session = Depends(get_db),
):
    await verify_csrf(request)
    from app.api.messaging import TEMPLATES
    result = send_message(MessageRequest(to=to, body=body, channel=channel))
    record(db, user_id=user.id, action="message_send", detail=f"{channel}->{to}")
    return render(request, "messaging.html", user,
                  templates=TEMPLATES, backend=get_backend().name, result=result)

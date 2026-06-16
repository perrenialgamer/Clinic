"""Patient messaging endpoints (reminders, greetings, follow-ups)."""

# No future-annotations: see note in app/api/auth.py (slowapi + FastAPI body).

from fastapi import APIRouter, Depends, Request

from app.core.deps import require_staff
from app.core.rate_limit import limiter
from app.models.user import User
from app.schemas.messaging import MessageRequest, MessageResult
from app.services.messaging import send_message

router = APIRouter(prefix="/api/messaging", tags=["messaging"])

# Reusable templates the receptionist can fire with one click.
TEMPLATES: dict[str, str] = {
    "welcome": "Welcome to {clinic}! We're glad to have you as our patient.",
    "reminder": "Reminder: you have a dental appointment on {when}. See you soon!",
    "followup": "Hope you're feeling better after your visit. Reply if you need anything.",
    "festival": "Warm festive greetings from all of us at {clinic}!",
    "recall": "It's been a while since your last check-up. Time to book your visit!",
}


@router.get("/templates")
def list_templates(_: User = Depends(require_staff)) -> dict[str, str]:
    return TEMPLATES


@router.post("/send", response_model=MessageResult)
@limiter.limit("30/minute")
def send(request: Request, payload: MessageRequest, _: User = Depends(require_staff)):
    return send_message(payload)

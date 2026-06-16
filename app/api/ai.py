"""AI assistance endpoints (diagnosis support, Rx validation, marketing)."""

# No future-annotations: see note in app/api/auth.py (slowapi + FastAPI body).

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request

from app.core.deps import require_admin, require_doctor
from app.core.rate_limit import limiter
from app.models.user import User
from app.schemas.ai import (
    AICaseSuggestionRequest,
    AIContentRequest,
    AIPrescriptionValidateRequest,
    AIResponse,
)
from app.services.ai import service as ai_service

router = APIRouter(prefix="/api/ai", tags=["ai"])


def _guard(fn):
    """Translate upstream provider/HTTP errors into clean 502s."""
    try:
        return fn()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"AI provider error: {exc}") from exc


@router.post("/case-suggestion", response_model=AIResponse)
@limiter.limit("20/minute")
def case_suggestion(
    request: Request,
    payload: AICaseSuggestionRequest,
    _: User = Depends(require_doctor),
):
    return _guard(lambda: ai_service.case_suggestion(payload))


@router.post("/validate-prescription", response_model=AIResponse)
@limiter.limit("20/minute")
def validate_prescription(
    request: Request,
    payload: AIPrescriptionValidateRequest,
    _: User = Depends(require_doctor),
):
    return _guard(lambda: ai_service.validate_prescription(payload))


@router.post("/marketing-content", response_model=AIResponse)
@limiter.limit("20/minute")
def marketing_content(
    request: Request,
    payload: AIContentRequest,
    _: User = Depends(require_admin),
):
    return _guard(lambda: ai_service.generate_content(payload))

"""High-level AI helpers built on top of the provider abstraction.

These wrap raw completions with carefully-scoped prompts. All clinical output
is explicitly framed as decision-support that a clinician must review.
"""

from __future__ import annotations

from app.schemas.ai import (
    AICaseSuggestionRequest,
    AIContentRequest,
    AIPrescriptionValidateRequest,
    AIResponse,
)
from app.services.ai.providers import get_provider

_CLINICAL_SYSTEM = (
    "You are a dental clinical decision-support assistant. Provide concise, "
    "evidence-aware suggestions. You are NOT a substitute for a licensed "
    "dentist. Never give a definitive diagnosis; offer differentials and next "
    "steps, and flag anything urgent. Keep answers practical and structured."
)

_MARKETING_SYSTEM = (
    "You are a creative marketing assistant for a dental clinic. Produce "
    "engaging, accurate, non-misleading content suitable for the requested "
    "channel. Avoid medical claims that could mislead patients."
)


def case_suggestion(req: AICaseSuggestionRequest) -> AIResponse:
    provider = get_provider(req.provider)
    prompt = (
        f"Patient symptoms: {req.symptoms}\n"
        f"Clinical findings: {req.findings or 'not provided'}\n\n"
        "Give: (1) likely differentials, (2) recommended investigations, "
        "(3) suggested management options, (4) red flags requiring referral."
    )
    model, text = provider.complete(_CLINICAL_SYSTEM, prompt)
    return AIResponse(provider=provider.name, model=model, content=text)


def validate_prescription(req: AIPrescriptionValidateRequest) -> AIResponse:
    provider = get_provider(req.provider)
    prompt = (
        f"Patient context: {req.patient_context or 'not provided'}\n"
        f"Proposed prescription:\n{req.prescription_text}\n\n"
        "Review for: drug interactions, dosing concerns, contraindications, "
        "allergies, and missing safety advice. List concerns clearly; if none, "
        "say so explicitly."
    )
    model, text = provider.complete(_CLINICAL_SYSTEM, prompt)
    return AIResponse(provider=provider.name, model=model, content=text)


def generate_content(req: AIContentRequest) -> AIResponse:
    provider = get_provider(req.provider)
    prompt = (
        f"Create {req.channel} content about: {req.topic}\n"
        f"Tone: {req.tone}\n"
        "Include a caption, 5 relevant hashtags, and one short image idea."
    )
    model, text = provider.complete(_MARKETING_SYSTEM, prompt)
    return AIResponse(
        provider=provider.name,
        model=model,
        content=text,
        disclaimer="Marketing content — review for accuracy before publishing.",
    )

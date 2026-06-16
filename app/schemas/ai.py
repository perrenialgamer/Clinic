from __future__ import annotations

from pydantic import BaseModel, Field


class AICaseSuggestionRequest(BaseModel):
    patient_id: int | None = None
    symptoms: str = Field(min_length=1)
    findings: str | None = None
    provider: str | None = None  # override the default provider


class AIPrescriptionValidateRequest(BaseModel):
    prescription_text: str = Field(min_length=1)
    patient_context: str | None = None
    provider: str | None = None


class AIContentRequest(BaseModel):
    topic: str = Field(min_length=1)
    channel: str = "instagram"  # instagram | facebook | whatsapp
    tone: str = "friendly"
    provider: str | None = None


class AIResponse(BaseModel):
    provider: str
    model: str
    content: str
    disclaimer: str = (
        "AI output is decision-support only and must be reviewed by a "
        "licensed clinician before any clinical use."
    )

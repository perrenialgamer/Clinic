from __future__ import annotations

from pydantic import BaseModel, Field


class MessageRequest(BaseModel):
    to: str = Field(min_length=3, description="Phone number or email address")
    body: str = Field(min_length=1)
    channel: str = Field(default="whatsapp", description="whatsapp | sms | email")
    subject: str | None = None  # used for email


class MessageResult(BaseModel):
    backend: str
    channel: str
    to: str
    status: str
    detail: str | None = None

"""Pluggable patient messaging (reminders, greetings, follow-ups).

Backends:
* ``console`` — logs the message (zero-cost default; great for dev/demo).
* ``smtp``    — sends email via any SMTP server (Gmail, clinic mailbox...).
* ``twilio``  — WhatsApp/SMS via Twilio's REST API.

The route layer only ever calls ``send_message`` — backends stay swappable.
"""

from __future__ import annotations

import logging
import smtplib
from abc import ABC, abstractmethod
from email.message import EmailMessage

import httpx

from app.core.config import settings
from app.schemas.messaging import MessageRequest, MessageResult

log = logging.getLogger("clinic.messaging")


class MessagingBackend(ABC):
    name = "base"

    @abstractmethod
    def send(self, req: MessageRequest) -> MessageResult: ...


class ConsoleBackend(MessagingBackend):
    name = "console"

    def send(self, req: MessageRequest) -> MessageResult:
        log.info("[MESSAGE/%s] to=%s :: %s", req.channel, req.to, req.body)
        return MessageResult(
            backend=self.name,
            channel=req.channel,
            to=req.to,
            status="logged",
            detail="Console backend — message logged, not actually delivered.",
        )


class SMTPBackend(MessagingBackend):
    name = "smtp"

    def send(self, req: MessageRequest) -> MessageResult:
        if not settings.smtp_host:
            return MessageResult(
                backend=self.name, channel="email", to=req.to,
                status="error", detail="SMTP not configured.",
            )
        msg = EmailMessage()
        msg["From"] = settings.smtp_from or settings.smtp_user
        msg["To"] = req.to
        msg["Subject"] = req.subject or f"Message from {settings.clinic_name}"
        msg.set_content(req.body)
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as s:
            s.starttls()
            if settings.smtp_user:
                s.login(settings.smtp_user, settings.smtp_password)
            s.send_message(msg)
        return MessageResult(
            backend=self.name, channel="email", to=req.to, status="sent"
        )


class TwilioBackend(MessagingBackend):
    name = "twilio"

    def send(self, req: MessageRequest) -> MessageResult:
        if not (settings.twilio_account_sid and settings.twilio_auth_token):
            return MessageResult(
                backend=self.name, channel=req.channel, to=req.to,
                status="error", detail="Twilio not configured.",
            )
        to = req.to
        frm = settings.twilio_from
        if req.channel == "whatsapp":
            to = f"whatsapp:{to}" if not to.startswith("whatsapp:") else to
            frm = f"whatsapp:{frm}" if not frm.startswith("whatsapp:") else frm
        url = (
            f"https://api.twilio.com/2010-04-01/Accounts/"
            f"{settings.twilio_account_sid}/Messages.json"
        )
        resp = httpx.post(
            url,
            auth=(settings.twilio_account_sid, settings.twilio_auth_token),
            data={"To": to, "From": frm, "Body": req.body},
            timeout=30,
        )
        ok = resp.status_code in (200, 201)
        return MessageResult(
            backend=self.name, channel=req.channel, to=req.to,
            status="sent" if ok else "error",
            detail=None if ok else resp.text[:200],
        )


_BACKENDS: dict[str, type[MessagingBackend]] = {
    "console": ConsoleBackend,
    "smtp": SMTPBackend,
    "twilio": TwilioBackend,
}


def get_backend() -> MessagingBackend:
    return _BACKENDS.get(settings.messaging_backend, ConsoleBackend)()


def send_message(req: MessageRequest) -> MessageResult:
    # Email always routes through SMTP regardless of the default backend.
    if req.channel == "email" and settings.messaging_backend != "smtp":
        return SMTPBackend().send(req) if settings.smtp_host else ConsoleBackend().send(req)
    return get_backend().send(req)

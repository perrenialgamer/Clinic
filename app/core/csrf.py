"""CSRF protection for the cookie-authenticated web UI.

Because the browser UI authenticates via an HttpOnly cookie, state-changing
form posts need CSRF protection (the JSON API, which uses Bearer tokens, does
not). We use the signed double-submit pattern: a signed token lives in a
cookie *and* in a hidden form field; both must match on POST.
"""

from __future__ import annotations

import secrets

from fastapi import HTTPException, Request, status
from itsdangerous import BadSignature, URLSafeSerializer

from app.core.config import settings

CSRF_COOKIE = "csrf_token"
CSRF_FIELD = "csrf_token"
_serializer = URLSafeSerializer(settings.secret_key, salt="csrf")


def issue_token() -> str:
    return _serializer.dumps(secrets.token_urlsafe(16))


def _valid(token: str | None) -> bool:
    if not token:
        return False
    try:
        _serializer.loads(token)
        return True
    except BadSignature:
        return False


async def verify_csrf(request: Request) -> None:
    """Validate that the form token matches the (signed) cookie token."""
    cookie_token = request.cookies.get(CSRF_COOKIE)
    form = await request.form()
    form_token = form.get(CSRF_FIELD)
    if not (_valid(cookie_token) and cookie_token == form_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Invalid or missing CSRF token."
        )

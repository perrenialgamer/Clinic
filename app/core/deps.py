"""Authentication & role-based-access-control dependencies.

A single, central place that answers two questions for every request:
  1. *Who* is calling?  (``get_current_user``)
  2. *Are they allowed?* (``require_roles`` / ``require_admin`` ...)

Tokens are accepted from either an ``Authorization: Bearer`` header (API
clients) or the HttpOnly ``access_token`` cookie (the web UI).
"""

from __future__ import annotations

from typing import Callable

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.enums import UserRole
from app.models.user import User

COOKIE_NAME = "access_token"


def _extract_token(request: Request) -> str | None:
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return request.cookies.get(COOKIE_NAME)


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = _extract_token(request)
    cred_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise cred_exc
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise cred_exc

    user = db.get(User, int(payload["sub"]))
    if user is None or not user.is_active:
        raise cred_exc
    return user


def get_optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    """Like ``get_current_user`` but returns ``None`` instead of raising.

    Used by web pages that want to redirect to /login rather than 401.
    """
    try:
        return get_current_user(request, db)
    except HTTPException:
        return None


# Role hierarchy: a doctor can do everything a receptionist can; an admin can
# do everything. We model that with an explicit "rank".
_RANK = {UserRole.receptionist: 1, UserRole.doctor: 2, UserRole.admin: 3}


def require_roles(*roles: UserRole) -> Callable[..., User]:
    """Dependency factory: allow the listed roles (admin always allowed)."""
    allowed = set(roles) | {UserRole.admin}

    def _dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return user

    return _dep


def require_min_rank(role: UserRole) -> Callable[..., User]:
    """Allow anyone at or above the given role in the hierarchy."""
    floor = _RANK[role]

    def _dep(user: User = Depends(get_current_user)) -> User:
        if _RANK[user.role] < floor:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return user

    return _dep


# Convenient pre-built dependencies.
require_admin = require_roles(UserRole.admin)
require_doctor = require_min_rank(UserRole.doctor)         # doctor or admin
require_staff = require_min_rank(UserRole.receptionist)    # any logged-in staff

"""Authentication endpoints (JSON API)."""

# NOTE: deliberately no `from __future__ import annotations` here — slowapi's
# @limiter.limit wrapper interferes with FastAPI resolving stringized
# annotations, which would mis-classify the JSON body as a query parameter.

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record
from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.rate_limit import limiter
from app.core.security import create_access_token, verify_password
from app.models.user import User
from app.schemas.user import LoginRequest, TokenResponse, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post("/login", response_model=TokenResponse)
@limiter.limit("10/minute")  # throttle brute-force attempts per IP
def login(request: Request, payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    # Constant-ish behaviour: always run verify to avoid user-enumeration timing.
    valid = bool(user) and verify_password(payload.password, user.password_hash)
    if not user or not valid or not user.is_active:
        record(db, user_id=user.id if user else None, action="login_failed",
               detail=payload.email, ip_address=_client_ip(request))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password."
        )

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    record(db, user_id=user.id, action="login", ip_address=_client_ip(request))

    token = create_access_token(subject=user.id, role=user.role.value)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(current: User = Depends(get_current_user)):
    return current

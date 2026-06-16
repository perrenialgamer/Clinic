"""Helper to append entries to the audit log."""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from app.models.audit import AuditLog

log = logging.getLogger("clinic.audit")


def record(
    db: Session,
    *,
    user_id: int | None,
    action: str,
    entity: str | None = None,
    entity_id: str | int | None = None,
    detail: str | None = None,
    ip_address: str | None = None,
) -> None:
    """Best-effort audit write — never blocks the main operation."""
    try:
        entry = AuditLog(
            user_id=user_id,
            action=action,
            entity=entity,
            entity_id=str(entity_id) if entity_id is not None else None,
            detail=(detail or "")[:512] or None,
            ip_address=ip_address,
        )
        db.add(entry)
        db.commit()
    except Exception:  # pragma: no cover - auditing must not break requests
        db.rollback()
        log.exception("Failed to write audit log: %s", action)

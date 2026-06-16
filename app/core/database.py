"""Database engine, session factory and the declarative base.

A single ``DATABASE_URL`` selects the backend:

* ``sqlite:///./data/clinic.db``                  -> zero-config local file
* ``postgresql+psycopg://user:pw@host/clinic``    -> scalable cloud database

The rest of the codebase never needs to know which one is active.
"""

from __future__ import annotations

import os
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    """Declarative base shared by every ORM model."""


def _make_engine():
    url = settings.database_url
    connect_args: dict = {}
    if url.startswith("sqlite"):
        # SQLite needs this flag to be used across FastAPI's threads, and we
        # make sure the parent directory exists for file-based databases.
        connect_args = {"check_same_thread": False}
        path = url.replace("sqlite:///", "", 1)
        if path and path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
        return create_engine(url, connect_args=connect_args, future=True)

    # PostgreSQL (or anything else): use a sensible, scalable connection pool.
    return create_engine(
        url,
        pool_size=10,
        max_overflow=20,
        pool_pre_ping=True,  # transparently recycle dropped connections
        future=True,
    )


engine = _make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a request-scoped DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables. Safe to call repeatedly (idempotent)."""
    # Import models so they register on ``Base.metadata`` before create_all.
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)

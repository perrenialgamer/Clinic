"""Pytest fixtures: an isolated in-memory database + API test client."""

from __future__ import annotations

import os

# Force a throwaway in-memory DB and a known secret BEFORE app import.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "test-secret-key-please-ignore"
os.environ["ENVIRONMENT"] = "development"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.core import database
from app.core.database import Base, get_db
from app.core.security import hash_password
from app.main import app
from app.models.enums import UserRole
from app.models.user import User

# A single shared in-memory SQLite connection for the whole test session.
_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
database.engine = _engine
database.SessionLocal.configure(bind=_engine)


@pytest.fixture(autouse=True)
def _fresh_db():
    Base.metadata.create_all(bind=_engine)
    yield
    Base.metadata.drop_all(bind=_engine)


@pytest.fixture
def db():
    session = database.SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client():
    return TestClient(app)


def _make_user(db, email, role, password="Password!1"):
    user = User(name=email.split("@")[0], email=email, role=role,
                password_hash=hash_password(password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def admin(db):
    return _make_user(db, "admin@test.local", UserRole.admin)


@pytest.fixture
def doctor(db):
    return _make_user(db, "doctor@test.local", UserRole.doctor)


@pytest.fixture
def receptionist(db):
    return _make_user(db, "recep@test.local", UserRole.receptionist)


def auth_headers(client, email, password="Password!1"):
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}

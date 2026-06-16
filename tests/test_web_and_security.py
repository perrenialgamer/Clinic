"""Tests for the web UI flow, CSRF and security headers."""

from __future__ import annotations

import re

from app.core.security import hash_password
from app.models.enums import UserRole
from app.models.user import User


def _seed_admin(db):
    db.add(User(name="Web Admin", email="webadmin@test.local", role=UserRole.admin,
                password_hash=hash_password("Password!1")))
    db.commit()


def test_security_headers_present(client):
    resp = client.get("/health")
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert "Content-Security-Policy" in resp.headers


def test_login_page_renders(client):
    resp = client.get("/login")
    assert resp.status_code == 200
    assert "Practice Management System" in resp.text


def test_protected_page_redirects_to_login(client):
    resp = client.get("/dashboard", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/login"


def test_web_login_flow_with_csrf(client, db):
    _seed_admin(db)
    # GET login to obtain a CSRF cookie + token.
    page = client.get("/login")
    token = re.search(r'name="csrf_token" value="([^"]+)"', page.text).group(1)

    # POST without CSRF token is rejected.
    bad = client.post("/login", data={"email": "webadmin@test.local",
                                      "password": "Password!1"})
    assert bad.status_code == 403

    # POST with the matching token logs in and redirects to the dashboard.
    good = client.post("/login", data={
        "email": "webadmin@test.local", "password": "Password!1",
        "csrf_token": token}, follow_redirects=False)
    assert good.status_code == 303
    assert good.headers["location"] == "/dashboard"
    assert "access_token" in good.cookies

    # The session cookie now grants access to a protected page.
    dash = client.get("/dashboard")
    assert dash.status_code == 200
    assert "Dashboard" in dash.text

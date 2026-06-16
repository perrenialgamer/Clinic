"""Authentication, JWT and role-based access-control tests."""

from __future__ import annotations

from tests.conftest import auth_headers

from app.core.security import hash_password, verify_password


def test_password_hashing_roundtrip():
    h = hash_password("S3cret!pass")
    assert h != "S3cret!pass"
    assert verify_password("S3cret!pass", h)
    assert not verify_password("wrong", h)


def test_login_success_and_failure(client, admin):
    ok = client.post("/api/auth/login",
                     json={"email": "admin@test.local", "password": "Password!1"})
    assert ok.status_code == 200
    assert ok.json()["user"]["role"] == "admin"

    bad = client.post("/api/auth/login",
                      json={"email": "admin@test.local", "password": "nope"})
    assert bad.status_code == 401


def test_unauthenticated_is_rejected(client):
    assert client.get("/api/patients").status_code == 401


def test_receptionist_cannot_manage_users(client, receptionist):
    headers = auth_headers(client, "recep@test.local")
    resp = client.get("/api/users", headers=headers)
    assert resp.status_code == 403


def test_admin_can_manage_users(client, admin):
    headers = auth_headers(client, "admin@test.local")
    assert client.get("/api/users", headers=headers).status_code == 200


def test_receptionist_cannot_delete_patient(client, receptionist):
    headers = auth_headers(client, "recep@test.local")
    created = client.post("/api/patients", headers=headers, json={"name": "Temp"})
    pid = created.json()["id"]
    # Deletion requires doctor+; receptionist is forbidden.
    assert client.delete(f"/api/patients/{pid}", headers=headers).status_code == 403

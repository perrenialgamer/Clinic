"""End-to-end tests for patients, invoices and PDF generation."""

from __future__ import annotations

from tests.conftest import auth_headers


def test_patient_crud_and_search(client, receptionist):
    h = auth_headers(client, "recep@test.local")

    created = client.post("/api/patients", headers=h,
                          json={"name": "Ravi Kumar", "age": 30, "contact": "9000000001"})
    assert created.status_code == 201
    pid = created.json()["id"]

    fetched = client.get(f"/api/patients/{pid}", headers=h)
    assert fetched.json()["name"] == "Ravi Kumar"

    client.patch(f"/api/patients/{pid}", headers=h, json={"age": 31})
    assert client.get(f"/api/patients/{pid}", headers=h).json()["age"] == 31

    found = client.get("/api/patients", headers=h, params={"q": "Ravi"})
    assert found.json()["total"] == 1


def test_invoice_status_and_pdf(client, receptionist):
    h = auth_headers(client, "recep@test.local")
    pid = client.post("/api/patients", headers=h, json={"name": "Bill Payer"}).json()["id"]

    inv = client.post("/api/invoices", headers=h, json={
        "patient_id": pid,
        "items": [{"name": "Scaling", "qty": 2, "price": 500}],
        "amount_paid": 500,
    })
    assert inv.status_code == 201
    body = inv.json()
    assert body["amount"] == 1000
    assert body["status"] == "partial"  # paid 500 of 1000

    pdf = client.get(f"/api/invoices/{body['id']}/pdf", headers=h)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content[:4] == b"%PDF"


def test_prescription_requires_doctor(client, receptionist, doctor):
    recep = auth_headers(client, "recep@test.local")
    doc = auth_headers(client, "doctor@test.local")
    pid = client.post("/api/patients", headers=recep, json={"name": "Pat"}).json()["id"]

    # Receptionist may not write a prescription.
    blocked = client.post("/api/prescriptions", headers=recep,
                          json={"patient_id": pid, "body": "Amoxicillin 500mg"})
    assert blocked.status_code == 403

    # Doctor can, and the PDF renders.
    rx = client.post("/api/prescriptions", headers=doc,
                     json={"patient_id": pid, "body": "Amoxicillin 500mg"})
    assert rx.status_code == 201
    pdf = client.get(f"/api/prescriptions/{rx.json()['id']}/pdf", headers=recep)
    assert pdf.content[:4] == b"%PDF"

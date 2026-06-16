"""Initialise the database and create the first admin user.

Usage:
    python -m scripts.seed              # tables + first admin
    python -m scripts.seed --demo       # also add sample staff & patients

Idempotent: re-running will not duplicate the admin or demo users.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.config import settings
from app.core.database import SessionLocal, init_db
from app.core.security import hash_password
from app.models.appointment import Appointment
from app.models.enums import Gender, UserRole
from app.models.patient import Patient
from app.models.user import User


def _get_or_create_user(db, *, name, email, password, role) -> User:
    user = db.scalar(select(User).where(User.email == email.lower()))
    if user:
        return user
    user = User(name=name, email=email.lower(), role=role,
                password_hash=hash_password(password))
    db.add(user)
    db.commit()
    db.refresh(user)
    print(f"  + {role.value:12} {email}")
    return user


def seed(demo: bool = False) -> None:
    print("Creating tables…")
    init_db()
    db = SessionLocal()
    try:
        print("Ensuring first admin…")
        _get_or_create_user(
            db, name=settings.first_admin_name, email=settings.first_admin_email,
            password=settings.first_admin_password, role=UserRole.admin,
        )

        if demo:
            print("Adding demo staff…")
            doctor = _get_or_create_user(
                db, name="Dr. Asha Rao", email="doctor@narayanidental.example",
                password="Doctor!2026", role=UserRole.doctor)
            _get_or_create_user(
                db, name="Reception Desk", email="reception@narayanidental.example",
                password="Reception!2026", role=UserRole.receptionist)

            if not db.scalar(select(Patient).limit(1)):
                print("Adding demo patients…")
                samples = [
                    ("Ravi Kumar", 34, Gender.male, "9000000001"),
                    ("Sneha Patel", 28, Gender.female, "9000000002"),
                    ("Imran Khan", 45, Gender.male, "9000000003"),
                ]
                for name, age, gender, phone in samples:
                    p = Patient(name=name, age=age, gender=gender, contact=phone)
                    db.add(p)
                    db.flush()
                    db.add(Appointment(
                        patient_id=p.id, doctor_id=doctor.id,
                        scheduled_at=datetime.now(timezone.utc) + timedelta(days=1),
                        reason="Routine check-up"))
                db.commit()
                print("  + 3 demo patients with appointments")

        print("\nDone. Log in with:")
        print(f"  Admin: {settings.first_admin_email} / {settings.first_admin_password}")
        if demo:
            print("  Doctor: doctor@narayanidental.example / Doctor!2026")
            print("  Reception: reception@narayanidental.example / Reception!2026")
    finally:
        db.close()


if __name__ == "__main__":
    seed(demo="--demo" in sys.argv)

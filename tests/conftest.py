import os
import uuid
from typing import Generator

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy.engine import make_url

os.environ["DATABASE_URL"] = "postgresql://postgres:postgres@localhost:5432/api_gateway_test"
os.environ["EMAIL_BACKEND"] = "mock"

test_database_url = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg2://postgres:postgres@localhost:5432/api_gateway_test",
)
test_database_name = make_url(test_database_url).database
if not test_database_name or not test_database_name.endswith("_test"):
    raise RuntimeError("TEST_DATABASE_URL must point to a database ending in _test")
os.environ["DATABASE_URL"] = test_database_url

from app.main import app  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402


@pytest.fixture(scope="session")
def db_engine():
    return engine


@pytest.fixture(autouse=True)
def clean_db(db_engine):
    """Drop and recreate all tables before each test for isolation."""
    # btree_gist is required by the appointments exclusion constraint.
    # CREATE EXTENSION must run outside a transaction (autocommit).
    with db_engine.connect() as conn:
        conn = conn.execution_options(isolation_level="AUTOCOMMIT")
        conn.execute(sa.text("CREATE EXTENSION IF NOT EXISTS btree_gist"))
    Base.metadata.drop_all(bind=db_engine)
    Base.metadata.create_all(bind=db_engine)
    yield
    Base.metadata.drop_all(bind=db_engine)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def _register(client, email=None, password="testpass123", role="patient"):
    if email is None:
        email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    resp = client.post("/api/v1/auth/register", json={"email": email, "password": password})
    assert resp.status_code == 201, resp.text
    return {"email": email, "password": password, "role": role}


def _login(client, credentials):
    resp = client.post(
        "/api/v1/auth/login",
        data={"username": credentials["email"], "password": credentials["password"]},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


@pytest.fixture
def patient(client):
    creds = _register(client, role="patient")
    token = _login(client, creds)
    return {"credentials": creds, "token": token}


@pytest.fixture
def doctor_user(client):
    creds = _register(client, role="doctor")
    token = _login(client, creds)
    return {"credentials": creds, "token": token}


@pytest.fixture
def admin_user(client, db):
    creds = _register(client, role="admin")
    from app.models.user import User

    user = db.query(User).filter(User.email == creds["email"]).first()
    user.role = "admin"
    db.commit()
    token = _login(client, creds)
    return {"credentials": creds, "token": token}


@pytest.fixture
def doctor_profile(client, db, doctor_user):
    from app.models.user import User
    from app.models.doctor_profile import DoctorProfile
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()
    profile = DoctorProfile(
        user_id=user.id, specialization="Cardiology", license_number="LIC-123",
        bio="Experienced cardiologist", consultation_fee=100.00, is_active=True,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


@pytest.fixture
def doctor_availability(client, db, doctor_user):
    from app.models.user import User
    from app.models.availability import DoctorAvailability
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()
    avail = DoctorAvailability(
        doctor_id=user.id, day_of_week=0, start_time="09:00", end_time="17:00",
    )
    db.add(avail)
    db.commit()
    return avail

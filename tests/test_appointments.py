import threading
from datetime import datetime, timezone, timedelta

# ---- Booking ----

def test_book_appointment_success(client, patient, doctor_profile, doctor_availability, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    start = "2026-11-02T09:00:00+00:00"
    response = client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": start},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["doctor_id"] == user.id
    assert body["status"] == "scheduled"
    assert body["id"] is not None


def test_book_appointment_sets_patient(client, patient, doctor_profile, doctor_availability, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    patient_me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {patient['token']}"}).json()
    patient_id = patient_me["id"]

    response = client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": "2026-11-02T10:00:00+00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 201
    assert response.json()["patient_id"] == patient_id


def test_book_past_appointment_rejected(client, patient, doctor_profile, doctor_availability, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    past = "2020-01-01T09:00:00+00:00"
    response = client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": past},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 400, response.text


def test_book_outside_working_hours_rejected(client, patient, doctor_profile, doctor_availability, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    response = client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": "2026-11-08T09:00:00+00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 409, response.text


def test_doctor_cannot_book(client, doctor_user, doctor_profile, doctor_availability, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    response = client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": "2026-11-02T09:00:00+00:00"},
        headers={"Authorization": f"Bearer {doctor_user['token']}"},
    )
    assert response.status_code == 403, response.text

# ---- Duplicate booking ----

def test_duplicate_booking_conflict(client, patient, doctor_profile, doctor_availability, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    start = "2026-11-02T09:00:00+00:00"
    r1 = client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": start},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert r1.status_code == 201, r1.text

    r2 = client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": start},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert r2.status_code == 409, r2.text


def test_overlapping_booking_conflict(client, patient, doctor_profile, doctor_availability, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": "2026-11-02T09:00:00+00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    response = client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": "2026-11-02T09:15:00+00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 409, response.text

# ---- Concurrent booking ----

def test_concurrent_booking_only_one_succeeds(client, patient, doctor_profile, doctor_availability, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    start = "2026-11-02T14:00:00+00:00"
    results = []
    errors = []

    def make_request():
        try:
            from fastapi.testclient import TestClient
            from app.main import app
            c = TestClient(app)
            import uuid as _uuid
            email = f"conc_{_uuid.uuid4().hex[:8]}@example.com"
            c.post("/api/v1/auth/register", json={"email": email, "password": "testpass123"})
            login_resp = c.post(
                "/api/v1/auth/login",
                data={"username": email, "password": "testpass123"},
            )
            token = login_resp.json()["access_token"]
            resp = c.post(
                "/api/v1/appointments",
                json={"doctor_id": user.id, "starts_at": start},
                headers={"Authorization": f"Bearer {token}"},
            )
            results.append(resp.status_code)
        except Exception as exc:
            errors.append(str(exc))

    threads = [threading.Thread(target=make_request) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    successes = [s for s in results if s == 201]
    conflicts = [s for s in results if s == 409]
    assert len(successes) == 1, f"Expected exactly 1 success, got {len(successes)}: {results}"
    assert len(conflicts) == 9, f"Expected exactly 9 conflicts, got {len(conflicts)}: {results}"
    assert not errors, f"Unexpected errors: {errors}"

# ---- My appointments ----

def test_list_my_appointments(client, patient, doctor_profile, doctor_availability, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": "2026-11-02T09:00:00+00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": "2026-11-02T10:00:00+00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )

    response = client.get(
        "/api/v1/appointments/me",
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body) == 2


def test_patient_cannot_see_another_patients_appointments(client, patient, doctor_profile, doctor_availability, doctor_user, db):
    from app.models.user import User
    import uuid
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": "2026-11-02T09:00:00+00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )

    other_email = f"other_{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/v1/auth/register", json={"email": other_email, "password": "testpass123"})
    login_resp = client.post(
        "/api/v1/auth/login",
        data={"username": other_email, "password": "testpass123"},
    )
    other_token = login_resp.json()["access_token"]

    response = client.get(
        "/api/v1/appointments/me",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert response.status_code == 200
    assert response.json() == []

# ---- Get appointment ----

def test_get_appointment_as_patient(client, patient, doctor_profile, doctor_availability, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    book_resp = client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": "2026-11-02T09:00:00+00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    appt_id = book_resp.json()["id"]

    response = client.get(
        f"/api/v1/appointments/{appt_id}",
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["id"] == appt_id


def test_patient_cannot_access_another_patients_appointment(client, patient, doctor_profile, doctor_availability, doctor_user, db):
    from app.models.user import User
    import uuid
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    book_resp = client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": "2026-11-02T09:00:00+00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    appt_id = book_resp.json()["id"]

    other_email = f"other2_{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/v1/auth/register", json={"email": other_email, "password": "testpass123"})
    login_resp = client.post(
        "/api/v1/auth/login",
        data={"username": other_email, "password": "testpass123"},
    )
    other_token = login_resp.json()["access_token"]

    response = client.get(
        f"/api/v1/appointments/{appt_id}",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert response.status_code == 403, response.text


def test_get_nonexistent_appointment(client, patient):
    response = client.get(
        "/api/v1/appointments/999999",
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 404

# ---- Cancel ----

def test_cancel_appointment_releases_slot(client, patient, doctor_profile, doctor_availability, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    book_resp = client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": "2026-11-02T11:00:00+00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    appt_id = book_resp.json()["id"]

    cancel_resp = client.patch(
        f"/api/v1/appointments/{appt_id}/cancel",
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert cancel_resp.status_code == 200, cancel_resp.text
    assert cancel_resp.json()["status"] == "cancelled"

    rebook_resp = client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": "2026-11-02T11:00:00+00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert rebook_resp.status_code == 201, rebook_resp.text


def test_cancel_already_cancelled_rejected(client, patient, doctor_profile, doctor_availability, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    book_resp = client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": "2026-11-02T12:00:00+00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    appt_id = book_resp.json()["id"]

    client.patch(
        f"/api/v1/appointments/{appt_id}/cancel",
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    response = client.patch(
        f"/api/v1/appointments/{appt_id}/cancel",
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 400, response.text


def test_patient_cannot_cancel_another_patients_appointment(client, patient, doctor_profile, doctor_availability, doctor_user, db):
    from app.models.user import User
    import uuid
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    book_resp = client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": "2026-11-02T13:00:00+00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    appt_id = book_resp.json()["id"]

    other_email = f"other3_{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/v1/auth/register", json={"email": other_email, "password": "testpass123"})
    login_resp = client.post(
        "/api/v1/auth/login",
        data={"username": other_email, "password": "testpass123"},
    )
    other_token = login_resp.json()["access_token"]

    response = client.patch(
        f"/api/v1/appointments/{appt_id}/cancel",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert response.status_code == 403, response.text

# ---- Reschedule ----

def test_reschedule_appointment(client, patient, doctor_profile, doctor_availability, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    book_resp = client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": "2026-11-02T14:00:00+00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    appt_id = book_resp.json()["id"]

    response = client.patch(
        f"/api/v1/appointments/{appt_id}/reschedule",
        json={"starts_at": "2026-11-02T15:00:00+00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 200, response.text
    assert datetime.fromisoformat(response.json()["starts_at"]) == datetime.fromisoformat(
        "2026-11-02T15:00:00+00:00"
    )


def test_reschedule_to_booked_slot_conflict(client, patient, doctor_profile, doctor_availability, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": "2026-11-02T16:00:00+00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    book_resp = client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": "2026-11-02T16:30:00+00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    appt_id = book_resp.json()["id"]

    response = client.patch(
        f"/api/v1/appointments/{appt_id}/reschedule",
        json={"starts_at": "2026-11-02T16:00:00+00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 409, response.text

# ---- Blocked periods ----

def test_blocked_period_prevents_booking(client, patient, doctor_profile, doctor_user, db):
    from app.models.user import User
    from app.models.blocked_period import BlockedPeriod
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    blocked = BlockedPeriod(
        doctor_id=user.id,
        starts_at=datetime(2026, 11, 2, 10, 0, tzinfo=timezone.utc),
        ends_at=datetime(2026, 11, 2, 11, 0, tzinfo=timezone.utc),
        reason="Lunch break",
    )
    db.add(blocked)
    db.commit()

    response = client.post(
        "/api/v1/appointments",
        json={"doctor_id": user.id, "starts_at": "2026-11-02T10:30:00+00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 409, response.text


def test_naive_appointment_datetime_is_rejected(client, patient, doctor_profile, doctor_availability, doctor_user, db):
    from app.models.user import User

    doctor = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    doctor.role = "doctor"
    db.commit()
    response = client.post(
        "/api/v1/appointments",
        json={"doctor_id": doctor.id, "starts_at": "2026-11-02T09:00:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 422


def test_email_failure_does_not_undo_booking(
    client, patient, doctor_profile, doctor_availability, doctor_user, db, monkeypatch
):
    from app.models.appointment import Appointment
    from app.models.user import User
    from app.services.email_service import email_service

    doctor = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    doctor.role = "doctor"
    db.commit()

    def fail_email(**kwargs):
        raise RuntimeError("mail server unavailable")

    monkeypatch.setattr(email_service, "send_booking_confirmation", fail_email)
    response = client.post(
        "/api/v1/appointments",
        json={"doctor_id": doctor.id, "starts_at": "2026-11-02T09:00:00Z"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 201, response.text
    appointment = db.query(Appointment).filter(Appointment.id == response.json()["id"]).one()
    assert appointment.status == "scheduled"


def test_reschedule_conflict_rolls_back_original_appointment(
    client, patient, doctor_profile, doctor_availability, doctor_user, db
):
    from app.models.user import User

    doctor = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    doctor.role = "doctor"
    db.commit()
    first = client.post(
        "/api/v1/appointments",
        json={"doctor_id": doctor.id, "starts_at": "2026-11-02T15:00:00Z"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    second = client.post(
        "/api/v1/appointments",
        json={"doctor_id": doctor.id, "starts_at": "2026-11-02T16:00:00Z"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    response = client.patch(
        f"/api/v1/appointments/{first.json()['id']}/reschedule",
        json={"starts_at": "2026-11-02T16:00:00Z"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 409
    original = client.get(
        f"/api/v1/appointments/{first.json()['id']}",
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert datetime.fromisoformat(original.json()["starts_at"]) == datetime.fromisoformat(
        "2026-11-02T15:00:00Z"
    )
    assert second.status_code == 201


def test_database_rejects_nonpositive_appointment_duration(
    patient, doctor_profile, doctor_availability, doctor_user, db
):
    import pytest
    from sqlalchemy.exc import IntegrityError
    from app.models.appointment import Appointment
    from app.models.user import User

    doctor = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    patient_user = db.query(User).filter(User.email == patient["credentials"]["email"]).first()
    instant = datetime(2026, 11, 2, 9, 0, tzinfo=timezone.utc)
    db.add(
        Appointment(
            doctor_id=doctor.id,
            patient_id=patient_user.id,
            starts_at=instant,
            ends_at=instant,
            status="scheduled",
        )
    )
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_cancellation_email_failure_does_not_restore_appointment(
    client, patient, doctor_profile, doctor_availability, doctor_user, monkeypatch
):
    from app.services.email_service import email_service

    response = client.post(
        "/api/v1/appointments",
        json={
            "doctor_id": doctor_profile.user_id,
            "starts_at": "2026-11-02T09:00:00Z",
        },
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 201, response.text

    def fail_email(**kwargs):
        raise RuntimeError("mail server unavailable")

    monkeypatch.setattr(email_service, "send_cancellation_notification", fail_email)
    cancelled = client.patch(
        f"/api/v1/appointments/{response.json()['id']}/cancel",
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

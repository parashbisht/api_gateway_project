def test_add_availability_for_self(client, doctor_profile, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    response = client.post(
        f"/api/v1/doctors/{user.id}/availability",
        json={"day_of_week": 0, "start_time": "09:00", "end_time": "17:00"},
        headers={"Authorization": f"Bearer {doctor_user['token']}"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["day_of_week"] == 0
    assert body["start_time"] == "09:00"
    assert body["end_time"] == "17:00"


def test_patient_cannot_set_availability(client, patient, doctor_user):
    response = client.post(
        f"/api/v1/doctors/{doctor_user['credentials']['email']}/availability",
        json={"day_of_week": 0, "start_time": "09:00", "end_time": "17:00"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 403, response.text


def test_duplicate_weekday_conflict(client, doctor_availability, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    response = client.post(
        f"/api/v1/doctors/{user.id}/availability",
        json={"day_of_week": 0, "start_time": "10:00", "end_time": "16:00"},
        headers={"Authorization": f"Bearer {doctor_user['token']}"},
    )
    assert response.status_code == 409, response.text


def test_end_before_start_rejected(client, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    response = client.post(
        f"/api/v1/doctors/{user.id}/availability",
        json={"day_of_week": 0, "start_time": "17:00", "end_time": "09:00"},
        headers={"Authorization": f"Bearer {doctor_user['token']}"},
    )
    assert response.status_code == 422, response.text


def test_invalid_day_of_week_rejected(client, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    response = client.post(
        f"/api/v1/doctors/{user.id}/availability",
        json={"day_of_week": 7, "start_time": "09:00", "end_time": "17:00"},
        headers={"Authorization": f"Bearer {doctor_user['token']}"},
    )
    assert response.status_code == 422, response.text


def test_get_available_slots(client, doctor_profile, doctor_availability, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    response = client.get("/api/v1/doctors/{}/slots?date=2026-11-02".format(user.id))
    assert response.status_code == 200, response.text
    slots = response.json()
    assert len(slots) > 0
    assert len(slots) == 16


def test_slots_respect_working_hours(client, doctor_profile, doctor_availability, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    response = client.get("/api/v1/doctors/{}/slots?date=2026-11-02".format(user.id))
    assert response.status_code == 200
    slots = response.json()
    for slot in slots:
        from datetime import datetime
        starts = datetime.fromisoformat(slot["starts_at"])
        assert starts.hour >= 9
        assert starts.hour < 17


def test_no_availability_means_no_slots(client, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    response = client.get("/api/v1/doctors/{}/slots?date=2026-11-02".format(user.id))
    assert response.status_code == 200
    assert response.json() == []


def test_invalid_date_format(client, doctor_user):
    response = client.get("/api/v1/doctors/1/slots?date=not-a-date")
    assert response.status_code in (422, 404), response.text

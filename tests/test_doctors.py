def test_create_doctor_profile_as_doctor(client, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    response = client.post(
        "/api/v1/doctors",
        json={
            "specialization": "Cardiology",
            "license_number": "LIC-123",
            "bio": "Experienced cardiologist",
            "consultation_fee": 150.00,
        },
        headers={"Authorization": f"Bearer {doctor_user['token']}"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["specialization"] == "Cardiology"
    assert body["license_number"] == "LIC-123"
    assert body["consultation_fee"] == 150.00
    assert body["user_id"] == user.id


def test_create_doctor_profile_patient_forbidden(client, patient):
    response = client.post(
        "/api/v1/doctors",
        json={"specialization": "Cardiology"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 403, response.text


def test_create_doctor_profile_duplicate(client, doctor_profile, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    response = client.post(
        "/api/v1/doctors",
        json={"specialization": "Cardiology"},
        headers={"Authorization": f"Bearer {doctor_user['token']}"},
    )
    assert response.status_code == 409, response.text


def test_list_doctors(client, doctor_profile, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    response = client.get("/api/v1/doctors")
    assert response.status_code == 200, response.text
    body = response.json()
    assert isinstance(body, list)
    assert any(d["specialization"] == "Cardiology" for d in body)


def test_get_doctor_details(client, doctor_profile, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    response = client.get(f"/api/v1/doctors/{user.id}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] == doctor_profile.id
    assert body["user_id"] == user.id
    assert body["specialization"] == "Cardiology"


def test_get_inactive_doctor_not_found(client, doctor_profile, doctor_user, db):
    from app.models.user import User

    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    doctor_profile.is_active = False
    db.commit()

    response = client.get(f"/api/v1/doctors/{user.id}")
    assert response.status_code == 404


def test_get_doctor_not_found(client):
    response = client.get("/api/v1/doctors/999999")
    assert response.status_code == 404


def test_update_own_doctor_profile(client, doctor_profile, doctor_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    response = client.patch(
        f"/api/v1/doctors/{user.id}",
        json={"bio": "Updated bio"},
        headers={"Authorization": f"Bearer {doctor_user['token']}"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["bio"] == "Updated bio"


def test_patient_cannot_update_another_doctor_profile(client, doctor_profile, doctor_user, patient, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    response = client.patch(
        f"/api/v1/doctors/{user.id}",
        json={"bio": "hack"},
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 403, response.text


def test_admin_can_update_doctor_profile(client, doctor_profile, doctor_user, admin_user, db):
    from app.models.user import User
    user = db.query(User).filter(User.email == doctor_user["credentials"]["email"]).first()
    user.role = "doctor"
    db.add(user)
    db.commit()

    response = client.patch(
        f"/api/v1/doctors/{user.id}",
        json={"bio": "Admin updated"},
        headers={"Authorization": f"Bearer {admin_user['token']}"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["bio"] == "Admin updated"


def test_unauthenticated_cannot_create_doctor(client):
    response = client.post("/api/v1/doctors", json={"specialization": "Cardiology"})
    assert response.status_code == 401


def test_admin_can_create_doctor_profile_for_patient(client, admin_user, patient, db):
    from app.models.user import User

    patient_user = db.query(User).filter(
        User.email == patient["credentials"]["email"]
    ).first()
    response = client.post(
        "/api/v1/doctors",
        json={"user_id": patient_user.id, "specialization": "Dermatology"},
        headers={"Authorization": f"Bearer {admin_user['token']}"},
    )
    assert response.status_code == 201, response.text
    db.refresh(patient_user)
    assert patient_user.role == "doctor"
    assert response.json()["user_id"] == patient_user.id

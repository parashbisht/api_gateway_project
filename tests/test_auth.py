from datetime import datetime, timezone
from jose import jwt

from app.core.config import settings


def test_register_new_user(client):
    import uuid
    email = f"reg_{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "testpass123"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["email"] == email
    assert body["role"] == "patient"
    assert body["is_active"] is True
    assert "hashed_password" not in body


def test_register_duplicate_email_fails(client, patient):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": patient["credentials"]["email"], "password": "anotherpass123"},
    )
    assert response.status_code == 400, response.text


def test_register_weak_password_rejected(client):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "weakpass@example.com", "password": "123"},
    )
    assert response.status_code == 422


def test_login_success(client, patient):
    response = client.post(
        "/api/v1/auth/login",
        data={"username": patient["credentials"]["email"], "password": patient["credentials"]["password"]},
    )
    assert response.status_code == 200, response.text
    assert "access_token" in response.json()


def test_login_wrong_password_fails(client, patient):
    response = client.post(
        "/api/v1/auth/login",
        data={"username": patient["credentials"]["email"], "password": "wrongpassword"},
    )
    assert response.status_code == 401


def test_login_inactive_user(client, db, patient):
    from app.models.user import User
    user = db.query(User).filter(User.email == patient["credentials"]["email"]).first()
    user.is_active = False
    db.commit()
    response = client.post(
        "/api/v1/auth/login",
        data={"username": patient["credentials"]["email"], "password": patient["credentials"]["password"]},
    )
    assert response.status_code == 401


def test_me_with_valid_token(client, patient):
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {patient['token']}"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["email"] == patient["credentials"]["email"]


def test_me_with_no_token(client):
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401


def test_me_with_invalid_token(client):
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer garbage_token_here"},
    )
    assert response.status_code == 401


def test_expired_jwt_rejected(client, patient):
    expired_payload = {"sub": "1", "exp": int(datetime.now(timezone.utc).timestamp()) - 60}
    expired_token = jwt.encode(expired_payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert response.status_code == 401


def test_wrong_signature_jwt_rejected(client):
    bad_token = jwt.encode({"sub": "1", "exp": int(datetime.now(timezone.utc).timestamp()) + 3600}, "wrong-secret", algorithm="HS256")
    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {bad_token}"})
    assert response.status_code == 401


def test_error_response_has_request_id(client):
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    body = response.json()
    assert body["success"] is False
    assert "code" in body["error"]
    assert "message" in body["error"]
    assert "request_id" in body["error"]

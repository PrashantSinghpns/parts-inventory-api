from app.core.security import create_access_token

LOGIN_URL = "/api/v1/auth/login"


def login(client, email, password):
    return client.post(LOGIN_URL, data={"username": email, "password": password})


def test_login_returns_token(client, admin_user):
    response = login(client, "admin@test.com", "Password123")
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]


def test_login_is_case_insensitive_for_email(client, admin_user):
    assert login(client, "ADMIN@test.com", "Password123").status_code == 200


def test_login_wrong_password_returns_401(client, admin_user):
    response = login(client, "admin@test.com", "wrong-password")
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_login_unknown_email_returns_same_401(client):
    response = login(client, "nobody@test.com", "Password123")
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_inactive_user_cannot_log_in(client, db, staff_user):
    staff_user.is_active = False
    db.commit()
    assert login(client, "staff@test.com", "Password123").status_code == 401


def test_me_returns_current_user(client, staff_headers):
    response = client.get("/api/v1/auth/me", headers=staff_headers)
    assert response.status_code == 200
    assert response.json()["email"] == "staff@test.com"
    assert response.json()["role"] == "staff"
    assert "hashed_password" not in response.json()


def test_protected_route_without_token_returns_401(client):
    assert client.get("/api/v1/parts").status_code == 401


def test_invalid_token_returns_401(client):
    response = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert response.status_code == 401


def test_expired_token_returns_401(client, admin_user):
    token = create_access_token(admin_user.id, expires_minutes=-1)
    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_token_for_deleted_user_returns_401(client):
    token = create_access_token(999_999)
    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_admin_can_register_user(client, admin_headers):
    payload = {
        "email": "New.Mechanic@test.com",
        "full_name": "New Mechanic",
        "password": "Secret1234",
        "role": "staff",
    }
    response = client.post("/api/v1/auth/register", json=payload, headers=admin_headers)
    assert response.status_code == 201
    assert response.json()["email"] == "new.mechanic@test.com"
    # The new user can log in.
    assert login(client, "new.mechanic@test.com", "Secret1234").status_code == 200


def test_register_duplicate_email_returns_409(client, admin_headers, staff_user):
    payload = {"email": "staff@test.com", "full_name": "Dup", "password": "Secret1234"}
    response = client.post("/api/v1/auth/register", json=payload, headers=admin_headers)
    assert response.status_code == 409


def test_staff_cannot_register_users(client, staff_headers):
    payload = {"email": "x@test.com", "full_name": "X User", "password": "Secret1234"}
    response = client.post("/api/v1/auth/register", json=payload, headers=staff_headers)
    assert response.status_code == 403


def test_register_short_password_returns_422(client, admin_headers):
    payload = {"email": "x@test.com", "full_name": "X User", "password": "short"}
    response = client.post("/api/v1/auth/register", json=payload, headers=admin_headers)
    assert response.status_code == 422

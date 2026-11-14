from datetime import timedelta
from fastapi.testclient import TestClient
from fastapi import HTTPException, status
import pytest

import fastapi_auth as auth


client = TestClient(auth.app)


@pytest.fixture(autouse=True)
def mock_database(monkeypatch):
    users = {
        "user@example.com": auth.UserInDB(
                email="user@example.com",
                role="user",
                hashed_password=auth.get_password_hash("UserPass123!"),
            ),
        "admin@example.com": auth.UserInDB(
                email="admin@example.com",
                role="admin",
                hashed_password=auth.get_password_hash("AdminPass123!"),
            ),
        "superadmin@example.com": auth.UserInDB(
                email="superadmin@example.com",
                role="superadmin",
                hashed_password=auth.get_password_hash("SuperAdminPass123!"),
            ),
    }

    def get_test_user(email):
        return users.get(email)

    def create_test_user(email, password):
        email = email.strip().lower()
        if email in users:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="El usuario ya existe",
            )
        user = auth.UserInDB(
            email=email,
            role="user",
            hashed_password=auth.get_password_hash(password),
        )
        users[email] = user
        return auth.UserPublic(email=email, role="user")

    monkeypatch.setattr(auth, "get_user", get_test_user)
    monkeypatch.setattr(auth, "create_user", create_test_user)
    return users


def login(email: str, password: str) -> str:
    response = client.post(
        "/auth/login",
        data={"username": email, "password": password},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def test_login_returns_bearer_token():
    token = login("user@example.com", "UserPass123!")
    assert token


def test_invalid_credentials_return_401():
    response = client.post(
        "/auth/login",
        data={"username": "user@example.com", "password": "wrong"},
    )
    assert response.status_code == 401


def test_registers_user_with_hashed_password(mock_database):
    users = mock_database
    response = client.post(
        "/auth/register",
        json={"email": "new@example.com", "password": "NewPass123!"},
    )
    assert response.status_code == 201
    assert response.json() == {"email": "new@example.com", "role": "user"}
    assert users["new@example.com"].hashed_password != "NewPass123!"
    assert login("new@example.com", "NewPass123!")


def test_registration_rejects_duplicate_user():
    response = client.post(
        "/auth/register",
        json={"email": "user@example.com", "password": "NewPass123!"},
    )
    assert response.status_code == 409


def test_current_user_is_loaded_from_token():
    token = login("user@example.com", "UserPass123!")
    response = client.get(
        "/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert response.json()["email"] == "user@example.com"
    assert "hashed_password" not in response.json()


def test_missing_or_invalid_token_returns_401():
    assert client.get("/user/orders").status_code == 401
    assert client.get(
        "/orders", headers={"Authorization": "Bearer invalid"}
    ).status_code == 401


def test_expired_token_returns_401():
    token = auth.create_access_token(
        {"sub": "user@example.com", "role": "user"},
        expires_delta=timedelta(seconds=-1),
    )
    response = client.get(
        "/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 401


def test_rbac_allows_user_orders_and_denies_admin_orders():
    user_token = login("user@example.com", "UserPass123!")
    headers = {"Authorization": f"Bearer {user_token}"}
    assert client.get("/user/orders", headers=headers).status_code == 503
    assert client.get("/admin/orders", headers=headers).status_code == 403


def test_rbac_allows_admin_orders():
    admin_token = login("admin@example.com", "AdminPass123!")
    response = client.get(
        "/admin/orders", headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert response.status_code == 503


def test_superadmin_endpoint_requires_superadmin_role():
    admin_token = login("admin@example.com", "AdminPass123!")
    response = client.get(
        "/superadmin/orders",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 403


def test_superadmin_can_access_superadmin_endpoint():
    superadmin_token = login(
        "superadmin@example.com", "SuperAdminPass123!"
    )
    response = client.get(
        "/superadmin/orders",
        headers={"Authorization": f"Bearer {superadmin_token}"},
    )
    assert response.status_code == 503

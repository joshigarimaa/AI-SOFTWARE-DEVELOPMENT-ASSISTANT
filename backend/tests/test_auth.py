
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from app.api.routes import auth
from app.core.security import create_access_token
from app.database.session import get_db
from app.main import app
from fastapi.testclient import TestClient


@pytest.fixture
def db():
    """Provide a mocked database session."""
    return MagicMock()


@pytest.fixture
def client(db):
    """Provide a test client with a mocked database dependency."""

    def override_get_db():
        yield db

    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)


@pytest.fixture
def test_user():
    """Create a mock user."""

    return SimpleNamespace(
        id=1,
        username="testuser",
        email="test@example.com",
        full_name="Test User",
        is_active=True,
        is_superuser=False,
        hashed_password="hashed_password",
    )


def test_register_user_success(client, test_user, monkeypatch):
    """Test successful user registration."""

    monkeypatch.setattr(
        auth.auth_service,
        "get_user_by_username",
        lambda db, username: None,
    )

    monkeypatch.setattr(
        auth.auth_service,
        "get_user_by_email",
        lambda db, email: None,
    )

    monkeypatch.setattr(
        auth.auth_service,
        "create_user",
        lambda db, data: test_user,
    )

    response = client.post(
        "/auth/register",
        json={
            "username": "testuser",
            "email": "test@example.com",
            "password": "StrongPass123",
            "full_name": "Test User",
        },
    )

    assert response.status_code == 201
    assert response.json()["username"] == "testuser"
    assert "hashed_password" not in response.json()
    assert "password" not in response.json()


def test_register_duplicate_username(client, monkeypatch):
    """Test registration with an existing username."""

    monkeypatch.setattr(
        auth.auth_service,
        "get_user_by_username",
        lambda db, username: object(),
    )

    response = client.post(
        "/auth/register",
        json={
            "username": "testuser",
            "email": "new@example.com",
            "password": "StrongPass123",
        },
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Username already registered."


def test_register_duplicate_email(client, monkeypatch):
    """Test registration with an existing email."""

    monkeypatch.setattr(
        auth.auth_service,
        "get_user_by_username",
        lambda db, username: None,
    )

    monkeypatch.setattr(
        auth.auth_service,
        "get_user_by_email",
        lambda db, email: object(),
    )

    response = client.post(
        "/auth/register",
        json={
            "username": "newuser",
            "email": "test@example.com",
            "password": "StrongPass123",
        },
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Email already registered."


def test_login_success(client, test_user, monkeypatch):
    """Test successful login and JWT generation."""

    monkeypatch.setattr(
        auth.auth_service,
        "authenticate_user",
        lambda db, username, password: test_user,
    )

    response = client.post(
        "/auth/login",
        json={
            "username": "testuser",
            "password": "StrongPass123",
        },
    )

    assert response.status_code == 200
    assert "access_token" in response.json()
    assert response.json()["token_type"] == "bearer"


def test_login_invalid_credentials(client, monkeypatch):
    """Test login with incorrect credentials."""

    monkeypatch.setattr(
        auth.auth_service,
        "authenticate_user",
        lambda db, username, password: None,
    )

    response = client.post(
        "/auth/login",
        json={
            "username": "testuser",
            "password": "WrongPassword123",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect username or password."


def test_get_current_user_success(client, test_user, monkeypatch):
    """Test retrieving the authenticated user's profile."""

    monkeypatch.setattr(
        auth.auth_service,
        "get_user_by_id",
        lambda db, user_id: test_user,
    )

    token = create_access_token(
        data={"sub": str(test_user.id)},
    )

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["username"] == "testuser"
    assert response.json()["email"] == "test@example.com"
    assert "hashed_password" not in response.json()


def test_get_current_user_without_token(client):
    """Test accessing the protected profile without a token."""

    response = client.get("/auth/me")

    assert response.status_code == 401


def test_get_current_user_with_invalid_token(client):
    """Test accessing the protected profile with an invalid token."""

    response = client.get(
        "/auth/me",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Invalid or expired authentication token."
    )


def test_get_current_user_inactive(client, monkeypatch):
    """Test that inactive users cannot access their profile."""

    inactive_user = SimpleNamespace(
        id=1,
        is_active=False,
    )

    monkeypatch.setattr(
        auth.auth_service,
        "get_user_by_id",
        lambda db, user_id: inactive_user,
    )

    token = create_access_token(
        data={"sub": "1"},
    )

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "User not found or inactive."

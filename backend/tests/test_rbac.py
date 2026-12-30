
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from app.api.routes import auth, rbac
from app.database.session import get_db
from app.main import app
from fastapi.testclient import TestClient


@pytest.fixture
def db():
    """Provide a mocked database session."""
    return MagicMock()


@pytest.fixture
def normal_user():
    """Create a normal authenticated user."""
    return SimpleNamespace(
        id=2,
        username="normaluser",
        is_active=True,
        is_superuser=False,
        roles=[],
    )


@pytest.fixture
def admin_user():
    """Create an administrator."""
    return SimpleNamespace(
        id=1,
        username="adminuser",
        is_active=True,
        is_superuser=True,
        roles=[],
    )


@pytest.fixture
def client(db, normal_user):
    """Provide a test client with mocked database and authentication."""

    def override_get_db():
        yield db

    original_overrides = app.dependency_overrides.copy()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[auth.get_current_user] = lambda: normal_user

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)


def test_create_role_success(client, admin_user, monkeypatch):
    """An administrator can create a role."""

    app.dependency_overrides[auth.get_current_user] = (
        lambda: admin_user
    )

    role = SimpleNamespace(
        id=1,
        name="developer",
        description="Developer role",
    )

    monkeypatch.setattr(
        rbac.rbac_service,
        "create_role",
        lambda db, name, description: role,
    )

    response = client.post(
        "/rbac/roles",
        json={
            "name": "developer",
            "description": "Developer role",
        },
    )

    assert response.status_code == 201
    assert response.json()["name"] == "developer"


def test_normal_user_cannot_create_role(client):
    """A normal user cannot create a role."""

    response = client.post(
        "/rbac/roles",
        json={"name": "unauthorized"},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "You do not have permission to perform this action."
    )


def test_normal_user_cannot_assign_admin_role(client):
    """A normal user cannot assign an administrator role."""

    response = client.post(
        "/rbac/users/2/roles",
        json={"role_name": "admin"},
    )

    assert response.status_code == 403


def test_get_own_roles(client, monkeypatch):
    """A user can view their own roles."""

    monkeypatch.setattr(
        rbac.rbac_service,
        "get_user_by_id",
        lambda db, user_id: SimpleNamespace(
            id=2,
            username="normaluser",
            roles=[],
        ),
    )

    response = client.get("/rbac/users/2/roles")

    assert response.status_code == 200
    assert response.json()["user_id"] == 2
    assert response.json()["username"] == "normaluser"
    assert response.json()["roles"] == []


def test_cannot_view_another_users_roles(client, monkeypatch):
    """A normal user cannot view another user's roles."""

    monkeypatch.setattr(
        rbac.rbac_service,
        "user_has_permission",
        lambda db, user, permission: False,
    )

    response = client.get("/rbac/users/1/roles")

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "You cannot view another user's roles."
    )


def test_get_own_permissions(client, monkeypatch):
    """A user can view their own permissions."""

    monkeypatch.setattr(
        rbac.rbac_service,
        "get_user_by_id",
        lambda db, user_id: SimpleNamespace(
            id=2,
            username="normaluser",
            roles=[],
        ),
    )

    response = client.get("/rbac/users/2/permissions")

    assert response.status_code == 200
    assert response.json()["user_id"] == 2
    assert response.json()["username"] == "normaluser"
    assert response.json()["permissions"] == []


def test_cannot_view_another_users_permissions(client, monkeypatch):
    """A normal user cannot view another user's permissions."""

    monkeypatch.setattr(
        rbac.rbac_service,
        "user_has_permission",
        lambda db, user, permission: False,
    )

    response = client.get("/rbac/users/1/permissions")

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "You cannot view another user's permissions."
    )


def test_create_permission_requires_authentication(client):
    """Permission creation requires authentication."""

    # Temporarily remove the mocked authenticated user.
    original_override = app.dependency_overrides.pop(
        auth.get_current_user,
        None,
    )

    try:
        response = client.post(
            "/rbac/permissions",
            json={"name": "execute_agents"},
        )
    finally:
        if original_override is not None:
            app.dependency_overrides[
                auth.get_current_user
            ] = original_override

    assert response.status_code == 401

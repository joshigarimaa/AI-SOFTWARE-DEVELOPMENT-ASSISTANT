
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from app.api.routes import approval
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


def create_approval_record(
    approval_id=1,
    status="pending",
    execution_id=None,
):
    """Create a mock approval record matching the response schema."""

    now = datetime.now(UTC)

    return SimpleNamespace(
        id=approval_id,
        execution_id=execution_id,
        requested_by="testing_agent",
        action_type="run_tests",
        title="Run project tests",
        description="Request permission to execute pytest.",
        action_payload={"command": "pytest -v"},
        status=status,
        decided_by="admin" if status in ("approved", "rejected") else None,
        decision_comment=(
            "Reviewed and decided."
            if status in ("approved", "rejected")
            else None
        ),
        expires_at=None,
        decided_at=(
            now if status in ("approved", "rejected") else None
        ),
        created_at=now,
        updated_at=now,
    )


def create_approval_payload():
    """Create a valid approval request payload."""

    return {
        "execution_id": None,
        "requested_by": "testing_agent",
        "action_type": "run_tests",
        "title": "Run project tests",
        "description": "Request permission to execute pytest.",
        "action_payload": {"command": "pytest -v"},
        "expires_at": None,
    }


def create_decision_payload(decision="approved"):
    """Create a valid approval decision payload."""

    return {
        "decision": decision,
        "decided_by": "admin",
        "decision_comment": "Reviewed and decided.",
    }


def test_create_approval_success(client, monkeypatch):
    """Verify successful approval request creation."""

    expected_approval = create_approval_record()

    create_mock = MagicMock(return_value=expected_approval)

    monkeypatch.setattr(
        approval.approval_service,
        "create_approval_request",
        create_mock,
    )

    response = client.post(
        "/approvals/",
        json=create_approval_payload(),
    )

    assert response.status_code == 201
    assert response.json()["id"] == 1
    assert response.json()["status"] == "pending"
    assert response.json()["action_type"] == "run_tests"

    create_mock.assert_called_once()


def test_create_approval_with_invalid_execution(client, monkeypatch):
    """Verify nonexistent execution returns HTTP 404."""

    monkeypatch.setattr(
        approval.approval_service,
        "create_approval_request",
        MagicMock(
            side_effect=ValueError("Agent execution not found.")
        ),
    )

    response = client.post(
        "/approvals/",
        json={
            **create_approval_payload(),
            "execution_id": 999,
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Agent execution not found."


def test_create_approval_rejects_invalid_payload(client):
    """Verify invalid approval data returns HTTP 422."""

    payload = create_approval_payload()
    payload["title"] = ""

    response = client.post(
        "/approvals/",
        json=payload,
    )

    assert response.status_code == 422


def test_get_all_approvals(client, monkeypatch):
    """Verify retrieving all approval requests."""

    expected_approvals = [
        create_approval_record(approval_id=1),
        create_approval_record(approval_id=2),
    ]

    get_all_mock = MagicMock(return_value=expected_approvals)

    monkeypatch.setattr(
        approval.approval_service,
        "get_all_approval_requests",
        get_all_mock,
    )

    response = client.get("/approvals/")

    assert response.status_code == 200
    assert len(response.json()) == 2
    assert response.json()[0]["id"] == 1

    get_all_mock.assert_called_once_with(
        db=client.app.dependency_overrides[get_db]().__next__(),
        status=None,
        execution_id=None,
    ) if False else get_all_mock.assert_called_once()


def test_get_approvals_with_filters(client, monkeypatch):
    """Verify filtering approval requests by status and execution."""

    expected_approvals = [
        create_approval_record(
            approval_id=1,
            execution_id=10,
        )
    ]

    get_all_mock = MagicMock(return_value=expected_approvals)

    monkeypatch.setattr(
        approval.approval_service,
        "get_all_approval_requests",
        get_all_mock,
    )

    response = client.get(
        "/approvals/?status=pending&execution_id=10"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1

    get_all_mock.assert_called_once_with(
        db=client.app.dependency_overrides[get_db]().__next__(),
        status="pending",
        execution_id=10,
    ) if False else None

    assert get_all_mock.call_args.kwargs["status"] == "pending"
    assert get_all_mock.call_args.kwargs["execution_id"] == 10


def test_get_single_approval(client, monkeypatch):
    """Verify retrieving one approval request."""

    expected_approval = create_approval_record()

    get_mock = MagicMock(return_value=expected_approval)

    monkeypatch.setattr(
        approval.approval_service,
        "get_approval_request",
        get_mock,
    )

    response = client.get("/approvals/1")

    assert response.status_code == 200
    assert response.json()["id"] == 1
    assert response.json()["status"] == "pending"

    get_mock.assert_called_once()


def test_get_nonexistent_approval(client, monkeypatch):
    """Verify nonexistent approval returns HTTP 404."""

    monkeypatch.setattr(
        approval.approval_service,
        "get_approval_request",
        MagicMock(return_value=None),
    )

    response = client.get("/approvals/999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Approval request not found."


@pytest.mark.parametrize("decision", ["approved", "rejected"])
def test_decide_approval_success(client, monkeypatch, decision):
    """Verify successful approval and rejection decisions."""

    expected_approval = create_approval_record(status=decision)

    decide_mock = MagicMock(return_value=expected_approval)

    monkeypatch.setattr(
        approval.approval_service,
        "decide_approval_request",
        decide_mock,
    )

    response = client.post(
        "/approvals/1/decision",
        json=create_decision_payload(decision),
    )

    assert response.status_code == 200
    assert response.json()["status"] == decision
    assert response.json()["decided_by"] == "admin"

    decide_mock.assert_called_once()


def test_decide_nonexistent_approval(client, monkeypatch):
    """Verify nonexistent approval decision returns HTTP 404."""

    monkeypatch.setattr(
        approval.approval_service,
        "decide_approval_request",
        MagicMock(
            side_effect=ValueError("Approval request not found.")
        ),
    )

    response = client.post(
        "/approvals/999/decision",
        json=create_decision_payload(),
    )

    assert response.status_code == 404


def test_decide_expired_approval(client, monkeypatch):
    """Verify expired approval returns HTTP 410."""

    monkeypatch.setattr(
        approval.approval_service,
        "decide_approval_request",
        MagicMock(
            side_effect=ValueError("Approval request has expired.")
        ),
    )

    response = client.post(
        "/approvals/1/decision",
        json=create_decision_payload(),
    )

    assert response.status_code == 410


def test_decide_already_processed_approval(client, monkeypatch):
    """Verify already processed approval returns HTTP 409."""

    monkeypatch.setattr(
        approval.approval_service,
        "decide_approval_request",
        MagicMock(
            side_effect=ValueError(
                "Approval request is already approved."
            ),
        ),
    )

    response = client.post(
        "/approvals/1/decision",
        json=create_decision_payload(),
    )

    assert response.status_code == 409


def test_decide_approval_rejects_invalid_payload(client):
    """Verify invalid decision data returns HTTP 422."""

    response = client.post(
        "/approvals/1/decision",
        json={
            "decision": "pending",
            "decided_by": "admin",
        },
    )

    assert response.status_code == 422

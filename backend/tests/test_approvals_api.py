
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from app.api.routes import approval
from app.api.routes.auth import get_current_user
from app.database.session import get_db
from app.main import app
from fastapi.testclient import TestClient


@pytest.fixture
def db():
    """Provide a mocked database session."""
    return MagicMock()


@pytest.fixture
def admin_user():
    """Provide an authenticated superuser."""
    return SimpleNamespace(
        id=1,
        username="admin",
        is_active=True,
        is_superuser=True,
        roles=[],
    )


@pytest.fixture
def client(db, admin_user):
    """Provide a test client with mocked DB and admin authentication."""

    def override_get_db():
        yield db

    def override_get_current_user():
        return admin_user

    original_overrides = app.dependency_overrides.copy()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = (
        override_get_current_user
    )

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)


def authenticate_as(user):
    """Override authentication with a selected test user."""
    app.dependency_overrides[get_current_user] = lambda: user


def create_normal_user():
    """Create an authenticated user without approval permissions."""
    return SimpleNamespace(
        id=2,
        username="normal_user",
        is_active=True,
        is_superuser=False,
        roles=[],
    )


def create_approval_record(
    approval_id=1,
    status="pending",
    execution_id=None,
    requested_by="testing_agent",
):
    """Create a mock standalone approval record."""

    now = datetime.now(UTC)

    return SimpleNamespace(
        id=approval_id,
        execution_id=execution_id,
        requested_by=requested_by,
        action_type="run_tests",
        title="Run project tests",
        description="Request permission to execute pytest.",
        action_payload={"command": "pytest -v"},
        status=status,
        decided_by=(
            "admin" if status in ("approved", "rejected") else None
        ),
        decision_comment=(
            "Reviewed and decided."
            if status in ("approved", "rejected")
            else None
        ),
        expires_at=None,
        decided_at=(
            now if status in ("approved", "rejected", "expired") else None
        ),
        created_at=now,
        updated_at=now,
    )


def create_linked_approval_record(
    approval_id=25,
    status="pending",
    execution_id=1,
):
    """Create an approval linked to an agent execution."""

    now = datetime.now(UTC)

    return SimpleNamespace(
        id=approval_id,
        execution_id=execution_id,
        requested_by="admin",
        action_type="run_tests",
        title="Approve test execution",
        description="Permission to execute backend tests.",
        action_payload={"test_path": "."},
        status=status,
        decided_by=(
            "admin" if status in ("approved", "rejected") else None
        ),
        decision_comment=(
            "Reviewed and decided."
            if status in ("approved", "rejected")
            else None
        ),
        expires_at=None,
        decided_at=(
            now if status in ("approved", "rejected", "expired") else None
        ),
        created_at=now,
        updated_at=now,
    )


def create_execution_record():
    """Create a mock agent execution."""

    now = datetime.now(UTC)

    return SimpleNamespace(
        id=1,
        conversation_id=10,
        agent_name="testing",
        task="Run backend tests",
        status="awaiting_approval",
        output_data=None,
        error_message=None,
        started_at=now,
        completed_at=None,
        created_at=now,
    )


def create_pending_graph_snapshot():
    """Create a graph checkpoint waiting for test approval."""

    return SimpleNamespace(
        next=("request_test_approval",),
        interrupts=[
            SimpleNamespace(
                value={
                    "action_type": "run_tests",
                    "test_path": ".",
                }
            )
        ],
        values={
            "agent_type": "testing",
            "run_tests": True,
            "test_path": ".",
        },
    )


def create_approval_payload():
    """Create a valid standalone approval request payload."""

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


def mock_linked_approval_owner(db, owner_id):
    """Configure the mocked conversation ownership lookup."""

    db.query.return_value.join.return_value.filter.return_value.scalar.return_value = (
        str(owner_id)
    )


# ---------------------------------------------------------------------
# Standalone approval API tests
# ---------------------------------------------------------------------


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


def test_create_approval_with_invalid_execution(
    client,
    db,
):
    """Verify nonexistent execution returns HTTP 404."""

    db.query.return_value.filter.return_value.first.return_value = None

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
    """Verify an admin can retrieve all approval requests."""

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

    get_all_mock.assert_called_once()

    assert get_all_mock.call_args.kwargs["status"] is None
    assert get_all_mock.call_args.kwargs["execution_id"] is None


def test_get_approvals_with_filters(client, monkeypatch):
    """Verify filtering approvals by status and execution."""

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
    """Verify standalone approval and rejection decisions."""

    expected_approval = create_approval_record(status=decision)

    monkeypatch.setattr(
        approval.approval_service,
        "get_approval_request",
        MagicMock(return_value=create_approval_record()),
    )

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
        "get_approval_request",
        MagicMock(return_value=None),
    )

    response = client.post(
        "/approvals/999/decision",
        json=create_decision_payload(),
    )

    assert response.status_code == 404


def test_decide_expired_approval(client, monkeypatch):
    """Verify expired standalone approval returns HTTP 410."""

    existing_approval = create_approval_record()

    monkeypatch.setattr(
        approval.approval_service,
        "get_approval_request",
        MagicMock(return_value=existing_approval),
    )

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

    existing_approval = create_approval_record(status="approved")

    monkeypatch.setattr(
        approval.approval_service,
        "get_approval_request",
        MagicMock(return_value=existing_approval),
    )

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


# ---------------------------------------------------------------------
# Linked approval and LangGraph integration API tests
# ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("decision", "final_status"),
    [
        ("approved", "completed"),
        ("rejected", "rejected"),
    ],
)
def test_decide_linked_approval_resumes_workflow(
    client,
    monkeypatch,
    decision,
    final_status,
):
    """Verify linked approval decisions resume the paused workflow."""

    decided_approval = create_linked_approval_record(status=decision)
    execution = create_execution_record()

    assistant_response = (
        "Tests completed."
        if decision == "approved"
        else "Test execution rejected."
    )

    graph = SimpleNamespace(
        aget_state=AsyncMock(
            side_effect=[
                create_pending_graph_snapshot(),
                create_pending_graph_snapshot(),
            ]
        ),
        ainvoke=AsyncMock(
            return_value={
                "status": final_status,
                "result": assistant_response,
                "error": None,
                "test_execution_result": (
                    {"status": "passed"}
                    if decision == "approved"
                    else None
                ),
            }
        ),
    )

    monkeypatch.setattr(
        app.state,
        "agent_graph",
        graph,
        raising=False,
    )

    get_approval_mock = MagicMock(
        side_effect=[
            create_linked_approval_record(),
            decided_approval,
            decided_approval,
        ]
    )

    monkeypatch.setattr(
        approval.approval_service,
        "get_approval_request",
        get_approval_mock,
    )

    decide_mock = MagicMock(return_value=decided_approval)

    monkeypatch.setattr(
        approval.approval_service,
        "decide_approval_request",
        decide_mock,
    )

    monkeypatch.setattr(
        approval.agent_execution_service,
        "get_agent_execution",
        MagicMock(return_value=execution),
    )

    update_mock = MagicMock(return_value=execution)

    monkeypatch.setattr(
        approval.agent_execution_service,
        "update_agent_execution",
        update_mock,
    )

    monkeypatch.setattr(
        approval.conversation_memory_service,
        "get_conversation_history",
        MagicMock(return_value=[]),
    )

    save_message_mock = MagicMock()

    monkeypatch.setattr(
        approval.conversation_memory_service,
        "save_conversation_message",
        save_message_mock,
    )

    response = client.post(
        "/approvals/25/decision",
        json=create_decision_payload(decision),
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == decision

    decide_mock.assert_called_once()
    graph.aget_state.assert_awaited()
    assert graph.aget_state.await_count == 2
    graph.ainvoke.assert_awaited_once()

    resume_command = graph.ainvoke.await_args.args[0]

    assert resume_command.resume == {
        "approval_id": 25,
        "status": decision,
    }

    update_mock.assert_called_once()

    update_data = update_mock.call_args.args[2]
    assert update_data.status == final_status

    save_message_mock.assert_called_once()
    assert (
        save_message_mock.call_args.kwargs["content"]
        == assistant_response
    )


def test_linked_approval_rejects_invalid_checkpoint(
    client,
    monkeypatch,
):
    """Verify an unrelated checkpoint cannot be approved."""

    pending_approval = create_linked_approval_record()

    graph = SimpleNamespace(
        aget_state=AsyncMock(
            return_value=SimpleNamespace(
                next=(),
                interrupts=[],
                values={},
            )
        ),
        ainvoke=AsyncMock(),
    )

    monkeypatch.setattr(
        app.state,
        "agent_graph",
        graph,
        raising=False,
    )

    monkeypatch.setattr(
        approval.approval_service,
        "get_approval_request",
        MagicMock(return_value=pending_approval),
    )

    decide_mock = MagicMock()

    monkeypatch.setattr(
        approval.approval_service,
        "decide_approval_request",
        decide_mock,
    )

    response = client.post(
        "/approvals/25/decision",
        json=create_decision_payload("approved"),
    )

    assert response.status_code == 409
    decide_mock.assert_not_called()
    graph.ainvoke.assert_not_awaited()


def test_linked_approval_returns_503_when_resume_fails(
    client,
    monkeypatch,
):
    """Verify a saved decision can be retried after resume failure."""

    decided_approval = create_linked_approval_record(status="approved")

    graph = SimpleNamespace(
        aget_state=AsyncMock(
            side_effect=[
                create_pending_graph_snapshot(),
                create_pending_graph_snapshot(),
            ]
        ),
        ainvoke=AsyncMock(
            side_effect=RuntimeError("Temporary graph failure.")
        ),
    )

    monkeypatch.setattr(
        app.state,
        "agent_graph",
        graph,
        raising=False,
    )

    monkeypatch.setattr(
        approval.approval_service,
        "get_approval_request",
        MagicMock(
            side_effect=[
                create_linked_approval_record(),
                decided_approval,
                decided_approval,
            ]
        ),
    )

    monkeypatch.setattr(
        approval.approval_service,
        "decide_approval_request",
        MagicMock(return_value=decided_approval),
    )

    monkeypatch.setattr(
        approval.agent_execution_service,
        "get_agent_execution",
        MagicMock(return_value=create_execution_record()),
    )

    response = client.post(
        "/approvals/25/decision",
        json=create_decision_payload("approved"),
    )

    assert response.status_code == 503
    assert response.json()["detail"]["approval_id"] == 25
    assert "Retry" in response.json()["detail"]["message"]

    graph.ainvoke.assert_awaited_once()


def test_retry_completed_linked_approval(
    client,
    monkeypatch,
):
    """Verify retry recovers a completed checkpoint without reinvoking."""

    approved = create_linked_approval_record(status="approved")
    execution = create_execution_record()

    completed_snapshot = SimpleNamespace(
        next=(),
        interrupts=[],
        values={
            "approval_id": 25,
            "approval_status": "approved",
            "status": "completed",
            "test_execution_result": {"status": "passed"},
            "result": "Tests completed.",
            "error": None,
        },
    )

    graph = SimpleNamespace(
        aget_state=AsyncMock(return_value=completed_snapshot),
        ainvoke=AsyncMock(),
    )

    monkeypatch.setattr(
        app.state,
        "agent_graph",
        graph,
        raising=False,
    )

    monkeypatch.setattr(
        approval.approval_service,
        "get_approval_request",
        MagicMock(return_value=approved),
    )

    monkeypatch.setattr(
        approval.agent_execution_service,
        "get_agent_execution",
        MagicMock(return_value=execution),
    )

    update_mock = MagicMock(return_value=execution)

    monkeypatch.setattr(
        approval.agent_execution_service,
        "update_agent_execution",
        update_mock,
    )

    monkeypatch.setattr(
        approval.conversation_memory_service,
        "get_conversation_history",
        MagicMock(
            return_value=[
                {
                    "role": "assistant",
                    "content": "Tests completed.",
                }
            ]
        ),
    )

    save_mock = MagicMock()

    monkeypatch.setattr(
        approval.conversation_memory_service,
        "save_conversation_message",
        save_mock,
    )

    response = client.post("/approvals/25/resume")

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "approved"

    graph.aget_state.assert_awaited_once()
    graph.ainvoke.assert_not_awaited()
    update_mock.assert_called_once()
    save_mock.assert_not_called()


def test_retry_standalone_approval_returns_conflict(
    client,
    monkeypatch,
):
    """Verify standalone approvals cannot resume an agent workflow."""

    standalone_approval = create_approval_record(status="approved")

    monkeypatch.setattr(
        approval.approval_service,
        "get_approval_request",
        MagicMock(return_value=standalone_approval),
    )

    response = client.post("/approvals/1/resume")

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Standalone approvals have no agent workflow."
    )


def test_retry_pending_approval_returns_conflict(
    client,
    monkeypatch,
):
    """Verify a pending approval cannot be resumed."""

    pending_approval = create_linked_approval_record()

    monkeypatch.setattr(
        approval.approval_service,
        "get_approval_request",
        MagicMock(return_value=pending_approval),
    )

    response = client.post("/approvals/25/resume")

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Approval must be decided before resumption."
    )


def test_retry_nonexistent_approval_returns_not_found(
    client,
    monkeypatch,
):
    """Verify retrying a nonexistent approval returns HTTP 404."""

    monkeypatch.setattr(
        approval.approval_service,
        "get_approval_request",
        MagicMock(return_value=None),
    )

    response = client.post("/approvals/999/resume")

    assert response.status_code == 404
    assert response.json()["detail"] == "Approval request not found."


# ---------------------------------------------------------------------
# Authentication and RBAC tests
# ---------------------------------------------------------------------


def test_approval_api_requires_authentication(client):
    """Verify approval endpoints reject unauthenticated users."""

    app.dependency_overrides.pop(get_current_user, None)

    response = client.get("/approvals/")

    assert response.status_code in (401, 403)


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("post", "/approvals/", create_approval_payload()),
        (
            "post",
            "/approvals/1/decision",
            create_decision_payload(),
        ),
        ("post", "/approvals/1/resume", None),
    ],
)
def test_user_without_approve_permission_cannot_modify_approvals(
    client,
    method,
    path,
    payload,
):
    """Verify ordinary users cannot create, decide, or resume approvals."""

    authenticate_as(create_normal_user())

    if payload is None:
        response = getattr(client, method)(path)
    else:
        response = getattr(client, method)(path, json=payload)

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "You do not have permission to perform this action."
    )


def test_user_cannot_view_another_users_standalone_approval(
    client,
    monkeypatch,
):
    """Verify users cannot view another user's standalone approval."""

    authenticate_as(create_normal_user())

    other_user_approval = create_approval_record(
        requested_by="another_user",
    )

    monkeypatch.setattr(
        approval.approval_service,
        "get_approval_request",
        MagicMock(return_value=other_user_approval),
    )

    response = client.get("/approvals/1")

    assert response.status_code == 403


def test_user_can_view_own_standalone_approval(
    client,
    monkeypatch,
):
    """Verify users can view their own standalone approval."""

    authenticate_as(create_normal_user())

    own_approval = create_approval_record(
        requested_by="normal_user",
    )

    monkeypatch.setattr(
        approval.approval_service,
        "get_approval_request",
        MagicMock(return_value=own_approval),
    )

    response = client.get("/approvals/1")

    assert response.status_code == 200
    assert response.json()["requested_by"] == "normal_user"


def test_user_cannot_view_another_users_linked_approval(
    client,
    db,
    monkeypatch,
):
    """Verify linked approval ownership is checked through conversation."""

    authenticate_as(create_normal_user())

    linked_approval = create_linked_approval_record()

    monkeypatch.setattr(
        approval.approval_service,
        "get_approval_request",
        MagicMock(return_value=linked_approval),
    )

    mock_linked_approval_owner(db, owner_id=1)

    response = client.get("/approvals/25")

    assert response.status_code == 403


def test_user_can_view_own_linked_approval(
    client,
    db,
    monkeypatch,
):
    """Verify a user can view an approval linked to their conversation."""

    authenticate_as(create_normal_user())

    linked_approval = create_linked_approval_record()

    monkeypatch.setattr(
        approval.approval_service,
        "get_approval_request",
        MagicMock(return_value=linked_approval),
    )

    mock_linked_approval_owner(db, owner_id=2)

    response = client.get("/approvals/25")

    assert response.status_code == 200
    assert response.json()["id"] == 25


def test_user_cannot_list_another_users_approvals(
    client,
    db,
    monkeypatch,
):
    """Verify normal users only receive their own approvals."""

    authenticate_as(create_normal_user())

    own_approval = create_approval_record(
        approval_id=1,
        requested_by="normal_user",
    )

    other_approval = create_approval_record(
        approval_id=2,
        requested_by="another_user",
    )

    linked_approval = create_linked_approval_record(
        approval_id=25,
    )

    monkeypatch.setattr(
        approval.approval_service,
        "get_all_approval_requests",
        MagicMock(
            return_value=[
                own_approval,
                other_approval,
                linked_approval,
            ]
        ),
    )

    db.query.return_value.join.return_value.filter.return_value.scalar.return_value = "2"

    response = client.get("/approvals/")

    assert response.status_code == 200

    returned_ids = [item["id"] for item in response.json()]

    assert returned_ids == [1, 25]


def test_create_approval_uses_authenticated_username(
    client,
    monkeypatch,
):
    """Verify client cannot spoof the requested_by identity."""

    create_mock = MagicMock(
        return_value=create_approval_record(
            requested_by="admin",
        )
    )

    monkeypatch.setattr(
        approval.approval_service,
        "create_approval_request",
        create_mock,
    )

    payload = create_approval_payload()
    payload["requested_by"] = "fake_admin"

    response = client.post(
        "/approvals/",
        json=payload,
    )

    assert response.status_code == 201

    actual_request = create_mock.call_args.args[1]

    assert actual_request.requested_by == "admin"
    assert actual_request.requested_by != "fake_admin"


@pytest.mark.parametrize("decision", ["approved", "rejected"])
def test_decision_uses_authenticated_username(
    client,
    monkeypatch,
    decision,
):
    """Verify client cannot spoof the decided_by identity."""

    expected_approval = create_approval_record(status=decision)

    monkeypatch.setattr(
        approval.approval_service,
        "get_approval_request",
        MagicMock(return_value=create_approval_record()),
    )

    decide_mock = MagicMock(return_value=expected_approval)

    monkeypatch.setattr(
        approval.approval_service,
        "decide_approval_request",
        decide_mock,
    )

    payload = create_decision_payload(decision)
    payload["decided_by"] = "fake_admin"

    response = client.post(
        "/approvals/1/decision",
        json=payload,
    )

    assert response.status_code == 200

    actual_decision = decide_mock.call_args.args[2]

    assert actual_decision.decided_by == "admin"
    assert actual_decision.decided_by != "fake_admin"

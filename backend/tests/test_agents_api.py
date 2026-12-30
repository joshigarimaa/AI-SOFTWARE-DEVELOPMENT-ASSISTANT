
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from app.api.routes import agents, auth
from app.database.session import get_db
from app.main import app
from fastapi.testclient import TestClient


@pytest.fixture
def db():
    """Provide a mocked database session."""
    return MagicMock()


@pytest.fixture
def authorized_user():
    """Provide a user with permission to execute agents."""
    permission = SimpleNamespace(name="execute_agents")
    role = SimpleNamespace(permissions=[permission])

    return SimpleNamespace(
        id=1,
        username="authorized_user",
        is_active=True,
        is_superuser=False,
        roles=[role],
    )


@pytest.fixture
def client(db, authorized_user):
    """Provide a test client with mocked database and authentication."""

    def override_get_db():
        yield db

    original_overrides = app.dependency_overrides.copy()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[auth.get_current_user] = (
        lambda: authorized_user
    )

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)


@pytest.fixture
def memory_mocks(monkeypatch):
    """Mock conversation-memory service operations."""

    conversation = SimpleNamespace(
        id=10,
        is_active=True,
        user_id="1",
    )

    create_mock = MagicMock(return_value=conversation)
    get_active_mock = MagicMock(return_value=conversation)
    history_mock = MagicMock(return_value=[])
    save_mock = MagicMock()

    monkeypatch.setattr(
        agents.conversation_memory_service,
        "create_new_conversation",
        create_mock,
    )
    monkeypatch.setattr(
        agents.conversation_memory_service,
        "get_active_conversation",
        get_active_mock,
    )
    monkeypatch.setattr(
        agents.conversation_memory_service,
        "get_conversation_history",
        history_mock,
    )
    monkeypatch.setattr(
        agents.conversation_memory_service,
        "save_conversation_message",
        save_mock,
    )

    return {
        "conversation": conversation,
        "create": create_mock,
        "get_active": get_active_mock,
        "history": history_mock,
        "save": save_mock,
    }


def create_execution_record(
    status="running",
    output_data=None,
    error_message=None,
    conversation_id=10,
    agent_name="project_manager",
    task="Create a project plan",
):
    """Create a mock execution record matching the response schema."""

    return SimpleNamespace(
        id=1,
        conversation_id=conversation_id,
        agent_name=agent_name,
        task=task,
        status=status,
        input_data=None,
        output_data=output_data,
        error_message=error_message,
        started_at=datetime.now(UTC),
        completed_at=None,
        created_at=datetime.now(UTC),
    )


def mock_execution_services(monkeypatch, status="completed"):
    """Mock agent execution history operations."""

    create_mock = MagicMock(
        return_value=create_execution_record()
    )

    update_mock = MagicMock(
        return_value=create_execution_record(
            status=status,
            output_data=(
                "Project plan generated"
                if status == "completed"
                else None
            ),
            error_message=(
                "Agent execution failed"
                if status == "failed"
                else None
            ),
        )
    )

    monkeypatch.setattr(
        agents.agent_execution_service,
        "create_agent_execution",
        create_mock,
    )
    monkeypatch.setattr(
        agents.agent_execution_service,
        "update_agent_execution",
        update_mock,
    )

    return create_mock, update_mock


def test_execute_agent_success(
    client,
    monkeypatch,
    memory_mocks,
):
    """Verify successful execution and conversation persistence."""

    create_mock, update_mock = mock_execution_services(
        monkeypatch
    )

    graph_mock = AsyncMock(
        return_value={
            "status": "completed",
            "result": "Project plan generated",
            "error": None,
        }
    )

    monkeypatch.setattr(
        agents.agent_graph,
        "ainvoke",
        graph_mock,
    )

    response = client.post(
        "/agents/execute",
        json={
            "agent_type": "project_manager",
            "task": "Create a project plan",
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "completed"
    assert response.json()["output_data"] == "Project plan generated"
    assert response.json()["conversation_id"] == 10

    memory_mocks["create"].assert_called_once()

    create_kwargs = memory_mocks["create"].call_args.kwargs
    assert create_kwargs["user_id"] == "1"

    memory_mocks["history"].assert_called_once()
    assert memory_mocks["save"].call_count == 2

    saved_messages = memory_mocks["save"].call_args_list

    assert saved_messages[0].kwargs == {
        "role": "user",
        "content": "Create a project plan",
    }

    assert saved_messages[1].kwargs == {
        "role": "assistant",
        "content": "Project plan generated",
    }

    create_mock.assert_called_once()
    graph_mock.assert_awaited_once()
    update_mock.assert_called_once()


def test_execute_agent_uses_existing_conversation(
    client,
    monkeypatch,
    memory_mocks,
):
    """Verify previous messages are passed to LangGraph."""

    history = [
        {
            "role": "user",
            "content": "Explain the project architecture.",
        },
        {
            "role": "assistant",
            "content": "The project uses FastAPI and LangGraph.",
        },
    ]

    memory_mocks["history"].return_value = history

    create_mock, _ = mock_execution_services(monkeypatch)

    graph_mock = AsyncMock(
        return_value={
            "status": "completed",
            "result": "Here is the detailed explanation.",
            "error": None,
        }
    )

    monkeypatch.setattr(
        agents.agent_graph,
        "ainvoke",
        graph_mock,
    )

    response = client.post(
        "/agents/execute",
        json={
            "agent_type": "project_manager",
            "task": "Explain the architecture in more detail.",
            "conversation_id": 10,
        },
    )

    assert response.status_code == 200, response.text

    memory_mocks["get_active"].assert_called_once()
    memory_mocks["create"].assert_not_called()

    graph_state = graph_mock.await_args.args[0]

    assert graph_state["conversation_history"] == history
    assert graph_state["task"] == (
        "Explain the architecture in more detail."
    )

    create_data = create_mock.call_args.args[1]
    assert create_data.conversation_id == 10


def test_execute_agent_handles_graph_failure(
    client,
    monkeypatch,
    memory_mocks,
):
    """Verify failed execution is saved without an assistant message."""

    create_mock, update_mock = mock_execution_services(
        monkeypatch,
        status="failed",
    )

    graph_mock = AsyncMock(
        return_value={
            "status": "failed",
            "result": None,
            "error": "Agent execution failed",
        }
    )

    monkeypatch.setattr(
        agents.agent_graph,
        "ainvoke",
        graph_mock,
    )

    response = client.post(
        "/agents/execute",
        json={
            "agent_type": "project_manager",
            "task": "Create a project plan",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "failed"
    assert response.json()["error_message"] == (
        "Agent execution failed"
    )

    create_mock.assert_called_once()
    graph_mock.assert_awaited_once()
    update_mock.assert_called_once()

    assert memory_mocks["save"].call_count == 1


def test_execute_agent_handles_unexpected_exception(
    client,
    db,
    monkeypatch,
    memory_mocks,
):
    """Verify unexpected exceptions update execution history."""

    _, update_mock = mock_execution_services(
        monkeypatch,
        status="failed",
    )

    graph_mock = AsyncMock(
        side_effect=RuntimeError("Unexpected execution error")
    )

    monkeypatch.setattr(
        agents.agent_graph,
        "ainvoke",
        graph_mock,
    )

    response = client.post(
        "/agents/execute",
        json={
            "agent_type": "project_manager",
            "task": "Create a project plan",
        },
    )

    assert response.status_code == 500
    assert response.json()["detail"]["execution_id"] == 1

    db.rollback.assert_called_once()
    update_mock.assert_called_once()

    assert memory_mocks["save"].call_count == 1


def test_execute_agent_rejects_missing_conversation(
    client,
    memory_mocks,
):
    """Verify a nonexistent conversation returns HTTP 404."""

    memory_mocks["get_active"].side_effect = ValueError(
        "Conversation with ID 99 not found."
    )

    response = client.post(
        "/agents/execute",
        json={
            "agent_type": "project_manager",
            "task": "Continue the conversation",
            "conversation_id": 99,
        },
    )

    assert response.status_code == 404
    memory_mocks["history"].assert_not_called()
    memory_mocks["save"].assert_not_called()


def test_execute_agent_rejects_inactive_conversation(
    client,
    memory_mocks,
):
    """Verify an inactive conversation returns HTTP 409."""

    memory_mocks["get_active"].side_effect = ValueError(
        "Conversation with ID 10 is inactive."
    )

    response = client.post(
        "/agents/execute",
        json={
            "agent_type": "project_manager",
            "task": "Continue the conversation",
            "conversation_id": 10,
        },
    )

    assert response.status_code == 409
    memory_mocks["history"].assert_not_called()
    memory_mocks["save"].assert_not_called()


@pytest.mark.parametrize(
    "payload",
    [
        {
            "agent_type": "unknown_agent",
            "task": "Perform a task",
        },
        {
            "agent_type": "project_manager",
            "task": "   ",
        },
        {
            "agent_type": "project_manager",
        },
    ],
)
def test_execute_agent_rejects_invalid_requests(client, payload):
    """Verify invalid requests are rejected by Pydantic validation."""

    response = client.post(
        "/agents/execute",
        json=payload,
    )

    assert response.status_code == 422


def test_execute_agent_waits_for_test_approval(
    client,
    db,
    monkeypatch,
    memory_mocks,
):
    """Verify test execution pauses and creates a linked approval."""

    execution = create_execution_record(
        agent_name="testing",
        task="Run backend tests",
    )

    create_execution_mock = MagicMock(
        return_value=execution
    )

    update_execution_mock = MagicMock(
        return_value=create_execution_record(
            status="awaiting_approval",
            agent_name="testing",
            task="Run backend tests",
            output_data=(
                "Agent analysis is complete. Test execution is waiting "
                "for human approval. Approval ID: 25."
            ),
        )
    )

    create_approval_mock = MagicMock(
        return_value=SimpleNamespace(id=25)
    )

    monkeypatch.setattr(
        agents.agent_execution_service,
        "create_agent_execution",
        create_execution_mock,
    )

    monkeypatch.setattr(
        agents.agent_execution_service,
        "update_agent_execution",
        update_execution_mock,
    )

    monkeypatch.setattr(
        agents.approval_service,
        "create_approval_request",
        create_approval_mock,
    )

    graph_mock = AsyncMock(
        return_value={
            "__interrupt__": [
                SimpleNamespace(
                    value={
                        "action_type": "run_tests",
                        "test_path": ".",
                    }
                )
            ]
        }
    )

    monkeypatch.setattr(
        agents.agent_graph,
        "ainvoke",
        graph_mock,
    )

    response = client.post(
        "/agents/execute",
        json={
            "agent_type": "testing",
            "task": "Run backend tests",
            "run_tests": True,
            "test_path": ".",
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "awaiting_approval"
    assert response.json()["approval_id"] == 25

    create_execution_mock.assert_called_once()
    create_approval_mock.assert_called_once()
    graph_mock.assert_awaited_once()

    approval_data = create_approval_mock.call_args.args[1]

    assert approval_data.execution_id == execution.id
    assert approval_data.action_type == "run_tests"
    assert approval_data.action_payload == {
        "test_path": "."
    }
    assert approval_data.requested_by == "authorized_user"

    update_execution_mock.assert_called_once()

    update_data = update_execution_mock.call_args.args[2]

    assert update_data.status == "awaiting_approval"
    assert update_data.completed_at is None
    assert update_data.error_message is None

    assert memory_mocks["save"].call_count == 1
    db.rollback.assert_not_called()


def test_execute_agent_rejects_invalid_interrupt_proposal():
    """Verify unsupported interrupt actions are rejected."""

    result = {
        "__interrupt__": [
            SimpleNamespace(
                value={
                    "action_type": "delete_files",
                    "test_path": ".",
                }
            )
        ]
    }

    with pytest.raises(
        ValueError,
        match="Unsupported approval action",
    ):
        agents.get_interrupt_proposal(result)


def test_execute_agent_rejects_unsafe_test_path():
    """Verify unsafe test paths cannot become approval requests."""

    result = {
        "__interrupt__": [
            SimpleNamespace(
                value={
                    "action_type": "run_tests",
                    "test_path": "../outside",
                }
            )
        ]
    }

    with pytest.raises(ValueError):
        agents.get_interrupt_proposal(result)


def test_execute_agent_requires_authentication():
    """Verify unauthenticated users cannot execute agents."""

    response = TestClient(app).post(
        "/agents/execute",
        json={
            "agent_type": "project_manager",
            "task": "Create a project plan",
        },
    )

    assert response.status_code == 401


def test_execute_agent_denies_user_without_permission(
    client,
    authorized_user,
):
    """Verify authenticated users without permission receive 403."""

    original_roles = authorized_user.roles
    authorized_user.roles = []

    try:
        response = client.post(
            "/agents/execute",
            json={
                "agent_type": "project_manager",
                "task": "Create a project plan",
            },
        )
    finally:
        authorized_user.roles = original_roles

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "You do not have permission to perform this action."
    )


def test_execute_agent_allows_user_with_permission(client):
    """Verify users with execute_agents permission can execute agents."""

    response = client.post(
        "/agents/execute",
        json={
            "agent_type": "project_manager",
            "task": "Create a project plan",
        },
    )

    assert response.status_code != 403


def test_execute_agent_rejects_another_users_conversation(
    client,
    memory_mocks,
    monkeypatch,
):
    """Verify users cannot access another user's conversation."""

    memory_mocks["conversation"].user_id = "2"

    graph_mock = AsyncMock()

    monkeypatch.setattr(
        agents.agent_graph,
        "ainvoke",
        graph_mock,
    )

    response = client.post(
        "/agents/execute",
        json={
            "agent_type": "project_manager",
            "task": "Access another user's conversation",
            "conversation_id": 10,
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "You do not have permission to access this conversation."
    )

    memory_mocks["history"].assert_not_called()
    memory_mocks["save"].assert_not_called()
    graph_mock.assert_not_awaited()


def test_execute_agent_rejects_conversation_without_owner(
    client,
    memory_mocks,
    monkeypatch,
):
    """Verify conversations without an owner cannot be accessed."""

    memory_mocks["conversation"].user_id = None

    graph_mock = AsyncMock()

    monkeypatch.setattr(
        agents.agent_graph,
        "ainvoke",
        graph_mock,
    )

    response = client.post(
        "/agents/execute",
        json={
            "agent_type": "project_manager",
            "task": "Access an unowned conversation",
            "conversation_id": 10,
        },
    )

    assert response.status_code == 403

    memory_mocks["history"].assert_not_called()
    memory_mocks["save"].assert_not_called()
    graph_mock.assert_not_awaited()

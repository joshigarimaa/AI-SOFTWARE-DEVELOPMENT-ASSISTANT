
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from app.api.routes import agents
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


def create_execution_record(
    status="running",
    output_data=None,
    error_message=None,
):
    """Create a mock execution record matching the response schema."""
    return SimpleNamespace(
        id=1,
        conversation_id=None,
        agent_name="project_manager",
        task="Create a project plan",
        status=status,
        input_data=None,
        output_data=output_data,
        error_message=error_message,
        started_at=datetime.now(UTC),
        completed_at=None,
        created_at=datetime.now(UTC),
    )


def test_execute_agent_success(client, monkeypatch):
    """Verify successful agent execution and history persistence."""

    create_mock = MagicMock(
        return_value=create_execution_record()
    )

    update_mock = MagicMock(
        return_value=create_execution_record(
            status="completed",
            output_data="Project plan generated",
        )
    )

    graph_mock = AsyncMock(
        return_value={
            "status": "completed",
            "result": "Project plan generated",
            "error": None,
        }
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
    assert response.json()["status"] == "completed"
    assert response.json()["output_data"] == "Project plan generated"

    create_mock.assert_called_once()
    graph_mock.assert_awaited_once()
    update_mock.assert_called_once()


def test_execute_agent_handles_graph_failure(client, monkeypatch):
    """Verify that a failed graph execution is saved in history."""

    create_mock = MagicMock(
        return_value=create_execution_record()
    )

    update_mock = MagicMock(
        return_value=create_execution_record(
            status="failed",
            error_message="Agent execution failed",
        )
    )

    graph_mock = AsyncMock(
        return_value={
            "status": "failed",
            "result": None,
            "error": "Agent execution failed",
        }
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
    assert response.json()["error_message"] == "Agent execution failed"

    create_mock.assert_called_once()
    graph_mock.assert_awaited_once()
    update_mock.assert_called_once()


def test_execute_agent_handles_unexpected_exception(
    client,
    db,
    monkeypatch,
):
    """Verify unexpected exceptions update execution history."""

    create_mock = MagicMock(
        return_value=create_execution_record()
    )

    update_mock = MagicMock(
        return_value=create_execution_record(
            status="failed",
            error_message="Unexpected execution error",
        )
    )

    graph_mock = AsyncMock(
        side_effect=RuntimeError("Unexpected execution error")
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

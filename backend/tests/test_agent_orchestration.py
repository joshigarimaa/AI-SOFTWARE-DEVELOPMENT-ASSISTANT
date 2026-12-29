
from unittest.mock import AsyncMock

import pytest
from app.graph import workflow


@pytest.fixture
def anyio_backend():
    """Use asyncio as the async test backend."""
    return "asyncio"


AGENT_CASES = [
    (
        "code_analysis",
        "analyze_code",
        {"task": "Analyze this file", "file_path": "app/main.py"},
        (),
        {
            "file_path": "app/main.py",
            "conversation_history": [],
        },
    ),
    (
        "debugging",
        "debug_error",
        {"task": "Fix this error", "run_tests": False},
        (),
        {
            "error_message": "Fix this error",
            "run_tests": False,
            "test_path": ".",
            "conversation_history": [],
        },
    ),
    (
        "testing",
        "analyze_tests",
        {"task": "Analyze tests", "file_path": "app/main.py"},
        (),
        {
            "file_path": "app/main.py",
            "run_tests": False,
            "test_path": ".",
            "conversation_history": [],
        },
    ),
    (
        "code_review",
        "review_code",
        {"task": "Review the code"},
        (),
        {
            "review_type": "changes",
            "file_path": None,
            "conversation_history": [],
        },
    ),
    (
        "documentation",
        "generate_documentation",
        {"task": "Explain the project"},
        (),
        {
            "operation": "explain",
            "file_path": None,
            "conversation_history": [],
        },
    ),
    (
        "project_manager",
        "manage_project",
        {"task": "Create a project plan"},
        (),
        {
            "task": "Create a project plan",
            "operation": "plan",
            "conversation_history": [],
        },
    ),
]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("agent_type", "agent_function", "input_data", "args", "kwargs"),
    AGENT_CASES,
)
async def test_agent_graph_routes_to_correct_agent(
    monkeypatch,
    agent_type,
    agent_function,
    input_data,
    args,
    kwargs,
):
    """Verify that the graph routes tasks to the correct agent."""

    agent_functions = (
        "analyze_code",
        "debug_error",
        "analyze_tests",
        "review_code",
        "generate_documentation",
        "manage_project",
    )

    mocks = {}

    for function_name in agent_functions:
        mock = AsyncMock(return_value="Agent completed successfully")
        monkeypatch.setattr(workflow, function_name, mock)
        mocks[function_name] = mock

    state = {
        "task": input_data["task"],
        "agent_type": agent_type,
        **{
            key: value
            for key, value in input_data.items()
            if key != "task"
        },
    }

    result = await workflow.agent_graph.ainvoke(state)

    selected_mock = mocks[agent_function]
    selected_mock.assert_awaited_once_with(*args, **kwargs)

    for function_name, mock in mocks.items():
        if function_name != agent_function:
            mock.assert_not_awaited()

    assert result["status"] == "completed"
    assert result["result"] == "Agent completed successfully"
    assert result["error"] is None


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("agent_type", "agent_function", "input_data", "args", "kwargs"),
    AGENT_CASES,
)
async def test_agent_graph_handles_agent_failure(
    monkeypatch,
    agent_type,
    agent_function,
    input_data,
    args,
    kwargs,
):
    """Verify that agent failures are captured in the graph state."""

    mock = AsyncMock(side_effect=RuntimeError("Agent execution failed"))
    monkeypatch.setattr(workflow, agent_function, mock)

    state = {
        "task": input_data["task"],
        "agent_type": agent_type,
        **{
            key: value
            for key, value in input_data.items()
            if key != "task"
        },
    }

    result = await workflow.agent_graph.ainvoke(state)

    mock.assert_awaited_once_with(*args, **kwargs)

    assert result["status"] == "failed"
    assert result["result"] is None
    assert result["error"] == "Agent execution failed"


@pytest.mark.anyio
async def test_code_analysis_requires_file_path():
    """Verify that code analysis rejects a missing file path."""

    result = await workflow.agent_graph.ainvoke(
        {
            "task": "Analyze code",
            "agent_type": "code_analysis",
        }
    )

    assert result["status"] == "failed"
    assert result["result"] is None
    assert "file_path is required" in result["error"]


@pytest.mark.anyio
async def test_testing_agent_requires_file_path():
    """Verify that the testing agent rejects a missing file path."""

    result = await workflow.agent_graph.ainvoke(
        {
            "task": "Analyze tests",
            "agent_type": "testing",
        }
    )

    assert result["status"] == "failed"
    assert result["result"] is None
    assert "file_path is required" in result["error"]


from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from app.agents import debugging_agent


@pytest.fixture
def anyio_backend():
    """Use asyncio as the async test backend."""
    return "asyncio"


class MockMCPAdapter:
    """Mock MCP adapter for testing the debugging agent."""

    def __init__(self, tools):
        self.tools = tools

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return None

    async def list_tools(self):
        return self.tools


def create_mock_tools():
    """Create mock MCP tools, including the execution tool."""

    tool_names = [
        "search_code",
        "read_project_file",
        "search_project_files",
        "run_pytest",
    ]

    return [
        SimpleNamespace(name=name)
        for name in tool_names
    ]


@pytest.fixture
def mock_agent_setup(monkeypatch):
    """Prepare mocked MCP tools and debugging agent."""

    tools = create_mock_tools()

    mock_agent = SimpleNamespace(
        ainvoke=AsyncMock(
            return_value={
                "messages": [
                    SimpleNamespace(
                        content="Root cause: Missing import."
                    )
                ]
            }
        )
    )

    captured = {}

    def mock_create_agent(**kwargs):
        captured.update(kwargs)
        return mock_agent

    monkeypatch.setattr(
        debugging_agent,
        "MCPAdapter",
        lambda mcp: MockMCPAdapter(tools),
    )

    monkeypatch.setattr(
        debugging_agent,
        "create_agent",
        mock_create_agent,
    )

    return mock_agent, captured


def get_selected_tool_names(captured):
    """Return the names of tools provided to the agent."""

    return {
        tool.name for tool in captured["tools"]
    }


# -----------------------------------------
# SUCCESSFUL DEBUGGING TEST
# -----------------------------------------


@pytest.mark.anyio
async def test_debug_error_success(mock_agent_setup):
    mock_agent, captured = mock_agent_setup

    result = await debugging_agent.debug_error(
        "ModuleNotFoundError: No module named 'requests'"
    )

    assert result == "Root cause: Missing import."

    selected_tool_names = get_selected_tool_names(captured)

    assert "search_code" in selected_tool_names
    assert "read_project_file" in selected_tool_names
    assert "search_project_files" in selected_tool_names

    # Execution tools must never be available to the agent.
    assert "run_pytest" not in selected_tool_names

    mock_agent.ainvoke.assert_awaited_once()


# -----------------------------------------
# TEST EXECUTION REQUESTED
# -----------------------------------------


@pytest.mark.anyio
async def test_debug_error_with_tests_enabled(mock_agent_setup):
    mock_agent, captured = mock_agent_setup

    await debugging_agent.debug_error(
        error_message="AssertionError: Expected 200",
        run_tests=True,
        test_path="tests/test_example.py",
    )

    selected_tool_names = get_selected_tool_names(captured)

    # The agent must not receive test execution tools.
    assert "run_pytest" not in selected_tool_names

    assert "search_code" in selected_tool_names
    assert "read_project_file" in selected_tool_names
    assert "search_project_files" in selected_tool_names

    invocation = mock_agent.ainvoke.call_args
    user_message = invocation.args[0]["messages"][0]["content"]

    assert "TEST EXECUTION REQUESTED:" in user_message
    assert "True" in user_message
    assert "tests/test_example.py" in user_message
    assert "Do not execute tests" in user_message
    assert "human approval" in user_message.lower()


# -----------------------------------------
# TEST EXECUTION NOT REQUESTED
# -----------------------------------------


@pytest.mark.anyio
async def test_debug_error_without_tests(mock_agent_setup):
    mock_agent, captured = mock_agent_setup

    await debugging_agent.debug_error(
        "ValueError: Invalid input"
    )

    selected_tool_names = get_selected_tool_names(captured)

    assert "search_code" in selected_tool_names
    assert "read_project_file" in selected_tool_names
    assert "search_project_files" in selected_tool_names
    assert "run_pytest" not in selected_tool_names

    mock_agent.ainvoke.assert_awaited_once()


# -----------------------------------------
# EMPTY ERROR MESSAGE
# -----------------------------------------


@pytest.mark.anyio
async def test_debug_error_empty_message():
    with pytest.raises(
        ValueError,
        match="Error message cannot be empty",
    ):
        await debugging_agent.debug_error("")


# -----------------------------------------
# INVALID ERROR MESSAGE TYPE
# -----------------------------------------


@pytest.mark.anyio
async def test_debug_error_invalid_message_type():
    with pytest.raises(
        ValueError,
        match="Error message cannot be empty",
    ):
        await debugging_agent.debug_error(None)


# -----------------------------------------
# INVALID RUN TESTS TYPE
# -----------------------------------------


@pytest.mark.anyio
async def test_debug_error_invalid_run_tests_type():
    with pytest.raises(
        TypeError,
        match="run_tests must be a boolean",
    ):
        await debugging_agent.debug_error(
            error_message="ValueError",
            run_tests="yes",
        )


# -----------------------------------------
# INVALID TEST PATH
# -----------------------------------------


@pytest.mark.anyio
async def test_debug_error_invalid_test_path():
    with pytest.raises(
        ValueError,
        match="A valid test_path is required",
    ):
        await debugging_agent.debug_error(
            error_message="AssertionError",
            test_path=" ",
        )


# -----------------------------------------
# MISSING MCP TOOL
# -----------------------------------------


@pytest.mark.anyio
async def test_debug_error_missing_mcp_tool(monkeypatch):
    incomplete_tools = [
        SimpleNamespace(name="search_code"),
        SimpleNamespace(name="read_project_file"),
    ]

    monkeypatch.setattr(
        debugging_agent,
        "MCPAdapter",
        lambda mcp: MockMCPAdapter(incomplete_tools),
    )

    with pytest.raises(
        RuntimeError,
        match="Required MCP tools are unavailable",
    ):
        await debugging_agent.debug_error(
            "TypeError: Unexpected value"
        )

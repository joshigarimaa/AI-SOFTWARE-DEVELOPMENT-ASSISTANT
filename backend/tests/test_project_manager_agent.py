
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.agents import project_manager_agent


@pytest.fixture
def mock_mcp_tools():
    tool_names = {
        "get_project_info",
        "get_project_capabilities",
        "list_project_files",
        "read_project_file",
        "search_project_files",
        "search_code",
        "ask_codebase",
        "git_status",
        "git_log",
    }

    return [
        SimpleNamespace(name=name)
        for name in tool_names
    ]


@pytest.fixture
def setup_agent(monkeypatch, mock_mcp_tools):
    adapter = MagicMock()
    adapter.list_tools = AsyncMock(return_value=mock_mcp_tools)
    adapter.__aenter__ = AsyncMock(return_value=adapter)
    adapter.__aexit__ = AsyncMock(return_value=False)

    monkeypatch.setattr(
        project_manager_agent,
        "MCPAdapter",
        lambda mcp: adapter,
    )

    mock_agent = MagicMock()
    mock_agent.ainvoke = AsyncMock(
        return_value={
            "messages": [
                SimpleNamespace(content="Project management result")
            ]
        }
    )

    create_agent_mock = MagicMock(return_value=mock_agent)

    monkeypatch.setattr(
        project_manager_agent,
        "create_agent",
        create_agent_mock,
    )

    return {
        "adapter": adapter,
        "agent": mock_agent,
        "create_agent": create_agent_mock,
    }


@pytest.mark.anyio
@pytest.mark.parametrize(
    "operation",
    ["plan", "analyze", "estimate", "track"],
)
async def test_manage_project_success(setup_agent, operation):
    result = await project_manager_agent.manage_project(
        task="Implement authentication feature",
        operation=operation,
    )

    assert result == "Project management result"

    setup_agent["create_agent"].assert_called_once()
    setup_agent["agent"].ainvoke.assert_awaited_once()

    invocation = setup_agent["agent"].ainvoke.call_args.args[0]

    assert f"OPERATION:\n{operation}" in invocation["messages"][0]["content"]
    assert "Implement authentication feature" in (
        invocation["messages"][0]["content"]
    )


@pytest.mark.anyio
async def test_manage_project_default_operation(setup_agent):
    await project_manager_agent.manage_project(
        task="Implement a new API endpoint"
    )

    invocation = setup_agent["agent"].ainvoke.call_args.args[0]

    assert "OPERATION:\nplan" in invocation["messages"][0]["content"]


@pytest.mark.anyio
async def test_manage_project_normalizes_operation(setup_agent):
    result = await project_manager_agent.manage_project(
        task="Analyze backend architecture",
        operation=" ANALYZE ",
    )

    assert result == "Project management result"


@pytest.mark.anyio
async def test_manage_project_rejects_empty_task():
    with pytest.raises(ValueError, match="Task description cannot be empty"):
        await project_manager_agent.manage_project(
            task="   ",
            operation="plan",
        )


@pytest.mark.anyio
@pytest.mark.parametrize("task", [None, 123, []])
async def test_manage_project_rejects_invalid_task(task):
    with pytest.raises(ValueError, match="Task description cannot be empty"):
        await project_manager_agent.manage_project(
            task=task,
            operation="plan",
        )


@pytest.mark.anyio
async def test_manage_project_rejects_invalid_operation_type():
    with pytest.raises(TypeError, match="Operation must be a string"):
        await project_manager_agent.manage_project(
            task="Implement authentication",
            operation=None,
        )


@pytest.mark.anyio
async def test_manage_project_rejects_unsupported_operation():
    with pytest.raises(ValueError, match="Invalid operation"):
        await project_manager_agent.manage_project(
            task="Implement authentication",
            operation="deploy",
        )


@pytest.mark.anyio
async def test_manage_project_detects_missing_mcp_tools(
    monkeypatch,
    mock_mcp_tools,
):
    available_tools = [
        tool
        for tool in mock_mcp_tools
        if tool.name != "git_status"
    ]

    adapter = MagicMock()
    adapter.list_tools = AsyncMock(return_value=available_tools)
    adapter.__aenter__ = AsyncMock(return_value=adapter)
    adapter.__aexit__ = AsyncMock(return_value=False)

    monkeypatch.setattr(
        project_manager_agent,
        "MCPAdapter",
        lambda mcp: adapter,
    )

    with pytest.raises(
        RuntimeError,
        match="Required MCP tools are unavailable",
    ):
        await project_manager_agent.manage_project(
            task="Review development progress",
            operation="track",
        )


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("operation", "expected_tools"),
    [
        (
            "plan",
            {
                "get_project_info",
                "get_project_capabilities",
                "list_project_files",
                "search_project_files",
                "search_code",
                "ask_codebase",
            },
        ),
        (
            "analyze",
            {
                "list_project_files",
                "read_project_file",
                "search_project_files",
                "search_code",
                "ask_codebase",
            },
        ),
        (
            "estimate",
            {
                "list_project_files",
                "search_project_files",
                "search_code",
                "ask_codebase",
            },
        ),
        (
            "track",
            {
                "git_status",
                "git_log",
            },
        ),
    ],
)
async def test_manage_project_selects_operation_tools(
    setup_agent,
    operation,
    expected_tools,
):
    await project_manager_agent.manage_project(
        task="Implement authentication",
        operation=operation,
    )

    selected_tools = setup_agent["create_agent"].call_args.kwargs[
        "tools"
    ]

    selected_tool_names = {
        tool.name for tool in selected_tools
    }

    assert selected_tool_names == expected_tools


@pytest.mark.anyio
async def test_manage_project_uses_project_manager_agent_name(
    setup_agent,
):
    await project_manager_agent.manage_project(
        task="Plan a new feature",
        operation="plan",
    )

    assert (
        setup_agent["create_agent"].call_args.kwargs["name"]
        == "project_manager_agent"
    )


from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from app.agents import testing_agent

# ---------------------------------
# MOCK SETUP
# ---------------------------------


def mock_testing_agent_setup(tool_names=None):
    if tool_names is None:
        tool_names = {
            "read_project_file",
            "search_project_files",
            "search_code",
            "run_pytest",
            "get_test_results",
            "get_test_summary",
        }

    available_tools = [
        SimpleNamespace(name=name)
        for name in tool_names
    ]

    mock_adapter = AsyncMock()
    mock_adapter.list_tools.return_value = available_tools

    mock_adapter_context = MagicMock()
    mock_adapter_context.__aenter__ = AsyncMock(
        return_value=mock_adapter
    )
    mock_adapter_context.__aexit__ = AsyncMock(
        return_value=None
    )

    mock_agent = MagicMock()
    mock_agent.ainvoke = AsyncMock(
        return_value={
            "messages": [
                SimpleNamespace(
                    content="Testing analysis completed."
                )
            ]
        }
    )

    return (
        mock_adapter_context,
        mock_agent,
        available_tools,
    )


# ---------------------------------
# SUCCESS TESTS
# ---------------------------------


@pytest.mark.anyio
async def test_analyze_tests_success_without_execution():
    mock_adapter, mock_agent, _ = mock_testing_agent_setup()

    with (
        patch(
            "app.agents.testing_agent.MCPAdapter",
            return_value=mock_adapter,
        ),
        patch(
            "app.agents.testing_agent.create_agent",
            return_value=mock_agent,
        ),
    ):
        result = await testing_agent.analyze_tests(
            file_path="app/services/repository_service.py"
        )

    assert result == "Testing analysis completed."
    mock_agent.ainvoke.assert_awaited_once()


@pytest.mark.anyio
async def test_analyze_tests_success_with_execution_request():
    """An execution request should still produce analysis only."""

    mock_adapter, mock_agent, _ = mock_testing_agent_setup()

    with (
        patch(
            "app.agents.testing_agent.MCPAdapter",
            return_value=mock_adapter,
        ),
        patch(
            "app.agents.testing_agent.create_agent",
            return_value=mock_agent,
        ),
    ):
        result = await testing_agent.analyze_tests(
            file_path="app/services/repository_service.py",
            run_tests=True,
            test_path="tests/test_repository.py",
        )

    assert result == "Testing analysis completed."
    mock_agent.ainvoke.assert_awaited_once()


# ---------------------------------
# MCP TOOL SELECTION TESTS
# ---------------------------------


@pytest.mark.anyio
async def test_execution_tools_excluded_when_execution_disabled():
    mock_adapter, mock_agent, _ = mock_testing_agent_setup()

    with (
        patch(
            "app.agents.testing_agent.MCPAdapter",
            return_value=mock_adapter,
        ),
        patch(
            "app.agents.testing_agent.create_agent",
            return_value=mock_agent,
        ) as mock_create_agent,
    ):
        await testing_agent.analyze_tests(
            file_path="app/services/repository_service.py",
            run_tests=False,
        )

    selected_tools = mock_create_agent.call_args.kwargs["tools"]
    selected_names = {tool.name for tool in selected_tools}

    assert selected_names == {
        "read_project_file",
        "search_project_files",
        "search_code",
    }

    mock_agent.ainvoke.assert_awaited_once()


@pytest.mark.anyio
async def test_execution_tools_excluded_when_execution_requested():
    """The LLM must never receive direct test execution tools."""

    mock_adapter, mock_agent, _ = mock_testing_agent_setup()

    with (
        patch(
            "app.agents.testing_agent.MCPAdapter",
            return_value=mock_adapter,
        ),
        patch(
            "app.agents.testing_agent.create_agent",
            return_value=mock_agent,
        ) as mock_create_agent,
    ):
        await testing_agent.analyze_tests(
            file_path="app/services/repository_service.py",
            run_tests=True,
            test_path="tests/test_repository.py",
        )

    selected_tools = mock_create_agent.call_args.kwargs["tools"]
    selected_names = {tool.name for tool in selected_tools}

    assert selected_names == {
        "read_project_file",
        "search_project_files",
        "search_code",
    }

    assert "run_pytest" not in selected_names
    assert "get_test_results" not in selected_names
    assert "get_test_summary" not in selected_names

    mock_agent.ainvoke.assert_awaited_once()


# ---------------------------------
# VALIDATION TESTS
# ---------------------------------


@pytest.mark.anyio
async def test_empty_file_path_raises_value_error():
    with pytest.raises(ValueError, match="Source file path"):
        await testing_agent.analyze_tests(file_path="")


@pytest.mark.anyio
async def test_invalid_run_tests_type_raises_type_error():
    with pytest.raises(
        TypeError,
        match="run_tests must be a boolean",
    ):
        await testing_agent.analyze_tests(
            file_path="app/services/repository_service.py",
            run_tests="yes",
        )


@pytest.mark.anyio
async def test_empty_test_path_raises_value_error():
    with pytest.raises(ValueError, match="test path"):
        await testing_agent.analyze_tests(
            file_path="app/services/repository_service.py",
            run_tests=True,
            test_path="",
        )


# ---------------------------------
# MISSING MCP TOOL TEST
# ---------------------------------


@pytest.mark.anyio
async def test_missing_mcp_tool_raises_runtime_error():
    available_tools = {
        "read_project_file",
        "search_project_files",
    }

    mock_adapter, _, _ = mock_testing_agent_setup(
        tool_names=available_tools
    )

    with (
        patch(
            "app.agents.testing_agent.MCPAdapter",
            return_value=mock_adapter,
        ),
        pytest.raises(
            RuntimeError,
            match="Required MCP tools are unavailable",
        ),
    ):
        await testing_agent.analyze_tests(
            file_path="app/services/repository_service.py"
        )

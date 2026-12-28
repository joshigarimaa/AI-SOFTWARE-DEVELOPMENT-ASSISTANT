
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.agents.code_review_agent import review_code


@pytest.fixture
def mock_mcp_tools():
    return [
        SimpleNamespace(name="review_code_file"),
        SimpleNamespace(name="review_code_changes"),
        SimpleNamespace(name="get_code_review_summary"),
    ]


def create_mock_agent(response_text):
    mock_agent = MagicMock()
    mock_agent.ainvoke = AsyncMock(
        return_value={
            "messages": [
                SimpleNamespace(content=response_text)
            ]
        }
    )
    return mock_agent


def setup_mock_adapter(adapter_class, mock_tools):
    mock_adapter = MagicMock()
    mock_adapter.list_tools = AsyncMock(return_value=mock_tools)

    adapter_class.return_value.__aenter__ = AsyncMock(
        return_value=mock_adapter
    )
    adapter_class.return_value.__aexit__ = AsyncMock(
        return_value=False
    )

    return mock_adapter


@pytest.mark.anyio
async def test_single_file_review_success(mock_mcp_tools):
    mock_agent = create_mock_agent(
        "Code review completed successfully."
    )

    with (
        patch(
            "app.agents.code_review_agent.MCPAdapter"
        ) as adapter_class,
        patch(
            "app.agents.code_review_agent.create_agent",
            return_value=mock_agent,
        ) as create_agent_mock,
    ):
        setup_mock_adapter(adapter_class, mock_mcp_tools)

        result = await review_code(
            review_type="file",
            file_path="app/main.py",
        )

    assert result == "Code review completed successfully."

    selected_tools = create_agent_mock.call_args.kwargs["tools"]

    assert {tool.name for tool in selected_tools} == {
        "review_code_file",
        "get_code_review_summary",
    }

    mock_agent.ainvoke.assert_awaited_once()


@pytest.mark.anyio
async def test_changed_files_review_success(mock_mcp_tools):
    mock_agent = create_mock_agent(
        "Changed files reviewed successfully."
    )

    with (
        patch(
            "app.agents.code_review_agent.MCPAdapter"
        ) as adapter_class,
        patch(
            "app.agents.code_review_agent.create_agent",
            return_value=mock_agent,
        ) as create_agent_mock,
    ):
        setup_mock_adapter(adapter_class, mock_mcp_tools)

        result = await review_code(review_type="changes")

    assert result == "Changed files reviewed successfully."

    selected_tools = create_agent_mock.call_args.kwargs["tools"]

    assert {tool.name for tool in selected_tools} == {
        "review_code_changes",
        "get_code_review_summary",
    }

    mock_agent.ainvoke.assert_awaited_once()


@pytest.mark.anyio
async def test_summary_review_success(mock_mcp_tools):
    mock_agent = create_mock_agent(
        "Latest review summary retrieved."
    )

    with (
        patch(
            "app.agents.code_review_agent.MCPAdapter"
        ) as adapter_class,
        patch(
            "app.agents.code_review_agent.create_agent",
            return_value=mock_agent,
        ),
    ):
        setup_mock_adapter(adapter_class, mock_mcp_tools)

        result = await review_code(review_type="summary")

    assert result == "Latest review summary retrieved."
    mock_agent.ainvoke.assert_awaited_once()


@pytest.mark.anyio
async def test_empty_file_path_raises_value_error():
    with pytest.raises(ValueError, match="file path is required"):
        await review_code(
            review_type="file",
            file_path="   ",
        )


@pytest.mark.anyio
async def test_invalid_review_type_raises_value_error():
    with pytest.raises(ValueError, match="Invalid review type"):
        await review_code(review_type="invalid")


@pytest.mark.anyio
async def test_file_path_rejected_for_changes_review():
    with pytest.raises(
        ValueError,
        match="only accepted for file review",
    ):
        await review_code(
            review_type="changes",
            file_path="app/main.py",
        )


@pytest.mark.anyio
async def test_non_string_review_type_raises_type_error():
    with pytest.raises(TypeError, match="must be a string"):
        await review_code(review_type=123)


@pytest.mark.anyio
async def test_missing_mcp_tool_raises_runtime_error():
    with (
        patch(
            "app.agents.code_review_agent.MCPAdapter"
        ) as adapter_class,
        patch(
            "app.agents.code_review_agent.create_agent"
        ) as create_agent_mock,
    ):
        setup_mock_adapter(adapter_class, [])

        with pytest.raises(
            RuntimeError,
            match="Required MCP tools are unavailable",
        ):
            await review_code(
                review_type="file",
                file_path="app/main.py",
            )

    create_agent_mock.assert_not_called()

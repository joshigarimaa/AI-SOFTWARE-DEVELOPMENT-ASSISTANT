
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.agents.documentation_agent import generate_documentation

AVAILABLE_TOOLS = [
    "read_project_file",
    "list_project_files",
    "search_project_files",
    "search_code",
    "ask_codebase",
    "get_project_info",
    "get_project_capabilities",
]


@pytest.fixture
def mock_adapter():
    tools = [
        SimpleNamespace(name=name)
        for name in AVAILABLE_TOOLS
    ]

    adapter = MagicMock()
    adapter.list_tools = AsyncMock(return_value=tools)

    adapter_context = MagicMock()
    adapter_context.__aenter__ = AsyncMock(return_value=adapter)
    adapter_context.__aexit__ = AsyncMock(return_value=None)

    return adapter_context, adapter


def mock_agent_result(content="Generated documentation"):
    return {
        "messages": [
            SimpleNamespace(content=content)
        ]
    }


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("operation", "file_path"),
    [
        ("explain", "app/main.py"),
        ("document", "app/main.py"),
        ("readme", None),
        ("api", None),
    ],
)
async def test_generate_documentation_success(
    operation,
    file_path,
    mock_adapter,
):
    adapter_context, adapter = mock_adapter

    mock_agent = MagicMock()
    mock_agent.ainvoke = AsyncMock(
        return_value=mock_agent_result()
    )

    with (
        patch(
            "app.agents.documentation_agent.MCPAdapter",
            return_value=adapter_context,
        ),
        patch(
            "app.agents.documentation_agent.create_agent",
            return_value=mock_agent,
        ) as create_agent,
    ):
        result = await generate_documentation(
            operation=operation,
            file_path=file_path,
        )

    assert result == "Generated documentation"

    create_agent.assert_called_once()

    mock_agent.ainvoke.assert_awaited_once()

    assert adapter.list_tools.await_count == 1


@pytest.mark.anyio
async def test_invalid_operation():
    with pytest.raises(ValueError, match="Invalid operation"):
        await generate_documentation(operation="invalid")


@pytest.mark.anyio
async def test_operation_must_be_string():
    with pytest.raises(TypeError, match="must be a string"):
        await generate_documentation(operation=123)


@pytest.mark.anyio
@pytest.mark.parametrize("operation", ["explain", "document"])
async def test_file_path_required(operation):
    with pytest.raises(ValueError, match="file path is required"):
        await generate_documentation(
            operation=operation,
            file_path=" ",
        )


@pytest.mark.anyio
@pytest.mark.parametrize("operation", ["readme", "api"])
async def test_file_path_not_allowed(operation):
    with pytest.raises(ValueError, match="only accepted"):
        await generate_documentation(
            operation=operation,
            file_path="app/main.py",
        )


@pytest.mark.anyio
async def test_missing_required_mcp_tools(mock_adapter):
    adapter_context, adapter = mock_adapter

    adapter.list_tools = AsyncMock(return_value=[])

    with patch(
        "app.agents.documentation_agent.MCPAdapter",
        return_value=adapter_context,
    ), pytest.raises(
        RuntimeError,
        match="Required MCP tools are unavailable",
    ):
        await generate_documentation(
            operation="explain",
            file_path="app/main.py",
        )


@pytest.mark.anyio
async def test_explain_selects_required_tools(mock_adapter):
    adapter_context, _adapter = mock_adapter

    mock_agent = MagicMock()
    mock_agent.ainvoke = AsyncMock(
        return_value=mock_agent_result()
    )

    with (
        patch(
            "app.agents.documentation_agent.MCPAdapter",
            return_value=adapter_context,
        ),
        patch(
            "app.agents.documentation_agent.create_agent",
            return_value=mock_agent,
        ) as create_agent,
    ):
        await generate_documentation(
            operation="explain",
            file_path="app/main.py",
        )

    selected_tools = create_agent.call_args.kwargs["tools"]

    selected_names = {
        tool.name for tool in selected_tools
    }

    assert selected_names == {
        "read_project_file",
        "list_project_files",
        "search_project_files",
        "search_code",
    }


@pytest.mark.anyio
async def test_readme_selects_project_information_tools(mock_adapter):
    adapter_context, _adapter = mock_adapter

    mock_agent = MagicMock()
    mock_agent.ainvoke = AsyncMock(
        return_value=mock_agent_result()
    )

    with (
        patch(
            "app.agents.documentation_agent.MCPAdapter",
            return_value=adapter_context,
        ),
        patch(
            "app.agents.documentation_agent.create_agent",
            return_value=mock_agent,
        ) as create_agent,
    ):
        await generate_documentation(operation="readme")

    selected_tools = create_agent.call_args.kwargs["tools"]

    selected_names = {
        tool.name for tool in selected_tools
    }

    assert selected_names == {
        "read_project_file",
        "list_project_files",
        "search_project_files",
        "search_code",
        "get_project_info",
        "get_project_capabilities",
    }


@pytest.mark.anyio
async def test_api_selects_ask_codebase(mock_adapter):
    adapter_context, _adapter = mock_adapter

    mock_agent = MagicMock()
    mock_agent.ainvoke = AsyncMock(
        return_value=mock_agent_result()
    )

    with (
        patch(
            "app.agents.documentation_agent.MCPAdapter",
            return_value=adapter_context,
        ),
        patch(
            "app.agents.documentation_agent.create_agent",
            return_value=mock_agent,
        ) as create_agent,
    ):
        await generate_documentation(operation="api")

    selected_tools = create_agent.call_args.kwargs["tools"]

    selected_names = {
        tool.name for tool in selected_tools
    }

    assert "ask_codebase" in selected_names


@pytest.mark.anyio
async def test_operation_is_normalized(mock_adapter):
    adapter_context, _adapter = mock_adapter

    mock_agent = MagicMock()
    mock_agent.ainvoke = AsyncMock(
        return_value=mock_agent_result()
    )

    with (
        patch(
            "app.agents.documentation_agent.MCPAdapter",
            return_value=adapter_context,
        ),
        patch(
            "app.agents.documentation_agent.create_agent",
            return_value=mock_agent,
        ),
    ):
        result = await generate_documentation(
            operation=" EXPLAIN ",
            file_path=" app/main.py ",
        )

    assert result == "Generated documentation"

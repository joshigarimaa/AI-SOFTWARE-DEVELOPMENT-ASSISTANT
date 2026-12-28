
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.agents.code_analysis_agent import analyze_code


@pytest.fixture
def anyio_backend():
    """Run asynchronous tests using asyncio."""
    return "asyncio"


@pytest.mark.anyio
async def test_analyze_code_returns_report():
    """Verify that the Code Analysis Agent returns a report."""

    expected_report = "Code Analysis Report: All checks completed."

    mock_message = MagicMock()
    mock_message.content = expected_report

    mock_agent = MagicMock()
    mock_agent.ainvoke = AsyncMock(
        return_value={"messages": [mock_message]}
    )

    mock_tools = [
        MagicMock(),
        MagicMock(),
        MagicMock(),
    ]

    mock_tools[0].name = "analyze_code_quality"
    mock_tools[1].name = "analyze_code_complexity"
    mock_tools[2].name = "analyze_code_security"

    mock_adapter = MagicMock()
    mock_adapter.list_tools = AsyncMock(
        return_value=mock_tools
    )
    mock_adapter.__aenter__ = AsyncMock(
        return_value=mock_adapter
    )
    mock_adapter.__aexit__ = AsyncMock(
        return_value=False
    )

    with patch(
        "app.agents.code_analysis_agent.MCPAdapter"
    ) as mock_adapter_class:

        mock_adapter_class.return_value = mock_adapter

        with patch(
            "app.agents.code_analysis_agent.create_agent",
            return_value=mock_agent,
        ) as mock_create_agent:

            report = await analyze_code("app/main.py")

    assert report == expected_report

    mock_create_agent.assert_called_once()

    mock_agent.ainvoke.assert_awaited_once()


@pytest.mark.anyio
async def test_analyze_code_raises_error_when_tool_missing():
    """Verify that missing MCP tools are detected."""

    mock_adapter = MagicMock()

    mock_adapter.list_tools = AsyncMock(
        return_value=[]
    )

    mock_adapter.__aenter__ = AsyncMock(
        return_value=mock_adapter
    )

    mock_adapter.__aexit__ = AsyncMock(
        return_value=False
    )

    with patch(
        "app.agents.code_analysis_agent.MCPAdapter"
    ) as mock_adapter_class:

        mock_adapter_class.return_value = mock_adapter

        with pytest.raises(
            RuntimeError,
            match="Required MCP tools are missing",
        ):
            await analyze_code("app/main.py")

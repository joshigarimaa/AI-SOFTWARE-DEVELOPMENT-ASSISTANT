
import asyncio

from app.mcp.server import mcp


def test_list_project_files():
    result = asyncio.run(
        mcp.call_tool(
            "list_project_files",
            {"directory": "backend/app", "max_results": 5},
        )
    )

    assert result is not None


def test_read_project_file():
    result = asyncio.run(
        mcp.call_tool(
            "read_project_file",
            {"path": "README.md", "max_chars": 300},
        )
    )

    assert result is not None


def test_search_project_files():
    result = asyncio.run(
        mcp.call_tool(
            "search_project_files",
            {
                "query": "FastAPI",
                "directory": "backend/app",
                "max_results": 5,
            },
        )
    )

    assert result is not None

import asyncio

from app.mcp.server import mcp


def call_mcp_tool(name, arguments):
    return asyncio.run(
        mcp.call_tool(name, arguments)
    )


def test_mcp_git_status():
    result = call_mcp_tool("git_status", {})
    assert result is not None


def test_mcp_git_log():
    result = call_mcp_tool("git_log", {"limit": 5})
    assert result is not None


def test_mcp_git_diff():
    result = call_mcp_tool("git_diff", {"staged": False})
    assert result is not None


def test_mcp_git_list_branches():
    result = call_mcp_tool("git_list_branches", {})
    assert result is not None


def test_mcp_git_show_commit():
    result = call_mcp_tool("git_show_commit", {"commit": "HEAD"})
    assert result is not None


def test_mcp_list_project_files():
    result = call_mcp_tool(
        "list_project_files",
        {"directory": "backend/app", "max_results": 5},
    )
    assert result is not None


def test_mcp_read_project_file():
    result = call_mcp_tool(
        "read_project_file",
        {"path": "README.md", "max_chars": 300},
    )
    assert result is not None


def test_mcp_search_project_files():
    result = call_mcp_tool(
        "search_project_files",
        {
            "query": "FastAPI",
            "directory": "backend/app",
            "max_results": 5,
        },
    )
    assert result is not None
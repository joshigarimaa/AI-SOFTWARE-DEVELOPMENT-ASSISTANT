
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from app.agents.testing_agent import analyze_tests

SOURCE_RESULT = {
    "path": "app/main.py",
    "content": "def health_check():\n    return {'status': 'healthy'}",
    "truncated": False,
}

SEARCH_RESULT = {
    "query": "main",
    "results": [
        {
            "path": "tests/test_main.py",
            "line_number": 5,
            "line": "def test_health_check():",
        }
    ],
    "total_results": 1,
    "limit_reached": False,
}

LLM_RESPONSE = SimpleNamespace(
    content="Testing analysis completed successfully."
)


@pytest.mark.anyio
async def test_analyze_tests_success_without_execution():
    mock_llm = SimpleNamespace(
        ainvoke=AsyncMock(return_value=LLM_RESPONSE)
    )

    with (
        patch(
            "app.agents.testing_agent.read_project_file",
            return_value=SOURCE_RESULT,
        ) as mock_read,
        patch(
            "app.agents.testing_agent.search_project_files",
            return_value=SEARCH_RESULT,
        ) as mock_search,
        patch(
            "app.agents.testing_agent.llm",
            new=mock_llm,
        ),
    ):
        result = await analyze_tests(file_path="app/main.py")

    assert result == LLM_RESPONSE.content

    mock_read.assert_called_once_with(
        path="app/main.py",
        max_chars=10000,
    )

    mock_search.assert_called_once_with(
        query="main",
        directory="tests",
        max_results=15,
    )

    mock_llm.ainvoke.assert_awaited_once()


@pytest.mark.anyio
async def test_analyze_tests_success_with_execution_request():
    mock_llm = SimpleNamespace(
        ainvoke=AsyncMock(return_value=LLM_RESPONSE)
    )

    with (
        patch(
            "app.agents.testing_agent.read_project_file",
            return_value=SOURCE_RESULT,
        ),
        patch(
            "app.agents.testing_agent.search_project_files",
            return_value=SEARCH_RESULT,
        ),
        patch(
            "app.agents.testing_agent.llm",
            new=mock_llm,
        ),
    ):
        result = await analyze_tests(
            file_path="app/main.py",
            run_tests=True,
            test_path=".",
        )

    assert result == LLM_RESPONSE.content

    prompt = mock_llm.ainvoke.await_args.args[0][1]["content"]

    assert "requires human approval" in prompt
    assert "Execution has NOT started" in prompt


@pytest.mark.anyio
async def test_execution_is_never_performed_by_testing_agent():
    mock_llm = SimpleNamespace(
        ainvoke=AsyncMock(return_value=LLM_RESPONSE)
    )

    with (
        patch(
            "app.agents.testing_agent.read_project_file",
            return_value=SOURCE_RESULT,
        ),
        patch(
            "app.agents.testing_agent.search_project_files",
            return_value=SEARCH_RESULT,
        ),
        patch(
            "app.agents.testing_agent.llm",
            new=mock_llm,
        ),
    ):
        await analyze_tests(
            file_path="app/main.py",
            run_tests=True,
        )

    mock_llm.ainvoke.assert_awaited_once()


@pytest.mark.anyio
async def test_empty_file_path_raises_value_error():
    with pytest.raises(
        ValueError,
        match="Source file path cannot be empty",
    ):
        await analyze_tests(file_path="")


@pytest.mark.anyio
async def test_invalid_run_tests_type_raises_type_error():
    with pytest.raises(
        TypeError,
        match="run_tests must be a boolean",
    ):
        await analyze_tests(
            file_path="app/main.py",
            run_tests="yes",
        )


@pytest.mark.anyio
async def test_empty_test_path_raises_value_error():
    with pytest.raises(
        ValueError,
        match="A valid test path is required",
    ):
        await analyze_tests(
            file_path="app/main.py",
            run_tests=True,
            test_path="",
        )


@pytest.mark.anyio
async def test_source_file_read_error_raises_value_error():
    mock_llm = SimpleNamespace(ainvoke=AsyncMock())

    with (
        patch(
            "app.agents.testing_agent.read_project_file",
            return_value={"error": "The requested file does not exist."},
        ),
        patch(
            "app.agents.testing_agent.llm",
            new=mock_llm,
        ),pytest.raises(
        ValueError,
        match="Unable to read source file",
    )
    ):
        await analyze_tests(file_path="app/missing.py")

    mock_llm.ainvoke.assert_not_awaited()


@pytest.mark.anyio
async def test_empty_llm_response_raises_runtime_error():
    mock_llm = SimpleNamespace(
        ainvoke=AsyncMock(
            return_value=SimpleNamespace(content="")
        )
    )

    with (
        patch(
            "app.agents.testing_agent.read_project_file",
            return_value=SOURCE_RESULT,
        ),
        patch(
            "app.agents.testing_agent.search_project_files",
            return_value=SEARCH_RESULT,
        ),
        patch(
            "app.agents.testing_agent.llm",
            new=mock_llm,
        ),pytest.raises(
        RuntimeError,
        match="empty or invalid response",
    )
    ):
        await analyze_tests(file_path="app/main.py")

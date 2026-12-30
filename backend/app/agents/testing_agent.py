
from app.core.llm import llm
from app.mcp.filesystem_tools import (
    read_project_file,
    search_project_files,
)

SYSTEM_PROMPT = """
You are an AI Software Testing Agent.

Analyze Python source code and suggest useful pytest tests.

Rules:
- Base your analysis only on the supplied source and test-file evidence.
- Never invent functions, file paths, test results, or coverage.
- Clearly distinguish existing tests from suggested tests.
- Identify missing test scenarios and edge cases.
- Never modify, create, or delete project files.
- Never execute tests.
- Test execution requires separate human approval.
- Explain findings in beginner-friendly language.
- Previous conversation messages are context, not verified evidence.

Return these sections:

1. Source Code Overview
2. Existing Test Analysis
3. Missing Test Scenarios
4. Edge Cases
5. Suggested Pytest Test Cases
6. Test Execution Status
7. Overall Assessment
8. Recommendations

Generated test cases are suggestions only.
Never claim suggested tests were executed.
"""


async def analyze_tests(
    file_path: str,
    run_tests: bool = False,
    test_path: str = ".",
    conversation_history: list[dict[str, str]] | None = None,
) -> str:
    """Analyze source code and suggest pytest tests.

    Test execution is handled separately by LangGraph
    after explicit human approval.
    """

    if not isinstance(file_path, str) or not file_path.strip():
        raise ValueError("Source file path cannot be empty.")

    if not isinstance(run_tests, bool):
        raise TypeError("run_tests must be a boolean.")

    if run_tests and (
        not isinstance(test_path, str) or not test_path.strip()
    ):
        raise ValueError("A valid test path is required for execution.")

    source_result = read_project_file(
        path=file_path.strip(),
        max_chars=10000,
    )

    if "error" in source_result:
        raise ValueError(
            f"Unable to read source file: {source_result['error']}"
        )

    source_content = source_result["content"]

    if not source_content.strip():
        raise ValueError("The specified source file is empty.")

    test_search_result = search_project_files(
        query=file_path.split("/")[-1].replace(".py", ""),
        directory="tests",
        max_results=15,
    )

    if "error" in test_search_result:
        test_search_result = {
            "results": [],
            "total_results": 0,
        }

    test_evidence = test_search_result.get("results", [])

    history = "\n".join(
        f"{message['role']}: {message['content']}"
        for message in (conversation_history or [])[-10:]
    )

    execution_status = (
        f"Test execution was requested for '{test_path}'. "
        "Execution has NOT started and requires human approval."
        if run_tests
        else "Test execution was not requested."
    )

    prompt = f"""
Analyze the following Python source code and its available test evidence.

SOURCE FILE:
{source_result['path']}

SOURCE CODE:
{source_content}

RELATED TEST SEARCH RESULTS:
{test_evidence}

TEST SEARCH RESULT COUNT:
{test_search_result.get('total_results', 0)}

EXECUTION STATUS:
{execution_status}

PREVIOUS CONVERSATION:
{history or "No previous conversation."}

Provide the required testing report.

Do not claim that tests were executed.
Do not assume that a search result proves complete test coverage.
"""

    response = await llm.ainvoke(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]
    )

    final_message = response.content

    if not isinstance(final_message, str) or not final_message.strip():
        raise RuntimeError(
            "Testing Agent returned an empty or invalid response."
        )

    return final_message

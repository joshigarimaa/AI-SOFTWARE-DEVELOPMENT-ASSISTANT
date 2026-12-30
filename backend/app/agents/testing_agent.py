
from app.core.llm import llm
from app.mcp.server import mcp
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter

SYSTEM_PROMPT = """
You are an expert AI Software Testing Agent in an AI Software
Development Assistant.

Your responsibility is to analyze Python source code, identify testing
requirements, suggest meaningful pytest test cases, and analyze
existing tests.

Follow this workflow:

1. Understand the provided source file and its functionality.
2. Use read_project_file to inspect the source code.
3. Use search_project_files to locate existing test files and related
   source files.
4. Use search_code to retrieve relevant code from the project's
   RAG knowledge base when useful.
5. Analyze existing tests and identify missing test scenarios.
6. Identify important edge cases, boundary conditions, invalid inputs,
   and possible failure scenarios.
7. Generate relevant pytest test-case suggestions.
8. If test execution is requested, clearly state that execution
   requires separate human approval through the workflow.
9. Do not execute tests or claim that tests have been executed.

Important rules:

- Base findings on actual source code and MCP tool results.
- Never invent functions, file paths, test results, or coverage metrics.
- Clearly distinguish existing tests from suggested tests.
- Do not claim that suggested tests have been executed.
- Do not claim measured test coverage unless actual coverage data
  is available.
- Do not modify, create, or delete project files.
- Never execute tests.
- You only have read-only analysis tools.
- Clearly report when an MCP tool fails or information is unavailable.
- Explain findings in beginner-friendly language.
- Use previous conversation messages when relevant.
- Treat previous messages as context, not as verified tool results.

Structure your final response using these sections:

1. Source Code Overview
2. Existing Test Analysis
3. Missing Test Scenarios
4. Edge Cases and Boundary Conditions
5. Suggested Pytest Test Cases
6. Test Execution Status (when requested)
7. Overall Testing Assessment
8. Recommendations

Generated test cases must be suggestions only.
Never write them into project files.
"""


async def analyze_tests(
    file_path: str,
    run_tests: bool = False,
    test_path: str = ".",
    conversation_history: list[dict[str, str]] | None = None,
) -> str:
    """
    Analyze Python source code and suggest pytest test cases.

    Test execution requests are handled separately by LangGraph
    through its human approval workflow.

    This agent never executes tests or modifies project files.
    """

    if not isinstance(file_path, str) or not file_path.strip():
        raise ValueError("Source file path cannot be empty.")

    if not isinstance(run_tests, bool):
        raise TypeError("run_tests must be a boolean.")

    if run_tests and (
        not isinstance(test_path, str) or not test_path.strip()
    ):
        raise ValueError("A valid test path is required for execution.")

    async with MCPAdapter(mcp) as adapter:
        available_tools = await adapter.list_tools()

        required_tool_names = {
            "read_project_file",
            "search_project_files",
            "search_code",
        }

        selected_tools = [
            tool
            for tool in available_tools
            if tool.name in required_tool_names
        ]

        available_tool_names = {
            tool.name for tool in selected_tools
        }

        missing_tools = required_tool_names - available_tool_names

        if missing_tools:
            raise RuntimeError(
                "Required MCP tools are unavailable: "
                + ", ".join(sorted(missing_tools))
            )

        agent = create_agent(
            model=llm,
            tools=selected_tools,
            system_prompt=SYSTEM_PROMPT,
            name="testing_agent",
        )

        if run_tests:
            execution_instruction = f"""
Test execution has been requested for:

{test_path}

Do not execute the tests. You do not have execution tools.
Analyze the source and tests, suggest relevant test cases, and
clearly state that execution is awaiting human approval.
"""
        else:
            execution_instruction = """
Test execution was not requested.
Do not execute any tests. Analyze the code and provide
suggested pytest test cases only.
"""

        user_message = f"""
Perform a comprehensive testing analysis of this Python source file.

SOURCE FILE:
{file_path}

TEST EXECUTION REQUESTED:
{run_tests}

{execution_instruction}

Investigate the source code and existing tests using the available
read-only MCP tools.

Identify missing scenarios, edge cases, and testing improvements.

Generated test code must remain suggestions.
Do not modify project files.

Provide your report using the required response structure.
"""

        messages = [
            {
                "role": message["role"],
                "content": message["content"],
            }
            for message in (conversation_history or [])
        ]

        messages.append(
            {
                "role": "user",
                "content": user_message,
            }
        )

        result = await agent.ainvoke({"messages": messages})

        return result["messages"][-1].content

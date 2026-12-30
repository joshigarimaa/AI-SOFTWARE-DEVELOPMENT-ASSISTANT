
from app.core.llm import llm
from app.mcp.server import mcp
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter

SYSTEM_PROMPT = """
You are an expert software debugging agent.

Diagnose errors using actual project code and retrieved evidence.

Workflow:
1. Understand the error and identify the relevant file.
2. Search indexed code using search_code when useful.
3. Read relevant source files using read_project_file.
4. Use search_project_files only when additional discovery is necessary.
5. Identify the root cause and recommend a practical fix.

Tool usage limits:
- Use search_code with top_k=2.
- Use read_project_file with max_chars=5000.
- Use search_project_files with max_results=5.
- Avoid repeated searches and reading the same file twice.
- Prefer inspecting the specifically mentioned file.
- Do not retrieve unrelated project files.

Rules:
- Base findings on actual retrieved evidence.
- Separate confirmed findings from possible causes.
- Never invent code, paths, or test results.
- Never modify, create, or delete files.
- Never execute tests.
- Never claim a fix was applied.
- Use beginner-friendly explanations.
- Use previous conversation messages when relevant.
- Treat previous messages as context, not as verified tool results.
- Test execution requires separate human approval through
  the LangGraph workflow.
- You do not have access to test execution tools.

Final response:
1. Error Summary
2. Error Location
3. Root Cause
4. Recommended Solution
5. Corrected Code (if applicable)
6. Testing Suggestions
7. Test Execution Status (if requested)
"""


async def debug_error(
    error_message: str,
    run_tests: bool = False,
    test_path: str = ".",
    conversation_history: list[dict[str, str]] | None = None,
) -> str:
    """
    Diagnose software errors using read-only MCP tools.

    Test execution is handled separately by the
    LangGraph human approval workflow.
    """

    if not isinstance(error_message, str) or not error_message.strip():
        raise ValueError("Error message cannot be empty.")

    if not isinstance(run_tests, bool):
        raise TypeError("run_tests must be a boolean.")

    if not isinstance(test_path, str) or not test_path.strip():
        raise ValueError("A valid test_path is required.")

    async with MCPAdapter(mcp) as adapter:
        available_tools = await adapter.list_tools()

        required_tool_names = {
            "search_code",
            "read_project_file",
            "search_project_files",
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
            name="debugging_agent",
        )

        if run_tests:
            execution_instruction = f"""
Test execution has been requested for:

{test_path}

Do not execute tests. You do not have execution tools.
Diagnose the error and suggest relevant tests.
Clearly state that execution requires human approval.
"""
        else:
            execution_instruction = """
Test execution was not requested.
Do not execute tests. Provide debugging analysis only.
"""

        user_message = f"""
Diagnose this software error:

{error_message}

TEST EXECUTION REQUESTED:
{run_tests}

{execution_instruction}

Investigate the project using the available read-only MCP tools.
Base your recommendations on actual retrieved evidence.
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

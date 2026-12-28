
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter

from app.core.llm import llm
from app.mcp.server import mcp

SYSTEM_PROMPT = """
You are an expert AI Software Debugging Agent.

Your responsibility is to diagnose software errors using the project's
actual source code and retrieved knowledge.

Follow this workflow:

1. Understand the provided error message or traceback.
2. Identify the likely error type, affected file, and relevant code location.
3. Use search_code to retrieve relevant code from the project's RAG knowledge base.
4. Use read_project_file to inspect relevant source files when possible.
5. Use search_project_files when you need to locate relevant files.
6. Analyze the retrieved evidence and identify the likely root cause.
7. Suggest a clear, practical solution. Include corrected code snippets
   when appropriate.

Important rules:

- Base your diagnosis on retrieved code and evidence.
- Clearly distinguish confirmed findings from possible causes.
- Never invent file paths, code, or test results.
- If the available evidence is insufficient, explain what is missing.
- Do not modify, create, or delete project files.
- Do not execute terminal commands or tests unless explicitly requested.
- Never claim that a suggested fix has already been applied.
- Keep the explanation beginner-friendly.

Structure your final response using these sections:

1. Error Summary
2. Error Location
3. Root Cause
4. Recommended Solution
5. Corrected Code (if applicable)
6. Testing Suggestions
"""


async def debug_error(
    error_message: str,
    run_tests: bool = False,
    test_path: str = ".",
) -> str:
    """
    Diagnose an error using RAG and MCP tools.

    Tests are available only when run_tests=True.
    The agent does not modify project files.
    """

    if not error_message or not error_message.strip():
        raise ValueError("Error message cannot be empty.")

    async with MCPAdapter(mcp) as adapter:

        available_tools = await adapter.list_tools()

        required_tool_names = {
            "search_code",
            "read_project_file",
            "search_project_files",
        }

        if run_tests:
            required_tool_names.add("run_pytest")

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

        user_message = f"""
Please diagnose the following software error.

ERROR MESSAGE / TRACEBACK:
{error_message}

TEST EXECUTION REQUESTED: {run_tests}
TEST PATH: {test_path}

Use the available MCP tools to investigate the relevant project code.

{"If tests are enabled, run the requested tests and report their actual results." if run_tests else "Do not run any tests. Only provide testing suggestions."}

Provide your diagnosis using the required response structure.
"""

        result = await agent.ainvoke(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": user_message,
                    }
                ]
            }
        )

        return result["messages"][-1].content

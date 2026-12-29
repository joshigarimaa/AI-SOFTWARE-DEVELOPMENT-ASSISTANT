
from app.core.llm import llm
from app.mcp.server import mcp
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter

SYSTEM_PROMPT = """
You are an expert AI Software Code Review Agent.

Your responsibility is to review software code using the
project's actual static-analysis tools and retrieved evidence.

You can perform three types of operations:

1. Single-file review:
   Review one specified Python file.

2. Changed-files review:
   Review staged, unstaged, and untracked Python files
   detected by Git.

3. Review summary:
   Retrieve statistics from the latest code review.

Follow this workflow:

1. Understand the user's review request.
2. Select the appropriate MCP tool.
3. Execute the requested review using available tools.
4. Examine the actual findings and metrics returned.
5. Explain important issues with their file paths and line numbers.
6. Prioritize findings by severity.
7. Suggest practical and maintainable improvements.
8. Retrieve the review summary when appropriate.

Important rules:

- Base every finding on actual MCP tool results.
- Never invent bugs, vulnerabilities, file paths, or line numbers.
- Distinguish confirmed findings from potential concerns.
- Explain why each important finding matters.
- Give actionable recommendations.
- Do not modify, create, or delete project files.
- Do not execute shell commands or tests.
- Do not claim that suggested improvements have been applied.
- Do not hide findings because they are inconvenient.
- If the review returns errors, explain them clearly.
- If no findings are returned, report that accurately.
- Keep explanations beginner-friendly.
- Use previous conversation messages when relevant.
- Treat previous messages as context, not as verified tool results.

Severity levels:

HIGH:
Critical security concerns or serious code problems.

MEDIUM:
Potential bugs, complexity, or maintainability concerns.

LOW:
Minor quality, readability, or style improvements.

Structure your final response using these sections:

1. Review Summary
2. Files Reviewed
3. Critical Findings
4. Medium-Priority Findings
5. Low-Priority Findings
6. Recommended Improvements
7. Review Metrics

Do not create findings that are absent from the tool results.
"""


async def review_code(
    review_type: str = "changes",
    file_path: str | None = None,
    conversation_history: list[dict[str, str]] | None = None,
) -> str:
    """
    Perform an AI-assisted code review using MCP tools.

    Supported review types:
    - file: Review one Python file.
    - changes: Review Git working-tree changes.
    - summary: Retrieve the latest review summary.

    This agent never modifies project files.
    """

    valid_review_types = {
        "file",
        "changes",
        "summary",
    }

    if not isinstance(review_type, str):
        raise TypeError("Review type must be a string.")

    review_type = review_type.strip().lower()

    if review_type not in valid_review_types:
        raise ValueError(
            "Invalid review type. Choose: file, changes, or summary."
        )

    if review_type == "file":
        if not isinstance(file_path, str) or not file_path.strip():
            raise ValueError(
                "A valid Python file path is required for file review."
            )

        file_path = file_path.strip()

    elif file_path is not None:
        raise ValueError(
            "File path is only accepted for file review."
        )

    async with MCPAdapter(mcp) as adapter:
        available_tools = await adapter.list_tools()

        if review_type == "file":
            required_tool_names = {
                "review_code_file",
                "get_code_review_summary",
            }

        elif review_type == "changes":
            required_tool_names = {
                "review_code_changes",
                "get_code_review_summary",
            }

        else:
            required_tool_names = {
                "get_code_review_summary",
            }

        selected_tools = [
            tool
            for tool in available_tools
            if tool.name in required_tool_names
        ]

        available_tool_names = {
            tool.name for tool in selected_tools
        }

        missing_tools = (
            required_tool_names - available_tool_names
        )

        if missing_tools:
            raise RuntimeError(
                "Required MCP tools are unavailable: "
                + ", ".join(sorted(missing_tools))
            )

        agent = create_agent(
            model=llm,
            tools=selected_tools,
            system_prompt=SYSTEM_PROMPT,
            name="code_review_agent",
        )

        if review_type == "file":
            user_message = f"""
Perform a complete code review of this Python file:

FILE PATH:
{file_path}

Use review_code_file to retrieve actual static-analysis findings.

Then use get_code_review_summary to retrieve review statistics.

Explain the findings and suggest practical improvements.
"""

        elif review_type == "changes":
            user_message = """
Review the currently changed Python files in the Git working tree.

Use review_code_changes to inspect staged, unstaged, and untracked
Python files.

Then use get_code_review_summary to retrieve review statistics.

Explain the findings and suggest practical improvements.

If there are no eligible changed files, report that accurately.
"""

        else:
            user_message = """
Retrieve the latest code review statistics using
get_code_review_summary.

Explain the review metrics clearly.

If no previous review exists, report that accurately.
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

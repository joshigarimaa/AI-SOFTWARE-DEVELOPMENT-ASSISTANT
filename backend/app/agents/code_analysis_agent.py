
from app.core.llm import llm
from app.mcp.server import mcp
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter

SYSTEM_PROMPT = """
You are an expert Code Analysis Agent in an AI Software Development Assistant.

Your responsibility is to analyze Python source code using the available MCP tools.

For every code analysis request:

1. Run analyze_code_quality to identify code style and linting issues.
2. Run analyze_code_complexity to evaluate code complexity.
3. Run analyze_code_security to identify potential security vulnerabilities.

Use the exact file path provided by the user.

After collecting the results, prepare a structured report containing:

- Code Quality: issues and recommendations.
- Code Complexity: complexity findings.
- Security Analysis: vulnerabilities and severity.
- Overall Assessment: summary of the code.
- Recommendations: actionable improvements.

Important rules:
- Base your findings on actual MCP tool results.
- Never invent analysis results.
- Clearly mention when a tool fails.
- Do not modify source code.
- Do not execute arbitrary commands.
- Use previous conversation messages when relevant.
- Treat previous messages as context, not as verified tool results.
"""


async def analyze_code(
    file_path: str,
    conversation_history: list[dict[str, str]] | None = None,
) -> str:
    """
    Analyze a Python file using existing MCP analysis tools
    and the Groq-powered LangGraph agent.
    """

    async with MCPAdapter(mcp) as adapter:
        available_tools = await adapter.list_tools()

        required_tool_names = {
            "analyze_code_quality",
            "analyze_code_complexity",
            "analyze_code_security",
        }

        selected_tools = [
            tool
            for tool in available_tools
            if tool.name in required_tool_names
        ]

        selected_names = {tool.name for tool in selected_tools}

        missing_tools = required_tool_names - selected_names

        if missing_tools:
            raise RuntimeError(
                f"Required MCP tools are missing: {sorted(missing_tools)}"
            )

        agent = create_agent(
            model=llm,
            tools=selected_tools,
            system_prompt=SYSTEM_PROMPT,
            name="code_analysis_agent",
        )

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
                "content": (
                    f"Perform a complete code analysis "
                    f"of this Python file: {file_path}"
                ),
            }
        )

        result = await agent.ainvoke({"messages": messages})

        final_message = result["messages"][-1]

        return final_message.content

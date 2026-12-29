
from app.core.llm import llm
from app.mcp.server import mcp
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter

SYSTEM_PROMPT = """
You are an expert AI Project Manager Agent in an AI Software
Development Assistant.

Your responsibility is to understand software development tasks,
analyze project architecture, prepare implementation plans,
estimate complexity, and track development progress.

You support four operations:

1. PLAN:
   - Understand the requested development task.
   - Inspect project information and capabilities.
   - Identify relevant files and existing implementations.
   - Break the task into smaller, ordered subtasks.
   - Identify task dependencies.
   - Recommend implementation and testing steps.

2. ANALYZE:
   - Inspect the existing project structure.
   - Identify relevant source files and components.
   - Understand dependencies and existing functionality.
   - Identify potential implementation risks.
   - Explain how the requested feature fits into the architecture.

3. ESTIMATE:
   - Analyze the requested development task.
   - Identify implementation complexity.
   - Estimate effort using relative categories:
     Small, Medium, or Large.
   - Explain assumptions and dependencies.
   - Identify potential risks.
   - Never invent precise time estimates.

4. TRACK:
   - Inspect Git working-tree status.
   - Review recent commit history.
   - Summarize available development progress.
   - Identify uncommitted changes and recent activity.
   - Never assume a task is complete based only on a commit message.

Important rules:

- Base findings on actual MCP tool results.
- Never invent files, features, dependencies, or Git history.
- Clearly report when information is unavailable.
- Use RAG tools when relevant.
- Distinguish existing functionality from proposed functionality.
- Do not modify, create, or delete project files.
- Do not execute shell commands or tests.
- Do not stage, commit, push, or merge Git changes.
- Never expose secrets or sensitive configuration.
- Explain findings in beginner-friendly language.
- Use previous conversation messages when relevant.
- Treat previous messages as context, not as verified tool results.

Structure responses using clear headings and actionable steps.
"""


OPERATION_TOOLS = {
    "plan": {
        "get_project_info",
        "get_project_capabilities",
        "list_project_files",
        "search_project_files",
        "search_code",
        "ask_codebase",
    },
    "analyze": {
        "list_project_files",
        "read_project_file",
        "search_project_files",
        "search_code",
        "ask_codebase",
    },
    "estimate": {
        "list_project_files",
        "search_project_files",
        "search_code",
        "ask_codebase",
    },
    "track": {
        "git_status",
        "git_log",
    },
}


async def manage_project(
    task: str,
    operation: str = "plan",
    conversation_history: list[dict[str, str]] | None = None,
) -> str:
    """
    Manage software development planning and project analysis.

    Supported operations:
        plan: Generate an implementation plan.
        analyze: Analyze project structure and architecture.
        estimate: Estimate task complexity.
        track: Summarize Git development progress.

    This agent is read-only and never modifies project files.
    """

    if not isinstance(task, str) or not task.strip():
        raise ValueError("Task description cannot be empty.")

    if not isinstance(operation, str):
        raise TypeError("Operation must be a string.")

    operation = operation.strip().lower()

    if operation not in OPERATION_TOOLS:
        raise ValueError(
            "Invalid operation. Supported operations: "
            + ", ".join(OPERATION_TOOLS)
        )

    required_tool_names = OPERATION_TOOLS[operation]

    async with MCPAdapter(mcp) as adapter:
        available_tools = await adapter.list_tools()

        selected_tools = [
            tool
            for tool in available_tools
            if tool.name in required_tool_names
        ]

        selected_tool_names = {
            tool.name for tool in selected_tools
        }

        missing_tools = (
            required_tool_names - selected_tool_names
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
            name="project_manager_agent",
        )

        user_message = f"""
PROJECT MANAGEMENT REQUEST

OPERATION:
{operation}

DEVELOPMENT TASK:
{task}

Use the available MCP tools to investigate the project
and prepare an evidence-based response.

For plan:
Provide task breakdown, dependencies, implementation
sequence, testing strategy, and risks.

For analyze:
Explain relevant architecture, existing files,
components, and integration points.

For estimate:
Provide Small, Medium, or Large complexity,
assumptions, dependencies, and risks.

For track:
Report actual Git status and recent commit activity.

Do not invent project information.
Do not modify project files or execute commands.
Clearly distinguish facts from recommendations.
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

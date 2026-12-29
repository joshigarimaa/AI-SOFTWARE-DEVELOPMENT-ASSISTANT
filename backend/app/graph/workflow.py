
from app.agents.code_analysis_agent import analyze_code
from app.agents.code_review_agent import review_code
from app.agents.debugging_agent import debug_error
from app.agents.documentation_agent import generate_documentation
from app.agents.project_manager_agent import manage_project
from app.agents.testing_agent import analyze_tests
from app.graph.state import AgentState
from langgraph.graph import END, START, StateGraph


def validate_file_path(state: AgentState) -> str:
    """Validate and return the required file path."""
    file_path = state.get("file_path")

    if not file_path or not file_path.strip():
        raise ValueError("A valid file_path is required for this operation.")

    return file_path


async def code_analysis_node(state: AgentState) -> dict:
    """Execute the code analysis agent."""
    try:
        result = await analyze_code(
            file_path=validate_file_path(state),
            conversation_history=state.get("conversation_history", []),
        )
        return {"result": result, "status": "completed", "error": None}
    except Exception as exc:  # noqa: BLE001
        return {"result": None, "status": "failed", "error": str(exc)}


async def debugging_node(state: AgentState) -> dict:
    """Execute the debugging agent."""
    try:
        error_message = state.get("error_message") or state.get("task")

        if not error_message or not error_message.strip():
            raise ValueError("An error message or task is required.")

        result = await debug_error(
            error_message=error_message,
            run_tests=state.get("run_tests", False),
            test_path=state.get("test_path") or ".",
            conversation_history=state.get("conversation_history", []),
        )
        return {"result": result, "status": "completed", "error": None}
    except Exception as exc:  # noqa: BLE001
        return {"result": None, "status": "failed", "error": str(exc)}


async def testing_node(state: AgentState) -> dict:
    """Execute the testing agent."""
    try:
        result = await analyze_tests(
            file_path=validate_file_path(state),
            run_tests=state.get("run_tests", False),
            test_path=state.get("test_path") or ".",
            conversation_history=state.get("conversation_history", []),
        )
        return {"result": result, "status": "completed", "error": None}
    except Exception as exc:  # noqa: BLE001
        return {"result": None, "status": "failed", "error": str(exc)}


async def code_review_node(state: AgentState) -> dict:
    """Execute the code review agent."""
    try:
        result = await review_code(
            review_type=state.get("operation") or "changes",
            file_path=state.get("file_path"),
            conversation_history=state.get("conversation_history", []),
        )
        return {"result": result, "status": "completed", "error": None}
    except Exception as exc:  # noqa: BLE001
        return {"result": None, "status": "failed", "error": str(exc)}


async def documentation_node(state: AgentState) -> dict:
    """Execute the documentation agent."""
    try:
        result = await generate_documentation(
            operation=state.get("operation") or "explain",
            file_path=state.get("file_path"),
            conversation_history=state.get("conversation_history", []),
        )
        return {"result": result, "status": "completed", "error": None}
    except Exception as exc:  # noqa: BLE001
        return {"result": None, "status": "failed", "error": str(exc)}


async def project_manager_node(state: AgentState) -> dict:
    """Execute the project manager agent."""
    try:
        task = state.get("task")

        if not task or not task.strip():
            raise ValueError("A project management task is required.")

        result = await manage_project(
            task=task,
            operation=state.get("operation") or "plan",
            conversation_history=state.get("conversation_history", []),
        )
        return {"result": result, "status": "completed", "error": None}
    except Exception as exc:  # noqa: BLE001
        return {"result": None, "status": "failed", "error": str(exc)}


def route_agent(state: AgentState) -> str:
    """Select an agent based on the requested agent type."""
    return state["agent_type"]


def build_agent_graph():
    """Build and compile the multi-agent LangGraph workflow."""
    graph = StateGraph(AgentState)

    graph.add_node("code_analysis", code_analysis_node)
    graph.add_node("debugging", debugging_node)
    graph.add_node("testing", testing_node)
    graph.add_node("code_review", code_review_node)
    graph.add_node("documentation", documentation_node)
    graph.add_node("project_manager", project_manager_node)

    graph.add_conditional_edges(
        START,
        route_agent,
        {
            "code_analysis": "code_analysis",
            "debugging": "debugging",
            "testing": "testing",
            "code_review": "code_review",
            "documentation": "documentation",
            "project_manager": "project_manager",
        },
    )

    for node_name in (
        "code_analysis",
        "debugging",
        "testing",
        "code_review",
        "documentation",
        "project_manager",
    ):
        graph.add_edge(node_name, END)

    return graph.compile()


agent_graph = build_agent_graph()

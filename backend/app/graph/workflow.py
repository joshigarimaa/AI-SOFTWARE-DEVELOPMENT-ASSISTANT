
import asyncio

from app.agents.code_analysis_agent import analyze_code
from app.agents.code_review_agent import review_code
from app.agents.debugging_agent import debug_error
from app.agents.documentation_agent import generate_documentation
from app.agents.project_manager_agent import manage_project
from app.agents.testing_agent import analyze_tests
from app.graph.state import AgentState
from app.mcp.test_execution import _validate_test_path, run_pytest
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt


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
    """Execute the read-only debugging agent."""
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
    """Execute the read-only testing agent."""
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


def route_after_agent(state: AgentState) -> str:
    """Route requested test execution through human approval."""
    if state.get("status") != "completed":
        return "end"

    if (
        state["agent_type"] in ("testing", "debugging")
        and state.get("run_tests", False)
    ):
        return "approval"

    return "end"


def request_test_approval_node(state: AgentState) -> dict:
    """
    Pause the workflow until the API resumes it with a persisted decision.

    The API creates the database approval using the interrupt proposal.
    """
    test_path = _validate_test_path(state.get("test_path") or ".")

    proposal = {
        "action_type": "run_tests",
        "title": "Approve test execution",
        "description": (
            "The agent has completed its analysis and requests permission "
            "to execute the specified backend tests."
        ),
        "test_path": test_path,
    }

    decision = interrupt(proposal)

    if not isinstance(decision, dict):
        raise TypeError("Approval resume data must be a dictionary.")

    approval_id = decision.get("approval_id")
    approval_status = decision.get("status")

    if (
        not isinstance(approval_id, int)
        or isinstance(approval_id, bool)
        or approval_id < 1
    ):
        raise ValueError("Invalid approval ID.")

    if approval_status not in ("approved", "rejected", "expired"):
        raise ValueError("Invalid approval decision.")

    return {
        "approval_id": approval_id,
        "approval_status": approval_status,
    }


def route_after_approval(state: AgentState) -> str:
    """Execute tests only after an approved decision."""
    if state.get("approval_status") == "approved":
        return "execute"

    return "reject"


async def execute_approved_tests_node(state: AgentState) -> dict:
    """Execute only the test path captured before the approval interrupt."""
    try:
        test_path = _validate_test_path(state.get("test_path") or ".")

        result = await asyncio.to_thread(run_pytest, test_path)

        if result["status"] == "passed":
            status = "completed"
            error = None
        else:
            status = "failed"
            error = result.get("error") or (
                "Approved test execution did not complete successfully."
            )

        return {
            "test_execution_result": result,
            "result": (
                f"{state.get('result') or ''}\n\n"
                f"Approved test execution result:\n{result}"
            ),
            "status": status,
            "error": error,
        }

    except Exception as exc:  # noqa: BLE001
        return {
            "test_execution_result": None,
            "status": "failed",
            "error": str(exc),
        }


def reject_test_execution_node(state: AgentState) -> dict:
    """Stop execution when approval is rejected or expired."""
    approval_status = state.get("approval_status")

    return {
        "status": "rejected",
        "test_execution_result": None,
        "error": (
            f"Test execution was not performed because approval was "
            f"{approval_status}."
        ),
    }


def build_agent_graph(checkpointer=None):
    """Build and compile the multi-agent LangGraph workflow."""
    graph = StateGraph(AgentState)

    graph.add_node("code_analysis", code_analysis_node)
    graph.add_node("debugging", debugging_node)
    graph.add_node("testing", testing_node)
    graph.add_node("code_review", code_review_node)
    graph.add_node("documentation", documentation_node)
    graph.add_node("project_manager", project_manager_node)

    graph.add_node("request_test_approval", request_test_approval_node)
    graph.add_node("execute_approved_tests", execute_approved_tests_node)
    graph.add_node("reject_test_execution", reject_test_execution_node)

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
    ):
        graph.add_conditional_edges(
            node_name,
            route_after_agent,
            {
                "approval": "request_test_approval",
                "end": END,
            },
        )

    for node_name in (
        "code_review",
        "documentation",
        "project_manager",
    ):
        graph.add_edge(node_name, END)

    graph.add_conditional_edges(
        "request_test_approval",
        route_after_approval,
        {
            "execute": "execute_approved_tests",
            "reject": "reject_test_execution",
        },
    )

    graph.add_edge("execute_approved_tests", END)
    graph.add_edge("reject_test_execution", END)

    return graph.compile(checkpointer=checkpointer)


agent_graph = build_agent_graph()

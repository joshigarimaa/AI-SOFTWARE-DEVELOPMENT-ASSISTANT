
from datetime import UTC, datetime, timedelta

from app.core.permissions import require_permission
from app.database.session import get_db
from app.graph.workflow import agent_graph
from app.mcp.test_execution import _validate_test_path
from app.schemas.agent import AgentExecutionRequest
from app.schemas.agent_execution import (
    AgentExecutionCreate,
    AgentExecutionResponse,
    AgentExecutionUpdate,
)
from app.schemas.approval import ApprovalRequestCreate
from app.services import (
    agent_execution_service,
    approval_service,
    conversation_memory_service,
)
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

router = APIRouter(
    prefix="/agents",
    tags=["AI Agents"],
)


def get_interrupt_proposal(result: dict) -> dict | None:
    """Extract and validate the first LangGraph interrupt proposal."""

    interrupts = result.get("__interrupt__")

    if not interrupts:
        return None

    interrupt_value = interrupts[0].value

    if not isinstance(interrupt_value, dict):
        raise TypeError(
            "Invalid approval proposal returned by the agent."
        )

    if interrupt_value.get("action_type") != "run_tests":
        raise ValueError(
            "Unsupported approval action requested."
        )

    test_path = _validate_test_path(
        interrupt_value.get("test_path") or "."
    )

    return {
        "action_type": "run_tests",
        "title": "Approve test execution",
        "description": (
            "The agent has completed its analysis and requests permission "
            "to execute the specified backend tests."
        ),
        "action_payload": {"test_path": test_path},
    }


@router.post(
    "/execute",
    response_model=AgentExecutionResponse,
    status_code=status.HTTP_200_OK,
)
async def execute_agent(
    request: AgentExecutionRequest,
    http_request: Request,
    current_user=Depends(
        require_permission("execute_agents")
    ),
    db: Session = Depends(get_db),
):
    """Execute an AI agent with authenticated conversation ownership."""

    # Step 1: Create or validate the conversation.
    try:
        if request.conversation_id is None:
            conversation = (
                conversation_memory_service.create_new_conversation(
                    db,
                    title=request.task[:255],
                    user_id=str(current_user.id),
                )
            )

        else:
            conversation = (
                conversation_memory_service.get_active_conversation(
                    db,
                    request.conversation_id,
                )
            )

            # Prevent access to another user's conversation.
            if (
                conversation.user_id is None
                or str(conversation.user_id) != str(current_user.id)
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=(
                        "You do not have permission to access "
                        "this conversation."
                    ),
                )

    except ValueError as exc:
        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
                if "not found" in str(exc).lower()
                else status.HTTP_409_CONFLICT
            ),
            detail=str(exc),
        ) from exc

    conversation_id = conversation.id

    # Step 2: Retrieve history and save the current user message.
    try:
        conversation_history = (
            conversation_memory_service.get_conversation_history(
                db,
                conversation_id,
                limit=10,
            )
        )

        conversation_memory_service.save_conversation_message(
            db,
            conversation_id,
            role="user",
            content=request.task,
        )

    except Exception as exc:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to prepare conversation memory.",
        ) from exc

    # Step 3: Create execution history.
    started_at = datetime.now(UTC)

    try:
        execution = agent_execution_service.create_agent_execution(
            db,
            AgentExecutionCreate(
                conversation_id=conversation_id,
                agent_name=request.agent_type,
                task=request.task,
                status="running",
                input_data=request.model_dump_json(),
                started_at=started_at,
            ),
        )

    except Exception as exc:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create agent execution history.",
        ) from exc

    try:
        # Step 4: Prepare the LangGraph input.
        agent_state = request.model_dump(
            exclude={"conversation_id"}
        )

        agent_state["conversation_history"] = conversation_history

        # Preserve module-level graph compatibility for unit tests.
        graph = (
            getattr(
                http_request.app.state,
                "agent_graph",
                None,
            )
            or agent_graph
        )

        config = {
            "configurable": {
                "thread_id": f"agent-execution-{execution.id}"
            }
        }

        result = await graph.ainvoke(
            agent_state,
            config=config,
        )

        # Step 5: Handle a pending human approval.
        proposal = get_interrupt_proposal(result)

        if proposal is not None:
            approval = approval_service.create_approval_request(
                db,
                ApprovalRequestCreate(
                    execution_id=execution.id,
                    requested_by=current_user.username,
                    action_type=proposal["action_type"],
                    title=proposal["title"],
                    description=proposal["description"],
                    action_payload=proposal["action_payload"],
                    expires_at=(
                        datetime.now(UTC) + timedelta(minutes=30)
                    ),
                ),
            )

            pending_message = (
                "Agent analysis is complete. Test execution is waiting "
                f"for human approval. Approval ID: {approval.id}."
            )

            updated_execution = (
                agent_execution_service.update_agent_execution(
                    db,
                    execution.id,
                    AgentExecutionUpdate(
                        status="awaiting_approval",
                        output_data=pending_message,
                        error_message=None,
                        completed_at=None,
                    ),
                )
            )

            if not updated_execution:
                raise RuntimeError(
                    "Unable to update execution with pending approval."
                )

            return AgentExecutionResponse.model_validate(
                updated_execution
            ).model_copy(
                update={"approval_id": approval.id}
            )

        # Step 6: Handle normal completion or agent failure.
        completed_at = datetime.now(UTC)

        execution_status = result.get("status", "failed")
        assistant_response = result.get("result")

        if (
            execution_status == "completed"
            and assistant_response
        ):
            conversation_memory_service.save_conversation_message(
                db,
                conversation_id,
                role="assistant",
                content=assistant_response,
            )

        updated_execution = (
            agent_execution_service.update_agent_execution(
                db,
                execution.id,
                AgentExecutionUpdate(
                    status=execution_status,
                    output_data=assistant_response,
                    error_message=result.get("error"),
                    completed_at=completed_at,
                ),
            )
        )

        if not updated_execution:
            raise RuntimeError(
                "Agent execution history could not be updated."
            )

        return updated_execution

    except Exception as exc:
        db.rollback()

        failed_execution = (
            agent_execution_service.update_agent_execution(
                db,
                execution.id,
                AgentExecutionUpdate(
                    status="failed",
                    error_message=str(exc),
                    completed_at=datetime.now(UTC),
                ),
            )
        )

        if not failed_execution:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=(
                    "Agent execution failed and its history "
                    "could not be updated."
                ),
            ) from exc

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "message": "Agent execution failed.",
                "execution_id": execution.id,
            },
        ) from exc

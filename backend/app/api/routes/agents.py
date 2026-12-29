
from datetime import UTC, datetime

from app.database.session import get_db
from app.graph.workflow import agent_graph
from app.schemas.agent import AgentExecutionRequest
from app.schemas.agent_execution import (
    AgentExecutionCreate,
    AgentExecutionResponse,
    AgentExecutionUpdate,
)
from app.services import (
    agent_execution_service,
    conversation_memory_service,
)
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

router = APIRouter(
    prefix="/agents",
    tags=["AI Agents"],
)


@router.post(
    "/execute",
    response_model=AgentExecutionResponse,
    status_code=status.HTTP_200_OK,
)
async def execute_agent(
    request: AgentExecutionRequest,
    db: Session = Depends(get_db),
):
    """Execute an AI agent with persistent conversation memory."""

    # Step 1: Create or validate the conversation.
    try:
        if request.conversation_id is None:
            conversation = (
                conversation_memory_service.create_new_conversation(
                    db,
                    title=request.task[:255],
                )
            )
        else:
            conversation = (
                conversation_memory_service.get_active_conversation(
                    db,
                    request.conversation_id,
                )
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

    # Step 2: Retrieve previous conversation history.
    try:
        conversation_history = (
            conversation_memory_service.get_conversation_history(
                db,
                conversation_id,
                limit=10,
            )
        )

        # Step 3: Save the current user message.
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

    # Step 4: Create agent execution history.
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
        # Step 5: Pass previous messages to LangGraph.
        agent_state = request.model_dump(
            exclude={"conversation_id"}
        )

        agent_state["conversation_history"] = conversation_history

        result = await agent_graph.ainvoke(agent_state)

        completed_at = datetime.now(UTC)
        execution_status = result.get("status", "failed")
        assistant_response = result.get("result")

        # Step 6: Save assistant response only after successful execution.
        if execution_status == "completed" and assistant_response:
            conversation_memory_service.save_conversation_message(
                db,
                conversation_id,
                role="assistant",
                content=assistant_response,
            )

        # Step 7: Update agent execution history.
        execution_update = AgentExecutionUpdate(
            status=execution_status,
            output_data=assistant_response,
            error_message=result.get("error"),
            completed_at=completed_at,
        )

        updated_execution = (
            agent_execution_service.update_agent_execution(
                db,
                execution.id,
                execution_update,
            )
        )

        if not updated_execution:
            raise RuntimeError(
                "Agent execution history could not be updated."
            )

        return updated_execution

    except Exception as exc:
        db.rollback()

        failed_execution = agent_execution_service.update_agent_execution(
            db,
            execution.id,
            AgentExecutionUpdate(
                status="failed",
                error_message=str(exc),
                completed_at=datetime.now(UTC),
            ),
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

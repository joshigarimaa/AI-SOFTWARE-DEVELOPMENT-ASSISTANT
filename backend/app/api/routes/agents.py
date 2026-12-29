
from datetime import UTC, datetime

from app.database.session import get_db
from app.graph.workflow import agent_graph
from app.schemas.agent import AgentExecutionRequest
from app.schemas.agent_execution import (
    AgentExecutionCreate,
    AgentExecutionResponse,
    AgentExecutionUpdate,
)
from app.services import agent_execution_service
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
    """Execute an AI agent through LangGraph and save its execution history."""

    started_at = datetime.now(UTC)

    execution = agent_execution_service.create_agent_execution(
        db,
        AgentExecutionCreate(
            conversation_id=request.conversation_id,
            agent_name=request.agent_type,
            task=request.task,
            status="running",
            input_data=request.model_dump_json(),
            started_at=started_at,
        ),
    )

    try:
        agent_state = request.model_dump(exclude={"conversation_id"})

        result = await agent_graph.ainvoke(agent_state)

        completed_at = datetime.now(UTC)

        execution_update = AgentExecutionUpdate(
            status=result.get("status", "failed"),
            output_data=result.get("result"),
            error_message=result.get("error"),
            completed_at=completed_at,
        )

        updated_execution = agent_execution_service.update_agent_execution(
            db,
            execution.id,
            execution_update,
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
                detail="Agent execution failed and its history could not be updated.",
            ) from exc

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "message": "Agent execution failed.",
                "execution_id": execution.id,
            },
        ) from exc

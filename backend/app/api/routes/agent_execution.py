from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.agent_execution import (
    AgentExecutionCreate,
    AgentExecutionUpdate,
    AgentExecutionResponse
)
from app.services import agent_execution_service


router = APIRouter(
    prefix="/agent-executions",
    tags=["Agent Executions"]
)


# POST /
@router.post(
    "/",
    response_model=AgentExecutionResponse,
    status_code=status.HTTP_201_CREATED
)
def create_agent_execution(
    execution: AgentExecutionCreate,
    db: Session = Depends(get_db)
):
    return agent_execution_service.create_agent_execution(db, execution)


# GET /
@router.get("/", response_model=list[AgentExecutionResponse])
def get_all_agent_executions(db: Session = Depends(get_db)):
    return agent_execution_service.get_all_agent_executions(db)


# GET /conversation/{conversation_id}
@router.get(
    "/conversation/{conversation_id}",
    response_model=list[AgentExecutionResponse]
)
def get_executions_by_conversation(
    conversation_id: int,
    db: Session = Depends(get_db)
):
    return agent_execution_service.get_executions_by_conversation(
        db,
        conversation_id
    )


# GET /{execution_id}
@router.get("/{execution_id}", response_model=AgentExecutionResponse)
def get_agent_execution(
    execution_id: int,
    db: Session = Depends(get_db)
):
    execution = agent_execution_service.get_agent_execution(
        db,
        execution_id
    )

    if not execution:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent execution not found"
        )

    return execution


# PUT /{execution_id}
@router.put("/{execution_id}", response_model=AgentExecutionResponse)
def update_agent_execution(
    execution_id: int,
    execution: AgentExecutionUpdate,
    db: Session = Depends(get_db)
):
    updated_execution = agent_execution_service.update_agent_execution(
        db,
        execution_id,
        execution
    )

    if not updated_execution:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent execution not found"
        )

    return updated_execution


# DELETE /{execution_id}
@router.delete("/{execution_id}")
def delete_agent_execution(
    execution_id: int,
    db: Session = Depends(get_db)
):
    deleted_execution = agent_execution_service.delete_agent_execution(
        db,
        execution_id
    )

    if not deleted_execution:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent execution not found"
        )

    return {"message": "Agent execution deleted successfully"}
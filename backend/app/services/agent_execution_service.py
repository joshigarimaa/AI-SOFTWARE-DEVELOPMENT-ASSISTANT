from sqlalchemy.orm import Session

from app.database.models.agent_execution import AgentExecution
from app.schemas.agent_execution import (
    AgentExecutionCreate,
    AgentExecutionUpdate
)


# Create an agent execution
def create_agent_execution(
    db: Session,
    execution: AgentExecutionCreate
):
    db_execution = AgentExecution(**execution.model_dump())

    db.add(db_execution)
    db.commit()
    db.refresh(db_execution)

    return db_execution


# Get an agent execution by ID
def get_agent_execution(db: Session, execution_id: int):
    return (
        db.query(AgentExecution)
        .filter(AgentExecution.id == execution_id)
        .first()
    )


# Get all agent executions
def get_all_agent_executions(db: Session):
    return db.query(AgentExecution).all()


# Get executions by conversation ID
def get_executions_by_conversation(
    db: Session,
    conversation_id: int
):
    return (
        db.query(AgentExecution)
        .filter(AgentExecution.conversation_id == conversation_id)
        .all()
    )


# Update an agent execution
def update_agent_execution(
    db: Session,
    execution_id: int,
    execution_data: AgentExecutionUpdate
):
    db_execution = get_agent_execution(db, execution_id)

    if not db_execution:
        return None

    update_data = execution_data.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        setattr(db_execution, key, value)

    db.commit()
    db.refresh(db_execution)

    return db_execution


# Delete an agent execution
def delete_agent_execution(db: Session, execution_id: int):
    db_execution = get_agent_execution(db, execution_id)

    if not db_execution:
        return None

    db.delete(db_execution)
    db.commit()

    return db_execution
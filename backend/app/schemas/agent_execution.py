
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AgentExecutionCreate(BaseModel):
    conversation_id: int | None = None
    agent_name: str
    task: str
    status: str = "pending"
    input_data: str | None = None
    output_data: str | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None


class AgentExecutionUpdate(BaseModel):
    conversation_id: int | None = None
    agent_name: str | None = None
    task: str | None = None
    status: str | None = None
    input_data: str | None = None
    output_data: str | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None


class AgentExecutionResponse(BaseModel):
    id: int
    conversation_id: int | None = None
    agent_name: str
    task: str
    status: str
    input_data: str | None = None
    output_data: str | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime | None = None

    # Human-in-the-loop approval reference.
    # This is response metadata, not a database column.
    approval_id: int | None = None

    model_config = ConfigDict(from_attributes=True)

from datetime import datetime

from pydantic import BaseModel, ConfigDict


# Schema for creating an agent execution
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


# Schema for updating an agent execution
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


# Schema for agent execution response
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

    model_config = ConfigDict(from_attributes=True)
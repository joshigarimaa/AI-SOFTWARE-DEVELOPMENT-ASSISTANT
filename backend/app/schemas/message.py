from datetime import datetime

from pydantic import BaseModel, ConfigDict


# Schema for creating a message
class MessageCreate(BaseModel):
    conversation_id: int
    role: str
    content: str


# Schema for updating a message
class MessageUpdate(BaseModel):
    role: str | None = None
    content: str | None = None


# Schema for message response
class MessageResponse(BaseModel):
    id: int
    conversation_id: int
    role: str
    content: str
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
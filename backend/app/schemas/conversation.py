from datetime import datetime

from pydantic import BaseModel, ConfigDict


# Schema for creating a conversation
class ConversationCreate(BaseModel):

    title: str | None = None
    user_id: str | None = None
    is_active: bool = True


# Schema for updating a conversation
class ConversationUpdate(BaseModel):

    title: str | None = None
    user_id: str | None = None
    is_active: bool | None = None


# Schema for conversation response
class ConversationResponse(BaseModel):

    id: int
    title: str | None = None
    user_id: str | None = None
    is_active: bool
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
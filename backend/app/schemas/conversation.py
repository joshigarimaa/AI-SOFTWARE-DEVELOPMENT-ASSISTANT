from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


# Schema for creating a conversation
class ConversationCreate(BaseModel):

    title: Optional[str] = None
    user_id: Optional[str] = None
    is_active: bool = True


# Schema for updating a conversation
class ConversationUpdate(BaseModel):

    title: Optional[str] = None
    user_id: Optional[str] = None
    is_active: Optional[bool] = None


# Schema for conversation response
class ConversationResponse(BaseModel):

    id: int
    title: Optional[str] = None
    user_id: Optional[str] = None
    is_active: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
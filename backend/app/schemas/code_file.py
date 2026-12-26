
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


# Schema for creating a code file
class CodeFileCreate(BaseModel):

    repository_id: int
    file_path: str
    file_name: str
    file_extension: Optional[str] = None
    language: Optional[str] = None
    file_size: Optional[int] = None
    content_hash: Optional[str] = None


# Schema for updating a code file
class CodeFileUpdate(BaseModel):

    file_path: Optional[str] = None
    file_name: Optional[str] = None
    file_extension: Optional[str] = None
    language: Optional[str] = None
    file_size: Optional[int] = None
    content_hash: Optional[str] = None


# Schema for code file response
class CodeFileResponse(BaseModel):

    id: int
    repository_id: int
    file_path: str
    file_name: str
    file_extension: Optional[str] = None
    language: Optional[str] = None
    file_size: Optional[int] = None
    content_hash: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

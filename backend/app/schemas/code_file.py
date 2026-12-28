
from datetime import datetime

from pydantic import BaseModel, ConfigDict


# Schema for creating a code file
class CodeFileCreate(BaseModel):

    repository_id: int
    file_path: str
    file_name: str
    file_extension: str | None = None
    language: str | None = None
    file_size: int | None = None
    content_hash: str | None = None


# Schema for updating a code file
class CodeFileUpdate(BaseModel):

    file_path: str | None = None
    file_name: str | None = None
    file_extension: str | None = None
    language: str | None = None
    file_size: int | None = None
    content_hash: str | None = None


# Schema for code file response
class CodeFileResponse(BaseModel):

    id: int
    repository_id: int
    file_path: str
    file_name: str
    file_extension: str | None = None
    language: str | None = None
    file_size: int | None = None
    content_hash: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)

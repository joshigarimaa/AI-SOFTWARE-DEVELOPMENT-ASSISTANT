
from datetime import datetime

from pydantic import BaseModel, ConfigDict


# Schema for creating a document
class DocumentCreate(BaseModel):

    repository_id: int | None = None
    file_name: str
    file_path: str
    file_type: str | None = None
    file_size: int | None = None
    content_hash: str | None = None
    description: str | None = None


# Schema for updating a document
class DocumentUpdate(BaseModel):

    repository_id: int | None = None
    file_name: str | None = None
    file_path: str | None = None
    file_type: str | None = None
    file_size: int | None = None
    content_hash: str | None = None
    description: str | None = None


# Schema for document response
class DocumentResponse(BaseModel):

    id: int
    repository_id: int | None = None
    file_name: str
    file_path: str
    file_type: str | None = None
    file_size: int | None = None
    content_hash: str | None = None
    description: str | None = None
    uploaded_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


# Schema for creating a document
class DocumentCreate(BaseModel):

    repository_id: Optional[int] = None
    file_name: str
    file_path: str
    file_type: Optional[str] = None
    file_size: Optional[int] = None
    content_hash: Optional[str] = None
    description: Optional[str] = None


# Schema for updating a document
class DocumentUpdate(BaseModel):

    repository_id: Optional[int] = None
    file_name: Optional[str] = None
    file_path: Optional[str] = None
    file_type: Optional[str] = None
    file_size: Optional[int] = None
    content_hash: Optional[str] = None
    description: Optional[str] = None


# Schema for document response
class DocumentResponse(BaseModel):

    id: int
    repository_id: Optional[int] = None
    file_name: str
    file_path: str
    file_type: Optional[str] = None
    file_size: Optional[int] = None
    content_hash: Optional[str] = None
    description: Optional[str] = None
    uploaded_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

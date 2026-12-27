
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


# Schema for creating a repository
class RepositoryCreate(BaseModel):

    github_id: int
    name: str
    full_name: str
    description: Optional[str] = None
    html_url: str
    default_branch: Optional[str] = None
    is_private: bool = False
    owner: str


# Schema for updating a repository
class RepositoryUpdate(BaseModel):

    name: Optional[str] = None
    description: Optional[str] = None
    default_branch: Optional[str] = None
    is_private: Optional[bool] = None


# Schema for repository response
class RepositoryResponse(BaseModel):

    id: int
    github_id: int
    name: str
    full_name: str
    description: Optional[str] = None
    html_url: str
    default_branch: Optional[str] = None
    indexed_branch: Optional[str] = None
    is_private: bool
    owner: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


from datetime import datetime

from pydantic import BaseModel, ConfigDict


# Schema for creating a repository
class RepositoryCreate(BaseModel):

    github_id: int
    name: str
    full_name: str
    description: str | None = None
    html_url: str
    default_branch: str | None = None
    is_private: bool = False
    owner: str


# Schema for updating a repository
class RepositoryUpdate(BaseModel):

    name: str | None = None
    description: str | None = None
    default_branch: str | None = None
    is_private: bool | None = None


# Schema for repository response
class RepositoryResponse(BaseModel):

    id: int
    github_id: int
    name: str
    full_name: str
    description: str | None = None
    html_url: str
    default_branch: str | None = None
    indexed_branch: str | None = None
    is_private: bool
    owner: str
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)

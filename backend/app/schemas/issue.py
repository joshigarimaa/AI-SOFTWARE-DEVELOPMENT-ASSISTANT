
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


# Schema for creating an issue
class IssueCreate(BaseModel):

    repository_id: int
    github_issue_id: str
    issue_number: int
    title: str
    description: Optional[str] = None
    state: str
    html_url: str
    author: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


# Schema for updating an issue
class IssueUpdate(BaseModel):

    repository_id: Optional[int] = None
    github_issue_id: Optional[str] = None
    issue_number: Optional[int] = None
    title: Optional[str] = None
    description: Optional[str] = None
    state: Optional[str] = None
    html_url: Optional[str] = None
    author: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


# Schema for issue response
class IssueResponse(BaseModel):

    id: int
    repository_id: int
    github_issue_id: str
    issue_number: int
    title: str
    description: Optional[str] = None
    state: str
    html_url: str
    author: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    synced_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

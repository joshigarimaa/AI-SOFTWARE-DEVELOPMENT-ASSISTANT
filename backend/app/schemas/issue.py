
from datetime import datetime

from pydantic import BaseModel, ConfigDict


# Schema for creating an issue
class IssueCreate(BaseModel):

    repository_id: int
    github_issue_id: str
    issue_number: int
    title: str
    description: str | None = None
    state: str
    html_url: str
    author: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


# Schema for updating an issue
class IssueUpdate(BaseModel):

    repository_id: int | None = None
    github_issue_id: str | None = None
    issue_number: int | None = None
    title: str | None = None
    description: str | None = None
    state: str | None = None
    html_url: str | None = None
    author: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


# Schema for issue response
class IssueResponse(BaseModel):

    id: int
    repository_id: int
    github_issue_id: str
    issue_number: int
    title: str
    description: str | None = None
    state: str
    html_url: str
    author: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    synced_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)

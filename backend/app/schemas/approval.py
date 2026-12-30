
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ApprovalRequestCreate(BaseModel):
    """Schema for creating a human approval request."""

    model_config = ConfigDict(str_strip_whitespace=True)

    execution_id: int | None = Field(default=None, ge=1)
    requested_by: str = Field(min_length=1, max_length=100)
    action_type: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1)
    action_payload: dict[str, Any]
    expires_at: datetime | None = None


class ApprovalDecisionRequest(BaseModel):
    """Public API schema for an approval decision."""

    model_config = ConfigDict(str_strip_whitespace=True)

    decision: Literal["approved", "rejected"]
    decision_comment: str | None = None


class ApprovalDecision(BaseModel):
    """Internal schema including the authenticated decision-maker."""

    model_config = ConfigDict(str_strip_whitespace=True)

    decision: Literal["approved", "rejected"]
    decided_by: str = Field(min_length=1, max_length=100)
    decision_comment: str | None = None


class ApprovalResponse(BaseModel):
    """Schema for returning approval request details."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    execution_id: int | None
    requested_by: str
    action_type: str
    title: str
    description: str
    action_payload: dict[str, Any]
    status: Literal["pending", "approved", "rejected", "expired"]
    decided_by: str | None
    decision_comment: str | None
    expires_at: datetime | None
    decided_at: datetime | None
    created_at: datetime
    updated_at: datetime

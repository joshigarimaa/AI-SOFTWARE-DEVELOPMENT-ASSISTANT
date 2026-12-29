
from typing import Literal

from app.database.session import get_db
from app.schemas.approval import (
    ApprovalDecision,
    ApprovalRequestCreate,
    ApprovalResponse,
)
from app.services import approval_service
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

router = APIRouter(
    prefix="/approvals",
    tags=["Approvals"],
)


# POST /approvals/
@router.post(
    "/",
    response_model=ApprovalResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_approval(
    request_data: ApprovalRequestCreate,
    db: Session = Depends(get_db),
):
    try:
        return approval_service.create_approval_request(
            db,
            request_data,
        )
    except ValueError as exc:
        message = str(exc)

        if message == "Agent execution not found.":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=message,
            ) from exc

        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=message,
        ) from exc


# GET /approvals/
@router.get("/", response_model=list[ApprovalResponse])
def get_all_approvals(
    approval_status: Literal[
        "pending",
        "approved",
        "rejected",
        "expired",
    ] | None = Query(default=None, alias="status"),
    execution_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
):
    return approval_service.get_all_approval_requests(
        db,
        status=approval_status,
        execution_id=execution_id,
    )


# GET /approvals/{approval_id}
@router.get(
    "/{approval_id}",
    response_model=ApprovalResponse,
)
def get_approval(
    approval_id: int,
    db: Session = Depends(get_db),
):
    approval = approval_service.get_approval_request(
        db,
        approval_id,
    )

    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Approval request not found.",
        )

    return approval


# POST /approvals/{approval_id}/decision
@router.post(
    "/{approval_id}/decision",
    response_model=ApprovalResponse,
)
def decide_approval(
    approval_id: int,
    decision_data: ApprovalDecision,
    db: Session = Depends(get_db),
):
    try:
        return approval_service.decide_approval_request(
            db,
            approval_id,
            decision_data,
        )

    except ValueError as exc:
        message = str(exc)

        if message == "Approval request not found.":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=message,
            ) from exc

        if "has expired" in message:
            raise HTTPException(
                status_code=status.HTTP_410_GONE,
                detail=message,
            ) from exc

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=message,
        ) from exc

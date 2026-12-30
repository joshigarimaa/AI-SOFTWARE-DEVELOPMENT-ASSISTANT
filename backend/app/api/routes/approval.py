
from datetime import UTC, datetime
from typing import Literal

from app.api.routes.auth import get_current_user
from app.core.permissions import require_permission
from app.database.models.agent_execution import AgentExecution
from app.database.models.conversation import Conversation
from app.database.session import get_db
from app.mcp.test_execution import _validate_test_path
from app.schemas.agent_execution import AgentExecutionUpdate
from app.schemas.approval import (
    ApprovalDecision,
    ApprovalDecisionRequest,
    ApprovalRequestCreate,
    ApprovalResponse,
)
from app.services import (
    agent_execution_service,
    approval_service,
    conversation_memory_service,
)
from app.services.execution_lock import (
    ExecutionLockUnavailable,
    execution_resume_lock,
)
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from langgraph.types import Command
from sqlalchemy.orm import Session

router = APIRouter(prefix="/approvals", tags=["Approvals"])


def get_application_graph(request: Request):
    """Return the application graph with its persistent checkpointer."""
    graph = getattr(request.app.state, "agent_graph", None)

    if graph is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Persistent agent graph is unavailable.",
        )

    return graph


def is_superuser(current_user) -> bool:
    return bool(getattr(current_user, "is_superuser", False))


def approval_belongs_to_user(
    db: Session,
    approval,
    current_user,
) -> bool:
    """Check whether an approval belongs to the authenticated user."""

    if approval.execution_id is None:
        return approval.requested_by == current_user.username

    owner_id = (
        db.query(Conversation.user_id)
        .join(
            AgentExecution,
            AgentExecution.conversation_id == Conversation.id,
        )
        .filter(AgentExecution.id == approval.execution_id)
        .scalar()
    )

    return (
        owner_id is not None
        and str(owner_id) == str(current_user.id)
    )


def ensure_approval_access(db: Session, approval, current_user):
    """Allow an owner or superuser to access an approval."""

    if is_superuser(current_user):
        return

    if not approval_belongs_to_user(db, approval, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this approval.",
        )


def validate_pending_checkpoint(snapshot, approval):
    """Verify that an approval matches the actual pending graph interrupt."""

    if "request_test_approval" not in snapshot.next:
        raise ValueError(
            "The execution is not waiting at the approval node."
        )

    if len(snapshot.interrupts) != 1:
        raise ValueError(
            "Expected exactly one pending approval interrupt."
        )

    proposal = snapshot.interrupts[0].value

    if not isinstance(proposal, dict):
        raise TypeError("Invalid graph approval proposal.")

    if proposal.get("action_type") != "run_tests":
        raise ValueError("Unsupported graph approval action.")

    if approval.action_type != "run_tests":
        raise ValueError("Unsupported approval request action.")

    payload = approval.action_payload

    if not isinstance(payload, dict) or set(payload) != {"test_path"}:
        raise ValueError("Invalid approval action payload.")

    approved_path = _validate_test_path(payload["test_path"])
    proposed_path = _validate_test_path(
        proposal.get("test_path") or "."
    )
    state_path = _validate_test_path(
        snapshot.values.get("test_path") or "."
    )

    if not (
        approved_path == proposed_path == state_path
    ):
        raise ValueError(
            "Approval test path does not match the pending workflow."
        )

    if snapshot.values.get("agent_type") not in (
        "testing",
        "debugging",
    ):
        raise ValueError("Invalid agent type for test execution.")

    if snapshot.values.get("run_tests") is not True:
        raise ValueError("Test execution was not requested.")


def validate_completed_checkpoint(snapshot, approval):
    """Verify that an already completed checkpoint belongs to this approval."""

    values = snapshot.values

    if values.get("approval_id") != approval.id:
        raise ValueError(
            "Completed checkpoint does not match this approval."
        )

    if values.get("approval_status") != approval.status:
        raise ValueError(
            "Checkpoint approval status does not match the database."
        )

    if values.get("status") not in (
        "completed",
        "failed",
        "rejected",
    ):
        raise ValueError("The workflow has not completed.")

    if (
        approval.status == "approved"
        and values.get("test_execution_result") is None
    ):
        raise ValueError(
            "Approved test execution has no persisted result."
        )

    if (
        approval.status in ("rejected", "expired")
        and values.get("status") != "rejected"
    ):
        raise ValueError(
            "Rejected or expired approval has an invalid workflow status."
        )


async def resume_linked_approval(
    request: Request,
    db: Session,
    approval,
):
    """Resume or recover a previously decided agent workflow."""

    if approval.execution_id is None:
        raise ValueError(
            "Standalone approvals cannot resume agent workflows."
        )

    if approval.status not in (
        "approved",
        "rejected",
        "expired",
    ):
        raise ValueError(
            "Only decided approvals can resume a workflow."
        )

    graph = get_application_graph(request)

    execution = agent_execution_service.get_agent_execution(
        db,
        approval.execution_id,
    )

    if execution is None:
        raise ValueError("Agent execution not found.")

    config = {
        "configurable": {
            "thread_id": f"agent-execution-{execution.id}"
        }
    }

    snapshot = await graph.aget_state(config)

    if not snapshot.next:
        validate_completed_checkpoint(snapshot, approval)
        result = snapshot.values
    else:
        validate_pending_checkpoint(snapshot, approval)

        result = await graph.ainvoke(
            Command(
                resume={
                    "approval_id": approval.id,
                    "status": approval.status,
                }
            ),
            config=config,
        )

        if result.get("__interrupt__"):
            raise RuntimeError(
                "The graph remains interrupted after resumption."
            )

    final_status = result.get("status")

    if final_status not in (
        "completed",
        "failed",
        "rejected",
    ):
        raise RuntimeError(
            "The graph returned an unexpected execution status."
        )

    assistant_response = result.get("result") or ""

    updated_execution = (
        agent_execution_service.update_agent_execution(
            db,
            execution.id,
            AgentExecutionUpdate(
                status=final_status,
                output_data=assistant_response,
                error_message=result.get("error"),
                completed_at=datetime.now(UTC),
            ),
        )
    )

    if not updated_execution:
        raise RuntimeError(
            "Unable to update agent execution history."
        )

    if execution.conversation_id and assistant_response:
        existing_messages = (
            conversation_memory_service.get_conversation_history(
                db,
                execution.conversation_id,
                limit=10000,
            )
        )

        last_message = (
            existing_messages[-1] if existing_messages else None
        )

        already_saved = (
            last_message is not None
            and last_message["role"] == "assistant"
            and last_message["content"] == assistant_response
        )

        if not already_saved:
            conversation_memory_service.save_conversation_message(
                db,
                execution.conversation_id,
                role="assistant",
                content=assistant_response,
            )

    return approval_service.get_approval_request(
        db,
        approval.id,
    )


async def decide_linked_approval(
    approval_id: int,
    decision_data: ApprovalDecision,
    request: Request,
    db: Session,
):
    """Validate, decide, and resume a linked approval while holding its lock."""

    approval = approval_service.get_approval_request(
        db,
        approval_id,
    )

    if approval is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Approval request not found.",
        )

    db.refresh(approval)

    if approval.execution_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Approval is no longer linked to an agent execution.",
        )

    graph = get_application_graph(request)

    config = {
        "configurable": {
            "thread_id": f"agent-execution-{approval.execution_id}"
        }
    }

    try:
        snapshot = await graph.aget_state(config)
        validate_pending_checkpoint(snapshot, approval)
    except HTTPException:
        raise
    except (ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    try:
        decided_approval = approval_service.decide_approval_request(
            db,
            approval_id,
            decision_data,
        )
    except ValueError as exc:
        message = str(exc)

        if "has expired" in message.lower():
            decided_approval = approval_service.get_approval_request(
                db,
                approval_id,
            )

            if decided_approval is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Approval request not found.",
                ) from exc

            try:
                await resume_linked_approval(
                    request,
                    db,
                    decided_approval,
                )
            except Exception as resume_exc:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail={
                        "message": (
                            "Approval expired, but workflow resumption "
                            "failed. Retry using the resume endpoint."
                        ),
                        "approval_id": approval_id,
                    },
                ) from resume_exc

            raise HTTPException(
                status_code=status.HTTP_410_GONE,
                detail=message,
            ) from exc

        error_status = (
            status.HTTP_404_NOT_FOUND
            if "not found" in message.lower()
            else status.HTTP_409_CONFLICT
        )

        raise HTTPException(
            status_code=error_status,
            detail=message,
        ) from exc

    try:
        return await resume_linked_approval(
            request,
            db,
            decided_approval,
        )
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "message": (
                    "The decision was saved, but workflow resumption "
                    "failed. Retry using the resume endpoint."
                ),
                "approval_id": approval_id,
            },
        ) from exc


@router.post(
    "/",
    response_model=ApprovalResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_approval(
    request_data: ApprovalRequestCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_permission("approve_actions")),
):
    """Create an approval request for the authenticated user."""

    if request_data.execution_id is not None:
        execution = (
            db.query(AgentExecution)
            .filter(
                AgentExecution.id == request_data.execution_id
            )
            .first()
        )

        if execution is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Agent execution not found.",
            )

        owner_id = (
            db.query(Conversation.user_id)
            .filter(
                Conversation.id == execution.conversation_id
            )
            .scalar()
            if execution.conversation_id is not None
            else None
        )

        if (
            not is_superuser(current_user)
            and (
                owner_id is None
                or str(owner_id) != str(current_user.id)
            )
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot create an approval for this execution.",
            )

    trusted_request = request_data.model_copy(
        update={"requested_by": current_user.username}
    )

    try:
        return approval_service.create_approval_request(
            db,
            trusted_request,
        )
    except ValueError as exc:
        message = str(exc)

        error_status = (
            status.HTTP_404_NOT_FOUND
            if message == "Agent execution not found."
            else status.HTTP_422_UNPROCESSABLE_ENTITY
        )

        raise HTTPException(
            status_code=error_status,
            detail=message,
        ) from exc


@router.get(
    "/",
    response_model=list[ApprovalResponse],
)
def get_all_approvals(
    approval_status: Literal[
        "pending",
        "approved",
        "rejected",
        "expired",
    ] | None = Query(default=None, alias="status"),
    execution_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """List approvals belonging to the authenticated user."""

    approvals = approval_service.get_all_approval_requests(
        db,
        status=approval_status,
        execution_id=execution_id,
    )

    if is_superuser(current_user):
        return approvals

    return [
        item
        for item in approvals
        if approval_belongs_to_user(db, item, current_user)
    ]


@router.get(
    "/{approval_id}",
    response_model=ApprovalResponse,
)
def get_approval(
    approval_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Retrieve an approval only if the user owns it."""

    approval = approval_service.get_approval_request(
        db,
        approval_id,
    )

    if approval is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Approval request not found.",
        )

    ensure_approval_access(db, approval, current_user)
    return approval


@router.post(
    "/{approval_id}/decision",
    response_model=ApprovalResponse,
)
async def decide_approval(
    approval_id: int,
    decision_data: ApprovalDecisionRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(require_permission("approve_actions")),
):
    """Decide an approval using the authenticated user's identity."""

    approval = approval_service.get_approval_request(
        db,
        approval_id,
    )

    if approval is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Approval request not found.",
        )

    ensure_approval_access(db, approval, current_user)

    trusted_decision = ApprovalDecision(
        decision=decision_data.decision,
        decided_by=current_user.username,
        decision_comment=decision_data.decision_comment,
    )

    if approval.execution_id is None:
        try:
            return approval_service.decide_approval_request(
                db,
                approval_id,
                trusted_decision,
            )
        except ValueError as exc:
            message = str(exc)

            if "not found" in message.lower():
                error_status = status.HTTP_404_NOT_FOUND
            elif "has expired" in message.lower():
                error_status = status.HTTP_410_GONE
            else:
                error_status = status.HTTP_409_CONFLICT

            raise HTTPException(
                status_code=error_status,
                detail=message,
            ) from exc

    execution_id = approval.execution_id

    try:
        with execution_resume_lock(execution_id):
            return await decide_linked_approval(
                approval_id,
                trusted_decision,
                request,
                db,
            )
    except ExecutionLockUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.post(
    "/{approval_id}/resume",
    response_model=ApprovalResponse,
)
async def retry_approval_resume(
    approval_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(require_permission("approve_actions")),
):
    """Recover a decided approval belonging to the authenticated user."""

    approval = approval_service.get_approval_request(
        db,
        approval_id,
    )

    if approval is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Approval request not found.",
        )

    ensure_approval_access(db, approval, current_user)

    if approval.execution_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Standalone approvals have no agent workflow.",
        )

    execution_id = approval.execution_id

    try:
        with execution_resume_lock(execution_id):
            approval = approval_service.get_approval_request(
                db,
                approval_id,
            )

            if approval is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Approval request not found.",
                )

            ensure_approval_access(db, approval, current_user)
            db.refresh(approval)

            if approval.execution_id != execution_id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Approval execution link has changed.",
                )

            if approval.status not in (
                "approved",
                "rejected",
                "expired",
            ):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Approval must be decided before resumption.",
                )

            try:
                return await resume_linked_approval(
                    request,
                    db,
                    approval,
                )
            except HTTPException:
                raise
            except Exception as exc:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=(
                        "Unable to resume the agent workflow. Retry later."
                    ),
                ) from exc

    except ExecutionLockUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


from datetime import UTC, datetime

from app.database.models.agent_execution import AgentExecution
from app.database.models.approval_request import ApprovalRequest
from app.schemas.approval import ApprovalDecision, ApprovalRequestCreate
from sqlalchemy import or_, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


def create_approval_request(
    db: Session,
    request_data: ApprovalRequestCreate,
):
    """Create an idempotent pending approval request."""

    data = request_data.model_dump()
    execution_id = data.get("execution_id")
    action_type = data["action_type"]

    if execution_id is not None:
        execution = (
            db.query(AgentExecution)
            .filter(AgentExecution.id == execution_id)
            .first()
        )

        if not execution:
            raise ValueError("Agent execution not found.")

        existing = get_approval_for_execution(
            db,
            execution_id=execution_id,
            action_type=action_type,
        )

        if existing:
            if existing.action_payload != data["action_payload"]:
                raise ValueError(
                    "An approval already exists for this execution "
                    "and action with a different payload."
                )
            return existing

    expires_at = data.get("expires_at")

    if expires_at is not None:
        if expires_at.tzinfo is None:
            raise ValueError("Expiration time must include a timezone.")

        if expires_at <= datetime.now(UTC):
            raise ValueError("Expiration time must be in the future.")

    approval = ApprovalRequest(
        **data,
        status="pending",
    )

    try:
        db.add(approval)
        db.commit()
        db.refresh(approval)
        return approval

    except IntegrityError:
        db.rollback()

        # Another concurrent request may have created this approval.
        if execution_id is not None:
            existing = get_approval_for_execution(
                db,
                execution_id=execution_id,
                action_type=action_type,
            )

            if existing:
                if existing.action_payload != data["action_payload"]:
                    raise ValueError(
                        "An approval already exists for this execution "
                        "and action with a different payload."
                    )
                return existing

        raise

    except Exception:
        db.rollback()
        raise


def get_approval_request(db: Session, approval_id: int):
    """Retrieve an approval request by ID."""

    return (
        db.query(ApprovalRequest)
        .filter(ApprovalRequest.id == approval_id)
        .first()
    )


def get_approval_for_execution(
    db: Session,
    execution_id: int,
    action_type: str,
):
    """Retrieve an approval for an execution and action type."""

    return (
        db.query(ApprovalRequest)
        .filter(
            ApprovalRequest.execution_id == execution_id,
            ApprovalRequest.action_type == action_type,
        )
        .order_by(ApprovalRequest.created_at.desc())
        .first()
    )


def get_all_approval_requests(
    db: Session,
    status: str | None = None,
    execution_id: int | None = None,
):
    """Retrieve approval requests with optional filters."""

    query = db.query(ApprovalRequest)

    if status is not None:
        query = query.filter(ApprovalRequest.status == status)

    if execution_id is not None:
        query = query.filter(
            ApprovalRequest.execution_id == execution_id
        )

    return query.order_by(ApprovalRequest.created_at.desc()).all()


def decide_approval_request(
    db: Session,
    approval_id: int,
    decision_data: ApprovalDecision,
):
    """Approve or reject a pending approval request."""

    now = datetime.now(UTC)

    approval = get_approval_request(db, approval_id)

    if not approval:
        raise ValueError("Approval request not found.")

    if approval.status != "pending":
        raise ValueError(
            f"Approval request is already {approval.status}."
        )

    if approval.expires_at is not None:
        expires_at = approval.expires_at

        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)

        if expires_at <= now:
            db.execute(
                update(ApprovalRequest)
                .where(
                    ApprovalRequest.id == approval_id,
                    ApprovalRequest.status == "pending",
                )
                .values(
                    status="expired",
                    updated_at=now,
                )
            )
            db.commit()

            raise ValueError("Approval request has expired.")

    decision = decision_data.model_dump()

    result = db.execute(
        update(ApprovalRequest)
        .where(
            ApprovalRequest.id == approval_id,
            ApprovalRequest.status == "pending",
            or_(
                ApprovalRequest.expires_at.is_(None),
                ApprovalRequest.expires_at > now,
            ),
        )
        .values(
            status=decision["decision"],
            decided_by=decision["decided_by"],
            decision_comment=decision["decision_comment"],
            decided_at=now,
            updated_at=now,
        )
    )

    if result.rowcount != 1:
        db.rollback()
        raise ValueError(
            "Approval request is no longer pending or has expired."
        )

    db.commit()

    return get_approval_request(db, approval_id)

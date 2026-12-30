
from sqlalchemy import (
    JSON,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)

from app.database.base import Base


class ApprovalRequest(Base):
    """Stores human approval requests for proposed agent actions."""

    __tablename__ = "approval_requests"

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'expired')",
            name="check_approval_request_status",
        ),
        UniqueConstraint(
            "execution_id",
            "action_type",
            name="uq_approval_execution_action",
        ),
        Index(
            "ix_approval_requests_execution_status",
            "execution_id",
            "status",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    execution_id = Column(
        Integer,
        ForeignKey("agent_executions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    requested_by = Column(String(100), nullable=False)

    action_type = Column(String(100), nullable=False)

    title = Column(String(255), nullable=False)

    description = Column(Text, nullable=False)

    action_payload = Column(JSON, nullable=False)

    status = Column(
        String(50),
        nullable=False,
        default="pending",
        server_default="pending",
        index=True,
    )

    decided_by = Column(String(100), nullable=True)

    decision_comment = Column(Text, nullable=True)

    expires_at = Column(DateTime(timezone=True), nullable=True)

    decided_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

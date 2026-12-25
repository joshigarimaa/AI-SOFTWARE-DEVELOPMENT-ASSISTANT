
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    func
)

from app.database.base import Base


class AgentExecution(Base):

    __tablename__ = "agent_executions"

    id = Column(Integer, primary_key=True, index=True)

    conversation_id = Column(
        Integer,
        ForeignKey("conversations.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    agent_name = Column(String(100), nullable=False)

    task = Column(Text, nullable=False)

    status = Column(String(50), nullable=False, default="pending")

    input_data = Column(Text, nullable=True)

    output_data = Column(Text, nullable=True)

    error_message = Column(Text, nullable=True)

    started_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    completed_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

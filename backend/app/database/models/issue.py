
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


class Issue(Base):

    __tablename__ = "issues"

    id = Column(Integer, primary_key=True, index=True)

    repository_id = Column(
        Integer,
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    github_issue_id = Column(
        String(100),
        unique=True,
        nullable=False,
        index=True
    )

    issue_number = Column(Integer, nullable=False)

    title = Column(String(500), nullable=False)

    description = Column(Text, nullable=True)

    state = Column(String(50), nullable=False)

    html_url = Column(String(500), nullable=False)

    author = Column(String(255), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    updated_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    synced_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

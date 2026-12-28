
from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Integer,
    String,
    Text,
    func,
)

from app.database.base import Base


class Repository(Base):

    __tablename__ = "repositories"

    id = Column(Integer, primary_key=True, index=True)

    github_id = Column(BigInteger, unique=True, nullable=False, index=True)

    name = Column(String(255), nullable=False)

    full_name = Column(String(255), unique=True, nullable=False)

    description = Column(Text, nullable=True)

    html_url = Column(String(500), nullable=False)

    # GitHub repository's default branch
    default_branch = Column(String(100), nullable=True)

    # Branch currently selected for RAG indexing
    indexed_branch = Column(String(100), nullable=True)

    is_private = Column(Boolean, default=False)

    owner = Column(String(255), nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )

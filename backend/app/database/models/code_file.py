
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    BigInteger,
    func
)

from app.database.base import Base


class CodeFile(Base):

    __tablename__ = "code_files"

    id = Column(Integer, primary_key=True, index=True)

    repository_id = Column(
        Integer,
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    file_path = Column(String(1000), nullable=False)

    file_name = Column(String(255), nullable=False)

    file_extension = Column(String(50), nullable=True)

    language = Column(String(100), nullable=True)

    file_size = Column(BigInteger, nullable=True)

    content_hash = Column(String(64), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )

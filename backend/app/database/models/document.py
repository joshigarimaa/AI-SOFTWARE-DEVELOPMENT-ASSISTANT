
from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)

from app.database.base import Base


class Document(Base):

    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)

    repository_id = Column(
        Integer,
        ForeignKey("repositories.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    file_name = Column(String(255), nullable=False)

    file_path = Column(String(1000), nullable=False)

    file_type = Column(String(50), nullable=True)

    file_size = Column(BigInteger, nullable=True)

    content_hash = Column(String(64), unique=True, nullable=True, index=True)

    description = Column(Text, nullable=True)

    uploaded_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

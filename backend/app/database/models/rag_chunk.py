from sqlalchemy import Column, Integer, String, Text, ForeignKey, DateTime, func
from pgvector.sqlalchemy import Vector

from app.database.base import Base


class RAGChunk(Base):

    __tablename__ = "rag_chunks"

    id = Column(Integer, primary_key=True, index=True)

    document_id = Column(
        Integer,
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    chunk_index = Column(Integer, nullable=False)

    content = Column(Text, nullable=False)

    embedding = Column(Vector(384), nullable=False)

    file_path = Column(String(1000), nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
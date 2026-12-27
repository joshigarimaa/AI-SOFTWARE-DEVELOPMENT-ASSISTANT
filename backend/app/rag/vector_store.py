
from sqlalchemy.orm import Session

from app.database.models.rag_chunk import RAGChunk


def store_chunks(
    db: Session,
    document_id: int,
    chunks: list[str],
    embeddings: list[list[float]],
    file_path: str
):
    """
    Replace existing document chunks and store new chunks
    with their embeddings in PostgreSQL.

    Transaction ownership belongs to the calling function.
    """

    if len(chunks) != len(embeddings):
        raise ValueError(
            "Number of chunks and embeddings must match"
        )

    if not chunks:
        raise ValueError("No chunks provided for storage")

    # Delete existing chunks for this document
    db.query(RAGChunk).filter(
        RAGChunk.document_id == document_id
    ).delete(synchronize_session=False)

    # Prepare new chunk records
    records = []

    for index, (chunk, embedding) in enumerate(
        zip(chunks, embeddings)
    ):
        record = RAGChunk(
            document_id=document_id,
            chunk_index=index,
            content=chunk,
            embedding=embedding,
            file_path=file_path
        )

        records.append(record)

    # Add new records without committing
    db.add_all(records)

    # Flush to detect database errors
    # while keeping the transaction open
    db.flush()

    return records


def get_chunks_by_document(
    db: Session,
    document_id: int
):
    """
    Retrieve all chunks belonging to a document,
    ordered by their chunk index.
    """

    return (
        db.query(RAGChunk)
        .filter(
            RAGChunk.document_id == document_id
        )
        .order_by(
            RAGChunk.chunk_index
        )
        .all()
    )

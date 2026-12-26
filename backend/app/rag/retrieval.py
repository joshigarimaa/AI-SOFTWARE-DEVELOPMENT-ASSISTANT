from sqlalchemy.orm import Session

from app.database.models.rag_chunk import RAGChunk
from app.rag.embedding import EmbeddingGenerator


embedding_generator = EmbeddingGenerator()


def retrieve_similar_chunks(
    db: Session,
    query: str,
    top_k: int = 5,
    document_id: int | None = None
):
    """
    Retrieve the most relevant chunks using cosine similarity.
    """

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty")

    if top_k < 1:
        raise ValueError("top_k must be at least 1")

    # Generate embedding for the user's query
    query_embedding = embedding_generator.generate_embedding(query)

    # Calculate cosine distance
    distance = RAGChunk.embedding.cosine_distance(
        query_embedding
    )

    # Build database query
    db_query = (
        db.query(
            RAGChunk,
            distance.label("distance")
        )
    )

    if document_id is not None:
        db_query = db_query.filter(
            RAGChunk.document_id == document_id
        )

    results = (
        db_query
        .order_by(distance)
        .limit(top_k)
        .all()
    )

    # Format retrieved results
    retrieved_chunks = []

    for chunk, distance_value in results:
        retrieved_chunks.append({
            "chunk_id": chunk.id,
            "document_id": chunk.document_id,
            "content": chunk.content,
            "file_path": chunk.file_path,
            "similarity": round(
                1 - float(distance_value), 4
            )
        })

    return retrieved_chunks
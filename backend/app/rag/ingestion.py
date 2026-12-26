from sqlalchemy.orm import Session

from app.rag.document_loader import load_file
from app.rag.text_splitter import split_text
from app.rag.embedding import EmbeddingGenerator
from app.rag.vector_store import store_chunks


embedding_generator = EmbeddingGenerator()


def ingest_document(
    db: Session,
    document_id: int,
    file_path: str
):
    """
    Load, split, embed, and store a document.
    """

    # Step 1: Load document
    document = load_file(file_path)

    if document is None:
        raise ValueError("Unsupported file format")

    content = document["content"]

    if not content.strip():
        raise ValueError("Document is empty")

    # Step 2: Split document
    chunks = split_text(content)

    if not chunks:
        raise ValueError("No text chunks generated")

    # Step 3: Generate embeddings
    embeddings = embedding_generator.generate_embeddings(chunks)

    # Step 4: Store chunks and embeddings
    stored_chunks = store_chunks(
        db=db,
        document_id=document_id,
        chunks=chunks,
        embeddings=embeddings,
        file_path=document["file_path"]
    )

    return {
        "document_id": document_id,
        "file_name": document["file_name"],
        "total_chunks": len(stored_chunks),
        "status": "completed"
    }
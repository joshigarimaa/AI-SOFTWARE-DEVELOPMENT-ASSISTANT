
from sqlalchemy.orm import Session

from app.rag.document_loader import load_file
from app.rag.text_splitter import split_text
from app.rag.embedding import EmbeddingGenerator
from app.rag.vector_store import store_chunks


embedding_generator = EmbeddingGenerator()


def ingest_text(
    db: Session,
    document_id: int,
    content: str,
    file_path: str
):
    """
    Split, embed, and store text content in the vector database.

    Commit all document and chunk changes together.
    """

    try:
        if not content or not content.strip():
            raise ValueError("Document is empty")

        # Step 1: Split text
        chunks = split_text(content)

        if not chunks:
            raise ValueError("No text chunks generated")

        # Step 2: Generate embeddings
        embeddings = embedding_generator.generate_embeddings(chunks)

        # Step 3: Store chunks without committing
        stored_chunks = store_chunks(
            db=db,
            document_id=document_id,
            chunks=chunks,
            embeddings=embeddings,
            file_path=file_path
        )

        # Step 4: Commit the complete transaction
        db.commit()

        return {
            "document_id": document_id,
            "total_chunks": len(stored_chunks),
            "status": "completed"
        }

    except Exception:
        db.rollback()
        raise


def ingest_document(
    db: Session,
    document_id: int,
    file_path: str
):
    """
    Load a local file and send its content to the RAG pipeline.
    """

    document = load_file(file_path)

    if document is None:
        raise ValueError("Unsupported file format")

    result = ingest_text(
        db=db,
        document_id=document_id,
        content=document["content"],
        file_path=document["file_path"]
    )

    result["file_name"] = document["file_name"]

    return result

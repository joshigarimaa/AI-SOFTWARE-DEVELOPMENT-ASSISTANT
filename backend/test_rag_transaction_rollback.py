from uuid import uuid4

from app.database.models.document import Document
from app.database.models.rag_chunk import RAGChunk


def test_rag_transaction_rollback(test_db):
    unique_hash = uuid4().hex

    try:
        document = Document(
            file_name="rollback-test.md",
            file_path="tests/rollback-test.md",
            file_type="md",
            file_size=100,
            content_hash=unique_hash,
            description="Temporary rollback test"
        )

        test_db.add(document)
        test_db.flush()

        chunk = RAGChunk(
            document_id=document.id,
            chunk_index=0,
            content="Temporary test chunk",
            embedding=[0.0] * 384,
            file_path="tests/rollback-test.md"
        )

        test_db.add(chunk)
        test_db.flush()

        # Simulate a failed database operation.
        raise RuntimeError("Simulated ingestion failure")

    except RuntimeError:
        test_db.rollback()

    # Verify that the document was rolled back.
    document_count = (
        test_db.query(Document)
        .filter(Document.content_hash == unique_hash)
        .count()
    )

    assert document_count == 0
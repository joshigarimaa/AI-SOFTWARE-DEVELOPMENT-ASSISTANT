
import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from app.database.test_session import TestingSessionLocal
from app.database.models.document import Document
from app.database.models.rag_chunk import RAGChunk
from app.database.models.repository import Repository


# --------------------------------------------------
# COMMITTED REPOSITORY FIXTURE
# --------------------------------------------------

@pytest.fixture
def concurrent_repository():
    """
    Create a committed repository visible to independent sessions.
    Always clean up after the test.
    """

    db = TestingSessionLocal()

    unique_id = uuid.uuid4().int % (2**63 - 1)
    full_name = f"concurrency-test/repo-{unique_id}"

    repository = Repository(
        github_id=unique_id,
        name=f"repo-{unique_id}",
        full_name=full_name,
        html_url=f"https://github.com/{full_name}",
        owner="concurrency-test",
        default_branch="testing",
        indexed_branch=None
    )

    try:
        db.add(repository)
        db.commit()
        db.refresh(repository)

        repository_id = repository.id

    finally:
        db.close()

    yield {
        "id": repository_id,
        "full_name": full_name
    }

    cleanup_db = TestingSessionLocal()

    try:
        cleanup_db.query(Document).filter(
            Document.repository_id == repository_id
        ).delete(synchronize_session=False)

        cleanup_db.query(Repository).filter(
            Repository.id == repository_id
        ).delete(synchronize_session=False)

        cleanup_db.commit()

    finally:
        cleanup_db.close()


# --------------------------------------------------
# TEST 1: CONCURRENT BRANCH SELECTION
# --------------------------------------------------

def test_concurrent_branch_selection(
    concurrent_repository
):
    """
    Two sessions attempt to select different branches.

    Only one branch should be accepted.
    """

    repository_id = concurrent_repository["id"]

    barrier = Barrier(2)

    def select_branch(branch_name):

        db = TestingSessionLocal()

        try:
            # Start both workers at approximately the same time.
            barrier.wait(timeout=15)

            from app.rag.github_ingestion import (
                lock_repository_for_ingestion
            )

            repository = lock_repository_for_ingestion(
                db=db,
                repository_id=repository_id,
                selected_branch=branch_name
            )

            db.commit()

            return {
                "branch": branch_name,
                "status": "accepted"
            }

        except ValueError as error:
            db.rollback()

            return {
                "branch": branch_name,
                "status": "rejected",
                "message": str(error)
            }

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as executor:

        futures = [
            executor.submit(select_branch, "testing"),
            executor.submit(select_branch, "feature/test")
        ]

        results = [
            future.result(timeout=60)
            for future in futures
        ]

    accepted = [
        result for result in results
        if result["status"] == "accepted"
    ]

    rejected = [
        result for result in results
        if result["status"] == "rejected"
    ]

    assert len(accepted) == 1
    assert len(rejected) == 1

    # Verify the database contains the winning branch.
    verify_db = TestingSessionLocal()

    try:
        repository = verify_db.query(Repository).filter(
            Repository.id == repository_id
        ).first()

        assert repository is not None
        assert repository.indexed_branch == accepted[0]["branch"]

    finally:
        verify_db.close()


# --------------------------------------------------
# TEST 2: CONCURRENT DUPLICATE FILE INGESTION
# --------------------------------------------------

def test_concurrent_duplicate_file_ingestion(
    concurrent_repository,
    monkeypatch
):
    """
    Two requests ingest the same GitHub file simultaneously.

    Only one document and one chunk should be created.
    """

    from app.rag import github_ingestion

    repository_id = concurrent_repository["id"]
    full_name = concurrent_repository["full_name"]

    # Make both requests fetch the file before either
    # request proceeds to the repository lock.
    fetch_barrier = Barrier(2)

    class FakeGitHubService:

        def get_repository_details(self, repo_name):
            return {
                "full_name": full_name,
                "default_branch": "testing"
            }

        def get_file_content(
            self,
            repo_name,
            file_path,
            branch=None
        ):

            fetch_barrier.wait(timeout=20)

            return {
                "name": "README.md",
                "path": "README.md",
                "size": len("# Concurrent test".encode("utf-8")),
                "content": "# Concurrent test"
            }

    monkeypatch.setattr(
        github_ingestion,
        "GitHubService",
        FakeGitHubService
    )

    # Avoid real embedding generation while preserving
    # the document/chunk commit behavior.
    ingestion_calls = []

    def fake_ingest_text(
        db,
        document_id,
        content,
        file_path
    ):

        ingestion_calls.append(document_id)

        chunk = RAGChunk(
            document_id=document_id,
            chunk_index=0,
            content=content,
            embedding=[0.0] * 384,
            file_path=file_path
        )

        db.add(chunk)
        db.commit()

        return {
            "document_id": document_id,
            "total_chunks": 1,
            "status": "completed"
        }

    monkeypatch.setattr(
        github_ingestion,
        "ingest_text",
        fake_ingest_text
    )

    def ingest_file():

        db = TestingSessionLocal()

        try:
            return github_ingestion.ingest_github_file(
                db=db,
                repo_name=full_name,
                file_path="README.md",
                branch="testing"
            )

        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as executor:

        futures = [
            executor.submit(ingest_file),
            executor.submit(ingest_file)
        ]

        results = [
            future.result(timeout=90)
            for future in futures
        ]

    statuses = sorted(
        result["status"]
        for result in results
    )

    assert statuses == [
        "already_indexed",
        "completed"
    ]

    # Only one request should run the ingestion pipeline.
    assert len(ingestion_calls) == 1

    # Verify the actual database state.
    verify_db = TestingSessionLocal()

    try:
        documents = verify_db.query(Document).filter(
            Document.repository_id == repository_id,
            Document.file_path == "README.md"
        ).all()

        assert len(documents) == 1

        chunks = verify_db.query(RAGChunk).filter(
            RAGChunk.document_id == documents[0].id
        ).all()

        assert len(chunks) == 1

        repository = verify_db.query(Repository).filter(
            Repository.id == repository_id
        ).first()

        assert repository.indexed_branch == "testing"

    finally:
        verify_db.close()

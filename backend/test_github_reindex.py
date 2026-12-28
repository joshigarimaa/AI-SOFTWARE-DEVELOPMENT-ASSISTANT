
from unittest.mock import MagicMock

import pytest
from app.database.models.document import Document
from app.database.models.rag_chunk import RAGChunk
from app.database.models.repository import Repository


def create_test_repository(
    db,
    github_id,
    name,
    full_name,
    content_hash=None
):
    repository = Repository(
        github_id=github_id,
        name=name,
        full_name=full_name,
        html_url=f"https://github.com/{full_name}",
        owner="test-owner",
        default_branch="testing",
        indexed_branch="testing"
    )

    db.add(repository)
    db.flush()

    document = None

    if content_hash:
        document = Document(
            repository_id=repository.id,
            file_name="README.md",
            file_path="README.md",
            file_type=".md",
            file_size=100,
            content_hash=content_hash
        )

        db.add(document)
        db.flush()

        chunk = RAGChunk(
            document_id=document.id,
            chunk_index=0,
            content="Existing indexed content",
            embedding=[0.0] * 384,
            file_path="README.md"
        )

        db.add(chunk)
        db.flush()

    # Release the session savepoint while keeping the
    # outer test transaction available for final rollback.
    db.commit()

    return repository, document


def mock_github_service(monkeypatch, github_ingestion, github_mock):
    monkeypatch.setattr(
        github_ingestion,
        "GitHubService",
        lambda: github_mock
    )


def test_reindex_requires_existing_repository(test_db, monkeypatch):
    from app.rag import github_ingestion

    github_mock = MagicMock()

    github_mock.get_repository_details.return_value = {
        "full_name": "test-owner/nonexistent-repo",
        "default_branch": "testing"
    }

    mock_github_service(
        monkeypatch, github_ingestion, github_mock
    )

    with pytest.raises(ValueError, match="Repository not found"):
        github_ingestion.reindex_github_repository(
            db=test_db,
            repo_name="test-owner/nonexistent-repo",
            branch="testing"
        )


def test_reindex_rejects_missing_commit_sha(test_db, monkeypatch):
    from app.rag import github_ingestion

    repository, _ = create_test_repository(
        db=test_db,
        github_id=987654321,
        name="reindex-test-repo",
        full_name="test-owner/reindex-test-repo"
    )

    github_mock = MagicMock()

    github_mock.get_repository_details.return_value = {
        "full_name": repository.full_name,
        "default_branch": "testing"
    }

    github_mock.get_repository_snapshot.return_value = {
        "branch": "testing",
        "commit_sha": None,
        "files": [],
        "total_files": 0
    }

    mock_github_service(
        monkeypatch, github_ingestion, github_mock
    )

    with pytest.raises(ValueError, match="commit SHA"):
        github_ingestion.reindex_github_repository(
            db=test_db,
            repo_name=repository.full_name,
            branch="testing"
        )


def test_reindex_preserves_index_when_no_eligible_files(
    test_db, monkeypatch
):
    from app.rag import github_ingestion

    repository, document = create_test_repository(
        db=test_db,
        github_id=987654322,
        name="preserve-test-repo",
        full_name="test-owner/preserve-test-repo",
        content_hash="preserve-test-hash-001"
    )

    original_document_id = document.id

    github_mock = MagicMock()

    github_mock.get_repository_details.return_value = {
        "full_name": repository.full_name,
        "default_branch": "testing"
    }

    github_mock.get_repository_snapshot.return_value = {
        "branch": "testing",
        "commit_sha": "test-commit-123",
        "files": [],
        "total_files": 0
    }

    mock_github_service(
        monkeypatch, github_ingestion, github_mock
    )

    with pytest.raises(ValueError, match="No eligible files"):
        github_ingestion.reindex_github_repository(
            db=test_db,
            repo_name=repository.full_name,
            branch="testing"
        )

    remaining_document = test_db.query(Document).filter(
        Document.id == original_document_id
    ).first()

    remaining_chunks = test_db.query(RAGChunk).filter(
        RAGChunk.document_id == original_document_id
    ).count()

    assert remaining_document is not None
    assert remaining_chunks == 1
    assert repository.indexed_branch == "testing"


def test_reindex_rejects_changed_github_branch(
    test_db, monkeypatch
):
    from app.rag import github_ingestion

    repository, document = create_test_repository(
        db=test_db,
        github_id=987654323,
        name="branch-change-test",
        full_name="test-owner/branch-change-test",
        content_hash="branch-change-hash-001"
    )

    original_document_id = document.id

    github_mock = MagicMock()

    github_mock.get_repository_details.return_value = {
        "full_name": repository.full_name,
        "default_branch": "testing"
    }

    github_mock.get_repository_snapshot.return_value = {
        "branch": "testing",
        "commit_sha": "old-commit-sha",
        "files": [
            {
                "path": "README.md",
                "size": 100,
                "sha": "blob-sha-123"
            }
        ],
        "total_files": 1
    }

    github_mock.get_file_content_at_commit.return_value = {
        "name": "README.md",
        "content": "# Test repository"
    }

    github_repo = MagicMock()
    github_repo.get_branch.return_value.commit.sha = "new-commit-sha"

    github_mock._get_repo.return_value = github_repo

    mock_github_service(
        monkeypatch, github_ingestion, github_mock
    )

    monkeypatch.setattr(
        github_ingestion.embedding_generator,
        "generate_embeddings",
        lambda chunks: [[0.1] * 384 for _ in chunks]
    )

    with pytest.raises(
        ValueError,
        match="branch changed during reindexing"
    ):
        github_ingestion.reindex_github_repository(
            db=test_db,
            repo_name=repository.full_name,
            branch="testing"
        )

    remaining_document = test_db.query(Document).filter(
        Document.id == original_document_id
    ).first()

    remaining_chunks = test_db.query(RAGChunk).filter(
        RAGChunk.document_id == original_document_id
    ).count()

    assert remaining_document is not None
    assert remaining_chunks == 1
    assert repository.indexed_branch == "testing"




def test_reindex_rolls_back_when_database_insert_fails(
    test_db, monkeypatch
):
    from app.rag import github_ingestion

    # Create an existing repository and old indexed document.
    repository, document = create_test_repository(
        db=test_db,
        github_id=987654324,
        name="rollback-reindex-test",
        full_name="test-owner/rollback-reindex-test",
        content_hash="rollback-reindex-old-hash"
    )

    # Use a different branch to verify it is not updated on failure.
    repository.indexed_branch = "main"
    test_db.commit()

    original_document_id = document.id

    github_mock = MagicMock()

    github_mock.get_repository_details.return_value = {
        "full_name": repository.full_name,
        "default_branch": "testing"
    }

    github_mock.get_repository_snapshot.return_value = {
        "branch": "testing",
        "commit_sha": "stable-commit-sha",
        "files": [
            {
                "path": "README.md",
                "size": 100,
                "sha": "blob-sha-456"
            }
        ],
        "total_files": 1
    }

    github_mock.get_file_content_at_commit.return_value = {
        "name": "README.md",
        "content": "# Replacement repository content"
    }

    github_repo = MagicMock()
    github_repo.get_branch.return_value.commit.sha = (
        "stable-commit-sha"
    )

    github_mock._get_repo.return_value = github_repo

    mock_github_service(
        monkeypatch, github_ingestion, github_mock
    )

    monkeypatch.setattr(
        github_ingestion.embedding_generator,
        "generate_embeddings",
        lambda chunks: [[0.1] * 384 for _ in chunks]
    )

    # Simulate a database failure during replacement insertion.
    original_flush = test_db.flush
    flush_count = 0

    def fail_during_insert(*args, **kwargs):
        nonlocal flush_count

        flush_count += 1

        original_flush(*args, **kwargs)

        # First flush: old documents are deleted.
        # Second flush: new document is inserted.
        # Raise an error after the new document is flushed.
        if flush_count == 2:
            raise RuntimeError("Simulated database insertion failure")

    monkeypatch.setattr(test_db, "flush", fail_during_insert)

    with pytest.raises(
        RuntimeError,
        match="Simulated database insertion failure"
    ):
        github_ingestion.reindex_github_repository(
            db=test_db,
            repo_name=repository.full_name,
            branch="testing"
        )

    # Verify that the original document still exists.
    remaining_document = test_db.query(Document).filter(
        Document.id == original_document_id
    ).first()

    # Verify that its original chunk still exists.
    remaining_chunks = test_db.query(RAGChunk).filter(
        RAGChunk.document_id == original_document_id
    ).count()

    # Verify that the original indexed branch is unchanged.
    remaining_repository = test_db.query(Repository).filter(
        Repository.id == repository.id
    ).first()

    assert remaining_document is not None
    assert remaining_chunks == 1
    assert remaining_repository.indexed_branch == "main"
    assert flush_count == 2



def test_reindex_preserves_index_when_github_retrieval_fails(
    test_db, monkeypatch
):
    from app.rag import github_ingestion

    repository, document = create_test_repository(
        db=test_db,
        github_id=987654325,
        name="github-retrieval-failure-test",
        full_name="test-owner/github-retrieval-failure-test",
        content_hash="github-retrieval-old-hash"
    )

    original_document_id = document.id

    github_mock = MagicMock()

    github_mock.get_repository_details.return_value = {
        "full_name": repository.full_name,
        "default_branch": "testing"
    }

    # Simulate GitHub API failure while retrieving the snapshot.
    github_mock.get_repository_snapshot.side_effect = RuntimeError(
        "Simulated GitHub retrieval failure"
    )

    mock_github_service(
        monkeypatch, github_ingestion, github_mock
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated GitHub retrieval failure"
    ):
        github_ingestion.reindex_github_repository(
            db=test_db,
            repo_name=repository.full_name,
            branch="testing"
        )

    remaining_document = (
        test_db.query(Document)
        .filter(Document.id == original_document_id)
        .first()
    )

    remaining_chunks = (
        test_db.query(RAGChunk)
        .filter(RAGChunk.document_id == original_document_id)
        .count()
    )

    remaining_repository = (
        test_db.query(Repository)
        .filter(Repository.id == repository.id)
        .first()
    )

    assert remaining_document is not None
    assert remaining_chunks == 1
    assert remaining_repository.indexed_branch == "testing"



def test_successful_atomic_reindex_replaces_old_index(
    test_db, monkeypatch
):
    from app.rag import github_ingestion

    # Create repository with an existing document and chunk.
    repository, old_document = create_test_repository(
        db=test_db,
        github_id=987654326,
        name="successful-reindex-test",
        full_name="test-owner/successful-reindex-test",
        content_hash="successful-reindex-old-hash"
    )

    repository_id = repository.id
    old_document_id = old_document.id

    github_mock = MagicMock()

    github_mock.get_repository_details.return_value = {
        "full_name": repository.full_name,
        "default_branch": "testing"
    }

    github_mock.get_repository_snapshot.return_value = {
        "branch": "testing",
        "commit_sha": "successful-commit-sha",
        "files": [
            {
                "path": "README.md",
                "size": 100,
                "sha": "successful-blob-sha"
            }
        ],
        "total_files": 1
    }

    github_mock.get_file_content_at_commit.return_value = {
        "name": "README.md",
        "content": "# New repository content"
    }

    github_repo = MagicMock()
    github_repo.get_branch.return_value.commit.sha = (
        "successful-commit-sha"
    )

    github_mock._get_repo.return_value = github_repo

    mock_github_service(
        monkeypatch, github_ingestion, github_mock
    )

    # Use deterministic chunks and embeddings.
    monkeypatch.setattr(
        github_ingestion,
        "split_text",
        lambda content: [content]
    )

    monkeypatch.setattr(
        github_ingestion.embedding_generator,
        "generate_embeddings",
        lambda chunks: [[0.1] * 384 for _ in chunks]
    )

    # Execute reindexing.
    result = github_ingestion.reindex_github_repository(
        db=test_db,
        repo_name=repository.full_name,
        branch="testing"
    )

    # Refresh database state.
    test_db.expire_all()

    # Verify the old document and its chunk are gone.
    old_document_after = (
        test_db.query(Document)
        .filter(Document.id == old_document_id)
        .first()
    )

    old_chunk_count = (
        test_db.query(RAGChunk)
        .filter(RAGChunk.document_id == old_document_id)
        .count()
    )

    assert old_document_after is None
    assert old_chunk_count == 0

    # Verify replacement document.
    new_documents = (
        test_db.query(Document)
        .filter(Document.repository_id == repository_id)
        .all()
    )

    assert len(new_documents) == 1

    new_document = new_documents[0]

    assert new_document.file_path == "README.md"
    assert new_document.content_hash != "successful-reindex-old-hash"

    # Verify replacement chunk.
    new_chunks = (
        test_db.query(RAGChunk)
        .filter(RAGChunk.document_id == new_document.id)
        .all()
    )

    assert len(new_chunks) == 1
    assert new_chunks[0].content == "# New repository content"
    assert len(new_chunks[0].embedding) == 384

    # Verify repository branch update.
    updated_repository = (
        test_db.query(Repository)
        .filter(Repository.id == repository_id)
        .first()
    )

    assert updated_repository.indexed_branch == "testing"

    # Verify API/service result.
    assert result["repository"] == repository.full_name
    assert result["branch"] == "testing"
    assert result["commit_sha"] == "successful-commit-sha"
    assert result["total_discovered"] == 1
    assert result["total_eligible"] == 1
    assert result["total_ingested"] == 1
    assert result["total_chunks"] == 1
    assert result["status"] == "completed"

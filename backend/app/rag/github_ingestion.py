
import hashlib
from pathlib import PurePosixPath

from sqlalchemy.orm import Session

from app.database.models.document import Document
from app.services.github_service import GitHubService
from app.services.repository_service import get_repository_by_full_name
from app.rag.ingestion import ingest_text


# Files that must never be indexed
SENSITIVE_EXTENSIONS = {
    ".pem",
    ".key",
    ".p12",
    ".pfx"
}


# Supported source-code and documentation formats
SUPPORTED_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx",
    ".java", ".cpp", ".c", ".h",
    ".html", ".css", ".sql",
    ".md", ".txt", ".json",
    ".yaml", ".yml", ".toml"
}


def validate_github_file(file_path: str):
    """
    Reject sensitive files before processing GitHub content.
    """

    if not file_path or not file_path.strip():
        raise ValueError("File path cannot be empty")

    path = PurePosixPath(file_path)
    file_name = path.name.lower()

    # Reject absolute paths and path traversal
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("Invalid file path")

    # Reject environment and credential files
    if (
        file_name == ".env"
        or file_name.startswith(".env.")
        or path.suffix.lower() in SENSITIVE_EXTENSIONS
    ):
        raise ValueError(
            "Access to sensitive files is restricted."
        )

    return True


def validate_supported_file(file_path: str):
    """
    Check whether a GitHub file has a supported text extension.
    """

    path = PurePosixPath(file_path)

    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            "Unsupported file format for RAG ingestion."
        )

    return True


def ingest_github_file(
    db: Session,
    repo_name: str,
    file_path: str
):
    """
    Retrieve a GitHub file, save its metadata,
    and ingest its content into the RAG vector database.
    """

    # Step 1: Validate file path and extension
    validate_github_file(file_path)
    validate_supported_file(file_path)

    # Step 2: Initialize GitHub service
    github_service = GitHubService()

    # Step 3: Retrieve repository details
    repository_details = github_service.get_repository_details(
        repo_name
    )

    repository = get_repository_by_full_name(
        db,
        repository_details["full_name"]
    )

    if not repository:
        raise ValueError(
            "Repository not found in the database. "
            "Please add the repository first."
        )

    # Step 4: Retrieve file content from GitHub
    github_file = github_service.get_file_content(
        repo_name,
        file_path
    )

    content = github_file["content"]

    if not content or not content.strip():
        raise ValueError("GitHub file is empty")

    actual_file_path = github_file["path"]

    # Step 5: Validate the actual returned file path too
    validate_github_file(actual_file_path)
    validate_supported_file(actual_file_path)

    # Step 6: Generate a unique content hash
    hash_input = (
        f"{repository.full_name}:"
        f"{actual_file_path}:"
        f"{content}"
    )

    content_hash = hashlib.sha256(
        hash_input.encode("utf-8")
    ).hexdigest()

    # Step 7: Check for an existing document
    document = db.query(Document).filter(
        Document.repository_id == repository.id,
        Document.file_path == actual_file_path
    ).first()

    # Skip ingestion if content has not changed
    if document and document.content_hash == content_hash:

        return {
            "document_id": document.id,
            "file_name": document.file_name,
            "repository": repository.full_name,
            "status": "already_indexed",
            "message": "File content has not changed."
        }

    try:
        # Step 8: Create or update document metadata
        if not document:

            document = Document(
                repository_id=repository.id,
                file_name=github_file["name"],
                file_path=actual_file_path,
                file_type=PurePosixPath(
                    actual_file_path
                ).suffix.lower(),
                file_size=github_file["size"],
                content_hash=content_hash,
                description="GitHub repository file"
            )

            db.add(document)

        else:

            document.file_name = github_file["name"]

            document.file_type = PurePosixPath(
                actual_file_path
            ).suffix.lower()

            document.file_size = github_file["size"]

            document.content_hash = content_hash

        # Obtain document ID without committing
        db.flush()

        # Step 9: Send content through the RAG pipeline
        result = ingest_text(
            db=db,
            document_id=document.id,
            content=content,
            file_path=actual_file_path
        )

        return {
            **result,
            "file_name": document.file_name,
            "repository": repository.full_name,
            "status": "completed"
        }

    except Exception:
        # Roll back metadata and chunk changes on failure
        db.rollback()
        raise

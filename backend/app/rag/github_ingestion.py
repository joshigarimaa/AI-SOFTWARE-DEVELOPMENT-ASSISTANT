
import hashlib
from pathlib import PurePosixPath

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database.models.document import Document
from app.database.models.rag_chunk import RAGChunk
from app.database.models.repository import Repository

from app.rag.ingestion import embedding_generator, ingest_text
from app.rag.text_splitter import split_text

from app.services.github_service import GitHubService
from app.services.repository_service import get_repository_by_full_name


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

SENSITIVE_EXTENSIONS = {
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".p8",
}

SENSITIVE_FILENAMES = {
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
    "id_dsa",
    "credentials.json",
    "secrets.json",
    "service-account.json",
}

SUPPORTED_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx",
    ".java", ".cpp", ".c", ".h",
    ".html", ".css", ".sql",
    ".md", ".txt", ".json",
    ".yaml", ".yml", ".toml",
}

EXCLUDED_DIRECTORIES = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    "dist",
    "build",
    ".idea",
    ".vscode",
}

MAX_FILE_SIZE = 1_000_000
MAX_REPOSITORY_SIZE = 20_000_000
MAX_TOTAL_CHUNKS = 10_000
EXPECTED_EMBEDDING_DIMENSIONS = 384


# --------------------------------------------------
# FILE VALIDATION
# --------------------------------------------------

def validate_github_file(file_path: str):
    """Reject sensitive or unsafe GitHub file paths."""

    if not isinstance(file_path, str) or not file_path.strip():
        raise ValueError("File path cannot be empty")

    if "\\" in file_path or "\x00" in file_path:
        raise ValueError("Invalid file path")

    path = PurePosixPath(file_path)
    file_name = path.name.lower()

    if path.is_absolute() or ".." in path.parts:
        raise ValueError("Invalid file path")

    if (
        file_name == ".env"
        or file_name.startswith(".env.")
        or file_name in SENSITIVE_FILENAMES
        or path.suffix.lower() in SENSITIVE_EXTENSIONS
    ):
        raise ValueError(
            "Access to sensitive files is restricted."
        )

    return True


def validate_supported_file(file_path: str):
    """Check whether a file has a supported extension."""

    path = PurePosixPath(file_path)

    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            "Unsupported file format for RAG ingestion."
        )

    return True


def filter_repository_files(files: list):
    """Filter repository files before ingestion."""

    filtered_files = []

    for file in files:

        if not isinstance(file, dict):
            continue

        file_path = file.get("path", "")

        if not file_path:
            continue

        try:
            validate_github_file(file_path)
            validate_supported_file(file_path)

            path = PurePosixPath(file_path)

            if any(
                directory.lower() in EXCLUDED_DIRECTORIES
                for directory in path.parts[:-1]
            ):
                continue

            filtered_files.append(file)

        except ValueError:
            continue

    return filtered_files


# --------------------------------------------------
# BRANCH RESOLUTION
# --------------------------------------------------

def resolve_repository_branch(
    db: Session,
    repo_name: str,
    requested_branch: str = None
):
    """
    Resolve and validate the branch selected for RAG indexing.

    A repository can have only one indexed branch in the MVP.

    This function does not commit or update indexed_branch.
    """

    github_service = GitHubService()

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

    default_branch = (
        repository_details.get("default_branch")
        or repository.default_branch
    )

    if not default_branch:
        raise ValueError(
            "Unable to determine the repository's default branch."
        )

    selected_branch = (
        requested_branch
        or repository.indexed_branch
        or default_branch
    )

    if not selected_branch or not selected_branch.strip():
        raise ValueError("Branch name cannot be empty")

    selected_branch = selected_branch.strip()

    if (
        repository.indexed_branch
        and repository.indexed_branch != selected_branch
    ):
        raise ValueError(
            f"Repository is already indexed on branch "
            f"'{repository.indexed_branch}'. "
            f"Requested branch '{selected_branch}' is different. "
            "A deliberate reindex operation is required."
        )

    if not repository.indexed_branch:

        existing_documents = (
            db.query(Document)
            .filter(
                Document.repository_id == repository.id
            )
            .count()
        )

        if existing_documents > 0:
            raise ValueError(
                "This repository has previously indexed documents, "
                "but its indexed branch is unknown. "
                "Reconcile the existing documents before selecting "
                "a branch."
            )

    return repository, selected_branch


# --------------------------------------------------
# CONCURRENCY PROTECTION
# --------------------------------------------------

def lock_repository_for_ingestion(
    db: Session,
    repository_id: int,
    selected_branch: str
):
    """
    Lock the repository row before assigning its indexed branch.

    Prevents simultaneous ingestion requests from selecting
    different branches for the same repository.

    The latest indexed_branch value is refreshed after acquiring
    the PostgreSQL row lock.
    """

    locked_repository = (
        db.query(Repository)
        .filter(
            Repository.id == repository_id
        )
        .with_for_update()
        .populate_existing()
        .first()
    )

    if not locked_repository:
        raise ValueError("Repository not found.")

    current_branch = locked_repository.indexed_branch

    if current_branch and current_branch != selected_branch:
        raise ValueError(
            f"Repository is already indexed from branch "
            f"'{current_branch}'. Reindex before switching "
            f"to '{selected_branch}'."
        )

    if not current_branch:

        existing_documents = (
            db.query(Document)
            .filter(
                Document.repository_id == repository_id
            )
            .count()
        )

        if existing_documents > 0:
            raise ValueError(
                "Existing documents have no recorded indexed "
                "branch. Reindex the repository before ingestion."
            )

    locked_repository.indexed_branch = selected_branch

    return locked_repository


# --------------------------------------------------
# SINGLE FILE INGESTION
# --------------------------------------------------

def ingest_github_file(
    db: Session,
    repo_name: str,
    file_path: str,
    branch: str = None
):
    """
    Retrieve a GitHub file, save its metadata,
    and ingest its content into the RAG pipeline.

    The repository lock, document metadata, chunks and initial
    indexed_branch are committed together by ingest_text().
    """

    validate_github_file(file_path)
    validate_supported_file(file_path)

    repository, selected_branch = resolve_repository_branch(
        db=db,
        repo_name=repo_name,
        requested_branch=branch
    )

    repository_id = repository.id

    github_service = GitHubService()

    github_file = github_service.get_file_content(
        repo_name,
        file_path,
        branch=selected_branch
    )

    content = github_file["content"]

    if not content or not content.strip():
        raise ValueError("GitHub file is empty")

    actual_file_path = github_file["path"]

    validate_github_file(actual_file_path)
    validate_supported_file(actual_file_path)

    file_size = github_file.get("size")

    if (
        not isinstance(file_size, int)
        or isinstance(file_size, bool)
        or file_size < 0
    ):
        raise ValueError("Invalid GitHub file size")

    actual_content_size = len(content.encode("utf-8"))

    if (
        file_size > MAX_FILE_SIZE
        or actual_content_size > MAX_FILE_SIZE
    ):
        raise ValueError(
            "File exceeds the 1 MB indexing limit."
        )

    hash_input = (
        f"{repository.full_name}:"
        f"{actual_file_path}:"
        f"{content}"
    )

    content_hash = hashlib.sha256(
        hash_input.encode("utf-8")
    ).hexdigest()

    repository_full_name = repository.full_name

    try:

        # Acquire the repository lock before modifying data.
        repository = lock_repository_for_ingestion(
            db=db,
            repository_id=repository_id,
            selected_branch=selected_branch
        )

        # Re-query after acquiring the lock.
        # Another request may have inserted this file while
        # this request was waiting for the lock.
        document = (
            db.query(Document)
            .filter(
                Document.repository_id == repository_id,
                Document.file_path == actual_file_path
            )
            .first()
        )

        # Avoid duplicate document insertion and embedding work.
        if document and document.content_hash == content_hash:

            document_id = document.id
            document_name = document.file_name

            # Release the lock and close the no-op transaction.
            db.rollback()

            return {
                "document_id": document_id,
                "file_name": document_name,
                "repository": repository_full_name,
                "branch": selected_branch,
                "status": "already_indexed",
                "message": "File content has not changed."
            }

        if not document:

            document = Document(
                repository_id=repository_id,
                file_name=github_file["name"],
                file_path=actual_file_path,
                file_type=PurePosixPath(
                    actual_file_path
                ).suffix.lower(),
                file_size=file_size,
                content_hash=content_hash,
                description="GitHub repository file"
            )

            db.add(document)

        else:

            document.file_name = github_file["name"]

            document.file_type = PurePosixPath(
                actual_file_path
            ).suffix.lower()

            document.file_size = file_size
            document.content_hash = content_hash

        db.flush()

        result = ingest_text(
            db=db,
            document_id=document.id,
            content=content,
            file_path=actual_file_path
        )

        return {
            **result,
            "file_name": document.file_name,
            "repository": repository_full_name,
            "branch": selected_branch,
            "status": "completed"
        }

    except Exception:
        db.rollback()
        raise


# --------------------------------------------------
# BULK REPOSITORY INGESTION
# --------------------------------------------------

def ingest_github_repository(
    db: Session,
    repo_name: str,
    branch: str = None
):
    """
    Discover, filter, and ingest repository files.

    Files are committed individually.
    A failed file does not roll back previously
    successful file ingestion.

    Empty files are skipped instead of counted as failures.
    """

    repository, selected_branch = resolve_repository_branch(
        db=db,
        repo_name=repo_name,
        requested_branch=branch
    )

    github_service = GitHubService()

    all_files = github_service.get_all_repository_files(
        repo_name,
        branch=selected_branch
    )

    filtered_files = filter_repository_files(all_files)

    results = []

    for file in filtered_files:

        file_path = file["path"]

        if PurePosixPath(file_path).name == "__init__.py":

            results.append({
                "file_path": file_path,
                "status": "skipped",
                "message": "Python package marker file skipped."
            })

            continue

        try:

            result = ingest_github_file(
                db=db,
                repo_name=repo_name,
                file_path=file_path,
                branch=selected_branch
            )

            results.append({
                "file_path": file_path,
                **result
            })

        except ValueError as error:

            if str(error) == "GitHub file is empty":

                results.append({
                    "file_path": file_path,
                    "status": "skipped",
                    "message": "Empty file skipped."
                })

            else:

                results.append({
                    "file_path": file_path,
                    "status": "failed",
                    "message": str(error)
                })

        except Exception as error:

            results.append({
                "file_path": file_path,
                "status": "failed",
                "message": str(error)
            })

    completed = sum(
        1 for result in results
        if result["status"] == "completed"
    )

    already_indexed = sum(
        1 for result in results
        if result["status"] == "already_indexed"
    )

    skipped = sum(
        1 for result in results
        if result["status"] == "skipped"
    )

    failed = sum(
        1 for result in results
        if result["status"] == "failed"
    )

    return {
        "repository": repository.full_name,
        "branch": selected_branch,
        "total_discovered": len(all_files),
        "total_eligible": len(filtered_files),
        "total_ingested": completed,
        "already_indexed": already_indexed,
        "skipped": skipped,
        "failed": failed,
        "results": results
    }


# --------------------------------------------------
# ATOMIC REPOSITORY REINDEXING
# --------------------------------------------------

def reindex_github_repository(
    db: Session,
    repo_name: str,
    branch: str = None
):
    """
    Atomically replace all indexed documents and chunks
    for a repository using an immutable GitHub snapshot.

    GitHub retrieval and embedding generation happen before
    the database replacement transaction begins.
    """

    github_service = GitHubService()

    # -----------------------------------------
    # STEP 1: VALIDATE REPOSITORY
    # -----------------------------------------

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

    repository_id = repository.id
    full_name = repository.full_name

    selected_branch = (
        branch
        or repository.indexed_branch
        or repository_details["default_branch"]
    )

    if not selected_branch or not selected_branch.strip():
        raise ValueError("Unable to determine indexing branch")

    selected_branch = selected_branch.strip()

    # -----------------------------------------
    # STEP 2: CAPTURE IMMUTABLE SNAPSHOT
    # -----------------------------------------

    snapshot = github_service.get_repository_snapshot(
        full_name,
        selected_branch
    )

    selected_branch = snapshot["branch"]

    if not snapshot.get("commit_sha"):
        raise ValueError(
            "GitHub snapshot does not contain a commit SHA."
        )

    # -----------------------------------------
    # STEP 3: FILTER AND VALIDATE FILES
    # -----------------------------------------

    filtered_files = filter_repository_files(
        snapshot["files"]
    )

    eligible_files = []

    for file in filtered_files:

        if PurePosixPath(file["path"]).name == "__init__.py":
            continue

        file_size = file.get("size")

        if (
            not isinstance(file_size, int)
            or isinstance(file_size, bool)
            or file_size < 0
        ):
            raise ValueError(
                f"Invalid or missing file size: {file['path']}"
            )

        if file_size > MAX_FILE_SIZE:
            raise ValueError(
                f"File exceeds the 1 MB indexing limit: "
                f"{file['path']}"
            )

        if not file.get("sha"):
            raise ValueError(
                f"GitHub blob SHA is missing: {file['path']}"
            )

        eligible_files.append(file)

    if not eligible_files:
        raise ValueError(
            "No eligible files found. "
            "Existing index has been preserved."
        )

    # -----------------------------------------
    # STEP 4: PREPARE CONTENT AND EMBEDDINGS
    # -----------------------------------------

    prepared_documents = []

    total_bytes = 0
    total_chunks = 0

    for file in eligible_files:

        file_size = file["size"]
        total_bytes += file_size

        if total_bytes > MAX_REPOSITORY_SIZE:
            raise ValueError(
                "Repository exceeds the 20 MB indexing limit. "
                "Existing index has been preserved."
            )

        github_file = github_service.get_file_content_at_commit(
            repo_name=full_name,
            file_path=file["path"],
            blob_sha=file["sha"]
        )

        content = github_file["content"]

        if not content or not content.strip():
            continue

        if len(content.encode("utf-8")) > MAX_FILE_SIZE:
            raise ValueError(
                f"File content exceeds the 1 MB limit: "
                f"{file['path']}"
            )

        chunks = split_text(content)

        if not chunks:
            continue

        if total_chunks + len(chunks) > MAX_TOTAL_CHUNKS:
            raise ValueError(
                "Repository exceeds the 10,000 chunk indexing limit. "
                "Existing index has been preserved."
            )

        embeddings = embedding_generator.generate_embeddings(
            chunks
        )

        if len(chunks) != len(embeddings):
            raise ValueError(
                f"Embedding count mismatch: {file['path']}"
            )

        for embedding in embeddings:

            if len(embedding) != EXPECTED_EMBEDDING_DIMENSIONS:
                raise ValueError(
                    f"Invalid embedding dimensions: {file['path']}"
                )

        hash_input = (
            f"{full_name}:"
            f"{file['path']}:"
            f"{content}"
        )

        content_hash = hashlib.sha256(
            hash_input.encode("utf-8")
        ).hexdigest()

        prepared_documents.append({
            "name": github_file["name"],
            "path": file["path"],
            "size": file_size,
            "content_hash": content_hash,
            "chunks": chunks,
            "embeddings": embeddings
        })

        total_chunks += len(chunks)

    if not prepared_documents:
        raise ValueError(
            "No non-empty documents could be prepared. "
            "Existing index has been preserved."
        )

    # -----------------------------------------
    # STEP 5: ATOMIC DATABASE REPLACEMENT
    # -----------------------------------------

    # End the read transaction opened by earlier queries.
    db.rollback()

    try:

        with db.begin():

            # Serialize reindex operations for this repository.
            db.execute(
                text(
                    "SELECT pg_advisory_xact_lock("
                    "712345, :repository_id)"
                ),
                {"repository_id": repository_id}
            )

            # Lock the repository row.
            locked_repository = (
                db.query(Repository)
                .filter(
                    Repository.id == repository_id
                )
                .with_for_update()
                .populate_existing()
                .first()
            )

            if not locked_repository:
                raise ValueError(
                    "Repository no longer exists."
                )

            # Verify that the GitHub branch has not changed
            # since the snapshot was captured.
            github_repo = github_service._get_repo(full_name)

            latest_branch = github_repo.get_branch(
                selected_branch
            )

            latest_commit_sha = latest_branch.commit.sha

            if latest_commit_sha != snapshot["commit_sha"]:
                raise ValueError(
                    "Repository branch changed during reindexing. "
                    "Existing index has been preserved. "
                    "Please retry the operation."
                )

            # Delete old documents.
            # PostgreSQL CASCADE removes associated RAG chunks.
            db.query(Document).filter(
                Document.repository_id == repository_id
            ).delete(
                synchronize_session=False
            )

            db.flush()

            # Insert replacement documents and chunks.
            for item in prepared_documents:

                document = Document(
                    repository_id=repository_id,
                    file_name=item["name"],
                    file_path=item["path"],
                    file_type=PurePosixPath(
                        item["path"]
                    ).suffix.lower(),
                    file_size=item["size"],
                    content_hash=item["content_hash"],
                    description="GitHub repository file"
                )

                db.add(document)
                db.flush()

                chunk_records = []

                for index, (chunk, embedding) in enumerate(
                    zip(item["chunks"], item["embeddings"])
                ):

                    chunk_records.append(
                        RAGChunk(
                            document_id=document.id,
                            chunk_index=index,
                            content=chunk,
                            embedding=embedding,
                            file_path=item["path"]
                        )
                    )

                db.add_all(chunk_records)

            # Update indexed branch only inside this transaction.
            locked_repository.indexed_branch = selected_branch

            db.flush()

        return {
            "repository": full_name,
            "branch": selected_branch,
            "commit_sha": snapshot["commit_sha"],
            "total_discovered": snapshot["total_files"],
            "total_eligible": len(eligible_files),
            "total_ingested": len(prepared_documents),
            "total_chunks": total_chunks,
            "status": "completed",
            "message": "Repository reindexed successfully."
        }

    except Exception:
        db.rollback()
        raise


import os
from pathlib import Path

from app.mcp.workspace import (
    PROJECT_ROOT,
    EXCLUDED_DIRECTORIES,
    is_sensitive_file,
    validate_project_path,
)


MAX_READ_BYTES = 1_000_000
MAX_SEARCH_FILE_BYTES = 500_000
MAX_RESULTS_LIMIT = 200


def list_project_files(directory: str = ".", max_results: int = 100):
    """List permitted files inside the project directory."""

    if not isinstance(max_results, int) or isinstance(max_results, bool):
        raise ValueError("max_results must be an integer.")

    if not 1 <= max_results <= MAX_RESULTS_LIMIT:
        raise ValueError("max_results must be between 1 and 200.")

    target = validate_project_path(directory)

    if not target.is_dir():
        raise ValueError("The requested path is not a directory.")

    results = []

    for root, dirs, files in os.walk(target, topdown=True, followlinks=False):
        current = Path(root)

        dirs[:] = [
            name for name in dirs
            if name.lower() not in EXCLUDED_DIRECTORIES
            and not (current / name).is_symlink()
        ]

        for filename in sorted(files):
            file_path = current / filename

            if file_path.is_symlink() or is_sensitive_file(file_path):
                continue

            try:
                safe_path = validate_project_path(
                    file_path.relative_to(PROJECT_ROOT).as_posix()
                )
            except ValueError:
                continue

            if not safe_path.is_file():
                continue

            results.append(
                safe_path.relative_to(PROJECT_ROOT).as_posix()
            )

            if len(results) >= max_results:
                return {
                    "files": results,
                    "total_results": len(results),
                    "limit_reached": True,
                }

    return {
        "files": results,
        "total_results": len(results),
        "limit_reached": False,
    }


def read_project_file(path: str, max_chars: int = 20000):
    """Read a permitted UTF-8 text file from the project."""

    if not isinstance(max_chars, int) or isinstance(max_chars, bool):
        raise ValueError("max_chars must be an integer.")

    if not 1 <= max_chars <= 50000:
        raise ValueError("max_chars must be between 1 and 50000.")

    file_path = validate_project_path(path)

    if not file_path.is_file():
        raise ValueError("The requested file does not exist.")

    if file_path.stat().st_size > MAX_READ_BYTES:
        raise ValueError("File exceeds the maximum allowed size.")

    try:
        content = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise ValueError("Binary or unsupported text files cannot be read.")

    return {
        "path": file_path.relative_to(PROJECT_ROOT).as_posix(),
        "content": content[:max_chars],
        "truncated": len(content) > max_chars,
    }


def search_project_files(
    query: str,
    directory: str = ".",
    max_results: int = 50,
):
    """Search for text inside permitted project files."""

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if len(query) > 500:
        raise ValueError("Search query cannot exceed 500 characters.")

    if not isinstance(max_results, int) or isinstance(max_results, bool):
        raise ValueError("max_results must be an integer.")

    if not 1 <= max_results <= MAX_RESULTS_LIMIT:
        raise ValueError("max_results must be between 1 and 200.")

    target = validate_project_path(directory)

    if not target.is_dir():
        raise ValueError("The requested path is not a directory.")

    results = []
    search_term = query.casefold()

    for root, dirs, files in os.walk(target, topdown=True, followlinks=False):
        current = Path(root)

        dirs[:] = [
            name for name in dirs
            if name.lower() not in EXCLUDED_DIRECTORIES
            and not (current / name).is_symlink()
        ]

        for filename in sorted(files):
            file_path = current / filename

            if file_path.is_symlink() or is_sensitive_file(file_path):
                continue

            try:
                safe_path = validate_project_path(
                    file_path.relative_to(PROJECT_ROOT).as_posix()
                )

                if not safe_path.is_file():
                    continue

                if safe_path.stat().st_size > MAX_SEARCH_FILE_BYTES:
                    continue

                content = safe_path.read_text(encoding="utf-8")

            except (ValueError, UnicodeDecodeError, OSError):
                continue

            for line_number, line in enumerate(content.splitlines(), start=1):
                if search_term in line.casefold():
                    results.append({
                        "path": safe_path.relative_to(PROJECT_ROOT).as_posix(),
                        "line_number": line_number,
                        "line": line.strip()[:1000],
                    })

                    if len(results) >= max_results:
                        return {
                            "query": query,
                            "results": results,
                            "total_results": len(results),
                            "limit_reached": True,
                        }

    return {
        "query": query,
        "results": results,
        "total_results": len(results),
        "limit_reached": False,
    }

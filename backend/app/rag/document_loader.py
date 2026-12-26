from pathlib import Path


SUPPORTED_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx",
    ".java", ".cpp", ".c", ".h",
    ".html", ".css", ".sql",
    ".md", ".txt", ".json",
    ".yaml", ".yml", ".toml"
}


EXCLUDED_DIRECTORIES = {
    ".git",
    "venv",
    ".venv",
    "__pycache__",
    "node_modules",
    "dist",
    "build"
}


def load_file(file_path: str):
    """
    Read a supported source-code or documentation file.
    """

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")

    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        return None

    if path.name.lower() == ".env":
        return None

    try:
        content = path.read_text(
            encoding="utf-8",
            errors="ignore"
        )

        return {
            "file_name": path.name,
            "file_path": str(path),
            "content": content
        }

    except OSError as error:
        print(f"Could not read {path}: {error}")
        return None


def load_directory(directory_path: str):
    """
    Load supported files recursively from a directory.
    """

    root = Path(directory_path)

    if not root.is_dir():
        raise NotADirectoryError(
            f"Directory not found: {directory_path}"
        )

    documents = []

    for file_path in root.rglob("*"):

        if not file_path.is_file():
            continue

        if any(
            part in EXCLUDED_DIRECTORIES
            for part in file_path.parts
        ):
            continue

        document = load_file(str(file_path))

        if document is not None:
            documents.append(document)

    return documents
from pathlib import Path, PureWindowsPath


# -------------------------------------------------
# PROJECT ROOT
# -------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[3]


# -------------------------------------------------
# RESTRICTED DIRECTORIES
# -------------------------------------------------

EXCLUDED_DIRECTORIES = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".idea",
    ".vscode",
    "node_modules",
    "site-packages",
}


# -------------------------------------------------
# RESTRICTED FILES
# -------------------------------------------------

EXCLUDED_FILES = {
    ".env",
    "id_rsa",
    "id_ed25519",
    "credentials",
    "secrets.json",
    "secrets.yaml",
    "secrets.yml",
}


SENSITIVE_EXTENSIONS = {
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".crt",
    ".cer",
}


# -------------------------------------------------
# FILE SECURITY VALIDATION
# -------------------------------------------------

def is_sensitive_file(file_path: Path) -> bool:
    """Check whether a file contains potentially sensitive data."""

    name = file_path.name.lower()

    if name in EXCLUDED_FILES:
        return True

    if name.startswith(".env.") and name != ".env.example":
        return True

    if file_path.suffix.lower() in SENSITIVE_EXTENSIONS:
        return True

    return False


def validate_project_path(relative_path: str) -> Path:
    """
    Validate a relative path and ensure it stays inside
    the configured project directory.
    """

    if not isinstance(relative_path, str):
        raise ValueError("Path must be a string.")

    if not relative_path.strip():
        raise ValueError("Path cannot be empty.")

    normalized_path = relative_path.replace("\\", "/")

    windows_path = PureWindowsPath(relative_path)

    if windows_path.is_absolute() or windows_path.drive:
        raise ValueError("Absolute paths are not allowed.")

    requested_path = Path(normalized_path)

    if ".." in requested_path.parts:
        raise ValueError("Path traversal is not allowed.")

    resolved_path = (PROJECT_ROOT / requested_path).resolve()

    try:
        resolved_path.relative_to(PROJECT_ROOT)
    except ValueError:
        raise ValueError("Access outside the project directory is forbidden.")

    relative_parts = resolved_path.relative_to(PROJECT_ROOT).parts

    if any(
        part.lower() in EXCLUDED_DIRECTORIES
        for part in relative_parts
    ):
        raise ValueError("Access to restricted directories is forbidden.")

    if is_sensitive_file(resolved_path):
        raise ValueError("Access to sensitive files is restricted.")

    return resolved_path
from app.rag.github_ingestion import (
    validate_github_file,
    validate_supported_file
)

test_files = [
    "README.md",
    "app/main.py",
    "app/services/github_service.py",
    "config.yaml"
]

for file_path in test_files:

    try:
        validate_github_file(file_path)
        validate_supported_file(file_path)

        print(f"{file_path}: ALLOWED")

    except ValueError as error:
        print(f"{file_path}: BLOCKED - {error}")
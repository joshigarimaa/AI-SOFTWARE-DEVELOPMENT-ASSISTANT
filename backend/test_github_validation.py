
from app.rag.github_ingestion import filter_repository_files


def test_filter_repository_files():

    test_files = [
        {"path": "README.md"},
        {"path": "app/main.py"},
        {"path": "app/services/github_service.py"},
        {"path": ".env"},
        {"path": "config/secrets.pem"},
        {"path": ".venv/lib/python/site.py"},
        {"path": "node_modules/package/index.js"},
        {"path": "__pycache__/main.pyc"},
        {"path": "docs/guide.txt"},
        {"path": "image.png"}
    ]

    filtered_files = filter_repository_files(test_files)

    allowed_paths = {
        file["path"] for file in filtered_files
    }

    expected_paths = {
        "README.md",
        "app/main.py",
        "app/services/github_service.py",
        "docs/guide.txt"
    }

    assert allowed_paths == expected_paths

    # Sensitive files must never be included
    assert ".env" not in allowed_paths
    assert "config/secrets.pem" not in allowed_paths

    # Unsupported files must be excluded
    assert "image.png" not in allowed_paths

    print("\nGitHub file filtering test passed!")

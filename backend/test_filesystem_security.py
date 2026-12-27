
import pytest

from app.mcp.filesystem_tools import (
    read_project_file,
    list_project_files,
    search_project_files,
)


@pytest.mark.parametrize(
    "operation",
    [
        lambda: read_project_file("../outside.txt"),
        lambda: read_project_file(".env"),
        lambda: list_project_files(".git"),
        lambda: list_project_files(".venv"),
        lambda: search_project_files(""),
        lambda: list_project_files(".", 500),
    ],
)
def test_filesystem_security_blocks_invalid_access(operation):
    with pytest.raises(ValueError):
        operation()

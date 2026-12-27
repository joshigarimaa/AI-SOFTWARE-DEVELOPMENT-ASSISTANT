
import pytest

from pathlib import Path

from app.mcp.test_execution import (
    BACKEND_ROOT,
    MAX_OUTPUT_CHARS,
    _validate_test_path,
    _parse_test_summary,
    _limit_output,
    _to_text,
)


# ---------------------------------
# TEST PATH VALIDATION
# ---------------------------------

def test_validate_complete_test_suite():
    assert _validate_test_path(".") == "."


def test_validate_existing_test_file():
    result = _validate_test_path("test_mcp_git.py")

    assert result == "test_mcp_git.py"


def test_reject_absolute_test_path():
    absolute_path = str(BACKEND_ROOT / "test_mcp_git.py")

    with pytest.raises(ValueError):
        _validate_test_path(absolute_path)


@pytest.mark.parametrize(
    "invalid_path",
    [
        "../test_mcp_git.py",
        "..\\test_mcp_git.py",
        "folder/../test_mcp_git.py",
    ],
)
def test_reject_path_traversal(invalid_path):
    with pytest.raises(ValueError):
        _validate_test_path(invalid_path)


def test_reject_non_test_file():
    with pytest.raises(ValueError):
        _validate_test_path("conftest.py")


def test_reject_missing_test_file():
    with pytest.raises(ValueError):
        _validate_test_path("test_file_that_does_not_exist.py")


def test_reject_empty_test_path():
    with pytest.raises(ValueError):
        _validate_test_path("")


# ---------------------------------
# TEST SUMMARY PARSER
# ---------------------------------

def test_parse_test_summary():
    output = (
        "10 passed, 2 failed, 1 error, "
        "3 skipped, 1 xfailed, 1 xpassed, "
        "2 deselected in 5.20s"
    )

    summary = _parse_test_summary(output)

    assert summary["passed"] == 10
    assert summary["failed"] == 2
    assert summary["errors"] == 1
    assert summary["skipped"] == 3
    assert summary["xfailed"] == 1
    assert summary["xpassed"] == 1
    assert summary["deselected"] == 2
    assert summary["total"] == 18


def test_parse_empty_test_summary():
    summary = _parse_test_summary("No tests were executed.")

    assert summary["total"] == 0
    assert summary["passed"] == 0
    assert summary["failed"] == 0


# ---------------------------------
# TEST OUTPUT LIMIT
# ---------------------------------

def test_output_within_limit():
    original = "Test output is successful."

    output, truncated = _limit_output(original)

    assert output == original
    assert truncated is False


def test_large_output_is_truncated():
    original = "A" * (MAX_OUTPUT_CHARS + 1000)

    output, truncated = _limit_output(original)

    assert len(output) == MAX_OUTPUT_CHARS
    assert truncated is True
    assert output.startswith("[Earlier output truncated]")


# ---------------------------------
# TEST OUTPUT CONVERSION
# ---------------------------------

def test_convert_bytes_to_text():
    assert _to_text(b"pytest passed") == "pytest passed"


def test_convert_none_to_empty_text():
    assert _to_text(None) == ""


import pytest

from app.mcp.code_review import (
    review_code_file,
    review_code_changes,
    get_code_review_summary,
)


TEST_FILE = "backend/app/mcp/workspace.py"


# ---------------------------------
# SINGLE FILE REVIEW TESTS
# ---------------------------------

def test_review_code_file_success():
    result = review_code_file(TEST_FILE)

    assert "reviews" in result
    assert result["review_type"] == "single_file"

    review = result["reviews"][0]

    assert review["status"] == "success"
    assert review["file"] == TEST_FILE
    assert isinstance(review["findings"], list)
    assert isinstance(review["metrics"], dict)


def test_review_code_file_invalid_path():
    result = review_code_file("../outside.py")

    assert result["status"] == "error"


def test_review_code_file_rejects_non_python_file():
    result = review_code_file("README.md")

    assert result["status"] == "error"


def test_review_code_file_rejects_sensitive_file():
    result = review_code_file("backend/.env")

    assert result["status"] == "error"


# ---------------------------------
# FINDING STRUCTURE TESTS
# ---------------------------------

def test_review_findings_have_required_fields():
    result = review_code_file(TEST_FILE)

    assert result["reviews"][0]["status"] == "success"

    for finding in result["reviews"][0]["findings"]:
        assert finding["category"] in {
            "quality",
            "complexity",
            "security",
        }

        assert finding["severity"] in {
            "high",
            "medium",
            "low",
        }

        assert "message" in finding
        assert "suggestion" in finding


# ---------------------------------
# SUMMARY TESTS
# ---------------------------------

def test_review_summary_success():
    review_code_file(TEST_FILE)

    result = get_code_review_summary()

    assert result["status"] == "success"
    assert result["review_type"] == "single_file"

    summary = result["summary"]

    assert summary["files_reviewed"] == 1
    assert isinstance(summary["total_findings"], int)

    assert set(summary["severity_counts"]) == {
        "high",
        "medium",
        "low",
    }


def test_review_summary_before_any_review(monkeypatch):
    import app.mcp.code_review as code_review

    monkeypatch.setattr(
        code_review,
        "_latest_review",
        None,
    )

    result = get_code_review_summary()

    assert result["status"] == "no_review"


# ---------------------------------
# CHANGED FILE REVIEW TESTS
# ---------------------------------

def test_review_code_changes_success():
    result = review_code_changes()

    assert result["review_type"] == "changed_files"
    assert isinstance(result["reviews"], list)
    assert isinstance(result["summary"], dict)


def test_review_code_changes_detects_python_files(monkeypatch):
    import app.mcp.code_review as code_review

    monkeypatch.setattr(
        code_review,
        "_get_changed_python_files",
        lambda: [TEST_FILE],
    )

    result = review_code_changes()

    assert len(result["reviews"]) == 1
    assert result["reviews"][0]["status"] == "success"


def test_review_code_changes_ignores_invalid_paths(monkeypatch):
    import app.mcp.code_review as code_review

    monkeypatch.setattr(
        code_review,
        "_get_changed_python_files",
        lambda: ["../outside.py"],
    )

    result = review_code_changes()

    assert result["reviews"] == []
    assert result["summary"]["files_reviewed"] == 0


# ---------------------------------
# INPUT VALIDATION TESTS
# ---------------------------------

@pytest.mark.parametrize(
    "invalid_path",
    [
        "",
        "../outside.py",
        "backend/.env",
        "backend/app/mcp/server.py.txt",
    ],
)
def test_review_rejects_invalid_files(invalid_path):
    result = review_code_file(invalid_path)

    assert result["status"] == "error"

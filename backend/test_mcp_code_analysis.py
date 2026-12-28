
import pytest

from app.mcp.code_analysis import (
    analyze_code_quality,
    analyze_code_complexity,
    analyze_code_security,
)


TEST_FILE = "backend/app/mcp/workspace.py"


# ---------------------------------
# CODE QUALITY TESTS
# ---------------------------------

def test_code_quality_analysis_success():
    result = analyze_code_quality(TEST_FILE)

    assert result["status"] == "success"
    assert result["tool"] == "ruff"
    assert result["file"] == TEST_FILE
    assert isinstance(result["total_issues"], int)
    assert isinstance(result["issues"], list)


def test_code_quality_analysis_invalid_path():
    result = analyze_code_quality("../outside.py")

    assert result["status"] == "error"


# ---------------------------------
# CODE COMPLEXITY TESTS
# ---------------------------------

def test_code_complexity_analysis_success():
    result = analyze_code_complexity(TEST_FILE)

    assert result["status"] == "success"
    assert result["tool"] == "radon"
    assert result["file"] == TEST_FILE
    assert isinstance(result["maintainability_index"], float)
    assert isinstance(result["functions_and_classes"], list)


def test_code_complexity_invalid_path():
    result = analyze_code_complexity("../outside.py")

    assert result["status"] == "error"


def test_code_complexity_contains_function_details():
    result = analyze_code_complexity(TEST_FILE)

    assert result["status"] == "success"

    for item in result["functions_and_classes"]:
        assert "name" in item
        assert "complexity" in item
        assert "rank" in item


# ---------------------------------
# SECURITY ANALYSIS TESTS
# ---------------------------------

def test_code_security_analysis_success():
    result = analyze_code_security(TEST_FILE)

    assert result["status"] == "success"
    assert result["tool"] == "bandit"
    assert result["file"] == TEST_FILE
    assert isinstance(result["total_issues"], int)
    assert isinstance(result["findings"], list)


def test_code_security_invalid_path():
    result = analyze_code_security("../outside.py")

    assert result["status"] == "error"


def test_code_security_severity_counts():
    result = analyze_code_security(TEST_FILE)

    assert result["status"] == "success"

    counts = result["severity_counts"]

    assert "high" in counts
    assert "medium" in counts
    assert "low" in counts


# ---------------------------------
# FILE VALIDATION TESTS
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
def test_analysis_rejects_invalid_files(invalid_path):
    quality = analyze_code_quality(invalid_path)
    complexity = analyze_code_complexity(invalid_path)
    security = analyze_code_security(invalid_path)

    assert quality["status"] == "error"
    assert complexity["status"] == "error"
    assert security["status"] == "error"


import json
import subprocess
import sys
from pathlib import Path

from radon.complexity import cc_rank, cc_visit
from radon.metrics import mi_visit

from app.mcp.workspace import PROJECT_ROOT, validate_project_path


MAX_FILE_SIZE = 1_000_000
ANALYSIS_TIMEOUT_SECONDS = 30


# ---------------------------------
# COMMON FILE VALIDATION
# ---------------------------------

def _get_python_file(relative_path: str) -> tuple[Path, str]:
    """Validate a project-relative Python file for static analysis."""

    if not isinstance(relative_path, str) or not relative_path.strip():
        raise ValueError("File path cannot be empty.")

    normalized_path = relative_path.replace("\\", "/")
    candidate = PROJECT_ROOT / normalized_path

    # Reject symbolic links in the requested path.
    current = PROJECT_ROOT
    for part in Path(normalized_path).parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("Symbolic links are not allowed.")

    file_path = validate_project_path(relative_path)

    if file_path.suffix.lower() != ".py":
        raise ValueError("Only Python files can be analyzed.")

    if not file_path.exists() or not file_path.is_file():
        raise FileNotFoundError("The requested Python file does not exist.")

    if file_path.stat().st_size > MAX_FILE_SIZE:
        raise ValueError("File exceeds the 1 MB analysis limit.")

    try:
        source_code = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise ValueError("File must contain valid UTF-8 text.")

    return file_path, source_code


def _relative_path(file_path: Path) -> str:
    """Return a project-relative path instead of exposing absolute paths."""
    return file_path.relative_to(PROJECT_ROOT).as_posix()


def _run_json_tool(command: list[str]) -> dict:
    """Run a fixed static-analysis command without using a shell."""

    try:
        result = subprocess.run(
            command,
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            timeout=ANALYSIS_TIMEOUT_SECONDS,
            shell=False,
            check=False,
        )

    except subprocess.TimeoutExpired:
        raise RuntimeError("Code analysis timed out.")

    except OSError as exc:
        raise RuntimeError(f"Could not start analysis tool: {exc}")

    if result.returncode not in (0, 1):
        message = result.stderr.strip() or "Analysis tool execution failed."
        raise RuntimeError(message[:3000])

    try:
        return json.loads(result.stdout or "[]")
    except json.JSONDecodeError:
        raise RuntimeError("Analysis tool returned invalid JSON.")


# ---------------------------------
# 1. CODE QUALITY ANALYSIS
# ---------------------------------

def analyze_code_quality(file_path: str) -> dict:
    """
    Analyze Python code quality using Ruff.

    Detects linting issues and provides their locations.
    Does not modify the source file.
    """

    try:
        validated_file, _ = _get_python_file(file_path)

        findings = _run_json_tool([
            sys.executable,
            "-m",
            "ruff",
            "check",
            "--output-format",
            "json",
            str(validated_file),
        ])

        issues = []

        for finding in findings:
            location = finding.get("location", {})
            end_location = finding.get("end_location", {})

            issues.append({
                "code": finding.get("code"),
                "message": finding.get("message"),
                "line": location.get("row"),
                "column": location.get("column"),
                "end_line": end_location.get("row"),
                "end_column": end_location.get("column"),
                "fixable": finding.get("fix") is not None,
            })

        return {
            "status": "success",
            "tool": "ruff",
            "file": _relative_path(validated_file),
            "total_issues": len(issues),
            "issues": issues,
        }

    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        return {
            "status": "error",
            "tool": "ruff",
            "message": str(exc),
        }


# ---------------------------------
# 2. CODE COMPLEXITY ANALYSIS
# ---------------------------------

def analyze_code_complexity(file_path: str) -> dict:
    """
    Analyze Python code complexity using Radon.

    Reports cyclomatic complexity and maintainability index.
    Does not modify or execute the source file.
    """

    try:
        validated_file, source_code = _get_python_file(file_path)

        complexity_blocks = cc_visit(source_code)
        maintainability_index = mi_visit(source_code, multi=True)

        functions = []

        for block in complexity_blocks:
            functions.append({
                "name": block.name,
                "type": block.__class__.__name__,
                "line": block.lineno,
                "complexity": block.complexity,
                "rank": cc_rank(block.complexity),
            })

        return {
            "status": "success",
            "tool": "radon",
            "file": _relative_path(validated_file),
            "maintainability_index": round(maintainability_index, 2),
            "total_functions_and_classes": len(functions),
            "functions_and_classes": functions,
        }

    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        return {
            "status": "error",
            "tool": "radon",
            "message": str(exc),
        }


# ---------------------------------
# 3. SECURITY ANALYSIS
# ---------------------------------

def analyze_code_security(file_path: str) -> dict:
    """
    Analyze Python code security using Bandit.

    Reports potential security issues without modifying source code.
    """

    try:
        validated_file, _ = _get_python_file(file_path)

        report = _run_json_tool([
            sys.executable,
            "-m",
            "bandit",
            "-f",
            "json",
            str(validated_file),
        ])

        findings = []

        for finding in report.get("results", []):
            findings.append({
                "test_id": finding.get("test_id"),
                "issue": finding.get("issue_text"),
                "severity": finding.get("issue_severity"),
                "confidence": finding.get("issue_confidence"),
                "line": finding.get("line_number"),
                "code": finding.get("code"),
            })

        metrics = report.get("metrics", {})
        file_metrics = metrics.get("_totals", {})

        return {
            "status": "success",
            "tool": "bandit",
            "file": _relative_path(validated_file),
            "total_issues": len(findings),
            "severity_counts": {
                "high": file_metrics.get("SEVERITY.HIGH", 0),
                "medium": file_metrics.get("SEVERITY.MEDIUM", 0),
                "low": file_metrics.get("SEVERITY.LOW", 0),
            },
            "findings": findings,
        }

    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        return {
            "status": "error",
            "tool": "bandit",
            "message": str(exc),
        }

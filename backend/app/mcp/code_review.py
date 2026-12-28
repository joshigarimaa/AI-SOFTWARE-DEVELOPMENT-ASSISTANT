
import subprocess

from app.mcp.code_analysis import (
    analyze_code_complexity,
    analyze_code_quality,
    analyze_code_security,
)
from app.mcp.workspace import (
    PROJECT_ROOT,
    validate_project_path,
)

MAX_CHANGED_FILES = 30
MAX_REVIEW_FINDINGS = 500
MAX_FILE_SIZE = 1_000_000

_latest_review = None


# ---------------------------------
# REVIEW HELPERS
# ---------------------------------

def _is_test_file(file_path: str) -> bool:
    """Identify Python test files."""

    normalized_path = file_path.replace("\\", "/").lower()
    filename = normalized_path.rsplit("/", 1)[-1]

    return (
        filename.startswith("test_")
        or filename.endswith("_test.py")
        or "/tests/" in f"/{normalized_path}/"
    )


def _get_severity(finding: dict, category: str) -> str:
    """Determine review finding severity."""

    if category == "security":
        severity = str(
            finding.get("severity")
            or finding.get("issue_severity")
            or ""
        ).lower()

        if severity == "high":
            return "high"
        if severity == "medium":
            return "medium"

        return "low"

    if category == "complexity":
        rank = str(finding.get("rank", "")).upper()

        if rank in {"E", "F"}:
            return "high"
        if rank in {"C", "D"}:
            return "medium"

        return "low"

    code = str(finding.get("code", "")).upper()

    if code.startswith(("S", "B")):
        return "high"

    if code.startswith(("F", "E")):
        return "medium"

    return "low"


def _get_suggestion(finding: dict, category: str) -> str:
    """Generate a practical suggestion for a finding."""

    if category == "security":
        return (
            "Review this security finding and use a safer "
            "implementation where necessary."
        )

    if category == "complexity":
        return (
            "Consider simplifying this function by extracting "
            "smaller functions or reducing nested conditions."
        )

    return (
        "Review this linting issue and follow the recommended "
        "Python coding practices."
    )


def _append_findings(
    findings: list,
    source_findings: list,
    category: str,
    file_path: str,
) -> None:
    """Convert analysis results into a common review format."""

    for finding in source_findings:
        code = (
            finding.get("code")
            or finding.get("test_id")
        )

        # A/B complexity rankings are normal and are not
        # reported as review findings.
        if category == "complexity":
            rank = str(finding.get("rank", "")).upper()

            if rank not in {"C", "D", "E", "F"}:
                continue

        # Bandit B101 is commonly triggered by assert statements
        # in tests. It is not useful as a test-code warning here.
        if (
            category == "security"
            and _is_test_file(file_path)
            and code == "B101"
        ):
            continue

        findings.append({
            "category": category,
            "severity": _get_severity(finding, category),
            "file": finding.get("file") or file_path,
            "line": (
                finding.get("line")
                or finding.get("line_number")
            ),
            "code": code,
            "message": (
                finding.get("message")
                or finding.get("issue")
                or (
                    f"Cyclomatic complexity: "
                    f"{finding.get('complexity')}"
                )
            ),
            "suggestion": _get_suggestion(finding, category),
        })


def _review_validated_file(file_path: str) -> dict:
    """Run all three static-analysis tools on a validated Python file."""

    quality = analyze_code_quality(file_path)
    complexity = analyze_code_complexity(file_path)
    security = analyze_code_security(file_path)

    results = {
        "quality": quality,
        "complexity": complexity,
        "security": security,
    }

    errors = {
        category: result.get("message", "Analysis failed.")
        for category, result in results.items()
        if result.get("status") != "success"
    }

    if errors:
        return {
            "status": "error",
            "file": file_path,
            "errors": errors,
        }

    findings = []

    _append_findings(
        findings,
        quality.get("issues", []),
        "quality",
        file_path,
    )

    _append_findings(
        findings,
        complexity.get("functions_and_classes", []),
        "complexity",
        file_path,
    )

    _append_findings(
        findings,
        security.get("findings", []),
        "security",
        file_path,
    )

    return {
        "status": "success",
        "file": file_path,
        "total_findings": len(findings),
        "findings": findings,
        "metrics": {
            "quality_issues": quality.get("total_issues", 0),
            "maintainability_index": (
                complexity.get("maintainability_index")
            ),
            "security_issues": security.get("total_issues", 0),
        },
    }


def _build_summary(reviews: list) -> dict:
    """Build aggregate review statistics."""

    findings = [
        finding
        for review in reviews
        if review.get("status") == "success"
        for finding in review.get("findings", [])
    ]

    return {
        "files_reviewed": sum(
            review.get("status") == "success"
            for review in reviews
        ),
        "files_with_errors": sum(
            review.get("status") == "error"
            for review in reviews
        ),
        "total_findings": len(findings),
        "severity_counts": {
            severity: sum(
                finding["severity"] == severity
                for finding in findings
            )
            for severity in ("high", "medium", "low")
        },
        "category_counts": {
            category: sum(
                finding["category"] == category
                for finding in findings
            )
            for category in ("quality", "complexity", "security")
        },
    }


# ---------------------------------
# REVIEW ONE PYTHON FILE
# ---------------------------------

def review_code_file(file_path: str) -> dict:
    """
    Perform a combined static-analysis review of one Python file.

    This tool never modifies source code.
    """

    global _latest_review

    try:
        validated_file = validate_project_path(file_path)

        if validated_file.suffix.lower() != ".py":
            raise ValueError("Only Python files can be reviewed.")

        if not validated_file.exists() or not validated_file.is_file():
            raise FileNotFoundError(
                "The requested Python file does not exist."
            )

        if validated_file.stat().st_size > MAX_FILE_SIZE:
            raise ValueError("File exceeds the 1 MB review limit.")

        relative_path = validated_file.relative_to(
            PROJECT_ROOT
        ).as_posix()

        review = _review_validated_file(relative_path)

        _latest_review = {
            "review_type": "single_file",
            "reviews": [review],
            "summary": _build_summary([review]),
        }

        return _latest_review

    except (ValueError, FileNotFoundError, OSError) as exc:
        return {
            "status": "error",
            "message": str(exc),
        }


# ---------------------------------
# REVIEW MODIFIED PYTHON FILES
# ---------------------------------

def _get_changed_python_files() -> list[str]:
    """Retrieve modified, staged, and untracked Python files."""

    result = subprocess.run(
        [
            "git",
            "status",
            "--porcelain",
            "--untracked-files=all",
        ],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
        shell=False,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(
            result.stderr.strip()[:2000]
            or "Could not retrieve Git changes."
        )

    changed_files = set()

    for line in result.stdout.splitlines():
        if len(line) < 4:
            continue

        path = line[3:].strip()

        # Rename records may contain two paths.
        if " -> " in path:
            path = path.split(" -> ", 1)[1]

        # Handle quoted paths conservatively.
        if path.startswith('"') or path.endswith('"'):
            continue

        if path.lower().endswith(".py"):
            changed_files.add(path.replace("\\", "/"))

    return sorted(changed_files)[:MAX_CHANGED_FILES]


def review_code_changes() -> dict:
    """
    Review changed Python files in the Git working tree.

    Includes staged, unstaged, and untracked files.
    Does not review deleted files or modify any files.
    """

    global _latest_review

    try:
        changed_files = _get_changed_python_files()
        reviews = []

        for relative_path in changed_files:
            try:
                validated_file = validate_project_path(relative_path)

                if not validated_file.exists():
                    continue

                if not validated_file.is_file():
                    continue

                if validated_file.suffix.lower() != ".py":
                    continue

                if validated_file.stat().st_size > MAX_FILE_SIZE:
                    continue

                safe_path = validated_file.relative_to(
                    PROJECT_ROOT
                ).as_posix()

                reviews.append(
                    _review_validated_file(safe_path)
                )

            except (ValueError, OSError):
                continue

        _latest_review = {
            "review_type": "changed_files",
            "detected_changed_files": len(changed_files),
            "reviews": reviews,
            "summary": _build_summary(reviews),
        }

        total_findings = sum(
            review.get("total_findings", 0)
            for review in reviews
        )

        if total_findings > MAX_REVIEW_FINDINGS:
            remaining = MAX_REVIEW_FINDINGS
            limited_reviews = []

            for review in reviews:
                limited_review = dict(review)
                review_findings = review.get("findings", [])

                limited_findings = review_findings[:remaining]
                limited_review["findings"] = limited_findings
                limited_review["total_findings"] = len(
                    limited_findings
                )

                limited_reviews.append(limited_review)
                remaining -= len(limited_findings)

            _latest_review["reviews"] = limited_reviews
            _latest_review["summary"] = _build_summary(
                limited_reviews
            )

        return _latest_review

    except (
        OSError,
        RuntimeError,
        subprocess.SubprocessError,
    ) as exc:
        return {
            "status": "error",
            "message": str(exc),
        }


# ---------------------------------
# LATEST REVIEW SUMMARY
# ---------------------------------

def get_code_review_summary() -> dict:
    """Retrieve the summary of the latest code review."""

    if _latest_review is None:
        return {
            "status": "no_review",
            "message": "No code review has been performed yet.",
        }

    return {
        "status": "success",
        "review_type": _latest_review["review_type"],
        "summary": _latest_review["summary"],
    }

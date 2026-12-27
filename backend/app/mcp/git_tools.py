
import re
import subprocess

from app.mcp.workspace import PROJECT_ROOT


# -------------------------------------------------
# GIT CONFIGURATION
# -------------------------------------------------

GIT_TIMEOUT_SECONDS = 15
MAX_OUTPUT_CHARS = 20000
MAX_LOG_LIMIT = 50


# -------------------------------------------------
# SECURE GIT COMMAND EXECUTION
# -------------------------------------------------

def _run_git_command(arguments: list[str]) -> dict:
    """
    Execute an approved Git command inside the project root.

    Uses subprocess argument lists, shell=False and a timeout.
    """

    if not isinstance(arguments, list) or not arguments:
        raise ValueError("Invalid Git command.")

    try:
        result = subprocess.run(
            ["git", *arguments],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=GIT_TIMEOUT_SECONDS,
            shell=False,
            check=False,
        )

    except subprocess.TimeoutExpired:
        return {"error": "Git command timed out."}

    except FileNotFoundError:
        return {"error": "Git executable was not found."}

    if result.returncode != 0:
        return {
            "error": result.stderr.strip()[:2000] or "Git command failed."
        }

    return {
        "output": result.stdout[:MAX_OUTPUT_CHARS],
        "truncated": len(result.stdout) > MAX_OUTPUT_CHARS,
    }


# -------------------------------------------------
# INPUT VALIDATION
# -------------------------------------------------

def _validate_commit_reference(commit: str) -> str:
    """Allow only safe commit hashes and simple Git references."""

    if not isinstance(commit, str) or not commit.strip():
        raise ValueError("Commit reference cannot be empty.")

    commit = commit.strip()

    if len(commit) > 100:
        raise ValueError("Commit reference is too long.")

    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._/-]*",
        commit,
    ):
        raise ValueError("Invalid commit reference.")

    if ".." in commit or commit.startswith("-"):
        raise ValueError("Invalid commit reference.")

    return commit


def _validate_branch_name(branch: str) -> str:
    """Validate a Git branch name without accepting command options."""

    if not isinstance(branch, str) or not branch.strip():
        raise ValueError("Branch name cannot be empty.")

    branch = branch.strip()

    if len(branch) > 200 or branch.startswith("-"):
        raise ValueError("Invalid branch name.")

    result = _run_git_command(
        ["check-ref-format", "--branch", branch]
    )

    if "error" in result:
        raise ValueError("Invalid branch name.")

    return branch


# -------------------------------------------------
# GIT STATUS
# -------------------------------------------------

def git_status() -> dict:
    """Get the current Git working-tree status."""

    return _run_git_command(
        ["status", "--short", "--branch"]
    )


# -------------------------------------------------
# GIT LOG
# -------------------------------------------------

def git_log(limit: int = 10) -> dict:
    """Get recent Git commits."""

    if not isinstance(limit, int) or isinstance(limit, bool):
        raise ValueError("Limit must be an integer.")

    if not 1 <= limit <= MAX_LOG_LIMIT:
        raise ValueError("Limit must be between 1 and 50.")

    return _run_git_command(
        [
            "log",
            f"-{limit}",
            "--date=iso",
            "--pretty=format:%H%n%an%n%ad%n%s",
        ]
    )


# -------------------------------------------------
# GIT DIFF
# -------------------------------------------------

def git_diff(staged: bool = False) -> dict:
    """Get working-tree changes or staged changes."""

    if not isinstance(staged, bool):
        raise ValueError("staged must be a boolean.")

    arguments = ["diff", "--no-ext-diff", "--no-color"]

    if staged:
        arguments.append("--cached")

    return _run_git_command(arguments)


# -------------------------------------------------
# GIT BRANCH LIST
# -------------------------------------------------

def git_list_branches() -> dict:
    """List local Git branches."""

    return _run_git_command(
        ["branch", "--list", "--no-color"]
    )


# -------------------------------------------------
# GIT SHOW COMMIT
# -------------------------------------------------

def git_show_commit(commit: str = "HEAD") -> dict:
    """Show details of a specific Git commit."""

    commit = _validate_commit_reference(commit)

    return _run_git_command(
        [
            "show",
            "--no-ext-diff",
            "--no-color",
            "--format=fuller",
            "--stat",
            commit,
            "--",
        ]
    )

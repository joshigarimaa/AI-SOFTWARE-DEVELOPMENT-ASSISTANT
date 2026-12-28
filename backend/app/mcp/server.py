
from app.mcp.code_analysis import (
    analyze_code_complexity as execute_code_complexity_analysis,
)
from app.mcp.code_analysis import analyze_code_quality as execute_code_quality_analysis
from app.mcp.code_analysis import (
    analyze_code_security as execute_code_security_analysis,
)
from app.mcp.code_review import get_code_review_summary as retrieve_code_review_summary
from app.mcp.code_review import review_code_changes as execute_code_changes_review
from app.mcp.code_review import review_code_file as execute_code_review
from app.mcp.filesystem_tools import list_project_files as filesystem_list_project_files
from app.mcp.filesystem_tools import read_project_file as filesystem_read_project_file
from app.mcp.filesystem_tools import (
    search_project_files as filesystem_search_project_files,
)
from app.mcp.git_tools import git_diff as execute_git_diff
from app.mcp.git_tools import git_list_branches as execute_git_list_branches
from app.mcp.git_tools import git_log as execute_git_log
from app.mcp.git_tools import git_show_commit as execute_git_show_commit
from app.mcp.git_tools import git_status as execute_git_status
from app.mcp.test_execution import get_test_results as retrieve_test_results
from app.mcp.test_execution import get_test_summary as retrieve_test_summary
from app.mcp.test_execution import run_pytest as execute_pytest
from app.services.github_service import GitHubService
from fastmcp import FastMCP

# ---------------------------------
# INITIALIZE MCP SERVER
# ---------------------------------

mcp = FastMCP(
    name="AI Software Development Assistant"
)


# ---------------------------------
# PROJECT INFORMATION TOOLS
# ---------------------------------

@mcp.tool()
def get_project_info():
    """Get basic information about the AI Software Development Assistant."""

    return {
        "project": "AI Software Development Assistant",
        "description": "AI-powered assistant using RAG, MCP, and AI Agents",
        "status": "active"
    }


@mcp.tool()
def get_project_capabilities():
    """Get the capabilities of the AI Software Development Assistant."""

    return [
        "GitHub repository analysis",
        "Document ingestion",
        "Semantic code search",
        "RAG-based question answering",
        "LLM-powered responses",
        "Database management",
        "MCP tool integration",
        "Automated test execution",
        "Test result reporting"
    ]


# ---------------------------------
# GITHUB REPOSITORY TOOLS
# ---------------------------------

@mcp.tool()
def get_github_repository(repo_name: str):
    """Get details of a GitHub repository."""

    github_service = GitHubService()
    return github_service.get_repository_details(repo_name)


@mcp.tool()
def get_github_repositories():
    """Get all repositories accessible to the authenticated GitHub user."""

    github_service = GitHubService()
    return github_service.get_repositories()


@mcp.tool()
def get_github_issues(repo_name: str):
    """Get open issues from a GitHub repository."""

    github_service = GitHubService()
    return github_service.get_repository_issues(repo_name)


@mcp.tool()
def get_github_pull_requests(repo_name: str):
    """Get open pull requests from a GitHub repository."""

    github_service = GitHubService()
    return github_service.get_repository_pull_requests(repo_name)


@mcp.tool()
def get_github_branches(repo_name: str):
    """Get all branches of a GitHub repository."""

    github_service = GitHubService()
    return github_service.get_repository_branches(repo_name)


@mcp.tool()
def get_github_commits(repo_name: str):
    """Get recent commits from a GitHub repository."""

    github_service = GitHubService()
    return github_service.get_repository_commits(repo_name)


@mcp.tool()
def get_github_repository_contents(
    repo_name: str,
    path: str = ""
):
    """Get files and folders from a GitHub repository."""

    github_service = GitHubService()

    return github_service.get_repository_contents(
        repo_name,
        path
    )


# ---------------------------------
# SECURE GITHUB FILE READING TOOL
# ---------------------------------

@mcp.tool()
def read_github_file(repo_name: str, file_path: str):
    """Read a GitHub file while blocking common sensitive files."""

    normalized_path = file_path.replace("\\", "/").lower()
    file_name = normalized_path.split("/")[-1]

    if (
        file_name == ".env"
        or file_name.startswith(".env.")
        or file_name.endswith((".pem", ".key", ".p12", ".pfx"))
    ):
        return {
            "error": "Access to sensitive files is restricted."
        }

    github_service = GitHubService()

    return github_service.get_file_content(
        repo_name,
        file_path
    )


# ---------------------------------
# RAG SEMANTIC SEARCH TOOL
# ---------------------------------

@mcp.tool()
def search_code(query: str, top_k: int = 5):
    """Search indexed source code and documentation using semantic similarity."""

    if not query or not query.strip():
        return {"error": "Search query cannot be empty."}

    if not isinstance(top_k, int) or isinstance(top_k, bool):
        return {"error": "top_k must be an integer."}

    if not 1 <= top_k <= 20:
        return {"error": "top_k must be between 1 and 20."}

    db = None

    try:
        from app.database.session import SessionLocal
        from app.rag.retrieval import retrieve_similar_chunks

        db = SessionLocal()

        results = retrieve_similar_chunks(
            db=db,
            query=query.strip(),
            top_k=top_k
        )

        return {
            "query": query.strip(),
            "total_results": len(results),
            "results": results
        }

    except ValueError as error:
        return {"error": str(error)}

    except Exception:
        return {
            "error": "Code search failed. Check database and embedding configuration."
        }

    finally:
        if db is not None:
            db.close()


# ---------------------------------
# RAG QUESTION ANSWERING TOOL
# ---------------------------------

@mcp.tool()
def ask_codebase(question: str, top_k: int = 5):
    """Answer questions using indexed code and documentation."""

    if not question or not question.strip():
        return {"error": "Question cannot be empty."}

    if not isinstance(top_k, int) or isinstance(top_k, bool):
        return {"error": "top_k must be an integer."}

    if not 1 <= top_k <= 20:
        return {"error": "top_k must be between 1 and 20."}

    db = None

    try:
        from app.database.session import SessionLocal
        from app.rag.qa_service import answer_question

        db = SessionLocal()

        result = answer_question(
            db=db,
            question=question.strip(),
            top_k=top_k
        )

        return result

    except ValueError as error:
        return {"error": str(error)}

    except Exception:
        return {
            "error": "Question answering failed. Check database and LLM configuration."
        }

    finally:
        if db is not None:
            db.close()


# ---------------------------------
# PROJECT FILESYSTEM TOOLS
# ---------------------------------

@mcp.tool()
def list_project_files(directory: str = ".", max_results: int = 100):
    """List permitted files inside the project repository."""

    try:
        return filesystem_list_project_files(
            directory=directory,
            max_results=max_results
        )

    except (ValueError, OSError) as error:
        return {"error": str(error)}


@mcp.tool()
def read_project_file(path: str, max_chars: int = 20000):
    """Read a permitted text file inside the project repository."""

    try:
        return filesystem_read_project_file(
            path=path,
            max_chars=max_chars
        )

    except (ValueError, OSError) as error:
        return {"error": str(error)}


@mcp.tool()
def search_project_files(
    query: str,
    directory: str = ".",
    max_results: int = 50
):
    """Search for text inside permitted project files."""

    try:
        return filesystem_search_project_files(
            query=query,
            directory=directory,
            max_results=max_results
        )

    except (ValueError, OSError) as error:
        return {"error": str(error)}


# ---------------------------------
# GIT MCP TOOLS
# ---------------------------------

@mcp.tool()
def git_status():
    """Get current Git working-tree status."""

    return execute_git_status()


@mcp.tool()
def git_log(limit: int = 10):
    """Get recent Git commit history."""

    try:
        return execute_git_log(limit=limit)

    except ValueError as error:
        return {"error": str(error)}


@mcp.tool()
def git_diff(staged: bool = False):
    """Get unstaged or staged Git changes."""

    try:
        return execute_git_diff(staged=staged)

    except ValueError as error:
        return {"error": str(error)}


@mcp.tool()
def git_list_branches():
    """List local Git branches."""

    return execute_git_list_branches()


@mcp.tool()
def git_show_commit(commit: str = "HEAD"):
    """Show details and file-change statistics for a Git commit."""

    try:
        return execute_git_show_commit(commit=commit)

    except ValueError as error:
        return {"error": str(error)}


# ---------------------------------
# MCP TEST EXECUTION TOOLS
# ---------------------------------

@mcp.tool()
def run_pytest(test_path: str = "."):
    """
    Run the backend pytest suite or one approved test file.

    Args:
        test_path: "." for the complete suite, or a relative
                   test_*.py file path inside the backend directory.
    """

    return execute_pytest(test_path=test_path)


@mcp.tool()
def get_test_results():
    """Get the latest pytest execution output and metadata."""

    return retrieve_test_results()


@mcp.tool()
def get_test_summary():
    """Get structured counts from the latest pytest execution."""

    return retrieve_test_summary()


# ---------------------------------
# MCP CODE ANALYSIS TOOLS
# ---------------------------------

@mcp.tool()
def analyze_code_quality(file_path: str):
    """Analyze Python code quality using Ruff."""
    return execute_code_quality_analysis(file_path=file_path)


@mcp.tool()
def analyze_code_complexity(file_path: str):
    """Analyze Python code complexity using Radon."""
    return execute_code_complexity_analysis(file_path=file_path)


@mcp.tool()
def analyze_code_security(file_path: str):
    """Analyze Python code security using Bandit."""
    return execute_code_security_analysis(file_path=file_path)


# ---------------------------------
# MCP CODE REVIEW TOOLS
# ---------------------------------

@mcp.tool()
def review_code_file(file_path: str):
    """Perform a combined static-analysis review of one Python file."""
    return execute_code_review(file_path=file_path)


@mcp.tool()
def review_code_changes():
    """Review modified, staged, and untracked Python files."""
    return execute_code_changes_review()


@mcp.tool()
def get_code_review_summary():
    """Get the summary of the latest code review."""
    return retrieve_code_review_summary()
# ---------------------------------
# START MCP SERVER
# ---------------------------------

if __name__ == "__main__":
    mcp.run()

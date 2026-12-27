
from fastmcp import FastMCP
from app.services.github_service import GitHubService


# Initialize MCP server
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
        "MCP tool integration"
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
    """
    Search indexed source code and documentation using semantic similarity.

    Args:
        query: Search query describing the code or concept.
        top_k: Maximum number of results, between 1 and 20.
    """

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
    """
    Answer questions using indexed code and documentation.

    Returns an answer along with source references.

    Args:
        question: Question about the indexed repository or documentation.
        top_k: Maximum number of context chunks, between 1 and 20.
    """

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
# START MCP SERVER
# ---------------------------------

if __name__ == "__main__":
    mcp.run()

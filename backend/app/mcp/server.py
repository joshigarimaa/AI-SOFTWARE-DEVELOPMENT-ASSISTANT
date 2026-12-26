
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
    """
    Get basic information about the AI Software Development Assistant.
    """

    return {
        "project": "AI Software Development Assistant",
        "description": "AI-powered assistant using RAG, MCP, and AI Agents",
        "status": "active"
    }


@mcp.tool()
def get_project_capabilities():
    """
    Get the capabilities of the AI Software Development Assistant.
    """

    return [
        "GitHub repository analysis",
        "Document ingestion",
        "Semantic code search",
        "RAG-based question answering",
        "LLM-powered responses",
        "Database management"
    ]


# ---------------------------------
# GITHUB REPOSITORY TOOLS
# ---------------------------------

@mcp.tool()
def get_github_repository(repo_name: str):
    """
    Get details of a GitHub repository.
    """

    github_service = GitHubService()

    return github_service.get_repository_details(repo_name)


@mcp.tool()
def get_github_repositories():
    """
    Get all repositories accessible to the authenticated GitHub user.
    """

    github_service = GitHubService()

    return github_service.get_repositories()


@mcp.tool()
def get_github_issues(repo_name: str):
    """
    Get open issues from a GitHub repository.
    """

    github_service = GitHubService()

    return github_service.get_repository_issues(repo_name)


@mcp.tool()
def get_github_pull_requests(repo_name: str):
    """
    Get open pull requests from a GitHub repository.
    """

    github_service = GitHubService()

    return github_service.get_repository_pull_requests(repo_name)


@mcp.tool()
def get_github_branches(repo_name: str):
    """
    Get all branches of a GitHub repository.
    """

    github_service = GitHubService()

    return github_service.get_repository_branches(repo_name)


@mcp.tool()
def get_github_commits(repo_name: str):
    """
    Get recent commits from a GitHub repository.
    """

    github_service = GitHubService()

    return github_service.get_repository_commits(repo_name)


@mcp.tool()
def get_github_repository_contents(
    repo_name: str,
    path: str = ""
):
    """
    Get files and folders from a GitHub repository.
    """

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
    """
    Read a file from GitHub while blocking sensitive files.
    """

    # Normalize file path
    normalized_path = file_path.replace("\\", "/").lower()

    # Extract filename
    file_name = normalized_path.split("/")[-1]

    # Block sensitive files
    if (
        file_name == ".env"
        or file_name.startswith(".env.")
        or file_name.endswith((".pem", ".key", ".p12", ".pfx"))
    ):
        return {
            "error": "Access to sensitive files is restricted."
        }

    # Access GitHub only after security validation
    github_service = GitHubService()

    return github_service.get_file_content(
        repo_name,
        file_path
    )


# ---------------------------------
# START MCP SERVER
# ---------------------------------

if __name__ == "__main__":
    mcp.run()

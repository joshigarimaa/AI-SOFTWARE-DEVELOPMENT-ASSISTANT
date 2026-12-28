
from app.services.github_service import GitHubService
from fastapi import APIRouter, HTTPException
from github import GithubException

router = APIRouter()


@router.get("/github/status")
def github_status():
    return {
        "status": "success",
        "message": "GitHub API route is working",
    }


@router.get("/github/user")
def get_github_user():
    try:
        github_service = GitHubService()
        return github_service.get_user()

    except (GithubException, ValueError) as e:
        raise HTTPException(
            status_code=500,
            detail=str(e),
        ) from e


@router.get("/github/repositories")
def get_github_repositories():
    try:
        github_service = GitHubService()
        return github_service.get_repositories()

    except (GithubException, ValueError) as e:
        raise HTTPException(
            status_code=500,
            detail=str(e),
        ) from e


@router.get("/github/repositories/{repo_name}")
def get_repository_details(repo_name: str):
    try:
        github_service = GitHubService()
        return github_service.get_repository_details(repo_name)

    except (GithubException, ValueError) as e:
        raise HTTPException(
            status_code=500,
            detail=str(e),
        ) from e


@router.get("/github/repositories/{repo_name}/contents")
def get_repository_contents(repo_name: str, path: str = ""):
    try:
        github_service = GitHubService()
        return github_service.get_repository_contents(repo_name, path)

    except (GithubException, ValueError) as e:
        raise HTTPException(
            status_code=500,
            detail=str(e),
        ) from e


@router.get("/github/repositories/{repo_name}/file")
def get_file_content(repo_name: str, file_path: str):
    try:
        github_service = GitHubService()
        return github_service.get_file_content(repo_name, file_path)

    except (GithubException, ValueError) as e:
        raise HTTPException(
            status_code=500,
            detail=str(e),
        ) from e


@router.get("/github/repositories/{repo_name}/issues")
def get_repository_issues(repo_name: str):
    try:
        github_service = GitHubService()
        return github_service.get_repository_issues(repo_name)

    except (GithubException, ValueError) as e:
        raise HTTPException(
            status_code=500,
            detail=str(e),
        ) from e


@router.get("/github/repositories/{repo_name}/pull-requests")
def get_repository_pull_requests(repo_name: str):
    try:
        github_service = GitHubService()
        return github_service.get_repository_pull_requests(repo_name)

    except (GithubException, ValueError) as e:
        raise HTTPException(
            status_code=500,
            detail=str(e),
        ) from e


@router.get("/github/repositories/{repo_name}/branches")
def get_repository_branches(repo_name: str):
    try:
        github_service = GitHubService()
        return github_service.get_repository_branches(repo_name)

    except (GithubException, ValueError) as e:
        raise HTTPException(
            status_code=500,
            detail=str(e),
        ) from e


@router.get("/github/repositories/{repo_name}/commits")
def get_repository_commits(repo_name: str):
    try:
        github_service = GitHubService()
        return github_service.get_repository_commits(repo_name)

    except (GithubException, ValueError) as e:
        raise HTTPException(
            status_code=500,
            detail=str(e),
        ) from e

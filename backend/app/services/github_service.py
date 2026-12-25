
import os
from github import Github
from dotenv import load_dotenv

load_dotenv()


class GitHubService:

    def __init__(self):
        self.github_token = os.getenv("GITHUB_TOKEN")

        if not self.github_token:
            raise ValueError("GitHub token is not configured")

        self.github = Github(self.github_token)

    # Get authenticated GitHub user
    def get_user(self):
        user = self.github.get_user()

        return {
            "username": user.login,
            "name": user.name,
            "public_repos": user.public_repos,
            "followers": user.followers
        }

    # Get all accessible repositories
    def get_repositories(self):
        user = self.github.get_user()
        repositories = user.get_repos()

        return [
            {
                "name": repo.name,
                "full_name": repo.full_name,
                "description": repo.description,
                "private": repo.private,
                "url": repo.html_url,
                "default_branch": repo.default_branch
            }
            for repo in repositories
        ]

    # Get repository details
    def get_repository_details(self, repo_name: str):
        user = self.github.get_user()
        repo = user.get_repo(repo_name)

        return {
            "name": repo.name,
            "full_name": repo.full_name,
            "description": repo.description,
            "private": repo.private,
            "url": repo.html_url,
            "default_branch": repo.default_branch,
            "language": repo.language,
            "stars": repo.stargazers_count,
            "forks": repo.forks_count,
            "open_issues": repo.open_issues_count
        }

    # Get repository files and folders
    def get_repository_contents(self, repo_name: str, path: str = ""):
        user = self.github.get_user()
        repo = user.get_repo(repo_name)

        contents = repo.get_contents(path)

        return [
            {
                "name": item.name,
                "path": item.path,
                "type": item.type,
                "size": item.size
            }
            for item in contents
        ]

    # Read individual file content
    def get_file_content(self, repo_name: str, file_path: str):
        user = self.github.get_user()
        repo = user.get_repo(repo_name)

        file = repo.get_contents(file_path)

        if file.type != "file":
            raise ValueError("The specified path is not a file")

        return {
            "name": file.name,
            "path": file.path,
            "content": file.decoded_content.decode("utf-8"),
            "size": file.size
        }

    # Get repository issues
    def get_repository_issues(self, repo_name: str):
        user = self.github.get_user()
        repo = user.get_repo(repo_name)

        issues = repo.get_issues(state="open")

        return [
            {
                "number": issue.number,
                "title": issue.title,
                "body": issue.body,
                "state": issue.state,
                "created_at": issue.created_at.isoformat(),
                "updated_at": issue.updated_at.isoformat(),
                "user": issue.user.login,
                "url": issue.html_url
            }
            for issue in issues
            if not issue.pull_request
        ]

    # Get repository pull requests
    def get_repository_pull_requests(self, repo_name: str):
        user = self.github.get_user()
        repo = user.get_repo(repo_name)

        pull_requests = repo.get_pulls(state="open")

        return [
            {
                "number": pr.number,
                "title": pr.title,
                "body": pr.body,
                "state": pr.state,
                "user": pr.user.login,
                "head_branch": pr.head.ref,
                "base_branch": pr.base.ref,
                "created_at": pr.created_at.isoformat(),
                "updated_at": pr.updated_at.isoformat(),
                "url": pr.html_url
            }
            for pr in pull_requests
        ]

    # Get repository branches
    def get_repository_branches(self, repo_name: str):
        user = self.github.get_user()
        repo = user.get_repo(repo_name)

        branches = repo.get_branches()

        return [
            {
                "name": branch.name,
                "protected": branch.protected,
                "commit_sha": branch.commit.sha
            }
            for branch in branches
        ]

        # Get repository commits
    def get_repository_commits(self, repo_name: str):
        user = self.github.get_user()
        repo = user.get_repo(repo_name)

        commits = repo.get_commits()

        return [
            {
                "sha": commit.sha,
                "message": commit.commit.message,
                "author": commit.commit.author.name,
                "date": commit.commit.author.date.isoformat(),
                "url": commit.html_url
            }
            for commit in commits
        ]


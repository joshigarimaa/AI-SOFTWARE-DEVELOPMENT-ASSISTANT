
import base64
import os

from dotenv import load_dotenv
from github import Github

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

    # Get repository using owner/repository format
    def _get_repo(self, repo_name: str):
        if not repo_name or not repo_name.strip():
            raise ValueError("Repository name cannot be empty")

        return self.github.get_repo(repo_name.strip())

    # Resolve branch name or use repository default branch
    def _get_branch(self, repo, branch: str | None = None):
        if branch is not None and not branch.strip():
            raise ValueError("Branch name cannot be empty")

        return branch.strip() if branch else repo.default_branch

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
        repo = self._get_repo(repo_name)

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
    def get_repository_contents(
        self,
        repo_name: str,
        path: str = "",
        branch: str | None = None
    ):
        repo = self._get_repo(repo_name)
        selected_branch = self._get_branch(repo, branch)

        contents = repo.get_contents(
            path,
            ref=selected_branch
        )

        return [
            {
                "name": item.name,
                "path": item.path,
                "type": item.type,
                "size": item.size
            }
            for item in contents
        ]

    # Recursively discover all files in a GitHub repository
    def get_all_repository_files(
        self,
        repo_name: str,
        branch: str | None = None
    ):
        repo = self._get_repo(repo_name)
        selected_branch = self._get_branch(repo, branch)

        all_files = []

        contents = list(
            repo.get_contents("", ref=selected_branch)
        )

        while contents:
            item = contents.pop(0)

            if item.type == "dir":
                contents.extend(
                    repo.get_contents(
                        item.path,
                        ref=selected_branch
                    )
                )

            elif item.type == "file":
                all_files.append({
                    "name": item.name,
                    "path": item.path,
                    "type": item.type,
                    "size": item.size
                })

        return all_files

    # Create a consistent repository snapshot
    def get_repository_snapshot(
        self,
        repo_name: str,
        branch: str | None = None
    ):
        """
        Capture a branch commit SHA and retrieve its complete
        Git tree. Subsequent file retrieval uses the blob SHAs
        returned by this snapshot.
        """

        repo = self._get_repo(repo_name)
        selected_branch = self._get_branch(repo, branch)

        branch_object = repo.get_branch(selected_branch)
        commit_sha = branch_object.commit.sha

        git_tree = repo.get_git_tree(
            commit_sha,
            recursive=True
        )

        if git_tree.truncated:
            raise ValueError(
                "GitHub returned a truncated repository tree. "
                "Reindexing has been stopped to prevent "
                "an incomplete index."
            )

        files = []

        for item in git_tree.tree:

            if item.type != "blob":
                continue

            files.append({
                "name": item.path.split("/")[-1],
                "path": item.path,
                "type": item.type,
                "size": item.size,
                "sha": item.sha
            })

        return {
            "repository": repo.full_name,
            "branch": selected_branch,
            "commit_sha": commit_sha,
            "total_files": len(files),
            "files": files
        }

    # Read file content using its immutable Git blob SHA
    def get_file_content_at_commit(
        self,
        repo_name: str,
        file_path: str,
        blob_sha: str
    ):
        """
        Retrieve file content from a specific Git blob.

        Using a blob SHA ensures that the content belongs
        to the captured repository snapshot.
        """

        if not blob_sha:
            raise ValueError("Git blob SHA cannot be empty")

        repo = self._get_repo(repo_name)

        blob = repo.get_git_blob(blob_sha)

        if blob.encoding != "base64":
            raise ValueError(
                "Unsupported Git blob encoding"
            )

        try:
            # Remove whitespace and line breaks from Base64 data
            encoded_content = "".join(blob.content.split())

            content = base64.b64decode(
                encoded_content,
                validate=True
            ).decode("utf-8")

        except (ValueError, UnicodeDecodeError) as exc:
            raise ValueError(
                f"Unable to decode file: {file_path}"
            ) from exc

        return {
            "name": file_path.split("/")[-1],
            "path": file_path,
            "content": content,
            "size": blob.size
        }

    # Read individual file content from a selected branch
    def get_file_content(
        self,
        repo_name: str,
        file_path: str,
        branch: str | None = None
    ):
        repo = self._get_repo(repo_name)
        selected_branch = self._get_branch(repo, branch)

        file = repo.get_contents(
            file_path,
            ref=selected_branch
        )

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
        repo = self._get_repo(repo_name)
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
        repo = self._get_repo(repo_name)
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
        repo = self._get_repo(repo_name)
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
        repo = self._get_repo(repo_name)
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

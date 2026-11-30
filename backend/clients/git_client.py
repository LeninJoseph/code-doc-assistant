"""Git operations on remote repositories."""

from pathlib import Path

import git

from domain.models import Checkout, Commit


class GitPythonClient:
    def is_public(self, url: str) -> bool:
        """Check if the repository can be read without credentials, without cloning it."""
        try:
            git.Git().execute(
                # An empty helper stops saved credentials making a private repo look public
                ["git", "-c", "credential.helper=", "ls-remote", url, "HEAD"],
                # Fail straight away instead of prompting for a username or password
                env={"GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "", "SSH_ASKPASS": ""},
            )
            return True
        except git.exc.GitCommandError as e:
            # GitHub asks for credentials when a repo is private or doesn't exist
            denied = ("Repository not found", "could not read Username",
                      "Authentication failed")
            if any(message in str(e) for message in denied):
                return False
            raise

    def clone(self, url: str, path: Path) -> Checkout:
        repo = git.Repo.clone_from(url, path)
        commit = None
        if repo.head.is_valid():  # an empty repository has no commits
            latest = repo.head.commit
            commit = Commit(
                sha=latest.hexsha[:7],
                message=latest.summary,
                author=latest.author.name,
                date=latest.committed_datetime.isoformat(),
            )
        branch = None if repo.head.is_detached else repo.active_branch.name
        return Checkout(branch=branch, commit=commit)

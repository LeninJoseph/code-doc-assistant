"""Rules for GitHub repository URLs."""

import hashlib
import re

GITHUB_RE = r"^https://github\.com/[^/]+/[^/]+$"


def is_valid_github_url(url: str) -> bool:
    """Check if the given URL is a valid GitHub repository URL."""
    return bool(re.match(GITHUB_RE, url))


def normalize_repo_url(url: str) -> str:
    """Drop the spaces, trailing slashes and .git suffix that don't change the repo."""
    url = url.strip().rstrip("/")
    url = re.sub(r"\.git$", "", url, flags=re.IGNORECASE)
    # The scheme and host are case-insensitive
    return re.sub(r"^https://github\.com/", "https://github.com/", url,
                  flags=re.IGNORECASE)


def get_repo_id(repo_url: str) -> str:
    """Hash the repository URL to use as a unique ID."""
    # GitHub ignores case in owner and repo names, so the hash does too
    key = normalize_repo_url(repo_url).lower()
    return hashlib.md5(key.encode()).hexdigest()

"""Keeps every submitted repository (ID, URL and status), saved to a JSON file."""

import json
from threading import RLock

from config import settings


class RepoRegistry:
    def __init__(self, path):
        self.path = path
        # Re-entrant, so a caller can hold it while checking and then saving
        self.lock = RLock()
        self.repos: dict[str, dict] = {}
        if path.exists():
            self.repos = json.loads(path.read_text(encoding="utf-8"))
        # Nothing is still running after a restart, so allow these to be resubmitted
        for repo in self.repos.values():
            if repo["status"] == "Processing":
                repo.update(status="Failed",
                            error="Interrupted by a restart. Submit it again.")

    def get(self, repo_id: str) -> dict | None:
        return self.repos.get(repo_id)

    def all(self) -> dict[str, dict]:
        with self.lock:
            return dict(self.repos)

    def save(self, repo_id: str, url: str, status: str, **extra):
        with self.lock:
            self.repos[repo_id] = {"url": url, "status": status, **extra}
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # Write a temporary file first, so a crash can't leave a partial registry
            temp = self.path.with_suffix(".tmp")
            temp.write_text(json.dumps(self.repos, indent=2), encoding="utf-8")
            temp.replace(self.path)


registry = RepoRegistry(settings.REGISTRY_FILE)

"""Repository records, saved to a JSON file."""

import json
from collections.abc import Callable
from pathlib import Path
from threading import RLock

from domain.models import RepoRecord


class JsonRepoStore:
    def __init__(self, path: Path):
        self._path = path
        # Re-entrant, so save_if can hold it while it calls save
        self._lock = RLock()
        self._records: dict[str, RepoRecord] = {}
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            self._records = {
                repo_id: RepoRecord.from_dict(item) for repo_id, item in data.items()
            }

    def get(self, repo_id: str) -> RepoRecord | None:
        with self._lock:
            return self._records.get(repo_id)

    def all(self) -> dict[str, RepoRecord]:
        with self._lock:
            return dict(self._records)

    def save(self, repo_id: str, record: RepoRecord) -> None:
        with self._lock:
            self._records[repo_id] = record
            self._write()

    def delete(self, repo_id: str) -> None:
        with self._lock:
            if self._records.pop(repo_id, None) is not None:
                self._write()

    def save_if(
        self,
        repo_id: str,
        record: RepoRecord,
        condition: Callable[[RepoRecord | None], bool],
    ) -> tuple[RepoRecord, bool]:
        with self._lock:
            current = self._records.get(repo_id)
            if not condition(current):
                return current, False
            self.save(repo_id, record)
            return record, True

    def _write(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        data = {repo_id: item.to_dict() for repo_id, item in self._records.items()}
        # Write a temporary file first, so a crash can't leave a partial registry
        temp = self._path.with_suffix(".tmp")
        temp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        temp.replace(self._path)

"""Submitting repositories and tracking their ingestion."""

import logging
from dataclasses import replace
from threading import Lock

from domain.errors import InvalidRepoURL, RepoBusy, RepoNotFound, RepoNotReady
from domain.models import RepoRecord, RepoStatus
from domain.repo_url import get_repo_id, is_valid_github_url, normalize_repo_url
from services.ingestion_service import IngestionService
from services.ports import ChatHistory, GitClient, RepoStore, VectorStore

logger = logging.getLogger(__name__)


class RepoService:
    def __init__(self, store: RepoStore, git_client: GitClient,
                 ingestion: IngestionService, vector_store: VectorStore,
                 history: ChatHistory):
        self._store = store
        self._git = git_client
        self._ingestion = ingestion
        self._vector_store = vector_store
        self._history = history
        # Stops a repository being claimed for indexing while it is being deleted
        self._lock = Lock()

    def submit(self, url: str) -> tuple[str, RepoRecord, bool]:
        """Register a repository.

        Returns its ID, its record, and whether the caller should now run ingest().
        """
        url = normalize_repo_url(url)
        if not (is_valid_github_url(url) and self._git.is_public(url)):
            raise InvalidRepoURL

        repo_id = get_repo_id(url)
        # Requests run in parallel, so checking and claiming a repo must be atomic.
        # A failed ingestion is started again; anything else is just reported.
        with self._lock:
            record, claimed = self._store.save_if(
                repo_id,
                RepoRecord(url, RepoStatus.PROCESSING),
                lambda current: current is None or current.status == RepoStatus.FAILED,
            )
        return repo_id, record, claimed

    def ingest(self, repo_id: str, url: str) -> None:
        """Index a claimed repository and record the outcome."""
        try:
            details = self._ingestion.ingest(repo_id, url)
            record = RepoRecord(url, RepoStatus.COMPLETED, details=details)
        except Exception as error:
            logger.exception("Ingestion failed for repository %s", repo_id)
            record = RepoRecord(url, RepoStatus.FAILED, error=str(error))
        self._store.save(repo_id, record)

    def get(self, repo_id: str) -> RepoRecord:
        record = self._store.get(repo_id)
        if record is None:
            raise RepoNotFound
        return record

    def list_all(self) -> dict[str, RepoRecord]:
        return self._store.all()

    def delete(self, repo_id: str) -> None:
        """Remove a repository, its chunks and its chats."""
        with self._lock:
            if self.get(repo_id).status == RepoStatus.PROCESSING:
                raise RepoBusy
            # The record goes last, so a failed deletion can be tried again
            self._vector_store.delete(repo_id)
            self._history.delete_repo(repo_id)
            self._store.delete(repo_id)

    def require_ready(self, repo_id: str) -> None:
        """Raise unless the repository can be asked about."""
        record = self._store.get(repo_id)
        if record is None or record.status != RepoStatus.COMPLETED:
            raise RepoNotReady

    def fail_interrupted(self) -> None:
        """Call at startup: nothing is still running, so allow resubmission."""
        for repo_id, record in self._store.all().items():
            if record.status == RepoStatus.PROCESSING:
                self._store.save(repo_id, replace(
                    record,
                    status=RepoStatus.FAILED,
                    error="Interrupted by a restart. Submit it again.",
                ))

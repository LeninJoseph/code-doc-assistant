"""Turns a repository URL into searchable chunks."""

import shutil
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from langchain_core.documents import Document

from domain.models import Checkout
from domain.repo_url import normalize_repo_url
from services.documents import chunk_documents, load_documents
from services.ports import GitClient, VectorStore


class IngestionService:
    def __init__(self, git_client: GitClient, vector_store: VectorStore,
                 clone_dir: Path, languages: dict[str, str], ignored: set[str]):
        self._git = git_client
        self._vector_store = vector_store
        self._clone_dir = clone_dir
        self._languages = languages
        self._ignored = ignored

    def ingest(self, repo_id: str, repo_url: str) -> dict:
        """
        Clone the repository, store its chunks in the vector database, then
        delete the clone whether or not that succeeded.
        Returns details about the repository.
        """
        repo_path = self._clone_dir / repo_id

        # A leftover clone may be partial (e.g. the process was killed), so start over
        if repo_path.exists():
            shutil.rmtree(repo_path)

        try:
            checkout = self._git.clone(repo_url, repo_path)

            documents = load_documents(
                repo_path, repo_id, self._languages, self._ignored)
            chunks = chunk_documents(documents)
            self._vector_store.replace(repo_id, chunks)

            return summarize(repo_url, checkout, documents, len(chunks))
        finally:
            # ignore_errors: a failed clone may leave nothing to remove
            shutil.rmtree(repo_path, ignore_errors=True)


def summarize(repo_url: str, checkout: Checkout, documents: list[Document],
              chunk_count: int) -> dict:
    """Summarise the cloned repository and what was indexed from it."""
    owner, name = normalize_repo_url(repo_url).split("/")[-2:]
    return {
        "name": f"{owner}/{name}",
        "url": repo_url,
        "branch": checkout.branch,
        "commit": asdict(checkout.commit) if checkout.commit else None,
        "file_count": len(documents),
        "chunk_count": chunk_count,
        # Number of indexed files per language, most common first
        "languages": dict(Counter(
            d.metadata["language"] for d in documents).most_common()),
        "files": sorted(d.metadata["source"] for d in documents),
    }

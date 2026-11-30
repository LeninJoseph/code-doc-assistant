"""Interfaces the services depend on. db/ and clients/ provide the implementations."""

from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from langchain_core.documents import Document

from domain.models import ChatTurn, Checkout, RepoRecord


class RepoStore(Protocol):
    def get(self, repo_id: str) -> RepoRecord | None: ...

    def all(self) -> dict[str, RepoRecord]: ...

    def save(self, repo_id: str, record: RepoRecord) -> None: ...

    def delete(self, repo_id: str) -> None: ...

    def save_if(
        self,
        repo_id: str,
        record: RepoRecord,
        condition: Callable[[RepoRecord | None], bool],
    ) -> tuple[RepoRecord, bool]:
        """Atomically save the record if the current one meets the condition.

        Returns the record now stored, and whether it was saved.
        """
        ...


class ChatHistory(Protocol):
    def get(self, session_id: str, repo_id: str) -> list[ChatTurn]:
        """Return the chat's turns, oldest first."""
        ...

    def add(self, session_id: str, repo_id: str, turn: ChatTurn) -> None: ...

    def delete_repo(self, repo_id: str) -> None:
        """Forget every chat about the repository."""
        ...


class VectorStore(Protocol):
    def replace(self, repo_id: str, chunks: list[Document]) -> None:
        """Store these chunks in place of any the repository already has."""
        ...

    def search(self, repo_id: str, query: str, limit: int) -> list[Document]: ...

    def delete(self, repo_id: str) -> None:
        """Remove all of the repository's chunks. It may have none."""
        ...


class GitClient(Protocol):
    def is_public(self, url: str) -> bool: ...

    def clone(self, url: str, path: Path) -> Checkout: ...

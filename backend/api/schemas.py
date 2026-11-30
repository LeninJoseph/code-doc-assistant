"""Shapes of request and response bodies."""

from typing import Any

from pydantic import BaseModel

from domain.models import RepoRecord, RepoStatus


class RepoSubmission(BaseModel):
    repo_url: str


class RepoState(BaseModel):
    url: str
    status: RepoStatus
    error: str | None = None
    details: dict[str, Any] | None = None

    @classmethod
    def from_record(cls, record: RepoRecord) -> "RepoState":
        # Fields without a value stay unset, so responses leave them out
        return cls(**record.to_dict())


# Repository responses are keyed by repository ID
RepoMap = dict[str, RepoState]

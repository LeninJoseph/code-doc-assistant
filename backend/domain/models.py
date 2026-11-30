from dataclasses import asdict, dataclass
from enum import StrEnum


class RepoStatus(StrEnum):
    PROCESSING = "Processing"
    COMPLETED = "Completed"
    FAILED = "Failed"


@dataclass(frozen=True)
class RepoRecord:
    """A submitted repository and the state of its ingestion."""

    url: str
    status: RepoStatus
    error: str | None = None
    details: dict | None = None

    def to_dict(self) -> dict:
        """Return the fields that have a value."""
        return {key: value for key, value in asdict(self).items() if value is not None}

    @classmethod
    def from_dict(cls, data: dict) -> "RepoRecord":
        return cls(**{**data, "status": RepoStatus(data["status"])})


@dataclass(frozen=True)
class Commit:
    sha: str
    message: str
    author: str
    date: str


@dataclass(frozen=True)
class Checkout:
    """What is known about a cloned repository. Both are None if not available."""

    branch: str | None
    commit: Commit | None


@dataclass(frozen=True)
class ChatTurn:
    question: str
    answer: str

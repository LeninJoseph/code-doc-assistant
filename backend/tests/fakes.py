"""Stand-ins for Git, the vector store and the chat model, so tests stay offline."""

from pathlib import Path

from langchain_core.documents import Document
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel

from domain.models import Checkout


class FakeGitClient:
    def __init__(self):
        self.public = True
        self.fail_with: str | None = None

    def is_public(self, url: str) -> bool:
        return self.public

    def clone(self, url: str, path: Path) -> Checkout:
        if self.fail_with:
            raise RuntimeError(self.fail_with)
        path.mkdir(parents=True)
        (path / "app.py").write_text("def greet():\n    return 'hello'\n")
        (path / "node_modules").mkdir()
        (path / "node_modules" / "skip.js").write_text("ignored")
        return Checkout(branch="main", commit=None)


class FakeVectorStore:
    def __init__(self):
        self.chunks: dict[str, list[Document]] = {}

    def replace(self, repo_id: str, chunks: list[Document]) -> None:
        self.chunks[repo_id] = chunks

    def search(self, repo_id: str, query: str, limit: int) -> list[Document]:
        return self.chunks.get(repo_id, [])[:limit]

    def delete(self, repo_id: str) -> None:
        self.chunks.pop(repo_id, None)


class FakeChatModel(FakeMessagesListChatModel):
    """Replies with the given messages in turn, and records what it was sent."""

    received: list = []

    def bind_tools(self, tools, **kwargs):
        return self

    def invoke(self, messages, *args, **kwargs):
        self.received.append(list(messages))
        return super().invoke(messages, *args, **kwargs)

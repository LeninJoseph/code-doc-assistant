from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from bootstrap import Services
from db.chat_history import InMemoryChatHistory
from db.repo_store import JsonRepoStore
from main import create_app
from services.chat_service import ChatService
from services.ingestion_service import IngestionService
from services.repo_service import RepoService
from tests.fakes import FakeChatModel, FakeGitClient, FakeVectorStore


@pytest.fixture
def env(tmp_path):
    """A running app wired to fakes, plus the fakes for the test to control."""
    git_client = FakeGitClient()
    vector_store = FakeVectorStore()
    store = JsonRepoStore(tmp_path / "repos.json")
    llm = FakeChatModel(responses=[AIMessage("An answer.")])

    ingestion = IngestionService(
        git_client, vector_store, clone_dir=tmp_path / "clones",
        languages={".py": "python", ".js": "js"}, ignored={"node_modules"})
    history = InMemoryChatHistory(5, 100)
    repos = RepoService(store, git_client, ingestion, vector_store, history)
    chat = ChatService(repos, vector_store, history, llm)

    app = create_app(lambda: Services(repos=repos, chat=chat))
    with TestClient(app) as client:
        yield SimpleNamespace(
            client=client, git=git_client, vector_store=vector_store,
            store=store, history=history, llm=llm, path=tmp_path)

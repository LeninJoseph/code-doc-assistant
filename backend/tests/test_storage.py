import json

from langchain_core.documents import Document
from langchain_core.embeddings import DeterministicFakeEmbedding

from db.chat_history import InMemoryChatHistory
from db.repo_store import JsonRepoStore
from db.vector_store import ChromaVectorStore
from domain.models import ChatTurn, RepoRecord, RepoStatus
from services.repo_service import RepoService


def test_saved_registry_is_loaded_and_interrupted_work_is_failed(tmp_path):
    path = tmp_path / "repos.json"
    path.write_text(json.dumps({
        "done": {"url": "u1", "status": "Completed", "details": {"commit": None}},
        "busy": {"url": "u2", "status": "Processing"},
    }))
    store = JsonRepoStore(path)

    RepoService(store, git_client=None, ingestion=None, vector_store=None,
                history=None).fail_interrupted()

    reloaded = JsonRepoStore(path)
    assert reloaded.get("done") == RepoRecord(
        "u1", RepoStatus.COMPLETED, details={"commit": None})
    assert reloaded.get("busy").status == RepoStatus.FAILED
    assert "restart" in reloaded.get("busy").error


def test_save_if_leaves_the_record_when_the_condition_fails(tmp_path):
    store = JsonRepoStore(tmp_path / "repos.json")
    first = RepoRecord("u", RepoStatus.PROCESSING)

    assert store.save_if("id", first, lambda current: current is None) == (first, True)
    second = RepoRecord("u", RepoStatus.FAILED)
    assert store.save_if("id", second, lambda current: current is None) == (first, False)


def test_chat_history_drops_old_turns_and_chats():
    history = InMemoryChatHistory(max_turns=2, max_chats=2)
    for number in "123":
        history.add("a", "repo", ChatTurn(number, number))
    history.add("b", "repo", ChatTurn("b", "b"))
    history.add("c", "repo", ChatTurn("c", "c"))

    assert history.get("a", "repo") == []
    history.add("b", "repo", ChatTurn("b2", "b2"))
    history.add("b", "repo", ChatTurn("b3", "b3"))
    assert [turn.question for turn in history.get("b", "repo")] == ["b2", "b3"]


def test_vector_store_replaces_a_repositorys_chunks(tmp_path):
    store = ChromaVectorStore(tmp_path, DeterministicFakeEmbedding(size=8))
    repo_id = "a" * 32
    old = [Document(page_content=f"old {i}", metadata={"source": "a.py"})
           for i in range(150)]  # more than one batch
    store.replace(repo_id, old)
    store.replace(repo_id, [Document(page_content="new", metadata={"source": "b.py"})])

    assert [d.page_content for d in store.search(repo_id, "new", 5)] == ["new"]

    store.delete(repo_id)
    assert store.search(repo_id, "new", 5) == []
    store.delete("b" * 32)  # a repository with no chunks

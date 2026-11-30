from langchain_core.messages import AIMessage, ToolMessage

from db.repo_store import JsonRepoStore
from domain.models import RepoRecord, RepoStatus

URL = "https://github.com/owner/project"


def submit(env, url=URL):
    response = env.client.post("/repo", json={"repo_url": url})
    assert response.status_code == 200
    return next(iter(response.json().items()))


def test_submitted_repository_is_indexed(env):
    repo_id, state = submit(env)
    # The response is sent before the background ingestion runs
    assert state == {"url": URL, "status": "Processing"}

    state = env.client.get(f"/repo/{repo_id}").json()[repo_id]

    assert state["status"] == "Completed"
    assert "error" not in state
    assert state["details"]["name"] == "owner/project"
    assert state["details"]["files"] == ["app.py"]
    assert state["details"]["commit"] is None
    assert not (env.path / "clones" / repo_id).exists()
    assert env.client.get("/repos").json() == {repo_id: state}


def test_url_variants_are_the_same_repository(env):
    first, _ = submit(env)
    second, state = submit(env, "HTTPS://GitHub.com/Owner/Project.git/")

    assert second == first
    assert state["status"] == "Completed"


def test_failed_ingestion_can_be_resubmitted(env):
    env.git.fail_with = "clone failed"
    repo_id, _ = submit(env)
    assert env.client.get(f"/repo/{repo_id}").json()[repo_id] == {
        "url": URL, "status": "Failed", "error": "clone failed"}

    env.git.fail_with = None
    _, state = submit(env)

    assert state["status"] == "Processing"
    assert env.client.get(f"/repo/{repo_id}").json()[repo_id]["status"] == "Completed"


def test_private_or_invalid_url_is_rejected(env):
    expected = {"detail": "Invalid or private GitHub repository URL."}
    invalid = env.client.post("/repo", json={"repo_url": "https://example.com/a/b"})
    env.git.public = False
    private = env.client.post("/repo", json={"repo_url": URL})

    assert (invalid.status_code, invalid.json()) == (400, expected)
    assert (private.status_code, private.json()) == (400, expected)


def test_unknown_repository(env):
    status = env.client.get("/repo/unknown")
    answer = env.client.get("/ask", params={"repo_id": "unknown", "question": "Hi"})

    assert (status.status_code, status.json()) == (
        404, {"detail": "Repository ID not found."})
    assert (answer.status_code, answer.json()) == (
        400, {"detail": "Repository is not ready for questions."})


def test_question_searches_the_repository(env):
    repo_id, _ = submit(env)
    env.llm.responses = [
        AIMessage("", tool_calls=[
            {"name": "search_document", "args": {"query": "greet"}, "id": "1"}]),
        AIMessage("It returns hello."),
    ]

    answer = env.client.get(
        "/ask", params={"repo_id": repo_id, "question": "What does greet do?"})

    assert answer.json() == "It returns hello."
    result = env.llm.received[-1][-1]
    assert isinstance(result, ToolMessage)
    assert result.content.startswith("File: app.py\n")


def test_history_is_kept_per_session(env):
    repo_id, _ = submit(env)

    def ask(question, session_id):
        env.client.get("/ask", params={
            "repo_id": repo_id, "question": question, "session_id": session_id})
        # The system prompt is left out
        return [message.content for message in env.llm.received[-1][1:]]

    assert ask("First", "a") == ["First"]
    assert ask("Second", "a") == ["First", "An answer.", "Second"]
    assert ask("Other", "b") == ["Other"]


def test_deleted_repository_leaves_nothing_behind(env):
    repo_id, _ = submit(env)
    other_id, _ = submit(env, "https://github.com/owner/other")
    for target in (repo_id, other_id):
        env.client.get("/ask", params={
            "repo_id": target, "question": "Hi", "session_id": "a"})

    response = env.client.delete(f"/repo/{repo_id}")

    assert response.status_code == 204
    assert list(env.client.get("/repos").json()) == [other_id]
    assert JsonRepoStore(env.path / "repos.json").get(repo_id) is None
    assert list(env.vector_store.chunks) == [other_id]
    assert env.history.get("a", repo_id) == []
    assert len(env.history.get("a", other_id)) == 1


def test_deleted_repository_can_be_added_again(env):
    repo_id, _ = submit(env)
    env.client.delete(f"/repo/{repo_id}")

    _, state = submit(env)

    assert state["status"] == "Processing"
    assert env.client.get(f"/repo/{repo_id}").json()[repo_id]["status"] == "Completed"


def test_repository_being_indexed_cannot_be_deleted(env):
    env.store.save("busy", RepoRecord(URL, RepoStatus.PROCESSING))

    response = env.client.delete("/repo/busy")

    assert response.status_code == 409
    assert env.store.get("busy") is not None


def test_deleting_unknown_repository(env):
    assert env.client.delete("/repo/unknown").status_code == 404

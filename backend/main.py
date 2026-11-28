from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel

from config import settings
from ingest import (get_repo_id, ingest_repo, is_public_github_repo,
                    is_valid_github_url, normalize_repo_url)
from registry import registry
from search import answer_question


class Request(BaseModel):
    repo_url: str


app = FastAPI(title="Code Document Assistant")


def ingest(repo_url: str, repo_path: str):
    repo_id = get_repo_id(repo_url)
    try:
        details = ingest_repo(repo_url, repo_path)
        registry.save(repo_id, repo_url, "Completed", details=details)
    except Exception as e:
        registry.save(repo_id, repo_url, "Failed", error=str(e))


@app.post('/repo')
def clone_repo(req: Request, background_tasks: BackgroundTasks):
    """
    create Repo ID
    step 1: clone repo
    step 2: read all files
    step 3: chunk files into smaller pieces and document them
    step 4: store the documentation in a vector database
    step 5: remove the cloned repo
    """
    repo_url = normalize_repo_url(req.repo_url)
    if not (is_valid_github_url(repo_url) and is_public_github_repo(repo_url)):
        raise HTTPException(
            status_code=400, detail="Invalid or private GitHub repository URL.")

    repo_id = get_repo_id(repo_url)
    # Endpoints run in a thread pool, so checking and claiming a repo must be atomic
    with registry.lock:
        repo = registry.get(repo_id)
        # A failed ingestion is started again; anything else is just reported
        if repo is None or repo["status"] == "Failed":
            registry.save(repo_id, repo_url, "Processing")
            background_tasks.add_task(
                ingest, repo_url, str(settings.CLONE_DIR))
        return {repo_id: registry.get(repo_id)}


@app.get('/repos')
def list_repos():
    """
    List every repository with its ID, URL and status.
    """
    return registry.all()


@app.get('/repo/{repo_id}')
def get_repo_status(repo_id: str):
    """
    Get the status of the repository processing.
    """
    repo = registry.get(repo_id)
    if repo:
        return {repo_id: repo}
    else:
        raise HTTPException(
            status_code=404, detail="Repository ID not found.")


@app.get('/ask')
def ask_question(repo_id: str, question: str, session_id: str | None = None):
    """
    Ask a question about the repository.
    Send the same session_id again to ask follow-up questions.
    """
    repo = registry.get(repo_id)
    if repo is None or repo["status"] != "Completed":
        raise HTTPException(
            status_code=400, detail="Repository is not ready for questions.")
    return answer_question(repo_id, question, session_id)

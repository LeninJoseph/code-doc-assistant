from threading import Lock

from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel

from config import settings
from ingest import get_repo_id, is_public_github_repo, is_valid_github_url, ingest_repo
from search import answer_question


class Request(BaseModel):
    repo_url: str


STATUS: dict[str, dict] = {}
# Endpoints run in a thread pool, so checking and claiming a repo must be atomic
STATUS_LOCK = Lock()

app = FastAPI(title="Code Document Assistant")


def ingest(repo_url: str, repo_path: str):
    repo_id = get_repo_id(repo_url)
    try:
        ingest_repo(repo_url, repo_path)
        STATUS[repo_id] = {"status": "Completed"}
    except Exception as e:
        STATUS[repo_id] = {"status": "Failed", "error": str(e)}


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
    if not (is_valid_github_url(req.repo_url) and is_public_github_repo(req.repo_url)):
        raise HTTPException(
            status_code=400, detail="Invalid or private GitHub repository URL.")

    repo_id = get_repo_id(req.repo_url)
    with STATUS_LOCK:
        # A failed ingestion is started again; anything else is just reported
        if repo_id not in STATUS or STATUS[repo_id]["status"] == "Failed":
            STATUS[repo_id] = {"status": "Processing"}
            background_tasks.add_task(
                ingest, req.repo_url, str(settings.CLONE_DIR))
        return {repo_id: STATUS[repo_id]}


@app.get('/repo/{repo_id}')
def get_repo_status(repo_id: str):
    """
    Get the status of the repository processing.
    """
    if repo_id in STATUS:
        return {repo_id: STATUS[repo_id]}
    else:
        raise HTTPException(
            status_code=404, detail="Repository ID not found.")


@app.get('/ask')
def ask_question(repo_id: str, question: str):
    """
    Ask a question about the repository.
    """
    if repo_id not in STATUS or STATUS[repo_id]["status"] != "Completed":
        raise HTTPException(
            status_code=400, detail="Repository is not ready for questions.")
    return answer_question(repo_id, question)

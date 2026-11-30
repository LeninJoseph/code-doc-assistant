from fastapi import APIRouter, BackgroundTasks

from api.dependencies import RepoServiceDep
from api.schemas import RepoMap, RepoState, RepoSubmission

router = APIRouter(tags=["repositories"])


@router.post("/repo", response_model=RepoMap, response_model_exclude_unset=True)
def clone_repo(submission: RepoSubmission, background_tasks: BackgroundTasks,
               repos: RepoServiceDep):
    """
    Submit a repository. Indexing runs in the background:
    clone it, read its files, split them into chunks, store the chunks in the
    vector database, then remove the clone.
    """
    repo_id, record, should_ingest = repos.submit(submission.repo_url)
    if should_ingest:
        background_tasks.add_task(repos.ingest, repo_id, record.url)
    return {repo_id: RepoState.from_record(record)}


@router.get("/repos", response_model=RepoMap, response_model_exclude_unset=True)
def list_repos(repos: RepoServiceDep):
    """
    List every repository with its ID, URL and status.
    """
    return {repo_id: RepoState.from_record(record)
            for repo_id, record in repos.list_all().items()}


@router.get("/repo/{repo_id}", response_model=RepoMap,
            response_model_exclude_unset=True)
def get_repo_status(repo_id: str, repos: RepoServiceDep):
    """
    Get the status of the repository processing.
    """
    return {repo_id: RepoState.from_record(repos.get(repo_id))}


@router.delete("/repo/{repo_id}", status_code=204)
def delete_repo(repo_id: str, repos: RepoServiceDep):
    """
    Delete a repository, its indexed chunks and its chat history.
    """
    repos.delete(repo_id)

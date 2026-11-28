import hashlib
import re
import git
import os
import shutil
from collections import Counter
from pathlib import Path

from langchain_chroma import Chroma
from config import settings
from langchain_text_splitters import RecursiveCharacterTextSplitter, Language
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings

GITHUB_RE = r"^https://github\.com/[^/]+/[^/]+$"


def is_valid_github_url(url: str) -> bool:
    """Check if the given URL is a valid GitHub repository URL."""
    return bool(re.match(GITHUB_RE, url))


def is_public_github_repo(url: str) -> bool:
    """Check if the repository can be read without credentials, without cloning it."""
    try:
        git.Git().execute(
            # An empty helper stops saved credentials making a private repo look public
            ["git", "-c", "credential.helper=", "ls-remote", url, "HEAD"],
            # Fail straight away instead of prompting for a username or password
            env={"GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "", "SSH_ASKPASS": ""},
        )
        return True
    except git.exc.GitCommandError as e:
        # GitHub asks for credentials when a repo is private or doesn't exist
        denied = ("Repository not found", "could not read Username",
                  "Authentication failed")
        if any(message in str(e) for message in denied):
            return False
        raise


def normalize_repo_url(url: str) -> str:
    """Drop the spaces, trailing slashes and .git suffix that don't change the repo."""
    url = url.strip().rstrip("/")
    url = re.sub(r"\.git$", "", url, flags=re.IGNORECASE)
    # The scheme and host are case-insensitive
    return re.sub(r"^https://github\.com/", "https://github.com/", url,
                  flags=re.IGNORECASE)


def get_repo_id(repo_url: str) -> str:
    # Create a hash of the repo URL to use as a unique ID.
    # GitHub ignores case in owner and repo names, so the hash does too.
    key = normalize_repo_url(repo_url).lower()
    return hashlib.md5(key.encode()).hexdigest()


def load_documents(repo_path: str, repo_id: str) -> list[Document]:
    """Read each supported file in the repository into one Document."""
    languages = {**settings.DOCUMENT_FILES, **settings.PROGRAMMING_LANGUAGES}
    ignored = set(settings.FILES_TO_IGNORE) | set(settings.IGNORE_DIRS)
    documents = []

    for file in Path(repo_path).glob("**/*"):
        # Symlinks are skipped so a repo can't point us at files outside it
        if file.is_symlink() or not file.is_file():
            continue
        # Check every path component, so files inside ignored folders are skipped
        if ignored.intersection(file.relative_to(repo_path).parts):
            continue
        ext = file.suffix
        if ext not in languages:
            continue
        content = file.read_text(encoding="utf-8", errors="ignore")
        documents.append(Document(page_content=content, metadata={
            # Relative to the repo root, so citations don't expose the clone path
            "source": file.relative_to(repo_path).as_posix(),
            "language": languages[ext],
            "repo_id": repo_id}))

    return documents


def get_text_splitter(language: str) -> RecursiveCharacterTextSplitter:
    """Return a language-aware splitter, or a generic one if unsupported."""
    options = {"chunk_size": 1000, "chunk_overlap": 200}
    try:
        return RecursiveCharacterTextSplitter.from_language(
            Language(language), **options)
    except ValueError:
        return RecursiveCharacterTextSplitter(**options)


def chunk_documents(documents: list[Document]) -> list[Document]:
    """
    Chunk the documents into smaller pieces using RecursiveCharacterTextSplitter.
    """
    chunks = []
    for document in documents:
        splitter = get_text_splitter(document.metadata["language"])
        chunks.extend(splitter.split_documents([document]))

    return chunks


def save_in_chromadb(repo_id: str):
    """Open the vector store collection that holds this repository's chunks."""
    return Chroma(
        collection_name=repo_id,
        embedding_function=OpenAIEmbeddings(
            model=settings.EMBEDDING_MODEL_NAME),
        collection_metadata={"repo_id": repo_id},
        persist_directory=settings.PERSIST_DIRECTORY
    )


def get_repo_details(repo_url: str, repo: git.Repo, documents: list[Document],
                     chunk_count: int) -> dict:
    """Summarise the cloned repository and what was indexed from it."""
    owner, name = normalize_repo_url(repo_url).split("/")[-2:]
    commit = None
    if repo.head.is_valid():  # an empty repository has no commits
        latest = repo.head.commit
        commit = {
            "sha": latest.hexsha[:7],
            "message": latest.summary,
            "author": latest.author.name,
            "date": latest.committed_datetime.isoformat(),
        }
    return {
        "name": f"{owner}/{name}",
        "url": repo_url,
        "branch": None if repo.head.is_detached else repo.active_branch.name,
        "commit": commit,
        "file_count": len(documents),
        "chunk_count": chunk_count,
        # Number of indexed files per language, most common first
        "languages": dict(Counter(
            d.metadata["language"] for d in documents).most_common()),
        "files": sorted(d.metadata["source"] for d in documents),
    }


def ingest_repo(repo_url: str, clone_dir: str) -> dict:
    """
    Clone the repository into clone_dir, store its chunks in the vector
    database, then delete the clone whether or not that succeeded.
    Returns details about the repository.
    """

    # Create a unique ID for the repo
    repo_id = get_repo_id(repo_url)
    repo_path = os.path.join(clone_dir, repo_id)

    # A leftover clone may be partial (e.g. the process was killed), so start over
    if os.path.exists(repo_path):
        shutil.rmtree(repo_path)

    try:
        repo = git.Repo.clone_from(repo_url, repo_path)

        documents = load_documents(repo_path, repo_id)
        chunks = chunk_documents(documents)
        store = save_in_chromadb(repo_id)
        # Drop chunks from any earlier attempt, so re-ingesting can't duplicate them
        store.reset_collection()

        for i in range(0, len(chunks), 100):  # Save in batches of 100
            store.add_documents(chunks[i: i + 100])

        # Read the details now, while the clone still exists
        return get_repo_details(repo_url, repo, documents, len(chunks))
    finally:
        # ignore_errors: a failed clone may leave nothing to remove
        shutil.rmtree(repo_path, ignore_errors=True)

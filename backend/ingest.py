import hashlib
import re
import git
import os
import shutil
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


def get_repo_id(repo_url: str) -> str:
    # Create a hash of the repo URL to use as a unique ID
    repo_id = hashlib.md5(repo_url.encode()).hexdigest()
    return repo_id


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


def ingest_repo(repo_url: str, clone_dir: str) -> None:
    """
    Clone the repository into clone_dir, store its chunks in the vector
    database, then delete the clone whether or not that succeeded.
    """

    # Create a unique ID for the repo
    repo_id = get_repo_id(repo_url)
    repo_path = os.path.join(clone_dir, repo_id)

    # A leftover clone may be partial (e.g. the process was killed), so start over
    if os.path.exists(repo_path):
        shutil.rmtree(repo_path)

    try:
        git.Repo.clone_from(repo_url, repo_path)

        documents = load_documents(repo_path, repo_id)
        chunks = chunk_documents(documents)
        store = save_in_chromadb(repo_id)
        # Drop chunks from any earlier attempt, so re-ingesting can't duplicate them
        store.reset_collection()

        for i in range(0, len(chunks), 100):  # Save in batches of 100
            store.add_documents(chunks[i: i + 100])
    finally:
        # ignore_errors: a failed clone may leave nothing to remove
        shutil.rmtree(repo_path, ignore_errors=True)

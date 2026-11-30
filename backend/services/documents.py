"""Reads a cloned repository's files and splits them into chunks."""

from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import Language, RecursiveCharacterTextSplitter


def load_documents(repo_path: Path, repo_id: str, languages: dict[str, str],
                   ignored: set[str]) -> list[Document]:
    """Read each supported file into one Document.

    languages maps a file extension to its language. Files and folders named in
    ignored are skipped.
    """
    documents = []

    for file in repo_path.glob("**/*"):
        # Symlinks are skipped so a repo can't point us at files outside it
        if file.is_symlink() or not file.is_file():
            continue
        # Check every path component, so files inside ignored folders are skipped
        if ignored.intersection(file.relative_to(repo_path).parts):
            continue
        if file.suffix not in languages:
            continue
        content = file.read_text(encoding="utf-8", errors="ignore")
        documents.append(Document(page_content=content, metadata={
            # Relative to the repo root, so citations don't expose the clone path
            "source": file.relative_to(repo_path).as_posix(),
            "language": languages[file.suffix],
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
    """Split each document into smaller pieces, according to its language."""
    chunks = []
    for document in documents:
        splitter = get_text_splitter(document.metadata["language"])
        chunks.extend(splitter.split_documents([document]))

    return chunks

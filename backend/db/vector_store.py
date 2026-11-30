"""Repository chunks in Chroma, one collection per repository."""

from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

BATCH_SIZE = 100


class ChromaVectorStore:
    def __init__(self, persist_directory: Path, embeddings: Embeddings):
        self._persist_directory = str(persist_directory)
        self._embeddings = embeddings

    def replace(self, repo_id: str, chunks: list[Document]) -> None:
        collection = self._collection(repo_id)
        # Drop chunks from any earlier attempt, so re-ingesting can't duplicate them
        collection.reset_collection()

        for i in range(0, len(chunks), BATCH_SIZE):
            collection.add_documents(chunks[i: i + BATCH_SIZE])

    def search(self, repo_id: str, query: str, limit: int) -> list[Document]:
        return self._collection(repo_id).similarity_search(query, k=limit)

    def delete(self, repo_id: str) -> None:
        self._collection(repo_id).delete_collection()

    def _collection(self, repo_id: str) -> Chroma:
        return Chroma(
            collection_name=repo_id,
            embedding_function=self._embeddings,
            collection_metadata={"repo_id": repo_id},
            persist_directory=self._persist_directory,
        )

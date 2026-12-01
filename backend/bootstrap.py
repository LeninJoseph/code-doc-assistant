"""Builds the application's objects and connects them. Nothing else creates them."""

from dataclasses import dataclass

from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from clients.git_client import GitPythonClient
from config import Settings
from db.chat_history import InMemoryChatHistory
from db.repo_store import JsonRepoStore
from db.vector_store import ChromaVectorStore
from services.chat_service import ChatService
from services.ingestion_service import IngestionService
from services.repo_service import RepoService


@dataclass(frozen=True)
class Services:
    repos: RepoService
    chat: ChatService


def build_services(settings: Settings) -> Services:
    git_client = GitPythonClient()
    vector_store = ChromaVectorStore(
        settings.CHROMA_DIR,
        OpenAIEmbeddings(model=settings.EMBEDDING_MODEL_NAME,
                         api_key=settings.OPENAI_API_KEY),
    )
    ingestion = IngestionService(
        git_client,
        vector_store,
        clone_dir=settings.CLONE_DIR,
        languages={**settings.DOCUMENT_FILES,
                   **settings.PROGRAMMING_LANGUAGES},
        ignored=set(settings.FILES_TO_IGNORE) | set(settings.IGNORE_DIRS),
    )
    history = InMemoryChatHistory(settings.MAX_CHAT_TURNS, settings.MAX_CHATS)
    repos = RepoService(
        JsonRepoStore(settings.REGISTRY_FILE),
        git_client,
        ingestion,
        vector_store,
        history)

    chat = ChatService(
        repos,
        vector_store,
        history,
        ChatOpenAI(model=settings.CHAT_MODEL_NAME, temperature=0,
                   api_key=settings.OPENAI_API_KEY),
    )
    return Services(repos=repos, chat=chat)

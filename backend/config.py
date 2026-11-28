"""Application settings loaded from environment variables and the .env file.

Usage:
    from config import settings

    settings.app_name
"""

from functools import lru_cache
import os
import tempfile
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv

load_dotenv()  # take environment variables from .env file

BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    """Each field maps to the env variable of the same name (case-insensitive).

    Real environment variables take priority over values in .env.
    A field without a default is required: startup fails if it is missing.
    """

    # Outside the project, so uvicorn --reload doesn't restart on cloned files
    CLONE_DIR: Path = Path(tempfile.gettempdir()) / "code_doc_assistant" / "repos"
    CHROME_DIR: Path = BASE_DIR / "data" / "chroma_db"

    # Maps each repository ID to its URL and status
    REGISTRY_FILE: Path = BASE_DIR / "data" / "repos.json"

    FILES_TO_IGNORE: list[str] = [
        ".git",
        ".github",
        ".gitignore",
        ".gitattributes",
        ".DS_Store",
    ]
    IGNORE_DIRS: list[str] = ["node_modules", "venv", ".venv", "__pycache__"]

    DOCUMENT_FILES: dict[str, str] = {".md": "markdown"}

    PROGRAMMING_LANGUAGES: dict[str, str] = {
        ".py": "python",
        ".js": "js",
        ".ts": "ts",
        ".java": "java",
        ".c": "c",
        ".cpp": "cpp",
        ".cs": "csharp",
        ".rb": "ruby",
        ".go": "go",
        ".php": "php",
        ".rs": "rust",
        ".swift": "swift",
        ".kt": "kotlin",
        ".scala": "scala",
        ".sh": "shell",
    }

    PERSIST_DIRECTORY: str = str(BASE_DIR / "data" / "chroma_db")

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Code Document Assistant"
    debug: bool = False
    host: str = "127.0.0.1"
    port: int = 8000

    # SecretStr keeps the value out of logs and reprs.
    # Read it with settings.llm_api_key.get_secret_value()
    OPENAI_API_KEY: SecretStr | None = os.environ.get("OPENAI_API_KEY", None)

    EMBEDDING_MODEL_NAME: str = os.environ.get(
        "EMBEDDING_MODEL_NAME", "text-embedding-3-small")

    CHAT_MODEL_NAME: str = os.environ.get("CHAT_MODEL_NAME", "gpt-4o-mini")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

"""Application settings loaded from environment variables and the .env file.

Only bootstrap.py reads these; everything else receives the values it needs.
"""

import tempfile
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    """Each field maps to the env variable of the same name (case-insensitive).

    Real environment variables take priority over values in .env.
    A field without a default is required: startup fails if it is missing.
    """

    # Outside the project, so uvicorn --reload doesn't restart on cloned files
    CLONE_DIR: Path = Path(tempfile.gettempdir()) / "code_doc_assistant" / "repos"
    CHROMA_DIR: Path = BASE_DIR / "data" / "chroma_db"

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

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Chat memory limits
    MAX_CHAT_TURNS: int = 5
    MAX_CHATS: int = 100

    # SecretStr keeps the value out of logs and reprs
    OPENAI_API_KEY: SecretStr

    EMBEDDING_MODEL_NAME: str = "text-embedding-3-small"
    CHAT_MODEL_NAME: str = "gpt-4o-mini"


def load_settings() -> Settings:
    # Also export .env to the environment, where libraries such as LangSmith look
    load_dotenv(BASE_DIR / ".env")
    return Settings()

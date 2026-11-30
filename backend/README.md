# Code Document Assistant: Backend

A FastAPI service that indexes public GitHub repositories in a Chroma vector
store and answers questions about them with an OpenAI model.

For the whole app, including the frontend and Docker, see the
[project README](../README.md). For the design, see
[Architecture](../docs/architecture.md).

## Requirements

- Python 3.13
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- Git
- An [OpenAI API key](https://platform.openai.com/api-keys). Indexing and
  questions are billed to it.

## Setup

Run all commands from `backend/`.

```bash
uv sync
cp ../.env-example .env
```

Edit `.env` and set `OPENAI_API_KEY`.

## Run

```bash
uv run uvicorn main:app --reload
```

The API runs at http://127.0.0.1:8000, with interactive documentation at
http://127.0.0.1:8000/docs.

## Test

```bash
uv run pytest
```

The tests need no API key or network access. Git and the chat model are replaced
by stand-ins, and Chroma is tested with fake embeddings. The stand-ins are in
`tests/fakes.py`, and `tests/conftest.py` builds the app with them.

## Configuration

Settings are read from environment variables and `.env`. Environment variables
take priority. All are defined in `config.py`.

| Variable | Default | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | none (required) | OpenAI authentication |
| `EMBEDDING_MODEL_NAME` | `text-embedding-3-small` | Model used to index and search |
| `CHAT_MODEL_NAME` | `gpt-4o-mini` | Model that answers questions. It must support tool calling |
| `CLONE_DIR` | `code_doc_assistant/repos` in the system temporary folder | Where repositories are cloned during indexing |
| `CHROMA_DIR` | `data/chroma_db` | Vector store location |
| `REGISTRY_FILE` | `data/repos.json` | Repository records |
| `MAX_CHAT_TURNS` | `5` | Questions and answers remembered per chat |
| `MAX_CHATS` | `100` | Chats remembered at once |

The indexed file types and ignored names are also settings: `DOCUMENT_FILES`,
`PROGRAMMING_LANGUAGES`, `FILES_TO_IGNORE` and `IGNORE_DIRS`. To override one
with an environment variable, give its value as JSON.

After changing the embedding model, stop the backend, delete the stored data and
index the repositories again.

## API

| Method | Path | Description | Errors |
|---|---|---|---|
| `POST` | `/repo` | Index a repository. Body: `{"repo_url": "..."}` | `400` invalid or private URL |
| `GET` | `/repos` | List all repositories | |
| `GET` | `/repo/{repo_id}` | Get one repository | `404` unknown ID |
| `DELETE` | `/repo/{repo_id}` | Delete a repository, its chunks and chats. Returns `204` | `404` unknown ID, `409` still being indexed |
| `GET` | `/ask` | Ask a question. Parameters: `repo_id`, `question` and optional `session_id` | `400` repository not ready |

A missing or malformed parameter returns `422`.

Repository responses are keyed by repository ID:

```json
{
  "<repo_id>": {
    "url": "https://github.com/owner/repository",
    "status": "Processing"
  }
}
```

`status` is `Processing`, `Completed` or `Failed`. A completed repository also
has `details`, and a failed one has `error`. Submit a failed repository again to
retry it.

`/ask` returns the answer as a JSON string. Send the same `session_id` to ask
follow-up questions:

```bash
curl -G http://127.0.0.1:8000/ask \
  --data-urlencode "repo_id=<repo_id>" \
  --data-urlencode "question=What does this project do?" \
  --data-urlencode "session_id=demo"
```

## Project layout

```text
backend/
├── main.py          Creates the FastAPI app
├── bootstrap.py     Builds and connects the services
├── config.py        Settings
├── api/             Routes, schemas, dependencies, error responses
├── services/        Business logic, and the interfaces it depends on (ports.py)
├── db/              Repository records, vector store, chat history
├── clients/         Git operations
├── domain/          Core types, errors, URL rules
└── tests/
```

When making changes:

- Keep routes limited to HTTP handling, and put rules in `services/`.
- Pass dependencies through constructors, and create objects in `bootstrap.py`.
- To change a storage backend, implement its interface in `services/ports.py`.
- The `Dockerfile` copies each source folder by name, so add any new one there.

## Limitations

- Run a single worker, because the registry lock and chat history belong to one
  process.
- Chat history is lost on restart.
- The API has no authentication, so don't expose it to a network you don't trust.

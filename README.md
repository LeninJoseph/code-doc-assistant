# Code Document Assistant

Ask questions about a public GitHub repository. The app clones the repository,
indexes its code and Markdown files in a Chroma vector store, and answers
questions with an OpenAI model, citing the files it used.

- **Backend:** FastAPI, LangChain, Chroma (`backend/`)
- **Frontend:** React and Vite (`frontend/`)

OpenAI is used because an API key was already available. Other providers or
Hugging Face models could be used instead, but that requires code changes; see
[Model choice](docs/architecture.md#model-choice).

## Prerequisites

- An [OpenAI API key](https://platform.openai.com/api-keys). Indexing and
  questions are billed to it.
- To run with Docker: Docker with Docker Compose.
- To run locally:
  - Python 3.13
  - [uv](https://docs.astral.sh/uv/getting-started/installation/)
  - Node.js 20.19 or later in the 20.x line, or 22.12 or later
  - Git

## Setup

1. Clone the repository:

   ```bash
   git clone https://github.com/LeninJoseph/code-doc-assistant.git
   cd code-doc-assistant
   ```

2. Create the backend environment file:

   ```bash
   cp .env-example backend/.env
   ```

3. Edit `backend/.env` and set your API key.

   | Variable | Required | Default | Purpose |
   |---|---|---|---|
   | `OPENAI_API_KEY` | Yes | none | OpenAI authentication |
   | `EMBEDDING_MODEL_NAME` | No | `text-embedding-3-small` | Model used to index and search |
   | `CHAT_MODEL_NAME` | No | `gpt-4o-mini` | Model that answers questions |

   To trace requests in LangSmith, also set `LANGSMITH_TRACING`,
   `LANGSMITH_ENDPOINT`, `LANGSMITH_API_KEY` and `LANGSMITH_PROJECT`. Tracing
   sends questions and repository excerpts to LangSmith.

Then run the app with Docker or locally.

## Run with Docker

From the project root:

```bash
docker compose up --build
```

Open http://localhost:8080. To use another port:

```bash
FRONTEND_PORT=3000 docker compose up --build
```

Only the frontend is published, and only to your machine. The backend is reached
through it at `/api`.

Stop the app with `docker compose down`. Indexed repositories are kept in the
`backend-data` volume; `docker compose down -v` deletes them.

## Run locally

Use two terminals, both starting from the project root.

**1. Backend**

```bash
cd backend
uv sync
uv run uvicorn main:app --reload
```

The API runs at http://127.0.0.1:8000, with interactive documentation at
http://127.0.0.1:8000/docs.

**2. Frontend**

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Requests to `/api/*` are forwarded to
`http://127.0.0.1:8000`. To use another backend address, set `BACKEND_URL` in
`frontend/.env.local`.

## Tests

The tests use stand-ins for Git, the chat model and embeddings, so they need no
API key or network access:

```bash
cd backend
uv run pytest
```

How the backend is organised is described in
[Backend structure](docs/architecture.md#backend-structure).

## Usage

1. Enter a repository URL such as `https://github.com/owner/repository` and
   select **Add repository**.
2. Wait for indexing to finish.
3. Ask questions about the code. Follow-up questions use the chat history.
4. To remove a repository, select it and choose **Delete**. This is not available
   while it is being indexed.

Indexed files are Markdown (`.md`) and source files ending in `.py`, `.js`,
`.ts`, `.java`, `.c`, `.cpp`, `.cs`, `.rb`, `.go`, `.php`, `.rs`, `.swift`,
`.kt`, `.scala` and `.sh`.

## API

| Method | Path | Description |
|---|---|---|
| `POST` | `/repo` | Index a repository. Body: `{"repo_url": "..."}` |
| `GET` | `/repos` | List all repositories and their status |
| `GET` | `/repo/{repo_id}` | Get one repository's status and details |
| `DELETE` | `/repo/{repo_id}` | Delete a repository, its indexed data and chats |
| `GET` | `/ask?repo_id=...&question=...` | Ask a question. Add `session_id` to allow follow-ups |

Example, with the backend running locally:

```bash
curl -X POST http://127.0.0.1:8000/repo \
  -H "Content-Type: application/json" \
  -d '{"repo_url": "https://github.com/LeninJoseph/code-doc-assistant"}'
```

The response is keyed by the repository ID. When its status is `Completed`, use
that ID to ask a question:

```bash
curl -G http://127.0.0.1:8000/ask \
  --data-urlencode "repo_id=<repo_id>" \
  --data-urlencode "question=What does this project do?"
```

## Data and limitations

- When run locally, the vector store and repository list are saved in
  `backend/data/`. Stop the backend and delete that folder to start over.
- Chat history is held in memory: the last 5 turns of up to 100 chats. It is
  lost when the backend restarts.
- A repository interrupted by a restart is marked `Failed`. Submit it again.
- A repository that has been indexed isn't updated when you submit it again.
- Run a single backend worker, because the repository list and chat history live
  in that process.
- The API has no authentication, so don't expose it to a network you don't trust.

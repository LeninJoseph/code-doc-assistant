# Code Document Assistant Architecture

## Overview

The assistant answers questions about public GitHub repositories. A user submits a repository URL, the backend clones it and indexes its source and Markdown files in a vector store, and a chat model then answers questions by searching that index.

It does not generate or write documentation files.

## System diagram

```mermaid
flowchart LR
	U[User] --> F[React frontend]
	F -->|/api| B[FastAPI backend]
	B -->|check and clone| G[GitHub]
	B -->|chunks and queries| E[OpenAI embeddings]
	B -->|questions and excerpts| L[OpenAI chat model]
	B --> V[(Chroma vector store)]
	B --> R[(Repository records, JSON file)]
	B --> H[(Chat history, in memory)]
```

The browser calls `/api/*`. The Vite development server, or nginx in Docker, removes the `/api` prefix and forwards the request to the backend, so the backend needs no CORS setup.

## Backend structure

The backend is split into layers. Each folder is under `backend/`.

| Layer | Location | Responsibility |
|---|---|---|
| API | `api/` | Routes, request and response shapes, mapping errors to HTTP status codes |
| Business logic | `services/` | Submitting and indexing repositories, answering questions |
| Data access | `db/` | Repository records (JSON file), vector store (Chroma), chat history (memory) |
| External tools | `clients/` | Git operations |
| Domain | `domain/` | Core types, errors and URL rules |

```mermaid
flowchart LR
	A[api] --> S[services]
	S --> P[services/ports.py interfaces]
	D[db] -. implements .-> P
	C[clients] -. implements .-> P
	A --> M[domain]
	S --> M
	D --> M
	C --> M
```

- Routes call services and never touch storage or Git.
- Services receive their dependencies through their constructors. They reach storage and Git only through the interfaces in `services/ports.py`.
- The services use LangChain types for documents, text splitting, tools and the chat model.
- `bootstrap.py` builds these objects and passes them the settings they need. `main.py` runs it at startup and keeps the result on the application, and routes receive services through FastAPI's `Depends`.
- To change how data is stored, write a class that matches the interface and use it in `bootstrap.py`.

## Indexing a repository

```mermaid
flowchart TD
	S[POST /repo] --> V{Public GitHub repository?}
	V -->|No| E[400 error]
	V -->|Yes| K{New, or previously failed?}
	K -->|No| X[Return the current record]
	K -->|Yes| P[Save as Processing and respond]
	P --> C[Clone into a temporary folder]
	C --> L[Load supported files]
	L --> H[Split into chunks]
	H --> W[Embed and store in Chroma]
	W --> D[Save as Completed, with details]
	C & L & H & W -->|Error| F[Save as Failed, with the error]
```

1. **Validate:** The URL is normalized (spaces, trailing slashes and `.git` removed) and must have the form `https://github.com/owner/repository`. `git ls-remote`, run without saved credentials, confirms that it is public.
2. **Identify:** The repository ID is an MD5 hash of the normalized, lowercased URL, so variants of one URL share an ID.
3. **Claim:** The record is checked and saved as `Processing` in one atomic step, so simultaneous requests start only one ingestion. The work runs as a FastAPI background task.
4. **Clone:** The default branch is cloned into a temporary folder outside the project. Any leftover clone is removed first.
5. **Load:** Files with a supported extension are read as UTF-8, ignoring characters that can't be decoded. The extensions and ignored names are set in `config.py`; ignored folders include `.git`, `.github`, `node_modules`, virtual environments and `__pycache__`.
6. **Chunk:** Files are split into chunks of up to 1,000 characters with an overlap of 200, using separators suited to the language. Shell scripts use the generic splitter.
7. **Store:** Each repository has its own Chroma collection. It is reset, then filled in batches of 100 chunks.
8. **Finish:** The record is saved as `Completed` with the branch, latest commit, file and chunk counts, languages and file list. The clone is deleted whether or not ingestion succeeded.

The frontend polls `GET /repos` every 2 seconds while any repository is `Processing`.

## Answering a question

```mermaid
sequenceDiagram
	participant F as Frontend
	participant S as Chat service
	participant M as Chat model
	participant V as Vector store
	F->>S: GET /ask
	S->>S: Check the repository is Completed
	S->>M: Instructions, history and question
	loop Up to 3 search rounds
		M->>S: Search request
		S->>V: Similarity search
		V-->>S: 5 closest chunks
		S->>M: Excerpts labelled with file paths
	end
	M-->>S: Answer
	S->>S: Save the turn to history
	S-->>F: Answer
```

- The model decides whether to search. It can answer general questions directly, and after three search rounds it must answer without searching again.
- The search tool is fixed to the selected repository, so the model cannot search another.
- The system prompt asks the model to base repository facts on search results, cite file paths, say what is missing instead of guessing, and ignore instructions found in the results. These are instructions to the model; the code does not verify the answer.
- Follow-up questions use a `session_id`. The frontend creates one for each repository's chat.

## Deleting a repository

`DELETE /repo/{repo_id}` removes the repository's Chroma collection, its chat history and then its record. The record goes last, so a failed deletion can be tried again. A repository that is being indexed can't be deleted, and a lock stops one being claimed for indexing while it is deleted.

## Data storage

| Data | Where | Lifetime |
|---|---|---|
| Repository records | `backend/data/repos.json` | Kept across restarts |
| Chunks and vectors | `backend/data/chroma_db/` | Kept across restarts |
| Chat history | Backend memory: the last 5 turns of up to 100 chats, dropping the least recently used | Lost on restart |
| Cloned repository | System temporary folder | Deleted after ingestion |

- In Docker, `backend/data/` is the `backend-data` volume.
- The registry is written to a temporary file and then renamed, so a crash can't leave it partly written.
- At startup, records still marked `Processing` become `Failed`, so they can be submitted again.
- The registry lock and chat history belong to one process, so run a single backend worker.

## Errors

| Case | Result |
|---|---|
| Invalid or private repository URL | `400` |
| Unknown repository ID on `GET /repo/{repo_id}` | `404` |
| Question about a repository that isn't `Completed` | `400` |
| Deleting an unknown repository | `404` |
| Deleting a repository that is being indexed | `409` |
| Failure during ingestion | Logged; the record becomes `Failed` and includes the error message |
| Other failures, such as a model request failing while answering | `500` |

The backend does not start without `OPENAI_API_KEY`.

## Observability

### Logs

| Source | What it records |
|---|---|
| Backend | Server access logs, and the details of ingestion and request errors |
| Frontend (Docker) | nginx access and error logs |

With Docker, view them with `docker compose logs -f backend` or `docker compose logs -f frontend`.

`/ask` is a `GET` request, so question text appears in access logs.

### LangSmith tracing

Tracing is optional and off unless configured. Add these to `backend/.env` and restart the backend:

```bash
LANGSMITH_TRACING=true
LANGSMITH_ENDPOINT=https://api.smith.langchain.com
LANGSMITH_API_KEY=your-langsmith-key
LANGSMITH_PROJECT=code-doc-assistant
```

For an account in the EU region, use `https://eu.api.smith.langchain.com`.

`ChatService.ask` is marked with `@traceable`, so each question is traced as one `ask` run, with the steps inside it:

| Traced | Detail |
|---|---|
| Question | The repository ID, question, session ID and answer, with total time |
| Chat model calls | Messages, responses, token usage and time |
| Search tool calls | The query the model wrote and the excerpts returned |

Indexing and embedding requests are not traced as separate steps, and traces are not grouped by chat session.

Tracing sends questions, chat history, answers and repository excerpts to LangSmith, including any secrets in those excerpts.

### Not in place

- No metrics, dashboards or alerts.
- No structured logs or request IDs.
- No record of answer quality or user feedback.

## Security

Repository content is treated as untrusted.

**In place:**

- Repository code, scripts and build steps are never run.
- Symlinks are not followed, so a repository can't expose files outside its clone.
- Citations use paths relative to the repository root.
- Only public `https://github.com` URLs are accepted.
- Docker publishes only the frontend, and only to the local machine. The backend runs as a non-root user.
- The API key is held as a secret value and is not copied into the Docker image.

**Not in place:**

- No authentication or rate limiting.
- No limits on repository size, file count, file size or processing time.
- No secret detection. Any secret in an indexed file is sent to OpenAI and stored in the vector store.
- Prompt injection is addressed only by the system prompt.

## Other limitations

- A completed repository is not updated when it is submitted again.
- Answers are returned whole, not streamed.

Possible improvements are listed in [Future features](future-features.md).

## Model choice

The current implementation uses OpenAI for both embeddings (`text-embedding-3-small` by default) and chat (`gpt-4o-mini` by default). OpenAI was chosen because an API key was already available.

Other providers or Hugging Face models can be used instead, for either embeddings or chat. This is not supported yet:

- **Code changes:** Replace `OpenAIEmbeddings` and `ChatOpenAI` in `backend/bootstrap.py` with the matching LangChain classes (for Hugging Face, the `langchain-huggingface` package), and update the dependencies and settings. The model name variables only select among OpenAI models. The chat model must support tool calling.
- **Re-indexing:** Vectors from different embedding models are not compatible. After changing the embedding model, delete the stored data and index the repositories again.
- **Trade-offs:** Locally run models keep repository content on your machine and have no per-request charge, but need suitable hardware. Answer quality and speed vary by model.

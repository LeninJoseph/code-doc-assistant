# Future Features

Features that could be added with more time. None of them is implemented yet.

## 1. Better UI

**Today:** A React app for adding a repository, viewing its status and details, and asking questions.

**Could add:**

- Streamed answers, so text appears as it is generated.
- Syntax highlighting and a copy button for code blocks.
- Clickable file citations that link to the file on GitHub at the indexed commit.
- Indexing progress, such as files and chunks processed.
- A list of past chats, with rename and delete.
- Dark mode, a mobile-friendly layout and better accessibility.

**Needs:** Streaming and progress require new backend support. Linking to the indexed commit requires storing the full commit SHA.

## 2. Authentication and authorization

**Today:** The API has no authentication. Anyone who can reach it can add repositories and ask questions on your API key.

**Could add:**

- Sign-in, for example with GitHub OAuth or another OpenID Connect provider.
- Per-user repositories and chats, so users see only their own.
- Roles, such as admin (manage users and models) and member (ask questions).
- Per-user rate limits and usage quotas to control cost.
- Private repository support, using access the user grants through GitHub.

**Needs:** A database for users and ownership, in place of the JSON repository list. Access tokens must be encrypted and kept out of logs.

## 3. Long-term memory

**Today:** Chat history is held in memory: the last 5 turns of up to 100 chats. It is lost when the backend restarts.

**Could add:**

- Chat history saved in a database, such as SQLite or PostgreSQL.
- Summaries of older turns, so long chats keep their context without sending every message to the model.
- Remembered user preferences, such as answer length or preferred language.
- Search across past chats.
- Controls to view and delete what is remembered.

**Needs:** A storage schema and a retention policy. Memory should be tied to a signed-in user, so authentication should come first.

## 4. Dynamic AI providers and models

**Today:** Only OpenAI is supported. Model names are set with `EMBEDDING_MODEL_NAME` and `CHAT_MODEL_NAME` and apply to every request. See [Model choice](architecture.md#model-choice).

**Could add:**

- A provider layer that creates the chat and embedding models from configuration.
- More providers, such as Anthropic or Google for chat, Hugging Face models, and local models through Ollama.
- Provider and model selection in the UI.
- Users supplying their own API keys.
- A fallback model when a provider fails.

**Needs:**

- The chat model must support tool calling, because answering relies on it to search the repository. Otherwise the search step must be redesigned.
- Each repository must record the embedding model used to index it. Questions must use the same model, and changing it means indexing again.
- User-supplied API keys must be encrypted and kept out of logs.

## Suggested order

1. **Dynamic providers and models:** self-contained, and removes the dependency on one provider.
2. **Authentication and authorization:** required before sharing the app, and the base for per-user data.
3. **Long-term memory:** builds on users and a database.
4. **Better UI:** small improvements can be made at any point; model selection, sign-in and chat history screens follow their features.

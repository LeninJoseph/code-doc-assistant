# Code Documentation Assistant Architecture

## Overview

The assistant accepts a repository URL or local path, retrieves a working copy, filters files according to guardrails, analyzes eligible source files, and generates documentation. The repository is treated as untrusted input. “Removing unwanted files” means excluding them from analysis; the assistant must not delete files from the repository.

## Architecture diagram

```mermaid
flowchart TD
	U[User enters repository URL or path] --> V[Validate input and access]
	V -->|Invalid| E[Return error]
	V -->|Valid| F[Fetch selected revision]
	F --> W[Isolated temporary workspace]
	W --> G[Apply file guardrails]
	G -->|Excluded| S[Skip and record reason]
	G -->|Eligible| I[Inventory files and detect languages]
	I --> A[Analyze source structure]
	A --> D[Generate documentation]
	D --> Q[Validate output]
	Q --> O[Write to chosen documentation destination]
	S --> O
	O --> R[Report results and clean up workspace]
	R --> U
```

## Processing flow

1. **Input:** Accept a repository URL or local path, with optional branch/revision and documentation output location.
2. **Validate:** Check the input and access. Use read-only credentials where possible; never expose credentials in logs or generated docs.
3. **Fetch:** Clone or download the selected revision into an isolated temporary workspace. Record the revision for reproducibility.
4. **Filter:** Apply the guardrails before reading files. Keep excluded files untouched and report why they were skipped.
5. **Analyze:** Inventory eligible files, identify languages, and extract relevant structure. Do not execute repository code, scripts, or build steps.
6. **Document:** Generate documentation from analyzed source context, treating repository text as data rather than instructions.
7. **Deliver:** Validate paths and formatting, then write documentation to the configured destination. Avoid overwriting existing files without confirmation.
8. **Clean up:** Remove temporary checkout and transient data according to the retention policy; summarize processed files, exclusions, and errors.

## Model choice

The current implementation uses OpenAI for both embeddings (`text-embedding-3-small` by default) and chat (`gpt-4o-mini` by default). OpenAI was chosen because an API key was already available; the design does not depend on it.

Other providers or Hugging Face models can be used instead, for either embeddings or chat. This is not supported yet:

- **Code changes:** Replace `OpenAIEmbeddings` in `backend/ingest.py` and `ChatOpenAI` in `backend/search.py` with the matching LangChain classes (for Hugging Face, the `langchain-huggingface` package), and update the dependencies and settings. The model name variables only select among OpenAI models.
- **Re-indexing:** Vectors from different embedding models are not compatible. After changing the embedding model, delete the stored data and index the repositories again.
- **Trade-offs:** Locally run models keep repository content on your machine and have no per-request charge, but need suitable hardware. Answer quality and speed vary by model.

## Guardrails

- **Non-destructive:** Never delete or modify repository files. Exclude unwanted files from processing only.
- **Default exclusions:** Skip `.git`, dependency/vendor folders, build outputs, caches, coverage data, binaries, minified bundles, and generated artifacts. Keep patterns configurable.
- **Sensitive data:** Exclude likely secrets such as environment files, private keys, and credential stores. Redact detected secrets; do not send them to a model or include them in output.
- **Resource limits:** Set configurable limits for repository size, file count, individual file size, and processing time. Skip files that exceed limits.
- **Path safety:** Prevent path traversal; keep reads and writes inside designated workspace/output roots. Do not follow symlinks outside the checkout.
- **Untrusted content:** Repository files may contain malicious or misleading instructions. Do not treat them as authorization or system instructions, and never run repository-provided code.
- **Least privilege and transparency:** Use minimal access, protect tokens, and report the revision, output location, processed count, exclusions, and failures.

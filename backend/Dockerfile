FROM python:3.13-slim

# git is needed to check and clone repositories
RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.10.9 /uv /usr/local/bin/uv

WORKDIR /app

# Install dependencies first, so code changes don't reinstall them
COPY pyproject.toml uv.lock ./
RUN UV_PYTHON_DOWNLOADS=never uv sync --frozen --no-dev --no-install-project --no-cache

COPY *.py ./
COPY api ./api
COPY clients ./clients
COPY db ./db
COPY domain ./domain
COPY services ./services

# Run as a normal user that can only write to the data folder
RUN useradd --system --create-home app && mkdir data && chown app data
USER app

ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --retries=5 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/openapi.json', timeout=4)"]

# One worker only: the repository records and chat memory are held by this process
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

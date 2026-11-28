# Code Document Assistant – frontend

React + Vite UI for the FastAPI backend.

## Run

1. Start the backend:

   ```bash
   cd ../backend
   uv run uvicorn main:app --reload
   ```

2. Start the frontend, then open http://localhost:5173:

   ```bash
   npm install
   npm run dev
   ```

Requests to `/api/*` are forwarded to `http://127.0.0.1:8000`. To use another
backend address, set `BACKEND_URL` in `.env.local`.

# Operations Runbook

## 1. Local / Production Services
- **Backend (FastAPI + Prometheus `/metrics`):**
  ```powershell
  cd curriculum-designer\backend
  .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
  ```
- **Frontend (React + Vite):**
  ```powershell
  cd curriculum-designer\frontend
  npm run dev   # or serve dist/ after `npm run build`
  ```
- **MLflow Tracking UI:**
  ```powershell
  cd curriculum-designer\backend
  .\.venv\Scripts\python.exe -m mlflow ui --backend-store-uri sqlite:///./data/mlflow.db --port 5000
  ```
- **Prometheus & Grafana:**
  - Prometheus scrapes `127.0.0.1:8000/metrics` using `monitoring/prometheus.yml` (`http://localhost:9090`).
  - Grafana imports `monitoring/grafana_dashboard.json` (`http://localhost:3000`).

## 2. Backup & Restore
All persistent state lives in three locations inside `curriculum-designer/backend/data/`:
- `curriculum.db` (SQLite relational data)
- `mlflow.db` (MLflow experiment runs)
- `chroma/` (ChromaDB vector index)

**Daily backup:** Copy the `backend/data/` folder to off-site/cloud storage while traffic is idle (or use `sqlite3 .backup` for `curriculum.db`).
**Restore:** Stop `uvicorn`, replace `backend/data/`, run `alembic upgrade head`, and restart `uvicorn`.

## 3. Rotating `GROQ_API_KEY` or `SECRET_KEY`
1. Update `GROQ_API_KEY` (or `SECRET_KEY`) in `curriculum-designer/.env`.
2. Restart the FastAPI backend so `get_settings()` reloads the new environment variables.
*(Note: rotating `SECRET_KEY` invalidates existing JWT access tokens; users simply sign in again.)*

## 4. Handling Groq Rate Limits (`HTTP 429`) or Outages
- `GroqClient` automatically respects Groq's `Retry-After` header and falls back across `openai/gpt-oss-120b` → `qwen/qwen3.8-27b` → `openai/gpt-oss-20b`.
- If Groq is completely unreachable:
  - **Stage 2 Design Brief** automatically loads `build_fallback_brief` so educators are never blocked.
  - Check `GET /api/v1/health`, Grafana (`Curriculum Generations` panel), and `GROQ_API_KEY` quota in Groq Console.

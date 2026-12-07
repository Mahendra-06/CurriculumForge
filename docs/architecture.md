# Architecture & API Reference

## System Overview

1. **Browser (React + Vite + Tailwind CSS)** communicates exclusively with the FastAPI backend over `/api/v1/*` REST endpoints and Server-Sent Events (SSE).
2. **FastAPI Backend** owns authentication (Argon2id + JWT access/refresh tokens), SQLite3 persistence, Groq Cloud API calls, RAG ingestion/retrieval, and PDF/DOCX export.
3. **Staged Generation Pipeline:**
   - `overview_outcomes` -> `units` (grounded with RAG chunks) -> `schedule` -> `assessments_projects` -> `skills_resources` -> `validate_repair`.
   - Every stage validates structured JSON against Pydantic models and runs programmatic consistency checks (week count, total hours, outcome-to-unit and outcome-to-assessment coverage).

## Key API Endpoints (`/api/v1`)

| Method & Path | Description |
| --- | --- |
| `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout` | Account & JWT session management |
| `GET /auth/me` | Current authenticated user |
| `POST /courses/brief/draft` | Draft AI DesignBrief from Stage 1 + optional syllabus |
| `POST /courses/brief/refine` | Refine unlocked brief fields or regenerate a card/field |
| `GET, PUT /courses/{id}/brief` | Fetch or save versioned DesignBrief |
| `GET, POST /courses` | List/search/filter courses; create course |
| `GET, PATCH, DELETE /courses/{id}` | Read, update, delete owned course |
| `POST /courses/{id}/duplicate` | Duplicate course and latest version |
| `POST /courses/{id}/generate` | Start async generation run |
| `GET /runs/{id}/events` | SSE stream of pipeline stages |
| `GET /courses/{id}/versions`, `/versions/{n}` | Version history |
| `PUT /courses/{id}/versions` | Save inline edits as new version |
| `POST /courses/{id}/regenerate` | Regenerate a specific section/unit |
| `POST /courses/{id}/versions/{n}/restore` | Restore an older version |
| `GET /courses/{id}/export?format=pdf\|docx` | Export curriculum |
| `POST, DELETE /courses/{id}/share` | Create or revoke share link |
| `GET /public/share/{token}` | Public read-only shared curriculum |
| `GET, POST /library/documents`, `GET /library/search` | Reference library management & semantic search |
| `GET /health` | Liveness and database check |

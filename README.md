# CurriculumForge — Automated Curriculum Design System

![FastAPI](https://img.shields.io/badge/Backend-FastAPI%20%7C%20Python%203.12-009688?style=flat-square)
![React](https://img.shields.io/badge/Frontend-React%2018%20%7C%20Vite%20%7C%20Tailwind-2563eb?style=flat-square)
![Groq](https://img.shields.io/badge/LLM-Groq%20Cloud%20(gpt--oss)-881337?style=flat-square)
![ChromaDB](https://img.shields.io/badge/RAG-ChromaDB%20%2B%20MiniLM--L6--v2-1e3a8a?style=flat-square)
![Observability](https://img.shields.io/badge/Observability-MLflow%20%7C%20Prometheus%20%7C%20Grafana-f59e0b?style=flat-square)

**CurriculumForge** is a full-stack, AI-powered curriculum engineering, assessment generation, and classroom learning platform. Educators enter course requirements (or upload an existing syllabus) to generate complete, outcome-aligned, versioned curricula grounded in Hybrid RAG—then build university-grade Question Banks, run accreditation gap analyses, and share courses, files, and an AI Study Assistant with students inside dedicated Classrooms.

[![Live Demo](https://img.shields.io/badge/LIVE%20DEMO-CURRICULUMFORGE-557153?style=for-the-badge)](https://curriculumforge.vercel.app)
[![API Docs](https://img.shields.io/badge/API%20DOCS-SWAGGER-1e3a8a?style=for-the-badge)](https://curriculumforge-api.onrender.com/api/v1/docs)

---

## Table of Contents

- [Problem Statement & Solution](#problem-statement--solution)
- [Architecture & System Diagrams](#architecture--system-diagrams)
  - [System Design](#system-design)
  - [Database Architecture](#database-architecture)
  - [AI Architecture](#ai-architecture)
  - [Model & RAG Workflow](#model--rag-workflow)
- [Key Features](#key-features)
- [ML & AI Pipelines](#ml--ai-pipelines)
- [Security & Privacy](#security--privacy)
- [API Reference](#api-reference)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Local Setup](#local-setup)
- [Experiment Tracking & Monitoring](#experiment-tracking--monitoring)
- [Running Tests & Linting](#running-tests--linting)
- [Cloud Deployment (Render + Vercel)](#cloud-deployment-render--vercel)

---

## Problem Statement & Solution

### Problem Statement
Designing outcome-aligned, accreditation-ready university and technical curricula is slow, fragmented, and manual:
- Educators spend weeks structuring units, weekly schedules, Bloom's Taxonomy mappings, assessments, and question banks from scratch or static syllabi.
- Generic AI chat tools produce unstructured, unverified text that lacks syllabus grounding, version control, consistency checks, and exportable academic formatting.
- Students lack an organized space to access shared course materials, handouts, and syllabus-grounded study explanations tailored to their specific classroom.

### Our Solution
**CurriculumForge** solves this with an end-to-end **Hybrid RAG + Multi-Stage AI Curriculum Platform**:
- **Guided 3-Stage Brief & Provenance**: Extracts context from uploaded syllabi (`PDF`, `DOCX`, `TXT`, URLs) and reference libraries, tracks field provenance (`You`, `From syllabus`, `AI suggested`), and supports field locking and prompt refinement.
- **6-Stage Validated Generation**: Generates structured JSON curricula (`Overview & Outcomes` → `Units` → `Weekly Schedule` → `Assessments & Projects` → `Skills & Resources` → `Consistency Check & Auto-Repair`) with live SSE progress, version history, and PDF/DOCX export.
- **Assessment & Gap Tooling**: Produces Bloom-tagged university Question Banks (Part A `2M` & Part B `10M`) with persistent storage and runs accreditation/industry Gap Analyses (`ABET`, `NBA`, `NAAC`).
- **Classroom & AI Study Assistant**: Connects educators and students via invite links (`/classroom/join/:inviteToken`), shared courses/files/question banks, and a per-classroom Groq + RAG AI Study Assistant.

---

## Architecture & System Diagrams

### System Design
![CurriculumForge System Design](docs/images/curriculumforge-system-design.png)

### Database Architecture
CurriculumForge uses SQLAlchemy 2.0 ORM backed by **SQLite3 (WAL mode + `NullPool`)** for local/single-node deployments or **PostgreSQL** for cloud persistence, alongside **ChromaDB** for vector embeddings:

![Database Architecture](docs/images/database-architecture.png)

- **Auth & Users**: `users`, `refresh_tokens` (Argon2 hashes, JWT rotation, Google OAuth).
- **Curriculum & Versioning**: `courses`, `course_briefs`, `curriculum_versions`, `generation_runs`, `share_links`, `feedback`.
- **RAG Knowledge Library**: `reference_documents`, `reference_chunks` (paired with ChromaDB persistent vector collections).
- **Classrooms & Question Banks**: `classrooms`, `classroom_students`, `classroom_courses`, `classroom_files`, `classroom_question_banks`, `saved_question_banks`.

### AI Architecture
The AI layer combines **Hybrid RAG**, **Groq Cloud LLMs**, **Deterministic Validators**, and **Observability**:

![AI Architecture](docs/images/ai-architecture.png)

- **Models**: `openai/gpt-oss-20b` (`GROQ_FAST_MODEL`) for low-latency briefs, question banks, gap analysis, and assistants; `openai/gpt-oss-120b` (`GROQ_STRONG_MODEL`) for deep curriculum synthesis.
- **Embeddings**: `sentence-transformers/all-MiniLM-L6-v2` stored in ChromaDB (`./data/chroma`).
- **Reliability**: `asyncio.Semaphore(2)` concurrency guard, JSON repair/extraction, `429` `retry-after` backoff, and deterministic fallback generators.

### Model & RAG Workflow
![CurriculumForge Model Workflow](docs/images/curriculumforge-model-workflow.png)

### Component & Data Flow Diagrams

| System Architecture Diagram | Data Flow Diagram |
| :---: | :---: |
| ![System Design Diagram](docs/images/system-design-diagram.svg) | ![Data Flow Diagram](docs/images/data-flow-diagram.svg) |

---

## Key Features

### Educator Studio
- **Authentication & Role Separation**: Email/password sign-up and sign-in (Argon2 hashing + JWT access/refresh tokens) plus Google OAuth Sign-In (`POST /api/v1/auth/google`), with dedicated **Educator** and **Student** flows.
- **3-Stage AI Design Brief**:
  1. **Stage 1 (Quick Brief)**: Enter course title, level, duration, weekly hours, target unit count (`num_units`), accreditation standard (`accreditation_standard`), preset (`university`, `bootcamp`, `corporate`), and optional syllabus upload (`PDF`, `DOCX`, `TXT`, or URL).
  2. **Stage 2 (Interactive Brief)**: Inspect 7 structured cards with provenance badges (`You`, `From syllabus`, `AI suggested`), field locking, per-field/per-card AI regeneration, clarifying questions, and prompt-based refinement with diff preview.
  3. **Stage 3 (Generate)**: Confirm the brief and stream live 6-stage curriculum generation via Server-Sent Events (SSE).
- **Curriculum Viewer, Editor & Versioning**:
  - Interactive tabs for **Overview**, **Units**, **Weekly Schedule**, **Outcomes**, **Assessments**, **Projects**, and **Skills & Resources**.
  - Inline editing, section-level AI regeneration, full version history with restore/rollback, public read-only share links (`/share/:token`), and **PDF / DOCX** export.
- **Knowledge Library (RAG)**:
  - Upload reference PDFs, DOCX, or TXT files—automatically extracted, chunked, and embedded into **ChromaDB** (`all-MiniLM-L6-v2`) with optional external web grounding.
- **University Question Bank & Quiz Generator**:
  - Generates university-exam-grade **Part A (2M)** and **Part B (10M)** questions tagged with **Bloom's Taxonomy (`L1`–`L6`)** and **Course Outcomes (`CO`)**.
  - Persistent storage (`SavedQuestionBank`) with **Open**, **Regenerate**, **Delete**, answer-key toggle, and **PDF / Markdown** export.
- **Industry & Accreditation Gap Analyzer**:
  - Audits a generated curriculum against ABET, NBA, NAAC, or industry benchmarks (with optional uploaded reference syllabus) to compute a coverage score, missing topics, skill gaps, and Bloom distribution imbalances.
- **Floating AI Teaching Assistant**:
  - Available on both **mobile** and **desktop/laptop** for educators to ask general academic, pedagogical, and technical questions (`POST /api/v1/tools/assistant/ask`).

### Classroom & Student Portal
- **Educator Classroom Manager (`/classroom`)**:
  - Create and delete classrooms, copy or regenerate invite links (`/classroom/join/:inviteToken`), share generated courses, upload classroom handouts/files, share stored Question Banks, and track enrolled students.
- **Explicit Join & Student Auth (`/classroom/join/:inviteToken`)**:
  - Clicking an invite link presents the classroom preview card and an explicit **Join Classroom** flow with Student Sign In / Create Account.
- **Student Classroom Portal (`/student`)**:
  - Switch between joined classrooms, view shared courses, download shared handouts and Question Banks (**PDF / MD**), and ask the **Per-Classroom Groq + RAG AI Study Assistant** (`POST /api/v1/public/classroom/{invite_token}/ask`), which returns a structured definition, worked sample example, key takeaways, and cited classroom sources.
- **Responsive Mobile & Desktop UI**:
  - Adaptive navigation with a desktop header, mobile hamburger drawer, fixed mobile bottom navigation bar, and dark/light theme toggle.

---

## ML & AI Pipelines

![ML & AI Pipelines Overview](docs/images/ml-pipelines-overview.png)

1. **Hybrid RAG Brief & Curriculum Pipeline**: Combines vector similarity retrieval from ChromaDB (`all-MiniLM-L6-v2`) and optional web search grounding to draft briefs, then executes a 6-stage generation pipeline (`overview_outcomes` → `units` → `schedule` → `assessments_projects` → `skills_resources` → `validate_repair`) with automatic consistency validation and repair.
2. **Question Bank Pipeline**: Runs per-unit sequential Groq JSON generation with output normalization, caching, unit-level fallback, and persistent database storage.
3. **Per-Classroom Student RAG Assistant**: Retrieves relevant excerpts from classroom-uploaded files and shared course syllabi to synthesize student-friendly definitions, worked examples, and source citations.

---

## Security & Privacy

- **Password & Token Security**: Passwords are hashed using **Argon2** (`argon2-cffi`); sessions use short-lived **JWT access tokens** (`HS256`) paired with **refresh token rotation** stored in `refresh_tokens`.
- **Google OAuth2**: Supports Google Identity Services sign-in (`POST /api/v1/auth/google`) verified server-side against `GOOGLE_CLIENT_ID`.
- **Role & Ownership Isolation**: Educators can only access, edit, regenerate, or delete their own courses, reference documents, classrooms, and saved question banks (`get_owned_course`, `owner_id` checks).
- **Classroom Invite Gating**: Students access classroom resources strictly via unique classroom `invite_token` links and student-scoped JWT authentication (`ClassroomStudent`).
- **CORS & Rate Limiting**: Strict `CORS_ORIGINS` allowlist on the backend, plus per-user daily limits (`DAILY_GENERATIONS_PER_USER`, `DAILY_REGENERATIONS_PER_USER`) and `asyncio.Semaphore(2)` Groq concurrency throttling.
- **Data Privacy**: Uploaded syllabi, handouts, and vector embeddings stay within your configured database and ChromaDB directory; only prompt context needed for generation is sent to Groq.

---

## API Reference

Interactive Swagger UI is available at `GET /api/v1/docs` (OpenAPI JSON at `/api/v1/openapi.json`).

| Domain | Endpoints |
| :--- | :--- |
| **Auth** | `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `POST /api/v1/auth/google`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me` |
| **Courses & Briefs** | `GET /api/v1/courses`, `POST /api/v1/courses`, `GET/PATCH/DELETE /api/v1/courses/{course_id}`, `POST /api/v1/courses/{course_id}/duplicate`, `POST /api/v1/courses/brief/draft`, `PUT /api/v1/courses/{course_id}/brief`, `POST /api/v1/courses/{course_id}/brief/refine` |
| **Generation & Versions** | `POST /api/v1/courses/{course_id}/generate`, `GET /api/v1/runs/{run_id}/events` (SSE), `POST /api/v1/runs/{run_id}/cancel`, `GET/PUT /api/v1/courses/{course_id}/versions`, `POST /api/v1/courses/{course_id}/versions/{v}/restore`, `POST /api/v1/courses/{course_id}/regenerate` |
| **Knowledge Library (RAG)** | `GET /api/v1/library`, `POST /api/v1/library/upload`, `POST /api/v1/library/search`, `POST /api/v1/library/web-search`, `DELETE /api/v1/library/{doc_id}` |
| **Studio AI Tools** | `POST /api/v1/tools/question-bank`, `GET /api/v1/tools/question-banks`, `POST /api/v1/tools/question-banks/{qb_id}/regenerate`, `DELETE /api/v1/tools/question-banks/{qb_id}`, `POST /api/v1/tools/question-bank/export`, `POST /api/v1/tools/gap-analyzer`, `POST /api/v1/tools/assistant/ask` |
| **Classrooms (Educator)** | `GET/POST /api/v1/classrooms`, `DELETE /api/v1/classrooms/{id}`, `POST /api/v1/classrooms/{id}/invite/regenerate`, `POST/DELETE /api/v1/classrooms/{id}/courses`, `POST/DELETE /api/v1/classrooms/{id}/files`, `POST/DELETE /api/v1/classrooms/{id}/question-banks` |
| **Student & Public Classroom** | `GET /api/v1/public/classroom/{invite_token}`, `POST /api/v1/public/classroom/{invite_token}/register`, `POST /api/v1/public/classroom/{invite_token}/login`, `POST /api/v1/public/classroom/{invite_token}/ask`, `GET /api/v1/student/classrooms`, `POST /api/v1/student/join` |
| **Export, Share & Health** | `GET /api/v1/courses/{course_id}/export` (`pdf`/`docx`), `POST/DELETE /api/v1/courses/{course_id}/share`, `GET /api/v1/share/{token}`, `GET /api/v1/health`, `GET /metrics` |

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18 (JavaScript), Vite, Tailwind CSS, React Router v6, TanStack Query, Lucide Icons |
| **Backend** | Python 3.12+, FastAPI, Uvicorn, SQLAlchemy 2.0, Alembic, Pydantic v2 |
| **Database** | SQLite3 (WAL mode + `NullPool`) or PostgreSQL |
| **AI & RAG** | Groq Cloud API (`openai/gpt-oss-20b`, `openai/gpt-oss-120b`), ChromaDB, `sentence-transformers/all-MiniLM-L6-v2` |
| **Document I/O** | `pypdf`, `python-docx`, `fpdf2` |
| **Auth & Security** | PyJWT, `argon2-cffi`, Google Identity OAuth2 |
| **Observability** | Prometheus (`prometheus-fastapi-instrumentator`), Grafana, MLflow |
| **Testing & CI** | Pytest, Ruff, Vitest, React Testing Library, GitHub Actions |

---

## Project Structure

```text
curriculum-designer/
├── .github/workflows/ci.yml      # GitHub Actions CI (ruff, pytest, vitest, vite build)
├── backend/
│   ├── app/
│   │   ├── api/                  # auth, briefs, courses, generation, versions, library,
│   │   │                         # classroom, export_share, studio_tools, health
│   │   ├── core/                 # config, database, security, logging, errors
│   │   ├── models/               # SQLAlchemy ORM models (User, Course, Classroom, SavedQuestionBank...)
│   │   ├── prompts/              # Staged LLM prompt templates
│   │   ├── schemas/              # Pydantic request/response schemas
│   │   └── services/             # groq_client, generation_service, brief_service,
│   │                             # curriculum_validator, retrieval_service, vector_store,
│   │                             # classroom_service, export_service, mlflow_tracker, metrics
│   ├── migrations/               # Alembic migrations
│   ├── tests/                    # Pytest integration & unit test suite
│   ├── requirements.txt
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── api/                  # Fetch client with automatic JWT refresh
│   │   ├── components/           # Layout (desktop + mobile nav), EducatorMobileAssistant, ToastContext
│   │   └── features/             # auth, courses, generation, editor, library, tools, classroom
│   ├── vercel.json               # SPA rewrite rules for Vercel
│   └── package.json
├── monitoring/
│   ├── prometheus.yml            # Scrape config for FastAPI /metrics
│   └── grafana_dashboard.json    # Pre-built Grafana dashboard
└── docs/
    └── images/                   # System architecture, model workflow, and DFD diagrams
```

---

## Local Setup

### 1. Environment Variables
Copy `.env.example` to `.env` in `curriculum-designer/` and configure:
```env
SECRET_KEY=your-long-random-secret-key
GROQ_API_KEY=your-groq-api-key
GROQ_FAST_MODEL=openai/gpt-oss-20b
GROQ_STRONG_MODEL=openai/gpt-oss-120b
DATABASE_URL=sqlite:///./data/curriculum.db
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```
*(Optional: set `GOOGLE_CLIENT_ID` in `.env` and `VITE_GOOGLE_CLIENT_ID` in `frontend/.env` for Google Sign-In.)*

### 2. Backend
```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
API Swagger docs: `http://127.0.0.1:8000/api/v1/docs`

### 3. Frontend
```powershell
cd frontend
npm install
npm run dev
```
App URL: `http://localhost:5173`

---

## Experiment Tracking & Monitoring

- **Prometheus Metrics**: Exposed at `http://127.0.0.1:8000/metrics` (`curriculum_generations_total`, `curriculum_generation_latency_seconds`, `curriculum_brief_drafts_total`, `curriculum_llm_tokens_total`, and HTTP metrics).
  ```powershell
  .\prometheus.exe --config.file="monitoring\prometheus.yml"
  ```
- **Grafana Dashboard**: Add `http://localhost:9090` as the default Prometheus data source and import `monitoring/grafana_dashboard.json`.
- **MLflow UI**:
  ```powershell
  cd backend
  .\.venv\Scripts\python.exe -m mlflow ui --backend-store-uri sqlite:///./data/mlflow.db --port 5000
  ```

---

## Running Tests & Linting

- **Backend**:
  ```powershell
  cd backend
  .\.venv\Scripts\ruff.exe check .
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- **Frontend**:
  ```powershell
  cd frontend
  npm run test
  npm run build
  ```

---

## Cloud Deployment (Render + Vercel)

1. **Backend (Render Web Service)**:
   - Root Directory: `backend` | Build: `pip install -r requirements.txt` | Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Set `APP_ENV=production`, `SECRET_KEY`, `GROQ_API_KEY`, `GROQ_FAST_MODEL`, `GROQ_STRONG_MODEL`, `DATABASE_URL` (attach a Persistent Disk or use managed PostgreSQL for persistence), `CORS_ORIGINS`, and `PUBLIC_APP_URL`.
2. **Frontend (Vercel)**:
   - Root Directory: `frontend` | Build: `npm run build` | Output: `dist`
   - Set `VITE_API_BASE_URL=https://<your-render-domain>/api/v1` (as **Config**).
   - `frontend/vercel.json` handles SPA routing for all client-side routes.

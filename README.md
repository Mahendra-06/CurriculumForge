# CurriculumForge

**AI-powered curriculum design and learning intelligence platform**

CurriculumForge helps educators turn a course idea, existing syllabus, or structured design brief into a complete, editable curriculum. It combines staged AI generation, retrieval-grounded reference material, version control, course sharing, classroom workflows, and PDF/DOCX export in one web application.

---

## What the Platform Does

- **Create a design brief** from a course title, description, preset, or uploaded syllabus.
- **Review and refine AI suggestions** field by field, card by card, or with a natural-language prompt.
- **Generate complete curriculums** through a staged, validated pipeline with live progress updates.
- **Ground curriculum content** in uploaded documents and external web search results.
- **Edit and restore versions** as the course evolves over time.
- **Export courses** as PDF or DOCX documents.
- **Share read-only curriculums** through public links.
- **Manage classrooms** with invitation links and student-facing course views.
- **Support course planning** with gap analysis and generated question banks.
- **Track generation quality** through validation, metrics, and optional MLflow experiment logging.

---

## Key Features

### 1. Three-Stage Course Creation

1. **Quick Brief** - Enter the course title and optional description, audience preset, or source syllabus.
2. **AI Design Brief** - Review seven editable groups:
   - Identity
   - Credits and hours
   - Learners
   - Outcomes
   - Units
   - Evaluation
   - Resources

   Each field retains provenance, confidence, rationale, edit state, and lock state.
3. **Review and Generate** - Confirm the design brief and run the staged curriculum pipeline.

### 2. Grounded AI Generation

The backend uses Groq-hosted models to generate curriculum sections in stages:

- Course overview and learning outcomes
- Units grounded with retrieved reference chunks
- Course schedule and weekly plan
- Assessments and projects
- Skills and resources
- Automated JSON validation and repair

Programmatic checks verify week counts, total hours, outcome-to-unit coverage, outcome-to-assessment coverage, and internal consistency.

### 3. Retrieval-Augmented Reference Library

Educators can add PDF, TXT, and other supported reference documents to the library. CurriculumForge extracts text, creates vector embeddings with a Hugging Face sentence-transformer model, stores embeddings in ChromaDB, and retrieves relevant chunks during generation.

Hybrid retrieval can also use external search grounding when it is enabled with a Serper API key.

### 4. Versioned Course Editor

Courses keep version history as they are edited or regenerated. Users can:

- Save inline edits as a new version
- Review previous versions
- Regenerate a selected section or unit
- Restore an earlier version
- Duplicate a course and its latest version

### 5. Export and Public Sharing

Generated curriculums can be exported as:

- PDF
- DOCX

Educators can create a share token and publish a read-only view of the current course.

### 6. Classroom and Student Tools

CurriculumForge includes:

- Classroom creation and joining
- Multi-owner classroom support
- Student course portal
- Question-bank generation
- Gap analysis tools

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| Frontend | React 18, Vite, JavaScript, JSX, Tailwind CSS 4 |
| State and Data | React Query, React Hook Form, Zod, React Router |
| Backend | Python, FastAPI, Pydantic, Uvicorn |
| Database | SQLite3 with SQLAlchemy 2 and Alembic |
| Authentication | Argon2id password hashing, JWT access/refresh tokens |
| AI | Groq API |
| Retrieval | ChromaDB, Hugging Face `all-MiniLM-L6-v2` embeddings |
| Document Processing | PyPDF, python-docx, FPDF |
| Monitoring | Prometheus, Grafana, MLflow |
| Testing | Pytest, Vitest, Testing Library |

---

## High-Level Architecture

```text
React + Vite Frontend
        |
        | REST / Server-Sent Events
        v
FastAPI Backend (/api/v1)
        |
        +--> SQLite + SQLAlchemy + Alembic
        |
        +--> Groq staged generation
        |
        +--> ChromaDB vector retrieval
        |
        +--> PDF / DOCX export
        |
        +--> Prometheus metrics + MLflow tracking
```

The browser communicates with the backend exclusively through versioned `/api/v1` REST endpoints and Server-Sent Events. The backend owns authentication, database persistence, AI calls, document retrieval, sharing, exports, classroom operations, and observability.

For the endpoint reference and pipeline details, see [Architecture & API Reference](docs/architecture.md).

---

## Project Structure

```text
CurriculumForge/
├── frontend/
│   ├── src/
│   │   ├── api/                  # API client and JWT refresh handling
│   │   ├── components/           # Shared layout and UI primitives
│   │   ├── features/
│   │   │   ├── auth/             # Login, registration, and auth context
│   │   │   ├── classroom/        # Classroom and student workflows
│   │   │   ├── courses/          # Dashboard, brief, and curriculum views
│   │   │   ├── editor/           # Version history
│   │   │   ├── generation/       # Live generation progress
│   │   │   ├── library/          # Reference document library
│   │   │   └── tools/            # Gap analyzer and question bank
│   │   ├── App.jsx               # Route definitions
│   │   └── main.jsx
│   ├── package.json
│   └── vite.config.js
├── backend/
│   ├── app/
│   │   ├── api/                  # FastAPI route handlers
│   │   ├── core/                 # Config, database, security, logging
│   │   ├── models/               # SQLAlchemy entities
│   │   ├── prompts/              # Versioned generation prompt templates
│   │   ├── schemas/              # Pydantic request and response models
│   │   └── services/             # AI, RAG, export, metrics, and validation
│   ├── migrations/               # Alembic migrations
│   ├── tests/                    # Backend test suite
│   └── requirements.txt
├── docs/
│   ├── architecture.md
│   └── DECISIONS.md
├── monitoring/
│   ├── prometheus.yml
│   └── grafana_dashboard.json
└── .github/workflows/ci.yml
```

---

## Main API Areas

| Area | Routes |
| --- | --- |
| Authentication | Register, login, refresh, logout, and current user |
| Design Briefs | Draft, refine, retrieve, and save course briefs |
| Courses | Create, list, search, read, update, duplicate, and delete |
| Generation | Start generation and stream pipeline events |
| Versions | History, inline saves, regeneration, and restoration |
| Library | Upload documents and perform semantic search |
| Export and Sharing | PDF/DOCX export and public share links |
| Classroom | Classroom management and student joining |
| Studio Tools | Gap analysis and question-bank operations |
| Observability | Health and Prometheus metrics |

Interactive API documentation is available at:

- Swagger UI: `http://127.0.0.1:8000/api/v1/docs`
- ReDoc: `http://127.0.0.1:8000/api/v1/redoc`

---

## Local Setup

### Prerequisites

- Python 3.12+
- Node.js 22+
- npm
- A Groq API key

### 1. Configure the Environment

Copy the root environment template:

```powershell
Copy-Item .env.example .env
```

Set at least:

```dotenv
SECRET_KEY=replace-with-a-long-random-secret
GROQ_API_KEY=your-groq-api-key
```

Optional integrations include Google OAuth, Serper web grounding, and custom MLflow settings.

### 2. Start the Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --port 8000
```

The API runs at `http://127.0.0.1:8000`.

### 3. Start the Frontend

```powershell
cd frontend
npm install
npm run dev
```

The frontend runs at `http://localhost:5173`.

The default frontend environment file proxies API calls through `/api/v1`.

---

## Environment Variables

| Variable | Purpose |
| --- | --- |
| `APP_ENV` | Application environment |
| `APP_NAME` | API display name |
| `SECRET_KEY` | JWT signing secret |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access-token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh-token lifetime |
| `DATABASE_URL` | SQLAlchemy SQLite database URL |
| `GROQ_API_KEY` | Groq API authentication |
| `GROQ_FAST_MODEL` | Model used for faster generation stages |
| `GROQ_STRONG_MODEL` | Model used for stronger generation stages |
| `CHROMA_PERSIST_DIR` | ChromaDB storage location |
| `EMBEDDING_MODEL_NAME` | Sentence-transformer model |
| `CORS_ORIGINS` | Allowed frontend origins |
| `DAILY_GENERATIONS_PER_USER` | Generation rate limit |
| `DAILY_REGENERATIONS_PER_USER` | Regeneration rate limit |
| `MLFLOW_ENABLED` | Enables MLflow tracking |
| `MLFLOW_TRACKING_URI` | MLflow tracking database or server |
| `EXTERNAL_SEARCH_ENABLED` | Enables web grounding |
| `SERPER_API_KEY` | Serper search credential |
| `GOOGLE_CLIENT_ID` | Optional Google Sign-In client ID |
| `VITE_API_BASE_URL` | Frontend API base URL |

---

## Running Tests

### Backend

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m ruff check .
```

### Frontend

```powershell
cd frontend
npm run test
npm run build
```

---

## Monitoring

The backend exposes Prometheus-compatible metrics. MLflow tracking can be started locally with:

```powershell
cd backend
.\.venv\Scripts\python.exe -m mlflow ui `
  --backend-store-uri sqlite:///./data/mlflow.db `
  --port 5000
```

Prometheus configuration is available in `monitoring/prometheus.yml`, and a sample Grafana dashboard is included in `monitoring/grafana_dashboard.json`.

---

## CI Pipeline

GitHub Actions validates every push and pull request to `main` by:

- Linting the Python backend with Ruff
- Running the Pytest backend suite
- Installing the React dependencies
- Running Vitest
- Building the Vite frontend

---

## Design Principles

- Keep AI output structured and validate it before persistence.
- Preserve educator edits and provenance instead of overwriting fields.
- Fall back deterministically when optional AI generation or external retrieval is unavailable.
- Separate REST operations, AI generation, document retrieval, export, and data models.
- Stream generation progress so long-running requests remain observable.
- Keep public sharing read-only and course ownership explicit.

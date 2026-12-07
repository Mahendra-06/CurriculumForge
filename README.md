# Automated Curriculum Design System (CurriculumForge)

An AI-powered web application where educators enter course requirements and receive a complete, editable, exportable curriculum grounded in retrieved reference material and stored for reuse.

## Technology Stack

- **Frontend:** React.js (JavaScript), Vite, Tailwind CSS, React Router, TanStack Query
- **Backend:** Python, FastAPI, SQLAlchemy, Alembic
- **Database:** SQLite3 (WAL mode)
- **AI Integration:** Groq Cloud API (staged JSON generation + validation & repair)
- **Vector Store & Embeddings:** ChromaDB + Hugging Face sentence-embedding models (`all-MiniLM-L6-v2`)
- **Export:** PDF (`fpdf2`) and DOCX (`python-docx`)

## Project Structure

```text
curriculum-designer/
├── frontend/                 # React + Vite + Tailwind CSS app
│   └── src/
│       ├── api/              # Fetch client with automatic JWT refresh
│       ├── components/       # Shared layout and toast notifications
│       └── features/         # auth, courses, generation, editor, library
├── backend/                  # FastAPI + SQLAlchemy + Alembic
│   ├── app/
│   │   ├── api/              # Route handlers (/api/v1/*)
│   │   ├── core/             # Config, DB, security, logging, errors
│   │   ├── models/           # SQLAlchemy ORM tables
│   │   ├── prompts/          # Versioned staged prompt templates
│   │   ├── schemas/          # Pydantic request/response/curriculum schemas
│   │   └── services/         # Groq client, generation, RAG, export
│   ├── migrations/           # Alembic migrations
│   └── tests/                # Pytest suite and sample course fixtures
├── docs/                     # Architecture and API notes
└── .github/workflows/ci.yml  # CI pipeline
```

- **3-Stage AI Design Brief Flow:**
  1. **Stage 1 (Quick Brief):** Enter a course title (plus optional description, preset, or syllabus PDF/DOCX/TXT/URL).
  2. **Stage 2 (AI Design Brief):** Review 7 grouped editable cards with provenance badges (`You`, `From syllabus`, `AI suggested`), field locking, per-field/per-card regeneration, clarifying questions, and a "Refine with a prompt" diff view.
  3. **Stage 3 (Review & Generate):** Confirm the brief and launch the staged SSE curriculum generation pipeline.

## Local Setup

### 1. Environment Variables

Copy `.env.example` to `.env` in `curriculum-designer/` and set your `GROQ_API_KEY` and `SECRET_KEY`.

### 2. Backend

```powershell
cd curriculum-designer\backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

API docs are available at `http://127.0.0.1:8000/api/v1/docs`.

### 3. Frontend

```powershell
cd curriculum-designer\frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

### 4. Experiment Tracking (MLflow) & Monitoring (Prometheus + Grafana)

- **MLflow UI:**
  ```powershell
  cd curriculum-designer\backend
  .\.venv\Scripts\python.exe -m mlflow ui --backend-store-uri sqlite:///./data/mlflow.db --port 5000
  ```
- **Prometheus:** Point Prometheus to [monitoring/prometheus.yml](file:///d:/PROJECTS/Generative_ai/curriculum-designer/monitoring/prometheus.yml) to scrape `http://127.0.0.1:8000/metrics`.
- **Grafana:** Import [monitoring/grafana_dashboard.json](file:///d:/PROJECTS/Generative_ai/curriculum-designer/monitoring/grafana_dashboard.json) with Prometheus as the data source.

## Running Tests

- **Backend:**
  ```powershell
  cd curriculum-designer\backend
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- **Frontend:**
  ```powershell
  cd curriculum-designer\frontend
  npm run test
  npm run build
  ```

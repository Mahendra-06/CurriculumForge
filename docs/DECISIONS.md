# Architecture & Design Decisions

## 1. Per-Field Provenance in `DesignBrief`
- **Decision:** Model each leaf requirement inside the 7 cards (`identity`, `credits_hours`, `learners`, `outcomes_section`, `units`, `evaluation`, `resources`) as `BriefField[T]` with `{value, source, confidence, rationale, locked}`.
- **Rationale:** Enables per-field provenance badges ("You", "From syllabus", "AI suggested"), tooltips, inline editing, locking, and targeted per-field regeneration without overwriting educator edits.

## 2. Dual JSON + Multipart Support on `POST /courses/brief/draft`
- **Decision:** Accept both `application/json` (quick brief without file) and `multipart/form-data` (quick brief + syllabus file upload) on the same endpoint.
- **Rationale:** Keeps the API surface minimal while supporting browser file uploads and automated API clients cleanly.

## 3. Deterministic Preset Fallback
- **Decision:** Provide `build_fallback_brief` with preset-specific defaults (`university` 30/70, `corporate` 60/40, `bootcamp` 80/20, `school` 40/60) whenever Groq fails after repair retries.
- **Rationale:** Ensures educators are never blocked by upstream LLM rate limits or outages.

## 4. React.js (JavaScript) Frontend & No Docker
- **Decision:** Implement the frontend in React.js (JavaScript + JSX) with Tailwind CSS and Vite, and omit Dockerfiles/Compose.
- **Rationale:** Matches the user's explicit technology constraints.

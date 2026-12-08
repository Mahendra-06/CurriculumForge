# Educator Pilot Review Rubric

Use this rubric with **3–5 educators** to evaluate generated curricula before production launch.

## Evaluation Criteria (Score 1 to 5; Target Average ≥ 4.0)

| Criterion | 1 (Poor) | 3 (Acceptable) | 5 (Excellent) |
| --- | --- | --- | --- |
| **1. Relevance** | Off-topic or generic | Covers requested subject & level | Tailored to target learners, industry focus, and objectives |
| **2. Depth & Rigor** | Superficial bullet points | Adequate coverage for duration | Appropriate academic/technical depth for the requested hours |
| **3. Unit Sequencing** | Disordered or repetitive | Logical flow with minor gaps | Clear basics-to-advanced progression; weekly schedule matches units |
| **4. Practicality & Alignment** | Unclear outcomes/assessments | Outcomes mostly assessed | Every CO maps to units & assessments; realistic mini-projects & rubrics |

## Pilot Workflow
1. Ask each educator to generate **2–3 courses** (at least 1 from a minimal Quick Brief and 1 from an uploaded syllabus).
2. Have them submit their **1–5 star rating and notes** in the **Educator Pilot Review** box at the bottom of the Curriculum Viewer (`POST /api/v1/feedback`).
3. Query aggregated pilot scores from SQLite:

```powershell
cd curriculum-designer\backend
.\.venv\Scripts\python.exe -c "import sqlite3; c = sqlite3.connect('data/curriculum.db'); print('Avg rating & count:', c.execute('SELECT ROUND(AVG(rating), 2), COUNT(*) FROM feedback').fetchone()); print('Comments:', c.execute('SELECT rating, comment FROM feedback ORDER BY created_at DESC').fetchall())"
```

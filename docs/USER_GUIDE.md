# CurriculumForge — Educator User Guide

Welcome to **CurriculumForge**, an AI-powered curriculum design assistant built for university faculty, corporate trainers, and bootcamp instructors.

## 1. Sign Up & Dashboard
1. Open the web app (`http://localhost:5173/`).
2. Click **Get Started Free** → **Create account** with your name, email, and password (8+ characters).
3. Your **Dashboard** lists all your private courses with search, level/status filters, **Duplicate**, **Archive**, and **Delete** actions.

## 2. Create a Course (3-Stage AI Design Brief)

### Stage 1: Quick Brief (~30 seconds)
- Choose an optional **Preset** (*University course*, *Corporate training*, *Skills bootcamp*, or *School*).
- Enter a **Course title** (the only required field) and optionally describe the course in your own words.
- Adjust **Level**, **Duration (weeks)**, and **Hours per week** if needed.
- Optionally upload an existing syllabus (`.pdf`, `.docx`, `.txt`, `.md`), paste syllabus text, or provide a syllabus URL.
- Click **Let AI draft the design brief**.
  - *Privacy Notice:* Course text and uploaded syllabus snippets are sent to Groq Cloud API for AI processing. Do not include confidential student records.

### Stage 2: Review & Refine the AI Design Brief
The AI proposes a 7-card structured brief:
- **Provenance Badges:** Every field shows **You** (green), **From syllabus** (blue), or **AI suggested** (amber) — hover over any badge to see the rationale and confidence score.
- **Edit & Lock:** Click the pencil icon to edit any field inline, or click the lock icon to protect a field so AI refinements never overwrite it.
- **Regenerate & Refine:** Regenerate a single field, regenerate an entire card, or use the top **Refine Brief** prompt box (e.g., *"make it suitable for a 30-hour crash course"*) to update all unlocked fields and inspect the diff.
- **Clarifying Questions:** If your brief has ambiguities, answer the quick chips at the top or click **Skip, use your best guess**.

### Stage 3: Review & Generate
Review the compact summary (with **Edit** shortcuts back to Stage 2) and click **Generate Curriculum**. Watch the live stage-by-stage progress stream until your curriculum opens.

## 3. View, Edit, Export & Share
- **Tabs:** Browse **Overview**, **Units**, **Weekly Schedule** (mapped unit-by-unit), **Outcomes**, **Assessments**, **Projects**, and **Skills & Resources**.
- **Section Editing & Version History:** Edit fields inline or regenerate any single unit with instructions; every save creates a new version under **History**, where you can compare and restore older versions.
- **Export:** Click **PDF** or **DOCX** to download a formatted academic syllabus table document.
- **Share:** Click **Share** to generate and copy a read-only public link (revocable anytime).
- **Educator Pilot Rating:** Rate any curriculum (1–5 stars + notes) at the bottom of the viewer.

## 4. Reference Library (Hybrid RAG)
Open **Library** in the top bar to upload open-licensed syllabi/textbooks (`.pdf`, `.docx`, `.txt`, `.md`) and search across **Local ChromaDB** and **Live Web** sources.

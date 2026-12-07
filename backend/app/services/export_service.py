import io

from docx import Document
from fpdf import FPDF

from app.schemas.curriculum import CurriculumContent


def _latin1_safe(text: str) -> str:
    """Normalize common Unicode punctuation to Latin-1-safe ASCII for core PDF fonts."""
    replacements = {
        "\u2014": "--",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u00b7": "|",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", "replace").decode("latin-1")


def render_curriculum_docx(curriculum: CurriculumContent) -> bytes:
    """Render a CurriculumContent object into a formatted DOCX document."""
    doc = Document()
    ov = curriculum.overview
    doc.add_heading(ov.title, level=0)
    doc.add_paragraph(
        f"Duration: {ov.duration_weeks} weeks | {ov.hours_per_week} hrs/week | "
        f"Total: {ov.total_hours} hrs | Delivery: {ov.delivery_mode}"
    )
    doc.add_paragraph(f"Target Audience: {ov.target_audience}")

    doc.add_heading("Course Overview", level=1)
    doc.add_paragraph(ov.description)
    if ov.prerequisites:
        doc.add_heading("Prerequisites", level=2)
        for pre in ov.prerequisites:
            doc.add_paragraph(pre, style="List Bullet")

    doc.add_heading("Learning Outcomes", level=1)
    for lo in curriculum.outcomes:
        doc.add_paragraph(f"{lo.id} [{lo.bloom_level}]: {lo.statement}", style="List Bullet")

    doc.add_heading("Units & Topics", level=1)
    for unit in curriculum.units:
        doc.add_heading(f"{unit.id}: {unit.title} ({unit.hours} hrs)", level=2)
        doc.add_paragraph(unit.summary)
        for topic in unit.topics:
            sub = f" ({', '.join(topic.subtopics)})" if topic.subtopics else ""
            doc.add_paragraph(f"{topic.title}{sub}", style="List Bullet")

    doc.add_heading("Weekly Schedule", level=1)
    for week in curriculum.schedule:
        due = f" [Assessment due: {week.assessment_due}]" if week.assessment_due else ""
        doc.add_paragraph(
            f"Week {week.week}: {week.title}{due} — Topics: {', '.join(week.topics)}",
            style="List Bullet",
        )

    doc.add_heading("Assessments", level=1)
    for a in curriculum.assessments:
        doc.add_paragraph(
            f"{a.id}: {a.title} ({a.type}, {a.weight}%) — {a.description}",
            style="List Bullet",
        )

    if curriculum.exercises_and_projects:
        doc.add_heading("Exercises & Mini-Projects", level=1)
        for ep in curriculum.exercises_and_projects:
            doc.add_paragraph(
                f"{ep.id} [{ep.kind}]: {ep.title} ({ep.estimated_hours}h) — {ep.description}",
                style="List Bullet",
            )

    if curriculum.skills:
        doc.add_heading("Industry Skills", level=1)
        for skill in curriculum.skills:
            doc.add_paragraph(f"{skill.name}: {skill.why_it_matters}", style="List Bullet")

    if curriculum.resources:
        doc.add_heading("Recommended Resources", level=1)
        for res in curriculum.resources:
            src = res.library_source_id or "Model suggestion"
            doc.add_paragraph(f"{res.title} ({res.type}) [{src}]", style="List Bullet")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def render_curriculum_pdf(curriculum: CurriculumContent) -> bytes:
    """Render a CurriculumContent object into a clean multi-page PDF."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    ov = curriculum.overview

    def heading(text: str, size: int = 13) -> None:
        pdf.ln(3)
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "B", size)
        pdf.multi_cell(pdf.epw, 7, _latin1_safe(text))
        pdf.ln(1)

    def body(text: str) -> None:
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "", 10)
        pdf.multi_cell(pdf.epw, 5.5, _latin1_safe(text))

    heading(ov.title, size=16)
    body(
        f"Duration: {ov.duration_weeks} weeks | {ov.hours_per_week} hrs/week | "
        f"Total: {ov.total_hours} hrs | Delivery: {ov.delivery_mode}"
    )
    body(f"Target Audience: {ov.target_audience}")

    heading("Course Overview")
    body(ov.description)

    heading("Learning Outcomes")
    for lo in curriculum.outcomes:
        body(f"* {lo.id} [{lo.bloom_level}]: {lo.statement}")

    heading("Units & Topics")
    for unit in curriculum.units:
        heading(f"{unit.id}: {unit.title} ({unit.hours} hrs)", size=11)
        body(unit.summary)
        for topic in unit.topics:
            sub = f" ({', '.join(topic.subtopics)})" if topic.subtopics else ""
            body(f"  - {topic.title}{sub}")

    heading("Weekly Schedule")
    for week in curriculum.schedule:
        due = f" [Due: {week.assessment_due}]" if week.assessment_due else ""
        body(f"* Week {week.week}: {week.title}{due} -- {', '.join(week.topics)}")

    heading("Assessments")
    for a in curriculum.assessments:
        body(f"* {a.id}: {a.title} ({a.type}, {a.weight}%) -- {a.description}")

    if curriculum.exercises_and_projects:
        heading("Exercises & Mini-Projects")
        for ep in curriculum.exercises_and_projects:
            body(f"* {ep.id} [{ep.kind}]: {ep.title} ({ep.estimated_hours}h) -- {ep.description}")

    if curriculum.skills:
        heading("Industry Skills")
        for skill in curriculum.skills:
            body(f"* {skill.name}: {skill.why_it_matters}")

    if curriculum.resources:
        heading("Recommended Resources")
        for res in curriculum.resources:
            body(f"* {res.title} ({res.type})")

    raw = pdf.output()
    return bytes(raw)

import io
from typing import Any

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from fpdf import FPDF
from fpdf.fonts import FontFace

from app.schemas.curriculum import CurriculumContent

_BLOOM_TO_LEVEL = {
    "remember": "L1",
    "understand": "L2",
    "apply": "L3",
    "analyze": "L4",
    "evaluate": "L5",
    "create": "L6",
}

_ROMAN_NUMERALS = [
    "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
    "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX",
]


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


def _extract_meta(curriculum: CurriculumContent, brief_json: dict[str, Any] | None) -> dict[str, str]:
    ov = curriculum.overview
    identity = (brief_json or {}).get("identity") or {}
    credits_hours = (brief_json or {}).get("credits_hours") or {}
    learners = (brief_json or {}).get("learners") or {}
    evaluation = (brief_json or {}).get("evaluation") or {}
    outcomes_sec = (brief_json or {}).get("outcomes_section") or {}
    standards_val = (outcomes_sec.get("standards_alignment") or {}).get("value") or []
    standards_str = ", ".join(str(s) for s in standards_val) if isinstance(standards_val, list) else str(standards_val or "")

    year_sem = str((identity.get("year_semester") or {}).get("value") or "N/A")
    year_val = "N/A"
    sem_val = "N/A"
    if "sem" in year_sem.lower() or "/" in year_sem:
        parts = year_sem.replace("Year", "").replace("Sem", "").replace("/", " ").split()
        if len(parts) >= 2:
            year_val, sem_val = parts[0], parts[1]
        elif parts:
            year_val = parts[0]
    elif year_sem != "N/A":
        year_val = year_sem

    prereqs = (learners.get("prerequisites") or {}).get("value") or ov.prerequisites or ["None"]
    if isinstance(prereqs, list):
        prereqs_str = ", ".join(str(p) for p in prereqs) or "None"
    else:
        prereqs_str = str(prereqs)

    return {
        "title": ov.title.upper(),
        "course_code": str((identity.get("course_code") or {}).get("value") or "CRS-101"),
        "year": year_val,
        "semester": sem_val,
        "category": str((identity.get("category") or {}).get("value") or "Core / Elective"),
        "branch": str((identity.get("programme") or {}).get("value") or ov.target_audience[:40]),
        "course_type": str((identity.get("delivery_mode") or {}).get("value") or ov.delivery_mode),
        "credits": str((credits_hours.get("credits") or {}).get("value") or ov.hours_per_week),
        "ltp": str((credits_hours.get("ltp") or {}).get("value") or f"{ov.hours_per_week}-0-0"),
        "prerequisites": prereqs_str,
        "internal": str((evaluation.get("internal_weight") or {}).get("value") or "30"),
        "external": str((evaluation.get("external_weight") or {}).get("value") or "70"),
        "standards": standards_str or "Bloom's Taxonomy",
    }


def _split_resources(
    curriculum: CurriculumContent,
    brief_json: dict[str, Any] | None,
) -> tuple[list[str], list[str], list[str]]:
    textbooks: list[str] = []
    references: list[str] = []
    e_resources: list[str] = []

    brief_res = ((brief_json or {}).get("resources") or {}).get("value") or []
    for item in brief_res:
        label = item.get("title", "")
        if item.get("author_or_url"):
            label = f"{label} ({item['author_or_url']})"
        kind = item.get("kind", "reference")
        if kind == "textbook":
            textbooks.append(label)
        elif kind == "e_resource":
            e_resources.append(label)
        else:
            references.append(label)

    for res in curriculum.resources:
        entry = res.title + (f" ({res.link})" if res.link else "")
        if res.type == "book":
            if entry not in textbooks:
                textbooks.append(entry)
        elif res.type in {"video", "documentation"} and res.link:
            if entry not in e_resources:
                e_resources.append(entry)
        else:
            if entry not in references:
                references.append(entry)

    if not textbooks:
        textbooks.append("Refer to primary course textbooks listed in syllabus.")
    if not references:
        references.append("Standard reference texts and peer-reviewed guides.")
    if not e_resources:
        e_resources.append("Course digital portal and open educational resources.")

    return textbooks, references, e_resources


def _shade_docx_cell(cell: Any, hex_fill: str) -> None:
    """Apply background shading to a python-docx table cell."""
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def _style_docx_header_row(row: Any, headers: list[str], hex_fill: str = "005691") -> None:
    """Style a python-docx table header row with navy fill and bold white text."""
    for c_i, text in enumerate(headers):
        cell = row.cells[c_i]
        _shade_docx_cell(cell, hex_fill)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(text)
        r.bold = True
        r.font.size = Pt(9.5)
        r.font.color.rgb = RGBColor(255, 255, 255)


class _CurriculumPDF(FPDF):
    """FPDF subclass with consistent syllabus footer."""

    def __init__(self, footer_label: str) -> None:
        super().__init__()
        self._footer_label = _latin1_safe(footer_label)

    def footer(self) -> None:
        self.set_y(-11)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(110, 118, 129)
        self.cell(self.epw * 0.75, 5, self._footer_label, align="L")
        self.cell(self.epw * 0.25, 5, f"Page {self.page_no()}/{{nb}}", align="R")
        self.set_text_color(0, 0, 0)


def render_curriculum_docx(
    curriculum: CurriculumContent,
    brief_json: dict[str, Any] | None = None,
) -> bytes:
    """Render a CurriculumContent object into a structured DOCX matching the reference syllabus."""
    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(0.6)
        section.bottom_margin = Inches(0.6)
        section.left_margin = Inches(0.6)
        section.right_margin = Inches(0.6)

    meta = _extract_meta(curriculum, brief_json)
    ov = curriculum.overview

    # 1. Centered Title
    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = title_p.add_run(meta["title"])
    title_run.bold = True
    title_run.font.size = Pt(14)
    title_run.font.color.rgb = RGBColor(0x00, 0x56, 0x91)

    # 2. Metadata Grid Table (6 cols x 4 rows)
    meta_table = doc.add_table(rows=4, cols=6)
    meta_table.style = "Table Grid"
    meta_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    grid_rows = [
        ["Course Code", meta["course_code"], "Year", meta["year"], "Semester", meta["semester"]],
        ["Course Category", meta["category"], "Branch", meta["branch"], "Course Type", meta["course_type"]],
        ["Credits", meta["credits"], "L - T - P", meta["ltp"], "Prerequisites", meta["prerequisites"]],
        ["Continuous Evaluation:", meta["internal"], "Semester End Evaluation:", meta["external"], "Total Marks:", "100"],
    ]
    for r_idx, row_vals in enumerate(grid_rows):
        for c_idx, val in enumerate(row_vals):
            cell = meta_table.cell(r_idx, c_idx)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(val)
            run.font.size = Pt(9.5)
            if c_idx % 2 == 0 or (r_idx == 0 and c_idx == 1):
                run.bold = True

    doc.add_paragraph()

    # 3. Course Outcomes Table
    co_table = doc.add_table(rows=2 + len(curriculum.outcomes), cols=3)
    co_table.style = "Table Grid"
    h_cell = co_table.cell(0, 0).merge(co_table.cell(0, 2))
    h_p = h_cell.paragraphs[0]
    h_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    h_run = h_p.add_run("Course Outcomes")
    h_run.bold = True
    h_run.font.size = Pt(10.5)

    sub_cell = co_table.cell(1, 0).merge(co_table.cell(1, 2))
    sub_p = sub_cell.paragraphs[0]
    sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub_p.add_run("Upon successful completion of the course, the student will be able to:").font.size = Pt(9.5)

    for idx, lo in enumerate(curriculum.outcomes, start=2):
        c0 = co_table.cell(idx, 0).paragraphs[0]
        c0.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r0 = c0.add_run(lo.id)
        r0.bold = True
        r0.font.size = Pt(9.5)

        c1 = co_table.cell(idx, 1).paragraphs[0]
        c1.add_run(lo.statement).font.size = Pt(9.5)

        c2 = co_table.cell(idx, 2).paragraphs[0]
        c2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        c2.add_run(_BLOOM_TO_LEVEL.get(lo.bloom_level, "L3")).font.size = Pt(9.5)

    doc.add_paragraph()

    # 4. Syllabus Table
    syl_table = doc.add_table(rows=2 + len(curriculum.units), cols=3)
    syl_table.style = "Table Grid"
    s_head = syl_table.cell(0, 0).merge(syl_table.cell(0, 2))
    sp = s_head.paragraphs[0]
    sp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sr = sp.add_run("Syllabus")
    sr.bold = True
    sr.font.size = Pt(12)

    for c_i, label in enumerate(["Unit No.", "CONTENTS", "Mapped CO"]):
        p = syl_table.cell(1, c_i).paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(label)
        r.bold = True
        r.font.size = Pt(10)

    for idx, unit in enumerate(curriculum.units):
        row_i = idx + 2
        roman = _ROMAN_NUMERALS[idx] if idx < len(_ROMAN_NUMERALS) else str(idx + 1)

        u_cell = syl_table.cell(row_i, 0).paragraphs[0]
        u_cell.alignment = WD_ALIGN_PARAGRAPH.CENTER
        ur = u_cell.add_run(roman)
        ur.bold = True
        ur.font.size = Pt(9.5)

        body_p = syl_table.cell(row_i, 1).paragraphs[0]
        tr = body_p.add_run(f"{unit.title}: ")
        tr.bold = True
        tr.font.size = Pt(9.5)
        topics_text = "; ".join(
            f"{t.title} ({', '.join(t.subtopics)})" if t.subtopics else t.title
            for t in unit.topics
        )
        content_text = f"{unit.summary} {topics_text}".strip()
        body_p.add_run(content_text).font.size = Pt(9.5)

        co_p = syl_table.cell(row_i, 2).paragraphs[0]
        co_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cr = co_p.add_run(", ".join(unit.outcome_ids))
        cr.bold = True
        cr.font.size = Pt(9.5)

    doc.add_paragraph()

    # 5. Learning Resources Table
    textbooks, references, e_resources = _split_resources(curriculum, brief_json)
    res_table = doc.add_table(rows=7, cols=1)
    res_table.style = "Table Grid"
    rt_head = res_table.cell(0, 0).paragraphs[0]
    rt_head.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rtr = rt_head.add_run("Learning Resources")
    rtr.bold = True
    rtr.font.size = Pt(10.5)

    sections_res = [
        ("Text Books", textbooks),
        ("Reference Books", references),
        ("E-Resources & other digital material", e_resources),
    ]
    row_cursor = 1
    for sec_title, items in sections_res:
        hp = res_table.cell(row_cursor, 0).paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        hr = hp.add_run(sec_title)
        hr.bold = True
        hr.font.size = Pt(9.5)
        row_cursor += 1

        bp = res_table.cell(row_cursor, 0).paragraphs[0]
        for i, item in enumerate(items, start=1):
            bp.add_run(f"{i}. {item}" + ("\n" if i < len(items) else "")).font.size = Pt(9.5)
        row_cursor += 1

    # 6. Additional Curriculum Content (Overview, Schedule, Assessments, Projects, Skills)
    footer_p = doc.sections[0].footer.paragraphs[0]
    footer_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    fr = footer_p.add_run(f"{meta['course_code']} · {ov.title}")
    fr.font.size = Pt(8.5)
    fr.font.color.rgb = RGBColor(110, 118, 129)

    h1 = doc.add_heading("Course Overview & Delivery", level=1)
    for r in h1.runs:
        r.font.color.rgb = RGBColor(0, 86, 145)
    doc.add_paragraph(
        f"{ov.description}\nTarget Audience: {ov.target_audience} | "
        f"Delivery: {ov.delivery_mode} | "
        f"Duration: {ov.duration_weeks} weeks ({ov.hours_per_week} hrs/week, Total {ov.total_hours} hrs)\n"
        f"Accreditation & Standards Alignment: {meta['standards']}"
    )

    h2 = doc.add_heading("Weekly Learning Schedule", level=1)
    for r in h2.runs:
        r.font.color.rgb = RGBColor(0, 86, 145)
    sched_table = doc.add_table(rows=1 + len(curriculum.schedule), cols=4)
    sched_table.style = "Table Grid"
    sched_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _style_docx_header_row(sched_table.rows[0], ["Week", "Topic & Focus", "Activities", "Assessment Due"])
    for idx, wk in enumerate(curriculum.schedule, start=1):
        if idx % 2 == 0:
            for c_i in range(4):
                _shade_docx_cell(sched_table.cell(idx, c_i), "F8FAFC")
        sched_table.cell(idx, 0).paragraphs[0].add_run(f"Week {wk.week}").font.size = Pt(9)
        sched_table.cell(idx, 1).paragraphs[0].add_run(
            f"{wk.title}: {', '.join(wk.topics)}"
        ).font.size = Pt(9)
        sched_table.cell(idx, 2).paragraphs[0].add_run(", ".join(wk.activities)).font.size = Pt(9)
        sched_table.cell(idx, 3).paragraphs[0].add_run(wk.assessment_due or "-").font.size = Pt(9)

    h3 = doc.add_heading("Assessments & Evaluation", level=1)
    for r in h3.runs:
        r.font.color.rgb = RGBColor(0, 86, 145)
    assess_table = doc.add_table(rows=1 + len(curriculum.assessments), cols=4)
    assess_table.style = "Table Grid"
    assess_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _style_docx_header_row(assess_table.rows[0], ["ID", "Assessment", "Weight", "Description, Rubric & COs"])
    for idx, a in enumerate(curriculum.assessments, start=1):
        if idx % 2 == 0:
            for c_i in range(4):
                _shade_docx_cell(assess_table.cell(idx, c_i), "F8FAFC")
        assess_table.cell(idx, 0).paragraphs[0].add_run(a.id).font.size = Pt(9)
        assess_table.cell(idx, 1).paragraphs[0].add_run(f"{a.title} ({a.type})").font.size = Pt(9)
        assess_table.cell(idx, 2).paragraphs[0].add_run(f"{a.weight}%").font.size = Pt(9)
        rubric_str = f" | Rubric: {'; '.join(a.rubric_criteria)}" if a.rubric_criteria else ""
        assess_table.cell(idx, 3).paragraphs[0].add_run(
            f"{a.description}{rubric_str} [COs: {', '.join(a.outcome_ids)}]"
        ).font.size = Pt(9)

    if curriculum.exercises_and_projects:
        h4 = doc.add_heading("Exercises & Mini-Projects", level=1)
        for r in h4.runs:
            r.font.color.rgb = RGBColor(0, 86, 145)
        ep_table = doc.add_table(rows=1 + len(curriculum.exercises_and_projects), cols=4)
        ep_table.style = "Table Grid"
        ep_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        _style_docx_header_row(ep_table.rows[0], ["ID", "Title & Type", "Hours", "Description & Deliverables"])
        for idx, ep in enumerate(curriculum.exercises_and_projects, start=1):
            if idx % 2 == 0:
                for c_i in range(4):
                    _shade_docx_cell(ep_table.cell(idx, c_i), "F8FAFC")
            ep_table.cell(idx, 0).paragraphs[0].add_run(ep.id).font.size = Pt(9)
            ep_table.cell(idx, 1).paragraphs[0].add_run(f"{ep.title} [{ep.kind}]").font.size = Pt(9)
            ep_table.cell(idx, 2).paragraphs[0].add_run(f"{ep.estimated_hours}h").font.size = Pt(9)
            deliv = f" | Deliverables: {', '.join(ep.deliverables)}" if ep.deliverables else ""
            ep_table.cell(idx, 3).paragraphs[0].add_run(f"{ep.description}{deliv}").font.size = Pt(9)

    if curriculum.skills:
        h5 = doc.add_heading("Industry Skills", level=1)
        for r in h5.runs:
            r.font.color.rgb = RGBColor(0, 86, 145)
        sk_table = doc.add_table(rows=1 + len(curriculum.skills), cols=3)
        sk_table.style = "Table Grid"
        sk_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        _style_docx_header_row(sk_table.rows[0], ["Skill", "Industry Relevance", "Mapped Units"])
        for idx, skill in enumerate(curriculum.skills, start=1):
            if idx % 2 == 0:
                for c_i in range(3):
                    _shade_docx_cell(sk_table.cell(idx, c_i), "F8FAFC")
            sk_table.cell(idx, 0).paragraphs[0].add_run(skill.name).font.size = Pt(9)
            sk_table.cell(idx, 1).paragraphs[0].add_run(skill.why_it_matters).font.size = Pt(9)
            sk_table.cell(idx, 2).paragraphs[0].add_run(", ".join(skill.unit_ids) or "-").font.size = Pt(9)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def render_curriculum_pdf(
    curriculum: CurriculumContent,
    brief_json: dict[str, Any] | None = None,
) -> bytes:
    """Render a CurriculumContent object into a structured PDF matching the reference syllabus."""
    meta = _extract_meta(curriculum, brief_json)
    ov = curriculum.overview
    pdf = _CurriculumPDF(f"{meta['course_code']} | {ov.title}")
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # 1. Centered Blue Title (wrapped cleanly)
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(0, 86, 145)
    pdf.multi_cell(pdf.epw, 7, _latin1_safe(meta["title"]), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(2)

    # 2. Metadata Grid Table
    pdf.set_font("Helvetica", "", 9)
    with pdf.table(
        col_widths=(28, 35, 28, 30, 30, 39),
        text_align="CENTER",
        first_row_as_headings=False,
        line_height=5.5,
    ) as table:
        grid_rows = [
            ["Course Code", meta["course_code"], "Year", meta["year"], "Semester", meta["semester"]],
            ["Course Category", meta["category"], "Branch", meta["branch"], "Course Type", meta["course_type"]],
            ["Credits", meta["credits"], "L - T - P", meta["ltp"], "Prerequisites", meta["prerequisites"]],
            ["Continuous Evaluation:", meta["internal"], "Semester End Evaluation:", meta["external"], "Total Marks:", "100"],
        ]
        for row_vals in grid_rows:
            row = table.row()
            for val in row_vals:
                row.cell(_latin1_safe(val))

    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 9)
    pdf.multi_cell(pdf.epw, 5, _latin1_safe(f"Accreditation & Standards Alignment: {meta['standards']}"))
    pdf.set_font("Helvetica", "", 9)
    pdf.ln(3)

    # 3. Course Outcomes Table
    pdf.set_font("Helvetica", "", 9)
    with pdf.table(
        col_widths=(18, 152, 20),
        first_row_as_headings=False,
        line_height=5.5,
    ) as table:
        r0 = table.row()
        r0.cell(_latin1_safe("Course Outcomes"), colspan=3, align="CENTER")
        r1 = table.row()
        r1.cell(
            _latin1_safe("Upon successful completion of the course, the student will be able to:"),
            colspan=3,
            align="CENTER",
        )
        for lo in curriculum.outcomes:
            row = table.row()
            row.cell(_latin1_safe(lo.id), align="CENTER")
            row.cell(_latin1_safe(lo.statement))
            row.cell(_latin1_safe(_BLOOM_TO_LEVEL.get(lo.bloom_level, "L3")), align="CENTER")

    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 9)
    pdf.multi_cell(pdf.epw, 5, _latin1_safe(f"Accreditation & Standards Alignment: {meta['standards']}"))
    pdf.set_font("Helvetica", "", 9)
    pdf.ln(3)

    # 4. Syllabus Table
    with pdf.table(
        col_widths=(18, 146, 26),
        first_row_as_headings=False,
        line_height=5.5,
    ) as table:
        r0 = table.row()
        r0.cell(_latin1_safe("Syllabus"), colspan=3, align="CENTER")
        r1 = table.row()
        r1.cell(_latin1_safe("Unit No."), align="CENTER")
        r1.cell(_latin1_safe("CONTENTS"), align="CENTER")
        r1.cell(_latin1_safe("Mapped CO"), align="CENTER")

        for idx, unit in enumerate(curriculum.units):
            roman = _ROMAN_NUMERALS[idx] if idx < len(_ROMAN_NUMERALS) else str(idx + 1)
            topics_text = "; ".join(
                f"{t.title} ({', '.join(t.subtopics)})" if t.subtopics else t.title
                for t in unit.topics
            )
            body_text = f"{unit.title}: {unit.summary} {topics_text}".strip()
            row = table.row()
            row.cell(_latin1_safe(roman), align="CENTER")
            row.cell(_latin1_safe(body_text))
            row.cell(_latin1_safe(", ".join(unit.outcome_ids)), align="CENTER")

    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 9)
    pdf.multi_cell(pdf.epw, 5, _latin1_safe(f"Accreditation & Standards Alignment: {meta['standards']}"))
    pdf.set_font("Helvetica", "", 9)
    pdf.ln(3)

    # 5. Learning Resources Table
    textbooks, references, e_resources = _split_resources(curriculum, brief_json)
    with pdf.table(
        col_widths=(190,),
        first_row_as_headings=False,
        line_height=5.5,
    ) as table:
        table.row().cell(_latin1_safe("Learning Resources"), align="CENTER")
        for sec_title, items in [
            ("Text Books", textbooks),
            ("Reference Books", references),
            ("E-Resources & other digital material", e_resources),
        ]:
            table.row().cell(_latin1_safe(sec_title), align="CENTER")
            formatted = "\n".join(f"{i}. {item}" for i, item in enumerate(items, start=1))
            table.row().cell(_latin1_safe(formatted))

    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 9)
    pdf.multi_cell(pdf.epw, 5, _latin1_safe(f"Accreditation & Standards Alignment: {meta['standards']}"))
    pdf.set_font("Helvetica", "", 9)
    pdf.ln(3)

    # 6. Additional Generated Curriculum Contents
    def _section_heading(title: str) -> None:
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(0, 86, 145)
        pdf.multi_cell(pdf.epw, 6, _latin1_safe(title))
        pdf.set_text_color(0, 0, 0)
        pdf.set_font("Helvetica", "", 9)

    _section_heading("Course Overview & Delivery")
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(
        pdf.epw,
        5,
        _latin1_safe(
            f"{ov.description}\nTarget Audience: {ov.target_audience} | "
            f"Duration: {ov.duration_weeks} weeks ({ov.hours_per_week} hrs/wk, Total {ov.total_hours} hrs)"
        ),
    )
    pdf.ln(3)

    hdr_style = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=(0, 86, 145))

    _section_heading("Weekly Learning Schedule")
    with pdf.table(
        col_widths=(20, 85, 55, 30),
        first_row_as_headings=True,
        headings_style=hdr_style,
        line_height=5.0,
    ) as table:
        hdr = table.row()
        for h in ["Week", "Topic & Focus", "Activities", "Due"]:
            hdr.cell(_latin1_safe(h), align="CENTER")
        for wk in curriculum.schedule:
            row = table.row()
            row.cell(_latin1_safe(f"Week {wk.week}"), align="CENTER")
            row.cell(_latin1_safe(f"{wk.title}: {', '.join(wk.topics)}"))
            row.cell(_latin1_safe(", ".join(wk.activities)))
            row.cell(_latin1_safe(wk.assessment_due or "-"), align="CENTER")

    pdf.ln(4)

    _section_heading("Assessments")
    with pdf.table(
        col_widths=(18, 45, 25, 102),
        first_row_as_headings=True,
        headings_style=hdr_style,
        line_height=5.0,
    ) as table:
        hdr = table.row()
        for h in ["ID", "Assessment", "Weight", "Description, Rubric & Mapped COs"]:
            hdr.cell(_latin1_safe(h), align="CENTER")
        for a in curriculum.assessments:
            row = table.row()
            row.cell(_latin1_safe(a.id), align="CENTER")
            row.cell(_latin1_safe(a.title))
            row.cell(_latin1_safe(f"{a.weight}% ({a.type})"), align="CENTER")
            rubric_str = f" | Rubric: {'; '.join(a.rubric_criteria)}" if a.rubric_criteria else ""
            row.cell(_latin1_safe(f"{a.description}{rubric_str} [COs: {', '.join(a.outcome_ids)}]"))

    if curriculum.exercises_and_projects:
        pdf.ln(4)
        _section_heading("Exercises & Mini-Projects")
        with pdf.table(
            col_widths=(18, 48, 22, 102),
            first_row_as_headings=True,
            headings_style=hdr_style,
            line_height=5.0,
        ) as table:
            hdr = table.row()
            for h in ["ID", "Title & Type", "Hours", "Description & Deliverables"]:
                hdr.cell(_latin1_safe(h), align="CENTER")
            for ep in curriculum.exercises_and_projects:
                row = table.row()
                row.cell(_latin1_safe(ep.id), align="CENTER")
                row.cell(_latin1_safe(f"{ep.title} [{ep.kind}]"))
                row.cell(_latin1_safe(f"{ep.estimated_hours}h"), align="CENTER")
                deliv = f" | Deliverables: {', '.join(ep.deliverables)}" if ep.deliverables else ""
                row.cell(_latin1_safe(f"{ep.description}{deliv}"))

    if curriculum.skills:
        pdf.ln(4)
        _section_heading("Industry Skills")
        with pdf.table(
            col_widths=(48, 110, 32),
            first_row_as_headings=True,
            headings_style=hdr_style,
            line_height=5.0,
        ) as table:
            hdr = table.row()
            for h in ["Skill", "Industry Relevance", "Units"]:
                hdr.cell(_latin1_safe(h), align="CENTER")
            for skill in curriculum.skills:
                row = table.row()
                row.cell(_latin1_safe(skill.name))
                row.cell(_latin1_safe(skill.why_it_matters))
                row.cell(_latin1_safe(", ".join(skill.unit_ids) or "-"), align="CENTER")

    return bytes(pdf.output())

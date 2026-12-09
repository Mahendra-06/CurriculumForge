import asyncio
import json
import logging
from typing import Any, Literal

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, Form, Response, UploadFile
from fastapi.params import File
from fpdf import FPDF
from fpdf.fonts import FontFace
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.courses import get_owned_course
from app.api.generation import get_groq_client
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import get_current_user
from app.models import CourseBrief, CurriculumVersion, SavedQuestionBank, User
from app.models.entities import utcnow
from app.services.export_service import _latin1_safe
from app.services.groq_client import GroqClient
from app.services.chunking import extract_text_from_bytes

router = APIRouter(prefix="/tools", tags=["studio-tools"])


class QuestionBankRequest(BaseModel):
    course_id: str
    unit_id: str = "all"
    question_types: list[Literal["mcq", "short_answer", "scenario"]] = Field(
        default_factory=lambda: ["mcq", "short_answer", "scenario"]
    )
    count_per_unit: int = Field(default=3, ge=1, le=10)
    force_regenerate: bool = False


class QuestionItem(BaseModel):
    id: str
    unit_id: str
    unit_title: str
    part: Literal["A", "B"] = "A"
    marks: str = "2M"
    question_type: Literal["mcq", "short_answer", "scenario"]
    bloom_level: Literal["L1", "L2", "L3", "L4", "L5", "L6"]
    bloom_name: str
    outcome_id: str
    question: str
    options: list[str] = Field(default_factory=list)
    answer_key: str
    explanation: str = ""


class QuestionBankResponse(BaseModel):
    id: str | None = None
    course_id: str
    course_title: str
    unit_id: str = "all"
    unit_label: str = "All Units"
    question_types: list[str] = Field(default_factory=lambda: ["short_answer", "scenario"])
    count_per_unit: int = 6
    branch: str = "CSE"
    regulation: str = "R23"
    programme: str = "B.Tech"
    subject_code: str = "CRS-101"
    year_semester: str = "III - I"
    questions: list[QuestionItem]
    fallback_used: bool = False
    created_at: str | None = None
    updated_at: str | None = None


class QuestionBankExportRequest(BaseModel):
    course_title: str
    branch: str = "CSE"
    regulation: str = "R23"
    programme: str = "B.Tech"
    subject_code: str = "CRS-101"
    year_semester: str = "III - I"
    include_answers: bool = False
    questions: list[QuestionItem]
    format: Literal["md", "pdf"] = "pdf"


class GapAnalyzerResponse(BaseModel):
    course_id: str
    course_title: str
    standard: str
    coverage_score: int
    missing_topics: list[str]
    skill_gaps: list[str]
    bloom_imbalances: list[str]
    strengths: list[str]
    recommendations: list[str]
    fallback_used: bool = False


_BLOOM_NAMES = {
    "L1": "Remember",
    "L2": "Understand",
    "L3": "Apply",
    "L4": "Analyze",
    "L5": "Evaluate",
    "L6": "Create",
}


def _fallback_questions(
    units: list[dict[str, Any]],
    outcomes: list[dict[str, Any]],
    q_types: list[str],
    count_per_unit: int,
) -> list[QuestionItem]:
    items: list[QuestionItem] = []
    co_ids = [o.get("id", "CO1") for o in outcomes] or ["CO1"]
    q_idx = 1
    bloom_cycle = ["L1", "L2", "L3", "L4", "L5", "L6"]
    for u in units:
        u_id = u.get("id", "U1")
        u_title = u.get("title", "Unit")
        topics = [t.get("title", str(t)) if isinstance(t, dict) else str(t) for t in (u.get("topics") or [])]
        topic_label = topics[0] if topics else u_title
        u_cos = u.get("outcome_ids") or [co_ids[0]]
        for i in range(count_per_unit):
            q_type = q_types[i % len(q_types)]
            b_lvl = bloom_cycle[(q_idx - 1) % len(bloom_cycle)]
            co_id = u_cos[i % len(u_cos)]
            if q_type == "mcq":
                items.append(
                    QuestionItem(
                        id=f"Q{q_idx}",
                        unit_id=u_id,
                        unit_title=u_title,
                        part="A",
                        marks="2M",
                        question_type="mcq",
                        bloom_level=b_lvl,  # type: ignore[arg-type]
                        bloom_name=_BLOOM_NAMES[b_lvl],
                        outcome_id=co_id,
                        question=f"Which principle best characterizes {topic_label} in {u_title}?",
                        options=[
                            f"A) Applying structured {topic_label} practices",
                            "B) Ignoring modular design and testing",
                            "C) Hardcoding configuration without validation",
                            "D) Skipping monitoring and documentation",
                        ],
                        answer_key="A",
                        explanation=f"{topic_label} emphasizes structured, validated engineering practices.",
                    )
                )
            elif q_type == "short_answer":
                items.append(
                    QuestionItem(
                        id=f"Q{q_idx}",
                        unit_id=u_id,
                        unit_title=u_title,
                        part="A",
                        marks="2M",
                        question_type="short_answer",
                        bloom_level=b_lvl,  # type: ignore[arg-type]
                        bloom_name=_BLOOM_NAMES[b_lvl],
                        outcome_id=co_id,
                        question=f"Define {topic_label} and state its primary role in {u_title}.",
                        options=[],
                        answer_key=f"Key points: concise definition of {topic_label} and its core purpose.",
                        explanation="Rubric checks conceptual clarity.",
                    )
                )
            else:
                items.append(
                    QuestionItem(
                        id=f"Q{q_idx}",
                        unit_id=u_id,
                        unit_title=u_title,
                        part="B",
                        marks="10M",
                        question_type="scenario",
                        bloom_level=b_lvl if b_lvl in {"L3", "L4", "L5", "L6"} else "L3",  # type: ignore[arg-type]
                        bloom_name=_BLOOM_NAMES[b_lvl if b_lvl in {"L3", "L4", "L5", "L6"} else "L3"],
                        outcome_id=co_id,
                        question=f"Illustrate and apply {topic_label} to solve a real-world system scenario in {u_title}.",
                        options=[],
                        answer_key=f"Solution should detail architecture choices, worked steps, and validation for {topic_label}.",
                        explanation="Evaluates applied design and analytical reasoning (10M).",
                    )
                )
            q_idx += 1
    return items


_qb_cache: dict[tuple[str, int, str, tuple[str, ...], int], tuple[list[QuestionItem], bool]] = {}


def _serialize_saved_qb(saved: SavedQuestionBank) -> QuestionBankResponse:
    return QuestionBankResponse(
        id=saved.id,
        course_id=saved.course_id,
        course_title=saved.course_title,
        unit_id=saved.unit_id,
        unit_label=saved.unit_label,
        question_types=saved.question_types or ["short_answer", "scenario"],
        count_per_unit=saved.count_per_unit,
        branch=saved.branch,
        regulation=saved.regulation,
        programme=saved.programme,
        subject_code=saved.subject_code,
        year_semester=saved.year_semester,
        questions=[QuestionItem.model_validate(q) for q in (saved.questions_json or [])],
        fallback_used=saved.fallback_used,
        created_at=saved.created_at.isoformat() if saved.created_at else None,
        updated_at=saved.updated_at.isoformat() if saved.updated_at else None,
    )


async def _run_question_bank_generation(
    db: Session,
    course: Any,
    unit_id: str,
    question_types: list[str],
    count_per_unit: int,
    groq_client: GroqClient,
    force_regenerate: bool = False,
) -> tuple[list[QuestionItem], bool, str, str, str, str, str, str]:
    version = db.scalar(
        select(CurriculumVersion)
        .where(CurriculumVersion.course_id == course.id)
        .order_by(CurriculumVersion.version_no.desc())
    )
    if version is None:
        raise AppError("version_not_found", "Generate the course curriculum first", status_code=404)

    content = version.content_json
    all_units = content.get("units") or []
    selected_units = (
        all_units
        if unit_id == "all"
        else [u for u in all_units if u.get("id") == unit_id]
    )
    if not selected_units:
        raise AppError("unit_not_found", "Selected unit not found in curriculum", status_code=404)

    unit_label = (
        f"All Units ({len(all_units)})"
        if unit_id == "all"
        else f"{selected_units[0].get('id', unit_id)}: {selected_units[0].get('title', 'Unit')}"
    )

    outcomes = content.get("outcomes") or []
    latest_brief = db.scalar(
        select(CourseBrief).where(CourseBrief.course_id == course.id).order_by(CourseBrief.version.desc())
    )
    brief_json = latest_brief.brief_json if latest_brief else {}
    identity = (brief_json or {}).get("identity") or {}
    branch = str((identity.get("programme") or {}).get("value") or "CSE")
    subject_code = str((identity.get("course_code") or {}).get("value") or "CRS-101")
    year_semester = str((identity.get("year_semester") or {}).get("value") or "III - I")
    regulation = str((brief_json or {}).get("preset") or "university").upper()
    programme = "B.Tech" if "university" in regulation.lower() else regulation

    cache_key = (
        course.id,
        version.version_no,
        unit_id,
        tuple(sorted(question_types)),
        count_per_unit,
    )
    if not force_regenerate and cache_key in _qb_cache:
        cached_qs, cached_fb = _qb_cache[cache_key]
        return cached_qs, cached_fb, unit_label, branch, regulation, programme, subject_code, year_semester

    settings = get_settings()
    if not settings.groq_api_key:
        fb_qs = _fallback_questions(selected_units, outcomes, question_types, count_per_unit)
        return fb_qs, True, unit_label, branch, regulation, programme, subject_code, year_semester

    compact_outcomes = [
        {"id": o.get("id"), "bloom": o.get("bloom_level"), "statement": str(o.get("statement", ""))[:120]}
        for o in outcomes
    ]
    co_ids = [str(o.get("id", "CO1")) for o in outcomes] or ["CO1"]

    def _normalize_item(raw_q: dict[str, Any], unit: dict[str, Any], idx: int) -> QuestionItem:
        raw_part = str(raw_q.get("part") or "A").strip().upper()
        part: Literal["A", "B"] = "B" if "B" in raw_part else "A"
        raw_type = str(raw_q.get("question_type") or "").strip().lower()
        if "mcq" in raw_type:
            q_type: Literal["mcq", "short_answer", "scenario"] = "mcq"
        elif "short" in raw_type or (part == "A" and "scenario" not in raw_type):
            q_type = "short_answer"
        else:
            q_type = "scenario"
        raw_bloom = str(raw_q.get("bloom_level") or ("L2" if part == "A" else "L4")).strip().upper()
        bloom: Literal["L1", "L2", "L3", "L4", "L5", "L6"] = "L2"
        for lvl in ("L1", "L2", "L3", "L4", "L5", "L6"):
            if lvl in raw_bloom:
                bloom = lvl  # type: ignore[assignment]
                break
        opts = raw_q.get("options")
        if not isinstance(opts, list):
            opts = []
        opts = [str(o) for o in opts if o is not None]
        return QuestionItem(
            id=str(raw_q.get("id") or f"Q{idx}"),
            unit_id=str(raw_q.get("unit_id") or unit.get("id") or "U1"),
            unit_title=str(raw_q.get("unit_title") or unit.get("title") or "Unit"),
            part=part,
            marks=str(raw_q.get("marks") or ("10M" if part == "B" else "2M")),
            question_type=q_type,
            bloom_level=bloom,
            bloom_name=str(raw_q.get("bloom_name") or _BLOOM_NAMES[bloom]),
            outcome_id=str(raw_q.get("outcome_id") or co_ids[0]),
            question=str(raw_q.get("question") or "").strip() or f"Analyze {unit.get('title', 'this unit')} in detail.",
            options=opts if q_type == "mcq" else [],
            answer_key=str(raw_q.get("answer_key") or "See marking rubric.").strip(),
            explanation=str(raw_q.get("explanation") or "").strip(),
        )

    async def _generate_unit(unit: dict[str, Any]) -> list[QuestionItem]:
        compact_unit = {
            "id": unit.get("id"),
            "title": unit.get("title"),
            "topics": [
                t.get("title", str(t)) if isinstance(t, dict) else str(t)
                for t in (unit.get("topics") or [])[:10]
            ],
        }
        regen_note = (
            "\nIMPORTANT: Generate a FRESH, completely different set of questions and scenarios than standard introductory ones."
            if force_regenerate
            else ""
        )
        prompt = (
            f"Design a rigorous, university semester-exam / GATE-grade Question Bank for '{course.title}' ({course.level}).\n"
            f"Unit:\n{json.dumps(compact_unit, ensure_ascii=False)}\n"
            f"Course outcomes:\n{json.dumps(compact_outcomes, ensure_ascii=False)}\n"
            f"Requested question_types: {question_types}. Generate EXACTLY {count_per_unit} questions for this unit.\n"
            "STRICT QUALITY RULES:\n"
            "- NEVER write trivial 'Define X' or generic textbook filler. Ground every question in specific technical mechanisms, algorithms, code/pseudocode snippets, output tracing, edge cases, or architecture trade-offs from this unit's topics.\n"
            "- PART A ('part':'A', 'marks':'2M', L1-L2): crisp conceptual distinctions ('Differentiate X and Y with an example'), code-output/complexity tracing, or 'Why does X fail when...?' questions.\n"
            "- PART B ('part':'B', 'marks':'10M', L3-L6): deep analytical, algorithm/code implementation, system design, or multi-part (a)/(b) engineering scenario problems.\n"
            "- Provide a concrete, worked 'answer_key' (key steps, code/formula, or marking rubric) and concise 'explanation'."
            f"{regen_note}\n"
            "Return JSON with key 'questions': array of objects with keys: "
            "id, unit_id, unit_title, part ('A'|'B'), marks ('2M'|'10M'), question_type ('mcq'|'short_answer'|'scenario'), "
            "bloom_level ('L1'..'L6'), bloom_name, outcome_id, question, options (4 strings for mcq, [] otherwise), answer_key (1-2 concise sentences), explanation (1 sentence)."
        )
        res = await groq_client.chat_json(
            system_prompt="You are a senior university professor and examination paper setter. Respond ONLY with valid JSON.",
            user_prompt=prompt,
            model=settings.groq_fast_model,
            temperature=0.45,
            max_retries=1,
        )
        raw_qs = res.content.get("questions") or []
        if not raw_qs:
            raise ValueError(f"Empty questions returned for unit {unit.get('id')}")
        return [_normalize_item(q, unit, i + 1) for i, q in enumerate(raw_qs)]

    validated: list[QuestionItem] = []
    any_fallback = False
    for unit in selected_units:
        try:
            batch = await _generate_unit(unit)
            validated.extend(batch)
        except Exception as exc:
            logger.warning("Question bank AI generation failed for unit %s, using fallback: %s", unit.get("id"), exc)
            any_fallback = True
            validated.extend(_fallback_questions([unit], outcomes, question_types, count_per_unit))

    if not validated:
        fb_qs = _fallback_questions(selected_units, outcomes, question_types, count_per_unit)
        return fb_qs, True, unit_label, branch, regulation, programme, subject_code, year_semester

    for idx, item in enumerate(validated, start=1):
        item.id = f"Q{idx}"

    if not any_fallback:
        _qb_cache[cache_key] = (validated, False)
    return validated, any_fallback, unit_label, branch, regulation, programme, subject_code, year_semester


@router.post("/question-bank", response_model=QuestionBankResponse)
async def generate_question_bank(
    payload: QuestionBankRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    groq_client: GroqClient = Depends(get_groq_client),
) -> QuestionBankResponse:
    """Generate and store unit-wise MCQs, short-answer, and scenario questions tagged with Bloom L1-L6 & COs."""
    course = get_owned_course(db, payload.course_id, current_user.id)
    validated, fallback_used, unit_label, branch, regulation, programme, subject_code, year_semester = (
        await _run_question_bank_generation(
            db=db,
            course=course,
            unit_id=payload.unit_id,
            question_types=payload.question_types,
            count_per_unit=payload.count_per_unit,
            groq_client=groq_client,
            force_regenerate=payload.force_regenerate,
        )
    )
    saved = SavedQuestionBank(
        owner_id=current_user.id,
        course_id=course.id,
        course_title=course.title,
        unit_id=payload.unit_id,
        unit_label=unit_label,
        question_types=list(payload.question_types),
        count_per_unit=payload.count_per_unit,
        branch=branch,
        regulation=regulation,
        programme=programme,
        subject_code=subject_code,
        year_semester=year_semester,
        questions_json=[q.model_dump() for q in validated],
        fallback_used=fallback_used,
    )
    db.add(saved)
    db.commit()
    db.refresh(saved)
    return _serialize_saved_qb(saved)


@router.get("/question-banks", response_model=list[QuestionBankResponse])
def list_saved_question_banks(
    course_id: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[QuestionBankResponse]:
    """List all stored Question Banks generated by the current educator."""
    stmt = (
        select(SavedQuestionBank)
        .where(SavedQuestionBank.owner_id == current_user.id)
        .order_by(SavedQuestionBank.updated_at.desc())
    )
    if course_id:
        stmt = stmt.where(SavedQuestionBank.course_id == course_id)
    rows = db.scalars(stmt).all()
    return [_serialize_saved_qb(r) for r in rows]


@router.get("/question-banks/{qb_id}", response_model=QuestionBankResponse)
def get_saved_question_bank(
    qb_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> QuestionBankResponse:
    saved = db.get(SavedQuestionBank, qb_id)
    if saved is None or saved.owner_id != current_user.id:
        raise AppError("question_bank_not_found", "Question bank not found", status_code=404)
    return _serialize_saved_qb(saved)


@router.post("/question-banks/{qb_id}/regenerate", response_model=QuestionBankResponse)
async def regenerate_saved_question_bank(
    qb_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    groq_client: GroqClient = Depends(get_groq_client),
) -> QuestionBankResponse:
    """Regenerate an existing stored Question Bank with fresh AI questions."""
    saved = db.get(SavedQuestionBank, qb_id)
    if saved is None or saved.owner_id != current_user.id:
        raise AppError("question_bank_not_found", "Question bank not found", status_code=404)
    course = get_owned_course(db, saved.course_id, current_user.id)
    validated, fallback_used, unit_label, branch, regulation, programme, subject_code, year_semester = (
        await _run_question_bank_generation(
            db=db,
            course=course,
            unit_id=saved.unit_id,
            question_types=saved.question_types or ["short_answer", "scenario"],
            count_per_unit=saved.count_per_unit,
            groq_client=groq_client,
            force_regenerate=True,
        )
    )
    saved.unit_label = unit_label
    saved.branch = branch
    saved.regulation = regulation
    saved.programme = programme
    saved.subject_code = subject_code
    saved.year_semester = year_semester
    saved.questions_json = [q.model_dump() for q in validated]
    saved.fallback_used = fallback_used
    saved.updated_at = utcnow()
    db.commit()
    db.refresh(saved)
    return _serialize_saved_qb(saved)


@router.delete("/question-banks/{qb_id}")
def delete_saved_question_bank(
    qb_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    saved = db.get(SavedQuestionBank, qb_id)
    if saved is None or saved.owner_id != current_user.id:
        raise AppError("question_bank_not_found", "Question bank not found", status_code=404)
    db.delete(saved)
    db.commit()
    return {"deleted": True, "id": qb_id}


_ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]


def _unit_roman(unit_id: str, idx: int) -> str:
    digits = "".join(ch for ch in unit_id if ch.isdigit())
    n = int(digits) if digits else (idx + 1)
    return _ROMAN[n - 1] if 1 <= n <= len(_ROMAN) else str(n)


@router.post("/question-bank/export")
def export_question_bank(
    payload: QuestionBankExportRequest,
    _current_user: User = Depends(get_current_user),
) -> Response:
    """Export generated question bank as Markdown or university-style Question Bank PDF."""
    safe_name = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in payload.course_title).strip("_") or "question_bank"
    if payload.format == "md":
        lines = [f"# {payload.course_title} — QUESTION BANK\n"]
        for q in payload.questions:
            lines.append(f"## {q.id} [PART {q.part} · {q.unit_id} · CO {q.outcome_id} · {q.bloom_level} · {q.marks}]")
            lines.append(q.question)
            for opt in q.options:
                lines.append(f"- {opt}")
            lines.append(f"**Answer Key:** {q.answer_key}")
            if q.explanation:
                lines.append(f"*Explanation:* {q.explanation}")
            lines.append("")
        return Response(
            content="\n".join(lines).encode("utf-8"),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}_questions.md"'},
        )

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()

    # University Header Box
    pdf.set_font("Helvetica", "B", 10)
    with pdf.table(col_widths=(95, 95), first_row_as_headings=False, line_height=5.5) as hdr_tbl:
        r0 = hdr_tbl.row()
        r0.cell(_latin1_safe("CURRICULUMFORGE INSTITUTE OF TECHNOLOGY"), colspan=2, align="C")
        r1 = hdr_tbl.row()
        r1.cell(_latin1_safe(f"BRANCH : {payload.branch}"), align="C")
        r1.cell(_latin1_safe(f"REGULATION : {payload.regulation}"), align="C")
        r2 = hdr_tbl.row()
        r2.cell(_latin1_safe(f"Course: {payload.programme}"), align="C")
        r2.cell(_latin1_safe(f"SUBJECT: {payload.course_title.upper()}"), align="C")
        r3 = hdr_tbl.row()
        r3.cell(_latin1_safe(f"Subject Code: {payload.subject_code}"), align="C")
        r3.cell(_latin1_safe(f"Year and Semester: {payload.year_semester}"), align="C")
        r4 = hdr_tbl.row()
        r4.cell(_latin1_safe("QUESTION BANK"), colspan=2, align="C")

    pdf.ln(4)

    # Group questions by unit
    units_order: list[str] = []
    grouped: dict[str, list[QuestionItem]] = {}
    for q in payload.questions:
        if q.unit_id not in grouped:
            units_order.append(q.unit_id)
            grouped[q.unit_id] = []
        grouped[q.unit_id].append(q)

    hdr_style = FontFace(emphasis="BOLD", color=(0, 0, 0), fill_color=(241, 245, 249))
    for u_idx, u_id in enumerate(units_order):
        u_qs = grouped[u_id]
        part_a = [q for q in u_qs if q.part == "A"]
        part_b = [q for q in u_qs if q.part == "B"]

        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(pdf.epw, 7, _latin1_safe(f"UNIT {_unit_roman(u_id, u_idx)}"), align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)

        pdf.set_font("Helvetica", "", 9)
        with pdf.table(
            col_widths=(15, 118, 16, 20, 21),
            first_row_as_headings=True,
            headings_style=hdr_style,
            line_height=5.0,
        ) as tbl:
            hdr = tbl.row()
            for col_name in ["Q.NO", "PART A", "CO", "LEVEL", "MARKS"]:
                hdr.cell(_latin1_safe(col_name), align="CENTER")

            q_counter = 1
            for q in part_a:
                row = tbl.row()
                row.cell(str(q_counter), align="CENTER")
                q_text = q.question
                if q.options:
                    q_text += "\n" + "   ".join(q.options)
                row.cell(_latin1_safe(q_text))
                row.cell(_latin1_safe(str(q.outcome_id).replace("CO", "").replace("LO", "") or "1"), align="CENTER")
                row.cell(_latin1_safe(q.bloom_level), align="CENTER")
                row.cell(_latin1_safe(q.marks or "2M"), align="CENTER")
                q_counter += 1

            if part_b:
                pb_hdr = tbl.row()
                pb_hdr.cell("", align="CENTER")
                pb_hdr.cell("PART B", align="CENTER")
                pb_hdr.cell("", align="CENTER")
                pb_hdr.cell("", align="CENTER")
                pb_hdr.cell("", align="CENTER")

                for q in part_b:
                    row = tbl.row()
                    row.cell(str(q_counter), align="CENTER")
                    row.cell(_latin1_safe(q.question))
                    row.cell(_latin1_safe(str(q.outcome_id).replace("CO", "").replace("LO", "") or "1"), align="CENTER")
                    row.cell(_latin1_safe(q.bloom_level), align="CENTER")
                    row.cell(_latin1_safe(q.marks or "10M"), align="CENTER")
                    q_counter += 1

        pdf.ln(5)

    if payload.include_answers:
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(pdf.epw, 7, "ANSWER KEYS & EXPLANATIONS", align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)
        for q in payload.questions:
            pdf.set_font("Helvetica", "B", 9)
            pdf.multi_cell(pdf.epw, 4.8, _latin1_safe(f"{q.unit_id} - {q.id} ({q.bloom_level}, CO {q.outcome_id}): {q.answer_key}"))
            if q.explanation:
                pdf.set_font("Helvetica", "I", 8.5)
                pdf.multi_cell(pdf.epw, 4.4, _latin1_safe(f"Explanation: {q.explanation}"))
            pdf.ln(1.5)

    return Response(
        content=bytes(pdf.output()),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}_question_bank.pdf"'},
    )


@router.post("/gap-analyzer", response_model=GapAnalyzerResponse)
async def analyze_curriculum_gaps(
    course_id: str = Form(...),
    standard: str = Form(default="NEP 2020"),
    reference_text: str = Form(default=""),
    syllabus_file: UploadFile | None = File(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    groq_client: GroqClient = Depends(get_groq_client),
) -> GapAnalyzerResponse:
    """Compare a generated course against an industry standard or uploaded syllabus."""
    course = get_owned_course(db, course_id, current_user.id)
    version = db.scalar(
        select(CurriculumVersion)
        .where(CurriculumVersion.course_id == course.id)
        .order_by(CurriculumVersion.version_no.desc())
    )
    if version is None:
        raise AppError("version_not_found", "Generate the course curriculum first", status_code=404)

    ref_content = reference_text.strip()
    if syllabus_file is not None:
        raw_bytes = await syllabus_file.read()
        if raw_bytes:
            extracted = extract_text_from_bytes(syllabus_file.filename or "reference.txt", raw_bytes)
            ref_content = f"{extracted}\n\n{ref_content}".strip()

    content = version.content_json
    outcomes = content.get("outcomes") or []
    bloom_counts: dict[str, int] = {}
    for o in outcomes:
        b = str(o.get("bloom_level", "apply")).lower()
        bloom_counts[b] = bloom_counts.get(b, 0) + 1

    settings = get_settings()
    if not settings.groq_api_key:
        imbalances = []
        if bloom_counts.get("analyze", 0) + bloom_counts.get("evaluate", 0) + bloom_counts.get("create", 0) == 0:
            imbalances.append("Missing higher-order Bloom outcomes (Analyze / Evaluate / Create).")
        else:
            imbalances.append(f"Current Bloom distribution: {bloom_counts}")
        return GapAnalyzerResponse(
            course_id=course.id,
            course_title=course.title,
            standard=standard,
            coverage_score=82,
            missing_topics=[f"Advanced {standard} compliance & case-study benchmarks"],
            skill_gaps=[f"Hands-on tooling aligned with {standard}"],
            bloom_imbalances=imbalances,
            strengths=["Clear unit progression and mapped assessments"],
            recommendations=[f"Add a capstone rubric item explicitly aligned to {standard}"],
            fallback_used=True,
        )

    prompt = (
        f"Perform an Industry & Accreditation Gap Analysis for course '{course.title}' ({course.level}).\n"
        f"Target standard/framework: {standard}\n"
        f"Uploaded reference syllabus/benchmark (if any):\n{ref_content[:8000]}\n\n"
        f"Current curriculum JSON:\n{json.dumps(content, ensure_ascii=False)[:10000]}\n\n"
        "Return a JSON object with exact keys:\n"
        "- coverage_score (int 0..100)\n"
        "- missing_topics (list of strings)\n"
        "- skill_gaps (list of strings)\n"
        "- bloom_imbalances (list of strings analyzing L1-L6 distribution)\n"
        "- strengths (list of strings)\n"
        "- recommendations (list of actionable strings)"
    )
    try:
        res = await groq_client.chat_json(
            system_prompt="You are an academic accreditation and industry curriculum auditor. Respond ONLY with valid JSON.",
            user_prompt=prompt,
            model=settings.groq_fast_model,
            temperature=0.2,
        )
        c = res.content
        return GapAnalyzerResponse(
            course_id=course.id,
            course_title=course.title,
            standard=standard,
            coverage_score=max(0, min(100, int(c.get("coverage_score", 78)))),
            missing_topics=[str(x) for x in (c.get("missing_topics") or [])],
            skill_gaps=[str(x) for x in (c.get("skill_gaps") or [])],
            bloom_imbalances=[str(x) for x in (c.get("bloom_imbalances") or [])],
            strengths=[str(x) for x in (c.get("strengths") or [])],
            recommendations=[str(x) for x in (c.get("recommendations") or [])],
            fallback_used=False,
        )
    except Exception:
        return GapAnalyzerResponse(
            course_id=course.id,
            course_title=course.title,
            standard=standard,
            coverage_score=78,
            missing_topics=[f"Emerging industry topics under {standard}"],
            skill_gaps=["Production observability & automated testing workflows"],
            bloom_imbalances=[f"Bloom distribution observed: {bloom_counts}"],
            strengths=["Structured unit progression and outcome mapping"],
            recommendations=[f"Incorporate {standard} evaluation criteria into final project"],
            fallback_used=True,
        )


class EducatorAskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1500)


class EducatorAskResponse(BaseModel):
    question: str
    answer: str
    example: str = ""
    key_points: list[str] = Field(default_factory=list)
    fallback_used: bool = False


@router.post("/assistant/ask", response_model=EducatorAskResponse)
async def ask_educator_assistant(
    payload: EducatorAskRequest,
    current_user: User = Depends(get_current_user),
    groq_client: GroqClient = Depends(get_groq_client),
) -> EducatorAskResponse:
    """General-knowledge AI assistant for educators (teaching, curriculum, and subject Q&A)."""
    q = payload.question.strip()
    settings = get_settings()
    if not settings.groq_api_key:
        return EducatorAskResponse(
            question=q,
            answer=f"General overview for '{q}': break the concept into core principles, practical application, and assessment checks.",
            example="For example, start with a 5-minute real-world problem, walk through the core mechanism, and finish with a 2-mark concept check.",
            key_points=["Define core principle", "Show a concrete example", "Assess with Bloom-aligned questions"],
            fallback_used=True,
        )

    prompt = (
        f"An educator asked:\n{q}\n\n"
        "Answer clearly and helpfully using your general academic, technical, and pedagogical knowledge.\n"
        "Return JSON with exact keys:\n"
        "- answer (string: clear, accurate, well-structured explanation)\n"
        "- example (string: a concrete worked example, analogy, or classroom teaching idea)\n"
        "- key_points (list of 2-4 concise bullet strings)"
    )
    try:
        res = await groq_client.chat_json(
            system_prompt="You are a knowledgeable AI teaching and subject-matter assistant for university educators. Respond ONLY with valid JSON.",
            user_prompt=prompt,
            model=settings.groq_fast_model,
            temperature=0.3,
            max_retries=1,
        )
        c = res.content
        return EducatorAskResponse(
            question=q,
            answer=str(c.get("answer") or "").strip() or f"Overview of {q}.",
            example=str(c.get("example") or "").strip(),
            key_points=[str(x) for x in (c.get("key_points") or [])][:4],
            fallback_used=False,
        )
    except Exception as exc:
        logger.warning("Educator assistant failed, using fallback: %s", exc)
        return EducatorAskResponse(
            question=q,
            answer=f"General overview for '{q}': focus on core definitions, practical trade-offs, and applied examples.",
            example="Walk through a concrete scenario step-by-step and compare edge cases.",
            key_points=["Core concept", "Worked example", "Assessment check"],
            fallback_used=True,
        )

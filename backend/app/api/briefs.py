from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.courses import get_owned_course
from app.api.generation import get_groq_client
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import get_current_user
from app.models import CourseBrief, User
from app.schemas.brief import (
    BriefDraftRequest,
    BriefDraftResponse,
    BriefRefineRequest,
    BriefRefineResponse,
    BriefSaveRequest,
    DesignBrief,
)
from app.services.brief_service import draft_design_brief, refine_design_brief
from app.services.chunking import extract_text_from_bytes
from app.services.groq_client import GroqClient
from app.services.retrieval_service import ingest_document, retrieve_hybrid_context
from app.services.vector_store import VectorStore, get_vector_store
from app.services.web_search_service import verify_course_title_exists

router = APIRouter(tags=["briefs"])


class CourseBriefResponse(BaseModel):
    id: str
    course_id: str
    version: int
    brief_json: dict


@router.post("/courses/brief/draft", response_model=BriefDraftResponse)
async def create_brief_draft(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    groq_client: GroqClient = Depends(get_groq_client),
    vector_store: VectorStore = Depends(get_vector_store),
) -> BriefDraftResponse:
    """Draft a complete AI DesignBrief from minimal Stage 1 inputs and optional syllabus."""
    content_type = request.headers.get("content-type", "")
    syllabus_text = ""

    if "multipart/form-data" in content_type:
        form = await request.form()
        title = str(form.get("title", "")).strip()
        description = str(form.get("description", "")).strip()
        preset = str(form.get("preset", "university")).strip() or "university"
        level = str(form.get("level", "intermediate")).strip() or "intermediate"
        duration_weeks = int(form.get("duration_weeks", 12))
        hours_per_week = int(form.get("hours_per_week", 4))
        num_units = max(2, min(12, int(form.get("num_units", 5))))
        accreditation_standard = str(form.get("accreditation_standard", "NEP 2020")).strip() or "NEP 2020"
        syllabus_text = str(form.get("syllabus_text", ""))
        syllabus_url = str(form.get("syllabus_url", ""))
        upload = form.get("syllabus_file")
        if upload is not None and hasattr(upload, "read"):
            raw_bytes = await upload.read()
            if raw_bytes:
                filename = getattr(upload, "filename", None) or "syllabus.txt"
                extracted = extract_text_from_bytes(filename, raw_bytes)
                syllabus_text = f"{extracted}\n\n{syllabus_text}".strip()
                try:
                    ingest_document(
                        db,
                        title=f"{title or filename} (Uploaded Syllabus)",
                        filename=filename,
                        file_bytes=raw_bytes,
                        subject="syllabus",
                        level=level,
                        license_name="uploaded by educator",
                        uploaded_by=current_user.id,
                        vector_store=vector_store,
                    )
                except Exception:
                    pass
        req = BriefDraftRequest(
            title=title,
            description=description,
            preset=preset,  # type: ignore[arg-type]
            level=level,  # type: ignore[arg-type]
            duration_weeks=duration_weeks,
            hours_per_week=hours_per_week,
            num_units=num_units,
            accreditation_standard=accreditation_standard,
            syllabus_text=syllabus_text,
            syllabus_url=syllabus_url,
        )
    else:
        body = await request.json()
        req = BriefDraftRequest.model_validate(body)

    is_valid_title, reason = await verify_course_title_exists(
        req.title, has_syllabus=bool(req.syllabus_text.strip())
    )
    if not is_valid_title:
        raise AppError("invalid_course_title", reason, status_code=422)

    retrieved = await retrieve_hybrid_context(
        db,
        {"title": req.title, "level": req.level, "industry_focus": req.description},
        vector_store=vector_store,
    )
    return await draft_design_brief(
        req=req,
        groq_client=groq_client,
        retrieved_chunks=retrieved,
    )


@router.post("/courses/brief/refine", response_model=BriefRefineResponse)
async def refine_brief(
    payload: BriefRefineRequest,
    _current_user: User = Depends(get_current_user),
    groq_client: GroqClient = Depends(get_groq_client),
) -> BriefRefineResponse:
    """Refine unlocked fields of a DesignBrief or regenerate a single card/field."""
    return await refine_design_brief(req=payload, groq_client=groq_client)


@router.get("/courses/{course_id}/brief", response_model=CourseBriefResponse)
def get_course_brief(
    course_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CourseBriefResponse:
    """Fetch the latest saved DesignBrief for a course."""
    course = get_owned_course(db, course_id, current_user.id)
    brief = db.scalar(
        select(CourseBrief)
        .where(CourseBrief.course_id == course.id)
        .order_by(CourseBrief.version.desc())
    )
    if brief is None:
        raise AppError("brief_not_found", "No design brief saved for this course", status_code=404)
    return CourseBriefResponse(
        id=brief.id,
        course_id=brief.course_id,
        version=brief.version,
        brief_json=brief.brief_json,
    )


@router.put("/courses/{course_id}/brief", response_model=CourseBriefResponse)
def save_course_brief(
    course_id: str,
    payload: BriefSaveRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CourseBriefResponse:
    """Save or update the DesignBrief for a course as a new version."""
    course = get_owned_course(db, course_id, current_user.id)
    brief: DesignBrief = payload.brief

    max_ver = db.scalar(
        select(func.max(CourseBrief.version)).where(CourseBrief.course_id == course.id)
    )
    next_ver = (max_ver or 0) + 1

    record = CourseBrief(
        course_id=course.id,
        version=next_ver,
        brief_json=brief.model_dump(),
        preset=brief.preset,
        course_code=brief.identity.course_code.value[:64],
        programme=brief.identity.programme.value[:120],
    )
    db.add(record)

    course.preset = brief.preset
    course.course_code = brief.identity.course_code.value[:64]
    course.programme = brief.identity.programme.value[:120]
    course.title = brief.identity.normalized_title.value[:255]
    course.duration_weeks = brief.credits_hours.duration_weeks.value
    course.hours_per_week = brief.credits_hours.hours_per_week.value
    course.audience = brief.learners.target_learners.value
    course.objectives = list(brief.outcomes_section.objectives.value)
    course.industry_focus = brief.outcomes_section.industry_focus.value[:255]

    db.commit()
    db.refresh(record)
    return CourseBriefResponse(
        id=record.id,
        course_id=record.course_id,
        version=record.version,
        brief_json=record.brief_json,
    )

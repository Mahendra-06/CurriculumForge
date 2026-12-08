from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.courses import get_owned_course
from app.api.generation import get_groq_client
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import get_current_user
from app.models import Course, CurriculumVersion, Feedback, User
from app.prompts.curriculum_prompts import (
    PROMPT_VERSION,
    SYSTEM_GUARDRAIL,
    build_regenerate_section_prompt,
)
from app.schemas.curriculum import ConsistencyReport, CurriculumContent
from app.services.curriculum_validator import check_curriculum_consistency
from app.services.groq_client import GroqClient
from app.services.metrics import LLM_TOKENS_TOTAL
from app.services.mlflow_tracker import log_regeneration_run

router = APIRouter(tags=["versions"])


class VersionSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    course_id: str
    version_no: int
    source: str
    model: str
    prompt_version: str
    created_at: datetime


class VersionDetailResponse(VersionSummaryResponse):
    content_json: dict
    consistency: ConsistencyReport | None = None


class VersionEditRequest(BaseModel):
    content_json: CurriculumContent


class RegenerateSectionRequest(BaseModel):
    target_section: str = Field(min_length=2, max_length=64)
    target_id: str | None = Field(default=None, max_length=64)
    instruction: str = Field(default="Improve clarity and practical depth.", max_length=1000)


class FeedbackCreateRequest(BaseModel):
    version_id: str
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=2000)


class FeedbackResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    version_id: str
    rating: int
    comment: str
    created_at: datetime


def _get_latest_version(db: Session, course_id: str) -> CurriculumVersion:
    version = db.scalar(
        select(CurriculumVersion)
        .where(CurriculumVersion.course_id == course_id)
        .order_by(CurriculumVersion.version_no.desc())
    )
    if version is None:
        raise AppError("version_not_found", "No curriculum version exists for this course", status_code=404)
    return version


@router.get("/courses/{course_id}/versions", response_model=list[VersionDetailResponse])
def list_versions(
    course_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[VersionDetailResponse]:
    """List all curriculum versions for a course, newest first."""
    get_owned_course(db, course_id, current_user.id)
    versions = db.scalars(
        select(CurriculumVersion)
        .where(CurriculumVersion.course_id == course_id)
        .order_by(CurriculumVersion.version_no.desc())
    ).all()
    return [VersionDetailResponse.model_validate(v) for v in versions]


@router.get("/courses/{course_id}/versions/{version_no}", response_model=VersionDetailResponse)
def get_version(
    course_id: str,
    version_no: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VersionDetailResponse:
    """Fetch a specific curriculum version with consistency check results."""
    course = get_owned_course(db, course_id, current_user.id)
    version = db.scalar(
        select(CurriculumVersion).where(
            CurriculumVersion.course_id == course.id,
            CurriculumVersion.version_no == version_no,
        )
    )
    if version is None:
        raise AppError("version_not_found", f"Version {version_no} not found", status_code=404)

    parsed = CurriculumContent.model_validate(version.content_json)
    report = check_curriculum_consistency(parsed, course.duration_weeks, course.hours_per_week)
    resp = VersionDetailResponse.model_validate(version)
    resp.consistency = report
    return resp


@router.put("/courses/{course_id}/versions", response_model=VersionDetailResponse)
def save_edited_version(
    course_id: str,
    payload: VersionEditRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VersionDetailResponse:
    """Save inline edits as a new curriculum version and return consistency report."""
    course = get_owned_course(db, course_id, current_user.id)
    max_ver = db.scalar(
        select(func.max(CurriculumVersion.version_no)).where(CurriculumVersion.course_id == course.id)
    )
    next_ver = (max_ver or 0) + 1

    version = CurriculumVersion(
        course_id=course.id,
        version_no=next_ver,
        content_json=payload.content_json.model_dump(),
        source="edited",
        model="manual",
        prompt_version=PROMPT_VERSION,
        created_by=current_user.id,
    )
    db.add(version)
    course.status = "ready"
    db.commit()
    db.refresh(version)

    report = check_curriculum_consistency(
        payload.content_json,
        expected_weeks=course.duration_weeks,
        expected_hours_per_week=course.hours_per_week,
    )
    resp = VersionDetailResponse.model_validate(version)
    resp.consistency = report
    return resp


@router.post("/courses/{course_id}/regenerate", response_model=VersionDetailResponse)
async def regenerate_section(
    course_id: str,
    payload: RegenerateSectionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    groq_client: GroqClient = Depends(get_groq_client),
) -> VersionDetailResponse:
    """Regenerate a targeted section/unit/week range and save as a new version."""
    course = get_owned_course(db, course_id, current_user.id)
    latest = _get_latest_version(db, course.id)
    settings = get_settings()

    since = datetime.now(UTC) - timedelta(days=1)
    regen_count = (
        db.scalar(
            select(func.count(CurriculumVersion.id))
            .join(Course, CurriculumVersion.course_id == Course.id)
            .where(
                Course.user_id == current_user.id,
                CurriculumVersion.source == "regenerated",
                CurriculumVersion.created_at >= since,
            )
        )
        or 0
    )
    if regen_count >= settings.daily_regenerations_per_user:
        raise AppError(
            "daily_regen_limit_exceeded",
            "Daily regeneration limit reached.",
            status_code=429,
        )

    course_data = {
        "title": course.title,
        "level": course.level,
        "duration_weeks": course.duration_weeks,
        "hours_per_week": course.hours_per_week,
        "audience": course.audience,
        "objectives": list(course.objectives or []),
        "industry_focus": course.industry_focus,
    }
    prompt = build_regenerate_section_prompt(
        course_data=course_data,
        current_curriculum=latest.content_json,
        target_section=payload.target_section,
        target_id=payload.target_id,
        instruction=payload.instruction,
    )
    res = await groq_client.chat_json(
        system_prompt=SYSTEM_GUARDRAIL,
        user_prompt=prompt,
        model=settings.groq_strong_model,
        temperature=0.25,
    )
    updated_content = CurriculumContent.model_validate(res.content)
    report = check_curriculum_consistency(
        updated_content,
        expected_weeks=course.duration_weeks,
        expected_hours_per_week=course.hours_per_week,
    )

    version = CurriculumVersion(
        course_id=course.id,
        version_no=latest.version_no + 1,
        content_json=updated_content.model_dump(),
        source="regenerated",
        model=res.model,
        prompt_version=PROMPT_VERSION,
        created_by=current_user.id,
    )
    db.add(version)
    db.commit()
    db.refresh(version)

    LLM_TOKENS_TOTAL.labels(direction="in", model=res.model).inc(res.tokens_in)
    LLM_TOKENS_TOTAL.labels(direction="out", model=res.model).inc(res.tokens_out)
    log_regeneration_run(
        course_id=course.id,
        target_section=payload.target_section,
        target_id=payload.target_id,
        model=res.model,
        prompt_version=PROMPT_VERSION,
        tokens_in=res.tokens_in,
        tokens_out=res.tokens_out,
        latency_ms=res.latency_ms,
        consistency_valid=report.valid,
    )

    resp = VersionDetailResponse.model_validate(version)
    resp.consistency = report
    return resp


@router.post("/courses/{course_id}/versions/{version_no}/restore", response_model=VersionDetailResponse)
def restore_version(
    course_id: str,
    version_no: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VersionDetailResponse:
    """Restore an older version as the new latest version."""
    course = get_owned_course(db, course_id, current_user.id)
    target = db.scalar(
        select(CurriculumVersion).where(
            CurriculumVersion.course_id == course.id,
            CurriculumVersion.version_no == version_no,
        )
    )
    if target is None:
        raise AppError("version_not_found", f"Version {version_no} not found", status_code=404)

    max_ver = db.scalar(
        select(func.max(CurriculumVersion.version_no)).where(CurriculumVersion.course_id == course.id)
    )
    restored = CurriculumVersion(
        course_id=course.id,
        version_no=(max_ver or 0) + 1,
        content_json=target.content_json,
        source="restored",
        model=target.model,
        prompt_version=target.prompt_version,
        created_by=current_user.id,
    )
    db.add(restored)
    course.status = "ready"
    db.commit()
    db.refresh(restored)
    return VersionDetailResponse.model_validate(restored)


@router.post("/feedback", response_model=FeedbackResponse, status_code=status.HTTP_201_CREATED)
def submit_feedback(
    payload: FeedbackCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FeedbackResponse:
    """Submit an educator rating (1-5) and comment for a curriculum version."""
    version = db.scalar(
        select(CurriculumVersion)
        .join(Course, CurriculumVersion.course_id == Course.id)
        .where(CurriculumVersion.id == payload.version_id, Course.user_id == current_user.id)
    )
    if version is None:
        raise AppError("version_not_found", "Curriculum version not found", status_code=404)

    fb = Feedback(
        version_id=version.id,
        user_id=current_user.id,
        rating=payload.rating,
        comment=payload.comment.strip(),
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return FeedbackResponse.model_validate(fb)

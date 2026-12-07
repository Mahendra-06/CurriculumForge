from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import get_current_user
from app.models import Course, CurriculumVersion, User
from app.schemas.course import (
    CourseCreate,
    CourseLevel,
    CourseListResponse,
    CourseResponse,
    CourseStatus,
    CourseUpdate,
)

router = APIRouter(prefix="/courses", tags=["courses"])


def get_owned_course(db: Session, course_id: str, user_id: str) -> Course:
    """Fetch a course owned by user_id or raise 404."""
    course = db.scalar(select(Course).where(Course.id == course_id, Course.user_id == user_id))
    if course is None:
        raise AppError("course_not_found", "Course not found", status_code=404)
    return course


def _to_course_response(db: Session, course: Course) -> CourseResponse:
    latest_version_no = db.scalar(
        select(func.max(CurriculumVersion.version_no)).where(CurriculumVersion.course_id == course.id)
    )
    data = CourseResponse.model_validate(course)
    data.latest_version_no = latest_version_no
    return data


@router.get("", response_model=CourseListResponse)
def list_courses(
    q: str | None = Query(default=None, max_length=120),
    level: CourseLevel | None = Query(default=None),
    course_status: CourseStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CourseListResponse:
    """List courses owned by the authenticated user with optional search and filters."""
    stmt = select(Course).where(Course.user_id == current_user.id)
    count_stmt = select(func.count(Course.id)).where(Course.user_id == current_user.id)

    if q:
        pattern = f"%{q.strip()}%"
        filter_expr = Course.title.ilike(pattern) | Course.industry_focus.ilike(pattern)
        stmt = stmt.where(filter_expr)
        count_stmt = count_stmt.where(filter_expr)
    if level:
        stmt = stmt.where(Course.level == level)
        count_stmt = count_stmt.where(Course.level == level)
    if course_status:
        stmt = stmt.where(Course.status == course_status)
        count_stmt = count_stmt.where(Course.status == course_status)

    total = db.scalar(count_stmt) or 0
    courses = db.scalars(
        stmt.order_by(Course.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()

    return CourseListResponse(
        items=[_to_course_response(db, c) for c in courses],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=CourseResponse, status_code=status.HTTP_201_CREATED)
def create_course(
    payload: CourseCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CourseResponse:
    """Create a new course requirements record."""
    course = Course(
        user_id=current_user.id,
        title=payload.title.strip(),
        level=payload.level,
        duration_weeks=payload.duration_weeks,
        hours_per_week=payload.hours_per_week,
        audience=payload.audience.strip(),
        objectives=[obj.strip() for obj in payload.objectives if obj.strip()],
        industry_focus=payload.industry_focus.strip(),
        status="draft",
    )
    db.add(course)
    db.commit()
    db.refresh(course)
    return _to_course_response(db, course)


@router.get("/{course_id}", response_model=CourseResponse)
def get_course(
    course_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CourseResponse:
    """Get a single course owned by the authenticated user."""
    course = get_owned_course(db, course_id, current_user.id)
    return _to_course_response(db, course)


@router.patch("/{course_id}", response_model=CourseResponse)
def update_course(
    course_id: str,
    payload: CourseUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CourseResponse:
    """Update course requirements or status."""
    course = get_owned_course(db, course_id, current_user.id)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
        elif field == "objectives" and value is not None:
            value = [obj.strip() for obj in value if obj.strip()]
        setattr(course, field, value)
    db.commit()
    db.refresh(course)
    return _to_course_response(db, course)


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(
    course_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete a course and all its versions, runs, and share links."""
    course = get_owned_course(db, course_id, current_user.id)
    db.delete(course)
    db.commit()


@router.post("/{course_id}/duplicate", response_model=CourseResponse, status_code=status.HTTP_201_CREATED)
def duplicate_course(
    course_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CourseResponse:
    """Duplicate a course and its latest curriculum version (if any)."""
    source = get_owned_course(db, course_id, current_user.id)
    latest_version = db.scalar(
        select(CurriculumVersion)
        .where(CurriculumVersion.course_id == source.id)
        .order_by(CurriculumVersion.version_no.desc())
    )

    copy = Course(
        user_id=current_user.id,
        title=f"{source.title} (Copy)",
        level=source.level,
        duration_weeks=source.duration_weeks,
        hours_per_week=source.hours_per_week,
        audience=source.audience,
        objectives=list(source.objectives),
        industry_focus=source.industry_focus,
        status="ready" if latest_version else "draft",
    )
    db.add(copy)
    db.flush()

    if latest_version is not None:
        db.add(
            CurriculumVersion(
                course_id=copy.id,
                version_no=1,
                content_json=latest_version.content_json,
                source="edited",
                model=latest_version.model,
                prompt_version=latest_version.prompt_version,
                created_by=current_user.id,
            )
        )

    db.commit()
    db.refresh(copy)
    return _to_course_response(db, copy)

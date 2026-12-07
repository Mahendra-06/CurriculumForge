import asyncio
import json
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.courses import get_owned_course
from app.core.config import get_settings
from app.core.database import SessionLocal, get_db
from app.core.errors import AppError
from app.core.security import get_current_user
from app.models import Course, GenerationRun, User
from app.services.generation_service import (
    request_cancel_run,
    schedule_generation_run,
    subscribe_run,
    unsubscribe_run,
)
from app.services.groq_client import GroqClient

router = APIRouter(tags=["generation"])


def get_groq_client() -> GroqClient:
    return GroqClient()


def get_session_factory():
    return SessionLocal


class GenerateStartResponse(BaseModel):
    run_id: str
    status: str


class GenerationRunStatusResponse(BaseModel):
    id: str
    course_id: str
    version_id: str | None
    stage: str
    status: str
    tokens_in: int
    tokens_out: int
    latency_ms: int
    error: str | None


@router.post(
    "/courses/{course_id}/generate",
    response_model=GenerateStartResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_generation(
    course_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    groq_client: GroqClient = Depends(get_groq_client),
    session_factory=Depends(get_session_factory),
) -> GenerateStartResponse:
    """Start an asynchronous curriculum generation run for a course."""
    course = get_owned_course(db, course_id, current_user.id)
    settings = get_settings()

    # Daily per-user rate limit check
    since = datetime.now(UTC) - timedelta(days=1)
    recent_count = (
        db.scalar(
            select(func.count(GenerationRun.id))
            .join(Course, GenerationRun.course_id == Course.id)
            .where(Course.user_id == current_user.id, GenerationRun.created_at >= since)
        )
        or 0
    )
    if recent_count >= settings.daily_generations_per_user:
        raise AppError(
            "daily_limit_exceeded",
            "Daily generation quota reached. Please try again tomorrow.",
            status_code=429,
        )

    run = GenerationRun(
        course_id=course.id,
        stage="queued",
        status="queued",
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    # Optional RAG retrieval hook if Phase 6 service is available
    retrieval_fn = None
    try:
        from app.services.retrieval_service import retrieve_for_course

        retrieval_fn = retrieve_for_course
    except ImportError:
        pass

    schedule_generation_run(
        run_id=run.id,
        course_id=course.id,
        user_id=current_user.id,
        groq_client=groq_client,
        session_factory=session_factory,
        retrieval_fn=retrieval_fn,
    )
    return GenerateStartResponse(run_id=run.id, status="queued")


@router.get("/runs/{run_id}", response_model=GenerationRunStatusResponse)
def get_run_status(
    run_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GenerationRunStatusResponse:
    """Fetch current status of a generation run."""
    run = db.scalar(
        select(GenerationRun)
        .join(Course, GenerationRun.course_id == Course.id)
        .where(GenerationRun.id == run_id, Course.user_id == current_user.id)
    )
    if run is None:
        raise AppError("run_not_found", "Generation run not found", status_code=404)
    return GenerationRunStatusResponse(
        id=run.id,
        course_id=run.course_id,
        version_id=run.version_id,
        stage=run.stage,
        status=run.status,
        tokens_in=run.tokens_in,
        tokens_out=run.tokens_out,
        latency_ms=run.latency_ms,
        error=run.error,
    )


@router.post("/runs/{run_id}/cancel", status_code=status.HTTP_202_ACCEPTED)
def cancel_run(
    run_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Request cancellation of an active generation run."""
    run = db.scalar(
        select(GenerationRun)
        .join(Course, GenerationRun.course_id == Course.id)
        .where(GenerationRun.id == run_id, Course.user_id == current_user.id)
    )
    if run is None:
        raise AppError("run_not_found", "Generation run not found", status_code=404)
    request_cancel_run(run_id)
    return {"status": "cancelling"}


@router.get("/runs/{run_id}/events")
async def stream_run_events(
    run_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Server-Sent Events stream reporting real-time generation pipeline stages."""
    run = db.scalar(
        select(GenerationRun)
        .join(Course, GenerationRun.course_id == Course.id)
        .where(GenerationRun.id == run_id, Course.user_id == current_user.id)
    )
    if run is None:
        raise AppError("run_not_found", "Generation run not found", status_code=404)

    async def event_generator():
        # If already terminal, emit immediately and close
        if run.status in {"completed", "failed", "cancelled"}:
            payload = {
                "event": run.status,
                "stage": run.stage,
                "version_id": run.version_id,
                "error": run.error,
            }
            yield f"data: {json.dumps(payload)}\n\n"
            return

        queue = subscribe_run(run_id)
        try:
            init_event = json.dumps(
                {
                    "event": "stage",
                    "stage": run.stage,
                    "message": "Connected to generation stream",
                }
            )
            yield f"data: {init_event}\n\n"
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield f"data: {json.dumps(event)}\n\n"
                    if event.get("event") in {"completed", "failed", "cancelled"}:
                        break
                except TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            unsubscribe_run(run_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

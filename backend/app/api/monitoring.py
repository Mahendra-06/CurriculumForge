from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.models import Course, GenerationRun, User

router = APIRouter(prefix="/monitoring", tags=["monitoring"])


class RecentRunMetric(BaseModel):
    id: str
    course_id: str
    stage: str
    status: str
    tokens_in: int
    tokens_out: int
    latency_ms: int
    created_at: str


class MonitoringSummaryResponse(BaseModel):
    total_runs: int
    completed_runs: int
    failed_runs: int
    success_rate_pct: float
    avg_latency_ms: float
    total_tokens_in: int
    total_tokens_out: int
    mlflow_experiment: str
    mlflow_tracking_uri: str
    prometheus_endpoint: str
    recent_runs: list[RecentRunMetric]


@router.get("/summary", response_model=MonitoringSummaryResponse)
def get_monitoring_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MonitoringSummaryResponse:
    """Return live generation telemetry and observability links for the signed-in user."""
    settings = get_settings()

    base_filter = Course.user_id == current_user.id
    total_runs = (
        db.scalar(
            select(func.count(GenerationRun.id))
            .join(Course, GenerationRun.course_id == Course.id)
            .where(base_filter)
        )
        or 0
    )
    completed_runs = (
        db.scalar(
            select(func.count(GenerationRun.id))
            .join(Course, GenerationRun.course_id == Course.id)
            .where(base_filter, GenerationRun.status == "completed")
        )
        or 0
    )
    failed_runs = (
        db.scalar(
            select(func.count(GenerationRun.id))
            .join(Course, GenerationRun.course_id == Course.id)
            .where(base_filter, GenerationRun.status == "failed")
        )
        or 0
    )
    avg_latency = (
        db.scalar(
            select(func.avg(GenerationRun.latency_ms))
            .join(Course, GenerationRun.course_id == Course.id)
            .where(base_filter, GenerationRun.status == "completed")
        )
        or 0.0
    )
    tokens_in = (
        db.scalar(
            select(func.sum(GenerationRun.tokens_in))
            .join(Course, GenerationRun.course_id == Course.id)
            .where(base_filter)
        )
        or 0
    )
    tokens_out = (
        db.scalar(
            select(func.sum(GenerationRun.tokens_out))
            .join(Course, GenerationRun.course_id == Course.id)
            .where(base_filter)
        )
        or 0
    )

    recent = db.scalars(
        select(GenerationRun)
        .join(Course, GenerationRun.course_id == Course.id)
        .where(base_filter)
        .order_by(GenerationRun.created_at.desc())
        .limit(10)
    ).all()

    success_rate = round((completed_runs / total_runs) * 100, 1) if total_runs > 0 else 0.0

    return MonitoringSummaryResponse(
        total_runs=total_runs,
        completed_runs=completed_runs,
        failed_runs=failed_runs,
        success_rate_pct=success_rate,
        avg_latency_ms=round(float(avg_latency), 1),
        total_tokens_in=int(tokens_in),
        total_tokens_out=int(tokens_out),
        mlflow_experiment=settings.mlflow_experiment_name,
        mlflow_tracking_uri=settings.mlflow_tracking_uri,
        prometheus_endpoint="/metrics",
        recent_runs=[
            RecentRunMetric(
                id=r.id,
                course_id=r.course_id,
                stage=r.stage,
                status=r.status,
                tokens_in=r.tokens_in,
                tokens_out=r.tokens_out,
                latency_ms=r.latency_ms,
                created_at=r.created_at.isoformat(),
            )
            for r in recent
        ],
    )

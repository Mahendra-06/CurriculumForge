import logging
from pathlib import Path
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _resolve_tracking_uri(raw_uri: str) -> str:
    if raw_uri.startswith("sqlite:///"):
        db_path = Path(raw_uri.removeprefix("sqlite:///")).resolve()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{db_path.as_posix()}"
    if raw_uri.startswith("file:./") or raw_uri.startswith("file:."):
        rel = raw_uri.removeprefix("file:")
        path = Path(rel).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path.as_uri()
    return raw_uri


def log_generation_run(
    *,
    run_id: str,
    course_id: str,
    course_title: str,
    level: str,
    duration_weeks: int,
    model: str,
    prompt_version: str,
    tokens_in: int,
    tokens_out: int,
    latency_ms: int,
    consistency_valid: bool,
    issues_count: int,
    status: str,
    units_count: int = 0,
    outcomes_count: int = 0,
    extra_params: dict[str, Any] | None = None,
) -> None:
    """Log a curriculum generation run to MLflow without failing the main request."""
    settings = get_settings()
    if not settings.mlflow_enabled:
        return

    try:
        import mlflow

        mlflow.set_tracking_uri(_resolve_tracking_uri(settings.mlflow_tracking_uri))
        mlflow.set_experiment(settings.mlflow_experiment_name)

        with mlflow.start_run(run_name=f"gen-{run_id[:8]}"):
            params: dict[str, Any] = {
                "run_type": "curriculum_generation",
                "run_id": run_id,
                "course_id": course_id,
                "course_title": course_title[:200],
                "level": level,
                "duration_weeks": duration_weeks,
                "model": model,
                "prompt_version": prompt_version,
                "status": status,
            }
            if extra_params:
                params.update(extra_params)
            mlflow.log_params(params)
            mlflow.log_metrics(
                {
                    "tokens_in": float(tokens_in),
                    "tokens_out": float(tokens_out),
                    "total_tokens": float(tokens_in + tokens_out),
                    "latency_ms": float(latency_ms),
                    "consistency_valid": 1.0 if consistency_valid else 0.0,
                    "consistency_issues": float(issues_count),
                    "units_count": float(units_count),
                    "outcomes_count": float(outcomes_count),
                }
            )
    except Exception as exc:
        logger.warning("MLflow logging skipped: %s", exc)


def log_brief_draft_run(
    *,
    title: str,
    preset: str,
    level: str,
    duration_weeks: int,
    model: str,
    prompt_version: str,
    tokens_in: int,
    tokens_out: int,
    latency_ms: int,
    fallback_used: bool,
    warnings_count: int,
) -> None:
    """Log an AI Design Brief drafting run to MLflow."""
    settings = get_settings()
    if not settings.mlflow_enabled:
        return

    try:
        import mlflow

        mlflow.set_tracking_uri(_resolve_tracking_uri(settings.mlflow_tracking_uri))
        mlflow.set_experiment(settings.mlflow_experiment_name)

        with mlflow.start_run(run_name=f"brief-{title[:24]}"):
            mlflow.log_params(
                {
                    "run_type": "brief_draft",
                    "course_title": title[:200],
                    "preset": preset,
                    "level": level,
                    "duration_weeks": duration_weeks,
                    "model": model,
                    "prompt_version": prompt_version,
                }
            )
            mlflow.log_metrics(
                {
                    "tokens_in": float(tokens_in),
                    "tokens_out": float(tokens_out),
                    "latency_ms": float(latency_ms),
                    "fallback_used": 1.0 if fallback_used else 0.0,
                    "warnings_count": float(warnings_count),
                }
            )
    except Exception as exc:
        logger.warning("MLflow brief logging skipped: %s", exc)


def log_regeneration_run(
    *,
    course_id: str,
    target_section: str,
    target_id: str | None,
    model: str,
    prompt_version: str,
    tokens_in: int,
    tokens_out: int,
    latency_ms: int,
    consistency_valid: bool,
) -> None:
    """Log a section regeneration run to MLflow."""
    settings = get_settings()
    if not settings.mlflow_enabled:
        return

    try:
        import mlflow

        mlflow.set_tracking_uri(_resolve_tracking_uri(settings.mlflow_tracking_uri))
        mlflow.set_experiment(settings.mlflow_experiment_name)

        with mlflow.start_run(run_name=f"regen-{target_section}-{course_id[:8]}"):
            mlflow.log_params(
                {
                    "run_type": "section_regeneration",
                    "course_id": course_id,
                    "target_section": target_section,
                    "target_id": target_id or "",
                    "model": model,
                    "prompt_version": prompt_version,
                }
            )
            mlflow.log_metrics(
                {
                    "tokens_in": float(tokens_in),
                    "tokens_out": float(tokens_out),
                    "latency_ms": float(latency_ms),
                    "consistency_valid": 1.0 if consistency_valid else 0.0,
                }
            )
    except Exception as exc:
        logger.warning("MLflow regeneration logging skipped: %s", exc)

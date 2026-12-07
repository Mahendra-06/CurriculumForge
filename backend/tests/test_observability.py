from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.services.mlflow_tracker import log_brief_draft_run


def test_prometheus_metrics_endpoint(client: TestClient) -> None:
    health = client.get("/api/v1/health")
    assert health.status_code == 200

    res = client.get("/metrics")
    assert res.status_code == 200
    body = res.text
    assert "curriculum_generations_total" in body
    assert "curriculum_brief_drafts_total" in body
    assert "curriculum_llm_tokens_total" in body
    assert "http_requests_total" in body


def test_mlflow_brief_logging(tmp_path: Path, monkeypatch) -> None:
    mlflow_db = tmp_path / "mlflow.db"
    monkeypatch.setenv("MLFLOW_ENABLED", "true")
    monkeypatch.setenv("MLFLOW_TRACKING_URI", f"sqlite:///{mlflow_db.as_posix()}")
    get_settings.cache_clear()

    try:
        log_brief_draft_run(
            title="Test Course",
            preset="university",
            level="beginner",
            duration_weeks=8,
            model="openai/gpt-oss-20b",
            prompt_version="brief-v1.1.0",
            tokens_in=100,
            tokens_out=200,
            latency_ms=450,
            fallback_used=False,
            warnings_count=0,
        )
        assert mlflow_db.exists()
    finally:
        get_settings.cache_clear()

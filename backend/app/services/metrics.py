from fastapi import FastAPI
from prometheus_client import Counter, Histogram
from prometheus_fastapi_instrumentator import Instrumentator

CURRICULUM_GENERATIONS_TOTAL = Counter(
    "curriculum_generations_total",
    "Total number of curriculum generation runs",
    ["status", "level"],
)

CURRICULUM_GENERATION_LATENCY_SECONDS = Histogram(
    "curriculum_generation_latency_seconds",
    "End-to-end curriculum generation pipeline duration in seconds",
    buckets=(1, 2, 5, 10, 20, 30, 45, 60, 120),
)

BRIEF_DRAFTS_TOTAL = Counter(
    "curriculum_brief_drafts_total",
    "Total number of AI design brief draft requests",
    ["preset", "fallback_used"],
)

LLM_TOKENS_TOTAL = Counter(
    "curriculum_llm_tokens_total",
    "Total LLM tokens consumed by direction and model",
    ["direction", "model"],
)


def setup_metrics(app: FastAPI) -> None:
    """Attach HTTP and custom application Prometheus metrics at GET /metrics."""
    Instrumentator(
        should_group_status_codes=True,
        should_ignore_untemplated=True,
        excluded_handlers=["/metrics"],
    ).instrument(app).expose(app, endpoint="/metrics", include_in_schema=True)

import asyncio
import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.generation import get_groq_client, get_session_factory
from app.core.database import Base, get_db
from app.main import create_app
from app.models import CurriculumVersion
from app.schemas.curriculum import CurriculumContent
from app.services.curriculum_validator import check_curriculum_consistency
from app.services.groq_client import GroqResponse


class MockGroqClient:
    """Deterministic mock Groq client returning valid staged JSON."""

    def __init__(self, duration_weeks: int = 12, hours_per_week: int = 6, break_schedule_once: bool = False):
        self.duration_weeks = duration_weeks
        self.hours_per_week = hours_per_week
        self.break_schedule_once = break_schedule_once
        self.calls: list[str] = []

    async def chat_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: str,
        temperature: float = 0.2,
        max_retries: int = 3,
    ) -> GroqResponse:
        total_hours = self.duration_weeks * self.hours_per_week
        if "Stage: Overview & Learning Outcomes." in user_prompt:
            self.calls.append("overview_outcomes")
            return GroqResponse(
                content={
                    "overview": {
                        "title": "Sample Course",
                        "description": "Comprehensive hands-on course.",
                        "prerequisites": ["Basic programming"],
                        "target_audience": "Software engineers",
                        "delivery_mode": "Hybrid",
                        "duration_weeks": self.duration_weeks,
                        "hours_per_week": self.hours_per_week,
                        "total_hours": total_hours,
                        "notes": [],
                    },
                    "outcomes": [
                        {"id": "LO1", "statement": "Design modular systems", "bloom_level": "create"},
                        {"id": "LO2", "statement": "Evaluate system performance", "bloom_level": "evaluate"},
                    ],
                },
                tokens_in=100,
                tokens_out=120,
                latency_ms=40,
                model=model,
            )

        if "Stage: Units & Topics." in user_prompt:
            self.calls.append("units")
            half = max(1.0, total_hours / 2)
            return GroqResponse(
                content={
                    "units": [
                        {
                            "id": "U1",
                            "title": "Core Foundations",
                            "summary": "Core architecture and patterns.",
                            "hours": half,
                            "outcome_ids": ["LO1"],
                            "topics": [{"title": "Foundations", "subtopics": ["Principles", "Setup"]}],
                            "cited_source_ids": [],
                        },
                        {
                            "id": "U2",
                            "title": "Production & Evaluation",
                            "summary": "Testing, scaling, and evaluation.",
                            "hours": half,
                            "outcome_ids": ["LO2"],
                            "topics": [{"title": "Evaluation", "subtopics": ["Metrics", "Monitoring"]}],
                            "cited_source_ids": [],
                        },
                    ]
                },
                tokens_in=120,
                tokens_out=150,
                latency_ms=50,
                model=model,
            )

        if "Stage: Weekly Schedule." in user_prompt:
            self.calls.append("schedule")
            weeks_count = max(1, self.duration_weeks - 1) if self.break_schedule_once else self.duration_weeks
            self.break_schedule_once = False
            return GroqResponse(
                content={
                    "schedule": [
                        {
                            "week": w,
                            "title": f"Week {w} Focus",
                            "topics": [f"Topic {w}"],
                            "activities": ["Lab"],
                            "readings": ["Guide"],
                            "outcome_ids": ["LO1" if w <= self.duration_weeks // 2 else "LO2"],
                            "assessment_due": "A1" if w == self.duration_weeks else None,
                        }
                        for w in range(1, weeks_count + 1)
                    ]
                },
                tokens_in=110,
                tokens_out=180,
                latency_ms=60,
                model=model,
            )

        if "Stage: Assessments, Exercises & Mini-Projects." in user_prompt:
            self.calls.append("assessments_projects")
            return GroqResponse(
                content={
                    "assessments": [
                        {
                            "id": "A1",
                            "type": "project",
                            "title": "Capstone Project",
                            "description": "End-to-end implementation.",
                            "weight": 100,
                            "outcome_ids": ["LO1", "LO2"],
                            "rubric_criteria": ["Correctness", "Clarity"],
                        }
                    ],
                    "exercises_and_projects": [
                        {
                            "id": "EP1",
                            "kind": "project",
                            "title": "Mini Project",
                            "description": "Build and evaluate a prototype.",
                            "deliverables": ["Repo", "Report"],
                            "skills_practised": ["Design", "Testing"],
                            "unit_ids": ["U1", "U2"],
                            "estimated_hours": 6,
                        }
                    ],
                },
                tokens_in=90,
                tokens_out=130,
                latency_ms=45,
                model=model,
            )

        if "Stage: Industry Skills & Recommended Resources." in user_prompt:
            self.calls.append("skills_resources")
            return GroqResponse(
                content={
                    "skills": [
                        {
                            "name": "System Architecture",
                            "why_it_matters": "Essential for scalable engineering.",
                            "unit_ids": ["U1"],
                            "source_id": None,
                            "is_model_suggestion": True,
                        }
                    ],
                    "resources": [
                        {
                            "title": "Official Documentation",
                            "type": "documentation",
                            "link": "https://example.com/docs",
                            "library_source_id": None,
                            "unit_ids": ["U1", "U2"],
                            "is_model_suggestion": True,
                        }
                    ],
                },
                tokens_in=80,
                tokens_out=90,
                latency_ms=35,
                model=model,
            )

        if "Stage: Repair Consistency Issues." in user_prompt:
            self.calls.append("repair")
            # Return a fixed curriculum with exact duration_weeks
            return GroqResponse(
                content={
                    "overview": {
                        "title": "Sample Course",
                        "description": "Comprehensive hands-on course.",
                        "prerequisites": ["Basic programming"],
                        "target_audience": "Software engineers",
                        "delivery_mode": "Hybrid",
                        "duration_weeks": self.duration_weeks,
                        "hours_per_week": self.hours_per_week,
                        "total_hours": total_hours,
                        "notes": [],
                    },
                    "outcomes": [
                        {"id": "LO1", "statement": "Design modular systems", "bloom_level": "create"},
                        {"id": "LO2", "statement": "Evaluate system performance", "bloom_level": "evaluate"},
                    ],
                    "units": [
                        {
                            "id": "U1",
                            "title": "Core Foundations",
                            "summary": "Core architecture.",
                            "hours": max(1.0, total_hours / 2),
                            "outcome_ids": ["LO1"],
                            "topics": [{"title": "Foundations", "subtopics": ["Setup"]}],
                            "cited_source_ids": [],
                        },
                        {
                            "id": "U2",
                            "title": "Evaluation",
                            "summary": "Metrics.",
                            "hours": max(1.0, total_hours / 2),
                            "outcome_ids": ["LO2"],
                            "topics": [{"title": "Evaluation", "subtopics": ["Metrics"]}],
                            "cited_source_ids": [],
                        },
                    ],
                    "schedule": [
                        {
                            "week": w,
                            "title": f"Week {w}",
                            "topics": [f"Topic {w}"],
                            "activities": ["Lab"],
                            "readings": [],
                            "outcome_ids": ["LO1"],
                            "assessment_due": None,
                        }
                        for w in range(1, self.duration_weeks + 1)
                    ],
                    "assessments": [
                        {
                            "id": "A1",
                            "type": "project",
                            "title": "Capstone",
                            "description": "Final project.",
                            "weight": 100,
                            "outcome_ids": ["LO1", "LO2"],
                            "rubric_criteria": ["Quality"],
                        }
                    ],
                    "exercises_and_projects": [],
                    "skills": [],
                    "resources": [],
                },
                tokens_in=150,
                tokens_out=200,
                latency_ms=70,
                model=model,
            )

        raise AssertionError(f"Unexpected prompt: {user_prompt[:120]}")


def test_consistency_validator_detects_errors() -> None:
    content = CurriculumContent.model_validate(
        {
            "overview": {
                "title": "Test",
                "description": "Desc",
                "target_audience": "Devs",
                "duration_weeks": 4,
                "hours_per_week": 5,
                "total_hours": 20,
            },
            "outcomes": [
                {"id": "LO1", "statement": "Build APIs", "bloom_level": "create"},
                {"id": "LO2", "statement": "Test APIs", "bloom_level": "evaluate"},
            ],
            "units": [
                {
                    "id": "U1",
                    "title": "APIs",
                    "summary": "Summary",
                    "hours": 20,
                    "outcome_ids": ["LO1"],
                    "topics": [],
                }
            ],
            "schedule": [
                {"week": 1, "title": "W1"},
                {"week": 2, "title": "W2"},
            ],
            "assessments": [
                {
                    "id": "A1",
                    "title": "Quiz",
                    "description": "Q",
                    "weight": 100,
                    "outcome_ids": ["LO1"],
                }
            ],
        }
    )
    report = check_curriculum_consistency(content, expected_weeks=4, expected_hours_per_week=5)
    assert not report.valid
    messages = " ".join(i.message for i in report.issues)
    assert "expected 4" in messages
    assert "LO2" in messages


def test_generation_pipeline_and_sse_with_repair() -> None:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    mock_groq = MockGroqClient(duration_weeks=6, hours_per_week=4, break_schedule_once=True)

    app = create_app()

    def _override_db():
        with TestingSessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_groq_client] = lambda: mock_groq
    app.dependency_overrides[get_session_factory] = lambda: TestingSessionLocal

    fixtures_path = Path(__file__).parent / "fixtures" / "sample_courses.json"
    sample_courses: list[dict[str, Any]] = json.loads(fixtures_path.read_text(encoding="utf-8"))
    course_input = sample_courses[4]  # 6-week course

    with TestClient(app) as client:
        reg = client.post(
            "/api/v1/auth/register",
            json={"email": "gen@example.com", "password": "Password123!", "name": "Gen User"},
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        c_res = client.post("/api/v1/courses", json=course_input, headers=headers)
        assert c_res.status_code == 201
        course_id = c_res.json()["id"]

        g_res = client.post(f"/api/v1/courses/{course_id}/generate", headers=headers)
        assert g_res.status_code == 202
        run_id = g_res.json()["run_id"]

        # Poll briefly until background task finishes
        for _ in range(50):
            s_res = client.get(f"/api/v1/runs/{run_id}", headers=headers)
            if s_res.json()["status"] in {"completed", "failed"}:
                break
            asyncio.run(asyncio.sleep(0.05))

        run_data = s_res.json()
        assert run_data["status"] == "completed"
        assert run_data["version_id"] is not None
        assert "repair" in mock_groq.calls

        # SSE endpoint emits completed event
        sse_res = client.get(f"/api/v1/runs/{run_id}/events", headers=headers)
        assert sse_res.status_code == 200
        assert "completed" in sse_res.text

        # Verify persisted version passes consistency checks
        with TestingSessionLocal() as db:
            ver = db.scalar(select(CurriculumVersion).where(CurriculumVersion.id == run_data["version_id"]))
            assert ver is not None
            parsed = CurriculumContent.model_validate(ver.content_json)
            report = check_curriculum_consistency(
                parsed,
                expected_weeks=course_input["duration_weeks"],
                expected_hours_per_week=course_input["hours_per_week"],
            )
            assert report.valid
            assert len(parsed.schedule) == course_input["duration_weeks"]

    Base.metadata.drop_all(bind=engine)

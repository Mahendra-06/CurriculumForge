from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.generation import get_groq_client
from app.core.database import get_db
from app.main import create_app
from app.services.groq_client import GroqResponse


def _sample_curriculum(description: str = "Initial description", weeks: int = 4) -> dict:
    return {
        "overview": {
            "title": "Test Course",
            "description": description,
            "prerequisites": [],
            "target_audience": "Developers",
            "delivery_mode": "Online",
            "duration_weeks": weeks,
            "hours_per_week": 5,
            "total_hours": weeks * 5,
            "notes": [],
        },
        "outcomes": [
            {"id": "LO1", "statement": "Build reliable APIs", "bloom_level": "create"},
        ],
        "units": [
            {
                "id": "U1",
                "title": "API Foundations",
                "summary": "REST and validation.",
                "hours": weeks * 5,
                "outcome_ids": ["LO1"],
                "topics": [{"title": "Routing", "subtopics": ["FastAPI"]}],
                "cited_source_ids": [],
            }
        ],
        "schedule": [
            {
                "week": w,
                "title": f"Week {w}",
                "topics": ["Routing"],
                "activities": ["Lab"],
                "readings": [],
                "outcome_ids": ["LO1"],
                "assessment_due": "A1" if w == weeks else None,
            }
            for w in range(1, weeks + 1)
        ],
        "assessments": [
            {
                "id": "A1",
                "type": "project",
                "title": "API Project",
                "description": "Build a service.",
                "weight": 100,
                "outcome_ids": ["LO1"],
                "rubric_criteria": ["Tests"],
            }
        ],
        "exercises_and_projects": [],
        "skills": [],
        "resources": [],
    }


class MockRegenGroq:
    async def chat_json(self, **kwargs) -> GroqResponse:
        return GroqResponse(
            content=_sample_curriculum(description="Regenerated with practical labs"),
            tokens_in=50,
            tokens_out=60,
            latency_ms=25,
            model=kwargs.get("model", "mock-model"),
        )


def test_edit_regenerate_restore_and_feedback(db_session: Session) -> None:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_groq_client] = lambda: MockRegenGroq()

    with TestClient(app) as client:
        reg = client.post(
            "/api/v1/auth/register",
            json={"email": "ed@example.com", "password": "Password123!", "name": "Editor"},
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        c_res = client.post(
            "/api/v1/courses",
            json={
                "title": "Test Course",
                "level": "beginner",
                "duration_weeks": 4,
                "hours_per_week": 5,
                "audience": "Developers",
                "objectives": ["Build APIs"],
                "industry_focus": "Web",
            },
            headers=headers,
        )
        course_id = c_res.json()["id"]

        # Version 1: inline edit
        v1 = client.put(
            f"/api/v1/courses/{course_id}/versions",
            json={"content_json": _sample_curriculum("Version 1 description")},
            headers=headers,
        )
        assert v1.status_code == 200
        assert v1.json()["version_no"] == 1
        assert v1.json()["consistency"]["valid"] is True

        # Version 2: section regeneration
        v2 = client.post(
            f"/api/v1/courses/{course_id}/regenerate",
            json={"target_section": "unit", "target_id": "U1", "instruction": "More practical"},
            headers=headers,
        )
        assert v2.status_code == 200
        assert v2.json()["version_no"] == 2
        assert v2.json()["source"] == "regenerated"

        # Version 3: restore version 1
        v3 = client.post(f"/api/v1/courses/{course_id}/versions/1/restore", headers=headers)
        assert v3.status_code == 200
        assert v3.json()["version_no"] == 3
        assert v3.json()["source"] == "restored"
        assert v3.json()["content_json"]["overview"]["description"] == "Version 1 description"

        # List versions
        v_list = client.get(f"/api/v1/courses/{course_id}/versions", headers=headers)
        assert v_list.status_code == 200
        assert len(v_list.json()) == 3

        # Feedback
        fb = client.post(
            "/api/v1/feedback",
            json={"version_id": v3.json()["id"], "rating": 5, "comment": "Very clear!"},
            headers=headers,
        )
        assert fb.status_code == 201
        assert fb.json()["rating"] == 5

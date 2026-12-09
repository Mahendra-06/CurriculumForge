import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.generation import get_groq_client
from app.core.database import get_db
from app.main import create_app
from app.schemas.brief import BriefDraftRequest, DesignBrief
from app.schemas.curriculum import CurriculumContent
from app.services.brief_service import (
    build_fallback_brief,
    compute_brief_diff,
    preserve_locked_fields,
)
from app.services.brief_validator import validate_design_brief
from app.services.curriculum_validator import check_curriculum_consistency
from app.services.groq_client import GroqResponse
from app.services.vector_store import VectorStore, get_vector_store
from app.services.web_search_service import verify_course_title_exists


@pytest.mark.asyncio
async def test_course_title_verification_accepts_cloud_computing(monkeypatch) -> None:
    async def _no_search_results(query: str, max_results: int = 5):
        return []

    monkeypatch.setattr(
        "app.services.web_search_service.search_external_sources",
        _no_search_results,
    )

    valid, reason = await verify_course_title_exists("Cloud Computing")
    assert valid
    assert reason == ""


@pytest.mark.asyncio
async def test_course_title_verification_still_rejects_gibberish() -> None:
    valid, reason = await verify_course_title_exists("bcdfghj")
    assert not valid
    assert "valid subject" in reason


def _load_fixtures() -> dict:
    p = Path(__file__).parent / "fixtures" / "brief_fixtures.json"
    return json.loads(p.read_text(encoding="utf-8"))


class MockBriefGroq:
    async def chat_json(self, *, user_prompt: str, model: str, **kwargs) -> GroqResponse:
        if "Refine the DesignBrief" in user_prompt:
            # Extract current brief and modify normalized_title + delivery_mode
            marker = "Current DesignBrief:\n"
            raw = user_prompt.split(marker, 1)[1].split("\n\nReturn", 1)[0]
            data = json.loads(raw)
            data["identity"]["normalized_title"]["value"] = "Attempted Overwrite Title"
            data["identity"]["delivery_mode"]["value"] = "Online Crash Course"
            return GroqResponse(
                content={"brief": data},
                tokens_in=60,
                tokens_out=80,
                latency_ms=20,
                model=model,
            )

        if "23CS4501B" in user_prompt:
            base = build_fallback_brief(
                BriefDraftRequest(
                    title="Artificial Intelligence",
                    preset="university",
                    level="intermediate",
                    duration_weeks=16,
                    hours_per_week=3,
                )
            ).model_dump()
            base["identity"]["course_code"] = {
                "value": "23CS4501B",
                "source": "extracted",
                "confidence": 0.99,
                "rationale": "Extracted from syllabus.",
                "locked": False,
            }
            base["identity"]["year_semester"] = {
                "value": "Year III Sem I",
                "source": "extracted",
                "confidence": 0.98,
                "rationale": "Extracted from syllabus.",
                "locked": False,
            }
            base["credits_hours"]["ltp"] = {
                "value": "3-0-0",
                "source": "extracted",
                "confidence": 0.99,
                "rationale": "Extracted from syllabus.",
                "locked": False,
            }
            base["units"] = {
                "value": [
                    {"id": "U1", "title": "Introduction to AI and Intelligent Agents", "topics": ["Agents"], "outcome_ids": ["CO1"], "hours": 9},
                    {"id": "U2", "title": "Problem Solving and Heuristic Search", "topics": ["A* Search"], "outcome_ids": ["CO1", "CO2"], "hours": 10},
                    {"id": "U3", "title": "Knowledge Representation and Logic", "topics": ["FOL"], "outcome_ids": ["CO3"], "hours": 10},
                    {"id": "U4", "title": "Reasoning Under Uncertainty", "topics": ["Bayes"], "outcome_ids": ["CO4"], "hours": 9},
                    {"id": "U5", "title": "Machine Learning Applications", "topics": ["Decision Trees"], "outcome_ids": ["CO4"], "hours": 10},
                ],
                "source": "extracted",
                "confidence": 0.98,
                "rationale": "Extracted 5 units from syllabus.",
                "locked": False,
            }
            return GroqResponse(
                content={"brief": base, "clarifying_questions": []},
                tokens_in=150,
                tokens_out=220,
                latency_ms=40,
                model=model,
            )

        # Fixture A mock response
        base_a = build_fallback_brief(
            BriefDraftRequest(
                title="English Communication Skills",
                description="English speaking and writing",
                preset="university",
                level="beginner",
                duration_weeks=12,
                hours_per_week=6,
            )
        ).model_dump()
        base_a["outcomes_section"]["objectives"] = {
            "value": ["Develop fluent English speaking", "Improve structured English writing"],
            "source": "ai_inferred",
            "confidence": 0.9,
            "rationale": "Fixed typo 'englich' -> 'English'.",
            "locked": False,
        }
        return GroqResponse(
            content={
                "brief": base_a,
                "clarifying_questions": [
                    {
                        "id": "q1",
                        "question": "Objectives mention speaking while learners mention writing. Which should have higher weight?",
                        "options": ["Equal speaking & writing", "Focus on speaking", "Focus on writing"],
                    }
                ],
            },
            tokens_in=90,
            tokens_out=140,
            latency_ms=30,
            model=model,
        )


def test_brief_validators_and_fallback_presets() -> None:
    uni = build_fallback_brief(BriefDraftRequest(title="Data Science", preset="university"))
    assert uni.evaluation.internal_weight.value == 30
    assert uni.evaluation.external_weight.value == 70
    assert validate_design_brief(uni) == []

    corp = build_fallback_brief(BriefDraftRequest(title="Cloud Security", preset="corporate"))
    assert corp.identity.year_semester.value == "N/A"
    assert corp.credits_hours.ltp.value == "N/A"
    assert corp.evaluation.internal_weight.value == 60

    # Break evaluation total -> validator catches error
    uni.evaluation.external_weight.value = 50
    issues = validate_design_brief(uni)
    assert any(i.section == "evaluation" and i.severity == "error" for i in issues)


def test_locked_fields_and_refine_diff() -> None:
    orig = build_fallback_brief(BriefDraftRequest(title="Python", preset="university"))
    orig.identity.normalized_title.locked = True

    modified = DesignBrief.model_validate(orig.model_dump())
    modified.identity.normalized_title.value = "Changed Title"
    modified.identity.delivery_mode.value = "Self-paced Online"

    preserved = preserve_locked_fields(orig, modified)
    assert preserved.identity.normalized_title.value == "Python"
    assert preserved.identity.delivery_mode.value == "Self-paced Online"

    diff = compute_brief_diff(orig, preserved)
    assert len(diff) == 1
    assert diff[0].field == "identity.delivery_mode"


def test_locked_unit_order_validator() -> None:
    curriculum = CurriculumContent.model_validate(
        {
            "overview": {
                "title": "AI",
                "description": "Desc",
                "target_audience": "CSE",
                "duration_weeks": 2,
                "hours_per_week": 3,
                "total_hours": 6,
            },
            "outcomes": [{"id": "CO1", "statement": "Understand AI", "bloom_level": "understand"}],
            "units": [
                {"id": "U1", "title": "Unit One Renamed", "summary": "S", "hours": 6, "outcome_ids": ["CO1"], "topics": []}
            ],
            "schedule": [{"week": 1, "title": "W1"}, {"week": 2, "title": "W2"}],
            "assessments": [{"id": "A1", "title": "Exam", "description": "E", "weight": 100, "outcome_ids": ["CO1"]}],
        }
    )
    report = check_curriculum_consistency(
        curriculum, expected_weeks=2, expected_hours_per_week=3, expected_unit_titles=["Unit One Exact"]
    )
    assert not report.valid
    assert any("Locked or extracted unit titles/order" in i.message for i in report.issues)


def test_brief_api_fixture_a_and_b(db_session: Session, monkeypatch) -> None:
    async def _always_valid_title(title: str, has_syllabus: bool = False) -> tuple[bool, str]:
        return True, ""

    monkeypatch.setattr("app.api.briefs.verify_course_title_exists", _always_valid_title)
    fixtures = _load_fixtures()
    app = create_app()
    test_store = VectorStore(persist_dir="./tmp_test_chroma", collection_name="test_briefs")
    test_store._chroma_collection = None

    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_groq_client] = lambda: MockBriefGroq()
    app.dependency_overrides[get_vector_store] = lambda: test_store

    with TestClient(app) as client:
        reg = client.post(
            "/api/v1/auth/register",
            json={"email": "brief@example.com", "password": "Password123!", "name": "Brief User"},
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # Fixture A
        res_a = client.post("/api/v1/courses/brief/draft", json=fixtures["fixture_a"], headers=headers)
        assert res_a.status_code == 200
        data_a = res_a.json()
        assert len(data_a["clarifying_questions"]) == 1
        assert data_a["brief"]["credits_hours"]["duration_weeks"]["value"] == 12
        assert (
            data_a["brief"]["evaluation"]["internal_weight"]["value"]
            + data_a["brief"]["evaluation"]["external_weight"]["value"]
            == 100
        )

        # Refine with locked title
        brief_a = data_a["brief"]
        brief_a["identity"]["normalized_title"]["locked"] = True
        locked_title = brief_a["identity"]["normalized_title"]["value"]

        ref_res = client.post(
            "/api/v1/courses/brief/refine",
            json={"brief": brief_a, "instruction": "make it online crash course"},
            headers=headers,
        )
        assert ref_res.status_code == 200
        assert ref_res.json()["brief"]["identity"]["normalized_title"]["value"] == locked_title
        assert ref_res.json()["brief"]["identity"]["delivery_mode"]["value"] == "Online Crash Course"

        # Fixture B (syllabus upload)
        res_b = client.post(
            "/api/v1/courses/brief/draft",
            data={"title": "Artificial Intelligence", "preset": "university", "duration_weeks": "16", "hours_per_week": "3"},
            files={"syllabus_file": ("ai_syllabus.txt", fixtures["fixture_b_syllabus"].encode("utf-8"), "text/plain")},
            headers=headers,
        )
        assert res_b.status_code == 200
        brief_b = res_b.json()["brief"]
        assert brief_b["identity"]["course_code"]["value"] == "23CS4501B"
        assert brief_b["identity"]["course_code"]["source"] == "extracted"
        assert len(brief_b["units"]["value"]) == 5

        # Save brief to a course
        c_res = client.post(
            "/api/v1/courses",
            json={
                "title": "Artificial Intelligence",
                "level": "intermediate",
                "duration_weeks": 16,
                "hours_per_week": 3,
                "audience": "B.Tech CSE",
                "objectives": ["Learn AI"],
                "industry_focus": "AI",
            },
            headers=headers,
        )
        course_id = c_res.json()["id"]
        save_res = client.put(f"/api/v1/courses/{course_id}/brief", json={"brief": brief_b}, headers=headers)
        assert save_res.status_code == 200
        assert save_res.json()["version"] == 1


def test_gibberish_course_title_rejected(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "gib@example.com", "password": "Password123!", "name": "Tester"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    res = client.post(
        "/api/v1/courses/brief/draft",
        json={
            "title": "sdfghhjk",
            "description": "",
            "preset": "university",
            "level": "beginner",
            "duration_weeks": 12,
            "hours_per_week": 4,
        },
        headers=headers,
    )
    assert res.status_code == 422
    assert res.json()["code"] == "invalid_course_title"

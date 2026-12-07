"""Evaluate DesignBrief quality metrics across sample inputs and fixtures."""

import asyncio
import json
from pathlib import Path

from app.schemas.brief import BriefDraftRequest
from app.services.brief_service import draft_design_brief
from app.services.brief_validator import validate_design_brief
from app.services.groq_client import GroqClient


def _count_fields(brief_dict: dict) -> tuple[int, int]:
    total = 0
    filled = 0
    for card in ("identity", "credits_hours", "learners", "outcomes_section", "evaluation"):
        for field in brief_dict[card].values():
            total += 1
            if field["value"] not in (None, "", []):
                filled += 1
    for top in ("units", "resources"):
        total += 1
        if brief_dict[top]["value"]:
            filled += 1
    return filled, total


async def main() -> None:
    fixtures_dir = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
    sample_courses = json.loads((fixtures_dir / "sample_courses.json").read_text(encoding="utf-8"))
    brief_fixtures = json.loads((fixtures_dir / "brief_fixtures.json").read_text(encoding="utf-8"))

    inputs = [BriefDraftRequest(**brief_fixtures["fixture_a"])]
    for c in sample_courses:
        inputs.append(
            BriefDraftRequest(
                title=c["title"],
                description="; ".join(c["objectives"]),
                level=c["level"],
                duration_weeks=c["duration_weeks"],
                hours_per_week=c["hours_per_week"],
            )
        )

    client = GroqClient()
    results = []
    for req in inputs:
        resp = await draft_design_brief(req=req, groq_client=client, retrieved_chunks=[])
        filled, total = _count_fields(resp.brief.model_dump())
        issues = validate_design_brief(resp.brief)
        has_errors = any(i.severity == "error" for i in issues)
        results.append(
            {
                "title": req.title,
                "fill_rate": round(filled / total, 2),
                "consistent": not has_errors,
                "fallback_used": resp.fallback_used,
                "latency_ms": resp.latency_ms,
            }
        )

    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    asyncio.run(main())

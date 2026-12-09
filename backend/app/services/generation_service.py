import asyncio
import logging
import time
from collections import defaultdict
from collections.abc import Callable
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.prompts.curriculum_prompts import (
    PROMPT_VERSION,
    SYSTEM_GUARDRAIL,
    build_assessments_projects_prompt,
    build_overview_outcomes_prompt,
    build_repair_prompt,
    build_schedule_prompt,
    build_skills_resources_prompt,
    build_units_prompt,
)
from app.schemas.curriculum import CurriculumContent
from app.services.curriculum_validator import check_curriculum_consistency
from app.services.groq_client import GroqClient
from app.services.metrics import (
    CURRICULUM_GENERATION_LATENCY_SECONDS,
    CURRICULUM_GENERATIONS_TOTAL,
    LLM_TOKENS_TOTAL,
)
from app.services.mlflow_tracker import log_generation_run

logger = logging.getLogger(__name__)

# In-memory event queues for active SSE streams: run_id -> list of subscriber queues
_run_subscribers: dict[str, list[asyncio.Queue[dict[str, Any]]]] = defaultdict(list)
_cancelled_runs: set[str] = set()
_background_tasks: set[asyncio.Task[Any]] = set()


def subscribe_run(run_id: str) -> asyncio.Queue[dict[str, Any]]:
    queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    _run_subscribers[run_id].append(queue)
    return queue


def unsubscribe_run(run_id: str, queue: asyncio.Queue[dict[str, Any]]) -> None:
    subs = _run_subscribers.get(run_id)
    if subs and queue in subs:
        subs.remove(queue)
    if subs is not None and len(subs) == 0:
        _run_subscribers.pop(run_id, None)


def request_cancel_run(run_id: str) -> None:
    _cancelled_runs.add(run_id)


async def _publish_event(run_id: str, event: dict[str, Any]) -> None:
    for queue in list(_run_subscribers.get(run_id, [])):
        await queue.put(event)


def _course_to_prompt_dict(course: Any) -> dict[str, Any]:
    return {
        "title": course.title,
        "level": course.level,
        "duration_weeks": course.duration_weeks,
        "hours_per_week": course.hours_per_week,
        "audience": course.audience,
        "objectives": list(course.objectives or []),
        "industry_focus": course.industry_focus,
    }


def schedule_generation_run(
    *,
    run_id: str,
    course_id: str,
    user_id: str,
    groq_client: GroqClient | None = None,
    session_factory: sessionmaker[Session] = SessionLocal,
    retrieval_fn: Callable[[Session, dict[str, Any]], list[dict[str, Any]]] | None = None,
) -> asyncio.Task[Any]:
    """Launch the async generation pipeline in the background and track its task."""
    task = asyncio.create_task(
        run_generation_pipeline(
            run_id=run_id,
            course_id=course_id,
            user_id=user_id,
            groq_client=groq_client or GroqClient(),
            session_factory=session_factory,
            retrieval_fn=retrieval_fn,
        )
    )
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)
    return task


def _extract_brief_constraints(brief_json: dict[str, Any] | None) -> dict[str, Any]:
    """Extract binding constraints, locked/extracted units, and AI-inferred assumptions."""
    if not brief_json:
        return {
            "assumptions": [],
            "locked_unit_titles": None,
            "brief_summary": None,
            "educator_resources": [],
        }

    assumptions: list[str] = []
    for card_name in ("identity", "credits_hours", "learners", "outcomes_section", "evaluation"):
        card = brief_json.get(card_name) or {}
        for field_name, field_obj in card.items():
            if isinstance(field_obj, dict) and field_obj.get("source") == "ai_inferred":
                assumptions.append(f"{card_name}.{field_name}: {field_obj.get('value')}")

    units_field = brief_json.get("units") or {}
    locked_unit_titles: list[str] | None = None
    if units_field.get("locked") or units_field.get("source") == "extracted":
        locked_unit_titles = [u["title"] for u in units_field.get("value", []) if u.get("title")]

    educator_resources = [
        r
        for r in (brief_json.get("resources") or {}).get("value", [])
        if r.get("source_type") == "provided_by_educator"
    ]

    compact_brief = {
        "preset": brief_json.get("preset"),
        "course_code": (brief_json.get("identity") or {}).get("course_code", {}).get("value"),
        "programme": (brief_json.get("identity") or {}).get("programme", {}).get("value"),
        "prerequisites": (brief_json.get("learners") or {}).get("prerequisites", {}).get("value", []),
        "target_skills": (brief_json.get("outcomes_section") or {}).get("target_skills", {}).get("value", []),
        "standards_alignment": (brief_json.get("outcomes_section") or {}).get("standards_alignment", {}).get("value", []),
        "unit_skeleton": units_field.get("value", []),
        "unit_count": len(units_field.get("value", [])),
        "units_locked": bool(locked_unit_titles),
        "evaluation": {
            "internal_weight": (brief_json.get("evaluation") or {}).get("internal_weight", {}).get("value"),
            "external_weight": (brief_json.get("evaluation") or {}).get("external_weight", {}).get("value"),
        },
    }

    return {
        "assumptions": assumptions,
        "locked_unit_titles": locked_unit_titles,
        "brief_summary": compact_brief,
        "educator_resources": educator_resources,
    }


async def run_generation_pipeline(
    *,
    run_id: str,
    course_id: str,
    user_id: str,
    groq_client: GroqClient,
    session_factory: sessionmaker[Session] = SessionLocal,
    retrieval_fn: Callable[[Session, dict[str, Any]], list[dict[str, Any]]] | None = None,
) -> None:
    """Execute the staged curriculum generation pipeline and persist the result."""
    from app.models import Course, CourseBrief, CurriculumVersion, GenerationRun

    settings = get_settings()
    fast_model = settings.groq_fast_model
    strong_model = settings.groq_strong_model

    total_tokens_in = 0
    total_tokens_out = 0
    pipeline_start = time.perf_counter()

    def _update_run(stage: str, status: str, error: str | None = None, version_id: str | None = None) -> None:
        with session_factory() as db:
            run = db.get(GenerationRun, run_id)
            if run is None:
                return
            run.stage = stage
            run.status = status
            run.tokens_in = total_tokens_in
            run.tokens_out = total_tokens_out
            run.latency_ms = int((time.perf_counter() - pipeline_start) * 1000)
            if error is not None:
                run.error = error
            if version_id is not None:
                run.version_id = version_id
            db.commit()

    async def _check_cancelled() -> bool:
        if run_id in _cancelled_runs:
            _cancelled_runs.discard(run_id)
            _update_run("cancelled", "cancelled")
            await _publish_event(run_id, {"event": "cancelled", "stage": "cancelled"})
            return True
        return False

    try:
        with session_factory() as db:
            course = db.get(Course, course_id)
            if course is None:
                _update_run("failed", "failed", error="Course not found")
                await _publish_event(run_id, {"event": "failed", "error": "Course not found"})
                return
            course_data = _course_to_prompt_dict(course)
            latest_brief = db.scalar(
                select(CourseBrief)
                .where(CourseBrief.course_id == course_id)
                .order_by(CourseBrief.version.desc())
            )
            brief_constraints = _extract_brief_constraints(latest_brief.brief_json if latest_brief else None)
            if brief_constraints["brief_summary"]:
                course_data["design_brief"] = brief_constraints["brief_summary"]
            course.status = "generating"
            db.commit()

        # Stage 1: Overview & Outcomes
        if await _check_cancelled():
            return
        _update_run("overview_outcomes", "running")
        await _publish_event(
            run_id,
            {"event": "stage", "stage": "overview_outcomes", "message": "Generating overview & outcomes..."},
        )
        res1 = await groq_client.chat_json(
            system_prompt=SYSTEM_GUARDRAIL,
            user_prompt=build_overview_outcomes_prompt(course_data),
            model=fast_model,
            temperature=0.2,
        )
        total_tokens_in += res1.tokens_in
        total_tokens_out += res1.tokens_out
        overview = res1.content["overview"]
        outcomes = res1.content["outcomes"]

        # Optional Hybrid RAG retrieval (local ChromaDB + live external web) before Units
        retrieved_chunks: list[dict[str, Any]] = []
        if retrieval_fn is not None:
            with session_factory() as db:
                retrieved_chunks = retrieval_fn(db, course_data)
        try:
            from app.services.web_search_service import search_external_sources

            brief_summary = course_data.get("design_brief") or {}
            standards_list = brief_summary.get("standards_alignment") or []
            standards_str = " ".join(str(s) for s in standards_list if s).strip() or "NEP 2020 ABET accreditation"

            web_query = f"{course_data.get('title', '')} {course_data.get('industry_focus', '')} industry skills syllabus".strip()
            accred_query = f"{course_data.get('title', '')} {standards_str} accreditation outcomes competencies".strip()

            web_hits = await search_external_sources(web_query, max_results=4)
            accred_hits = await search_external_sources(accred_query, max_results=3)
            seen_urls: set[str] = set()
            for w in web_hits + accred_hits:
                url = w.get("url", "")
                if url and url in seen_urls:
                    continue
                if url:
                    seen_urls.add(url)
                retrieved_chunks.append(
                    {
                        "source_id": w["source_id"],
                        "document_title": w["title"],
                        "url": url,
                        "text": f"[{w['title']} ({url})] {w['snippet']}",
                    }
                )
        except Exception:
            pass

        # Stage 2: Units & Topics
        if await _check_cancelled():
            return
        _update_run("units", "running")
        await _publish_event(
            run_id,
            {"event": "stage", "stage": "units", "message": "Designing units and topics..."},
        )
        res2 = await groq_client.chat_json(
            system_prompt=SYSTEM_GUARDRAIL,
            user_prompt=build_units_prompt(course_data, outcomes, retrieved_chunks or None),
            model=fast_model,
            temperature=0.2,
        )
        total_tokens_in += res2.tokens_in
        total_tokens_out += res2.tokens_out
        units = res2.content["units"]

        # Stage 3: Weekly Schedule
        if await _check_cancelled():
            return
        _update_run("schedule", "running")
        await _publish_event(
            run_id,
            {"event": "stage", "stage": "schedule", "message": "Building weekly schedule..."},
        )
        res3 = await groq_client.chat_json(
            system_prompt=SYSTEM_GUARDRAIL,
            user_prompt=build_schedule_prompt(course_data, outcomes, units),
            model=strong_model,
            temperature=0.2,
        )
        total_tokens_in += res3.tokens_in
        total_tokens_out += res3.tokens_out
        schedule = res3.content["schedule"]

        # Stage 4: Assessments & Projects
        if await _check_cancelled():
            return
        _update_run("assessments_projects", "running")
        await _publish_event(
            run_id,
            {
                "event": "stage",
                "stage": "assessments_projects",
                "message": "Creating assessments, exercises & projects...",
            },
        )
        res4 = await groq_client.chat_json(
            system_prompt=SYSTEM_GUARDRAIL,
            user_prompt=build_assessments_projects_prompt(course_data, outcomes, units),
            model=fast_model,
            temperature=0.35,
        )
        total_tokens_in += res4.tokens_in
        total_tokens_out += res4.tokens_out
        assessments = res4.content["assessments"]
        exercises_and_projects = res4.content.get("exercises_and_projects", [])

        # Stage 5: Skills & Resources
        if await _check_cancelled():
            return
        _update_run("skills_resources", "running")
        await _publish_event(
            run_id,
            {
                "event": "stage",
                "stage": "skills_resources",
                "message": "Mapping industry skills & resources...",
            },
        )
        res5 = await groq_client.chat_json(
            system_prompt=SYSTEM_GUARDRAIL,
            user_prompt=build_skills_resources_prompt(course_data, units, retrieved_chunks or None),
            model=fast_model,
            temperature=0.25,
        )
        total_tokens_in += res5.tokens_in
        total_tokens_out += res5.tokens_out
        skills = res5.content.get("skills", [])
        resources = res5.content.get("resources", [])

        assembled: dict[str, Any] = {
            "overview": overview,
            "outcomes": outcomes,
            "units": units,
            "schedule": schedule,
            "assessments": assessments,
            "exercises_and_projects": exercises_and_projects,
            "skills": skills,
            "resources": resources,
        }

        # Stage 6: Validate & Repair
        if await _check_cancelled():
            return
        _update_run("validate_repair", "running")
        await _publish_event(
            run_id,
            {
                "event": "stage",
                "stage": "validate_repair",
                "message": "Validating and repairing structure...",
            },
        )

        curriculum = CurriculumContent.model_validate(assembled)
        # Ensure AI-inferred assumptions and educator-provided resources are preserved
        if brief_constraints["assumptions"]:
            existing_notes = set(curriculum.overview.notes)
            for note in brief_constraints["assumptions"]:
                label = f"AI-inferred assumption — {note}"
                if label not in existing_notes:
                    curriculum.overview.notes.append(label)

        if brief_constraints["educator_resources"]:
            existing_res_titles = {r.title.strip().lower() for r in curriculum.resources}
            from app.schemas.curriculum import LearningResource

            for ed_res in brief_constraints["educator_resources"]:
                if ed_res["title"].strip().lower() not in existing_res_titles:
                    curriculum.resources.insert(
                        0,
                        LearningResource(
                            title=f"{ed_res['title']} (provided by educator)",
                            type="book" if ed_res.get("kind") == "textbook" else "documentation",
                            link=ed_res.get("author_or_url") or None,
                            library_source_id=ed_res.get("library_source_id"),
                            unit_ids=[curriculum.units[0].id] if curriculum.units else [],
                            is_model_suggestion=False,
                        ),
                    )

        report = check_curriculum_consistency(
            curriculum,
            expected_weeks=course_data["duration_weeks"],
            expected_hours_per_week=course_data["hours_per_week"],
            expected_unit_titles=brief_constraints["locked_unit_titles"],
        )

        # Automatic Industry & Accreditation Gap Audit
        gap_issues: list[dict[str, Any]] = []
        brief_summary = course_data.get("design_brief") or {}
        target_skills = brief_summary.get("target_skills") or []
        units_blob = " ".join(
            f"{u.title} {u.summary} "
            + " ".join(f"{t.title} {' '.join(t.subtopics)}" for t in u.topics)
            for u in curriculum.units
        ).lower()
        missing_skills = [
            sk for sk in target_skills if isinstance(sk, str) and sk.strip() and sk.strip().lower() not in units_blob
        ]
        if missing_skills:
            gap_issues.append(
                {
                    "code": "industry_skill_gap",
                    "severity": "warning",
                    "message": f"Cover missing target industry skills in unit topics/subtopics: {', '.join(missing_skills)}",
                    "path": "units",
                }
            )
        if course_data.get("level") in {"intermediate", "advanced"}:
            has_higher_bloom = any(
                o.bloom_level in {"analyze", "evaluate", "create"} for o in curriculum.outcomes
            )
            if not has_higher_bloom:
                gap_issues.append(
                    {
                        "code": "bloom_imbalance",
                        "severity": "warning",
                        "message": "Include higher-order Bloom outcomes (analyze, evaluate, or create) for intermediate/advanced level.",
                        "path": "outcomes",
                    }
                )

        all_issues = [issue.model_dump() for issue in report.issues] + gap_issues
        if not report.valid or gap_issues:
            res_repair = await groq_client.chat_json(
                system_prompt=SYSTEM_GUARDRAIL,
                user_prompt=build_repair_prompt(
                    assembled,
                    all_issues,
                    expected_weeks=course_data["duration_weeks"],
                ),
                model=strong_model,
                temperature=0.1,
            )
            total_tokens_in += res_repair.tokens_in
            total_tokens_out += res_repair.tokens_out
            curriculum = CurriculumContent.model_validate(res_repair.content)

        # Save version atomically
        with session_factory() as db:
            max_ver = db.scalar(
                select(func.max(CurriculumVersion.version_no)).where(CurriculumVersion.course_id == course_id)
            )
            next_ver = (max_ver or 0) + 1
            version = CurriculumVersion(
                course_id=course_id,
                version_no=next_ver,
                content_json=curriculum.model_dump(),
                source="generated",
                model=strong_model,
                prompt_version=PROMPT_VERSION,
                created_by=user_id,
            )
            db.add(version)
            course_obj = db.get(Course, course_id)
            if course_obj is not None:
                course_obj.status = "ready"
            db.commit()
            db.refresh(version)
            version_id = version.id

        _update_run("completed", "completed", version_id=version_id)
        total_latency_ms = int((time.perf_counter() - pipeline_start) * 1000)
        CURRICULUM_GENERATIONS_TOTAL.labels(status="completed", level=course_data["level"]).inc()
        CURRICULUM_GENERATION_LATENCY_SECONDS.observe(total_latency_ms / 1000.0)
        LLM_TOKENS_TOTAL.labels(direction="in", model=strong_model).inc(total_tokens_in)
        LLM_TOKENS_TOTAL.labels(direction="out", model=strong_model).inc(total_tokens_out)
        log_generation_run(
            run_id=run_id,
            course_id=course_id,
            course_title=course_data["title"],
            level=course_data["level"],
            duration_weeks=course_data["duration_weeks"],
            model=strong_model,
            prompt_version=PROMPT_VERSION,
            tokens_in=total_tokens_in,
            tokens_out=total_tokens_out,
            latency_ms=total_latency_ms,
            consistency_valid=report.valid,
            issues_count=len(report.issues),
            status="completed",
            units_count=len(curriculum.units),
            outcomes_count=len(curriculum.outcomes),
        )
        await _publish_event(
            run_id,
            {
                "event": "completed",
                "stage": "completed",
                "version_id": version_id,
                "version_no": next_ver,
            },
        )
    except Exception as exc:
        logger.exception("Generation run %s failed", run_id)
        with session_factory() as db:
            course_obj = db.get(Course, course_id)
            if course_obj is not None and course_obj.status == "generating":
                course_obj.status = "draft"
                db.commit()
        _update_run("failed", "failed", error=str(exc))
        CURRICULUM_GENERATIONS_TOTAL.labels(status="failed", level="unknown").inc()
        log_generation_run(
            run_id=run_id,
            course_id=course_id,
            course_title="",
            level="unknown",
            duration_weeks=0,
            model=strong_model,
            prompt_version=PROMPT_VERSION,
            tokens_in=total_tokens_in,
            tokens_out=total_tokens_out,
            latency_ms=int((time.perf_counter() - pipeline_start) * 1000),
            consistency_valid=False,
            issues_count=1,
            status="failed",
        )
        await _publish_event(run_id, {"event": "failed", "stage": "failed", "error": str(exc)})

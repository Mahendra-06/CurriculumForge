import hashlib
import json
import time
from typing import Any

from app.core.config import get_settings
from app.prompts.brief_prompts import (
    BRIEF_PROMPT_VERSION,
    BRIEF_SYSTEM_GUARDRAIL,
    build_brief_draft_prompt,
    build_brief_refine_prompt,
)
from app.schemas.brief import (
    BriefDiffItem,
    BriefDraftRequest,
    BriefDraftResponse,
    BriefField,
    BriefRefineRequest,
    BriefRefineResponse,
    BriefResourceItem,
    ClarifyingQuestion,
    CourseIdentityCard,
    CreditsHoursCard,
    DesignBrief,
    EvaluationCard,
    LearnersCard,
    OutcomesCard,
    OutcomeSpec,
    UnitSkeletonItem,
)
from app.services.brief_validator import validate_design_brief
from app.services.groq_client import GroqClient
from app.services.metrics import BRIEF_DRAFTS_TOTAL, LLM_TOKENS_TOTAL
from app.services.mlflow_tracker import log_brief_draft_run

# In-memory cache for identical draft requests
_draft_cache: dict[str, BriefDraftResponse] = {}


def _cache_key(req: BriefDraftRequest) -> str:
    payload = json.dumps(req.model_dump(), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_fallback_brief(req: BriefDraftRequest) -> DesignBrief:
    """Deterministic fallback DesignBrief per preset so the educator is never blocked."""
    preset = req.preset
    total_hours = req.duration_weeks * req.hours_per_week
    is_uni = preset == "university"
    is_school = preset == "school"

    internal_w = 30 if is_uni else (40 if is_school else (80 if preset == "bootcamp" else 60))
    external_w = 100 - internal_w
    teaching_weeks = max(1, req.duration_weeks - (2 if is_uni and req.duration_weeks >= 6 else 0))
    exam_weeks = req.duration_weeks - teaching_weeks

    title_clean = " ".join(req.title.strip().split())
    objectives = (
        [req.description.strip()]
        if req.description.strip()
        else [f"Master core concepts and practical workflows in {title_clean}"]
    )

    outcomes = [
        OutcomeSpec(id="CO1", statement=f"Explain foundational principles of {title_clean}", bloom_level="understand"),
        OutcomeSpec(id="CO2", statement=f"Apply core techniques in {title_clean} to practical problems", bloom_level="apply"),
        OutcomeSpec(id="CO3", statement=f"Analyze trade-offs and debug solutions in {title_clean}", bloom_level="analyze"),
        OutcomeSpec(id="CO4", statement=f"Design and present a complete project in {title_clean}", bloom_level="create"),
    ]

    target_units = max(2, min(12, req.num_units))
    unit_hours = round(max(1.0, total_hours / target_units), 1)
    base_templates = [
        (f"Foundations of {title_clean}", ["Core terminology", "Key principles", "Environment setup"], "CO1"),
        ("Core Methods & Practice", ["Structured workflows", "Guided exercises", "Common patterns"], "CO2"),
        ("Applied Analysis & Problem Solving", ["Case studies", "Error analysis", "Optimization"], "CO3"),
        ("Industry Tools & Applied Workflows", ["Production patterns", "Testing & validation", "Best practices"], "CO2"),
        ("Advanced Architecture & Scaling", ["System design", "Performance tuning", "Security & reliability"], "CO3"),
        ("Capstone & Real-World Integration", ["Project architecture", "Evaluation", "Presentation"], "CO4"),
    ]
    units: list[UnitSkeletonItem] = []
    for idx in range(target_units):
        if idx == 0:
            tpl_title, tpl_topics, tpl_co = base_templates[0]
        elif idx == target_units - 1:
            tpl_title, tpl_topics, tpl_co = base_templates[-1]
        else:
            tpl_title, tpl_topics, tpl_co = base_templates[1 + ((idx - 1) % (len(base_templates) - 2))]
            if idx >= len(base_templates) - 1:
                tpl_title = f"{tpl_title} (Part {idx})"
        units.append(
            UnitSkeletonItem(
                id=f"U{idx + 1}",
                title=tpl_title,
                topics=tpl_topics,
                outcome_ids=[tpl_co],
                hours=unit_hours,
            )
        )

    return DesignBrief(
        preset=preset,
        identity=CourseIdentityCard(
            normalized_title=BriefField(
                value=title_clean,
                source="user",
                confidence=1.0,
                rationale="Provided by educator.",
                locked=False,
            ),
            course_code=BriefField(
                value="CRS-101" if is_uni else "TRN-101",
                source="ai_inferred",
                confidence=0.6,
                rationale="Default course code based on preset.",
            ),
            programme=BriefField(
                value="B.Tech / Undergraduate" if is_uni else ("K-12" if is_school else "Professional"),
                source="ai_inferred",
                confidence=0.7,
                rationale="Inferred from selected preset.",
            ),
            year_semester=BriefField(
                value="Year II / Sem I" if is_uni else "N/A",
                source="ai_inferred",
                confidence=0.65,
                rationale="Default academic term for preset.",
            ),
            category=BriefField(
                value="Core / Elective" if is_uni else "Applied Workshop",
                source="ai_inferred",
                confidence=0.7,
                rationale="Inferred from preset.",
            ),
            delivery_mode=BriefField(
                value="Hybrid (Lecture + Lab)",
                source="ai_inferred",
                confidence=0.8,
                rationale="Balanced theory and practice delivery.",
            ),
            language=BriefField(
                value="English",
                source="ai_inferred",
                confidence=0.95,
                rationale="Default instruction language.",
            ),
        ),
        credits_hours=CreditsHoursCard(
            credits=BriefField(
                value=float(min(4, max(1, req.hours_per_week))) if is_uni else 0.0,
                source="ai_inferred",
                confidence=0.7,
                rationale="Estimated from weekly contact hours.",
            ),
            ltp=BriefField(
                value=f"{min(4, req.hours_per_week)}-0-0" if is_uni else "N/A",
                source="ai_inferred",
                confidence=0.7,
                rationale="Standard L-T-P distribution.",
            ),
            teaching_weeks=BriefField(
                value=teaching_weeks,
                source="ai_inferred",
                confidence=0.85,
                rationale="Reserved exam/review buffer for university preset.",
            ),
            exam_weeks=BriefField(
                value=exam_weeks,
                source="ai_inferred",
                confidence=0.85,
                rationale="Remaining weeks after teaching.",
            ),
            duration_weeks=BriefField(
                value=req.duration_weeks,
                source="user",
                confidence=1.0,
                rationale="Specified by educator.",
            ),
            hours_per_week=BriefField(
                value=req.hours_per_week,
                source="user",
                confidence=1.0,
                rationale="Specified by educator.",
            ),
        ),
        learners=LearnersCard(
            target_learners=BriefField(
                value=f"{req.level.capitalize()} learners interested in {title_clean}",
                source="ai_inferred",
                confidence=0.75,
                rationale="Derived from course title and level.",
            ),
            class_size=BriefField(
                value=60 if is_uni else 25,
                source="ai_inferred",
                confidence=0.65,
                rationale="Typical cohort size for preset.",
            ),
            prerequisites=BriefField(
                value=["Basic digital literacy"] if req.level == "beginner" else [f"Introductory {title_clean}"],
                source="ai_inferred",
                confidence=0.7,
                rationale="Inferred from academic level.",
            ),
        ),
        outcomes_section=OutcomesCard(
            objectives=BriefField(
                value=objectives,
                source="user" if req.description.strip() else "ai_inferred",
                confidence=0.95 if req.description.strip() else 0.75,
                rationale="From educator description." if req.description.strip() else "Derived from title.",
            ),
            outcomes=BriefField(
                value=outcomes,
                source="ai_inferred",
                confidence=0.8,
                rationale="Mapped to Bloom taxonomy levels.",
            ),
            standards_alignment=BriefField(
                value=list(
                    dict.fromkeys(
                        ["Bloom's Taxonomy", req.accreditation_standard]
                        if is_uni
                        else [req.accreditation_standard, "Industry Competency Framework"]
                    )
                ),
                source="ai_inferred",
                confidence=0.8,
                rationale="Standard pedagogical alignment for preset.",
            ),
            industry_focus=BriefField(
                value="Applied Industry Practice",
                source="ai_inferred",
                confidence=0.7,
                rationale="General industry alignment.",
            ),
            target_skills=BriefField(
                value=[f"{title_clean} fundamentals", "Problem solving", "Project delivery"],
                source="ai_inferred",
                confidence=0.75,
                rationale="Core transferable skills.",
            ),
        ),
        units=BriefField(
            value=units,
            source="ai_inferred",
            confidence=0.78,
            rationale=f"Balanced {target_units}-unit progression covering all outcomes.",
        ),
        evaluation=EvaluationCard(
            internal_weight=BriefField(
                value=internal_w,
                source="ai_inferred",
                confidence=0.85,
                rationale=f"Default internal weight for {preset} preset.",
            ),
            external_weight=BriefField(
                value=external_w,
                source="ai_inferred",
                confidence=0.85,
                rationale=f"Default external/summative weight for {preset} preset.",
            ),
            assessment_types=BriefField(
                value=["Quizzes", "Assignments", "Mini-Project", "Final Exam" if is_uni else "Capstone Demo"],
                source="ai_inferred",
                confidence=0.8,
                rationale="Mixed formative and summative assessments.",
            ),
            mini_projects_count=BriefField(
                value=2 if preset in {"bootcamp", "corporate"} else 1,
                source="ai_inferred",
                confidence=0.75,
                rationale="Hands-on reinforcement.",
            ),
        ),
        resources=BriefField(
            value=[
                BriefResourceItem(
                    title=f"Foundations of {title_clean} (Open Reference)",
                    kind="e_resource",
                    author_or_url="https://ocw.mit.edu",
                    source_type="model_suggestion",
                )
            ],
            source="ai_inferred",
            confidence=0.65,
            rationale="Suggested starting reference.",
        ),
    )


def _list_locked_paths(brief: DesignBrief) -> list[str]:
    paths: list[str] = []
    for card_name in ("identity", "credits_hours", "learners", "outcomes_section", "evaluation"):
        card = getattr(brief, card_name)
        for field_name in type(card).model_fields:
            field_obj = getattr(card, field_name)
            if field_obj.locked:
                paths.append(f"{card_name}.{field_name}")
    if brief.units.locked:
        paths.append("units")
    if brief.resources.locked:
        paths.append("resources")
    return paths


def preserve_locked_fields(original: DesignBrief, updated: DesignBrief) -> DesignBrief:
    """Ensure no locked field in original is overwritten in updated."""
    data = updated.model_dump()
    orig_data = original.model_dump()

    for card_name in ("identity", "credits_hours", "learners", "outcomes_section", "evaluation"):
        for field_name, orig_field in orig_data[card_name].items():
            if orig_field.get("locked"):
                data[card_name][field_name] = orig_field

    if orig_data["units"].get("locked"):
        data["units"] = orig_data["units"]
    if orig_data["resources"].get("locked"):
        data["resources"] = orig_data["resources"]

    return DesignBrief.model_validate(data)


def compute_brief_diff(before: DesignBrief, after: DesignBrief) -> list[BriefDiffItem]:
    """Compute human-readable field diffs between two DesignBriefs."""
    diffs: list[BriefDiffItem] = []
    b_data = before.model_dump()
    a_data = after.model_dump()

    for card_name in ("identity", "credits_hours", "learners", "outcomes_section", "evaluation"):
        for field_name in b_data[card_name]:
            old_val = b_data[card_name][field_name]["value"]
            new_val = a_data[card_name][field_name]["value"]
            if old_val != new_val:
                diffs.append(
                    BriefDiffItem(
                        field=f"{card_name}.{field_name}",
                        old_value=old_val,
                        new_value=new_val,
                    )
                )

    for top_field in ("units", "resources"):
        if b_data[top_field]["value"] != a_data[top_field]["value"]:
            diffs.append(
                BriefDiffItem(
                    field=top_field,
                    old_value=f"{len(b_data[top_field]['value'])} items",
                    new_value=f"{len(a_data[top_field]['value'])} items",
                )
            )
    return diffs


def _hydrate_brief_from_llm(raw: dict[str, Any], req: BriefDraftRequest) -> DesignBrief:
    """Convert either a nested DesignBrief or a flat LLM JSON response into a validated DesignBrief."""
    if "identity" in raw and "credits_hours" in raw and "outcomes_section" in raw:
        return DesignBrief.model_validate(raw)

    base = build_fallback_brief(req)
    extracted = set(raw.get("extracted_fields") or [])
    has_syllabus = bool(req.syllabus_text.strip())

    def _field(name: str, value: Any, default_field: BriefField[Any], user_provided: bool = False) -> BriefField[Any]:
        if value is None or value == "" or value == []:
            return default_field
        if user_provided:
            return BriefField(value=value, source="user", confidence=1.0, rationale="Provided by educator.")
        if name in extracted or (has_syllabus and name in {"course_code", "ltp", "units"}):
            return BriefField(value=value, source="extracted", confidence=0.95, rationale="Extracted from uploaded syllabus.")
        return BriefField(
            value=value,
            source="ai_inferred",
            confidence=0.85,
            rationale=f"Tailored by AI for {req.title}.",
        )

    outcomes_raw = raw.get("outcomes")
    outcomes_val = (
        [OutcomeSpec.model_validate(o) for o in outcomes_raw]
        if isinstance(outcomes_raw, list) and outcomes_raw
        else base.outcomes_section.outcomes.value
    )
    units_raw = raw.get("units")
    units_val = (
        [UnitSkeletonItem.model_validate(u) for u in units_raw]
        if isinstance(units_raw, list) and units_raw
        else base.units.value
    )
    res_raw = raw.get("resources")
    res_val = (
        [BriefResourceItem.model_validate(r) for r in res_raw]
        if isinstance(res_raw, list) and res_raw
        else base.resources.value
    )

    internal_w = int(raw.get("internal_weight", base.evaluation.internal_weight.value))
    external_w = int(raw.get("external_weight", 100 - internal_w))
    if internal_w + external_w != 100:
        external_w = max(0, 100 - internal_w)

    raw_standards = raw.get("standards_alignment")
    merged_standards: list[str] = []
    if req.accreditation_standard and req.accreditation_standard.strip():
        merged_standards.append(req.accreditation_standard.strip())
    if isinstance(raw_standards, list):
        for s in raw_standards:
            val = str(s).strip()
            if val and val not in merged_standards:
                merged_standards.append(val)
    if not merged_standards:
        merged_standards = list(base.outcomes_section.standards_alignment.value)

    return DesignBrief(
        preset=req.preset,
        identity=CourseIdentityCard(
            normalized_title=_field("normalized_title", raw.get("normalized_title"), base.identity.normalized_title),
            course_code=_field("course_code", raw.get("course_code"), base.identity.course_code),
            programme=_field("programme", raw.get("programme"), base.identity.programme),
            year_semester=_field("year_semester", raw.get("year_semester"), base.identity.year_semester),
            category=_field("category", raw.get("category"), base.identity.category),
            delivery_mode=_field("delivery_mode", raw.get("delivery_mode"), base.identity.delivery_mode),
            language=_field("language", raw.get("language"), base.identity.language),
        ),
        credits_hours=CreditsHoursCard(
            credits=_field("credits", raw.get("credits"), base.credits_hours.credits),
            ltp=_field("ltp", raw.get("ltp"), base.credits_hours.ltp),
            teaching_weeks=_field("teaching_weeks", raw.get("teaching_weeks"), base.credits_hours.teaching_weeks),
            exam_weeks=_field("exam_weeks", raw.get("exam_weeks"), base.credits_hours.exam_weeks),
            duration_weeks=base.credits_hours.duration_weeks,
            hours_per_week=base.credits_hours.hours_per_week,
        ),
        learners=LearnersCard(
            target_learners=_field("target_learners", raw.get("target_learners"), base.learners.target_learners),
            class_size=_field("class_size", raw.get("class_size"), base.learners.class_size),
            prerequisites=_field("prerequisites", raw.get("prerequisites"), base.learners.prerequisites),
        ),
        outcomes_section=OutcomesCard(
            objectives=_field("objectives", raw.get("objectives"), base.outcomes_section.objectives, bool(req.description.strip())),
            outcomes=_field("outcomes", outcomes_val, base.outcomes_section.outcomes),
            standards_alignment=_field(
                "standards_alignment",
                merged_standards,
                base.outcomes_section.standards_alignment,
                bool(req.accreditation_standard.strip()),
            ),
            industry_focus=_field("industry_focus", raw.get("industry_focus"), base.outcomes_section.industry_focus),
            target_skills=_field("target_skills", raw.get("target_skills"), base.outcomes_section.target_skills),
        ),
        units=_field("units", units_val, base.units),
        evaluation=EvaluationCard(
            internal_weight=_field("internal_weight", internal_w, base.evaluation.internal_weight),
            external_weight=_field("external_weight", external_w, base.evaluation.external_weight),
            assessment_types=_field("assessment_types", raw.get("assessment_types"), base.evaluation.assessment_types),
            mini_projects_count=_field("mini_projects_count", raw.get("mini_projects_count"), base.evaluation.mini_projects_count),
        ),
        resources=_field("resources", res_val, base.resources),
    )


async def draft_design_brief(
    *,
    req: BriefDraftRequest,
    groq_client: GroqClient,
    retrieved_chunks: list[dict[str, Any]],
) -> BriefDraftResponse:
    """Draft a DesignBrief using fast/strong Groq models with repair and deterministic fallback."""
    key = _cache_key(req)
    if key in _draft_cache:
        return _draft_cache[key]

    settings = get_settings()
    start = time.perf_counter()
    tokens_in = 0
    tokens_out = 0
    fallback_used = False
    questions: list[ClarifyingQuestion] = []

    stage1_data = {
        "title": req.title,
        "description": req.description,
        "preset": req.preset,
        "level": req.level,
        "duration_weeks": req.duration_weeks,
        "hours_per_week": req.hours_per_week,
        "syllabus_url": req.syllabus_url,
    }

    brief: DesignBrief | None = None
    try:
        res = await groq_client.chat_json(
            system_prompt=BRIEF_SYSTEM_GUARDRAIL,
            user_prompt=build_brief_draft_prompt(
                stage1_data=stage1_data,
                syllabus_text=req.syllabus_text,
                retrieved_chunks=retrieved_chunks,
            ),
            model=settings.groq_fast_model,
            temperature=0.2,
            max_retries=2,
        )
        tokens_in += res.tokens_in
        tokens_out += res.tokens_out
        raw_brief = res.content.get("brief", res.content)
        brief = _hydrate_brief_from_llm(raw_brief, req)
        raw_qs = res.content.get("clarifying_questions", [])
        questions = [ClarifyingQuestion.model_validate(q) for q in raw_qs[:3]]
    except Exception:
        # Attempt one repair with strong model if fast model failed or returned invalid schema
        try:
            res2 = await groq_client.chat_json(
                system_prompt=BRIEF_SYSTEM_GUARDRAIL,
                user_prompt=build_brief_draft_prompt(
                    stage1_data=stage1_data,
                    syllabus_text=req.syllabus_text,
                    retrieved_chunks=retrieved_chunks,
                ),
                model=settings.groq_strong_model,
                temperature=0.15,
                max_retries=1,
            )
            tokens_in += res2.tokens_in
            tokens_out += res2.tokens_out
            raw_brief2 = res2.content.get("brief", res2.content)
            brief = _hydrate_brief_from_llm(raw_brief2, req)
            raw_qs2 = res2.content.get("clarifying_questions", [])
            questions = [ClarifyingQuestion.model_validate(q) for q in raw_qs2[:3]]
        except Exception:
            brief = build_fallback_brief(req)
            fallback_used = True

    warnings = validate_design_brief(brief)
    latency_ms = int((time.perf_counter() - start) * 1000)

    BRIEF_DRAFTS_TOTAL.labels(preset=req.preset, fallback_used=str(fallback_used).lower()).inc()
    LLM_TOKENS_TOTAL.labels(direction="in", model=settings.groq_fast_model).inc(tokens_in)
    LLM_TOKENS_TOTAL.labels(direction="out", model=settings.groq_fast_model).inc(tokens_out)
    log_brief_draft_run(
        title=req.title,
        preset=req.preset,
        level=req.level,
        duration_weeks=req.duration_weeks,
        model=settings.groq_fast_model,
        prompt_version=BRIEF_PROMPT_VERSION,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        latency_ms=latency_ms,
        fallback_used=fallback_used,
        warnings_count=len(warnings),
    )

    response = BriefDraftResponse(
        brief=brief,
        clarifying_questions=questions,
        warnings=warnings,
        fallback_used=fallback_used,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        latency_ms=latency_ms,
    )
    if not fallback_used:
        _draft_cache[key] = response
    return response


async def refine_design_brief(
    *,
    req: BriefRefineRequest,
    groq_client: GroqClient,
) -> BriefRefineResponse:
    """Refine unlocked fields of a DesignBrief and compute a structured diff."""
    settings = get_settings()
    locked_paths = _list_locked_paths(req.brief)
    fallback_used = False

    try:
        res = await groq_client.chat_json(
            system_prompt=BRIEF_SYSTEM_GUARDRAIL,
            user_prompt=build_brief_refine_prompt(
                current_brief=req.brief.model_dump(),
                instruction=req.instruction,
                locked_paths=locked_paths,
                target_card=req.target_card,
                target_field=req.target_field,
            ),
            model=settings.groq_fast_model,
            temperature=0.2,
            max_retries=2,
        )
        raw_brief = res.content.get("brief", res.content)
        candidate = DesignBrief.model_validate(raw_brief)
        updated = preserve_locked_fields(req.brief, candidate)
    except Exception:
        updated = req.brief
        fallback_used = True

    diff = compute_brief_diff(req.brief, updated)
    warnings = validate_design_brief(updated)
    return BriefRefineResponse(
        brief=updated,
        diff=diff,
        warnings=warnings,
        fallback_used=fallback_used,
    )

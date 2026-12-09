from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, Field, field_validator

from app.schemas.curriculum import ConsistencyIssue

T = TypeVar("T")

ProvenanceSource = Literal["user", "extracted", "ai_inferred"]
CoursePreset = Literal["university", "corporate", "bootcamp", "school"]


class BriefField(BaseModel, Generic[T]):
    """A single design-brief requirement with provenance, confidence, rationale, and lock."""

    value: T
    source: ProvenanceSource = "ai_inferred"
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    rationale: str = ""
    locked: bool = False


class OutcomeSpec(BaseModel):
    id: str
    statement: str
    bloom_level: Literal["remember", "understand", "apply", "analyze", "evaluate", "create"] = "apply"

    @field_validator("bloom_level", mode="before")
    @classmethod
    def _normalize_bloom(cls, v: object) -> str:
        s = str(v or "apply").strip().lower()
        mapping = {"l1": "remember", "l2": "understand", "l3": "apply", "l4": "analyze", "l5": "evaluate", "l6": "create"}
        if s in mapping:
            return mapping[s]
        allowed = {"remember", "understand", "apply", "analyze", "evaluate", "create"}
        return s if s in allowed else "apply"


class UnitSkeletonItem(BaseModel):
    id: str
    title: str
    topics: list[str] = Field(default_factory=list)
    outcome_ids: list[str] = Field(default_factory=list)
    hours: float = Field(default=6.0, gt=0)


class BriefResourceItem(BaseModel):
    title: str
    kind: Literal["textbook", "reference", "e_resource"] = "textbook"
    author_or_url: str = ""
    source_type: Literal["provided_by_educator", "library_cited", "model_suggestion"] = "model_suggestion"
    library_source_id: str | None = None

    @field_validator("kind", mode="before")
    @classmethod
    def _normalize_kind(cls, v: object) -> str:
        s = str(v or "textbook").strip().lower()
        if s in {"textbook", "reference", "e_resource"}:
            return s
        if "book" in s:
            return "textbook"
        if "e_resource" in s or "online" in s or "video" in s or "web" in s or "url" in s:
            return "e_resource"
        return "reference"

    @field_validator("source_type", mode="before")
    @classmethod
    def _normalize_source_type(cls, v: object) -> str:
        s = str(v or "model_suggestion").strip().lower()
        allowed = {"provided_by_educator", "library_cited", "model_suggestion"}
        return s if s in allowed else "model_suggestion"


class CourseIdentityCard(BaseModel):
    normalized_title: BriefField[str]
    course_code: BriefField[str]
    programme: BriefField[str]
    year_semester: BriefField[str]
    category: BriefField[str]
    delivery_mode: BriefField[str]
    language: BriefField[str]


class CreditsHoursCard(BaseModel):
    credits: BriefField[float]
    ltp: BriefField[str]
    teaching_weeks: BriefField[int]
    exam_weeks: BriefField[int]
    duration_weeks: BriefField[int]
    hours_per_week: BriefField[int]


class LearnersCard(BaseModel):
    target_learners: BriefField[str]
    class_size: BriefField[int]
    prerequisites: BriefField[list[str]]


class OutcomesCard(BaseModel):
    objectives: BriefField[list[str]]
    outcomes: BriefField[list[OutcomeSpec]]
    standards_alignment: BriefField[list[str]]
    industry_focus: BriefField[str]
    target_skills: BriefField[list[str]]


class EvaluationCard(BaseModel):
    internal_weight: BriefField[int]
    external_weight: BriefField[int]
    assessment_types: BriefField[list[str]]
    mini_projects_count: BriefField[int]


class DesignBrief(BaseModel):
    """Complete structured Design Brief organized into 7 editable cards."""

    preset: CoursePreset = "university"
    identity: CourseIdentityCard
    credits_hours: CreditsHoursCard
    learners: LearnersCard
    outcomes_section: OutcomesCard
    units: BriefField[list[UnitSkeletonItem]]
    evaluation: EvaluationCard
    resources: BriefField[list[BriefResourceItem]]


class ClarifyingQuestion(BaseModel):
    id: str
    question: str
    options: list[str] = Field(default_factory=list)


class BriefDraftRequest(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    description: str = Field(default="", max_length=3000)
    preset: CoursePreset = "university"
    level: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    duration_weeks: int = Field(default=12, ge=1, le=52)
    hours_per_week: int = Field(default=4, ge=1, le=60)
    num_units: int = Field(default=5, ge=2, le=12)
    accreditation_standard: str = Field(default="NEP 2020", max_length=120)
    syllabus_text: str = Field(default="", max_length=30000)
    syllabus_url: str = Field(default="", max_length=1024)


class BriefDraftResponse(BaseModel):
    brief: DesignBrief
    clarifying_questions: list[ClarifyingQuestion] = Field(default_factory=list)
    warnings: list[ConsistencyIssue] = Field(default_factory=list)
    fallback_used: bool = False
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: int = 0


class BriefRefineRequest(BaseModel):
    brief: DesignBrief
    instruction: str = Field(min_length=1, max_length=1000)
    target_card: str | None = None
    target_field: str | None = None


class BriefDiffItem(BaseModel):
    field: str
    old_value: object
    new_value: object


class BriefRefineResponse(BaseModel):
    brief: DesignBrief
    diff: list[BriefDiffItem] = Field(default_factory=list)
    warnings: list[ConsistencyIssue] = Field(default_factory=list)
    fallback_used: bool = False


class BriefSaveRequest(BaseModel):
    brief: DesignBrief

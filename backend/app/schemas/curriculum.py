from typing import Literal

from pydantic import BaseModel, Field

BloomLevel = Literal["remember", "understand", "apply", "analyze", "evaluate", "create"]
AssessmentType = Literal["quiz", "assignment", "project", "exam", "presentation"]
ExerciseKind = Literal["exercise", "project"]
ResourceType = Literal["book", "article", "video", "documentation", "standard"]


class CurriculumOverview(BaseModel):
    title: str
    description: str
    prerequisites: list[str] = Field(default_factory=list)
    target_audience: str
    delivery_mode: str = "Hybrid / Instructor-led & Self-paced"
    duration_weeks: int = Field(ge=1, le=52)
    hours_per_week: int = Field(ge=1, le=60)
    total_hours: int = Field(ge=1)
    notes: list[str] = Field(default_factory=list)


class LearningOutcome(BaseModel):
    id: str
    statement: str
    bloom_level: BloomLevel = "apply"


class UnitTopic(BaseModel):
    title: str
    subtopics: list[str] = Field(default_factory=list)


class CurriculumUnit(BaseModel):
    id: str
    title: str
    summary: str
    hours: float = Field(gt=0)
    outcome_ids: list[str] = Field(default_factory=list)
    topics: list[UnitTopic] = Field(default_factory=list)
    cited_source_ids: list[str] = Field(default_factory=list)


class WeeklyScheduleItem(BaseModel):
    week: int = Field(ge=1)
    title: str
    topics: list[str] = Field(default_factory=list)
    activities: list[str] = Field(default_factory=list)
    readings: list[str] = Field(default_factory=list)
    outcome_ids: list[str] = Field(default_factory=list)
    assessment_due: str | None = None


class AssessmentItem(BaseModel):
    id: str
    type: AssessmentType = "assignment"
    title: str
    description: str
    weight: float = Field(ge=0, le=100)
    outcome_ids: list[str] = Field(default_factory=list)
    rubric_criteria: list[str] = Field(default_factory=list)


class ExerciseOrProject(BaseModel):
    id: str
    kind: ExerciseKind = "exercise"
    title: str
    description: str
    deliverables: list[str] = Field(default_factory=list)
    skills_practised: list[str] = Field(default_factory=list)
    unit_ids: list[str] = Field(default_factory=list)
    estimated_hours: float = Field(gt=0)


class IndustrySkill(BaseModel):
    name: str
    why_it_matters: str
    unit_ids: list[str] = Field(default_factory=list)
    source_id: str | None = None
    is_model_suggestion: bool = True


class LearningResource(BaseModel):
    title: str
    type: ResourceType = "documentation"
    link: str | None = None
    library_source_id: str | None = None
    unit_ids: list[str] = Field(default_factory=list)
    is_model_suggestion: bool = True


class CurriculumContent(BaseModel):
    overview: CurriculumOverview
    outcomes: list[LearningOutcome] = Field(min_length=1)
    units: list[CurriculumUnit] = Field(min_length=1)
    schedule: list[WeeklyScheduleItem] = Field(min_length=1)
    assessments: list[AssessmentItem] = Field(min_length=1)
    exercises_and_projects: list[ExerciseOrProject] = Field(default_factory=list)
    skills: list[IndustrySkill] = Field(default_factory=list)
    resources: list[LearningResource] = Field(default_factory=list)


class ConsistencyIssue(BaseModel):
    section: str
    severity: Literal["error", "warning"] = "error"
    message: str


class ConsistencyReport(BaseModel):
    valid: bool
    issues: list[ConsistencyIssue] = Field(default_factory=list)

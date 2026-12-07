from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

CourseLevel = Literal["beginner", "intermediate", "advanced"]
CourseStatus = Literal["draft", "generating", "ready", "archived"]


class CourseCreate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    level: CourseLevel
    duration_weeks: int = Field(ge=1, le=52)
    hours_per_week: int = Field(ge=1, le=60)
    audience: str = Field(min_length=3, max_length=1000)
    objectives: list[str] = Field(min_length=1, max_length=20)
    industry_focus: str = Field(default="", max_length=255)


class CourseUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=255)
    level: CourseLevel | None = None
    duration_weeks: int | None = Field(default=None, ge=1, le=52)
    hours_per_week: int | None = Field(default=None, ge=1, le=60)
    audience: str | None = Field(default=None, min_length=3, max_length=1000)
    objectives: list[str] | None = Field(default=None, min_length=1, max_length=20)
    industry_focus: str | None = Field(default=None, max_length=255)
    status: CourseStatus | None = None


class CourseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    title: str
    level: str
    duration_weeks: int
    hours_per_week: int
    audience: str
    objectives: list[str]
    industry_focus: str
    status: str
    created_at: datetime
    latest_version_no: int | None = None


class CourseListResponse(BaseModel):
    items: list[CourseResponse]
    total: int
    page: int
    page_size: int

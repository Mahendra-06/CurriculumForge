import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


def new_uuid() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="educator")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    courses: Mapped[list["Course"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="refresh_tokens")


class Course(Base):
    __tablename__ = "courses"
    __table_args__ = (Index("ix_courses_user_created", "user_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    level: Mapped[str] = mapped_column(String(32), nullable=False)
    duration_weeks: Mapped[int] = mapped_column(Integer, nullable=False)
    hours_per_week: Mapped[int] = mapped_column(Integer, nullable=False)
    audience: Mapped[str] = mapped_column(Text, nullable=False)
    objectives: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    industry_focus: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    preset: Mapped[str] = mapped_column(String(32), nullable=False, default="university")
    course_code: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    programme: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="courses")
    versions: Mapped[list["CurriculumVersion"]] = relationship(
        back_populates="course", cascade="all, delete-orphan", order_by="CurriculumVersion.version_no"
    )
    generation_runs: Mapped[list["GenerationRun"]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )
    share_links: Mapped[list["ShareLink"]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )
    briefs: Mapped[list["CourseBrief"]] = relationship(
        back_populates="course", cascade="all, delete-orphan", order_by="CourseBrief.version"
    )


class CurriculumVersion(Base):
    __tablename__ = "curriculum_versions"
    __table_args__ = (
        Index("ix_curriculum_versions_course_version", "course_id", "version_no"),
        UniqueConstraint("course_id", "version_no", name="uq_course_version_no"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    course_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    content_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="generated")
    model: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    prompt_version: Mapped[str] = mapped_column(String(64), nullable=False, default="v1")
    created_by: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    course: Mapped["Course"] = relationship(back_populates="versions")
    share_links: Mapped[list["ShareLink"]] = relationship(
        back_populates="version", cascade="all, delete-orphan"
    )
    feedback_items: Mapped[list["Feedback"]] = relationship(
        back_populates="version", cascade="all, delete-orphan"
    )


class GenerationRun(Base):
    __tablename__ = "generation_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    course_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("curriculum_versions.id", ondelete="SET NULL"), nullable=True
    )
    stage: Mapped[str] = mapped_column(String(64), nullable=False, default="queued")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    tokens_in: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    course: Mapped["Course"] = relationship(back_populates="generation_runs")


class ReferenceDocument(Base):
    __tablename__ = "reference_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    license: Mapped[str] = mapped_column(String(120), nullable=False, default="CC-BY-4.0")
    subject: Mapped[str] = mapped_column(String(120), nullable=False, default="general")
    level: Mapped[str] = mapped_column(String(32), nullable=False, default="all")
    uploaded_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    chunks: Mapped[list["ReferenceChunk"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class ReferenceChunk(Base):
    __tablename__ = "reference_chunks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    document_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("reference_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chunk_no: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    section_heading: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    embedding_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    embedding_model: Mapped[str] = mapped_column(String(120), nullable=False, default="")

    document: Mapped["ReferenceDocument"] = relationship(back_populates="chunks")


class ShareLink(Base):
    __tablename__ = "share_links"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    course_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("curriculum_versions.id", ondelete="CASCADE"), nullable=False
    )
    token: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    course: Mapped["Course"] = relationship(back_populates="share_links")
    version: Mapped["CurriculumVersion"] = relationship(back_populates="share_links")


class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("curriculum_versions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    version: Mapped["CurriculumVersion"] = relationship(back_populates="feedback_items")


class CourseBrief(Base):
    __tablename__ = "course_briefs"
    __table_args__ = (
        Index("ix_course_briefs_course_version", "course_id", "version"),
        UniqueConstraint("course_id", "version", name="uq_course_brief_version"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    course_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    brief_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    preset: Mapped[str] = mapped_column(String(32), nullable=False, default="university")
    course_code: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    programme: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    course: Mapped["Course"] = relationship(back_populates="briefs")


class Classroom(Base):
    __tablename__ = "classrooms"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    owner_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    invite_token: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    students: Mapped[list["ClassroomStudent"]] = relationship(
        back_populates="classroom", cascade="all, delete-orphan"
    )
    courses: Mapped[list["ClassroomCourse"]] = relationship(
        back_populates="classroom", cascade="all, delete-orphan"
    )
    files: Mapped[list["ClassroomFile"]] = relationship(
        back_populates="classroom", cascade="all, delete-orphan"
    )
    question_banks: Mapped[list["ClassroomQuestionBank"]] = relationship(
        back_populates="classroom", cascade="all, delete-orphan"
    )


class ClassroomFile(Base):
    __tablename__ = "classroom_files"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    classroom_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False, default="application/octet-stream")
    file_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    classroom: Mapped["Classroom"] = relationship(back_populates="files")


class ClassroomQuestionBank(Base):
    __tablename__ = "classroom_question_banks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    classroom_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    course_title: Mapped[str] = mapped_column(String(255), nullable=False)
    branch: Mapped[str] = mapped_column(String(120), nullable=False, default="CSE")
    regulation: Mapped[str] = mapped_column(String(64), nullable=False, default="R23")
    programme: Mapped[str] = mapped_column(String(120), nullable=False, default="B.Tech")
    subject_code: Mapped[str] = mapped_column(String(64), nullable=False, default="CRS-101")
    year_semester: Mapped[str] = mapped_column(String(64), nullable=False, default="III - I")
    questions_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    shared_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    classroom: Mapped["Classroom"] = relationship(back_populates="question_banks")


class ClassroomStudent(Base):
    __tablename__ = "classroom_students"
    __table_args__ = (UniqueConstraint("classroom_id", "email", name="uq_classroom_student_email"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    classroom_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    classroom: Mapped["Classroom"] = relationship(back_populates="students")


class ClassroomCourse(Base):
    __tablename__ = "classroom_courses"
    __table_args__ = (UniqueConstraint("classroom_id", "course_id", name="uq_classroom_course"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    classroom_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    course_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shared_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    classroom: Mapped["Classroom"] = relationship(back_populates="courses")
    course: Mapped["Course"] = relationship()


class SavedQuestionBank(Base):
    __tablename__ = "saved_question_banks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    owner_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    course_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    course_title: Mapped[str] = mapped_column(String(255), nullable=False)
    unit_id: Mapped[str] = mapped_column(String(64), nullable=False, default="all")
    unit_label: Mapped[str] = mapped_column(String(255), nullable=False, default="All Units")
    question_types: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    count_per_unit: Mapped[int] = mapped_column(Integer, nullable=False, default=6)
    branch: Mapped[str] = mapped_column(String(120), nullable=False, default="CSE")
    regulation: Mapped[str] = mapped_column(String(64), nullable=False, default="R23")
    programme: Mapped[str] = mapped_column(String(120), nullable=False, default="B.Tech")
    subject_code: Mapped[str] = mapped_column(String(64), nullable=False, default="CRS-101")
    year_semester: Mapped[str] = mapped_column(String(64), nullable=False, default="III - I")
    questions_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    fallback_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

import json
import secrets
from datetime import datetime
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

import jwt
from fastapi import APIRouter, Depends, Form, Query, Request, Response, UploadFile, status
from fastapi.params import File
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.courses import get_owned_course
from app.api.generation import get_groq_client
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import create_access_token, get_current_user, hash_password, verify_password
from app.models import (
    Classroom,
    ClassroomCourse,
    ClassroomFile,
    ClassroomQuestionBank,
    ClassroomStudent,
    Course,
    CourseBrief,
    CurriculumVersion,
    User,
)
from app.schemas.curriculum import CurriculumContent
from app.services.chunking import chunk_text, extract_text_from_bytes
from app.services.export_service import render_curriculum_docx, render_curriculum_pdf
from app.services.groq_client import GroqClient
from app.services.vector_store import VectorStore

router = APIRouter(tags=["classroom"])

_CLASSROOM_FILES_DIR = Path("./data/classroom_files")


def _classroom_vector_store(classroom_id: str) -> VectorStore:
    clean = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in classroom_id)
    return VectorStore(collection_name=f"classroom_{clean}")


def _build_invite_url(request: Request, invite_token: str) -> str:
    from app.api.export_share import _get_lan_ip

    settings = get_settings()
    if settings.public_app_url.strip():
        return f"{settings.public_app_url.strip().rstrip('/')}/classroom/join/{invite_token}"

    origin = request.headers.get("origin") or str(request.base_url).rstrip("/")
    parsed = urlparse(origin)
    host = parsed.hostname or "127.0.0.1"
    if host in {"localhost", "127.0.0.1", "0.0.0.0"}:
        lan_ip = _get_lan_ip()
        if lan_ip:
            port_part = f":{parsed.port}" if parsed.port else ""
            return f"{parsed.scheme or 'http'}://{lan_ip}{port_part}/classroom/join/{invite_token}"
    return f"{origin.rstrip('/')}/classroom/join/{invite_token}"


def _get_owned_classroom(db: Session, classroom_id: str, user_id: str) -> Classroom:
    classroom = db.get(Classroom, classroom_id)
    if classroom is None or classroom.owner_id != user_id:
        raise AppError("classroom_not_found", "Classroom not found", status_code=404)
    return classroom


def _require_classroom_member(
    request: Request,
    classroom: Classroom,
    db: Session,
    access_token_qs: str | None = None,
) -> dict[str, str]:
    auth_header = request.headers.get("authorization", "")
    raw_token = ""
    if auth_header.lower().startswith("bearer "):
        raw_token = auth_header[7:].strip()
    elif access_token_qs:
        raw_token = access_token_qs.strip()

    if not raw_token:
        raise AppError("student_auth_required", "Please sign in as a student to access classroom files", status_code=401)

    settings = get_settings()
    try:
        payload = jwt.decode(raw_token, settings.secret_key, algorithms=[settings.algorithm])
    except jwt.PyJWTError as exc:
        raise AppError("invalid_token", "Session expired or invalid. Please sign in again.", status_code=401) from exc

    sub = str(payload.get("sub", ""))
    role = str(payload.get("role", ""))
    if sub == classroom.owner_id:
        return {"id": sub, "role": "educator"}
    if role == f"student:{classroom.id}":
        student = db.get(ClassroomStudent, sub)
        if student is not None and student.classroom_id == classroom.id:
            return {"id": student.id, "role": "student", "name": student.name, "email": student.email}
    if role == "student":
        user_obj = db.get(User, sub)
        if user_obj is not None:
            enrolled = db.scalar(
                select(ClassroomStudent).where(
                    ClassroomStudent.classroom_id == classroom.id,
                    ClassroomStudent.email == user_obj.email.strip().lower(),
                )
            )
            if enrolled is not None:
                return {"id": enrolled.id, "role": "student", "name": user_obj.name, "email": user_obj.email}

    raise AppError("forbidden", "You are not enrolled in this classroom", status_code=403)


class ClassroomCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    description: str = Field(default="", max_length=1000)


class ClassroomShareCourseRequest(BaseModel):
    course_id: str


class StudentRegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=6, max_length=128)


class StudentLoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class StudentAuthResponse(BaseModel):
    access_token: str
    student: dict[str, str]


class ClassroomAskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)


class ClassroomAskResponse(BaseModel):
    question: str
    definition: str
    sample_example: str
    key_takeaways: list[str]
    sources: list[str]
    fallback_used: bool = False


class ClassroomStudentItem(BaseModel):
    id: str
    name: str
    email: str
    joined_at: datetime


class ClassroomCourseItem(BaseModel):
    course_id: str
    title: str
    level: str
    duration_weeks: int
    hours_per_week: int
    version_no: int
    shared_at: datetime


class ClassroomFileItem(BaseModel):
    id: str
    title: str
    filename: str
    file_size: int
    uploaded_at: datetime


class ClassroomQuestionBankItem(BaseModel):
    id: str
    course_title: str
    subject_code: str
    question_count: int
    shared_at: datetime


class ClassroomShareQuestionBankRequest(BaseModel):
    course_title: str
    branch: str = "CSE"
    regulation: str = "R23"
    programme: str = "B.Tech"
    subject_code: str = "CRS-101"
    year_semester: str = "III - I"
    questions: list[dict[str, Any]]


class ClassroomDetail(BaseModel):
    id: str
    name: str
    description: str
    invite_token: str
    invite_url: str
    created_at: datetime
    students: list[ClassroomStudentItem] = Field(default_factory=list)
    shared_courses: list[ClassroomCourseItem] = Field(default_factory=list)
    shared_files: list[ClassroomFileItem] = Field(default_factory=list)
    shared_question_banks: list[ClassroomQuestionBankItem] = Field(default_factory=list)


class ClassroomListResponse(BaseModel):
    classrooms: list[ClassroomDetail] = Field(default_factory=list)


class PublicClassroomInfoResponse(BaseModel):
    name: str
    description: str
    educator_name: str
    student_count: int
    is_enrolled: bool = False


class ClassroomMaterialsResponse(BaseModel):
    courses: list[ClassroomCourseItem]
    files: list[ClassroomFileItem]
    question_banks: list[ClassroomQuestionBankItem] = Field(default_factory=list)


def _serialize_classroom(db: Session, classroom: Classroom, request: Request) -> ClassroomDetail:
    students = db.scalars(
        select(ClassroomStudent)
        .where(ClassroomStudent.classroom_id == classroom.id)
        .order_by(ClassroomStudent.joined_at.desc())
    ).all()
    shared_rows = db.scalars(
        select(ClassroomCourse)
        .where(ClassroomCourse.classroom_id == classroom.id)
        .order_by(ClassroomCourse.shared_at.desc())
    ).all()
    file_rows = db.scalars(
        select(ClassroomFile)
        .where(ClassroomFile.classroom_id == classroom.id)
        .order_by(ClassroomFile.uploaded_at.desc())
    ).all()
    qb_rows = db.scalars(
        select(ClassroomQuestionBank)
        .where(ClassroomQuestionBank.classroom_id == classroom.id)
        .order_by(ClassroomQuestionBank.shared_at.desc())
    ).all()

    shared_items: list[ClassroomCourseItem] = []
    for row in shared_rows:
        course = db.get(Course, row.course_id)
        if course is None:
            continue
        ver = db.scalar(
            select(CurriculumVersion)
            .where(CurriculumVersion.course_id == course.id)
            .order_by(CurriculumVersion.version_no.desc())
        )
        shared_items.append(
            ClassroomCourseItem(
                course_id=course.id,
                title=course.title,
                level=course.level,
                duration_weeks=course.duration_weeks,
                hours_per_week=course.hours_per_week,
                version_no=ver.version_no if ver else 1,
                shared_at=row.shared_at,
            )
        )

    return ClassroomDetail(
        id=classroom.id,
        name=classroom.name,
        description=classroom.description,
        invite_token=classroom.invite_token,
        invite_url=_build_invite_url(request, classroom.invite_token),
        created_at=classroom.created_at,
        students=[
            ClassroomStudentItem(id=s.id, name=s.name, email=s.email, joined_at=s.joined_at)
            for s in students
        ],
        shared_courses=shared_items,
        shared_files=[
            ClassroomFileItem(
                id=f.id,
                title=f.title,
                filename=f.filename,
                file_size=f.file_size,
                uploaded_at=f.uploaded_at,
            )
            for f in file_rows
        ],
        shared_question_banks=[
            ClassroomQuestionBankItem(
                id=qb.id,
                course_title=qb.course_title,
                subject_code=qb.subject_code,
                question_count=len(qb.questions_json or []),
                shared_at=qb.shared_at,
            )
            for qb in qb_rows
        ],
    )


@router.get("/classrooms", response_model=ClassroomListResponse)
def list_my_classrooms(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClassroomListResponse:
    """List all classrooms owned by the educator."""
    rows = db.scalars(
        select(Classroom).where(Classroom.owner_id == current_user.id).order_by(Classroom.created_at.asc())
    ).all()
    return ClassroomListResponse(classrooms=[_serialize_classroom(db, c, request) for c in rows])


@router.post("/classrooms", response_model=ClassroomDetail, status_code=status.HTTP_201_CREATED)
def create_classroom(
    payload: ClassroomCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClassroomDetail:
    """Create another classroom with its own unique student invite link."""
    classroom = Classroom(
        owner_id=current_user.id,
        name=payload.name.strip(),
        description=payload.description.strip() or "Shared learning space for courses, files, and invited students.",
        invite_token=secrets.token_urlsafe(18),
    )
    db.add(classroom)
    db.commit()
    db.refresh(classroom)
    return _serialize_classroom(db, classroom, request)


@router.patch("/classrooms/{classroom_id}", response_model=ClassroomDetail)
def update_classroom(
    classroom_id: str,
    payload: ClassroomCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClassroomDetail:
    classroom = _get_owned_classroom(db, classroom_id, current_user.id)
    classroom.name = payload.name.strip()
    classroom.description = payload.description.strip()
    db.commit()
    db.refresh(classroom)
    return _serialize_classroom(db, classroom, request)


@router.delete("/classrooms/{classroom_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_classroom(
    classroom_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    classroom = _get_owned_classroom(db, classroom_id, current_user.id)
    db.delete(classroom)
    db.commit()


@router.post("/classrooms/{classroom_id}/invite/regenerate", response_model=ClassroomDetail)
def regenerate_invite_link(
    classroom_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClassroomDetail:
    classroom = _get_owned_classroom(db, classroom_id, current_user.id)
    classroom.invite_token = secrets.token_urlsafe(18)
    db.commit()
    db.refresh(classroom)
    return _serialize_classroom(db, classroom, request)


@router.post("/classrooms/{classroom_id}/courses", response_model=ClassroomDetail, status_code=status.HTTP_201_CREATED)
def share_course_in_classroom(
    classroom_id: str,
    payload: ClassroomShareCourseRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClassroomDetail:
    classroom = _get_owned_classroom(db, classroom_id, current_user.id)
    course = get_owned_course(db, payload.course_id, current_user.id)
    ver = db.scalar(
        select(CurriculumVersion)
        .where(CurriculumVersion.course_id == course.id)
        .order_by(CurriculumVersion.version_no.desc())
    )
    if ver is None:
        raise AppError("version_not_found", "Generate the course curriculum before sharing in classroom", status_code=400)

    existing = db.scalar(
        select(ClassroomCourse).where(
            ClassroomCourse.classroom_id == classroom.id,
            ClassroomCourse.course_id == course.id,
        )
    )
    if existing is None:
        db.add(ClassroomCourse(classroom_id=classroom.id, course_id=course.id))
    db.commit()
    db.refresh(classroom)
    return _serialize_classroom(db, classroom, request)


@router.delete("/classrooms/{classroom_id}/courses/{course_id}", response_model=ClassroomDetail)
def remove_course_from_classroom(
    classroom_id: str,
    course_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClassroomDetail:
    classroom = _get_owned_classroom(db, classroom_id, current_user.id)
    entry = db.scalar(
        select(ClassroomCourse).where(
            ClassroomCourse.classroom_id == classroom.id,
            ClassroomCourse.course_id == course_id,
        )
    )
    if entry is not None:
        db.delete(entry)
        db.commit()
    return _serialize_classroom(db, classroom, request)


@router.post("/classrooms/{classroom_id}/files", response_model=ClassroomDetail, status_code=status.HTTP_201_CREATED)
async def upload_classroom_file(
    classroom_id: str,
    request: Request,
    file: UploadFile = File(...),
    title: str = Form(default=""),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClassroomDetail:
    """Upload, share, and RAG-index a file (PDF, DOCX, slides, notes) in a classroom."""
    classroom = _get_owned_classroom(db, classroom_id, current_user.id)
    raw_bytes = await file.read()
    if not raw_bytes:
        raise AppError("empty_file", "Uploaded file is empty", status_code=400)

    orig_name = Path(file.filename or "material.bin").name
    dest_dir = _CLASSROOM_FILES_DIR / classroom.id
    dest_dir.mkdir(parents=True, exist_ok=True)
    unique_name = f"{secrets.token_hex(8)}_{orig_name}"
    dest_path = dest_dir / unique_name
    dest_path.write_bytes(raw_bytes)

    item = ClassroomFile(
        classroom_id=classroom.id,
        title=title.strip() or orig_name,
        filename=orig_name,
        content_type=file.content_type or "application/octet-stream",
        file_size=len(raw_bytes),
        storage_path=str(dest_path),
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    # Index file chunks into per-classroom ChromaDB collection for the AI Study Assistant
    try:
        extracted = extract_text_from_bytes(orig_name, raw_bytes)
        if extracted.strip():
            chunks = chunk_text(extracted)
            if chunks:
                store = _classroom_vector_store(classroom.id)
                store.add_chunks(
                    ids=[f"{item.id}_c{i}" for i in range(len(chunks))],
                    documents=[c["text"] for c in chunks],
                    metadatas=[
                        {
                            "document_id": item.id,
                            "title": item.title,
                            "filename": item.filename,
                            "section_heading": c.get("heading", ""),
                        }
                        for c in chunks
                    ],
                )
    except Exception:
        pass

    db.refresh(classroom)
    return _serialize_classroom(db, classroom, request)


@router.delete("/classrooms/{classroom_id}/files/{file_id}", response_model=ClassroomDetail)
def delete_classroom_file(
    classroom_id: str,
    file_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClassroomDetail:
    classroom = _get_owned_classroom(db, classroom_id, current_user.id)
    item = db.get(ClassroomFile, file_id)
    if item is not None and item.classroom_id == classroom.id:
        try:
            _classroom_vector_store(classroom.id).delete_by_document(item.id)
        except Exception:
            pass
        try:
            Path(item.storage_path).unlink(missing_ok=True)
        except Exception:
            pass
        db.delete(item)
        db.commit()
    return _serialize_classroom(db, classroom, request)


@router.post("/classrooms/{classroom_id}/question-banks", response_model=ClassroomDetail, status_code=status.HTTP_201_CREATED)
def share_question_bank_in_classroom(
    classroom_id: str,
    payload: ClassroomShareQuestionBankRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClassroomDetail:
    """Save and share a generated Question Bank into a classroom."""
    classroom = _get_owned_classroom(db, classroom_id, current_user.id)
    qb = ClassroomQuestionBank(
        classroom_id=classroom.id,
        course_title=payload.course_title.strip(),
        branch=payload.branch.strip() or "CSE",
        regulation=payload.regulation.strip() or "R23",
        programme=payload.programme.strip() or "B.Tech",
        subject_code=payload.subject_code.strip() or "CRS-101",
        year_semester=payload.year_semester.strip() or "III - I",
        questions_json=payload.questions,
    )
    db.add(qb)
    db.commit()
    db.refresh(classroom)
    return _serialize_classroom(db, classroom, request)


@router.delete("/classrooms/{classroom_id}/question-banks/{qb_id}", response_model=ClassroomDetail)
def remove_question_bank_from_classroom(
    classroom_id: str,
    qb_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClassroomDetail:
    classroom = _get_owned_classroom(db, classroom_id, current_user.id)
    qb = db.get(ClassroomQuestionBank, qb_id)
    if qb is not None and qb.classroom_id == classroom.id:
        db.delete(qb)
        db.commit()
    return _serialize_classroom(db, classroom, request)


@router.get("/public/classroom/{invite_token}", response_model=PublicClassroomInfoResponse)
def get_public_classroom_info(
    invite_token: str,
    request: Request,
    db: Session = Depends(get_db),
) -> PublicClassroomInfoResponse:
    classroom = db.scalar(select(Classroom).where(Classroom.invite_token == invite_token))
    if classroom is None:
        raise AppError("classroom_not_found", "Classroom invite link is invalid or expired", status_code=404)
    owner = db.get(User, classroom.owner_id)
    student_count = len(
        db.scalars(select(ClassroomStudent.id).where(ClassroomStudent.classroom_id == classroom.id)).all()
    )
    is_enrolled = False
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        raw_token = auth_header[7:].strip()
        settings = get_settings()
        try:
            payload = jwt.decode(raw_token, settings.secret_key, algorithms=[settings.algorithm])
            sub = str(payload.get("sub", ""))
            if sub == classroom.owner_id:
                is_enrolled = True
            else:
                u = db.get(User, sub)
                if u is not None:
                    enrolled = db.scalar(
                        select(ClassroomStudent).where(
                            ClassroomStudent.classroom_id == classroom.id,
                            ClassroomStudent.email == u.email.strip().lower(),
                        )
                    )
                    is_enrolled = enrolled is not None
        except Exception:
            pass
    return PublicClassroomInfoResponse(
        name=classroom.name,
        description=classroom.description,
        educator_name=owner.name if owner else "Educator",
        student_count=student_count,
        is_enrolled=is_enrolled,
    )


@router.post("/public/classroom/{invite_token}/register", response_model=StudentAuthResponse, status_code=status.HTTP_201_CREATED)
def register_classroom_student(
    invite_token: str,
    payload: StudentRegisterRequest,
    db: Session = Depends(get_db),
) -> StudentAuthResponse:
    classroom = db.scalar(select(Classroom).where(Classroom.invite_token == invite_token))
    if classroom is None:
        raise AppError("classroom_not_found", "Classroom invite link is invalid", status_code=404)
    normalized_email = payload.email.strip().lower()
    existing = db.scalar(
        select(ClassroomStudent).where(
            ClassroomStudent.classroom_id == classroom.id,
            ClassroomStudent.email == normalized_email,
        )
    )
    if existing is not None and existing.password_hash:
        raise AppError("student_exists", "This email is already registered in this classroom. Please sign in.", status_code=409)

    if existing is None:
        existing = ClassroomStudent(
            classroom_id=classroom.id,
            name=payload.name.strip(),
            email=normalized_email,
            password_hash=hash_password(payload.password),
        )
        db.add(existing)
    else:
        existing.name = payload.name.strip()
        existing.password_hash = hash_password(payload.password)
    db.commit()
    db.refresh(existing)

    token, _ = create_access_token(existing.id, role=f"student:{classroom.id}")
    return StudentAuthResponse(
        access_token=token,
        student={"id": existing.id, "name": existing.name, "email": existing.email},
    )


@router.post("/public/classroom/{invite_token}/login", response_model=StudentAuthResponse)
def login_classroom_student(
    invite_token: str,
    payload: StudentLoginRequest,
    db: Session = Depends(get_db),
) -> StudentAuthResponse:
    classroom = db.scalar(select(Classroom).where(Classroom.invite_token == invite_token))
    if classroom is None:
        raise AppError("classroom_not_found", "Classroom invite link is invalid", status_code=404)
    normalized_email = payload.email.strip().lower()
    student = db.scalar(
        select(ClassroomStudent).where(
            ClassroomStudent.classroom_id == classroom.id,
            ClassroomStudent.email == normalized_email,
        )
    )
    if student is None or not student.password_hash or not verify_password(payload.password, student.password_hash):
        raise AppError("invalid_credentials", "Invalid student email or password", status_code=401)

    token, _ = create_access_token(student.id, role=f"student:{classroom.id}")
    return StudentAuthResponse(
        access_token=token,
        student={"id": student.id, "name": student.name, "email": student.email},
    )


@router.get("/public/classroom/{invite_token}/materials", response_model=ClassroomMaterialsResponse)
def get_classroom_materials(
    invite_token: str,
    request: Request,
    db: Session = Depends(get_db),
) -> ClassroomMaterialsResponse:
    classroom = db.scalar(select(Classroom).where(Classroom.invite_token == invite_token))
    if classroom is None:
        raise AppError("classroom_not_found", "Classroom invite link is invalid", status_code=404)
    _require_classroom_member(request, classroom, db)

    shared_rows = db.scalars(
        select(ClassroomCourse)
        .where(ClassroomCourse.classroom_id == classroom.id)
        .order_by(ClassroomCourse.shared_at.desc())
    ).all()
    file_rows = db.scalars(
        select(ClassroomFile)
        .where(ClassroomFile.classroom_id == classroom.id)
        .order_by(ClassroomFile.uploaded_at.desc())
    ).all()
    qb_rows = db.scalars(
        select(ClassroomQuestionBank)
        .where(ClassroomQuestionBank.classroom_id == classroom.id)
        .order_by(ClassroomQuestionBank.shared_at.desc())
    ).all()

    courses: list[ClassroomCourseItem] = []
    for row in shared_rows:
        c = db.get(Course, row.course_id)
        if c is None:
            continue
        ver = db.scalar(
            select(CurriculumVersion)
            .where(CurriculumVersion.course_id == c.id)
            .order_by(CurriculumVersion.version_no.desc())
        )
        courses.append(
            ClassroomCourseItem(
                course_id=c.id,
                title=c.title,
                level=c.level,
                duration_weeks=c.duration_weeks,
                hours_per_week=c.hours_per_week,
                version_no=ver.version_no if ver else 1,
                shared_at=row.shared_at,
            )
        )
    return ClassroomMaterialsResponse(
        courses=courses,
        files=[
            ClassroomFileItem(
                id=f.id,
                title=f.title,
                filename=f.filename,
                file_size=f.file_size,
                uploaded_at=f.uploaded_at,
            )
            for f in file_rows
        ],
        question_banks=[
            ClassroomQuestionBankItem(
                id=qb.id,
                course_title=qb.course_title,
                subject_code=qb.subject_code,
                question_count=len(qb.questions_json or []),
                shared_at=qb.shared_at,
            )
            for qb in qb_rows
        ],
    )


@router.post("/public/classroom/{invite_token}/ask", response_model=ClassroomAskResponse)
async def ask_classroom_assistant(
    invite_token: str,
    payload: ClassroomAskRequest,
    request: Request,
    db: Session = Depends(get_db),
    groq_client: GroqClient = Depends(get_groq_client),
) -> ClassroomAskResponse:
    """Per-classroom AI Study Assistant (Groq + RAG over classroom files) returning definitions & sample examples."""
    classroom = db.scalar(select(Classroom).where(Classroom.invite_token == invite_token))
    if classroom is None:
        raise AppError("classroom_not_found", "Classroom invite link is invalid", status_code=404)
    _require_classroom_member(request, classroom, db)

    # 1. Query per-classroom RAG store
    hits: list[dict[str, Any]] = []
    try:
        store = _classroom_vector_store(classroom.id)
        hits = store.query(query_text=payload.question, top_k=6)
    except Exception:
        hits = []

    # Fallback: if classroom vector store is empty on disk, index any existing ClassroomFile rows lazily
    if not hits:
        file_rows = db.scalars(
            select(ClassroomFile).where(ClassroomFile.classroom_id == classroom.id)
        ).all()
        if file_rows:
            store = _classroom_vector_store(classroom.id)
            for f in file_rows:
                try:
                    raw_b = Path(f.storage_path).read_bytes()
                    extracted = extract_text_from_bytes(f.filename, raw_b)
                    chunks = chunk_text(extracted)
                    if chunks:
                        store.add_chunks(
                            ids=[f"{f.id}_c{i}" for i in range(len(chunks))],
                            documents=[c["text"] for c in chunks],
                            metadatas=[
                                {"document_id": f.id, "title": f.title, "filename": f.filename}
                                for c in chunks
                            ],
                        )
                except Exception:
                    pass
            try:
                hits = store.query(query_text=payload.question, top_k=6)
            except Exception:
                hits = []

    context_blocks: list[str] = []
    sources: list[str] = []
    for h in hits:
        meta = h.get("metadata") or {}
        src_title = str(meta.get("title") or meta.get("filename") or "Classroom Material")
        if src_title not in sources:
            sources.append(src_title)
        context_blocks.append(f"[{src_title}] {h.get('text', '')}")

    # Include shared course titles/topics as secondary context
    shared_rows = db.scalars(select(ClassroomCourse).where(ClassroomCourse.classroom_id == classroom.id)).all()
    for row in shared_rows:
        c = db.get(Course, row.course_id)
        if c:
            context_blocks.append(f"[Shared Course: {c.title}] Objectives: {', '.join(c.objectives or [])}")

    settings = get_settings()
    if not settings.groq_api_key:
        snippet = context_blocks[0][:300] if context_blocks else f"Core concepts from {classroom.name}."
        return ClassroomAskResponse(
            question=payload.question,
            definition=f"Based on {classroom.name} materials: {snippet}",
            sample_example=f"Sample Example: Apply '{payload.question}' step-by-step using the concepts covered in {classroom.name}.",
            key_takeaways=[
                "Review the referenced classroom handout for full details.",
                "Practice applying the concept on a small dataset or workflow.",
            ],
            sources=sources or [classroom.name],
            fallback_used=True,
        )

    prompt = (
        f"You are the AI Study Assistant for classroom '{classroom.name}'.\n"
        f"Student question: {json.dumps(payload.question, ensure_ascii=False)}\n\n"
        f"Retrieved classroom file excerpts (RAG context):\n"
        f"{chr(10).join(context_blocks)[:9000] if context_blocks else 'No files uploaded yet.'}\n\n"
        "Using the classroom files above, return a JSON object with exact keys:\n"
        "- definition: clear, student-friendly definition and explanation answering the question\n"
        "- sample_example: a concrete sample/worked example illustrating the concept\n"
        "- key_takeaways: list of 2-4 concise bullet takeaways (strings)"
    )
    try:
        res = await groq_client.chat_json(
            system_prompt="You are a helpful academic tutor. Respond ONLY with valid JSON.",
            user_prompt=prompt,
            model=settings.groq_fast_model,
            temperature=0.3,
        )
        c = res.content
        return ClassroomAskResponse(
            question=payload.question,
            definition=str(c.get("definition") or ""),
            sample_example=str(c.get("sample_example") or ""),
            key_takeaways=[str(x) for x in (c.get("key_takeaways") or [])],
            sources=sources or [classroom.name],
            fallback_used=False,
        )
    except Exception:
        snippet = context_blocks[0][:300] if context_blocks else f"Core concepts from {classroom.name}."
        return ClassroomAskResponse(
            question=payload.question,
            definition=f"Based on {classroom.name} materials: {snippet}",
            sample_example=f"Sample Example: Apply '{payload.question}' in a practical exercise from {classroom.name}.",
            key_takeaways=["Review the uploaded classroom files for worked details."],
            sources=sources or [classroom.name],
            fallback_used=True,
        )


@router.get("/public/classroom/{invite_token}/courses/{course_id}/export")
def export_classroom_course(
    invite_token: str,
    course_id: str,
    request: Request,
    format: Literal["pdf", "docx"] = Query(default="pdf"),
    access_token: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> Response:
    classroom = db.scalar(select(Classroom).where(Classroom.invite_token == invite_token))
    if classroom is None:
        raise AppError("classroom_not_found", "Classroom invite link is invalid", status_code=404)
    _require_classroom_member(request, classroom, db, access_token_qs=access_token)

    shared = db.scalar(
        select(ClassroomCourse).where(
            ClassroomCourse.classroom_id == classroom.id,
            ClassroomCourse.course_id == course_id,
        )
    )
    if shared is None:
        raise AppError("course_not_shared", "This course is not shared in this classroom", status_code=404)

    course = db.get(Course, course_id)
    version = db.scalar(
        select(CurriculumVersion)
        .where(CurriculumVersion.course_id == course_id)
        .order_by(CurriculumVersion.version_no.desc())
    )
    if course is None or version is None:
        raise AppError("version_not_found", "Curriculum not found", status_code=404)

    curriculum = CurriculumContent.model_validate(version.content_json)
    brief = db.scalar(
        select(CourseBrief).where(CourseBrief.course_id == course_id).order_by(CourseBrief.version.desc())
    )
    brief_json = brief.brief_json if brief else None
    safe_name = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in course.title).strip("_") or "curriculum"
    if format == "docx":
        return Response(
            content=render_curriculum_docx(curriculum, brief_json=brief_json),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}.docx"'},
        )
    return Response(
        content=render_curriculum_pdf(curriculum, brief_json=brief_json),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.pdf"'},
    )


class StudentPortalJoinRequest(BaseModel):
    invite_token: str = Field(min_length=4, max_length=512)


class StudentJoinedClassroomItem(BaseModel):
    id: str
    name: str
    description: str
    educator_name: str
    invite_token: str
    courses: list[ClassroomCourseItem]
    files: list[ClassroomFileItem]
    question_banks: list[ClassroomQuestionBankItem] = Field(default_factory=list)


def _serialize_joined_classroom(db: Session, classroom: Classroom) -> StudentJoinedClassroomItem:
    owner = db.get(User, classroom.owner_id)
    shared_rows = db.scalars(
        select(ClassroomCourse)
        .where(ClassroomCourse.classroom_id == classroom.id)
        .order_by(ClassroomCourse.shared_at.desc())
    ).all()
    file_rows = db.scalars(
        select(ClassroomFile)
        .where(ClassroomFile.classroom_id == classroom.id)
        .order_by(ClassroomFile.uploaded_at.desc())
    ).all()
    qb_rows = db.scalars(
        select(ClassroomQuestionBank)
        .where(ClassroomQuestionBank.classroom_id == classroom.id)
        .order_by(ClassroomQuestionBank.shared_at.desc())
    ).all()
    courses: list[ClassroomCourseItem] = []
    for row in shared_rows:
        c = db.get(Course, row.course_id)
        if c is None:
            continue
        ver = db.scalar(
            select(CurriculumVersion)
            .where(CurriculumVersion.course_id == c.id)
            .order_by(CurriculumVersion.version_no.desc())
        )
        courses.append(
            ClassroomCourseItem(
                course_id=c.id,
                title=c.title,
                level=c.level,
                duration_weeks=c.duration_weeks,
                hours_per_week=c.hours_per_week,
                version_no=ver.version_no if ver else 1,
                shared_at=row.shared_at,
            )
        )
    return StudentJoinedClassroomItem(
        id=classroom.id,
        name=classroom.name,
        description=classroom.description,
        educator_name=owner.name if owner else "Educator",
        invite_token=classroom.invite_token,
        courses=courses,
        files=[
            ClassroomFileItem(
                id=f.id,
                title=f.title,
                filename=f.filename,
                file_size=f.file_size,
                uploaded_at=f.uploaded_at,
            )
            for f in file_rows
        ],
        question_banks=[
            ClassroomQuestionBankItem(
                id=qb.id,
                course_title=qb.course_title,
                subject_code=qb.subject_code,
                question_count=len(qb.questions_json or []),
                shared_at=qb.shared_at,
            )
            for qb in qb_rows
        ],
    )


@router.get("/student/classrooms", response_model=list[StudentJoinedClassroomItem])
def list_student_classrooms(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[StudentJoinedClassroomItem]:
    """List all classrooms the signed-in student has joined."""
    email = current_user.email.strip().lower()
    enrollments = db.scalars(
        select(ClassroomStudent)
        .where(ClassroomStudent.email == email)
        .order_by(ClassroomStudent.joined_at.desc())
    ).all()
    items: list[StudentJoinedClassroomItem] = []
    for enr in enrollments:
        cls = db.get(Classroom, enr.classroom_id)
        if cls is not None:
            items.append(_serialize_joined_classroom(db, cls))
    return items


@router.post("/student/join", response_model=StudentJoinedClassroomItem, status_code=status.HTTP_201_CREATED)
def student_join_by_token(
    payload: StudentPortalJoinRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentJoinedClassroomItem:
    """Enroll the signed-in student into a classroom using an invite link or token."""
    raw = payload.invite_token.strip()
    token = raw.rstrip("/").split("/")[-1] if "/" in raw else raw
    classroom = db.scalar(select(Classroom).where(Classroom.invite_token == token))
    if classroom is None:
        raise AppError("classroom_not_found", "Invalid classroom invite link or code", status_code=404)

    email = current_user.email.strip().lower()
    existing = db.scalar(
        select(ClassroomStudent).where(
            ClassroomStudent.classroom_id == classroom.id,
            ClassroomStudent.email == email,
        )
    )
    if existing is None:
        db.add(
            ClassroomStudent(
                classroom_id=classroom.id,
                name=current_user.name,
                email=email,
                password_hash=current_user.password_hash,
            )
        )
        db.commit()
    return _serialize_joined_classroom(db, classroom)


@router.get("/public/classroom/{invite_token}/question-banks/{qb_id}/export")
def export_classroom_question_bank(
    invite_token: str,
    qb_id: str,
    request: Request,
    format: Literal["pdf", "md"] = Query(default="pdf"),
    access_token: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> Response:
    from app.api.studio_tools import QuestionBankExportRequest, QuestionItem, export_question_bank

    classroom = db.scalar(select(Classroom).where(Classroom.invite_token == invite_token))
    if classroom is None:
        raise AppError("classroom_not_found", "Classroom invite link is invalid", status_code=404)
    _require_classroom_member(request, classroom, db, access_token_qs=access_token)

    qb = db.get(ClassroomQuestionBank, qb_id)
    if qb is None or qb.classroom_id != classroom.id:
        raise AppError("question_bank_not_found", "Shared question bank not found", status_code=404)

    export_req = QuestionBankExportRequest(
        course_title=qb.course_title,
        branch=qb.branch,
        regulation=qb.regulation,
        programme=qb.programme,
        subject_code=qb.subject_code,
        year_semester=qb.year_semester,
        include_answers=False,
        questions=[QuestionItem.model_validate(q) for q in (qb.questions_json or [])],
        format=format,
    )
    return export_question_bank(export_req)


@router.get("/public/classroom/{invite_token}/files/{file_id}/download")
def download_classroom_file(
    invite_token: str,
    file_id: str,
    request: Request,
    access_token: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> FileResponse:
    classroom = db.scalar(select(Classroom).where(Classroom.invite_token == invite_token))
    if classroom is None:
        raise AppError("classroom_not_found", "Classroom invite link is invalid", status_code=404)
    _require_classroom_member(request, classroom, db, access_token_qs=access_token)

    item = db.get(ClassroomFile, file_id)
    if item is None or item.classroom_id != classroom.id:
        raise AppError("file_not_found", "Shared file not found", status_code=404)
    file_path = Path(item.storage_path)
    if not file_path.exists():
        raise AppError("file_not_found", "File missing on server", status_code=404)
    return FileResponse(
        path=str(file_path),
        media_type=item.content_type,
        filename=item.filename,
    )

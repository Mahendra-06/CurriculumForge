import re
import secrets
import socket
from datetime import UTC, datetime, timedelta
from typing import Literal
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.courses import get_owned_course
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import get_current_user
from app.models import CourseBrief, CurriculumVersion, ShareLink, User
from app.schemas.curriculum import CurriculumContent
from app.services.export_service import render_curriculum_docx, render_curriculum_pdf

router = APIRouter(tags=["export-and-sharing"])


class ShareCreateRequest(BaseModel):
    expires_in_days: int | None = 30


class ShareLinkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    course_id: str
    version_id: str
    token: str
    expires_at: datetime | None
    revoked: bool
    created_at: datetime
    share_url: str = ""


class PublicSharedCurriculumResponse(BaseModel):
    course_title: str
    version_no: int
    content_json: dict


def _safe_filename(title: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", title.strip()).strip("_")
    return slug or "curriculum"


@router.get("/courses/{course_id}/export")
def export_curriculum(
    course_id: str,
    format: Literal["pdf", "docx"] = Query(default="pdf"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Export the latest curriculum version to PDF or DOCX."""
    course = get_owned_course(db, course_id, current_user.id)
    version = db.scalar(
        select(CurriculumVersion)
        .where(CurriculumVersion.course_id == course.id)
        .order_by(CurriculumVersion.version_no.desc())
    )
    if version is None:
        raise AppError("version_not_found", "No curriculum version available to export", status_code=404)

    curriculum = CurriculumContent.model_validate(version.content_json)
    latest_brief = db.scalar(
        select(CourseBrief)
        .where(CourseBrief.course_id == course.id)
        .order_by(CourseBrief.version.desc())
    )
    brief_json = latest_brief.brief_json if latest_brief else None
    filename = _safe_filename(course.title)

    if format == "docx":
        data = render_curriculum_docx(curriculum, brief_json=brief_json)
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="{filename}.docx"'},
        )

    data = render_curriculum_pdf(curriculum, brief_json=brief_json)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}.pdf"'},
    )


def _get_lan_ip() -> str | None:
    """Return this machine's LAN IPv4 address if available, else None."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
    except Exception:
        pass
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    return None


def _resolve_share_url(request: Request, token: str) -> str:
    """Build the cleanest shareable URL (configured PUBLIC_APP_URL, non-local origin, or LAN IP)."""
    settings = get_settings()
    if settings.public_app_url.strip():
        return f"{settings.public_app_url.strip().rstrip('/')}/share/{token}"

    origin = request.headers.get("origin") or str(request.base_url).rstrip("/")
    parsed = urlparse(origin)
    host = parsed.hostname or "127.0.0.1"
    if host in {"localhost", "127.0.0.1", "0.0.0.0"}:
        lan_ip = _get_lan_ip()
        if lan_ip:
            port_part = f":{parsed.port}" if parsed.port else ""
            return f"{parsed.scheme or 'http'}://{lan_ip}{port_part}/share/{token}"
    return f"{origin.rstrip('/')}/share/{token}"


@router.post(
    "/courses/{course_id}/share",
    response_model=ShareLinkResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_share_link(
    course_id: str,
    request: Request,
    payload: ShareCreateRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ShareLinkResponse:
    """Create a read-only public share link for the latest curriculum version."""
    course = get_owned_course(db, course_id, current_user.id)
    version = db.scalar(
        select(CurriculumVersion)
        .where(CurriculumVersion.course_id == course.id)
        .order_by(CurriculumVersion.version_no.desc())
    )
    if version is None:
        raise AppError("version_not_found", "Generate a curriculum before sharing", status_code=404)

    expires_at = None
    if payload and payload.expires_in_days:
        expires_at = datetime.now(UTC) + timedelta(days=payload.expires_in_days)

    link = ShareLink(
        course_id=course.id,
        version_id=version.id,
        token=secrets.token_urlsafe(24),
        expires_at=expires_at,
        revoked=False,
    )
    db.add(link)
    db.commit()
    db.refresh(link)
    resp = ShareLinkResponse.model_validate(link)
    resp.share_url = _resolve_share_url(request, link.token)
    return resp


@router.delete("/courses/{course_id}/share", status_code=status.HTTP_204_NO_CONTENT)
def revoke_share_links(
    course_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Revoke all active share links for a course."""
    course = get_owned_course(db, course_id, current_user.id)
    links = db.scalars(
        select(ShareLink).where(ShareLink.course_id == course.id, ShareLink.revoked.is_(False))
    ).all()
    for link in links:
        link.revoked = True
    db.commit()


def _get_valid_share_and_version(db: Session, token: str) -> tuple[ShareLink, CurriculumVersion]:
    """Validate a public share token and return (ShareLink, CurriculumVersion)."""
    link = db.scalar(select(ShareLink).where(ShareLink.token == token))
    if link is None or link.revoked:
        raise AppError("share_link_unavailable", "Share link is invalid or revoked", status_code=404)

    if link.expires_at is not None:
        exp = link.expires_at.replace(tzinfo=UTC) if link.expires_at.tzinfo is None else link.expires_at
        if exp <= datetime.now(UTC):
            raise AppError("share_link_expired", "Share link has expired", status_code=404)

    version = db.get(CurriculumVersion, link.version_id)
    if version is None:
        raise AppError("version_not_found", "Shared curriculum version not found", status_code=404)
    return link, version


@router.get("/public/share/{token}", response_model=PublicSharedCurriculumResponse)
def get_public_shared_curriculum(
    token: str,
    db: Session = Depends(get_db),
) -> PublicSharedCurriculumResponse:
    """Public read-only endpoint for viewing a shared curriculum."""
    link, version = _get_valid_share_and_version(db, token)
    return PublicSharedCurriculumResponse(
        course_title=link.course.title,
        version_no=version.version_no,
        content_json=version.content_json,
    )


@router.get("/public/share/{token}/export")
def export_public_shared_curriculum(
    token: str,
    format: Literal["pdf", "docx"] = Query(default="pdf"),
    db: Session = Depends(get_db),
) -> Response:
    """Public read-only endpoint to download a shared curriculum as PDF or DOCX."""
    link, version = _get_valid_share_and_version(db, token)
    curriculum = CurriculumContent.model_validate(version.content_json)
    filename = _safe_filename(link.course.title)
    latest_brief = db.scalar(
        select(CourseBrief)
        .where(CourseBrief.course_id == link.course_id)
        .order_by(CourseBrief.version.desc())
    )
    brief_json = latest_brief.brief_json if latest_brief else None

    if format == "docx":
        data = render_curriculum_docx(curriculum, brief_json=brief_json)
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="{filename}.docx"'},
        )

    data = render_curriculum_pdf(curriculum, brief_json=brief_json)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}.pdf"'},
    )

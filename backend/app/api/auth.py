from datetime import UTC, datetime

import requests as http_requests
from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    get_current_user,
    hash_password,
    hash_token,
    verify_password,
)
from app.models import RefreshToken, User
from app.schemas.auth import (
    GoogleLoginRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["auth"])

_google_request = None


def _get_google_request():
    """Return a cached google-auth Request backed by a pooled HTTP session."""
    global _google_request
    if _google_request is None:
        from google.auth.transport import requests as google_requests

        session = http_requests.Session()
        try:
            from cachecontrol import CacheControl

            session = CacheControl(session)
        except ImportError:
            pass
        _google_request = google_requests.Request(session=session)
    return _google_request


def _issue_tokens(db: Session, user: User) -> TokenResponse:
    access_token, expires_in = create_access_token(user.id, user.role)
    raw_refresh, expires_at = generate_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(raw_refresh),
            expires_at=expires_at,
        )
    )
    db.commit()
    return TokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Register a new educator account and issue initial tokens."""
    normalized_email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise AppError("email_taken", "An account with this email already exists", status_code=409)

    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.password),
        name=payload.name.strip(),
        role=payload.role,
    )
    db.add(user)
    db.flush()
    return _issue_tokens(db, user)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate an educator with email and password."""
    normalized_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise AppError("invalid_credentials", "Invalid email or password", status_code=401)
    return _issue_tokens(db, user)


def verify_google_id_token(token: str, client_id: str) -> dict:
    """Verify a Google ID token using google-auth with a cached HTTP session."""
    from google.oauth2 import id_token as google_id_token

    return google_id_token.verify_oauth2_token(
        token,
        _get_google_request(),
        client_id,
    )


@router.post("/google", response_model=TokenResponse)
def google_login(payload: GoogleLoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Sign in or register an educator using a verified Google ID token."""
    settings = get_settings()
    if not settings.google_client_id:
        raise AppError(
            "google_oauth_not_configured",
            "GOOGLE_CLIENT_ID is not configured on the server.",
            status_code=503,
        )

    try:
        claims = verify_google_id_token(payload.id_token, settings.google_client_id)
    except Exception as exc:
        raise AppError("invalid_google_token", "Invalid or expired Google token", status_code=401) from exc

    if not claims.get("email_verified"):
        raise AppError("email_not_verified", "Google account email is not verified", status_code=401)

    email = str(claims.get("email", "")).strip().lower()
    if not email:
        raise AppError("invalid_google_token", "Google token did not include an email", status_code=401)

    user = db.scalar(select(User).where(User.email == email))
    if payload.mode == "register" and user is not None:
        raise AppError(
            "email_taken",
            "An account with this email already exists. Please sign in.",
            status_code=409,
        )
    if payload.mode == "login" and user is None:
        raise AppError(
            "account_not_found",
            "No account found for this email. Please create an account first.",
            status_code=404,
        )
    if user is None:
        name = str(claims.get("name") or email.split("@")[0]).strip()[:120]
        user = User(
            email=email,
            password_hash="!google-oauth-only",
            name=name,
            role=payload.role,
        )
        db.add(user)
        db.flush()

    return _issue_tokens(db, user)


@router.post("/refresh", response_model=TokenResponse)
def refresh_session(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Rotate a valid refresh token and issue a new access/refresh pair."""
    token_record = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(payload.refresh_token))
    )
    if token_record is None or token_record.revoked:
        raise AppError("invalid_refresh_token", "Refresh token is invalid or revoked", status_code=401)

    expires_at = token_record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= datetime.now(UTC):
        raise AppError("expired_refresh_token", "Refresh token has expired", status_code=401)

    user = db.get(User, token_record.user_id)
    if user is None:
        raise AppError("unauthorized", "User no longer exists", status_code=401)

    token_record.revoked = True
    return _issue_tokens(db, user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(payload: LogoutRequest, db: Session = Depends(get_db)) -> None:
    """Revoke the provided refresh token."""
    token_record = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(payload.refresh_token))
    )
    if token_record is not None and not token_record.revoked:
        token_record.revoked = True
        db.commit()


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    """Return the authenticated user's profile."""
    return UserResponse.model_validate(current_user)

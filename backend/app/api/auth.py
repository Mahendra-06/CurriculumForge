import logging
import threading
import time
from datetime import UTC, datetime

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
logger = logging.getLogger(__name__)

_google_request = None
_google_request_lock = threading.Lock()


def _get_google_request():
    """Return a cached google-auth Request backed by a pooled HTTP session."""
    global _google_request
    if _google_request is None:
        with _google_request_lock:
            if _google_request is None:
                import requests as http_requests
                from google.auth import transport as google_transport
                from google.auth.transport import requests as google_requests

                class _CachedCertsResponse(google_transport.Response):
                    def __init__(self, status_code: int, headers: dict, data: bytes) -> None:
                        self._status = status_code
                        self._headers = headers
                        self._data = data

                    @property
                    def status(self) -> int:
                        return self._status

                    @property
                    def headers(self) -> dict:
                        return self._headers

                    @property
                    def data(self) -> bytes:
                        return self._data

                class _CachedGoogleRequest(google_transport.Request):
                    """Pooled google-auth Request with in-memory TTL caching for GET cert fetches."""

                    def __init__(self, base_request) -> None:
                        self._base = base_request
                        self._cache: dict[str, tuple[float, int, dict, bytes]] = {}
                        self._lock = threading.Lock()

                    def __call__(self, url, method="GET", body=None, headers=None, timeout=10, **kwargs):
                        if method == "GET" and body is None and "certs" in url:
                            now = time.monotonic()
                            with self._lock:
                                cached = self._cache.get(url)
                                if cached and cached[0] > now:
                                    return _CachedCertsResponse(cached[1], cached[2], cached[3])
                            resp = self._base(url, method=method, body=body, headers=headers, timeout=timeout, **kwargs)
                            if resp.status == 200:
                                ttl = 300.0
                                cc = str(resp.headers.get("cache-control", ""))
                                for part in cc.split(","):
                                    part = part.strip().lower()
                                    if part.startswith("max-age="):
                                        try:
                                            ttl = max(30.0, min(3600.0, float(part.split("=", 1)[1])))
                                        except ValueError:
                                            pass
                                with self._lock:
                                    self._cache[url] = (
                                        time.monotonic() + ttl,
                                        resp.status,
                                        dict(resp.headers),
                                        resp.data,
                                    )
                            return resp
                        return self._base(url, method=method, body=body, headers=headers, timeout=timeout, **kwargs)

                session = http_requests.Session()
                _google_request = _CachedGoogleRequest(google_requests.Request(session=session))
    return _google_request


def _role_label(role: str) -> str:
    return "Educator" if role in ("educator", "admin") else "Student"


def _role_article(role: str) -> str:
    return "an Educator" if role in ("educator", "admin") else "a Student"


def _assert_role_matches(user: User, requested_role: str | None) -> None:
    if not requested_role:
        return
    if user.role == requested_role or (requested_role == "educator" and user.role == "admin"):
        return
    expected = _role_label(user.role)
    expected_phrase = _role_article(user.role)
    selected_phrase = _role_article(requested_role)
    raise AppError(
        "role_mismatch",
        f"This email is registered as {expected_phrase} account, not {selected_phrase}. Switch 'I am a' to {expected} or use {selected_phrase} email.",
        status_code=403,
    )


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
    """Register a new educator or student account and issue initial tokens."""
    normalized_email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        existing_label = _role_label(existing.role)
        existing_phrase = _role_article(existing.role)
        requested_phrase = _role_article(payload.role)
        if existing.role != payload.role:
            raise AppError(
                "email_taken",
                f"This email already has {existing_phrase} account. Use a different email for {requested_phrase} account or sign in as {existing_label}.",
                status_code=409,
            )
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
    """Authenticate an educator or student with email, password, and optional role check."""
    normalized_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise AppError("invalid_credentials", "Invalid email or password", status_code=401)
    _assert_role_matches(user, payload.role)
    return _issue_tokens(db, user)


def verify_google_id_token(token: str, client_id: str) -> dict:
    """Verify a Google ID token using google-auth with a cached HTTP session."""
    from google.oauth2 import id_token as google_id_token

    return google_id_token.verify_oauth2_token(
        token,
        _get_google_request(),
        client_id,
        clock_skew_in_seconds=300,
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
        if any(cls.__name__ == "TransportError" for cls in type(exc).__mro__):
            logger.warning("Google certificate fetch failed: %s", exc)
            raise AppError(
                "google_verification_unavailable",
                "Could not reach Google verification servers. Check server internet/DNS and retry.",
                status_code=503,
            ) from exc
        detail = str(exc)
        logger.warning("Google ID token verification failed: %s", detail)
        if "recipient" in detail.lower() or "audience" in detail.lower():
            msg = "Google Client ID mismatch between frontend and backend configuration."
        elif "expired" in detail.lower() or "used too early" in detail.lower():
            msg = "Google token expired or clock mismatch detected. Please refresh and check system clock sync."
        else:
            msg = "Invalid or expired Google token"
        raise AppError("invalid_google_token", msg, status_code=401) from exc

    if not claims.get("email_verified"):
        raise AppError("email_not_verified", "Google account email is not verified", status_code=401)

    email = str(claims.get("email", "")).strip().lower()
    if not email:
        raise AppError("invalid_google_token", "Google token did not include an email", status_code=401)

    user = db.scalar(select(User).where(User.email == email))
    if payload.mode == "register" and user is not None:
        existing_phrase = _role_article(user.role)
        raise AppError(
            "email_taken",
            f"This email already has {existing_phrase} account. Please sign in.",
            status_code=409,
        )
    if payload.mode == "login" and user is None:
        raise AppError(
            "account_not_found",
            "No account found for this email. Please create an account first.",
            status_code=404,
        )
    if user is not None:
        _assert_role_matches(user, payload.role)
    else:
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

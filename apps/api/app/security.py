"""Security utilities: auth verification, API keys, file magic-byte checks, CSV neutralization, rate limit."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models import User

# Allowed magic-byte signatures (never trust client Content-Type header alone)
PDF_MAGIC = b"%PDF-"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"

CSV_DANGEROUS_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def hash_value(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def generate_api_key() -> tuple[str, str, str]:
    """Return (raw_key, sha256_hash, display_prefix)."""
    raw = f"bb_live_{secrets.token_urlsafe(24)}"
    return raw, hash_value(raw), raw[:14] + "..."


def sanitize_csv_cell(value: object) -> str:
    """Prevent Excel/Sheets CSV formula injection (CWE-1236)."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in CSV_DANGEROUS_PREFIXES:
        return "'" + text
    return text


def detect_allowed_file_type(data: bytes, filename: str) -> str:
    """Verify real file signature against allowlist (PDF, PNG, JPEG)."""
    if len(data) < 8:
        raise HTTPException(status_code=400, detail="File is empty or corrupted.")
    if data.startswith(PDF_MAGIC):
        return "application/pdf"
    if data.startswith(PNG_MAGIC):
        return "image/png"
    if data.startswith(JPEG_MAGIC):
        return "image/jpeg"
    raise HTTPException(
        status_code=400,
        detail=f"Unsupported file content for '{filename}'. Upload a valid PDF, PNG, or JPEG invoice.",
    )


def verify_hmac_sha256(body: bytes, signature: str, secret: str) -> bool:
    """Timing-safe webhook HMAC verification."""
    if not secret or not signature:
        return False
    expected = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature.strip().lower())


class InMemoryRateLimiter:
    """Simple per-process sliding window limiter (swap to Redis when scaling >1 instance)."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        bucket = self._hits[key]
        while bucket and now - bucket[0] > window_seconds:
            bucket.popleft()
        if len(bucket) >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Daily free trial limit reached. Sign up free for 10 invoices/month.",
            )
        bucket.append(now)

    def reset(self) -> None:
        self._hits.clear()


rate_limiter = InMemoryRateLimiter()


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _get_or_create_user(db: Session, email: str, auth_provider_id: str) -> User:
    user = db.query(User).filter(User.auth_provider_id == auth_provider_id).first()
    if user:
        return user
    user = db.query(User).filter(User.email == email).first()
    if user:
        return user
    user = User(
        email=email,
        auth_provider_id=auth_provider_id,
        plan="free",
        credits_remaining=10,
        monthly_quota=10,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_current_user(
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    """Authenticate via API Key (for MCP/n8n), Supabase JWT (prod), or dev demo header."""
    if x_api_key:
        key_hash = hash_value(x_api_key.strip())
        user = db.query(User).filter(User.api_key_hash == key_hash).first()
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key.")
        return user

    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        # Local/CI demo token support (hard-blocked when ALLOW_DEMO_AUTH=false)
        if settings.allow_demo_auth and token.startswith("demo:"):
            email = token.split(":", 1)[1].strip().lower() or "demo@billbridge.local"
            return _get_or_create_user(db, email=email, auth_provider_id=f"demo:{email}")

        if not settings.supabase_jwt_secret:
            raise HTTPException(status_code=401, detail="JWT authentication is not configured.")
        try:
            payload = jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                options={"verify_aud": False},
            )
            sub = str(payload.get("sub", ""))
            email = str(payload.get("email", "")).lower()
            if not sub or not email:
                raise HTTPException(status_code=401, detail="JWT missing sub/email claims.")
            return _get_or_create_user(db, email=email, auth_provider_id=sub)
        except jwt.PyJWTError as exc:
            raise HTTPException(status_code=401, detail=f"Invalid token: {exc}") from exc

    if settings.allow_demo_auth:
        return _get_or_create_user(
            db,
            email="demo@billbridge.local",
            auth_provider_id="demo:demo@billbridge.local",
        )

    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

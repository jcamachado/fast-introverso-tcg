import base64
import hashlib
import hmac
import logging
import os
import secrets
import time
from typing import Optional

from passlib.context import CryptContext
from fastapi import Request, HTTPException, Depends
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models import User
from app.database import get_db

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
logger = logging.getLogger(__name__)

SESSION_COOKIE_NAME = "session"
SESSION_MAX_AGE_SECONDS = 14 * 24 * 60 * 60
_secure_cookie_setting = os.getenv("SESSION_COOKIE_SECURE")
if _secure_cookie_setting is None:
    SESSION_COOKIE_SECURE = os.getenv("ENVIRONMENT", "development").strip().lower() in {
        "production",
        "prod",
    }
else:
    SESSION_COOKIE_SECURE = _secure_cookie_setting.strip().lower() in {
        "1",
        "true",
        "yes",
    }
_SESSION_SECRET = (
    os.getenv("SESSION_SECRET_KEY") or os.getenv("SECRET_KEY")
)
if _SESSION_SECRET:
    _SESSION_SECRET_BYTES = _SESSION_SECRET.encode("utf-8")
else:
    _SESSION_SECRET_BYTES = secrets.token_bytes(32)
    logger.warning(
        "SESSION_SECRET_KEY is not configured; sessions will expire when this "
        "process restarts. Configure SESSION_SECRET_KEY for persistent sessions."
    )

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

async def authenticate_user(
    db: AsyncSession,
    username: str,
    password: str,
) -> Optional[User]:
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()
    
    if not user or not verify_password(password, user.password_hash):
        return None
    return user

def get_session_secret_key() -> str:
    return hashlib.sha256(_SESSION_SECRET_BYTES).hexdigest()


def create_session_token(user_id: int, *, issued_at: Optional[int] = None) -> str:
    timestamp = int(time.time()) if issued_at is None else int(issued_at)
    payload = f"{int(user_id)}.{timestamp}"
    signature = hmac.new(
        _SESSION_SECRET_BYTES,
        payload.encode("ascii"),
        hashlib.sha256,
    ).digest()
    encoded_signature = base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
    return f"{payload}.{encoded_signature}"


def get_session_user_id(
    token: Optional[str],
    *,
    now: Optional[int] = None,
) -> Optional[int]:
    if not token or len(token) > 256:
        return None

    try:
        user_id_text, issued_at_text, encoded_signature = token.split(".", 2)
        user_id = int(user_id_text)
        issued_at = int(issued_at_text)
        if user_id <= 0:
            return None

        payload = f"{user_id}.{issued_at}"
        expected_signature = hmac.new(
            _SESSION_SECRET_BYTES,
            payload.encode("ascii"),
            hashlib.sha256,
        ).digest()
        supplied_signature = base64.urlsafe_b64decode(
            encoded_signature + "=" * (-len(encoded_signature) % 4)
        )
    except (ValueError, UnicodeError):
        return None

    if not hmac.compare_digest(supplied_signature, expected_signature):
        return None

    current_time = int(time.time()) if now is None else int(now)
    if issued_at > current_time + 60:
        return None
    if current_time - issued_at > SESSION_MAX_AGE_SECONDS:
        return None
    return user_id


def set_session_cookie(response: Response, user_id: int) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=create_session_token(user_id),
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        secure=SESSION_COOKIE_SECURE,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        secure=SESSION_COOKIE_SECURE,
        httponly=True,
        samesite="lax",
    )
    # Remove the old, unsigned cookie while migrating existing browsers.
    response.delete_cookie(key="user_id", path="/")


async def get_current_user(request: Request, db: AsyncSession = Depends(get_db)):
    user_id = get_session_user_id(request.cookies.get(SESSION_COOKIE_NAME))
    if user_id is None:
        raise HTTPException(status_code=401, detail="Not authenticated")

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid user")
    return user

async def get_current_admin_user(current_user: User = Depends(get_current_user)):
    if not current_user.can_admin:
        raise HTTPException(status_code=403, detail="Admin privileges required")
    return current_user

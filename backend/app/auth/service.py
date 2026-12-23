import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from redis.exceptions import RedisError
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.auth.models import LoginSession, User
from app.core.config import Settings, get_settings
from app.database.session import get_session

hasher = PasswordHasher()
dummy_hash = hasher.hash(secrets.token_urlsafe(32))
DB = Annotated[Session, Depends(get_session)]


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def password_matches(encoded: str, password: str) -> bool:
    try:
        return hasher.verify(encoded, password)
    except (VerificationError, InvalidHashError):
        return False


def seed_users(session: Session, settings: Settings):
    """Explicit development accounts. Changing their configured password revokes sessions."""
    if settings.demo_admin_username == settings.demo_viewer_username:
        raise ValueError("Demo account usernames must differ")
    for username, password, role in (
        (settings.demo_admin_username, settings.demo_admin_password, "admin"),
        (settings.demo_viewer_username, settings.demo_viewer_password, "readonly"),
    ):
        plain = password.get_secret_value()
        if not 12 <= len(plain) <= 128:
            raise ValueError("Demo passwords must contain 12 to 128 characters")
        user = session.scalar(select(User).where(User.username == username))
        if user is None:
            session.add(User(username=username, password_hash=hasher.hash(plain), role=role))
        elif not password_matches(user.password_hash, plain) or user.role != role:
            user.password_hash, user.role = hasher.hash(plain), role
            session.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
    session.flush()


def current_user(session: DB, noc_session: Annotated[str | None, Cookie()] = None) -> User:
    if not noc_session or len(noc_session) != 64:
        raise HTTPException(401, "Sign in to continue")
    login = session.get(LoginSession, digest(noc_session))
    if login is None or login.expires_at <= datetime.now(UTC):
        raise HTTPException(401, "Session expired. Sign in again")
    user = session.get(User, login.user_id)
    if user is None:
        raise HTTPException(401, "Session unavailable")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def csrf_guard(request: Request):
    # A custom header requires a CORS preflight; this API grants no cross-origin access.
    # Also reject browser origins other than the configured local frontend/API.
    origin = request.headers.get("origin")
    allowed = {get_settings().frontend_origin, get_settings().backend_origin}
    if request.headers.get("x-noc-request") != "1" or (origin and origin not in allowed):
        raise HTTPException(403, "Request origin rejected")


def admin_user(user: CurrentUser, _: Annotated[None, Depends(csrf_guard)]) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Admin / Demo Operator access required")
    return user


AdminUser = Annotated[User, Depends(admin_user)]


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    role: Literal["admin", "readonly"]


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=80, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=1, max_length=128)


router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.post("/login", response_model=UserRead, dependencies=[Depends(csrf_guard)])
def login(body: Credentials, request: Request, response: Response, session: DB):
    try:
        # Atomic increments with expiry, bounded by username plus a global burst budget.
        script = (
            "local n=redis.call('INCR',KEYS[1]); "
            "if n==1 then redis.call('EXPIRE',KEYS[1],60) end; return n"
        )
        for key, limit in ((digest(body.username), 10), ("global", 100)):
            if request.app.state.redis.eval(script, 1, "noc:login:" + key) > limit:
                raise HTTPException(
                    429,
                    "Too many sign-in attempts. Try again in one minute",
                    headers={"Retry-After": "60"},
                )
    except RedisError:
        raise HTTPException(503, "Sign-in temporarily unavailable") from None
    user = session.scalar(select(User).where(User.username == body.username))
    valid = password_matches(user.password_hash if user else dummy_hash, body.password)
    if not user or not valid:
        raise HTTPException(401, "Invalid username or password")
    if hasher.check_needs_rehash(user.password_hash):
        user.password_hash = hasher.hash(body.password)
    now = datetime.now(UTC)
    session.execute(delete(LoginSession).where(LoginSession.expires_at <= now))
    # Rotate any session presented at sign-in.
    old = request.cookies.get("noc_session")
    if old:
        session.execute(delete(LoginSession).where(LoginSession.token_hash == digest(old)))
    token = secrets.token_hex(32)
    session.add(
        LoginSession(token_hash=digest(token), user_id=user.id, expires_at=now + timedelta(hours=8))
    )
    session.commit()
    response.set_cookie(
        "noc_session",
        token,
        max_age=28800,
        httponly=True,
        secure=get_settings().cookie_secure,
        samesite="strict",
        path="/",
    )
    return user


@router.get("/me", response_model=UserRead)
def me(user: CurrentUser):
    return user


@router.post("/logout", status_code=204, dependencies=[Depends(csrf_guard)])
def logout(request: Request, response: Response, session: DB):
    token = request.cookies.get("noc_session")
    if token:
        session.execute(delete(LoginSession).where(LoginSession.token_hash == digest(token)))
        session.commit()
    response.delete_cookie(
        "noc_session",
        path="/",
        httponly=True,
        secure=get_settings().cookie_secure,
        samesite="strict",
    )

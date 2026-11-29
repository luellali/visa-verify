import uuid
from collections.abc import Generator
from typing import Annotated
from urllib.parse import urlparse

import httpx
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.core import security
from app.core.config import settings
from app.core.db import engine
from app.models import TokenPayload, User

reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/login/access-token"
)


def get_db() -> Generator[Session]:
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_db)]
TokenDep = Annotated[str, Depends(reusable_oauth2)]


def get_current_user(session: SessionDep, token: TokenDep) -> User:
    if settings.AUTH_PROVIDER == "supabase":
        return get_supabase_user(session, token)
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[security.ALGORITHM]
        )
        token_data = TokenPayload(**payload)
    except InvalidTokenError, ValidationError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Could not validate credentials",
        )
    user = session.get(User, token_data.sub)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_current_active_superuser(current_user: CurrentUser) -> User:
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=403, detail="The user doesn't have enough privileges"
        )
    return current_user


def get_supabase_user(session: Session, token: str) -> User:
    """Verify a user session against the configured Supabase Auth server.

    Fail closed; never fall back to local tokens while Supabase is selected.
    """
    parsed = urlparse(settings.SUPABASE_URL)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or not parsed.hostname.endswith(".supabase.co")
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in ("", "/")
        or bool(parsed.query)
        or bool(parsed.fragment)
        or not settings.SUPABASE_PUBLISHABLE_KEY
    ):
        raise HTTPException(status_code=503, detail="Supabase Auth is not configured")
    try:
        response = httpx.get(
            settings.SUPABASE_URL.rstrip("/") + "/auth/v1/user",
            headers={
                "apikey": settings.SUPABASE_PUBLISHABLE_KEY,
                "Authorization": f"Bearer {token}",
            },
            timeout=10,
        )
        if response.status_code in (401, 403):
            raise HTTPException(status_code=401, detail="Invalid Supabase session")
        response.raise_for_status()
        data = response.json()
        user_id = uuid.UUID(data["id"])
        email = data["email"]
        if not isinstance(email, str) or not email or len(email) > 255:
            raise ValueError("Invalid email")
    except httpx.HTTPError, ValueError, KeyError, TypeError:
        raise HTTPException(status_code=503, detail="Unable to verify Supabase session")
    user = session.get(User, user_id)
    if user is None:
        try:
            user = User(
                id=user_id,
                email=email,
                hashed_password="!supabase",
                auth_provider="supabase",
            )
            session.add(user)
            session.commit()
            session.refresh(user)
        except IntegrityError:
            session.rollback()
            user = session.get(User, user_id)
            if user is None:
                raise HTTPException(
                    status_code=409,
                    detail="Email is already associated with another account",
                )
    if user.auth_provider != "supabase" or not user.is_active:
        raise HTTPException(status_code=403, detail="Account is not available")
    return user

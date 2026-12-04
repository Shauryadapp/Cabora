from datetime import datetime, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.database import get_db
from app.models.refresh_session import RefreshSession
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    MessageResponse,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)


router = APIRouter(prefix="/auth", tags=["Authentication"])
bearer_scheme = HTTPBearer(auto_error=False)


def unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token.",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
    db: AsyncSession = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized()

    try:
        payload = decode_token(credentials.credentials)

        if payload.get("type") != "access":
            raise unauthorized()

        user_id = int(payload["sub"])

    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise unauthorized()

    user = await db.get(User, user_id)

    if user is None or not user.is_active:
        raise unauthorized()

    return user


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    data: RegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    user = User(
        full_name=data.full_name,
        email=str(data.email).lower(),
        phone=data.phone,
        password_hash=hash_password(data.password),
        role="customer",
    )

    db.add(user)

    try:
        await db.commit()
        await db.refresh(user)
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with that email or phone already exists.",
        )

    return user


@router.post("/login", response_model=TokenResponse)
async def login(
    data: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    identifier = data.email_or_phone.strip()

    if "@" in identifier:
        statement = select(User).where(
            User.email == identifier.lower()
        )
    else:
        statement = select(User).where(
            User.phone == identifier
        )

    result = await db.execute(statement)
    user = result.scalar_one_or_none()

    if (
        user is None
        or not user.is_active
        or not verify_password(data.password, user.password_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email/phone or password.",
        )

    access_token = create_access_token(user.id)
    refresh_token, jti, expires_at = create_refresh_token(user.id)

    db.add(
        RefreshSession(
            jti=jti,
            user_id=user.id,
            expires_at=expires_at,
        )
    )
    await db.commit()

    return TokenResponse(
    access_token=access_token,
    refresh_token=refresh_token,
    user=UserResponse.model_validate(user),

    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_tokens(
    data: RefreshRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        payload = decode_token(data.refresh_token)

        if payload.get("type") != "refresh":
            raise unauthorized()

        user_id = int(payload["sub"])
        jti = payload["jti"]

    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise unauthorized()

    result = await db.execute(
        select(RefreshSession).where(
            RefreshSession.jti == jti,
            RefreshSession.user_id == user_id,
        )
    )
    session = result.scalar_one_or_none()

    if session is None or session.revoked_at is not None:
        raise unauthorized()

    expires_at = session.expires_at

    # SQLite may return a timezone-naive datetime.
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at <= datetime.now(timezone.utc):
        raise unauthorized()

    user = await db.get(User, user_id)

    if user is None or not user.is_active:
        raise unauthorized()

    # Rotate refresh sessions so the old token cannot be reused.
    session.revoked_at = datetime.now(timezone.utc)

    access_token = create_access_token(user.id)
    refresh_token, new_jti, new_expires_at = create_refresh_token(user.id)

    db.add(
        RefreshSession(
            jti=new_jti,
            user_id=user.id,
            expires_at=new_expires_at,
        )
    )

    await db.commit()

    return TokenResponse(
    access_token=access_token,
    refresh_token=refresh_token,
    user=UserResponse.model_validate(user),
)


@router.post("/logout", response_model=MessageResponse)
async def logout(
    data: RefreshRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        payload = decode_token(data.refresh_token)

        if payload.get("type") != "refresh":
            raise unauthorized()

        user_id = int(payload["sub"])
        jti = payload["jti"]

    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise unauthorized()

    if user_id != current_user.id:
        raise unauthorized()

    result = await db.execute(
        select(RefreshSession).where(
            RefreshSession.jti == jti,
            RefreshSession.user_id == current_user.id,
        )
    )
    session = result.scalar_one_or_none()

    if session is None or session.revoked_at is not None:
        raise unauthorized()

    session.revoked_at = datetime.now(timezone.utc)
    await db.commit()

    return MessageResponse(message="Logged out successfully.")


@router.get("/profile", response_model=UserResponse)
async def get_profile(
    current_user: User = Depends(get_current_user),
):
    return current_user
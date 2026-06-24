import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..database import get_db
from ..dependencies import get_current_user
from ..models import User
from ..redis_client import redis_client
from ..schemas.auth import AccessToken, LoginRequest, RefreshRequest, Token
from ..schemas.user import UserCreate, UserOut
from ..services import auth_service, email_service

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE = "mb_refresh"


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/auth",
    )


async def _issue_tokens(response: Response, user: User) -> Token:
    access = auth_service.create_access_token(user.id, user.role)
    refresh, jti, expire = auth_service.create_refresh_token(user.id)
    # remember the active refresh jti for this user (rotation/blacklist)
    try:
        await redis_client.set(
            f"refresh:{jti}",
            str(user.id),
            ex=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        )
    except Exception:
        pass
    _set_refresh_cookie(response, refresh)
    return Token(access_token=access, refresh_token=refresh, user=UserOut.model_validate(user))


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
async def register(
    payload: UserCreate,
    response: Response,
    background: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    existing = await db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    user = User(
        email=payload.email.lower(),
        name=payload.name,
        password_hash=auth_service.hash_password(payload.password),
        role="user",
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    background.add_task(email_service.send_welcome_email, user.name, user.email)
    return await _issue_tokens(response, user)


@router.post("/login", response_model=Token)
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    user = await db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not auth_service.verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated")
    return await _issue_tokens(response, user)


@router.post("/refresh", response_model=AccessToken)
async def refresh(
    payload: RefreshRequest | None = None,
    db: AsyncSession = Depends(get_db),
):
    token = payload.refresh_token if payload else None
    if not token:
        raise HTTPException(status_code=401, detail="No refresh token provided")
    try:
        data = auth_service.decode_token(token)
        if data.get("type") != "refresh":
            raise ValueError("wrong token type")
        jti = data["jti"]
        user_id = uuid.UUID(data["sub"])
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    # must still be a known, non-blacklisted refresh token
    try:
        known = await redis_client.get(f"refresh:{jti}")
        if known is None:
            raise HTTPException(status_code=401, detail="Refresh token revoked")
    except HTTPException:
        raise
    except Exception:
        pass  # if redis is down, fall back to signature validity only

    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found")
    return AccessToken(access_token=auth_service.create_access_token(user.id, user.role))


@router.post("/logout")
async def logout(
    payload: RefreshRequest | None = None,
    response: Response = None,
):
    token = payload.refresh_token if payload else None
    if token:
        try:
            data = auth_service.decode_token(token)
            await redis_client.delete(f"refresh:{data.get('jti')}")
        except Exception:
            pass
    if response is not None:
        response.delete_cookie(REFRESH_COOKIE, path="/auth")
    return {"detail": "Logged out"}


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return user

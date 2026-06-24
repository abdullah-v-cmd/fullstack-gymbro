import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..dependencies import get_current_user, require_admin
from ..models import Subscription, User
from ..schemas.subscription import SubscriptionOut
from ..schemas.user import (
    AdminResetPassword,
    AdminUserCreate,
    ChangePassword,
    UserOut,
    UserUpdate,
)
from ..services import auth_service

router = APIRouter(prefix="/users", tags=["users"])


# ---- self-service (any logged-in user) ----

@router.post("/me/change-password")
async def change_password(
    payload: ChangePassword,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not auth_service.verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    user.password_hash = auth_service.hash_password(payload.new_password)
    user.must_change_password = False
    await db.commit()
    return {"detail": "Password updated successfully"}


# ---- admin only ----

@router.get("/", response_model=list[UserOut], dependencies=[Depends(require_admin)])
async def list_users(
    db: AsyncSession = Depends(get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):
    rows = await db.scalars(
        select(User).order_by(User.created_at.desc()).offset(skip).limit(limit)
    )
    return list(rows)


@router.post(
    "/",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
async def create_user(payload: AdminUserCreate, db: AsyncSession = Depends(get_db)):
    existing = await db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing:
        raise HTTPException(status_code=409, detail="Email already in use")
    role = payload.role if payload.role in ("user", "admin") else "user"
    user = User(
        email=payload.email.lower(),
        name=payload.name,
        password_hash=auth_service.hash_password(payload.password),
        role=role,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.patch("/{user_id}", response_model=UserOut, dependencies=[Depends(require_admin)])
async def update_user(
    user_id: uuid.UUID, payload: UserUpdate, db: AsyncSession = Depends(get_db)
):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    data = payload.model_dump(exclude_unset=True)
    if "role" in data and data["role"] not in ("user", "admin"):
        raise HTTPException(status_code=400, detail="Invalid role")
    for key, value in data.items():
        setattr(user, key, value)
    await db.commit()
    await db.refresh(user)
    return user


@router.post(
    "/{user_id}/reset-password", dependencies=[Depends(require_admin)]
)
async def admin_reset_password(
    user_id: uuid.UUID, payload: AdminResetPassword, db: AsyncSession = Depends(get_db)
):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    user.password_hash = auth_service.hash_password(payload.new_password)
    user.must_change_password = True
    await db.commit()
    return {"detail": "Password reset. User must change it on next login."}


@router.get(
    "/{user_id}/subscriptions",
    response_model=list[SubscriptionOut],
    dependencies=[Depends(require_admin)],
)
async def user_subscriptions(user_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    from sqlalchemy.orm import selectinload

    rows = await db.scalars(
        select(Subscription)
        .where(Subscription.user_id == user_id)
        .options(selectinload(Subscription.plan))
        .order_by(Subscription.created_at.desc())
    )
    return list(rows)


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
)
async def delete_user(
    user_id: uuid.UUID,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    if user_id == admin.id:
        raise HTTPException(status_code=400, detail="You cannot delete your own account")
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    await db.delete(user)
    await db.commit()
    return None

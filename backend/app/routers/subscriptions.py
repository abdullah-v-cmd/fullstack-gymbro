import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..config import settings
from ..database import get_db
from ..dependencies import get_current_user, require_admin
from ..models import Plan, Subscription, User
from ..schemas.subscription import (
    SubscriptionAdminOut,
    SubscriptionCreate,
    SubscriptionExtend,
    SubscriptionOut,
    SubscriptionUpdate,
)
from ..services import email_service, subscription_service

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------- user

@router.post("/", response_model=SubscriptionOut, status_code=status.HTTP_201_CREATED)
async def subscribe(
    payload: SubscriptionCreate,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    plan = await db.get(Plan, payload.plan_id)
    if plan is None or not plan.is_active:
        raise HTTPException(status_code=404, detail="Plan not available")

    # cancel any currently active subscriptions (one active plan per user)
    await db.execute(
        update(Subscription)
        .where(Subscription.user_id == user.id, Subscription.status == "active")
        .values(status="cancelled")
    )

    expires = _now() + timedelta(days=plan.duration_days)
    sub = Subscription(
        user_id=user.id,
        plan_id=plan.id,
        status="active",
        expires_at=expires,
    )
    db.add(sub)
    await db.commit()
    await db.refresh(sub)
    sub.plan = plan

    await subscription_service.cache_active_subscription(user.id, expires)

    # fire emails in background (keeps the response fast)
    background.add_task(
        email_service.send_subscription_confirmation,
        user.name, user.email, plan.name, float(plan.price_gbp),
        sub.started_at, sub.expires_at, plan.features,
    )
    background.add_task(
        email_service.send_admin_new_subscription,
        settings.ADMIN_EMAIL, user.name, user.email, plan.name, float(plan.price_gbp),
    )
    return sub


@router.get("/me", response_model=SubscriptionOut | None)
async def my_subscription(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    sub = await db.scalar(
        select(Subscription)
        .where(Subscription.user_id == user.id, Subscription.status == "active")
        .options(selectinload(Subscription.plan))
        .order_by(Subscription.created_at.desc())
    )
    return sub


@router.post("/me/extend", response_model=SubscriptionOut)
async def extend_my_subscription(
    payload: SubscriptionExtend,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    sub = await db.scalar(
        select(Subscription)
        .where(Subscription.user_id == user.id, Subscription.status == "active")
        .options(selectinload(Subscription.plan))
        .order_by(Subscription.created_at.desc())
    )
    if sub is None:
        raise HTTPException(status_code=404, detail="No active subscription to extend")

    if payload.extra_days and payload.extra_days > 0:
        extra = payload.extra_days
    else:
        plan = await db.get(Plan, payload.plan_id or sub.plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail="Plan not found")
        extra = plan.duration_days

    base = sub.expires_at
    if base.tzinfo is None:
        base = base.replace(tzinfo=timezone.utc)
    base = max(base, _now())
    sub.expires_at = base + timedelta(days=extra)
    await db.commit()
    await db.refresh(sub)

    await subscription_service.cache_active_subscription(user.id, sub.expires_at)
    background.add_task(
        email_service.send_subscription_confirmation,
        user.name, user.email, sub.plan.name, float(sub.plan.price_gbp),
        sub.started_at, sub.expires_at, sub.plan.features,
    )
    return sub


@router.delete("/me", status_code=status.HTTP_200_OK)
async def cancel_my_subscription(
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    sub = await db.scalar(
        select(Subscription)
        .where(Subscription.user_id == user.id, Subscription.status == "active")
        .options(selectinload(Subscription.plan))
        .order_by(Subscription.created_at.desc())
    )
    if sub is None:
        raise HTTPException(status_code=404, detail="No active subscription")
    sub.status = "cancelled"
    plan_name = sub.plan.name if sub.plan else "membership"
    await db.commit()
    await subscription_service.invalidate_subscription_cache(user.id)
    background.add_task(
        email_service.send_subscription_cancelled, user.name, user.email, plan_name
    )
    return {"detail": "Subscription cancelled"}


# ---------------------------------------------------------------- admin

@router.get(
    "/",
    response_model=list[SubscriptionAdminOut],
    dependencies=[Depends(require_admin)],
)
async def list_subscriptions(
    db: AsyncSession = Depends(get_db),
    status_filter: str | None = Query(None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):
    stmt = (
        select(Subscription)
        .options(selectinload(Subscription.plan), selectinload(Subscription.user))
        .order_by(Subscription.created_at.desc())
    )
    if status_filter in ("active", "expired", "cancelled"):
        stmt = stmt.where(Subscription.status == status_filter)
    rows = await db.scalars(stmt.offset(skip).limit(limit))
    return list(rows)


@router.patch(
    "/{sub_id}",
    response_model=SubscriptionAdminOut,
    dependencies=[Depends(require_admin)],
)
async def admin_update_subscription(
    sub_id: uuid.UUID, payload: SubscriptionUpdate, db: AsyncSession = Depends(get_db)
):
    sub = await db.scalar(
        select(Subscription)
        .where(Subscription.id == sub_id)
        .options(selectinload(Subscription.plan), selectinload(Subscription.user))
    )
    if sub is None:
        raise HTTPException(status_code=404, detail="Subscription not found")

    data = payload.model_dump(exclude_unset=True)
    if data.get("status") and data["status"] not in ("active", "expired", "cancelled"):
        raise HTTPException(status_code=400, detail="Invalid status")
    for key, value in data.items():
        setattr(sub, key, value)
    await db.commit()
    await db.refresh(sub)

    if sub.status == "active":
        await subscription_service.cache_active_subscription(sub.user_id, sub.expires_at)
    else:
        await subscription_service.invalidate_subscription_cache(sub.user_id)
    return sub


@router.delete(
    "/{sub_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
)
async def admin_delete_subscription(
    sub_id: uuid.UUID, db: AsyncSession = Depends(get_db)
):
    sub = await db.get(Subscription, sub_id)
    if sub is None:
        raise HTTPException(status_code=404, detail="Subscription not found")
    user_id = sub.user_id
    await db.delete(sub)
    await db.commit()
    await subscription_service.invalidate_subscription_cache(user_id)
    return None

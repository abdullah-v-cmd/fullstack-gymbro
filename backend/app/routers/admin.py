from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..database import get_db
from ..dependencies import require_admin
from ..models import Message, Subscription, User
from ..schemas.subscription import SubscriptionAdminOut

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/stats")
async def dashboard_stats(db: AsyncSession = Depends(get_db)):
    total_users = await db.scalar(select(func.count(User.id)))
    active_subs = await db.scalar(
        select(func.count(Subscription.id)).where(Subscription.status == "active")
    )
    expired_subs = await db.scalar(
        select(func.count(Subscription.id)).where(Subscription.status == "expired")
    )
    cancelled_subs = await db.scalar(
        select(func.count(Subscription.id)).where(Subscription.status == "cancelled")
    )
    unread_messages = await db.scalar(
        select(func.count(Message.id)).where(Message.is_read.is_(False))
    )
    total_messages = await db.scalar(select(func.count(Message.id)))
    return {
        "total_users": total_users or 0,
        "active_subscriptions": active_subs or 0,
        "expired_subscriptions": expired_subs or 0,
        "cancelled_subscriptions": cancelled_subs or 0,
        "unread_messages": unread_messages or 0,
        "total_messages": total_messages or 0,
    }


@router.get("/recent-subscriptions", response_model=list[SubscriptionAdminOut])
async def recent_subscriptions(db: AsyncSession = Depends(get_db)):
    rows = await db.scalars(
        select(Subscription)
        .options(selectinload(Subscription.plan), selectinload(Subscription.user))
        .order_by(Subscription.created_at.desc())
        .limit(10)
    )
    return list(rows)

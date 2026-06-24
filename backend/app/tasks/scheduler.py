import logging
from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from ..database import SessionLocal
from ..models import Subscription
from ..services import email_service, subscription_service

logger = logging.getLogger("musclebros.scheduler")

scheduler = AsyncIOScheduler(timezone="UTC")


async def check_expired_subscriptions() -> int:
    """Expire active subs whose time is up, email the member, clear cache."""
    now = datetime.now(timezone.utc)
    processed = 0
    async with SessionLocal() as db:
        rows = await db.scalars(
            select(Subscription)
            .where(
                Subscription.expires_at <= now,
                Subscription.status == "active",
                Subscription.notified_expiry.is_(False),
            )
            .options(selectinload(Subscription.plan), selectinload(Subscription.user))
        )
        for sub in rows:
            sub.status = "expired"
            sub.notified_expiry = True
            if sub.user and sub.plan:
                await email_service.send_subscription_expired(
                    sub.user.name, sub.user.email, sub.plan.name
                )
            await subscription_service.invalidate_subscription_cache(sub.user_id)
            processed += 1
        await db.commit()
    if processed:
        logger.info("Expired %d subscription(s)", processed)
    return processed


def start_scheduler() -> None:
    if scheduler.running:
        return
    # Run once an hour so short test subscriptions also get picked up promptly.
    scheduler.add_job(
        check_expired_subscriptions,
        "interval",
        hours=1,
        id="expiry_check",
        replace_existing=True,
        next_run_time=datetime.now(timezone.utc),
    )
    scheduler.start()
    logger.info("Expiry scheduler started")


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)

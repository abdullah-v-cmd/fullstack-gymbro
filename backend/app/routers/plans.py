import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..dependencies import require_admin
from ..models import Plan
from ..redis_client import redis_client
from ..schemas.plan import PlanCreate, PlanOut, PlanUpdate

router = APIRouter(prefix="/plans", tags=["plans"])

CACHE_KEY = "plans:active"
CACHE_TTL = 300  # 5 minutes


async def _invalidate_cache() -> None:
    try:
        await redis_client.delete(CACHE_KEY)
    except Exception:
        pass


@router.get("/", response_model=list[PlanOut])
async def list_active_plans(db: AsyncSession = Depends(get_db)):
    # Try cache
    try:
        cached = await redis_client.get(CACHE_KEY)
        if cached:
            return json.loads(cached)
    except Exception:
        pass

    rows = await db.scalars(
        select(Plan).where(Plan.is_active.is_(True)).order_by(Plan.price_gbp.asc())
    )
    plans = [PlanOut.model_validate(p) for p in rows]

    try:
        await redis_client.set(
            CACHE_KEY,
            json.dumps([json.loads(p.model_dump_json()) for p in plans]),
            ex=CACHE_TTL,
        )
    except Exception:
        pass
    return plans


@router.get("/all", response_model=list[PlanOut], dependencies=[Depends(require_admin)])
async def list_all_plans(db: AsyncSession = Depends(get_db)):
    rows = await db.scalars(select(Plan).order_by(Plan.price_gbp.asc()))
    return list(rows)


@router.post(
    "/",
    response_model=PlanOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
async def create_plan(payload: PlanCreate, db: AsyncSession = Depends(get_db)):
    plan = Plan(**payload.model_dump())
    db.add(plan)
    await db.commit()
    await db.refresh(plan)
    await _invalidate_cache()
    return plan


@router.patch("/{plan_id}", response_model=PlanOut, dependencies=[Depends(require_admin)])
async def update_plan(
    plan_id: uuid.UUID, payload: PlanUpdate, db: AsyncSession = Depends(get_db)
):
    plan = await db.get(Plan, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(plan, key, value)
    await db.commit()
    await db.refresh(plan)
    await _invalidate_cache()
    return plan


@router.delete(
    "/{plan_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
)
async def delete_plan(plan_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    plan = await db.get(Plan, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    await db.delete(plan)
    await db.commit()
    await _invalidate_cache()
    return None

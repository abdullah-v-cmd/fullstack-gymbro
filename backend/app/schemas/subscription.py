import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from .plan import PlanOut


class SubscriptionCreate(BaseModel):
    plan_id: uuid.UUID


class SubscriptionExtend(BaseModel):
    # Extend by re-buying same/another plan's duration, or explicit days
    plan_id: uuid.UUID | None = None
    extra_days: int | None = None


class SubscriptionUpdate(BaseModel):
    status: str | None = None
    expires_at: datetime | None = None
    plan_id: uuid.UUID | None = None


class _UserMini(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    email: str


class SubscriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    plan_id: uuid.UUID
    status: str
    started_at: datetime
    expires_at: datetime
    created_at: datetime
    plan: PlanOut | None = None


class SubscriptionAdminOut(SubscriptionOut):
    user: _UserMini | None = None

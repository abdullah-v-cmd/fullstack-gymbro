import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PlanBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = None
    price_gbp: float = Field(ge=0)
    duration_days: int = Field(gt=0)
    features: list[str] = []
    is_active: bool = True


class PlanCreate(PlanBase):
    pass


class PlanUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    price_gbp: float | None = None
    duration_days: int | None = None
    features: list[str] | None = None
    is_active: bool | None = None


class PlanOut(PlanBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class BlogBase(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    excerpt: str | None = None
    content: str = Field(min_length=1)
    cover_image: str | None = None
    author: str = "Muscle Bros Team"
    tags: list[str] = []
    is_published: bool = True


class BlogCreate(BlogBase):
    slug: str | None = None  # auto-generated from title if omitted


class BlogUpdate(BaseModel):
    title: str | None = None
    excerpt: str | None = None
    content: str | None = None
    cover_image: str | None = None
    author: str | None = None
    tags: list[str] | None = None
    is_published: bool | None = None


class BlogOut(BlogBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    created_at: datetime
    updated_at: datetime

import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..dependencies import require_admin
from ..models import BlogPost
from ..schemas.blog import BlogCreate, BlogOut, BlogUpdate

router = APIRouter(prefix="/blog", tags=["blog"])


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    return text.strip("-") or uuid.uuid4().hex[:8]


@router.get("/", response_model=list[BlogOut])
async def list_posts(
    db: AsyncSession = Depends(get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
):
    rows = await db.scalars(
        select(BlogPost)
        .where(BlogPost.is_published.is_(True))
        .order_by(BlogPost.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(rows)


@router.get("/admin/all", response_model=list[BlogOut], dependencies=[Depends(require_admin)])
async def list_all_posts(db: AsyncSession = Depends(get_db)):
    rows = await db.scalars(select(BlogPost).order_by(BlogPost.created_at.desc()))
    return list(rows)


@router.get("/{slug}", response_model=BlogOut)
async def get_post(slug: str, db: AsyncSession = Depends(get_db)):
    post = await db.scalar(select(BlogPost).where(BlogPost.slug == slug))
    if post is None or not post.is_published:
        raise HTTPException(status_code=404, detail="Post not found")
    return post


@router.post(
    "/",
    response_model=BlogOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
async def create_post(payload: BlogCreate, db: AsyncSession = Depends(get_db)):
    slug = slugify(payload.slug or payload.title)
    if await db.scalar(select(BlogPost).where(BlogPost.slug == slug)):
        slug = f"{slug}-{uuid.uuid4().hex[:6]}"
    data = payload.model_dump(exclude={"slug"})
    post = BlogPost(slug=slug, **data)
    db.add(post)
    await db.commit()
    await db.refresh(post)
    return post


@router.patch("/{post_id}", response_model=BlogOut, dependencies=[Depends(require_admin)])
async def update_post(
    post_id: uuid.UUID, payload: BlogUpdate, db: AsyncSession = Depends(get_db)
):
    post = await db.get(BlogPost, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(post, key, value)
    await db.commit()
    await db.refresh(post)
    return post


@router.delete(
    "/{post_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
)
async def delete_post(post_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    post = await db.get(BlogPost, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    await db.delete(post)
    await db.commit()
    return None

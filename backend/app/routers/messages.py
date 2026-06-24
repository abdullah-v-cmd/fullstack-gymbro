import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..dependencies import require_admin
from ..models import Message
from ..schemas.message import MessageCreate, MessageOut, MessageReply
from ..services import email_service

router = APIRouter(prefix="/messages", tags=["messages"])


@router.post("/", response_model=MessageOut, status_code=status.HTTP_201_CREATED)
async def create_message(payload: MessageCreate, db: AsyncSession = Depends(get_db)):
    msg = Message(
        name=payload.name,
        email=payload.email.lower(),
        message=payload.message,
        is_from_chatbot=payload.is_from_chatbot,
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)
    return msg


@router.get("/", response_model=list[MessageOut], dependencies=[Depends(require_admin)])
async def list_messages(
    db: AsyncSession = Depends(get_db),
    unread_only: bool = Query(False),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
):
    stmt = select(Message).order_by(Message.created_at.desc())
    if unread_only:
        stmt = stmt.where(Message.is_read.is_(False))
    rows = await db.scalars(stmt.offset(skip).limit(limit))
    return list(rows)


@router.get("/{msg_id}", response_model=MessageOut, dependencies=[Depends(require_admin)])
async def get_message(msg_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    msg = await db.get(Message, msg_id)
    if msg is None:
        raise HTTPException(status_code=404, detail="Message not found")
    return msg


@router.patch("/{msg_id}/read", response_model=MessageOut, dependencies=[Depends(require_admin)])
async def mark_read(msg_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    msg = await db.get(Message, msg_id)
    if msg is None:
        raise HTTPException(status_code=404, detail="Message not found")
    msg.is_read = True
    await db.commit()
    await db.refresh(msg)
    return msg


@router.post("/{msg_id}/reply", response_model=MessageOut, dependencies=[Depends(require_admin)])
async def reply_to_message(
    msg_id: uuid.UUID,
    payload: MessageReply,
    background: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    msg = await db.get(Message, msg_id)
    if msg is None:
        raise HTTPException(status_code=404, detail="Message not found")
    msg.admin_reply = payload.admin_reply
    msg.replied_at = datetime.now(timezone.utc)
    msg.is_read = True
    await db.commit()
    await db.refresh(msg)

    background.add_task(
        email_service.send_admin_reply_email, msg.name, msg.email, payload.admin_reply
    )
    return msg


@router.delete(
    "/{msg_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
)
async def delete_message(msg_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    msg = await db.get(Message, msg_id)
    if msg is None:
        raise HTTPException(status_code=404, detail="Message not found")
    await db.delete(msg)
    await db.commit()
    return None

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class MessageCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    email: EmailStr
    message: str = Field(min_length=1)
    is_from_chatbot: bool = False


class MessageReply(BaseModel):
    admin_reply: str = Field(min_length=1)


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: EmailStr
    message: str
    is_from_chatbot: bool
    is_read: bool
    admin_reply: str | None
    replied_at: datetime | None
    created_at: datetime

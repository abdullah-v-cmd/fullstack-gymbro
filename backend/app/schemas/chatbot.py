from pydantic import BaseModel, Field


class ChatTurn(BaseModel):
    role: str  # "user" | "assistant"
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatTurn] = Field(default_factory=list)


class ChatResponse(BaseModel):
    reply: str
    action: str | None = None  # e.g. "escalate_to_contact_form"

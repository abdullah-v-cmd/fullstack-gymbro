from fastapi import APIRouter, Depends

from ..dependencies import get_optional_user
from ..models import User
from ..schemas.chatbot import ChatRequest, ChatResponse
from ..services import chatbot_service

router = APIRouter(prefix="/chatbot", tags=["chatbot"])


@router.get("/status")
async def chatbot_status():
    return {"ready": chatbot_service.is_ready()}


@router.post("/", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    user: User | None = Depends(get_optional_user),
):
    """Public AI assistant — available to everyone (with or without an account)."""
    history = [{"role": t.role, "content": t.content} for t in payload.messages]

    # Personalise the greeting context for signed-in members
    if user is not None and history:
        history[-1]["content"] = (
            f"[The user is a logged-in member named {user.name}] "
            + history[-1]["content"]
        )

    reply, action = await chatbot_service.get_chat_response(history)
    return ChatResponse(reply=reply, action=action)

import logging

from ..config import settings

logger = logging.getLogger("musclebros.chatbot")

try:
    from groq import AsyncGroq
except Exception:  # noqa: BLE001
    AsyncGroq = None  # type: ignore

ESCALATE = "escalate_to_contact_form"

SYSTEM_PROMPT = """\
You are the Muscle Bros support assistant.

Muscle Bros is a UK-based youth empowerment charity that uses weight training to
keep young men off the streets and build disciplined, purposeful lives. We provide
free gym memberships at partnered gyms across the UK, free supplements (protein,
vitamins, basic nutrition support), and a 6-12 month mentorship programme that
pairs each young man with a mentor. We also offer paid membership plans (Bronze,
Silver, Gold) that support the charity.

Your job:
- Answer questions about the charity, our mission, how to join, eligibility, what
  we offer, membership plans, supplements, mentorship and getting involved.
- Be direct, warm and empowering — never corporate or preachy. Keep replies concise
  (2-5 sentences). Speak plainly, like an older brother who's been through it.
- You can help BOTH visitors without an account and registered members.

Escalation rule:
- If the user clearly wants to talk to a human, contact the team/admin, make a
  complaint, or asks something you genuinely cannot answer, respond with EXACTLY
  this JSON and nothing else:
  {"action": "escalate_to_contact_form"}

Stay on topic. If asked something unrelated to Muscle Bros, gently steer back.\
"""

_client = None
if AsyncGroq is not None and settings.groq_configured:
    try:
        _client = AsyncGroq(api_key=settings.GROQ_API_KEY)
    except Exception as exc:  # noqa: BLE001
        logger.error("Could not init Groq client: %s", exc)


def is_ready() -> bool:
    return _client is not None


# Deterministic escalation triggers — guarantees the contact-form handoff works
# even when the model chooses to answer helpfully instead of emitting the JSON.
_ESCALATE_PHRASES = (
    "speak to a human",
    "talk to a human",
    "speak to someone",
    "talk to someone",
    "real person",
    "human agent",
    "contact a human",
    "contact the team",
    "contact admin",
    "speak to admin",
    "speak to a person",
    "talk to a person",
    "customer service",
    "make a complaint",
    "raise a complaint",
    "escalate",
)


def _wants_human(text: str) -> bool:
    t = (text or "").lower()
    return any(p in t for p in _ESCALATE_PHRASES)


async def get_chat_response(history: list[dict]) -> tuple[str, str | None]:
    """Return (reply_text, action_or_None)."""
    # Deterministic shortcut: explicit request for a human
    last_user = next(
        (m["content"] for m in reversed(history) if m.get("role") == "user"),
        "",
    )
    if _wants_human(last_user):
        return (
            "No problem — I'll connect you with our team. Fill in the quick form "
            "below and we'll reply to your email within 24 hours.",
            ESCALATE,
        )

    if _client is None:
        return (
            "Our AI assistant isn't available right now. Please use the contact "
            "form and our team will get back to you within 24 hours.",
            ESCALATE,
        )

    # Keep only the last 12 turns to control token usage
    trimmed = [
        {"role": m["role"], "content": m["content"]}
        for m in history
        if m.get("role") in ("user", "assistant") and m.get("content")
    ][-12:]

    messages = [{"role": "system", "content": SYSTEM_PROMPT}, *trimmed]

    try:
        resp = await _client.chat.completions.create(
            model=settings.GROQ_MODEL,
            messages=messages,
            temperature=0.6,
            max_tokens=600,
        )
        text = (resp.choices[0].message.content or "").strip()
    except Exception as exc:  # noqa: BLE001
        logger.error("Groq request failed: %s", exc)
        return (
            "Sorry — I hit a snag reaching our assistant. Try again in a moment, "
            "or use the contact form and we'll reply to your email.",
            None,
        )

    if ESCALATE in text:
        return (
            "I'll connect you with our team. Fill in the quick form below and "
            "we'll reply to your email within 24 hours.",
            ESCALATE,
        )

    return text, None

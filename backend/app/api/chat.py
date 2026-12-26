"""Chat SSE streaming, conversation history, and contextual suggestion endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Header
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.agent.orchestrator import (
    delete_conversation,
    get_conversation_detail,
    list_conversations,
    stream_chat_events,
)
from app.agent.provider import active_provider_name
from app.api.deps import extract_bearer_token, get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.chat import (
    ChatRequest,
    ContextualSuggestionOut,
    ConversationDetail,
    ConversationSummary,
)
from app.services.preference_memory import get_contextual_suggestions

chat_router = APIRouter(prefix="/api", tags=["AI Chat & Suggestions"])


@chat_router.post("/chat")
async def chat_stream(
    payload: ChatRequest,
    authorization: str | None = Header(default=None),
    user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Stream AI agent reply, tool-call traces, dish cards, preview, and live cart via SSE."""
    raw_token = extract_bearer_token(authorization) or ""
    return StreamingResponse(
        stream_chat_events(
            user_id=user.id,
            bearer_token=raw_token,
            message=payload.message,
            conversation_id=payload.conversation_id,
            explicit_confirm=payload.explicit_confirm,
            high_value_confirm=payload.high_value_confirm,
            confirmation_id=payload.confirmation_id,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@chat_router.get("/chat/provider")
def get_agent_provider_status(user: User = Depends(get_current_user)) -> dict:
    return {"provider": active_provider_name(), "user_id": user.id}


@chat_router.get("/chat/conversations", response_model=list[ConversationSummary])
def get_conversations(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ConversationSummary]:
    return [ConversationSummary(**row) for row in list_conversations(db, user)]


@chat_router.get("/chat/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    conversation_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationDetail:
    detail = get_conversation_detail(db, user, conversation_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return ConversationDetail(**detail)


@chat_router.delete("/chat/conversations/{conversation_id}")
def remove_conversation(
    conversation_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    ok = delete_conversation(db, user, conversation_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"ok": True, "message": "Conversation deleted."}


@chat_router.get("/recommendations/contextual", response_model=ContextualSuggestionOut)
def get_suggestions(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ContextualSuggestionOut:
    data = get_contextual_suggestions(db, user)
    return ContextualSuggestionOut(**data)

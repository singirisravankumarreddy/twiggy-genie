"""Pydantic schemas for AI chat, conversations, tool traces, and contextual suggestions."""

from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    conversation_id: Optional[str] = Field(default=None, max_length=36)
    explicit_confirm: bool = Field(default=False)
    high_value_confirm: bool = Field(default=False)
    confirmation_id: Optional[str] = Field(default=None, max_length=64)


class ToolTraceOut(BaseModel):
    id: str
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    status: str  # running | ok | error
    duration_ms: int = 0
    summary: str = ""
    result_preview: Optional[Any] = None


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    tool_traces: Optional[List[dict[str, Any]]] = None
    cards: Optional[List[dict[str, Any]]] = None
    preview: Optional[dict[str, Any]] = None
    created_at: datetime


class ConversationSummary(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0


class ConversationDetail(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    messages: List[MessageOut]


class ContextualSuggestionOut(BaseModel):
    period: str
    greeting: str
    subtitle: str
    prompts: List[str]
    usual_dishes: List[dict[str, Any]] = Field(default_factory=list)

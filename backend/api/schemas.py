"""
Pydantic Request and Response Schemas for FastAPI.
"""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


ALLOWED_CHAT_LANGUAGES = {"auto", "en", "te", "hi", "en-te", "en-hi"}
ALLOWED_TTS_LANGUAGES = {"auto", "en", "te", "hi"}


class ChatMessageItem(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def strip_content(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message content cannot be empty.")
        return cleaned


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2500)
    preferred_language: str = Field(default="auto", max_length=16)
    history: List[ChatMessageItem] = Field(default_factory=list, max_length=12)
    session_id: Optional[str] = Field(default=None, max_length=128)

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Query cannot be blank.")
        return cleaned

    @field_validator("preferred_language")
    @classmethod
    def validate_preferred_language(cls, value: str) -> str:
        cleaned = (value or "auto").strip().lower()
        if cleaned not in ALLOWED_CHAT_LANGUAGES:
            return "auto"
        return cleaned

    @field_validator("session_id")
    @classmethod
    def validate_session_id(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ChatResponse(BaseModel):
    reply: str
    is_emergency: bool
    language: str
    suggested_doctor: str
    citations: List[Dict[str, Any]]
    active_modules: List[str]
    knowledge_gap_notes: List[str]
    session_id: str
    session_token: Optional[str] = None


class SessionResponse(BaseModel):
    session_id: str
    session_token: str
    expires_in_seconds: int


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    language: str = Field(default="en", max_length=8)

    @field_validator("text")
    @classmethod
    def validate_tts_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Text for speech synthesis cannot be empty.")
        return cleaned

    @field_validator("language")
    @classmethod
    def validate_tts_language(cls, value: str) -> str:
        cleaned = (value or "en").strip().lower()
        if cleaned not in ALLOWED_TTS_LANGUAGES:
            return "en"
        return cleaned

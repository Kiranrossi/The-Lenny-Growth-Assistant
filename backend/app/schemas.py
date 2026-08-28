import uuid
from datetime import datetime

from pydantic import BaseModel


class SessionCreate(BaseModel):
    title: str | None = None


class SessionOut(BaseModel):
    id: uuid.UUID
    title: str | None
    created_at: datetime

    class Config:
        from_attributes = True


class ChatRequest(BaseModel):
    session_id: uuid.UUID
    message: str
    mode: str = "answer"  # "answer" | "essay" | "artifact"


class SourceRef(BaseModel):
    episode_title: str
    source_url: str | None
    snippet: str


class ChatResponse(BaseModel):
    reply: str
    sources: list[SourceRef]
    provider_used: str  # e.g. "ollama:llama3.2:3b" — shown in the UI badge
    artifact_html: str | None = None

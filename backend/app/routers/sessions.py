from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import ChatSession, Message
from app.schemas import SessionCreate, SessionOut
import json

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("", response_model=SessionOut)
def create_session(payload: SessionCreate, db: Session = Depends(get_db)):
    session = ChatSession(title=payload.title)
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@router.get("", response_model=list[SessionOut])
def list_sessions(db: Session = Depends(get_db)):
    return db.query(ChatSession).order_by(ChatSession.created_at.desc()).all()


@router.get("/{session_id}/messages")
def get_session_messages(session_id: str, db: Session = Depends(get_db)):
    """Returns the full message history for a session so the frontend can
    restore a conversation when the user switches back to it."""
    messages = (
        db.query(Message)
        .filter(Message.session_id == session_id)
        .order_by(Message.created_at.asc())
        .all()
    )
    result = []
    for m in messages:
        sources = json.loads(m.sources) if m.sources else None
        result.append({
            "role": m.role,
            "text": m.content,
            "sources": sources,
            "artifactHtml": m.artifact_html,
        })
    return result

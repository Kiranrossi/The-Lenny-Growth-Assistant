import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Message
from app.schemas import ChatRequest, ChatResponse, SourceRef
from app.services import retrieval, llm_provider, artifact
from app.skills.ship30 import build_ship30_prompt

router = APIRouter(tags=["chat"])

BASE_SYSTEM_PROMPT = """You are the Lenny Growth Assistant. Answer ONLY using
the SOURCE MATERIAL provided below, drawn from Lenny's Podcast transcripts.
If the source material doesn't contain a good answer, say so plainly instead
of guessing. When you use a source, refer to it as [Source N] matching the
numbering below.

Format your answer as clean, well-structured Markdown:
- Use ## headers to break up distinct sections when the answer covers more
  than one topic or person's perspective.
- Use bullet points or numbered lists for multiple takeaways, steps, or
  examples — don't write everything as one dense paragraph.
- Use **bold** to highlight key terms or names the first time they matter.
- Keep individual paragraphs short (2-4 sentences).
- If the answer is genuinely simple (one fact, one sentence), don't force
  structure onto it — plain prose is fine for short answers.

SOURCE MATERIAL:
{context}
"""


@router.post("/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest, db: Session = Depends(get_db)):
    # 1. Retrieve grounding context
    try:
        query_embedding = await retrieval.embed_text(payload.message)
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Embedding failed: {e}")

    chunks = retrieval.retrieve_chunks(db, query_embedding)
    context = retrieval.build_context_block(chunks)

    # 2. Load recent conversation history for this session
    history = (
        db.query(Message)
        .filter(Message.session_id == payload.session_id)
        .order_by(Message.created_at.desc())
        .limit(10)
        .all()
    )
    history.reverse()
    history_payload = [{"role": m.role, "content": m.content} for m in history]

    # 3. Build the right prompt for the requested mode
    if payload.mode == "essay":
        # Extract real guest names from retrieved chunks so the essay skill
        # can't substitute a different (hallucinated) person it recognizes
        # from its own training data — e.g. confusing an unrelated guest
        # with a well-known founder who covers a similar topic.
        allowed_names = sorted({c.episode_title.split("|")[-1].strip() for c in chunks})
        system_prompt = build_ship30_prompt(payload.message, context, allowed_names)
        user_turns = []
    elif payload.mode == "artifact":
        system_prompt = (
            "You are producing a clean, structured reference document based "
            "ONLY on the SOURCE MATERIAL below. Output well-formatted "
            "Markdown: a clear # title, ## section headers for each distinct "
            "topic, bullet or numbered lists for discrete points, and "
            "**bold** for key terms. Cite sources as [Source N]. Do not "
            "invent content not present in the source material.\n\n"
            f"SOURCE MATERIAL:\n{context}\n\n"
            f"Create a document about: {payload.message}"
        )
        user_turns = []
    else:
        system_prompt = BASE_SYSTEM_PROMPT.format(context=context)
        user_turns = history_payload + [{"role": "user", "content": payload.message}]

    # 4. Call the active LLM provider (swappable via LLM_PROVIDER env var)
    try:
        reply_text, provider_used = await llm_provider.generate(system_prompt, user_turns)
    except llm_provider.ProviderError as e:
        raise HTTPException(status_code=503, detail=str(e))

    # 5. Optionally render as a sanitized artifact
    artifact_html = None
    if payload.mode == "artifact":
        artifact_html = artifact.sanitize_artifact_html(reply_text)

    sources = [
        SourceRef(
            episode_title=c.episode_title,
            source_url=c.source_url,
            snippet=c.content[:200],
        )
        for c in chunks
    ]

    # 6. Persist both turns
    db.add(Message(session_id=payload.session_id, role="user", content=payload.message))
    db.add(
        Message(
            session_id=payload.session_id,
            role="assistant",
            content=reply_text,
            sources=json.dumps([s.model_dump() for s in sources]),
            artifact_html=artifact_html,
        )
    )
    db.commit()

    return ChatResponse(
        reply=reply_text,
        sources=sources,
        provider_used=provider_used,
        artifact_html=artifact_html,
    )

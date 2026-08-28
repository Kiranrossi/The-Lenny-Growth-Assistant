"""
RAG retrieval: embed the user's question, find the closest transcript
chunks in Postgres via pgvector, return them with citation metadata.
"""
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import TranscriptChunk


async def embed_text(text: str) -> list[float]:
    """Uses Ollama's embedding endpoint (nomic-embed-text) — free, local,
    and used for BOTH ingestion and query time so vectors stay comparable."""
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            f"{settings.ollama_base_url}/api/embeddings",
            json={"model": settings.ollama_embed_model, "prompt": text},
        )
        resp.raise_for_status()
        return resp.json()["embedding"]


def retrieve_chunks(
    db: Session, query_embedding: list[float], top_k: int | None = None
) -> list[TranscriptChunk]:
    """Cosine-distance nearest neighbor search via pgvector's `<=>` operator."""
    k = top_k or settings.retrieval_top_k
    stmt = (
        select(TranscriptChunk)
        .order_by(TranscriptChunk.embedding.cosine_distance(query_embedding))
        .limit(k)
    )
    return list(db.execute(stmt).scalars().all())


def build_context_block(chunks: list[TranscriptChunk]) -> str:
    """Formats retrieved chunks into the block injected into the system prompt,
    each tagged so the model can cite [Source N] and we can map it back."""
    parts = []
    for i, c in enumerate(chunks, start=1):
        parts.append(f"[Source {i}] ({c.episode_title})\n{c.content}")
    return "\n\n".join(parts)

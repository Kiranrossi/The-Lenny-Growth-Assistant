"""
Run this ONCE (or whenever the transcript source updates) to populate the
`chunks` table. This is standalone from the FastAPI app on purpose — you
should be able to run and debug ingestion without starting the whole server.

Usage:
    cd backend
    python -m ingestion.ingest --repo-dir ./data/transcripts

Prereqs:
    - Ollama running locally with the embedding model pulled:
        ollama pull nomic-embed-text
    - `data/transcripts` = the lennys-podcast-transcripts repo, containing
      episodes/{guest-name}/transcript.md files with YAML frontmatter
      (guest, title, youtube_url). Only files matching that exact pattern
      are ingested — the repo's index/*.md topic-summary files are
      deliberately skipped, they aren't real transcripts.
"""
import argparse
import asyncio
import glob
import os
import re

import httpx
import yaml
from sqlalchemy.orm import Session

from app.db import SessionLocal, engine, Base
from app.models import TranscriptChunk
from app.config import settings

CHUNK_SIZE_CHARS = 3000   # ~ 600-800 tokens, generous overlap handled below
CHUNK_OVERLAP_CHARS = 400


def chunk_text(text: str) -> list[str]:
    chunks = []
    start = 0
    while start < len(text):
        end = start + CHUNK_SIZE_CHARS
        chunks.append(text[start:end])
        start = end - CHUNK_OVERLAP_CHARS
    return [c.strip() for c in chunks if c.strip()]


async def embed(text: str) -> list[float]:
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            f"{settings.ollama_base_url}/api/embeddings",
            json={"model": settings.ollama_embed_model, "prompt": text},
        )
        resp.raise_for_status()
        return resp.json()["embedding"]


def parse_frontmatter(raw: str) -> tuple[dict, str]:
    """Splits YAML frontmatter (between --- markers) from the transcript body.
    Returns (metadata_dict, body_text). Falls back gracefully if a file has
    no frontmatter."""
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw, re.DOTALL)
    if not match:
        return {}, raw
    fm_text, body = match.groups()
    try:
        metadata = yaml.safe_load(fm_text) or {}
    except yaml.YAMLError:
        metadata = {}
    return metadata, body


async def ingest_file(db: Session, filepath: str):
    with open(filepath, "r", encoding="utf-8") as f:
        raw = f.read()

    metadata, body = parse_frontmatter(raw)
    # Prefer the real episode title from frontmatter; fall back to the
    # guest-name folder (e.g. "ada-chen-rekhi") if frontmatter is missing.
    guest_folder = os.path.basename(os.path.dirname(filepath))
    episode_title = metadata.get("title") or metadata.get("guest") or guest_folder
    source_url = metadata.get("youtube_url")

    for i, chunk in enumerate(chunk_text(body)):
        vector = await embed(chunk)
        db.add(
            TranscriptChunk(
                episode_title=episode_title,
                source_url=source_url,
                chunk_index=i,
                content=chunk,
                embedding=vector,
            )
        )
    db.commit()
    print(f"  ingested {episode_title}")


async def main(repo_dir: str):
    Base.metadata.create_all(bind=engine)  # ensure tables exist
    # Only real transcripts — deliberately excludes index/*.md and README.md
    files = glob.glob(os.path.join(repo_dir, "episodes", "*", "transcript.md"))

    if not files:
        print(f"No episodes/*/transcript.md files found under {repo_dir}")
        return

    print(f"Found {len(files)} transcript files. Ingesting...")
    db = SessionLocal()
    try:
        for f in files:
            await ingest_file(db, f)
    finally:
        db.close()
    print("Done.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-dir", default="./data/transcripts")
    args = parser.parse_args()
    asyncio.run(main(args.repo_dir))

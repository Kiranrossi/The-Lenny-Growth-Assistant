# The Lenny Growth Assistant

A grounded conversational assistant over Lenny's Podcast transcripts, built for
the Forward Deployed Engineer take-home assignment.

Ask a question, get an answer sourced from real transcript content — not the
model's general knowledge — with clickable citations back to the original
episode. Turn any answer into a polished essay in the Ship 30 for 30 style,
or into a rendered reference document you can download as a real Word file.

## What's here

- **FastAPI backend** with a RAG pipeline over 303 real Lenny's Podcast
  transcripts, session persistence, and a swappable LLM provider layer
- **React frontend** — chat interface, session sidebar, structured Markdown
  answers, and a tabbed Artifact Viewer with a sandboxed preview, raw view,
  copy, and real `.docx` download
- **Pi Coding Agent** as the agent layer (see "Key decisions" in
  `docs/design.md` for why, instead of the Claude Agent SDK)
- **Ollama** for a fully local, free LLM + embedding path, with **Gemini**
  as the free cloud alternative — switchable via one environment variable
- **Docker Compose** deployment, verified end-to-end

## Quick start

```bash
cp .env.example .env   # fill in your Supabase pooler URL + a free Gemini key
ollama serve            # separately — Ollama runs natively for GPU acceleration
docker compose up --build
```

That's it — both backend (`localhost:8000`) and frontend (`localhost:5173`)
come up together. Ollama runs natively on the host rather than inside
Docker; see `docs/architecture.md` for why.

## Project structure

```
backend/
  app/
    routers/       # chat, sessions, health, export (docx)
    services/       # LLM provider swap layer, retrieval, artifact sanitizer
    skills/          # Ship 30 for 30 essay skill
  ingestion/         # transcript chunking + embedding pipeline
frontend-react/       # React + Vite chat UI and Artifact Viewer
docs/                 # PRD, design doc, architecture doc
agent-transcripts/    # Pi/Claude coding session logs
tests/                # pytest suite (health, sessions, grounding, hallucination guard)
```

## Status

✅ Fully working end-to-end: ingestion, grounded Q&A, essay generation,
artifact generation with real `.docx` export, session history, both LLM
providers, Docker deployment. See `docs/design.md` for real issues found
and fixed during development, and `docs/architecture.md` for deployment
gotchas worth knowing before you run this yourself.

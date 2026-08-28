# Architecture — The Lenny Growth Assistant

```
                    ┌──────────────────┐
                    │   Frontend        │
                    │  React + Vite     │
                    │  Chat + Sidebar   │
                    │  + Artifact Viewer│
                    └────────┬──────────┘
                             │ HTTP (localhost:8000)
                    ┌────────▼─────────┐
                    │  FastAPI backend  │
                    │  /chat /sessions  │
                    │  /health /export  │
                    └───┬─────────┬─────┘
                        │         │
           ┌────────────▼──┐   ┌──▼───────────────────┐
           │ Postgres        │   │  LLM provider layer   │
           │ + pgvector       │   │  (llm_provider.py)    │
           │ (Supabase,       │   └──┬────────────────┬──┘
           │  transaction     │      │                │
           │  pooler)         │  ┌───▼───┐      ┌──────▼───────┐
           │ sessions/messages│  │ Ollama │      │ Gemini        │
           │ (incl. artifacts)│  │(local) │      │ (free, cloud) │
           │ /chunks+embeddings│ └────────┘      └───────────────┘
           └──────────────────┘
```

## Component responsibilities
- **Frontend**: chat UI with structured Markdown rendering, session sidebar
  with real history reload, tabbed Artifact Viewer (sandboxed preview + raw
  + copy + `.docx` download), provider badge
- **Backend**: request validation, retrieval orchestration, prompt assembly
  (with structured-Markdown and allowed-names constraints), provider
  routing, persistence, `.docx` export, error handling
- **Postgres/pgvector**: source of truth for sessions, messages (including
  each message's rendered artifact, for reload-safe persistence), AND the
  transcript vector index — one database, fewer moving parts
- **LLM provider layer**: the only place that knows about Ollama/Gemini
  specifics; everything else calls one `generate()` function

## Artifact security — verified, not assumed
AI-generated content is treated as untrusted input regardless of format.
Two layers of defense, both directly tested:
1. **Server-side sanitization** (`app/services/artifact.py`) — the model's
   Markdown output is converted to HTML, then passed through `bleach` with
   an explicit tag/attribute allowlist. Directly tested with a payload
   containing `<script>alert(1)</script>` and an `onclick` handler: both
   were confirmed stripped — the script tag was removed entirely (only
   inert leftover text remained), and the `onclick` attribute was removed
   from its element.
2. **Client-side sandboxing** — the frontend renders artifact HTML inside
   `<iframe sandbox="allow-scripts">` with **no** `allow-same-origin`, so
   even content that slipped through server-side sanitization couldn't read
   cookies, make authenticated requests, or access the parent page.

## Error handling philosophy
- Missing/invalid API key or dead model ID → clear response naming the exact
  problem and where to fix it (e.g. "OpenRouter returned 404 for model
  'X' — check the current list at openrouter.ai/models"), never a raw
  stack trace
- Ollama unreachable → surfaced as a specific "run `ollama serve`" message
- Empty retrieval → the LLM is instructed to say "I don't have enough
  information in the transcripts" rather than guessing — directly verified
  against an out-of-scope question ("What is the capital of Mongolia?")
- Slow generation → cloud provider timeout raised from 60s to 120s after a
  real essay-mode request timed out in testing; long generations are a
  known, accepted trade-off of not yet streaming (see `docs/design.md`)

## Deployment
`docker compose up --build` starts BOTH the backend and frontend containers
together — backend on `localhost:8000`, frontend (built with Vite, served
via nginx) on `localhost:5173`. Postgres is external (Supabase free tier)
via `DATABASE_URL`. Ollama runs natively on the host Mac (`ollama serve`)
for GPU acceleration, not inside Docker.

### Real gotchas found and fixed while getting this to work in Docker

**Use Supabase's connection pooler, not the direct connection.**
Supabase's direct connection string (`db.<project>.supabase.co`) can
resolve to an IPv6-only address, which Docker Desktop's default network
cannot route to — this caused a genuine "Network is unreachable" error even
though the identical connection string worked fine outside Docker. Fix: use
the **Transaction Pooler** connection string instead (Supabase dashboard →
Project Settings → Database → Connection string → Transaction pooler),
which has a different hostname pattern (`*.pooler.supabase.com`, port 6543)
and is IPv4-compatible.

**`localhost` inside a container refers to the container itself, not the
host Mac.** `OLLAMA_BASE_URL` must be `http://host.docker.internal:11434`
when running via Docker Compose, not `http://localhost:11434` — the latter
causes every embedding/chat call to fail with a connection error.
`host.docker.internal` is Docker's special DNS name specifically for
containers to reach services on the host. (Correspondingly, this value
needs to flip back to plain `localhost` for native/non-Docker runs, e.g.
`pytest` — a real, documented environment-dependent setting, not a bug.)

**Keep exactly one `.env` file as the source of truth.** Having both a
root-level `.env` (read by Docker Compose) and a `backend/.env` (created
early on for native runs) caused several confusing, silent failures —
edits to one file had no effect because the other, stale file was actually
being read. Standardizing on the root `.env` and copying explicitly
whenever in doubt resolved this permanently.

**Exclude `venv/` from the Docker build context.** Without a `.dockerignore`,
the local Python virtual environment (including now-unused heavy packages
like `torch`, left over from an earlier dependency that was later removed)
was being copied wholesale into the image via `COPY . .`. This bloated the
build context to well over a gigabyte and was the direct trigger for a
recurring Docker Desktop disk error ("read-only file system" during image
export). Adding a `backend/.dockerignore` excluding `venv/`, `__pycache__/`,
`.env`, and the transcript `data/` folder fixed this permanently and
noticeably sped up rebuilds.

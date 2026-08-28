# Design Doc — The Lenny Growth Assistant

## User flows

### 1. Ask a grounded question
User types a question → backend embeds it locally via Ollama → retrieves the
top-5 matching transcript chunks from pgvector → the active LLM (Ollama or
Gemini, per `LLM_PROVIDER`) answers using ONLY those chunks, formatted as
structured Markdown (headers, bullets, bold) → reply + clickable citations
render in the chat, and the whole exchange is persisted to Postgres.

### 2. Turn an answer into an essay
User picks "Essay" mode → the same retrieval step runs → the Ship 30 for 30
skill (`backend/app/skills/ship30.py`) builds a rubric-driven prompt using
that context, constrained to an explicit `ALLOWED NAMES` list drawn from the
retrieved chunks' real metadata → a ~1,250-word styled essay comes back.

### 3. Generate a structured artifact
User picks "Artifact" mode → the LLM produces structured Markdown → the
backend converts it to sanitized HTML and returns both the raw Markdown and
the rendered HTML → the frontend shows it in a tabbed panel (Preview / Raw)
with copy, download-as-`.docx`, and close. Closing doesn't lose it — a
"View artifact" button appears under that message permanently, backed by the
artifact being persisted to Postgres alongside the message.

### 4. Switch LLM provider
Set `LLM_PROVIDER=ollama` or `LLM_PROVIDER=cloud` in `.env` → the next
request routes through `app/services/llm_provider.py` accordingly → the UI's
provider badge shows exactly which model answered (e.g.
`gemini:gemini-3.6-flash`), so the switch is visible, not just internal.

### 5. Resume a past conversation
Sidebar lists all sessions. Clicking one calls
`GET /sessions/{id}/messages`, which returns the full stored conversation —
including any artifacts, restored via their own persisted `artifact_html`
column — so a page reload or session switch never loses work.

## Key decisions

| Decision | Why |
|---|---|
| Pi Coding Agent instead of Claude Agent SDK | Free & provider-agnostic; the assignment explicitly allows either, and Pi natively supports Ollama and OpenRouter with zero Anthropic dependency — removes the cost/API-key blocker entirely |
| pgvector inside Postgres instead of a separate vector DB | One less moving part; Postgres was already required for session storage |
| Ollama runs natively on host, not in Docker | Apple Silicon GPU acceleration isn't passed through to Docker containers on macOS; containerizing it would only add latency |
| 3B-class local model (`llama3.2:3b`) | Fits comfortably in 8GB RAM alongside Docker, Postgres client, and browser — a deliberate, documented capability trade-off |
| Gemini as the cloud provider (not OpenRouter) | OpenRouter's free-tier models proved unreliable in practice — repeated 404s from deprecated model IDs and 429s from shared-pool rate limits across multiple different free models. Gemini's direct free tier had no such issues once the correct current model ID was found. |
| Sanitize artifacts server-side AND sandbox client-side | Defense in depth — AI-generated content is treated as fully untrusted regardless of format |
| Artifacts persisted to Postgres, not just kept in browser state | Verified during testing that browser-only state loses the artifact on reload — a real, fixed bug, not a hypothetical |
| Structured-Markdown instructions in every generation prompt | Plain prompts produced inconsistent formatting; explicit instructions (headers, bullets, bold, short paragraphs) made output consistently match the quality bar of a production chat assistant |

## Data model
- `sessions(id, title, created_at)`
- `messages(id, session_id, role, content, sources, artifact_html, created_at)`
- `chunks(id, episode_title, source_url, chunk_index, content, embedding)`

## A real issue found and fixed during testing
Initial testing of the Ship 30 essay skill surfaced a hallucination: the
model attributed a story to "Laura Modi, co-founder of Bobbie" — a real,
well-known startup founder — when the actual retrieved source was a
different, less-famous guest (Laura Schaffer, Amplitude) discussing a
similar topic. A plain instruction ("don't invent people") in the prompt did
**not** fix this; the model's own training knowledge about a
topically-similar public figure overrode the grounding instruction entirely.

The effective fix was structural, not just a politer prompt: the backend now
extracts the real guest names from the actually-retrieved chunks' metadata
and passes them explicitly as an `ALLOWED NAMES` list the model may
reference — nothing else. Re-testing confirmed this eliminated the
hallucination; on a subsequent run, the model correctly dropped a section it
couldn't attribute safely rather than inventing a name.

**Takeaway**: for any RAG system, constraining generation with retrieved
*metadata* (not just retrieved *text*) is a stronger grounding technique
than instructions alone, especially for named entities the model already
"knows" from pretraining.

## What I'd do with more time
- **Streaming responses** — the backend currently waits for the full
  generation before returning anything, which is the single biggest driver
  of perceived slowness (a long essay can take 30-90+ seconds with nothing
  shown until it's done). Server-Sent Events plus a frontend token-by-token
  renderer would fix this without changing the underlying retrieval/
  generation logic.
- **Retrieval evals** — a small labeled set of (question, expected episode)
  pairs to measure retrieval precision/recall objectively, instead of
  spot-checking by hand.
- **A reranker** after initial vector search, to improve precision on
  ambiguous queries that match many episodes shallowly.
- **Chunk overlap tuning** — the current 3000-character chunks with 400-
  character overlap were a reasonable starting point, not empirically tuned.
- **Real auth** if this ever needed to support more than one user.

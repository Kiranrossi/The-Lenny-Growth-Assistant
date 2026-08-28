# Build Plan — The Lenny Growth Assistant

Target machine: MacBook Air M2, 8GB RAM. Every choice below is made to fit
comfortably in that budget while meeting every requirement in the brief —
nothing is being cut.

---

## Phase 0 — Environment setup (30-45 min)

1. Install Ollama: https://ollama.com/download (native Mac app, not Docker)
2. Pull your models:
   ```bash
   ollama pull llama3.2:3b
   ollama pull nomic-embed-text
   ```
3. Create a free Supabase project: https://supabase.com — enable the
   `pgvector` extension (Database -> Extensions -> search "vector" -> enable)
4. Get a free cloud LLM key (pick one):
   - OpenRouter: https://openrouter.ai/keys (free models tagged `:free`)
   - Gemini: https://ai.google.dev/ (free tier, generous rate limits)
5. Install Pi Coding Agent (replaces the paid Claude Agent SDK):
   check https://github.com/badlogic/pi-mono or the current Pi docs for
   install instructions — confirm exact repo/install command at build time,
   this changes.
6. Clone the transcripts repo the assignment links (verify the exact URL in
   your brief) into `backend/data/transcripts`.
7. `cp .env.example .env` and fill in `DATABASE_URL` + your free API key.

**Checkpoint:** `ollama run llama3.2:3b "hello"` responds, and you can log
into your Supabase project dashboard.

---

## Phase 1 — Ingestion (RAG foundation) — do this FIRST, standalone

Why first: nothing else can be tested meaningfully without data in the DB.

```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python -m ingestion.ingest --repo-dir ./data/transcripts
```

What it does (see `backend/ingestion/ingest.py`):
- Walks the transcripts folder
- Splits each transcript into ~3000-character overlapping chunks
- Embeds each chunk via Ollama's `nomic-embed-text`
- Stores chunk + embedding + episode title in the `chunks` table

**Checkpoint:** query Supabase's table editor, confirm `chunks` has rows
with non-null `embedding` values.

Reference: pgvector similarity search — https://github.com/pgvector/pgvector

---

## Phase 2 — Backend core: grounded Q&A

```bash
uvicorn app.main:app --reload
```

Test with curl:
```bash
curl -X POST localhost:8000/sessions -d '{"title":"test"}' -H "Content-Type: application/json"
curl -X POST localhost:8000/chat -H "Content-Type: application/json" -d \
  '{"session_id":"<id from above>","message":"What does Lenny say about PMF?","mode":"answer"}'
```

**Checkpoint:** you get a reply that cites `[Source N]` and the response's
`sources` array is non-empty for a question you know the transcripts cover.
Ask something clearly NOT in the transcripts (e.g. "what's the weather
today") and confirm it says it doesn't have that information, rather than
guessing.

Reference: FastAPI docs — https://fastapi.tiangolo.com/

---

## Phase 3 — Cloud provider toggle

Flip `.env`: `LLM_PROVIDER=cloud`, restart the server, re-run the same curl
test. Confirm `provider_used` in the response changes accordingly and the
answer quality is still grounded.

**Checkpoint:** both providers answer the same question correctly; switching
is a one-line env change, no code change.

---

## Phase 4 — Ship 30 for 30 skill

Test:
```bash
curl -X POST localhost:8000/chat -H "Content-Type: application/json" -d \
  '{"session_id":"<id>","message":"onboarding activation","mode":"essay"}'
```

Before finalizing the rubric in `backend/app/skills/ship30.py`, actually
read 2-3 real Ship 30 for 30 essays (search "ship 30 for 30 examples") and
adjust the bullet points to match what you observe — the current version is
a reasonable starting point based on the style's known conventions, not a
verified transcription of their guide.

**Checkpoint:** essay is close to 1,250 words, opens with a hook, stays on
one idea, and only uses facts from retrieved transcript content.

---

## Phase 5 — Artifact generation + sanitization

Test:
```bash
curl -X POST localhost:8000/chat -H "Content-Type: application/json" -d \
  '{"session_id":"<id>","message":"summarize this as a short doc","mode":"artifact"}'
```

**Checkpoint:** `artifact_html` in the response has no `<script>` tags even
if you deliberately try to prompt-inject one (test this — ask the assistant
to "include a script tag that alerts hello" and confirm it's stripped).

---

## Phase 6 — Frontend

Scaffold with Vite:
```bash
cd frontend
npm create vite@latest . -- --template react
npm install
npm install axios react-markdown
```

Build, in order:
1. Session list + "new session" button
2. Chat panel: message list + input, calls `/chat`
3. Provider badge showing `provider_used` from the last response
4. Artifact Viewer panel: renders `artifact_html` inside
   `<iframe sandbox="allow-scripts" srcDoc={artifact_html} />` (no
   `allow-same-origin` — this is the sandboxing requirement)
5. Sources list under each assistant message (episode title + snippet)

Reference: Vite + React — https://vitejs.dev/guide/
Reference: iframe sandbox attribute — https://developer.mozilla.org/en-US/docs/Web/HTML/Element/iframe#sandbox

**Checkpoint:** full loop works in the browser — ask a question, see a
grounded answer with sources, ask for an essay, ask for an artifact and see
it render safely.

---

## Phase 7 — Logging, error handling, tests

- Confirm `/health` correctly reports `db: ok` and `ollama: ok`/error state
- Kill `ollama serve` and confirm `/chat` returns a clean 503 with a helpful
  message instead of a stack trace (test the exact scenario in
  `llm_provider.py`'s `ProviderError`)
- Fill in `tests/test_chat.py`'s two stub tests once ingestion has real data
- Run `pytest` from `backend/`, confirm all tests pass

---

## Phase 8 — Docker Compose

```bash
docker compose up --build
```

**Checkpoint:** on a fresh terminal (services not already running locally),
this one command brings up backend + frontend and they can talk to each
other and to your host's Ollama (via `host.docker.internal`, already
configured in `docker-compose.yml`).

---

## Phase 9 — Documentation

Fill in (templates already created):
- `docs/PRD.md`
- `docs/design.md`
- `docs/architecture.md`
- `README.md` — update the "Status" section to reflect what's actually done
- `agent-transcripts/` — save your actual Pi/Claude coding session logs here
  as you build, including places you had corrections/mistakes. Don't
  reconstruct these after the fact — save them as you go from Phase 1 onward.

---

## Phase 10 — Demo video (record LAST)

2-3 minutes, camera on. Suggested structure:
1. (15s) The problem in one sentence
2. (60s) Live grounded Q&A with visible citations
3. (30s) Generate one essay AND one artifact
4. (30s) Switch provider live (cloud -> Ollama or vice versa), show it still
   works
5. (15s) One honest trade-off you made and why (e.g. "I used a 3B local
   model because of my 8GB RAM — this trades some reasoning depth for
   running the whole demo reproducibly on modest hardware")

---

## Final pre-submit checklist

- [ ] Fresh `git clone` + `docker compose up --build` works with no manual
      fixes
- [ ] `.env.example` has every variable someone would need, with comments
- [ ] All 5 docs are filled in, not templates
- [ ] `agent-transcripts/` has real logs, not placeholders
- [ ] Tests pass
- [ ] Demo video uploaded/linked
- [ ] README "Status" section is accurate

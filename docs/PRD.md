# PRD — The Lenny Growth Assistant

## Problem
Product and growth practitioners want quick, sourced answers drawn from
Lenny's Podcast without scrubbing hours of audio or trusting an AI summary
they can't verify. Generic LLM chat can answer confidently but ungrounded;
this tool answers only from real transcript content and shows exactly where
each claim came from.

## User
An individual PM, growth practitioner, or founder — single-tenant demo, no
multi-user auth in this version.

## Success metric
**% of answers that include at least one verifiable, correctly-attributed
transcript citation.** Chosen over a pure "helpfulness" metric because the
core value proposition is trustworthy grounding, not just fluent answers —
an ungrounded but fluent answer is a failure mode this metric specifically
catches.

## Scope

### In scope
- Grounded Q&A over 303 real Lenny's Podcast episodes, with citations and
  YouTube links
- Explicit hallucination guard: the assistant says so when the transcripts
  don't cover a question, rather than guessing
- Ship 30 for 30 style essay generation from a grounded answer
- Structured reference-document generation (Artifact mode), rendered in a
  sandboxed viewer with a real `.docx` download
- Local (Ollama) and free cloud (Gemini) LLM provider toggle, switchable via
  one environment variable
- Session persistence — conversations and their artifacts survive a page
  reload
- Docker Compose deployment, verified to build and run cleanly from a fresh
  clone

### Out of scope (and why)
- Multi-user auth — single-tenant demo is sufficient to prove the concept
- Video/audio transcript re-scraping — using the pre-published, actively
  maintained transcripts repo instead
- Model fine-tuning — RAG grounding plus explicit prompt constraints proved
  sufficient (see "A real issue found and fixed" in `docs/design.md`)
- Response streaming — the backend currently returns the full response at
  once rather than streaming tokens; this is the single biggest lever for
  perceived speed and the top item in "what I'd do with more time"

## Assumptions
- Transcripts are text-only, English, and reasonably clean (verified against
  the actual repo's YAML frontmatter and transcript body)
- No expectation of persistent user identity across browser sessions —
  sessions are identified by ID, not login
- A single free-tier cloud LLM (Gemini) is enough to satisfy "at least one
  cloud provider," rather than needing a paid Anthropic key

## Risks
- **Hallucination on named entities**: even with strict "answer only from
  context" prompting, a model can still substitute a well-known public
  figure's name/story for the real (less famous) source it retrieved — this
  happened during development and required a structural fix, not just a
  politer prompt. See `docs/design.md` for the full writeup.
- **Small local model quality**: Ollama's `llama3.2:3b` trades reasoning
  depth for running on 8GB RAM — a deliberate, documented trade-off, not an
  oversight.
- **Free-tier cloud instability**: OpenRouter's free models rotate and hit
  shared-pool rate limits without notice; Gemini's model names have also
  changed mid-development. The provider layer surfaces these as clear,
  actionable error messages rather than opaque 500s.
- **Unsafe HTML in artifacts**: mitigated by converting Markdown output to
  HTML server-side, sanitizing with an explicit tag/attribute allowlist
  (`bleach`), and rendering client-side inside a sandboxed `<iframe>` with no
  `allow-same-origin` — verified directly against a real `<script>` +
  `onclick` payload, not just assumed safe.
- **Cost**: zero — both LLM paths (Ollama, Gemini free tier) and Pi Coding
  Agent are free; no paid Anthropic key was used anywhere in this build.

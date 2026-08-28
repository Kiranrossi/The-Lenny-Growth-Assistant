"""
Run with: cd backend && python -m pytest ../tests/test_chat.py -v

Note: these tests hit the real Supabase DB and the real LLM provider
configured in .env (no mocking) — the same setup used for manual curl
testing throughout development. Make sure Ollama is running (if
LLM_PROVIDER=ollama) or a valid cloud key is set (if LLM_PROVIDER=cloud)
before running.
"""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint_returns_200():
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert "db" in body
    assert "provider" in body


def test_create_and_list_session():
    resp = client.post("/sessions", json={"title": "Test session"})
    assert resp.status_code == 200
    session = resp.json()
    assert session["title"] == "Test session"

    resp = client.get("/sessions")
    assert resp.status_code == 200
    assert any(s["id"] == session["id"] for s in resp.json())


def test_chat_with_no_matching_context_says_so():
    """The assistant should admit uncertainty rather than hallucinate when
    the question has no good match in the transcripts."""
    session = client.post("/sessions", json={"title": "test-no-match"}).json()
    resp = client.post("/chat", json={
        "session_id": session["id"],
        "message": "What is the capital of Mongolia?",
        "mode": "answer",
    })
    assert resp.status_code == 200
    reply = resp.json()["reply"].lower()
    print(f"\nActual reply: {reply}\n")
    assert any(phrase in reply for phrase in [
        "don't have", "does not contain", "doesn't contain",
        "no information", "not contain", "couldn't find",
        "cannot find", "can't find", "not mentioned", "not mention",
        "no mention", "not discuss", "doesn't discuss",
        "not covered", "not include", "doesn't include",
        "unable to", "not provided", "not available",
    ])


def test_chat_returns_sources_when_grounded():
    """A question clearly covered by an ingested episode should return a
    grounded answer with non-empty, real sources."""
    session = client.post("/sessions", json={"title": "test-grounded"}).json()
    resp = client.post("/chat", json={
        "session_id": session["id"],
        "message": "What does the Stripe CTO say about building a culture of excellence?",
        "mode": "answer",
    })
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["sources"]) > 0
    assert any("Stripe" in s["episode_title"] for s in body["sources"])
    assert body["provider_used"]

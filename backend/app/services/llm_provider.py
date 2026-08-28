"""
Single entry point for "call the LLM". Every other part of the app calls
`generate()` and never touches Ollama/OpenRouter/Gemini directly. This is
what makes LLM_PROVIDER=ollama vs LLM_PROVIDER=cloud a one-line env change.
"""
import httpx

from app.config import settings


class ProviderError(Exception):
    """Raised when a provider is unreachable or misconfigured, so routers
    can turn it into a clean error response instead of a raw stack trace."""


async def generate(system_prompt: str, messages: list[dict]) -> tuple[str, str]:
    """
    messages: [{"role": "user"|"assistant", "content": str}, ...]
    Returns (reply_text, provider_label) e.g. ("...", "ollama:llama3.2:3b")
    """
    if settings.llm_provider == "ollama":
        return await _call_ollama(system_prompt, messages)
    return await _call_cloud(system_prompt, messages)


async def _call_ollama(system_prompt: str, messages: list[dict]) -> tuple[str, str]:
    payload = {
        "model": settings.ollama_model,
        "messages": [{"role": "system", "content": system_prompt}] + messages,
        "stream": False,
    }
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                f"{settings.ollama_base_url}/api/chat", json=payload
            )
            resp.raise_for_status()
            data = resp.json()
            return data["message"]["content"], f"ollama:{settings.ollama_model}"
    except httpx.ConnectError as e:
        raise ProviderError(
            "Ollama isn't reachable. Run `ollama serve` and "
            f"`ollama pull {settings.ollama_model}` first."
        ) from e


async def _call_cloud(system_prompt: str, messages: list[dict]) -> tuple[str, str]:
    if settings.openrouter_api_key:
        return await _call_openrouter(system_prompt, messages)
    if settings.gemini_api_key:
        return await _call_gemini(system_prompt, messages)
    raise ProviderError(
        "LLM_PROVIDER=cloud but no OPENROUTER_API_KEY or GEMINI_API_KEY is set "
        "in .env. Get a free key from openrouter.ai or ai.google.dev."
    )


async def _call_openrouter(system_prompt: str, messages: list[dict]) -> tuple[str, str]:
    headers = {"Authorization": f"Bearer {settings.openrouter_api_key}"}
    payload = {
        "model": settings.openrouter_model,
        "messages": [{"role": "system", "content": system_prompt}] + messages,
    }
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=payload,
        )
        if resp.status_code == 404:
            raise ProviderError(
                f"OpenRouter returned 404 for model '{settings.openrouter_model}'. "
                "Free model IDs rotate — check the current list at "
                "https://openrouter.ai/models?max_price=0 and update OPENROUTER_MODEL in .env."
            )
        resp.raise_for_status()
        data = resp.json()
        text = data["choices"][0]["message"]["content"]
        return text, f"openrouter:{settings.openrouter_model}"


async def _call_gemini(system_prompt: str, messages: list[dict]) -> tuple[str, str]:
    # Gemini's API takes a single "contents" list, so fold system_prompt into
    # the first turn rather than a separate system role.
    contents = [{"role": "user", "parts": [{"text": system_prompt}]}]
    for m in messages:
        role = "model" if m["role"] == "assistant" else "user"
        contents.append({"role": role, "parts": [{"text": m["content"]}]})

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
    )
    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(url, json={"contents": contents})
        resp.raise_for_status()
        data = resp.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return text, f"gemini:{settings.gemini_model}"

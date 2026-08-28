"""
Central configuration. Everything the app needs from the environment
is read here ONCE, so no other file should call os.environ directly.
This is what makes the LLM provider "swappable without changing code" —
routers/services only ever read `settings.llm_provider`, never an env var.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database
    database_url: str

    # Provider toggle
    llm_provider: str = "ollama"  # "ollama" | "cloud"

    # Ollama
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"
    ollama_embed_model: str = "nomic-embed-text"

    # Cloud (pick one at runtime based on which key is set)
    openrouter_api_key: str | None = None
    openrouter_model: str = "meta-llama/llama-3.3-8b-instruct:free"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.0-flash"

    # App behavior
    log_level: str = "INFO"
    max_context_messages: int = 10
    retrieval_top_k: int = 5
    frontend_origin: str = "http://localhost:5173"


settings = Settings()

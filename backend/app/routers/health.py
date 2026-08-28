import httpx
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(db: Session = Depends(get_db)):
    status = {"db": "unknown", "ollama": "unknown", "provider": settings.llm_provider}

    try:
        db.execute(text("SELECT 1"))
        status["db"] = "ok"
    except Exception as e:
        status["db"] = f"error: {e}"

    if settings.llm_provider == "ollama":
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                r = await client.get(f"{settings.ollama_base_url}/api/tags")
                status["ollama"] = "ok" if r.status_code == 200 else f"error: {r.status_code}"
        except Exception as e:
            status["ollama"] = f"unreachable: {e}"
    else:
        status["ollama"] = "not used (cloud provider active)"

    return status

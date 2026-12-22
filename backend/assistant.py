"""
Task 1 — The Stateless Baseline (Level L0).

Standalone entry point matching the Topic 1 assessment specification:
  - One prompt in, one completion out
  - No memory / state
  - No tools
  - No agent loop

Reuses environment configuration (OpenRouter or OpenAI) from app.core.config.
Run:
    python backend/assistant.py
"""
from __future__ import annotations

import os
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from openai import OpenAI

from app.core.config import get_settings

SYSTEM_PROMPT = "You are a helpful assistant. You have no tools."


def _get_client() -> tuple[OpenAI, str]:
    settings = get_settings()
    api_key = settings.effective_api_key or os.environ.get("OPENROUTER_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "No LLM API key found. Set OPENROUTER_API_KEY or OPENAI_API_KEY in backend/.env or environment."
        )
    headers = {}
    if settings.is_openrouter:
        headers = {
            "HTTP-Referer": settings.openrouter_site_url,
            "X-Title": settings.openrouter_app_name,
        }
    client = OpenAI(
        api_key=api_key,
        base_url=settings.effective_base_url,
        default_headers=headers or None,
        timeout=settings.llm_request_timeout_seconds,
    )
    return client, settings.llm_model


def ask(question: str) -> str:
    """Single stateless prompt-completion call (no memory, no tools, no loop)."""
    client, model = _get_client()
    response = client.chat.completions.create(
        model=model,
        temperature=0,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": question},
        ],
    )
    return response.choices[0].message.content or ""


if __name__ == "__main__":
    print(ask("How many words are in the file notes.txt?"))

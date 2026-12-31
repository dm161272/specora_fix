from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# Import both provider adapters during application startup. This avoids first-use
# SDK imports inside a Reflex event loop.
from specora.services.ai_provider import GeminiProvider
from specora.services.ai_provider_groq import GroqProvider

load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)


def build_provider(name: str | None = None):
    selected = (name or os.getenv("AI_PROVIDER", "gemini")).strip().lower()
    if selected == "gemini":
        return GeminiProvider()
    if selected == "groq":
        return GroqProvider()
    raise ValueError(f"AI_PROVIDER no soportado: {selected}. Usa 'gemini' o 'groq'.")


provider = build_provider()

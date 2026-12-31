from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from pathlib import Path

import httpx
from dotenv import load_dotenv

from specora.schemas import EspecificacionAPI, GenerateRequest

# Reflex doesn't guarantee that every launcher preloads the project's .env.
# Resolve it from the app root so `reflex run` and a standalone ASGI server agree.
load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)


class SpecificationProvider(ABC):
    @abstractmethod
    async def generate(self, request: GenerateRequest) -> EspecificacionAPI:
        raise NotImplementedError


class GeminiProvider(SpecificationProvider):
    """Gemini REST adapter; model and key are configurable and never sent to clients."""

    def __init__(self) -> None:
        self.api_key = os.getenv("GEMINI_API_KEY", "")
        self.model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

    async def generate(self, request: GenerateRequest) -> EspecificacionAPI:
        if not self.api_key:
            raise RuntimeError("Falta GEMINI_API_KEY; la generación con IA no está configurada.")
        schema = EspecificacionAPI.model_json_schema()
        prompt = ("Create or update a REST API specification. Return only JSON matching the schema. "
                  "Use concise Spanish descriptions. Never include markdown.\n\n"
                  f"User request: {request.prompt}\n"
                  f"Existing specification: {request.especificacion_actual.model_dump_json() if request.especificacion_actual else 'none'}")
        url = ("https://generativelanguage.googleapis.com/v1beta/models/"
               f"{self.model}:generateContent")
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(url, params={"key": self.api_key}, json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json",
                                     "responseJsonSchema": schema},
            }, headers={"x-goog-api-key": self.api_key})
        if response.status_code == 429:
            raise RuntimeError("Gemini aplicó un límite de uso. Inténtalo más tarde.")
        response.raise_for_status()
        body = response.json()
        try:
            text = body["candidates"][0]["content"]["parts"][0]["text"]
            return EspecificacionAPI.model_validate(json.loads(text))
        except (KeyError, IndexError, json.JSONDecodeError) as exc:
            raise RuntimeError("Gemini devolvió una respuesta que no se pudo validar.") from exc


provider: SpecificationProvider = GeminiProvider()

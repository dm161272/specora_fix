from __future__ import annotations

import json
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

from specora.schemas import EspecificacionAPI, GenerateRequest
from specora.services.provider_settings import ai_request_timeout

load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)


class GroqProvider:
    """Groq Chat Completions adapter using non-blocking HTTPX I/O."""

    def __init__(self) -> None:
        self.api_key = os.getenv("GROQ_API_KEY", "").strip()
        self.model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip()

    async def generate(self, request: GenerateRequest) -> EspecificacionAPI:
        if not self.api_key:
            raise RuntimeError(
                "Falta GROQ_API_KEY; configura tu clave de Groq en el archivo .env."
            )
        if not self.model:
            raise RuntimeError("Falta GROQ_MODEL; configura un modelo disponible en Groq.")

        existing = (
            request.especificacion_actual.model_dump_json()
            if request.especificacion_actual
            else "ninguna"
        )
        prompt = (
            f"Solicitud: {request.prompt}\n\n"
            f"Especificación actual para modificar, si existe: {existing}\n\n"
            "Genera o modifica una especificación REST. Escribe las descripciones en español. "
            "Devuelve exclusivamente un objeto JSON válido compatible con el esquema indicado. "
            "Incluye todos los campos que correspondan y conserva los valores actuales no "
            "mencionados por el usuario. No incluyas Markdown ni bloques de código."
        )
        schema = EspecificacionAPI.model_json_schema()
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Eres un arquitecto de APIs REST. Devuelve solo JSON válido que "
                        "represente una especificación API y respeta este JSON Schema: "
                        + json.dumps(schema, ensure_ascii=False)
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.2,
        }

        try:
            async with httpx.AsyncClient(timeout=ai_request_timeout()) as client:
                response = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            raise RuntimeError(
                "Groq tardó demasiado en responder. Comprueba la conexión y vuelve a intentarlo."
            ) from exc
        except httpx.HTTPError as exc:
            raise RuntimeError(f"No se pudo conectar con Groq: {exc}") from exc

        if response.status_code == 401:
            raise RuntimeError(
                "Groq rechazó la clave (HTTP 401). Comprueba GROQ_API_KEY y que siga activa."
            )
        if response.status_code == 429:
            raise RuntimeError(
                "Groq alcanzó el límite de uso de la cuenta. Revisa los límites y la facturación "
                "en Groq Console y vuelve a intentarlo."
            )
        if response.status_code == 404:
            detail = _error_detail(response)
            raise RuntimeError(
                f"Groq devolvió HTTP 404: el modelo '{self.model}' o el endpoint no existe "
                f"o no está disponible para esta cuenta. Comprueba GROQ_MODEL. Detalle: {detail}"
            )
        if response.status_code == 400:
            detail = _error_detail(response)
            raise RuntimeError(
                "Groq rechazó los parámetros de la petición (HTTP 400). Comprueba el modelo "
                f"y los parámetros admitidos. Detalle: {detail}"
            )
        if response.is_error:
            raise RuntimeError(
                f"Groq devolvió HTTP {response.status_code}. Detalle: {_error_detail(response)}"
            )

        try:
            body = response.json()
            content = body["choices"][0]["message"]["content"]
            if not content:
                raise ValueError("respuesta vacía")
            return EspecificacionAPI.model_validate(json.loads(content))
        except (KeyError, IndexError, json.JSONDecodeError, TypeError, ValueError) as exc:
            raise RuntimeError(
                "Groq no devolvió un JSON válido para EspecificacionAPI. "
                "Prueba otro modelo compatible con JSON mode."
            ) from exc


def _error_detail(response: httpx.Response) -> str:
    """Extract a concise provider error without exposing authorization headers."""
    try:
        body = response.json()
        error = body.get("error", body) if isinstance(body, dict) else body
        if isinstance(error, dict):
            return str(error.get("message") or error.get("code") or error)[:800]
        return str(error)[:800]
    except ValueError:
        return response.text[:800]

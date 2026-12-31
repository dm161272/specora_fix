import json
from types import SimpleNamespace

import httpx
import pytest

from specora.schemas import EspecificacionAPI, GenerateRequest
from specora.services import ai_provider as gemini_module
from specora.services import ai_provider_groq as groq_module


def valid_spec_json():
    return EspecificacionAPI(name="Test API").model_dump_json()


@pytest.mark.asyncio
async def test_gemini_uses_interactions_api_and_parses_output(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "unit-test-key")
    observed = {}
    original_client = httpx.AsyncClient

    def handler(request):
        observed["url"] = str(request.url)
        observed["headers"] = request.headers
        observed["body"] = json.loads(request.content)
        return httpx.Response(200, json={"steps": [{"type": "model_output", "content": [
            {"type": "text", "text": valid_spec_json()}
        ]}]})

    def mock_client(**kwargs):
        return original_client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(gemini_module.httpx, "AsyncClient", mock_client)
    result = await gemini_module.GeminiProvider().generate(GenerateRequest(prompt="Diseña una API"))
    assert result.name == "Test API"
    assert observed["url"] == "https://generativelanguage.googleapis.com/v1beta/interactions"
    assert observed["headers"]["api-revision"] == "2026-05-20"
    assert observed["body"]["store"] is False
    assert observed["body"]["response_format"]["mime_type"] == "application/json"


@pytest.mark.asyncio
async def test_gemini_timeout_has_actionable_error(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "unit-test-key")
    original_client = httpx.AsyncClient

    def handler(request):
        raise httpx.ReadTimeout("timed out")

    def mock_client(**kwargs):
        return original_client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(gemini_module.httpx, "AsyncClient", mock_client)
    with pytest.raises(RuntimeError, match="Gemini tardó demasiado"):
        await gemini_module.GeminiProvider().generate(GenerateRequest(prompt="Diseña una API"))


@pytest.mark.asyncio
async def test_gemini_followup_returns_model_question(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "unit-test-key")
    observed = {}
    original_client = httpx.AsyncClient

    def handler(request):
        observed["body"] = json.loads(request.content)
        return httpx.Response(200, json={"output_text": "¿Qué roles tendrán los usuarios?"})

    def mock_client(**kwargs):
        return original_client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(gemini_module.httpx, "AsyncClient", mock_client)
    result = await gemini_module.GeminiProvider().ask_followup("Usuario: API de gestión de tareas")
    assert result == "¿Qué roles tendrán los usuarios?"
    assert observed["body"]["store"] is False
    assert "Responde brevemente" in observed["body"]["system_instruction"]


@pytest.mark.asyncio
async def test_groq_uses_async_chat_completions_and_parses_output(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "unit-test-key")
    observed = {}
    original_client = httpx.AsyncClient

    def handler(request):
        observed["url"] = str(request.url)
        observed["headers"] = request.headers
        observed["body"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {
            "content": valid_spec_json()
        }}]})

    def mock_client(**kwargs):
        return original_client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(groq_module.httpx, "AsyncClient", mock_client)
    result = await groq_module.GroqProvider().generate(GenerateRequest(prompt="Diseña una API"))
    assert result.name == "Test API"
    assert observed["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert observed["headers"]["authorization"] == "Bearer unit-test-key"
    assert observed["body"]["model"] == "openai/gpt-oss-20b"
    assert observed["body"]["response_format"] == {"type": "json_object"}


@pytest.mark.asyncio
async def test_groq_404_includes_model_and_provider_detail(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "unit-test-key")
    original_client = httpx.AsyncClient

    def handler(request):
        return httpx.Response(404, json={"error": {"message": "model not found"}})

    def mock_client(**kwargs):
        return original_client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(groq_module.httpx, "AsyncClient", mock_client)
    with pytest.raises(RuntimeError, match="model not found"):
        await groq_module.GroqProvider().generate(GenerateRequest(prompt="Diseña una API"))


def test_reflex_config_explicitly_registers_sitemap_plugin():
    from pathlib import Path

    source = (Path(__file__).parents[1] / "rxconfig.py").read_text(encoding="utf-8")
    assert "plugins=[rx.plugins.SitemapPlugin()]" in source


def test_ai_request_timeout_is_bounded(monkeypatch):
    from specora.services.provider_settings import ai_request_timeout

    monkeypatch.setenv("AI_REQUEST_TIMEOUT_SECONDS", "9999")
    assert ai_request_timeout() == 300
    monkeypatch.setenv("AI_REQUEST_TIMEOUT_SECONDS", "bad-value")
    assert ai_request_timeout() == 90

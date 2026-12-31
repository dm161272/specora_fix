import pytest

from specora.services import generation


@pytest.mark.asyncio
async def test_followup_question_uses_selected_provider_and_conversation(monkeypatch):
    observed = {}

    class FakeProvider:
        def ensure_configured(self):
            observed["configured"] = True

        async def ask_followup(self, conversation):
            observed["conversation"] = conversation
            return "¿Los usuarios pueden cancelar una reserva?"

    monkeypatch.setenv("AI_DAILY_REQUEST_BUDGET", "3")
    generation._usage.clear()

    def fake_provider(name):
        observed["provider"] = name
        return FakeProvider()

    monkeypatch.setattr(generation, "build_provider", fake_provider)

    result = await generation.ask_followup_question(
        [["user", "Quiero una API para reservas de salas."],
         ["assistant", "¿Debe tener permisos por rol?"],
         ["user", "Sí, usuarios y administradores."]],
        provider_name="groq",
    )

    assert result == "¿Los usuarios pueden cancelar una reserva?"
    assert observed["provider"] == "groq"
    assert observed["configured"] is True
    assert "reservas de salas" in observed["conversation"]
    assert "usuarios y administradores" in observed["conversation"]
    assert (await generation.remaining_budget())["usos_locales_hoy"] == 1

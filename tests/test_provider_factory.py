from specora.services.ai_provider_groq import GroqProvider
from specora.services.provider_factory import build_provider


def test_groq_provider_is_selected_without_replacing_gemini():
    assert isinstance(build_provider("groq"), GroqProvider)
    assert build_provider("gemini").__class__.__name__ == "GeminiProvider"


def test_unknown_provider_is_rejected():
    try:
        build_provider("unknown")
    except ValueError as exc:
        assert "groq" in str(exc)
    else:
        raise AssertionError("Unknown provider should be rejected")

from specora.state import AppState


def test_language_selector_labels_change_session_language():
    state = AppState()

    state.set_language("Español")
    assert state.language == "es"

    state.set_language("Català")
    assert state.language == "ca"

    state.set_language("English")
    assert state.language == "en"


def test_language_selector_accepts_locale_codes_and_ignores_unknown_values():
    state = AppState()

    state.set_language("ca")
    assert state.language == "ca"

    state.set_language("unsupported")
    assert state.language == "ca"

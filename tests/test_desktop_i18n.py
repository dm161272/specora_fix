from specora_desktop.i18n import LANGUAGES, translate


def test_desktop_locales_are_available():
    assert LANGUAGES == {"en": "English", "es": "Español", "ca": "Català"}


def test_desktop_translation_is_reversible_from_source_text():
    source = "Generador"
    assert translate(source, "en") == "Studio"
    assert translate(source, "es") == source
    assert translate(source, "ca") == source


def test_unknown_or_dynamic_text_is_preserved():
    value = "A user-generated API name"
    assert translate(value, "en") == value
    assert translate(value, "ca") == value


def test_desktop_menu_file_label_is_localized():
    assert translate("Archivo", "en") == "File"
    assert translate("Archivo", "es") == "Archivo"
    assert translate("Archivo", "ca") == "Fitxer"


def test_desktop_has_one_global_provider_picker():
    from pathlib import Path
    import ast

    source = Path(__file__).parents[1] / "specora_desktop" / "app.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    provider_pickers = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if not (isinstance(func, ast.Attribute) and func.attr == "Combobox"):
            continue
        if any(keyword.arg == "textvariable" and isinstance(keyword.value, ast.Attribute)
               and keyword.value.attr == "provider" for keyword in node.keywords):
            provider_pickers.append(node)
    assert len(provider_pickers) == 1

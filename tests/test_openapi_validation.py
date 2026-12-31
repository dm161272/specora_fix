from specora.schemas import EspecificacionAPI
from specora.services.openapi_export import openapi_document
from specora.services.validation import validate_spec


def _spec(**extra):
    base = {"name": "Reservas", "entities": [{"name": "Reserva", "fields": {"fecha": "date"}}],
            "endpoints": [
                {"method": "GET", "path": "/reservas/{id}", "summary": "Detalle"},
                {"method": "POST", "path": "/reservas", "summary": "Crear",
                 "request_schema": {"type": "object"}}]}
    return {**base, **extra}


def test_openapi_declares_path_params_ids_and_components():
    doc = openapi_document(EspecificacionAPI.model_validate(_spec()))
    get = doc["paths"]["/api/reservas/{id}"]["get"]
    assert get["parameters"][0]["name"] == "id" and get["parameters"][0]["in"] == "path"
    assert "201" in doc["paths"]["/api/reservas"]["post"]["responses"]
    assert doc["components"]["schemas"]["Reserva"]["properties"]["fecha"]["format"] == "date"
    ids = [o["operationId"] for p in doc["paths"].values() for o in p.values()]
    assert len(ids) == len(set(ids))


def test_trailing_slash_and_duplicate_entities_are_rejected():
    spec = _spec()
    spec["endpoints"].append({"method": "POST", "path": "/reservas/", "summary": "Otra"})
    spec["entities"].append({"name": "reserva", "fields": {}})
    valid, errors, _ = validate_spec(spec)
    assert not valid
    assert any("Ruta duplicada" in e for e in errors) and any("Entidad duplicada" in e for e in errors)


def test_paths_with_spaces_are_invalid():
    valid, _, _ = validate_spec(_spec(endpoints=[{"method": "GET", "path": "/a b", "summary": "Mala"}]))
    assert not valid

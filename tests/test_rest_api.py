from io import BytesIO
from zipfile import ZipFile

from specora import api
from specora.schemas import EspecificacionAPI
from specora.services import generation


def sample_spec(name="Reservas"):
    return {"name": name, "description": "API de reservas", "version": "1.0.0",
            "base_path": "/api", "entities": [{"name": "Reserva", "fields": {"fecha": "date"}}],
            "endpoints": [{"method": "GET", "path": "/reservas", "summary": "Lista reservas",
                           "response_schema": {"type": "array", "items": {"type": "object"}}}]}


def test_health_and_validation_do_not_use_ai(client):
    assert client.get("/api/salud").json() == {"estado": "ok"}
    response = client.post("/api/validar", json=sample_spec())
    assert response.status_code == 200
    assert response.json() == {"valida": True, "errores": []}


def test_crud_versions_exports_and_preview(client):
    created = client.post("/api/especificaciones", json=sample_spec()).json()
    spec_id = created["id"]
    assert created["current_version"] == 1
    updated = client.put(f"/api/especificaciones/{spec_id}", json=sample_spec("Reservas v2")).json()
    assert updated["current_version"] == 2
    assert len(client.get(f"/api/especificaciones/{spec_id}/versiones").json()) == 2
    restored = client.post(f"/api/especificaciones/{spec_id}/restaurar/1").json()
    assert restored["current_version"] == 3
    assert restored["especificacion"]["name"] == "Reservas"
    assert client.get(f"/api/especificaciones/{spec_id}/exportar?formato=json").json()["openapi"] == "3.1.0"
    assert "openapi: 3.1.0" in client.get(f"/api/especificaciones/{spec_id}/exportar?formato=yaml").text
    code = client.get(f"/api/especificaciones/{spec_id}/codigo")
    assert code.status_code == 200
    with ZipFile(BytesIO(code.content)) as archive:
        generated = archive.read("app.py").decode()
        assert "@app.get('/api/reservas'" in generated
        assert "preview_only" in generated
    api_record = client.post(f"/api/especificaciones/{spec_id}/desplegar", json={"target": "preview"}).json()
    assert api_record["status"] == "preview_only"
    preview = client.post(f"/api/apis/{api_record['id']}/preview", json={}).json()
    assert preview["simulacion"] is True
    resource_preview = client.get(f"/api/apis/{api_record['id']}/datos/reservas")
    assert resource_preview.status_code == 200
    assert resource_preview.json()["simulacion"] is True
    assert client.post(f"/api/apis/{api_record['id']}/pausar").json()["status"] == "paused"
    assert client.get(f"/api/apis/{api_record['id']}/datos/reservas").status_code == 409
    assert client.delete(f"/api/apis/{api_record['id']}").status_code == 204
    assert client.get("/api/especificaciones?pagina=1&limite=5").json()["total"] == 1
    assert client.delete(f"/api/especificaciones/{spec_id}").status_code == 204
    assert client.get(f"/api/especificaciones/{spec_id}/versiones").status_code == 200
    assert client.get(f"/api/especificaciones/{spec_id}").status_code == 404


def test_public_deploy_is_not_claimed_as_available(client):
    created = client.post("/api/especificaciones", json=sample_spec()).json()
    response = client.post(f"/api/especificaciones/{created['id']}/desplegar", json={"target": "public"})
    assert response.status_code == 501
    assert "proveedor" in response.json()["detail"]


def test_invalid_duplicate_routes_are_reported(client):
    spec = sample_spec()
    spec["endpoints"].append(spec["endpoints"][0])
    response = client.post("/api/validar", json=spec)
    assert response.json()["valida"] is False
    assert "Ruta duplicada" in response.json()["errores"][0]


def test_generate_uses_provider_and_validation_does_not(monkeypatch, client):
    class FakeProvider:
        calls = 0

        async def generate(self, request):
            self.calls += 1
            return EspecificacionAPI.model_validate(sample_spec())

    fake = FakeProvider()
    generation._usage.clear()
    monkeypatch.setattr(generation, "provider", fake)
    generated = client.post("/api/generar", json={"prompt": "Diseña una API de reservas"})
    assert generated.status_code == 200
    assert generated.json()["name"] == "Reservas"
    assert fake.calls == 1
    client.post("/api/validar", json=sample_spec())
    assert fake.calls == 1
    assert client.get("/api/limites").json()["usos_locales_hoy"] == 1


def test_generate_uses_provider_selected_by_desktop_client(monkeypatch, client):
    class FakeProvider:
        calls = 0

        async def generate(self, request):
            self.calls += 1
            return EspecificacionAPI.model_validate(sample_spec("Proveedor seleccionado"))

    fake = FakeProvider()
    generation._usage.clear()
    selected = []

    def fake_build_provider(name):
        selected.append(name)
        return fake

    monkeypatch.setattr(generation, "build_provider", fake_build_provider)
    response = client.post("/api/generar", json={
        "prompt": "Diseña una API de reservas", "proveedor": "groq"
    })
    assert response.status_code == 200
    assert selected == ["groq"]
    assert fake.calls == 1

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from specora_desktop.client import (ApiError, SpecoraClient, contract_rows, format_detail,
                                    safe_filename)

SEEN: list[tuple[str, str, object]] = []


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body=b"", ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _handle(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        SEEN.append((self.command, self.path, json.loads(raw) if raw else None))
        if self.path == "/api/salud":
            return self._send(200, b'{"estado":"ok"}')
        if self.path == "/api/validar":
            return self._send(422, json.dumps({"detail": [{"loc": ["body", "name"], "msg": "bad"}]}).encode())
        if self.path == "/api/generar/pregunta":
            return self._send(200, b'{"mensaje":"ok"}')
        if self.path.endswith("/exportar?formato=yaml"):
            return self._send(200, b"openapi: 3.1.0\n", "application/yaml")
        if self.command == "DELETE":
            return self._send(204)
        if self.path.startswith("/api/especificaciones/missing"):
            return self._send(404, b'{"detail":"Especificaci\\u00f3n no encontrada"}')
        return self._send(200, b'{"ok":true}')

    do_GET = do_POST = do_PUT = do_DELETE = _handle


@pytest.fixture
def client():
    SEEN.clear()
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield SpecoraClient(f"http://127.0.0.1:{server.server_port}")
    server.shutdown()


def test_roundtrip_and_errors(client):
    assert client.health() is True
    assert client.generate("api de reservas", None, "groq") == {"ok": True}
    assert SEEN[-1][2]["proveedor"] == "groq"
    assert client.ask_question([["user", "API de reservas"]], "gemini") == "ok"
    assert SEEN[-1][1] == "/api/generar/pregunta"
    assert SEEN[-1][2]["messages"] == [{"role": "user", "content": "API de reservas"}]
    assert client.export_openapi("a b", "yaml").startswith(b"openapi")
    assert "/api/especificaciones/a%20b/exportar" in SEEN[-1][1]
    assert client.delete_spec("x") is None
    with pytest.raises(ApiError, match="name: bad") as exc:
        client.validate({})
    assert exc.value.status == 422
    with pytest.raises(ApiError, match="no encontrada") as nf:
        client.get_spec("missing")
    assert nf.value.status == 404


def test_connection_error_is_actionable():
    with pytest.raises(ApiError, match="No se pudo conectar"):
        SpecoraClient("http://127.0.0.1:1").health()


def test_helpers():
    assert format_detail({"message": "Inválida", "errores": ["a", "b"]}) == "Inválida: a · b"
    title, base, rows = contract_rows({"name": "R", "version": "1.0.0", "base_path": "/api/",
                                       "endpoints": [{"method": "get", "path": "x", "summary": "S"}, 5]})
    assert (title, base, rows) == ("R · v1.0.0", "/api/", [("GET", "/api/x", "S")])
    assert safe_filename("Bad\r\nName", ".json") == "Bad_Name.json"


def test_default_desktop_api_url_uses_ipv4_loopback():
    from specora_desktop.client import DEFAULT_URL

    assert DEFAULT_URL == "http://127.0.0.1:8000"

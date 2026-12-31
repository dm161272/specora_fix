"""Standard-library HTTP client for the Specora REST API (no extra dependencies)."""
from __future__ import annotations

import json
import os
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

# Load project configuration before resolving the default URL. The CLI imports
# this module before the Tk application module, so loading .env only in app.py
# would be too late for the --url default.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env", override=False)
DEFAULT_URL = os.getenv("SPECORA_API_URL", "http://127.0.0.1:8000").rstrip("/")

DEFAULT_SPEC = {"name": "Mi API", "description": "", "version": "1.0.0",
                "base_path": "/api", "entities": [], "endpoints": []}
DEFAULT_SPEC_TEXT = json.dumps(DEFAULT_SPEC, indent=2, ensure_ascii=False)


class ApiError(Exception):
    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


def format_detail(detail: object) -> str:
    """Turn FastAPI error bodies (str, dict or pydantic list) into one readable line."""
    if isinstance(detail, str):
        return detail
    if isinstance(detail, dict):
        message, errors = detail.get("message", "Error"), detail.get("errores")
        return f"{message}: {' · '.join(map(str, errors))}" if errors else str(message)
    if isinstance(detail, list):
        parts = []
        for item in detail:
            if isinstance(item, dict):
                loc = ".".join(str(x) for x in item.get("loc", []) if x != "body")
                parts.append(f"{loc}: {item.get('msg', '')}" if loc else str(item.get("msg", "")))
            else:
                parts.append(str(item))
        return " · ".join(parts)
    return str(detail)


def contract_rows(spec: dict) -> tuple[str, str, list[tuple[str, str, str]]]:
    """(title, base_path, [(method, full_path, summary)]) from a possibly-invalid spec dict."""
    base = str(spec.get("base_path", ""))
    title = str(spec.get("name", "Mi API"))
    if spec.get("version"):
        title += f" · v{spec['version']}"
    rows = []
    endpoints = spec.get("endpoints", [])
    for ep in endpoints if isinstance(endpoints, list) else []:
        if not isinstance(ep, dict) or not isinstance(ep.get("path"), str) or not ep["path"]:
            continue
        rows.append((str(ep.get("method", "")).upper(),
                     base.rstrip("/") + "/" + ep["path"].lstrip("/"), str(ep.get("summary", ""))))
    return title, base, rows


def safe_filename(name: str, suffix: str) -> str:
    return (re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._") or "specification") + suffix


def status_label(status: str) -> str:
    return "Vista previa local" if status in {"preview_only", "paused"} else status


class SpecoraClient:
    def __init__(self, base_url: str = DEFAULT_URL, timeout: float = 30.0,
                 generate_timeout: float = 130.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.generate_timeout = generate_timeout

    # -- transport ---------------------------------------------------------
    def _request(self, method: str, path: str, *, body: object = None,
                 params: dict | None = None, timeout: float | None = None) -> bytes:
        url = self.base_url + path + ("?" + urllib.parse.urlencode(params) if params else "")
        headers = {"Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=timeout or self.timeout) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            try:
                parsed = json.loads(raw)
                detail = parsed.get("detail", parsed) if isinstance(parsed, dict) else parsed
            except ValueError:
                detail = raw.decode(errors="replace") or str(exc.reason)
            raise ApiError(format_detail(detail), exc.code) from exc
        except (socket.timeout, TimeoutError) as exc:
            raise ApiError("El servidor tardó demasiado en responder.") from exc
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, (socket.timeout, TimeoutError)):
                raise ApiError("El servidor tardó demasiado en responder.") from exc
            raise ApiError(f"No se pudo conectar con {self.base_url}. "
                           "¿Está en marcha el servidor (uv run reflex run)?") from exc

    def _json(self, method: str, path: str, **kw):
        raw = self._request(method, path, **kw)
        return json.loads(raw) if raw else None

    @staticmethod
    def _q(value: str) -> str:
        return urllib.parse.quote(value, safe="")

    # -- endpoints ---------------------------------------------------------
    def health(self) -> bool:
        return self._json("GET", "/api/salud", timeout=5).get("estado") == "ok"

    def generate(self, prompt: str, current: dict | None, provider: str | None) -> dict:
        return self._json("POST", "/api/generar", timeout=self.generate_timeout, body={
            "prompt": prompt, "especificacion_actual": current, "proveedor": provider})

    def ask_question(self, messages: list[list[str]], provider: str | None) -> str:
        body = {
            "messages": [{"role": role, "content": content[:3000]}
                         for role, content in messages[-16:]],
            "proveedor": provider,
        }
        result = self._json("POST", "/api/generar/pregunta", body=body,
                            timeout=self.generate_timeout)
        return result["mensaje"]

    def validate(self, spec: dict) -> dict:
        return self._json("POST", "/api/validar", body=spec)

    def list_specs(self, page: int = 1, limit: int = 100) -> dict:
        return self._json("GET", "/api/especificaciones", params={"pagina": page, "limite": limit})

    def create_spec(self, spec: dict) -> dict:
        return self._json("POST", "/api/especificaciones", body=spec)

    def get_spec(self, spec_id: str) -> dict:
        return self._json("GET", f"/api/especificaciones/{self._q(spec_id)}")

    def update_spec(self, spec_id: str, spec: dict) -> dict:
        return self._json("PUT", f"/api/especificaciones/{self._q(spec_id)}", body=spec)

    def delete_spec(self, spec_id: str) -> None:
        self._request("DELETE", f"/api/especificaciones/{self._q(spec_id)}")

    def list_versions(self, spec_id: str) -> list[dict]:
        return self._json("GET", f"/api/especificaciones/{self._q(spec_id)}/versiones")

    def restore_version(self, spec_id: str, version: int) -> dict:
        return self._json("POST", f"/api/especificaciones/{self._q(spec_id)}/restaurar/{int(version)}")

    def export_openapi(self, spec_id: str, fmt: str = "json") -> bytes:
        return self._request("GET", f"/api/especificaciones/{self._q(spec_id)}/exportar",
                             params={"formato": fmt})

    def download_spec_json(self, spec_id: str) -> bytes:
        return self._request("GET", f"/api/especificaciones/{self._q(spec_id)}/descargar-json")

    def download_code(self, spec_id: str) -> bytes:
        return self._request("GET", f"/api/especificaciones/{self._q(spec_id)}/codigo")

    def deploy_preview(self, spec_id: str) -> dict:
        return self._json("POST", f"/api/especificaciones/{self._q(spec_id)}/desplegar",
                          body={"target": "preview"})

    def list_apis(self) -> list[dict]:
        return self._json("GET", "/api/apis")

    def delete_api(self, api_id: str) -> None:
        self._request("DELETE", f"/api/apis/{self._q(api_id)}")

    def preview_api(self, api_id: str) -> dict:
        return self._json("POST", f"/api/apis/{self._q(api_id)}/preview", body={})

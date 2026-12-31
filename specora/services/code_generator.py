from __future__ import annotations

import json
import keyword
import re
import shutil
import unicodedata
from html import escape as escape_html
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

from specora.schemas import EspecificacionAPI


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROJECTS_DIR = PROJECT_ROOT / "created_projects"
_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}
_RESERVED_ROUTES = {("GET", "/__specora/docs"), ("GET", "/__specora/openapi.json"),
                    ("GET", "/__specora/health")}


def _project_slug(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-") or "api-project"
    return f"{slug[:48]}-{uuid4().hex[:8]}"


def _full_path(spec: EspecificacionAPI, route: str) -> str:
    return f"{spec.base_path.rstrip('/')}/{route.lstrip('/')}" or "/"


def _routes_for(spec: EspecificacionAPI) -> list[dict]:
    result = []
    seen: set[tuple[str, str]] = set()
    for endpoint in spec.endpoints:
        method = endpoint.method.upper()
        path = _full_path(spec, endpoint.path)
        if method not in _METHODS:
            raise ValueError(f"Unsupported HTTP method: {method}")
        if not re.fullmatch(r"/[A-Za-z0-9_./{}-]*", path):
            raise ValueError(f"Unsupported characters in route path: {path}")
        variables = re.findall(r"\{([^{}]+)\}", path)
        if any(not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) for name in variables):
            raise ValueError(f"Use simple {{parameter}} names in route paths: {path}")
        if len(set(variables)) != len(variables) or any(
            keyword.iskeyword(name) or name == "request" for name in variables
        ):
            raise ValueError(f"Path parameters must be unique and cannot be Python keywords or 'request': {path}")
        if path.count("{") != len(variables) or path.count("}") != len(variables):
            raise ValueError(f"Malformed path parameter in route: {path}")
        canonical_path = re.sub(r"\{[^{}]+\}", "{}", path)
        identity = (method, canonical_path)
        if identity in _RESERVED_ROUTES:
            raise ValueError(f"Route is reserved by the generated application: {method} {path}")
        if identity in seen:
            raise ValueError(f"Duplicate route in generated project: {method} {path}")
        seen.add(identity)
        result.append({
            "method": method,
            "path": path,
            "summary": endpoint.summary,
            "request_schema": endpoint.request_schema,
            "response_schema": endpoint.response_schema,
        })
    return result


def _backend_source(spec: EspecificacionAPI) -> str:
    routes = _routes_for(spec)
    routes_literal = repr(json.dumps(routes, ensure_ascii=False))
    spec_literal = repr(json.dumps(spec.model_dump(mode="json"), ensure_ascii=False))
    source = r'''from __future__ import annotations

import asyncio
import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from jsonschema import ValidationError as SchemaValidationError, validate as validate_json

API_SPEC: dict[str, Any] = json.loads(__SPEC_JSON__)
ROUTES: list[dict[str, Any]] = json.loads(__ROUTES_JSON__)
app = FastAPI(title=API_SPEC["name"], version=API_SPEC["version"],
              description=API_SPEC.get("description", ""),
              docs_url="/__specora/docs", openapi_url="/__specora/openapi.json", redoc_url=None)
allowed_origins = [value.strip() for value in os.getenv(
    "FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
).split(",") if value.strip()]
app.add_middleware(CORSMiddleware, allow_origins=allowed_origins,
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", str(Path(__file__).with_name("data.sqlite3"))))
DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)


@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(DATABASE_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("""CREATE TABLE IF NOT EXISTS api_records (
        collection TEXT NOT NULL, record_id TEXT NOT NULL, payload TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (collection, record_id))""")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _collection(path: str) -> str:
    segments = [segment for segment in path.strip("/").split("/") if segment]
    resource = []
    for segment in segments:
        if segment.startswith("{") and segment.endswith("}"):
            break
        resource.append(segment)
    return "/" + "/".join(resource)


def _store(method: str, collection: str, record_id: str | None,
           payload: Any) -> Any:
    with _connect() as connection:
        if method == "GET":
            if record_id is not None:
                row = connection.execute(
                    "SELECT payload FROM api_records WHERE collection=? AND record_id=?",
                    (collection, record_id),
                ).fetchone()
                return json.loads(row["payload"]) if row else None
            rows = connection.execute(
                "SELECT payload FROM api_records WHERE collection=? ORDER BY created_at, record_id",
                (collection,),
            ).fetchall()
            return [json.loads(row["payload"]) for row in rows]
        if method == "POST":
            record_id = str(payload.get("id") or uuid.uuid4()) if isinstance(payload, dict) else str(uuid.uuid4())
            record = {**payload, "id": record_id} if isinstance(payload, dict) else {"id": record_id, "value": payload}
            connection.execute(
                "INSERT INTO api_records (collection, record_id, payload) VALUES (?, ?, ?)",
                (collection, record_id, json.dumps(record, ensure_ascii=False)),
            )
            return record
        if record_id is None:
            raise ValueError("This operation requires a {id} path parameter.")
        row = connection.execute(
            "SELECT payload FROM api_records WHERE collection=? AND record_id=?",
            (collection, record_id),
        ).fetchone()
        current = json.loads(row["payload"]) if row else None
        if method == "GET":
            return current
        if method == "DELETE":
            if current is None:
                return None
            connection.execute(
                "DELETE FROM api_records WHERE collection=? AND record_id=?",
                (collection, record_id),
            )
            return {"deleted": True, "id": record_id}
        if method == "PUT":
            if current is None:
                return None
            updated = {**payload, "id": record_id} if isinstance(payload, dict) else {"id": record_id, "value": payload}
        elif method == "PATCH":
            if current is None:
                return None
            if not isinstance(payload, dict) or not isinstance(current, dict):
                raise ValueError("PATCH requires a JSON object body.")
            updated = {**current, **payload, "id": record_id}
        else:
            raise ValueError(f"Unsupported method: {method}")
        connection.execute(
            "UPDATE api_records SET payload=?, updated_at=CURRENT_TIMESTAMP WHERE collection=? AND record_id=?",
            (json.dumps(updated, ensure_ascii=False), collection, record_id),
        )
        return updated


def _sample(schema: dict[str, Any] | None) -> Any:
    schema = schema or {}
    if "example" in schema:
        return schema["example"]
    if "default" in schema:
        return schema["default"]
    kind = schema.get("type")
    if kind == "object":
        return {key: _sample(value) for key, value in schema.get("properties", {}).items()}
    if kind == "array":
        return []
    return {"string": "example", "integer": 1, "number": 1.0,
            "boolean": True}.get(kind)


async def _dispatch(request: Request, route: dict[str, Any], path_values: dict[str, str]) -> Any:
    method = route["method"]
    payload: Any = {}
    if method in {"POST", "PUT", "PATCH", "DELETE"} and request.headers.get("content-length") != "0":
        try:
            payload = await request.json()
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise HTTPException(status_code=400, detail="Request body must contain valid JSON.") from None
        except Exception:
            payload = {}
    schema = route.get("request_schema")
    if schema and method in {"POST", "PUT", "PATCH"}:
        try:
            validate_json(instance=payload, schema=schema)
        except SchemaValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.message) from exc
    collection = _collection(route["path"])
    record_id = next(iter(path_values.values()), None)
    if method == "GET" and not path_values:
        stored = await asyncio.to_thread(_store, method, collection, None, payload)
        response_type = (route.get("response_schema") or {}).get("type")
        if response_type == "array":
            return stored
        if response_type == "object":
            return stored[0] if stored else _sample(route.get("response_schema"))
        return stored if stored else _sample(route.get("response_schema"))
    try:
        result = await asyncio.to_thread(_store, method, collection, record_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="A record with this id already exists.") from None
    if result is None and method in {"GET", "PUT", "PATCH", "DELETE"}:
        raise HTTPException(status_code=404, detail="Record not found.")
    return result


@app.get("/__specora/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok", "name": API_SPEC["name"], "version": API_SPEC["version"]}

'''
    source = source.replace("__SPEC_JSON__", spec_literal).replace("__ROUTES_JSON__", routes_literal)
    for index, route in enumerate(routes):
        names = re.findall(r"\{([^{}]+)\}", route["path"])
        parameters = ", ".join(f"{name}: str" for name in names)
        signature = "request: Request" + (", " + parameters if parameters else "")
        values = "{" + ", ".join(f"{name!r}: {name}" for name in names) + "}"
        openapi_extra = {
            "responses": {"200": {"description": "Successful response", "content": {
                "application/json": {"schema": route["response_schema"]}}}}
        }
        if route.get("request_schema"):
            openapi_extra["requestBody"] = {"required": True, "content": {
                "application/json": {"schema": route["request_schema"]}}}
        source += (f"\nasync def _endpoint_{index}({signature}):\n"
                   f"    return await _dispatch(request, ROUTES[{index}], {values})\n\n"
                   f"app.add_api_route(ROUTES[{index}]['path'], _endpoint_{index}, "
                   f"methods=[ROUTES[{index}]['method']], summary=ROUTES[{index}]['summary'], "
                   f"status_code={201 if route['method'] == 'POST' else 200}, "
                   f"openapi_extra={openapi_extra!r})\n")
    return source


def project_files(spec: EspecificacionAPI) -> dict[str, str]:
    """Render a runnable FastAPI + React project from a validated API contract."""
    _routes_for(spec)  # Fail before writing any files if the contract cannot be routed safely.
    backend = _backend_source(spec)
    frontend_spec = json.dumps({
        "name": spec.name,
        "description": spec.description,
        "version": spec.version,
        "base_path": spec.base_path,
        "endpoints": [
            {"method": endpoint.method, "path": _full_path(spec, endpoint.path),
             "summary": endpoint.summary, "request_schema": endpoint.request_schema,
             "response_schema": endpoint.response_schema}
            for endpoint in spec.endpoints
        ],
    }, ensure_ascii=False, indent=2)
    react_app = r'''import { useMemo, useState } from "react";
import spec from "./spec.json";
import "./styles.css";

const methods = new Set(["POST", "PUT", "PATCH", "DELETE"]);
function sample(schema = {}) {
  if (schema.example !== undefined) return schema.example;
  if (schema.default !== undefined) return schema.default;
  if (schema.type === "object") return Object.fromEntries(Object.entries(schema.properties || {}).map(([key, value]) => [key, sample(value)]));
  if (schema.type === "array") return [];
  return ({ string: "", integer: 1, number: 1, boolean: true })[schema.type] ?? {};
}
export default function App() {
  const initialBase = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";
  const [base, setBase] = useState(initialBase);
  const [paths, setPaths] = useState(() => spec.endpoints.map(endpoint => endpoint.path));
  const [bodies, setBodies] = useState(() => spec.endpoints.map(endpoint => JSON.stringify(sample(endpoint.request_schema), null, 2)));
  const [results, setResults] = useState({});
  const [busy, setBusy] = useState({});
  const docsUrl = useMemo(() => `${base.replace(/\/$/, "")}/__specora/docs`, [base]);

  async function callEndpoint(index, endpoint) {
    setBusy(current => ({ ...current, [index]: true }));
    try {
      const options = { method: endpoint.method, headers: { Accept: "application/json" } };
      if (methods.has(endpoint.method)) {
        options.headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(JSON.parse(bodies[index] || "{}"));
      }
      const response = await fetch(`${base.replace(/\/$/, "")}${paths[index]}`, options);
      const text = await response.text();
      let body;
      try { body = text ? JSON.parse(text) : null; } catch { body = text; }
      setResults(current => ({ ...current, [index]: { status: response.status, body } }));
    } catch (error) {
      setResults(current => ({ ...current, [index]: { status: "Request error", body: String(error) } }));
    } finally {
      setBusy(current => ({ ...current, [index]: false }));
    }
  }

  return <main className="app-shell">
    <header className="topbar"><div><span className="brand-mark">S</span><span className="brand">{spec.name}</span></div>
      <span className="version">API v{spec.version}</span></header>
    <section className="hero"><p className="eyebrow">GENERATED API WORKSPACE</p><h1>{spec.name}</h1>
      <p>{spec.description || "Explore the generated API, submit requests, and inspect responses."}</p>
      <div className="server-control"><label htmlFor="api-base">Backend URL</label><input id="api-base" value={base} onChange={event => setBase(event.target.value)} />
        <a href={docsUrl} target="_blank" rel="noreferrer">Open API docs ↗</a></div>
    </section>
    <section className="endpoint-list"><div className="section-heading"><div><p className="eyebrow">INTERACTIVE CLIENT</p><h2>Endpoints</h2></div><span>{spec.endpoints.length} routes</span></div>
      {spec.endpoints.length === 0 && <p className="empty">No endpoints were included in this specification yet.</p>}
      {spec.endpoints.map((endpoint, index) => <article className="endpoint-card" key={`${endpoint.method}-${endpoint.path}-${index}`}>
        <div className="endpoint-head"><span className={`method method-${endpoint.method.toLowerCase()}`}>{endpoint.method}</span><code>{endpoint.path}</code>
          <span className="summary">{endpoint.summary}</span></div>
        <label className="field-label" htmlFor={`path-${index}`}>Request path <span>Edit {`{id}`} values as needed</span></label>
        <input id={`path-${index}`} className="path-input" value={paths[index]} onChange={event => setPaths(current => current.map((value, i) => i === index ? event.target.value : value))} />
        {methods.has(endpoint.method) && <><label className="field-label" htmlFor={`body-${index}`}>JSON request body</label>
          <textarea id={`body-${index}`} spellCheck="false" value={bodies[index]} onChange={event => setBodies(current => current.map((value, i) => i === index ? event.target.value : value))} /></>}
        <div className="endpoint-actions"><button disabled={busy[index]} onClick={() => callEndpoint(index, endpoint)}>{busy[index] ? "Sending…" : "Send request"}</button>
          {results[index] && <span className={typeof results[index].status === "number" && results[index].status < 400 ? "success" : "failure"}>Status {results[index].status}</span>}</div>
        {results[index] && <pre className="response">{JSON.stringify(results[index].body, null, 2)}</pre>}
      </article>)}
    </section>
    <footer>Built with FastAPI, React, Vite, and SQLite. Review API behavior and access controls before public deployment.</footer>
  </main>;
}
'''
    frontend_css = r''':root{font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:#182230;background:#f5f7fb;font-synthesis:none;text-rendering:optimizeLegibility}*{box-sizing:border-box}body{margin:0}.app-shell{max-width:1120px;margin:auto;padding:0 28px 44px}.topbar{height:72px;display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid #e4e8f0}.topbar>div{display:flex;align-items:center;gap:11px}.brand-mark{display:grid;place-items:center;width:34px;height:34px;border-radius:11px;background:#4735c6;color:#fff;font-weight:800}.brand,.hero h1,.section-heading h2{font-weight:800;letter-spacing:-.025em}.version,.section-heading>span{background:#eeecff;color:#4735c6;border-radius:999px;padding:7px 12px;font-size:12px;font-weight:700}.hero{padding:45px 0 32px}.eyebrow{font-size:11px;letter-spacing:.12em;font-weight:800;color:#6456cf;margin:0 0 10px}.hero h1,.section-heading h2{margin:0;color:#182230}.hero h1{font-size:clamp(30px,5vw,48px);letter-spacing:-.04em}.hero>p:not(.eyebrow){color:#667085;max-width:720px;line-height:1.65}.server-control{margin-top:23px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}.server-control label,.field-label{font-size:12px;font-weight:700;color:#475467}.server-control input{width:min(420px,100%);padding:10px 12px;border:1px solid #d8deea;border-radius:9px;background:#fff}.server-control a{color:#4f46c8;font-size:13px;text-decoration:none;font-weight:700}.endpoint-list{display:grid;gap:15px}.section-heading{display:flex;justify-content:space-between;align-items:end;margin:12px 0}.section-heading h2{font-size:25px}.endpoint-card{background:#fff;border:1px solid #e5e8ef;border-radius:14px;padding:20px;box-shadow:0 4px 15px #1b244009}.endpoint-head{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:19px}.method{font-size:11px;letter-spacing:.04em;font-weight:800;padding:6px 8px;border-radius:6px;background:#edf7f1;color:#16804a}.method-post{background:#eef3ff;color:#315cc8}.method-put,.method-patch{background:#fff5e7;color:#ab6500}.method-delete{background:#fff0f0;color:#c33c43}.endpoint-head code{font-size:14px;color:#293444}.summary{color:#667085;font-size:13px}.field-label{display:flex;justify-content:space-between;margin:12px 0 7px}.field-label span{font-weight:400;color:#98a2b3}.path-input,textarea{width:100%;border:1px solid #d8deea;border-radius:8px;padding:10px 12px;color:#27364a;background:#fbfcfe;font:13px ui-monospace,SFMono-Regular,Menlo,monospace}.path-input{min-height:40px}textarea{min-height:130px;resize:vertical}.endpoint-actions{display:flex;align-items:center;gap:12px;margin-top:13px}.endpoint-actions button{border:0;background:#4b3fc8;color:white;border-radius:8px;padding:10px 15px;font-weight:700;cursor:pointer}.endpoint-actions button:disabled{opacity:.55;cursor:wait}.success{color:#14804a;font-size:13px;font-weight:700}.failure{color:#b42318;font-size:13px;font-weight:700}.response{margin:14px 0 0;padding:14px;background:#111827;color:#d8e1f2;border-radius:9px;overflow:auto;max-height:280px;font-size:12px;line-height:1.55}.empty{background:white;border-radius:12px;padding:20px;color:#667085}footer{margin-top:35px;padding-top:18px;border-top:1px solid #e4e8f0;color:#7b8495;font-size:12px;line-height:1.6}@media(max-width:600px){.app-shell{padding:0 16px 30px}.endpoint-card{padding:14px}.endpoint-head{gap:8px}.summary{width:100%}.server-control input{width:100%}}
'''
    readme = f'''# {spec.name} — generated FastAPI + React application

This folder contains a runnable application generated from a Specora API specification.

## Included

- FastAPI backend with one registered route for each specified method and path.
- SQLite-backed generic record storage for POST, GET, PUT, PATCH, and DELETE operations.
- Request-body validation when a JSON Schema is supplied in the specification.
- React + Vite frontend with an interactive request editor and response viewer.
- FastAPI Swagger documentation at `http://127.0.0.1:8000/__specora/docs`.

## Requirements

- Python 3.12 or newer
- Node.js 20 or newer with npm

## Start the backend

From this project directory:

```bash
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r backend/requirements.txt
python -m uvicorn app:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

## Start the React frontend

Open a second terminal in `frontend/`:

```bash
npm install
npm run dev
```

Open the URL printed by Vite (normally `http://localhost:5173`). The frontend defaults to the local backend. To change it, set `VITE_API_BASE_URL` in `frontend/.env.local`, for example `VITE_API_BASE_URL=http://127.0.0.1:8000`.

## Data and behavior

The backend creates `backend/data.sqlite3` automatically. Collection-style GET routes list saved records; routes with `{id}` retrieve, update, or delete individual records. POST creates a record and generates an ID when one is not supplied. GET routes return stored rows or a sample derived from the response schema when no rows exist. A route with a request schema validates incoming JSON and returns HTTP 422 on invalid data.

Generated route behavior is generic because an API specification describes a contract, not domain-specific business rules. Review and adapt authorization, domain validation, relationships, and transactional behavior before production use. Configure `FRONTEND_ORIGINS` and `DATABASE_PATH` for deployment. The generated app is local source code; Specora does not execute it or publish it to the internet.

## Generated contract

See `frontend/src/spec.json`. Source API name: {spec.name}; version: {spec.version}.
'''
    return {
        "backend/app.py": backend,
        "backend/requirements.txt": "fastapi>=0.115,<1.0\nuvicorn[standard]>=0.30,<1.0\njsonschema>=4.23,<5.0\n",
        "frontend/package.json": json.dumps({
            "name": "specora-generated-frontend", "private": True, "version": "1.0.0",
            "type": "module", "scripts": {"dev": "vite", "build": "vite build", "preview": "vite preview"},
            "dependencies": {"@vitejs/plugin-react": "^4.3.4", "vite": "^6.0.0",
                             "react": "^18.3.1", "react-dom": "^18.3.1"},
            "devDependencies": {},
        }, indent=2),
        "frontend/vite.config.js": "import { defineConfig } from 'vite';\nimport react from '@vitejs/plugin-react';\nexport default defineConfig({ plugins: [react()], server: { host: '127.0.0.1' } });\n",
        "frontend/index.html": f"<!doctype html>\n<html lang=\"en\"><head><meta charset=\"UTF-8\"/><meta name=\"viewport\" content=\"width=device-width,initial-scale=1.0\"/><meta name=\"theme-color\" content=\"#f5f7fb\"/><title>{escape_html(spec.name, quote=True)}</title></head><body><div id=\"root\"></div><script type=\"module\" src=\"/src/main.jsx\"></script></body></html>\n",
        "frontend/src/main.jsx": "import React from 'react';\nimport { createRoot } from 'react-dom/client';\nimport App from './App.jsx';\ncreateRoot(document.getElementById('root')).render(<React.StrictMode><App /></React.StrictMode>);\n",
        "frontend/src/App.jsx": react_app,
        "frontend/src/styles.css": frontend_css,
        "frontend/src/spec.json": frontend_spec + "\n",
        "frontend/.env.example": "VITE_API_BASE_URL=http://127.0.0.1:8000\n",
        "README.md": readme,
        ".gitignore": ".venv/\n__pycache__/\n*.py[cod]\nbackend/data.sqlite3*\nfrontend/node_modules/\nfrontend/dist/\nfrontend/.env.local\n",
    }


def save_project(spec: EspecificacionAPI, specification_id: str | None = None) -> tuple[str, str, int]:
    """Write a complete project to an isolated folder under created_projects/."""
    files = project_files(spec)
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    slug = _project_slug(spec.name)
    destination = PROJECTS_DIR / slug
    staging = PROJECTS_DIR / f".staging-{uuid4().hex}"
    relative_path = destination.relative_to(PROJECT_ROOT).as_posix()
    try:
        for relative, content in files.items():
            target = staging / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        manifest = {
            "id": slug,
            "specification_id": specification_id or "",
            "name": spec.name,
            "status": "generated",
            "created_at": datetime.now(UTC).isoformat(),
            "deployment_url": None,
            "note": "FastAPI + React source project saved locally.",
            "project_slug": slug,
            "project_path": relative_path,
        }
        (staging / ".specora-project.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        staging.rename(destination)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return slug, relative_path, len(files) + 1


def list_saved_projects() -> list[dict]:
    """Read project cards from disk so generated apps remain discoverable without MongoDB."""
    if not PROJECTS_DIR.is_dir():
        return []
    projects = []
    for manifest_path in PROJECTS_DIR.glob("*/.specora-project.json"):
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            slug = manifest.get("project_slug")
            if not slug or manifest_path.parent.name != slug:
                continue
            projects.append(manifest)
        except (OSError, json.JSONDecodeError):
            continue
    return sorted(projects, key=lambda value: value.get("created_at", ""), reverse=True)


def get_saved_project(identifier: str) -> dict | None:
    return next((item for item in list_saved_projects()
                 if item.get("id") == identifier or item.get("project_slug") == identifier), None)


def delete_saved_project(slug: str) -> bool:
    if not re.fullmatch(r"[a-z0-9-]{1,60}", slug):
        return False
    root = PROJECTS_DIR.resolve()
    folder = (PROJECTS_DIR / slug).resolve()
    if root not in folder.parents or not folder.is_dir():
        return False
    shutil.rmtree(folder)
    return True


def zip_project(spec: EspecificacionAPI) -> bytes:
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        for name, content in project_files(spec).items():
            archive.writestr(name, content)
    return buffer.getvalue()


def fastapi_project(spec: EspecificacionAPI) -> bytes:
    """Compatibility wrapper; now returns the complete FastAPI + React project ZIP."""
    return zip_project(spec)


def zip_saved_project(slug: str) -> bytes:
    if not re.fullmatch(r"[a-z0-9-]{1,60}", slug):
        raise ValueError("Invalid generated project identifier.")
    root = PROJECTS_DIR.resolve()
    folder = (PROJECTS_DIR / slug).resolve()
    if root not in folder.parents or not folder.is_dir():
        raise FileNotFoundError("Generated project not found.")
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        for file in sorted(folder.rglob("*")):
            if file.is_file() and folder in file.resolve().parents:
                archive.write(file, file.relative_to(folder).as_posix())
    return buffer.getvalue()

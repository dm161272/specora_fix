from __future__ import annotations

import asyncio
import json
import os
from datetime import UTC, datetime

import reflex as rx
from pydantic import ValidationError

from specora.schemas import EspecificacionAPI, GenerateRequest
from specora.services.generation import generate_specification
from specora.services.code_generator import (delete_saved_project, get_saved_project,
                                             list_saved_projects, save_project)
from specora.services.repository import repository
from specora.services.validation import validate_spec


class AppState(rx.State):
    # UI language is session-scoped; English is the default.
    language: str = "en"

    def set_language(self, value: str) -> None:
        """Normalize the value emitted by the language select.

        Reflex select controls emit the selected option string. The UI displays
        localized labels, so accept both canonical locale codes and those labels.
        """
        language_values = {
            "en": "en", "english": "en",
            "es": "es", "español": "es", "espanol": "es",
            "ca": "ca", "català": "ca", "catala": "ca",
        }
        normalized = language_values.get(value.strip().casefold()) if isinstance(value, str) else None
        if normalized:
            self.language = normalized

    prompt: str = ""
    ai_provider: str = os.getenv("AI_PROVIDER", "gemini").strip().lower()
    ai_model: str = (
        os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
        if os.getenv("AI_PROVIDER", "gemini").strip().lower() == "groq"
        else os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
    )
    spec_text: str = '{\n  "name": "Mi API",\n  "description": "",\n  "version": "1.0.0",\n  "base_path": "/api",\n  "entities": [],\n  "endpoints": []\n}'
    spec_id: str = ""
    status_message: str = ""
    spec_rows: list[list[str]] = []
    api_rows: list[list[str]] = []
    created_project_api_id: str = ""

    @staticmethod
    def _model_for(provider_name: str) -> str:
        if provider_name == "groq":
            return os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
        return os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

    def set_ai_provider(self, value: str) -> None:
        if value not in {"gemini", "groq"}:
            return
        self.ai_provider = value
        self.ai_model = self._model_for(value)

    def set_prompt(self, value: str) -> None:
        self.prompt = value

    def set_spec_text(self, value: str) -> None:
        self.spec_text = value

    def set_spec_id(self, value: str) -> None:
        self.spec_id = value

    async def generate(self) -> None:
        try:
            current = EspecificacionAPI.model_validate_json(self.spec_text) if self.spec_id else None
            result = await generate_specification(GenerateRequest(prompt=self.prompt,
                                                                 especificacion_actual=current),
                                                   provider_name=self.ai_provider)
            self.spec_text = result.model_dump_json(indent=2)
            self.status_message = "Especificación generada. Revísala y guárdala cuando esté lista."
        except Exception as exc:
            self.status_message = str(exc)

    async def validate(self) -> None:
        try:
            payload = json.loads(self.spec_text)
            valid, errors, _ = validate_spec(payload)
            self.status_message = "Especificación válida." if valid else " · ".join(errors)
        except (json.JSONDecodeError, ValidationError) as exc:
            self.status_message = f"JSON inválido: {exc}"

    async def save(self) -> None:
        try:
            spec = EspecificacionAPI.model_validate_json(self.spec_text)
            valid, errors, clean = validate_spec(spec.model_dump())
            if not valid or clean is None:
                self.status_message = " · ".join(errors)
                return
            repo = repository()
            if self.spec_id:
                saved = await repo.update_spec(self.spec_id, clean.model_dump())
                if not saved:
                    self.status_message = "No se encontró la especificación para actualizar."
                    return
            else:
                saved = await repo.create_spec(clean.model_dump())
                self.spec_id = saved["id"]
            self.status_message = f"Guardada · versión {saved['current_version']} · {saved['id']}"
        except Exception as exc:
            self.status_message = f"No se pudo guardar: {exc}"

    async def load_specs(self) -> None:
        try:
            items, total = await repository().list_specs(0, 100)
            self.spec_rows = [[x["id"], x["especificacion"]["name"],
                               str(x["current_version"]), x["updated_at"][:10]] for x in items]
            self.status_message = f"{total} especificaciones guardadas"
        except Exception as exc:
            self.status_message = f"No se pudieron cargar: {exc}"

    async def load_spec(self, item_id: str) -> None:
        item = await repository().get_spec(item_id)
        if item:
            self.spec_id = item_id
            self.spec_text = json.dumps(item["especificacion"], ensure_ascii=False, indent=2)
            self.status_message = f"Cargada {item['especificacion']['name']} · v{item['current_version']}"

    async def delete_spec(self, item_id: str) -> None:
        if await repository().delete_spec(item_id):
            self.status_message = "Especificación eliminada."
            await self.load_specs()

    async def load_apis(self) -> None:
        records = await repository().list_apis()
        linked_slugs = {x.get("project_slug") for x in records if x.get("project_slug")}
        disk_records = await asyncio.to_thread(list_saved_projects)
        records.extend(x for x in disk_records if x.get("project_slug") not in linked_slugs)
        records.sort(key=lambda value: value.get("created_at", ""), reverse=True)
        self.api_rows = [[x["id"], x["name"], x["status"], x["note"],
                          x.get("project_path") or ""] for x in records]
        self.status_message = f"{len(records)} proyectos y previews guardados"

    async def pause_api(self, api_id: str) -> None:
        item = await repository().update_api_status(api_id, "paused")
        self.status_message = "API pausada." if item else "No se encontró la API."
        await self.load_apis()

    async def delete_api(self, api_id: str) -> None:
        repo = repository()
        item = await repo.get_api(api_id)
        if not item:
            item = await asyncio.to_thread(get_saved_project, api_id)
        if item and item.get("project_slug"):
            await asyncio.to_thread(delete_saved_project, item["project_slug"])
        removed = await repo.delete_api(api_id) or item is not None
        self.status_message = "Proyecto eliminado." if removed else "No se encontró el proyecto."
        await self.load_apis()

    async def create_preview(self) -> None:
        if not self.spec_id:
            self.status_message = "Guarda o carga una especificación primero."
            return
        spec = await repository().get_spec(self.spec_id)
        if not spec:
            self.status_message = "No se encontró esa especificación."
            return
        record = await repository().create_api({
            "specification_id": self.spec_id, "name": spec["especificacion"]["name"],
            "status": "preview_only", "created_at": datetime.now(UTC).isoformat(), "deployment_url": None,
            "note": "Vista previa simulada; no ejecuta código generado.",
        })
        self.status_message = f"Vista previa preparada · {record['id']} · solo simulación local"

    async def create_project(self) -> None:
        """Save the current contract and generate a runnable FastAPI + React project."""
        try:
            spec = EspecificacionAPI.model_validate_json(self.spec_text)
            valid, errors, clean = validate_spec(spec.model_dump())
            if not valid or clean is None:
                self.status_message = " · ".join(errors)
                return
            repo = repository()
            if self.spec_id:
                saved = await repo.update_spec(self.spec_id, clean.model_dump())
                if not saved:
                    saved = await repo.create_spec(clean.model_dump())
                    self.spec_id = saved["id"]
            else:
                saved = await repo.create_spec(clean.model_dump())
                self.spec_id = saved["id"]
            slug, project_path, file_count = await asyncio.to_thread(save_project, clean, self.spec_id)
            record = await repo.create_api({
                "specification_id": self.spec_id,
                "name": clean.name,
                "status": "generated",
                "created_at": datetime.now(UTC).isoformat(),
                "deployment_url": None,
                "project_slug": slug,
                "project_path": project_path,
                "note": f"Aplicación FastAPI + React lista para ejecutar · {file_count} archivos.",
            })
            self.created_project_api_id = record["id"]
            self.spec_text = clean.model_dump_json(indent=2)
            self.status_message = (f"Aplicación creada en {project_path}. "
                                  "Descarga el ZIP o abre la página de APIs para obtener instrucciones.")
            await self.load_apis()
            self.status_message = (f"Aplicación creada en {project_path} · "
                                  f"{file_count} archivos · lista para descargar.")
        except Exception as exc:
            self.status_message = f"No se pudo crear la aplicación: {exc}"

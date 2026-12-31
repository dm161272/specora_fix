from __future__ import annotations

import asyncio
import re
from io import BytesIO

from fastapi import FastAPI, HTTPException, Query, Request, Response, status
from fastapi.responses import StreamingResponse

from specora.schemas import (ApiRecord, DeploymentRequest, EspecificacionAPI,
                             GenerateRequest, SpecificationList, SpecificationRecord,
                             ValidationResponse)
from specora.services.generation import LocalBudgetExceeded, generate_specification, remaining_budget
from specora.services.code_generator import (delete_saved_project, get_saved_project,
                                             list_saved_projects, save_project,
                                             zip_project, zip_saved_project)
from specora.services.openapi_export import serialize
from specora.services.repository import now, repository
from specora.services.validation import validate_spec


api = FastAPI(title="Specora REST API", version="0.1.0", docs_url="/api/docs",
              openapi_url="/api/openapi.json")


def _record(value: dict) -> SpecificationRecord:
    return SpecificationRecord.model_validate(value)


def _sample(schema: dict) -> object:
    if "example" in schema:
        return schema["example"]
    kind = schema.get("type")
    if kind == "object":
        return {key: _sample(value) for key, value in schema.get("properties", {}).items()}
    if kind == "array":
        return [_sample(schema.get("items", {}))]
    return {"string": "ejemplo", "integer": 1, "number": 1, "boolean": True}.get(kind, None)


@api.get("/api/salud")
async def salud() -> dict[str, str]:
    return {"estado": "ok"}


@api.get("/api/limites")
async def limites() -> dict:
    return await remaining_budget()


@api.post("/api/generar", response_model=EspecificacionAPI)
async def generar(body: GenerateRequest) -> EspecificacionAPI:
    try:
        return await generate_specification(body, body.proveedor)
    except LocalBudgetExceeded as exc:
        raise HTTPException(429, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, "No se pudo completar la generación con el proveedor de IA configurado.") from exc


@api.post("/api/validar", response_model=ValidationResponse)
async def validar(body: EspecificacionAPI) -> ValidationResponse:
    valid, errors, _ = validate_spec(body.model_dump())
    return ValidationResponse(valida=valid, errores=errors)


@api.get("/api/especificaciones", response_model=SpecificationList)
async def listar_especificaciones(pagina: int = Query(1, ge=1),
                                 limite: int = Query(20, ge=1, le=100)) -> SpecificationList:
    items, total = await repository().list_specs((pagina - 1) * limite, limite)
    return SpecificationList(items=[_record(item) for item in items], pagina=pagina,
                             limite=limite, total=total)


@api.post("/api/especificaciones", response_model=SpecificationRecord,
          status_code=status.HTTP_201_CREATED)
async def guardar_especificacion(body: EspecificacionAPI) -> SpecificationRecord:
    valid, errors, clean = validate_spec(body.model_dump())
    if not valid or clean is None:
        raise HTTPException(422, {"message": "Especificación inválida", "errores": errors})
    return _record(await repository().create_spec(clean.model_dump()))


@api.get("/api/especificaciones/{spec_id}", response_model=SpecificationRecord)
async def obtener_especificacion(spec_id: str) -> SpecificationRecord:
    item = await repository().get_spec(spec_id)
    if not item:
        raise HTTPException(404, "Especificación no encontrada")
    return _record(item)


@api.put("/api/especificaciones/{spec_id}", response_model=SpecificationRecord)
async def actualizar_especificacion(spec_id: str, body: EspecificacionAPI) -> SpecificationRecord:
    valid, errors, clean = validate_spec(body.model_dump())
    if not valid or clean is None:
        raise HTTPException(422, {"message": "Especificación inválida", "errores": errors})
    item = await repository().update_spec(spec_id, clean.model_dump())
    if not item:
        raise HTTPException(404, "Especificación no encontrada")
    return _record(item)


@api.delete("/api/especificaciones/{spec_id}", status_code=status.HTTP_204_NO_CONTENT)
async def eliminar_especificacion(spec_id: str) -> Response:
    if not await repository().delete_spec(spec_id):
        raise HTTPException(404, "Especificación no encontrada")
    return Response(status_code=204)


@api.get("/api/especificaciones/{spec_id}/versiones")
async def listar_versiones(spec_id: str) -> list[dict]:
    return await repository().list_versions(spec_id)


@api.get("/api/especificaciones/{spec_id}/versiones/{version}")
async def obtener_version(spec_id: str, version: int) -> dict:
    item = await repository().get_version(spec_id, version)
    if not item:
        raise HTTPException(404, "Versión no encontrada")
    return item


@api.post("/api/especificaciones/{spec_id}/restaurar/{version}", response_model=SpecificationRecord)
async def restaurar_version(spec_id: str, version: int) -> SpecificationRecord:
    previous = await repository().get_version(spec_id, version)
    if not previous or not await repository().get_spec(spec_id):
        raise HTTPException(404, "Versión o especificación no encontrada")
    # Restore creates a new current version; the old snapshots remain immutable.
    restored = await repository().update_spec(spec_id, previous["especificacion"])
    if not restored:
        raise HTTPException(404, "Especificación no encontrada")
    return _record(restored)


@api.get("/api/especificaciones/{spec_id}/exportar")
async def exportar_especificacion(spec_id: str, formato: str = Query("json", pattern="^(json|yaml)$")) -> Response:
    item = await repository().get_spec(spec_id)
    if not item:
        raise HTTPException(404, "Especificación no encontrada")
    spec = EspecificacionAPI.model_validate(item["especificacion"])
    body, media_type = serialize(spec, formato)
    return Response(body, media_type=media_type,
                    headers={"Content-Disposition": f'attachment; filename="{spec.name}.openapi.{formato}"'})


@api.get("/api/especificaciones/{spec_id}/codigo")
async def descargar_codigo(spec_id: str) -> StreamingResponse:
    item = await repository().get_spec(spec_id)
    if not item:
        raise HTTPException(404, "Especificación no encontrada")
    spec = EspecificacionAPI.model_validate(item["especificacion"])
    filename = re.sub(r"[^A-Za-z0-9._-]+", "_", spec.name).strip("._") or "api-project"
    try:
        archive = await asyncio.to_thread(zip_project, spec)
    except ValueError as exc:
        raise HTTPException(422, f"No se pudo generar el proyecto: {exc}") from exc
    return StreamingResponse(BytesIO(archive), media_type="application/zip",
                             headers={"Content-Disposition": f'attachment; filename="{filename}-fastapi-react.zip"'})


@api.post("/api/especificaciones/{spec_id}/proyecto", response_model=ApiRecord,
          status_code=status.HTTP_201_CREATED)
async def crear_proyecto(spec_id: str) -> ApiRecord:
    item = await repository().get_spec(spec_id)
    if not item:
        raise HTTPException(404, "Especificación no encontrada")
    spec = EspecificacionAPI.model_validate(item["especificacion"])
    try:
        slug, project_path, file_count = await asyncio.to_thread(save_project, spec, spec_id)
    except (ValueError, OSError) as exc:
        raise HTTPException(422, f"No se pudo generar el proyecto: {exc}") from exc
    record = await repository().create_api({
        "specification_id": spec_id,
        "name": spec.name,
        "status": "generated",
        "created_at": now(),
        "deployment_url": None,
        "project_slug": slug,
        "project_path": project_path,
        "note": f"FastAPI + React listo para ejecutar; {file_count} archivos guardados en {project_path}.",
    })
    return ApiRecord.model_validate(record)


@api.post("/api/especificaciones/{spec_id}/desplegar", response_model=ApiRecord,
          status_code=status.HTTP_202_ACCEPTED)
async def desplegar(spec_id: str, body: DeploymentRequest) -> ApiRecord:
    item = await repository().get_spec(spec_id)
    if not item:
        raise HTTPException(404, "Especificación no encontrada")
    if body.target == "public":
        raise HTTPException(501, "Despliegue público no configurado. Se requiere un proveedor de ejecución aislado.")
    spec = EspecificacionAPI.model_validate(item["especificacion"])
    return ApiRecord.model_validate(await repository().create_api({
        "specification_id": spec_id, "name": spec.name, "status": "preview_only",
        "created_at": now(), "deployment_url": None,
        "note": "Vista previa simulada local; no ejecuta código generado ni es accesible públicamente.",
    }))


@api.get("/api/apis", response_model=list[ApiRecord])
async def listar_apis() -> list[ApiRecord]:
    records = await repository().list_apis()
    linked_slugs = {item.get("project_slug") for item in records if item.get("project_slug")}
    disk_records = await asyncio.to_thread(list_saved_projects)
    combined = records + [item for item in disk_records
                          if item.get("project_slug") not in linked_slugs]
    return [ApiRecord.model_validate(item) for item in combined]


@api.get("/api/apis/{api_id}", response_model=ApiRecord)
async def obtener_api(api_id: str) -> ApiRecord:
    item = await repository().get_api(api_id)
    if not item:
        item = await asyncio.to_thread(get_saved_project, api_id)
    if not item:
        raise HTTPException(404, "API generada no encontrada")
    return ApiRecord.model_validate(item)


@api.get("/api/apis/{api_id}/proyecto.zip")
async def descargar_proyecto(api_id: str) -> StreamingResponse:
    item = await repository().get_api(api_id)
    if not item:
        item = await asyncio.to_thread(get_saved_project, api_id)
    if not item:
        raise HTTPException(404, "Proyecto no encontrado")
    slug = item.get("project_slug")
    if not slug:
        raise HTTPException(404, "Este registro no contiene un proyecto generado")
    try:
        archive = await asyncio.to_thread(zip_saved_project, slug)
    except FileNotFoundError as exc:
        raise HTTPException(404, "Los archivos de este proyecto ya no están disponibles") from exc
    except ValueError as exc:
        raise HTTPException(400, "Identificador de proyecto no válido") from exc
    filename = re.sub(r"[^A-Za-z0-9._-]+", "_", item.get("name", "api-project")).strip("._")
    return StreamingResponse(BytesIO(archive), media_type="application/zip",
                             headers={"Content-Disposition": f'attachment; filename="{filename}-fastapi-react.zip"'})


@api.post("/api/apis/{api_id}/pausar", response_model=ApiRecord)
async def pausar_api(api_id: str) -> ApiRecord:
    item = await repository().update_api_status(api_id, "paused")
    if not item:
        raise HTTPException(404, "API generada no encontrada")
    return ApiRecord.model_validate(item)


@api.delete("/api/apis/{api_id}", status_code=status.HTTP_204_NO_CONTENT)
async def eliminar_api(api_id: str) -> Response:
    repo = repository()
    item = await repo.get_api(api_id)
    if not item:
        item = await asyncio.to_thread(get_saved_project, api_id)
    if not item:
        raise HTTPException(404, "API generada no encontrada")
    slug = item.get("project_slug")
    if slug:
        await asyncio.to_thread(delete_saved_project, slug)
    await repo.delete_api(api_id)
    return Response(status_code=204)


def _field_sample(field_type: str) -> object:
    kind = field_type.lower()
    return {"string": "ejemplo", "str": "ejemplo", "integer": 1, "int": 1,
            "number": 1, "float": 1, "boolean": True, "bool": True,
            "date": "2026-01-01", "datetime": "2026-01-01T12:00:00Z"}.get(kind, None)


async def previsualizar_recurso(api_id: str, recurso: str, request: Request) -> dict:
    record = await repository().get_api(api_id)
    if not record:
        raise HTTPException(404, "API generada no encontrada")
    if record["status"] == "paused":
        raise HTTPException(409, "La API está pausada")
    spec_record = await repository().get_spec(record["specification_id"])
    if not spec_record:
        raise HTTPException(410, "La especificación asociada ya no existe")
    spec = EspecificacionAPI.model_validate(spec_record["especificacion"])
    entity = next((value for value in spec.entities
                   if value.name.lower() in {recurso.lower(), recurso.lower().rstrip("s")}), None)
    if not entity:
        raise HTTPException(404, f"Recurso '{recurso}' no definido en la especificación")
    sample = {key: _field_sample(kind) for key, kind in entity.fields.items()}
    payload = await request.json() if request.headers.get("content-type", "").startswith("application/json") else {}
    return {"recurso": entity.name, "metodo": request.method, "simulacion": True,
            "datos": [sample] if request.method == "GET" else [],
            "resultado": payload if request.method in {"POST", "PUT", "PATCH"} else
                        {"eliminado": True} if request.method == "DELETE" else None,
            "nota": "Datos de ejemplo; no se ejecuta la API generada ni se persisten cambios."}


for _method in ("GET", "POST", "PUT", "PATCH", "DELETE"):
    api.add_api_route(
        "/api/apis/{api_id}/datos/{recurso}", previsualizar_recurso,
        methods=[_method], name=f"previsualizar_recurso_{_method.lower()}",
        operation_id=f"previsualizar_recurso_{_method.lower()}",
    )


@api.post("/api/apis/{api_id}/preview")
async def previsualizar_api(api_id: str, body: dict | None = None) -> dict:
    record = await repository().get_api(api_id)
    if not record:
        raise HTTPException(404, "API generada no encontrada")
    if record["status"] == "paused":
        raise HTTPException(409, "La API está pausada")
    spec_record = await repository().get_spec(record["specification_id"])
    if not spec_record:
        raise HTTPException(410, "La especificación asociada ya no existe")
    spec = EspecificacionAPI.model_validate(spec_record["especificacion"])
    return {"api_id": api_id, "simulacion": True, "respuesta": {
        "estado": "preview_only", "endpoints": [{"method": e.method, "path": spec.base_path.rstrip("/") + e.path,
          "summary": e.summary, "example": _sample(e.response_schema)} for e in spec.endpoints]},
        "entrada": body or {}, "nota": record["note"]}

from __future__ import annotations

import json

import yaml

from specora.schemas import EspecificacionAPI


def openapi_document(spec: EspecificacionAPI) -> dict:
    paths: dict = {}
    for endpoint in spec.endpoints:
        path = spec.base_path.rstrip("/") + endpoint.path
        operation = {"summary": endpoint.summary, "responses": {
            "200": {"description": "Successful response", "content": {
                "application/json": {"schema": endpoint.response_schema}}}}}
        if endpoint.request_schema:
            operation["requestBody"] = {"required": True, "content": {
                "application/json": {"schema": endpoint.request_schema}}}
        paths.setdefault(path, {})[endpoint.method.lower()] = operation
    return {"openapi": "3.1.0", "info": {"title": spec.name, "description": spec.description,
             "version": spec.version}, "paths": paths}


def serialize(spec: EspecificacionAPI, fmt: str) -> tuple[str, str]:
    doc = openapi_document(spec)
    if fmt == "yaml":
        return yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), "application/yaml"
    return json.dumps(doc, indent=2, ensure_ascii=False), "application/json"

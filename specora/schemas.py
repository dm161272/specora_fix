from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Endpoint(BaseModel):
    model_config = ConfigDict(extra="forbid")
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"]
    path: str = Field(pattern=r"^/")
    summary: str = Field(min_length=3, max_length=200)
    request_schema: dict[str, Any] | None = None
    response_schema: dict[str, Any] = Field(default_factory=lambda: {"type": "object"})


class Entity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=80)
    fields: dict[str, str] = Field(default_factory=dict)

    @field_validator("name")
    @classmethod
    def valid_identifier(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", value):
            raise ValueError("Use an identifier beginning with a letter.")
        return value


class EspecificacionAPI(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=2000)
    version: str = Field(default="1.0.0", pattern=r"^\d+\.\d+\.\d+$")
    base_path: str = Field(default="/api", pattern=r"^/[A-Za-z0-9/_{}-]*$")
    entities: list[Entity] = Field(default_factory=list, max_length=100)
    endpoints: list[Endpoint] = Field(default_factory=list, max_length=300)


class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=4, max_length=10000)
    especificacion_actual: EspecificacionAPI | None = None
    proveedor: Literal["gemini", "groq"] | None = None


class ValidationResponse(BaseModel):
    valida: bool
    errores: list[str]


class SpecificationRecord(BaseModel):
    id: str
    especificacion: EspecificacionAPI
    created_at: str
    updated_at: str
    current_version: int = 1


class SpecificationList(BaseModel):
    items: list[SpecificationRecord]
    pagina: int
    limite: int
    total: int


class VersionRecord(BaseModel):
    version: int
    created_at: str
    especificacion: EspecificacionAPI


class DeploymentRequest(BaseModel):
    target: Literal["preview", "public"] = "preview"


class ApiRecord(BaseModel):
    id: str
    specification_id: str
    name: str
    status: Literal["preview_only", "generated", "deploying", "deployed", "paused", "failed"]
    created_at: str
    deployment_url: str | None = None
    note: str
    project_path: str | None = None
    project_slug: str | None = None

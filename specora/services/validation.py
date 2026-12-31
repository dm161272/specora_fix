from __future__ import annotations

from collections import Counter

from pydantic import ValidationError

from specora.schemas import EspecificacionAPI


def validate_spec(payload: dict) -> tuple[bool, list[str], EspecificacionAPI | None]:
    try:
        spec = EspecificacionAPI.model_validate(payload)
    except ValidationError as exc:
        errors = [f"{'.'.join(str(part) for part in e['loc'])}: {e['msg']}" for e in exc.errors()]
        return False, errors, None
    paths = [(endpoint.method, endpoint.path) for endpoint in spec.endpoints]
    duplicates = [f"{method} {path}" for (method, path), n in Counter(paths).items() if n > 1]
    errors = [f"Ruta duplicada: {path}" for path in duplicates]
    return not errors, errors, spec if not errors else None

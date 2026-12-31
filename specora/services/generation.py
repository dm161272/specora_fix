from __future__ import annotations

import os
from collections import defaultdict
from datetime import UTC, date, datetime

from specora.schemas import EspecificacionAPI, GenerateRequest
from specora.services.provider_factory import build_provider, provider
from specora.services.validation import validate_spec

_usage: dict[tuple[str, date], int] = defaultdict(int)


class LocalBudgetExceeded(Exception):
    pass


async def remaining_budget() -> dict:
    budget = int(os.getenv("AI_DAILY_REQUEST_BUDGET",
                           os.getenv("GEMINI_DAILY_REQUEST_BUDGET", "15")))
    used = _usage[("installation", datetime.now(UTC).date())]
    return {"presupuesto_local_diario": budget, "usos_locales_hoy": used,
            "restantes_estimados": max(0, budget - used), "alcance": "instalacion",
            "proveedor": os.getenv("AI_PROVIDER", "gemini").lower(),
            "nota": "Estimación local de Specora; consulta los límites actuales en la consola del proveedor."}


async def generate_specification(
    request: GenerateRequest, provider_name: str | None = None
) -> EspecificacionAPI:
    today = datetime.now(UTC).date()
    budget = int(os.getenv("AI_DAILY_REQUEST_BUDGET",
                           os.getenv("GEMINI_DAILY_REQUEST_BUDGET", "15")))
    if _usage[("installation", today)] >= budget:
        raise LocalBudgetExceeded("Presupuesto local diario agotado.")
    _usage[("installation", today)] += 1
    selected_provider = build_provider(provider_name) if provider_name else provider
    result = await selected_provider.generate(request)
    valid, errors, clean = validate_spec(result.model_dump())
    if not valid or clean is None:
        raise RuntimeError(f"La respuesta del modelo no pasó validación: {' · '.join(errors)}")
    return clean

"""Translations shared by the ttkbootstrap desktop interface.

The desktop UI keeps the original source text on each widget and reapplies the
selected locale, so switching languages repeatedly never translates a translated
string. Unknown/dynamic text is intentionally left unchanged.
"""
from __future__ import annotations

LANGUAGES = {"en": "English", "es": "Español", "ca": "Català"}

# Source strings are the Spanish labels currently used by the desktop UI.
_TRANSLATIONS = {
    "en": {
        "Inicio": "Home", "Generador": "Studio", "Creador IA": "AI Builder",
        "Especificaciones": "Specifications", "APIs": "APIs", "Listo.": "Ready.",
        "Cambiar servidor…": "Change server…", "Documentación REST (navegador)": "REST documentation (browser)",
        "Salir": "Exit", "Archivo": "File", "API DESIGN WORKSPACE": "API DESIGN WORKSPACE",
        "Diseña APIs claras.\nLlévalas a producción.": "Design clear APIs.\nTake them to production.",
        "Genera, valida y versiona contratos OpenAPI desde una sola mesa de trabajo.": "Generate, validate and version OpenAPI contracts from one workspace.",
        "Crear especificación": "Create specification", "Ver biblioteca": "View library",
        "Workspace": "Workspace", "Cliente de escritorio · REST independiente · MongoDB opcional": "Desktop client · Independent REST API · Optional MongoDB",
        "Proveedor de IA": "AI provider", "Proveedor IA": "AI provider",
        "El proveedor seleccionado en la barra superior se usa para esta generación.": "The provider selected in the top bar is used for this generation.",
        "El proveedor seleccionado en la barra superior se aplica a todo el creador.": "The provider selected in the top bar applies to the entire builder.",
        "La clave correspondiente se lee del archivo .env del servidor.": "The matching key is read from the server .env file.",
        "La clave del proveedor seleccionado se configura en el servidor (.env); nunca en esta app.": "Configure the selected provider key on the server (.env), never in this app.",
        "Generar": "Generate", "Nueva": "New", "Importar una especificación JSON existente": "Import an existing JSON specification",
        "Seleccionar archivo .json (máx. 1 MB)…": "Select .json file (max. 1 MB)…", "Cargar": "Load",
        "Abrir biblioteca": "Open library", "Vista de la API": "API preview",
        "Validar": "Validate", "Guardar versión": "Save version", "Preparar preview": "Prepare preview",
        "Exportar ▾": "Export ▾", "La vista previa es una simulación de contrato; no ejecuta el código de la API.": "The preview simulates the contract; it does not execute API code.",
        "Creador de API": "API builder", "De una idea a una API clara.": "From an idea to a clear API.",
        "Proveedor": "Provider", "Cada pregunta y la generación final usan una llamada al proveedor.": "Each question and final generation use one provider request.",
        "Ya sé lo que quiero": "I know what I want", "Describe la API en una sola instrucción y genera el contrato.": "Describe the API in one prompt and generate the contract.",
        "Crear API desde el prompt": "Create API from prompt", "Vamos definiéndola juntos": "Let's define it together",
        "Cuéntale tu idea inicial. La IA responde dudas y hace una pregunta concreta cada vez.": "Describe your initial idea. AI clarifies requirements one question at a time.",
        "Empezar diálogo": "Start dialogue", "Diálogo de requisitos": "Requirements dialogue", "Empezar de nuevo": "Start over",
        "Puedes terminar en cualquier momento; los detalles no definidos se completarán con valores coherentes.": "You can finish at any time; unspecified details will be completed with consistent defaults.",
        "Enviar respuesta": "Send answer", "Terminar diálogo y crear API": "Finish dialogue and create API",
        "Reintentar pregunta": "Retry question", "API creada · todavía no guardada": "API created · not saved yet",
        "Abrir en el generador para revisar y guardar": "Open in Studio to review and save", "Diseñar otra API": "Design another API",
        "Tus especificaciones": "Your specifications", "El historial conserva cada versión guardada.": "History keeps every saved version.",
        "Filtrar por nombre o ID": "Filter by name or ID", "Actualizar": "Refresh", "Nombre": "Name",
        "Versión": "Version", "Actualizada": "Updated", "Editar": "Edit", "Historial": "History", "Borrar": "Delete",
        "Historial de versiones": "Version history", "Restaurar como nueva versión": "Restore as new version",
        "Revisa tus APIs antes de publicarlas.": "Review your APIs before publishing.", "Visualizar API": "View API",
        "Eliminar": "Delete", "Vista de contrato": "Contract preview", "Selecciona una API y pulsa «Visualizar API».": "Select an API and click “View API”.",
        "Método": "Method", "Ruta": "Path", "Resumen": "Summary", "Fecha": "Date", "Nota": "Note",
    },
    "ca": {
        "Inicio": "Inici", "Generador": "Generador", "Creador IA": "Creador IA",
        "Especificaciones": "Especificacions", "APIs": "APIs", "Listo.": "A punt.",
        "Cambiar servidor…": "Canviar servidor…", "Documentación REST (navegador)": "Documentació REST (navegador)",
        "Salir": "Sortir", "Archivo": "Fitxer", "API DESIGN WORKSPACE": "ESPAI DE DISSENY D’API",
        "Diseña APIs claras.\nLlévalas a producción.": "Dissenya APIs clares.\nPorta-les a producció.",
        "Genera, valida y versiona contratos OpenAPI desde una sola mesa de trabajo.": "Genera, valida i versiona contractes OpenAPI des d’un únic espai de treball.",
        "Crear especificación": "Crear especificació", "Ver biblioteca": "Veure biblioteca",
        "Workspace": "Espai de treball", "Cliente de escritorio · REST independiente · MongoDB opcional": "Client d’escriptori · REST independent · MongoDB opcional",
        "Proveedor de IA": "Proveïdor d’IA", "Proveedor IA": "Proveïdor d’IA",
        "El proveedor seleccionado en la barra superior se usa para esta generación.": "El proveïdor seleccionat a la barra superior s’utilitza per a aquesta generació.",
        "El proveedor seleccionado en la barra superior se aplica a todo el creador.": "El proveïdor seleccionat a la barra superior s’aplica a tot el creador.",
        "La clave correspondiente se lee del archivo .env del servidor.": "La clau corresponent es llegeix del fitxer .env del servidor.",
        "La clave del proveedor seleccionado se configura en el servidor (.env); nunca en esta app.": "La clau del proveïdor seleccionat es configura al servidor (.env), mai en aquesta aplicació.",
        "Generar": "Generar", "Nueva": "Nova", "Importar una especificación JSON existente": "Importar una especificació JSON existent",
        "Seleccionar archivo .json (máx. 1 MB)…": "Seleccionar fitxer .json (màx. 1 MB)…", "Cargar": "Carregar",
        "Abrir biblioteca": "Obrir biblioteca", "Vista de la API": "Vista prèvia de l’API",
        "Validar": "Validar", "Guardar versión": "Desar versió", "Preparar preview": "Preparar vista prèvia",
        "Exportar ▾": "Exportar ▾", "La vista previa es una simulación de contrato; no ejecuta el código de la API.": "La vista prèvia simula el contracte; no executa el codi de l’API.",
        "Creador de API": "Creador d’API", "De una idea a una API clara.": "D’una idea a una API clara.",
        "Proveedor": "Proveïdor", "Cada pregunta y la generación final usan una llamada al proveedor.": "Cada pregunta i la generació final fan una crida al proveïdor.",
        "Ya sé lo que quiero": "Ja sé què vull", "Describe la API en una sola instrucción y genera el contrato.": "Descriu l’API en una sola instrucció i genera el contracte.",
        "Crear API desde el prompt": "Crear API des del prompt", "Vamos definiéndola juntos": "La definim plegats",
        "Cuéntale tu idea inicial. La IA responde dudas y hace una pregunta concreta cada vez.": "Explica la idea inicial. La IA resol dubtes i fa una pregunta concreta cada vegada.",
        "Empezar diálogo": "Començar diàleg", "Diálogo de requisitos": "Diàleg de requisits", "Empezar de nuevo": "Tornar a començar",
        "Puedes terminar en cualquier momento; los detalles no definidos se completarán con valores coherentes.": "Pots acabar en qualsevol moment; els detalls no definits es completaran amb valors coherents.",
        "Enviar respuesta": "Enviar resposta", "Terminar diálogo y crear API": "Acabar el diàleg i crear l’API",
        "Reintentar pregunta": "Tornar a provar la pregunta", "API creada · todavía no guardada": "API creada · encara no desada",
        "Abrir en el generador para revisar y guardar": "Obrir al generador per revisar i desar", "Diseñar otra API": "Dissenyar una altra API",
        "Tus especificaciones": "Les teves especificacions", "El historial conserva cada versión guardada.": "L’historial conserva cada versió desada.",
        "Filtrar por nombre o ID": "Filtrar per nom o ID", "Actualizar": "Actualitzar", "Nombre": "Nom",
        "Versión": "Versió", "Actualizada": "Actualitzada", "Editar": "Editar", "Historial": "Historial", "Borrar": "Esborrar",
        "Historial de versiones": "Historial de versions", "Restaurar como nueva versión": "Restaurar com a versió nova",
        "Revisa tus APIs antes de publicarlas.": "Revisa les APIs abans de publicar-les.", "Visualizar API": "Visualitzar API",
        "Eliminar": "Eliminar", "Vista de contrato": "Vista del contracte", "Selecciona una API y pulsa «Visualizar API».": "Selecciona una API i prem «Visualitzar API».",
        "Método": "Mètode", "Ruta": "Ruta", "Resumen": "Resum", "Fecha": "Data", "Nota": "Nota",
    },
}


def translate(text: str, language: str) -> str:
    if language == "es":
        return text
    return _TRANSLATIONS.get(language, {}).get(text, text)

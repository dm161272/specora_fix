import reflex as rx

from specora.state import AppState
from specora.ui import card, eyebrow, primary_button, shell


def studio() -> rx.Component:
    return shell(
        rx.vstack(eyebrow("Studio / Generador"), rx.heading("Una idea, un contrato listo para revisar.", size="7"),
                 rx.text("Gemini o Groq proponen. El validador comprueba. Tú decides qué guardar.", class_name="subtitle"),
                 class_name="page-heading"),
            rx.box(
            card(eyebrow("01 · Describe"), rx.text("Proveedor de IA"),
                 rx.select(["gemini", "groq"], value=AppState.ai_provider,
                           on_change=AppState.set_ai_provider, class_name="provider-select"),
                 rx.text("Modelo: ", AppState.ai_model, class_name="provider-model"),
                 rx.text("La selección aplica a tu sesión. Configura la clave correspondiente en .env; las llamadas REST usan AI_PROVIDER.",
                         class_name="provider-help"),
                 rx.text_area(placeholder="Ej. Crea una API de reservas con usuarios, disponibilidad y pagos...",
                 value=AppState.prompt, on_change=AppState.set_prompt, class_name="prompt-area"),
                 rx.button(rx.cond(AppState.ai_provider == "groq", "Generar con Groq", "Generar con Gemini"),
                           on_click=AppState.generate, class_name="button-primary"), class_name="studio-card"),
            card(eyebrow("02 · Revisa el JSON"), rx.hstack(rx.input(placeholder="ID de especificación para editar (opcional)",
                 value=AppState.spec_id, on_change=AppState.set_spec_id, class_name="id-input"),
                 rx.link("Abrir biblioteca", href="/especificaciones", class_name="text-link")),
                 rx.text_area(value=AppState.spec_text, on_change=AppState.set_spec_text,
                              class_name="json-editor"),
                 rx.hstack(rx.button("Validar", on_click=AppState.validate, class_name="button-secondary"),
                           primary_button("Guardar versión", AppState.save),
                           rx.button("Preparar preview", on_click=AppState.create_preview,
                                     class_name="button-secondary"), class_name="button-row"),
                 rx.button("Crear aplicación completa · FastAPI + React",
                           on_click=AppState.create_project, class_name="button-primary"),
                 rx.cond(AppState.created_project_api_id != "",
                         rx.link("Descargar último proyecto generado",
                                 href="/api/apis/" + AppState.created_project_api_id + "/proyecto.zip",
                                 class_name="text-link", is_external=True),
                         rx.text("")),
                 rx.hstack(rx.link("Descargar aplicación FastAPI + React ZIP", href="/api/especificaciones/" + AppState.spec_id + "/codigo",
                                   class_name="text-link", is_external=True),
                           rx.link("OpenAPI JSON", href="/api/especificaciones/" + AppState.spec_id + "/exportar?formato=json",
                                   class_name="text-link", is_external=True),
                           rx.link("OpenAPI YAML", href="/api/especificaciones/" + AppState.spec_id + "/exportar?formato=yaml",
                                   class_name="text-link", is_external=True), class_name="button-row"),
                 rx.text(AppState.status_message, class_name="status-message"), class_name="studio-card editor-card"),
            class_name="studio-grid"),
        rx.text("Crear aplicación genera código fuente ejecutable en created_projects/. Specora no ejecuta ni publica ese código automáticamente.", class_name="footer-note"),
    )

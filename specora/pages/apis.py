import reflex as rx

from specora.state import AppState
from specora.ui import card, eyebrow, shell


def api_row(row: rx.Var) -> rx.Component:
    return rx.hstack(
        rx.vstack(rx.text(row[1], class_name="row-title"), rx.text(row[0], class_name="row-id"),
                  rx.cond(row[4] != "", rx.text("Carpeta: ", row[4], class_name="row-id"), rx.text("")),
                  spacing="1"),
        rx.spacer(), rx.text(row[2], class_name="version-pill"),
        rx.text(row[3], class_name="muted-cell"),
        rx.cond(row[4] != "",
                rx.link("Descargar aplicación", href="/api/apis/" + row[0] + "/proyecto.zip",
                        class_name="table-button", is_external=True),
                rx.text("")),
        rx.button("Eliminar", on_click=AppState.delete_api(row[0]),
                  class_name="table-button danger"), class_name="spec-row")


def apis() -> rx.Component:
    return shell(rx.vstack(eyebrow("Proyectos / APIs"), rx.heading("Tus aplicaciones generadas.", size="7"),
                 rx.text("Genera una aplicación ejecutable a partir de una especificación guardada.",
                                   class_name="subtitle"), class_name="page-heading"),
                 rx.box(card(eyebrow("Vista previa"), rx.text("La simulación muestra rutas y respuestas de ejemplo. No lanza procesos, no ejecuta código generado y no crea una URL pública."),
                              rx.link("Ir al Studio", href="/studio", class_name="button-secondary"), class_name="api-info"),
                         card(eyebrow("Aplicación completa"), rx.text("Crea un backend FastAPI con persistencia SQLite, un frontend React con cliente interactivo, documentación Swagger y pasos para ejecutarlos localmente. Cada generación se guarda en su propia carpeta dentro de created_projects/ y también se puede descargar como ZIP."),
                              rx.link("Crear desde el Studio", href="/studio", class_name="button-secondary"), class_name="api-info"),
                         card(eyebrow("Deploy público"), rx.text("Specora guarda el código fuente, pero no inicia ni publica los proyectos. Para hacerlos públicos se necesita infraestructura aislada, build reproducible, gestión de secretos, monitorización y límites de recursos."),
                              rx.text("Estado: infraestructura externa pendiente", class_name="version-pill"), class_name="api-info"),
                         class_name="feature-grid"),
                 card(rx.hstack(rx.text("APIs preparadas", class_name="card-title"), rx.spacer(),
                                rx.button("Actualizar", on_click=AppState.load_apis, class_name="button-secondary")),
                      rx.text(AppState.status_message, class_name="status-message"),
                      rx.foreach(AppState.api_rows, api_row), class_name="library-card"))

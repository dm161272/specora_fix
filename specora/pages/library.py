import reflex as rx

from specora.state import AppState
from specora.ui import card, eyebrow, shell


def spec_row(row: rx.Var) -> rx.Component:
    return rx.hstack(rx.vstack(rx.text(row[1], class_name="row-title"),
                               rx.text(row[0], class_name="row-id"), spacing="1"), rx.spacer(),
                     rx.text("v" + row[2], class_name="version-pill"), rx.text(row[3]),
                     rx.button("Editar", on_click=AppState.load_spec(row[0]), class_name="table-button"),
                     rx.button("Borrar", on_click=AppState.delete_spec(row[0]), class_name="table-button danger"),
                     class_name="spec-row")


def library() -> rx.Component:
    return shell(rx.vstack(eyebrow("Biblioteca"), rx.heading("Tus especificaciones", size="7"),
                           rx.text("El historial conserva cada versión guardada.", class_name="subtitle"),
                           class_name="page-heading"),
                 card(rx.hstack(rx.text("Contratos guardados", class_name="card-title"), rx.spacer(),
                                rx.button("Actualizar", on_click=AppState.load_specs, class_name="button-secondary")),
                      rx.text(AppState.status_message, class_name="status-message"),
                      rx.foreach(AppState.spec_rows, spec_row), class_name="library-card"))

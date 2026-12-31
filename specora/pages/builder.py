from __future__ import annotations

import reflex as rx

from specora.state import AppState
from specora.ui import brand, card, eyebrow


def conversation_message(row: rx.Var) -> rx.Component:
    return rx.box(
        rx.text(rx.cond(row[0] == "assistant", "Asistente de API", "Tú"),
                class_name="chat-speaker"),
        rx.text(row[1], class_name="chat-message-copy"),
        class_name=rx.cond(row[0] == "assistant", "chat-message chat-agent", "chat-message chat-user"),
    )


def provider_picker() -> rx.Component:
    return card(
        rx.text("Proveedor de IA", class_name="card-title"),
        rx.select(["gemini", "groq"], value=AppState.ai_provider,
                  on_change=AppState.set_ai_provider, class_name="provider-select"),
        rx.text("Modelo: ", AppState.ai_model, class_name="provider-model"),
        rx.cond(
            AppState.provider_ready,
            rx.text("Cada pregunta y la generación final usan una llamada al proveedor.",
                    class_name="muted-cell"),
            rx.text("Configura la clave de este proveedor en .env para poder conversar y generar.",
                    class_name="warning-note", role="alert"),
        ),
        class_name="builder-provider",
    )


def start_screen() -> rx.Component:
    return rx.vstack(
        provider_picker(),
        rx.box(
            card(
                eyebrow("Opción 1 · Directo"),
                rx.heading("Ya sé lo que quiero", size="5"),
                rx.text("Escribe una descripción completa y deja que la IA prepare la API de una vez.",
                        class_name="muted-cell"),
                rx.text_area(
                    placeholder="Ej. API para gestionar reservas de salas: usuarios, disponibilidad por fechas, creación y cancelación de reservas, y permisos de administrador.",
                    value=AppState.builder_full_prompt,
                    on_change=AppState.set_builder_full_prompt,
                    rows="7", aria_label="Descripción completa de la API",
                    class_name="builder-prompt",
                ),
                rx.button("Crear API desde el prompt", on_click=AppState.create_from_builder_prompt,
                          loading=AppState.builder_busy,
                          disabled=AppState.builder_busy | ~AppState.provider_ready,
                          class_name="button-primary"),
                class_name="builder-option",
            ),
            card(
                eyebrow("Opción 2 · Conversación"),
                rx.heading("Vamos definiéndola juntos", size="5"),
                rx.text("Cuéntale la idea inicial. La IA hará una pregunta concreta cada vez; puedes terminar cuando tengas suficiente.",
                        class_name="muted-cell"),
                rx.text_area(
                    placeholder="¿Qué problema resolverá la API y quién la usará?",
                    value=AppState.builder_chat_prompt,
                    on_change=AppState.set_builder_chat_prompt,
                    rows="7", aria_label="Idea inicial para el diálogo",
                    class_name="builder-prompt",
                ),
                rx.button("Empezar diálogo", on_click=AppState.start_builder_dialog,
                          loading=AppState.builder_busy,
                          disabled=AppState.builder_busy | ~AppState.provider_ready,
                          class_name="button-primary"),
                class_name="builder-option",
            ),
            class_name="builder-options",
        ),
        rx.text(AppState.builder_status, class_name="status-message", role="status", aria_live="polite"),
        spacing="4",
    )


def dialog_screen() -> rx.Component:
    return card(
        rx.hstack(
            rx.vstack(eyebrow("Diseño paso a paso"),
                      rx.heading("Construyamos la API juntos", size="5"), spacing="1"),
            rx.spacer(),
            rx.button("Empezar de nuevo", on_click=AppState.reset_builder,
                      disabled=AppState.builder_busy, class_name="button-secondary"),
            class_name="builder-chat-header",
        ),
        rx.box(rx.foreach(AppState.builder_messages, conversation_message),
               class_name="builder-transcript", role="log", aria_label="Diálogo con el asistente"),
        rx.cond(
            AppState.builder_busy,
            rx.text(AppState.builder_status, class_name="builder-thinking", role="status"),
            rx.fragment(),
        ),
        rx.text(AppState.builder_status, class_name="status-message", role="status", aria_live="polite"),
        rx.cond(
            AppState.builder_can_retry & ~AppState.builder_busy,
            rx.button("Reintentar pregunta", on_click=AppState.retry_builder_question,
                      class_name="button-secondary"),
            rx.fragment(),
        ),
        rx.text_area(value=AppState.builder_answer,
                     on_change=AppState.set_builder_answer,
                     placeholder="Escribe tu respuesta…",
                     rows="3", aria_label="Tu respuesta",
                     disabled=AppState.builder_busy, class_name="builder-answer"),
        rx.hstack(
            rx.button("Enviar respuesta", on_click=AppState.send_builder_answer,
                      loading=AppState.builder_busy,
                      disabled=AppState.builder_busy | (AppState.builder_answer.strip() == ""),
                      class_name="button-primary"),
            rx.button("Terminar diálogo y crear API", on_click=AppState.finish_builder_dialog,
                      loading=AppState.builder_busy, disabled=AppState.builder_busy,
                      class_name="button-secondary"),
            class_name="builder-chat-actions",
        ),
        rx.text("Puedes terminar ahora aunque queden decisiones abiertas; la IA completará los detalles con valores coherentes.",
                class_name="muted-cell"),
        class_name="builder-dialog-card",
    )


def result_screen() -> rx.Component:
    return rx.vstack(
        card(
            eyebrow("API creada"),
            rx.heading(AppState.spec_preview_name, size="6"),
            rx.text(AppState.builder_status, class_name="status-message", role="status"),
            rx.text("Revisa el contrato y sus rutas. La especificación todavía no está guardada en tu biblioteca.",
                    class_name="muted-cell"),
            rx.cond(
                AppState.spec_endpoint_rows.length() > 0,
                rx.vstack(rx.foreach(
                    AppState.spec_endpoint_rows,
                    lambda row: rx.hstack(
                        rx.text(row[0], class_name="method-pill"),
                        rx.text(row[1], class_name="endpoint-path"),
                        rx.text(row[2], class_name="muted-cell"),
                        class_name="endpoint-preview-row",
                    ),
                ), spacing="2"),
                rx.text("La API no contiene endpoints.", class_name="muted-cell"),
            ),
            rx.text_area(default_value=AppState.spec_text, read_only=True,
                         rows="16", aria_label="JSON de la API generada",
                         class_name="json-preview"),
            rx.hstack(
                rx.link("Abrir en el editor para revisar y guardar", href="/studio",
                        class_name="button-primary"),
                rx.button("Diseñar otra API", on_click=AppState.reset_builder,
                          class_name="button-secondary"),
                class_name="builder-result-actions",
            ),
            class_name="builder-result-card",
        ),
        spacing="4",
    )


def builder() -> rx.Component:
    return rx.box(
        rx.el.header(
            brand(),
            rx.link("Salir del creador", href="/studio", class_name="button-secondary"),
            class_name="builder-topbar",
        ),
        rx.el.main(
            rx.vstack(
                eyebrow("Creador de API"),
                rx.heading("De una idea a una API clara.", size="7"),
                rx.text("Usa un prompt completo o conversa con la IA para concretar los requisitos.",
                        class_name="subtitle"),
                class_name="builder-heading",
            ),
            rx.cond(
                AppState.builder_mode == "start",
                start_screen(),
                rx.cond(
                    AppState.builder_mode == "chat",
                    dialog_screen(),
                    rx.cond(AppState.builder_mode == "result", result_screen(),
                            card(rx.text(AppState.builder_status, class_name="status-message"),
                                 class_name="builder-progress")),
                ),
            ),
            id="main", class_name="builder-main",
        ),
        class_name="builder-shell",
    )

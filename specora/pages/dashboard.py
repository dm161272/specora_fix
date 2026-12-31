import reflex as rx

from specora.ui import card, eyebrow, shell


def feature(title: str, body: str, href: str, action: str) -> rx.Component:
    return card(eyebrow("Workspace"), rx.heading(title, size="5"), rx.text(body),
                rx.link(action + " →", href=href, class_name="text-link"), class_name="feature-card")


def dashboard() -> rx.Component:
    return shell(
        rx.box(eyebrow("API design workspace"),
               rx.heading("Diseña APIs claras.\nLlévalas a producción.", size="9", class_name="hero-title"),
               rx.text("Genera, valida y versiona contratos OpenAPI desde una sola mesa de trabajo.",
                       class_name="hero-copy"),
               rx.hstack(rx.link("Crear especificación", href="/studio", class_name="button-primary"),
                         rx.link("Ver biblioteca", href="/especificaciones", class_name="button-secondary"),
                         class_name="hero-actions"), class_name="hero"),
        rx.box(feature("Generador", "Convierte una idea en un contrato con Gemini o Groq; elige el proveedor en el Studio.",
                        "/studio", "Abrir generador"),
                feature("Especificaciones", "Valida, edita y conserva el historial de versiones.",
                        "/especificaciones", "Explorar contratos"),
                feature("Preview y APIs", "Prepara una simulación antes de conectar infraestructura real.",
                        "/apis", "Ver APIs"), class_name="feature-grid"),
        rx.text("Reflex web · REST independiente · MongoDB opcional", class_name="footer-note"),
    )

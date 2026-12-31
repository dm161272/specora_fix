import reflex as rx

from specora.state import AppState

BG = "#f5f7fa"
INK = "#172132"
MUTED = "#667085"
ACCENT = "#5856d6"


def nav_link(label: str, href: str) -> rx.Component:
    return rx.link(label, href=href, class_name="nav-link")


def shell(*children: rx.Component) -> rx.Component:
    return rx.box(
        rx.hstack(
            rx.link(rx.heading("specora", size="6", color=INK), href="/"),
            rx.spacer(),
            rx.select(
                ["English", "Español", "Català"],
                value=rx.cond(AppState.language == "es", "Español",
                              rx.cond(AppState.language == "ca", "Català", "English")),
                on_change=AppState.set_language,
                class_name="language-select",
                aria_label="Interface language",
            ),
            rx.cond(AppState.language == "es",
                    rx.fragment(nav_link("Inicio", "/"), nav_link("Generador", "/studio"),
                                nav_link("Especificaciones", "/especificaciones"), nav_link("APIs", "/apis")),
                    rx.cond(AppState.language == "ca",
                            rx.fragment(nav_link("Inici", "/"), nav_link("Generador", "/studio"),
                                        nav_link("Especificacions", "/especificaciones"), nav_link("APIs", "/apis")),
                            rx.fragment(nav_link("Home", "/"), nav_link("Studio", "/studio"),
                                        nav_link("Specifications", "/especificaciones"), nav_link("APIs", "/apis")))),
            class_name="topbar",
        ),
        rx.box(*children, class_name="page-wrap"),
        class_name="app-shell",
    )


def eyebrow(text: str) -> rx.Component:
    return rx.text(text.upper(), class_name="eyebrow")


def card(*children: rx.Component, class_name: str = "") -> rx.Component:
    return rx.box(*children, class_name=f"card {class_name}")


def primary_button(label: str, on_click) -> rx.Component:
    return rx.button(label, on_click=on_click, class_name="button-primary")

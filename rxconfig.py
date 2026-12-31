import reflex as rx

config = rx.Config(
    app_name="specora",
    frontend_port=3000,
    backend_port=8000,
    plugins=[rx.plugins.SitemapPlugin()],
)

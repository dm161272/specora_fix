import reflex as rx

from specora.api.routes import api as rest_api
from specora.pages.dashboard import dashboard
from specora.pages.studio import studio
from specora.pages.library import library
from specora.pages.apis import apis
from specora.state import AppState

app = rx.App(api_transformer=rest_api, stylesheets=["/site.css"],
             style={"font_family": "Inter, sans-serif"})
app.add_page(dashboard, route="/", title="Specora · Studio")
app.add_page(studio, route="/studio", title="Specora · Generador")
app.add_page(library, route="/especificaciones", title="Specora · Especificaciones",
             on_load=AppState.load_specs)
app.add_page(apis, route="/apis", title="Specora · APIs", on_load=AppState.load_apis)

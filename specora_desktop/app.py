"""Specora desktop UI: same workflow as the Reflex frontend, over the REST API."""
from __future__ import annotations

import json
import os
import queue
import threading
import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog

from dotenv import load_dotenv

import ttkbootstrap as ttk
from ttkbootstrap.style import ThemeDefinition

from specora_desktop.client import (DEFAULT_SPEC_TEXT, ApiError, SpecoraClient, contract_rows,
                                    safe_filename, status_label)
from specora_desktop.widgets import (ScrollFrame, fill_tree, get_text, make_text, make_tree,
                                     reflow, set_text)
from specora_desktop.i18n import LANGUAGES, translate

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env", override=False)
LOGO = PROJECT_ROOT / "assets" / "logo.png"
PAGES = [("home", "Inicio"), ("studio", "Generador"), ("builder", "Creador IA"),
         ("library", "Especificaciones"), ("apis", "APIs")]
PROVIDERS = ["gemini", "groq"]
MAX_IMPORT_BYTES = 1_000_000
BOOT = {"info": "primary", "success": "success", "warning": "warning", "danger": "danger"}

EXPORTS = {
    "openapi_json": (".openapi.json", lambda c, i: c.export_openapi(i, "json"), [("JSON", "*.json")]),
    "openapi_yaml": (".openapi.yaml", lambda c, i: c.export_openapi(i, "yaml"), [("YAML", "*.yaml")]),
    "code": ("-fastapi.zip", lambda c, i: c.download_code(i), [("ZIP", "*.zip")]),
    "spec": (".json", lambda c, i: c.download_spec_json(i), [("JSON", "*.json")]),
}


def _register_theme(style: ttk.Style) -> None:
    colors = dict(primary="#5856d6", secondary="#667085", success="#12805c", info="#3b82f6",
                  warning="#b54708", danger="#b42318", light="#f5f7fa", dark="#172132",
                  bg="#f5f7fa", fg="#172132", selectbg="#5856d6", selectfg="#ffffff",
                  border="#dce1e9", inputfg="#172132", inputbg="#ffffff", active="#e8eaff")
    try:
        style.register_theme(ThemeDefinition("specora", colors, "light"))
        style.theme_use("specora")
    except Exception:  # keep the stock theme if the installed ttkbootstrap differs
        pass


class SpecoraApp(ttk.Window):
    def __init__(self, base_url: str) -> None:
        super().__init__(title="Specora", themename="flatly", size=(1180, 780), minsize=(760, 560))
        _register_theme(self.style)
        self._family = tkfont.nametofont("TkDefaultFont").actual("family")
        self.client = SpecoraClient(base_url)
        self._queue: queue.Queue = queue.Queue()
        self._busy = 0
        self._preview_job = None
        self._api_rows: dict[str, tuple] = {}
        self.language = "es"
        self.language_var = tk.StringVar(value=LANGUAGES[self.language])
        self._text_sources: dict[tk.Misc, str] = {}
        self.page_var = tk.StringVar(value="home")
        self.spec_id = tk.StringVar()
        configured_provider = os.getenv("AI_PROVIDER", "gemini").strip().lower()
        if configured_provider not in PROVIDERS:
            configured_provider = "gemini"
        self.provider = tk.StringVar(value=configured_provider)
        self.search = tk.StringVar()
        self.status = tk.StringVar(value="Listo.")
        self.pages: dict[str, ttk.Frame] = {}
        self._logo = None
        self._build_shell()
        self._build_home()
        self._build_studio()
        self._build_builder()
        self._build_library()
        self._build_apis()
        self._build_menu()
        self.show("home")
        self.apply_language()
        self.after(80, self._poll)
        self.check_connection()

    def f(self, size: int) -> tuple:
        return (self._family, size, "bold")

    # ------------------------------------------------------------ infrastructure
    def run(self, work, done, lock: list | None = None, fail=None) -> None:
        """Run `work` in a thread; call `done(result)` on the UI thread. Errors go to the status bar."""
        self._busy += 1
        self.progress.start(12)
        for widget in lock or []:
            widget.configure(state="disabled")

        def target() -> None:
            try:
                result = ("ok", work())
            except Exception as exc:  # reported on the UI thread
                result = ("err", exc)
            self._queue.put((done, result, lock or [], fail))

        threading.Thread(target=target, daemon=True).start()

    def _poll(self) -> None:
        try:
            while True:
                done, (kind, value), lock, fail = self._queue.get_nowait()
                self._busy -= 1
                if self._busy <= 0:
                    self._busy = 0
                    self.progress.stop()
                for widget in lock:
                    widget.configure(state="normal")
                try:
                    if kind == "ok":
                        done(value)
                    else:
                        if fail:
                            fail(value)
                        self.say(str(value) if isinstance(value, ApiError)
                                 else f"Error inesperado: {value}", "danger")
                except Exception as exc:
                    self.say(f"Error inesperado: {exc}", "danger")
        except queue.Empty:
            pass
        self.after(80, self._poll)

    def say(self, message: str, level: str = "info") -> None:
        self.status.set(message)
        self.status_label.configure(bootstyle=BOOT.get(level, "primary"))

    def check_connection(self) -> None:
        self.run(self.client.health,
                 lambda _ok: self.conn.configure(text=f"● Conectado · {self.client.base_url}", bootstyle="success"),
                 fail=lambda _e: self.conn.configure(text="● Sin conexión · clic para reintentar",
                                                     bootstyle="danger"))

    def change_server(self) -> None:
        url = simpledialog.askstring("Servidor Specora", "URL del servidor REST:",
                                     initialvalue=self.client.base_url, parent=self)
        if url:
            self.client.base_url = url.strip().rstrip("/")
            self.check_connection()

    # ------------------------------------------------------------------- shell
    def _build_shell(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        header = ttk.Frame(self, padding=(16, 10))
        header.grid(row=0, column=0, sticky="ew")
        try:
            from PIL import Image, ImageTk
            self._logo = ImageTk.PhotoImage(Image.open(LOGO).resize((36, 36), Image.LANCZOS))
            self.iconphoto(True, self._logo)
            ttk.Label(header, image=self._logo).pack(side="left", padx=(0, 10))
        except Exception:
            pass  # the logo is decoration; never block startup on it
        ttk.Label(header, text="specora", font=self.f(17)).pack(side="left")
        self.language_picker = ttk.Combobox(header, textvariable=self.language_var,
                                            values=list(LANGUAGES.values()), state="readonly", width=11)
        self.language_picker.pack(side="right", padx=(12, 0))
        self.language_picker.bind("<<ComboboxSelected>>", self._language_selected)
        ttk.Label(header, text="Proveedor IA").pack(side="right", padx=(12, 4))
        self.provider_picker = ttk.Combobox(header, textvariable=self.provider, values=PROVIDERS,
                                            state="readonly", width=9)
        self.provider_picker.pack(side="right")
        nav = ttk.Frame(header)
        nav.pack(side="right", padx=(0, 10))
        for key, label in PAGES:
            ttk.Radiobutton(nav, text=label, value=key, variable=self.page_var, bootstyle="primary-toolbutton",
                            command=lambda k=key: self.show(k)).pack(side="left", padx=2)
        ttk.Separator(self).grid(row=0, column=0, sticky="sew")
        self.container = ttk.Frame(self)
        self.container.grid(row=1, column=0, sticky="nsew")
        self.container.columnconfigure(0, weight=1)
        self.container.rowconfigure(0, weight=1)
        bar = ttk.Frame(self, padding=(16, 6))
        bar.grid(row=2, column=0, sticky="ew")
        bar.columnconfigure(0, weight=1)
        self.status_label = ttk.Label(bar, textvariable=self.status, bootstyle="primary", anchor="w")
        self.status_label.grid(row=0, column=0, sticky="ew")
        bar.bind("<Configure>", lambda e: self.status_label.configure(wraplength=max(200, e.width - 380)))
        self.progress = ttk.Progressbar(bar, mode="indeterminate", length=90, bootstyle="primary-striped")
        self.progress.grid(row=0, column=1, padx=10)
        self.conn = ttk.Label(bar, text="● Comprobando…", bootstyle="secondary", cursor="hand2")
        self.conn.grid(row=0, column=2)
        self.conn.bind("<Button-1>", lambda e: self.check_connection())

    def _language_selected(self, _event=None) -> None:
        selected = self.language_var.get()
        self.language = next((code for code, label in LANGUAGES.items() if label == selected), "es")
        self.apply_language()

    def apply_language(self) -> None:
        """Apply the selected locale to all static desktop widget labels."""
        self.title("Specora")
        for widget in self.winfo_children():
            self._translate_widget_tree(widget)
        self.language_var.set(LANGUAGES[self.language])
        # Navigation labels are generated from PAGES rather than stored as widget text.
        nav_labels = {"home": "Inicio", "studio": "Generador", "builder": "Creador IA",
                      "library": "Especificaciones", "apis": "APIs"}
        for widget in self.winfo_children():
            self._translate_nav(widget, nav_labels)
        self._build_menu()
        for tree_name in ("spec_tree", "api_tree", "api_endpoints"):
            tree = getattr(self, tree_name, None)
            if tree is not None:
                for column in tree["columns"]:
                    source = getattr(tree, "_specora_headings", {}).get(column)
                    if source:
                        tree.heading(column, text=translate(source, self.language))

    def _translate_nav(self, widget, labels: dict[str, str]) -> None:
        if isinstance(widget, ttk.Radiobutton):
            key = str(widget.cget("value"))
            if key in labels:
                widget.configure(text=translate(labels[key], self.language))
        for child in widget.winfo_children():
            self._translate_nav(child, labels)

    def _translate_widget_tree(self, widget) -> None:
        try:
            current = widget.cget("text")
            if isinstance(current, str):
                source = self._text_sources.setdefault(widget, current)
                if source:
                    widget.configure(text=translate(source, self.language))
        except (tk.TclError, AttributeError):
            pass
        for child in widget.winfo_children():
            self._translate_widget_tree(child)

    def _build_menu(self) -> None:
        menu = tk.Menu(self)
        file_menu = tk.Menu(menu, tearoff=0)
        file_menu.add_command(label=translate("Cambiar servidor…", self.language), command=self.change_server)
        file_menu.add_command(label=translate("Documentación REST (navegador)", self.language),
                              command=lambda: webbrowser.open(self.client.base_url + "/api/docs"))
        file_menu.add_separator()
        file_menu.add_command(label=translate("Salir", self.language), command=self.destroy)
        menu.add_cascade(label=translate("Archivo", self.language), menu=file_menu)
        self.configure(menu=menu)

    def _page(self, key: str, scroll: bool = False):
        outer = ScrollFrame(self.container) if scroll else ttk.Frame(self.container)
        outer.grid(row=0, column=0, sticky="nsew")
        self.pages[key] = outer
        body = outer.body if scroll else outer
        body.configure(padding=(28, 22))
        return body

    def show(self, key: str) -> None:
        self.page_var.set(key)
        self.pages[key].tkraise()
        if key == "library":
            self.load_specs()
        elif key == "apis":
            self.load_apis()

    def _heading(self, parent, eyebrow: str, title: str, subtitle: str) -> None:
        ttk.Label(parent, text=eyebrow.upper(), bootstyle="primary", font=self.f(9)).pack(anchor="w")
        ttk.Label(parent, text=title, font=self.f(22)).pack(anchor="w", pady=(2, 4))
        sub = ttk.Label(parent, text=subtitle, bootstyle="secondary", justify="left")
        sub.pack(anchor="w", fill="x", pady=(0, 16))
        parent.bind("<Configure>", lambda e: sub.configure(wraplength=max(240, e.width - 70)), add="+")

    # -------------------------------------------------------------------- home
    def _build_home(self) -> None:
        body = self._page("home", scroll=True)
        ttk.Label(body, text="API DESIGN WORKSPACE", bootstyle="primary",
                  font=self.f(9)).pack(anchor="w", pady=(24, 0))
        hero = ttk.Label(body, text="Diseña APIs claras.\nLlévalas a producción.",
                         font=self.f(34), justify="left")
        hero.pack(anchor="w", pady=(6, 8))
        ttk.Label(body, text="Genera, valida y versiona contratos OpenAPI desde una sola mesa de trabajo.",
                  bootstyle="secondary", wraplength=620, justify="left").pack(anchor="w")
        actions = ttk.Frame(body)
        actions.pack(anchor="w", pady=20)
        ttk.Button(actions, text="Crear especificación", bootstyle="primary",
                   command=lambda: self.show("studio")).pack(side="left", padx=(0, 10))
        ttk.Button(actions, text="Ver biblioteca", bootstyle="secondary-outline",
                   command=lambda: self.show("library")).pack(side="left")
        grid = ttk.Frame(body)
        grid.pack(fill="x", pady=(10, 0))
        cards = []
        for title, text, page, action in [
            ("Generador", "Convierte una idea en un contrato con Gemini o Groq; elige el proveedor en el Generador.",
             "studio", "Abrir generador"),
            ("Creador IA", "Describe tu idea en un prompt o define los requisitos paso a paso con preguntas y respuestas.",
             "builder", "Abrir creador"),
            ("Especificaciones", "Valida, edita y conserva el historial de versiones.", "library", "Explorar contratos"),
            ("Preview y APIs", "Prepara una simulación antes de conectar infraestructura real.", "apis", "Ver APIs")]:
            card = ttk.Labelframe(grid, text=" Workspace ", padding=16)
            ttk.Label(card, text=title, font=self.f(14)).pack(anchor="w")
            lbl = ttk.Label(card, text=text, bootstyle="secondary", justify="left", wraplength=260)
            lbl.pack(anchor="w", fill="x", pady=8)
            card.bind("<Configure>", lambda e, l=lbl: l.configure(wraplength=max(160, e.width - 40)))
            ttk.Button(card, text=action + " →", bootstyle="link", command=lambda p=page: self.show(p)).pack(anchor="w")
            cards.append(card)
        reflow(grid, cards, breakpoint=760)
        ttk.Label(body, text="Cliente de escritorio · REST independiente · MongoDB opcional",
                  bootstyle="secondary").pack(anchor="w", pady=(28, 0))

    # ------------------------------------------------------------------ studio
    def _build_studio(self) -> None:
        body = self._page("studio", scroll=True)
        self._heading(body, "Studio / Generador", "Una idea, un contrato listo para revisar.",
                      "Gemini o Groq proponen. El validador comprueba. Tú decides qué guardar.")
        grid = ttk.Frame(body)
        grid.pack(fill="both", expand=True)

        left = ttk.Labelframe(grid, text=" 01 · Describe ", padding=14)
        top = ttk.Frame(left)
        top.pack(fill="x")
        ttk.Label(top, text="El proveedor seleccionado en la barra superior se usa para esta generación.").pack(side="left")
        ttk.Label(left, text="La clave del proveedor seleccionado se configura en el servidor (.env); nunca en esta app.",
                  bootstyle="secondary", wraplength=360, justify="left").pack(anchor="w", pady=(6, 8))
        frame, self.prompt = make_text(left, height=9)
        frame.pack(fill="both", expand=True)
        btns = ttk.Frame(left)
        btns.pack(fill="x", pady=10)
        self.btn_generate = ttk.Button(btns, text="Generar", bootstyle="primary", command=self.generate)
        self.btn_generate.pack(side="left")
        ttk.Button(btns, text="Nueva", bootstyle="secondary-outline", command=self.new_spec).pack(side="left", padx=8)
        self.provider.trace_add("write", lambda *_: self.btn_generate.configure(
            text=f"Generar con {self.provider.get().capitalize()}"))
        self.btn_generate.configure(text="Generar con Gemini")
        ttk.Separator(left).pack(fill="x", pady=8)
        ttk.Label(left, text="Importar una especificación JSON existente",
                  font=self.f(11)).pack(anchor="w")
        ttk.Button(left, text="Seleccionar archivo .json (máx. 1 MB)…", bootstyle="secondary-outline",
                   command=self.import_json).pack(anchor="w", pady=8)

        right = ttk.Labelframe(grid, text=" 02 · Revisa el JSON ", padding=14)
        idrow = ttk.Frame(right)
        idrow.pack(fill="x")
        ttk.Label(idrow, text="ID").pack(side="left")
        ttk.Entry(idrow, textvariable=self.spec_id, font="TkFixedFont").pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(idrow, text="Cargar", bootstyle="secondary-outline",
                   command=lambda: self.load_spec(self.spec_id.get().strip())).pack(side="left")
        ttk.Button(idrow, text="Abrir biblioteca", bootstyle="link",
                   command=lambda: self.show("library")).pack(side="left", padx=(4, 0))
        frame, self.editor = make_text(right, mono=True, dark=True, height=17, wrap="none")
        frame.pack(fill="both", expand=True, pady=10)
        set_text(self.editor, DEFAULT_SPEC_TEXT)
        self.editor.bind("<KeyRelease>", lambda e: self._schedule_preview())
        self.editor.bind("<<Paste>>", lambda e: self._schedule_preview())

        info = ttk.Frame(right)
        info.pack(fill="x")
        ttk.Label(info, text="Vista de la API", font=self.f(11)).pack(anchor="w")
        self.preview_title = ttk.Label(info, text="")
        self.preview_title.pack(anchor="w")
        self.preview_base = ttk.Label(info, text="", bootstyle="secondary")
        self.preview_base.pack(anchor="w")
        tframe, self.endpoints = make_tree(right, [("m", "Método", 80, False), ("p", "Ruta", 260, True),
                                                   ("s", "Resumen", 220, True)], height=5)
        tframe.pack(fill="x", pady=8)
        row = ttk.Frame(right)
        row.pack(fill="x")
        ttk.Button(row, text="Validar", bootstyle="secondary-outline", command=self.validate).pack(side="left")
        ttk.Button(row, text="Guardar versión", bootstyle="primary", command=self.save).pack(side="left", padx=8)
        ttk.Button(row, text="Preparar preview", bootstyle="secondary-outline",
                   command=self.prepare_preview).pack(side="left")
        export = ttk.Menubutton(row, text="Exportar ▾", bootstyle="secondary-outline")
        menu = tk.Menu(export, tearoff=0)
        for key, label in [("openapi_json", "OpenAPI JSON"), ("openapi_yaml", "OpenAPI YAML"),
                           ("code", "FastAPI ZIP"), ("spec", "Especificación JSON")]:
            menu.add_command(label=label, command=lambda k=key: self.export(k))
        export["menu"] = menu
        export.pack(side="left", padx=8)
        ttk.Label(body, text="La vista previa es una simulación de contrato; no ejecuta el código de la API.",
                  bootstyle="secondary").pack(anchor="w", pady=(16, 0))
        reflow(grid, [left, right], breakpoint=900, weights=(9, 11))
        self._refresh_preview()

    def _schedule_preview(self) -> None:
        if self._preview_job:
            self.after_cancel(self._preview_job)
        self._preview_job = self.after(350, self._refresh_preview)

    def _parse_editor(self) -> dict | None:
        try:
            value = json.loads(get_text(self.editor))
        except json.JSONDecodeError:
            return None
        return value if isinstance(value, dict) else None

    def _refresh_preview(self) -> None:
        self._preview_job = None
        spec = self._parse_editor()
        if spec is None:
            self.preview_title.configure(text="JSON pendiente de validar")
            self.preview_base.configure(text="")
            fill_tree(self.endpoints, [])
            return
        title, base, rows = contract_rows(spec)
        self.preview_title.configure(text=title)
        self.preview_base.configure(text=f"Base path: {base}")
        fill_tree(self.endpoints, rows)

    def _set_editor(self, spec: dict) -> None:
        set_text(self.editor, json.dumps(spec, indent=2, ensure_ascii=False))
        self._refresh_preview()

    def _need_json(self) -> dict | None:
        try:
            value = json.loads(get_text(self.editor))
            if not isinstance(value, dict):
                raise ValueError("La especificación debe ser un objeto JSON.")
            return value
        except (json.JSONDecodeError, ValueError) as exc:
            self.say(f"JSON inválido: {exc}", "danger")
            return None

    def new_spec(self) -> None:
        self.spec_id.set("")
        set_text(self.prompt, "")
        set_text(self.editor, DEFAULT_SPEC_TEXT)
        self._refresh_preview()
        self.say("Nueva especificación. Guarda para crearla.")

    def generate(self) -> None:
        prompt = get_text(self.prompt).strip()
        if len(prompt) < 4:
            self.say("Describe tu API con al menos unas palabras.", "warning")
            return
        current = self._parse_editor()
        if not current or not (current.get("entities") or current.get("endpoints")):
            current = None  # nothing worth refining
        provider, client = self.provider.get(), self.client

        def work() -> dict:
            try:
                return client.generate(prompt, current, provider)
            except ApiError as exc:
                if exc.status == 422 and current:  # on-screen draft isn't valid: start fresh
                    return client.generate(prompt, None, provider)
                raise

        def done(spec: dict) -> None:
            self._set_editor(spec)
            self.say("Especificación generada. Revísala y guárdala cuando esté lista.", "success")

        self.say("Generando especificación… puede tardar unos segundos.")
        self.run(work, done, lock=[self.btn_generate])

    def validate(self) -> None:
        spec = self._need_json()
        if spec is None:
            return
        self.run(lambda: self.client.validate(spec), lambda r: self.say(
            "Especificación válida." if r["valida"] else " · ".join(r["errores"]),
            "success" if r["valida"] else "danger"))

    def save(self) -> None:
        spec = self._need_json()
        if spec is None:
            return
        sid = self.spec_id.get().strip()

        def done(record: dict) -> None:
            self.spec_id.set(record["id"])
            self._set_editor(record["especificacion"])
            self.say(f"Guardada · versión {record['current_version']} · {record['id']}", "success")

        self.run(lambda: self.client.update_spec(sid, spec) if sid else self.client.create_spec(spec), done)

    def prepare_preview(self) -> None:
        sid = self.spec_id.get().strip()
        if not sid:
            self.say("Guarda o carga una especificación primero.", "warning")
            return
        self.run(lambda: self.client.deploy_preview(sid), lambda r: self.say(
            f"Vista previa preparada · {r['id']} · solo simulación local. Revísala en la pestaña APIs.", "success"))

    def load_spec(self, sid: str, go: bool = True) -> None:
        if not sid:
            self.say("Escribe o elige el ID de una especificación.", "warning")
            return

        def done(record: dict) -> None:
            self.spec_id.set(record["id"])
            self._set_editor(record["especificacion"])
            self.say(f"Cargada {record['especificacion']['name']} · v{record['current_version']}", "success")
            if go:
                self.show("studio")

        self.run(lambda: self.client.get_spec(sid), done)

    def import_json(self) -> None:
        path = filedialog.askopenfilename(parent=self, title="Importar especificación",
                                          filetypes=[("JSON", "*.json")])
        if not path:
            return
        file = Path(path)
        try:
            if file.stat().st_size > MAX_IMPORT_BYTES:
                raise ValueError("El archivo supera el límite de 1 MB.")
            spec = json.loads(file.read_text(encoding="utf-8"))
            if not isinstance(spec, dict):
                raise ValueError("La especificación debe ser un objeto JSON.")
        except (OSError, ValueError) as exc:
            self.say(f"No se pudo importar el JSON: {exc}", "danger")
            return

        def done(result: dict) -> None:
            if not result["valida"]:
                self.say("No se pudo importar el JSON: " + " · ".join(result["errores"]), "danger")
                return
            self.spec_id.set("")
            self._set_editor(spec)
            self.say("JSON importado. Revisa la vista y pulsa Guardar para crear la especificación.", "success")

        self.run(lambda: self.client.validate(spec), done)

    def export(self, kind: str) -> None:
        sid = self.spec_id.get().strip()
        if not sid:
            self.say("Guarda la especificación para habilitar sus exportaciones.", "warning")
            return
        suffix, fetch, types = EXPORTS[kind]
        spec = self._parse_editor() or {}
        target = filedialog.asksaveasfilename(
            parent=self, initialfile=safe_filename(str(spec.get("name", "specification")), suffix),
            defaultextension=Path(suffix).suffix, filetypes=types)
        if not target:
            return

        def done(data: bytes) -> None:
            Path(target).write_bytes(data)
            self.say(f"Exportado en {target}", "success")

        self.run(lambda: fetch(self.client, sid), done)

    # -------------------------------------------------------------- AI builder
    def _build_builder(self) -> None:
        body = self._page("builder", scroll=True)
        self._heading(body, "Creador de API", "De una idea a una API clara.",
                      "Usa un prompt completo o conversa con la IA para concretar los requisitos.")

        self.builder_start = ttk.Frame(body)
        provider = ttk.Labelframe(self.builder_start, text=" Proveedor de IA ", padding=12)
        provider.pack(fill="x", pady=(0, 12))
        ttk.Label(provider, text="El proveedor seleccionado en la barra superior se aplica a todo el creador.").pack(side="left")
        ttk.Label(provider,
                  text="La clave correspondiente se lee del archivo .env del servidor.",
                  bootstyle="secondary").pack(side="left", padx=8)

        choices = ttk.Frame(self.builder_start)
        choices.pack(fill="both", expand=True)
        direct = ttk.Labelframe(choices, text=" Opción 1 · Prompt completo ", padding=14)
        guided = ttk.Labelframe(choices, text=" Opción 2 · Diálogo paso a paso ", padding=14)

        ttk.Label(direct, text="Ya sé lo que quiero", font=self.f(14)).pack(anchor="w")
        ttk.Label(direct, text="Describe la API en una sola instrucción y genera el contrato.",
                  bootstyle="secondary", wraplength=420, justify="left").pack(anchor="w", pady=(4, 8))
        frame, self.builder_full_prompt = make_text(direct, height=9)
        frame.pack(fill="both", expand=True)
        self.builder_direct_button = ttk.Button(direct, text="Crear API desde el prompt",
                                                bootstyle="primary", command=self._create_from_builder_prompt)
        self.builder_direct_button.pack(anchor="w", pady=(10, 0))

        ttk.Label(guided, text="Vamos definiéndola juntos", font=self.f(14)).pack(anchor="w")
        ttk.Label(guided, text="Cuéntale tu idea inicial. La IA responde dudas y hace una pregunta concreta cada vez.",
                  bootstyle="secondary", wraplength=420, justify="left").pack(anchor="w", pady=(4, 8))
        frame, self.builder_chat_prompt = make_text(guided, height=9)
        frame.pack(fill="both", expand=True)
        self.builder_start_button = ttk.Button(guided, text="Empezar diálogo",
                                               bootstyle="primary", command=self._start_builder_dialog)
        self.builder_start_button.pack(anchor="w", pady=(10, 0))
        reflow(choices, [direct, guided], breakpoint=900)

        self.builder_chat = ttk.Frame(body)
        chat_header = ttk.Frame(self.builder_chat)
        chat_header.pack(fill="x", pady=(0, 10))
        ttk.Label(chat_header, text="Diálogo de requisitos", font=self.f(16)).pack(side="left")
        self.builder_restart_button = ttk.Button(chat_header, text="Empezar de nuevo",
                                                 bootstyle="secondary-outline",
                                                 command=self._reset_builder)
        self.builder_restart_button.pack(side="right")
        frame, self.builder_transcript = make_text(self.builder_chat, height=17, wrap="word", readonly=True)
        frame.pack(fill="both", expand=True)
        ttk.Label(self.builder_chat,
                  text="Puedes terminar en cualquier momento; los detalles no definidos se completarán con valores coherentes.",
                  bootstyle="secondary", wraplength=760, justify="left").pack(anchor="w", pady=(8, 6))
        frame, self.builder_answer = make_text(self.builder_chat, height=4, wrap="word")
        frame.pack(fill="x")
        actions = ttk.Frame(self.builder_chat)
        actions.pack(fill="x", pady=(8, 0))
        self.builder_send_button = ttk.Button(actions, text="Enviar respuesta", bootstyle="primary",
                                              command=self._send_builder_answer)
        self.builder_send_button.pack(side="left")
        self.builder_end_button = ttk.Button(actions, text="Terminar diálogo y crear API",
                                             bootstyle="secondary-outline",
                                             command=self._finish_builder_dialog)
        self.builder_end_button.pack(side="left", padx=8)
        self.builder_retry_button = ttk.Button(actions, text="Reintentar pregunta",
                                               bootstyle="warning-outline", state="disabled",
                                               command=self._retry_builder_question)
        self.builder_retry_button.pack(side="right")

        self.builder_result = ttk.Frame(body)
        result_card = ttk.Labelframe(self.builder_result, text=" API creada · todavía no guardada ", padding=14)
        result_card.pack(fill="both", expand=True)
        self.builder_result_title = ttk.Label(result_card, text="", font=self.f(16))
        self.builder_result_title.pack(anchor="w")
        self.builder_result_endpoints = ttk.Label(result_card, text="", bootstyle="secondary")
        self.builder_result_endpoints.pack(anchor="w", pady=(3, 10))
        frame, self.builder_result_json = make_text(result_card, mono=True, dark=True,
                                                    readonly=True, height=18, wrap="none")
        frame.pack(fill="both", expand=True)
        actions = ttk.Frame(result_card)
        actions.pack(fill="x", pady=(10, 0))
        ttk.Button(actions, text="Abrir en el generador para revisar y guardar",
                   bootstyle="primary", command=lambda: self.show("studio")).pack(side="left")
        ttk.Button(actions, text="Diseñar otra API", bootstyle="secondary-outline",
                   command=self._reset_builder).pack(side="left", padx=8)

        self.builder_stage = "start"
        self.builder_messages: list[list[str]] = []
        self.builder_start.pack(fill="both", expand=True)

    def _show_builder_stage(self, stage: str) -> None:
        self.builder_start.pack_forget()
        self.builder_chat.pack_forget()
        self.builder_result.pack_forget()
        self.builder_stage = stage
        panel = {"start": self.builder_start, "chat": self.builder_chat,
                 "result": self.builder_result}.get(stage)
        if panel:
            panel.pack(fill="both", expand=True)

    def _render_builder_messages(self) -> None:
        lines = []
        for role, content in self.builder_messages:
            speaker = "Tú" if role == "user" else "Asistente de API"
            lines.append(f"{speaker}:\n{content}")
        set_text(self.builder_transcript, "\n\n".join(lines))
        self.builder_transcript.see("end")

    def _start_builder_dialog(self) -> None:
        request = get_text(self.builder_chat_prompt).strip()
        if len(request) < 4:
            self.say("Cuéntale al asistente qué API quieres crear.", "warning")
            return
        self.builder_messages = [["user", request]]
        self._render_builder_messages()
        self._show_builder_stage("chat")
        self.builder_retry_button.configure(state="disabled")
        self.say("Preparando una pregunta…")
        self.run(lambda: self.client.ask_question(self.builder_messages, self.provider.get()),
                 self._builder_question_done,
                 lock=[self.builder_start_button, self.builder_restart_button],
                 fail=self._builder_question_failed)

    def _builder_question_done(self, message: str) -> None:
        self.builder_messages.append(["assistant", message])
        self._render_builder_messages()
        self.builder_retry_button.configure(state="disabled")
        self.say("Responde a la pregunta o termina el diálogo cuando tengas suficiente.", "success")

    def _builder_question_failed(self, _error: Exception) -> None:
        self.builder_retry_button.configure(state="normal")

    def _send_builder_answer(self) -> None:
        answer = get_text(self.builder_answer).strip()
        if not answer:
            self.say("Escribe una respuesta antes de continuar.", "warning")
            return
        self.builder_messages.append(["user", answer])
        set_text(self.builder_answer, "")
        self._render_builder_messages()
        self.builder_retry_button.configure(state="disabled")
        self.say("La IA está revisando tu respuesta…")
        self.run(lambda: self.client.ask_question(self.builder_messages, self.provider.get()),
                 self._builder_question_done,
                 lock=[self.builder_send_button, self.builder_end_button, self.builder_restart_button],
                 fail=self._builder_question_failed)

    def _retry_builder_question(self) -> None:
        self.builder_retry_button.configure(state="disabled")
        self.say("Reintentando pregunta…")
        self.run(lambda: self.client.ask_question(self.builder_messages, self.provider.get()),
                 self._builder_question_done,
                 lock=[self.builder_retry_button, self.builder_restart_button],
                 fail=self._builder_question_failed)

    def _dialog_generation_prompt(self) -> str:
        if not self.builder_messages:
            return ""
        initial = self.builder_messages[0][1][:3500]
        rest = "\n".join(
            f"{'Usuario' if role == 'user' else 'Asistente'}: {content[:500]}"
            for role, content in self.builder_messages[1:][-10:]
        )
        return ("Diseña una especificación completa de una API REST usando esta conversación "
                "de requisitos. Interpreta las respuestas del usuario como requisitos y las "
                "preguntas o explicaciones del asistente como contexto. Completa detalles "
                "pendientes con valores sencillos y coherentes. Escribe en español.\n\n"
                f"Usuario (solicitud inicial): {initial}\n{rest}")[:10000]

    def _finish_builder_dialog(self) -> None:
        prompt = self._dialog_generation_prompt()
        if not prompt:
            self.say("Inicia un diálogo antes de crear la API.", "warning")
            return
        self.say("Creando y validando la especificación…")
        self.run(lambda: self.client.generate(prompt, None, self.provider.get()),
                 self._builder_api_done,
                 lock=[self.builder_send_button, self.builder_end_button, self.builder_restart_button],
                 fail=lambda _e: self.builder_end_button.configure(state="normal"))

    def _create_from_builder_prompt(self) -> None:
        prompt = get_text(self.builder_full_prompt).strip()
        if len(prompt) < 4:
            self.say("Escribe una descripción un poco más completa para la API.", "warning")
            return
        self.say("Creando y validando la especificación…")
        self.run(lambda: self.client.generate(prompt, None, self.provider.get()),
                 self._builder_api_done, lock=[self.builder_direct_button])

    def _builder_api_done(self, spec: dict) -> None:
        self.spec_id.set("")
        self._set_editor(spec)
        self.builder_result_title.configure(text=spec.get("name", "API generada"))
        self.builder_result_endpoints.configure(
            text=f"{len(spec.get('endpoints', []))} endpoints · {spec.get('base_path', '/api')} · revisa y guarda en el Generador")
        set_text(self.builder_result_json, json.dumps(spec, indent=2, ensure_ascii=False))
        self._show_builder_stage("result")
        self.say("API lista para revisar. Aún no está guardada en tu biblioteca.", "success")

    def _reset_builder(self) -> None:
        self.builder_messages = []
        set_text(self.builder_chat_prompt, "")
        set_text(self.builder_full_prompt, "")
        set_text(self.builder_answer, "")
        set_text(self.builder_transcript, "")
        set_text(self.builder_result_json, "")
        self.builder_retry_button.configure(state="disabled")
        self._show_builder_stage("start")
        self.say("Diseño nuevo. Elige un prompt completo o empieza el diálogo.")

    # ----------------------------------------------------------------- library
    def _build_library(self) -> None:
        body = self._page("library")
        body.rowconfigure(2, weight=1)
        body.columnconfigure(0, weight=1)
        head = ttk.Frame(body)
        head.grid(row=0, column=0, sticky="ew")
        self._heading(head, "Biblioteca", "Tus especificaciones", "El historial conserva cada versión guardada.")
        bar = ttk.Frame(body)
        bar.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        ttk.Entry(bar, textvariable=self.search, width=28).pack(side="left")
        ttk.Label(bar, text="Filtrar por nombre o ID", bootstyle="secondary").pack(side="left", padx=8)
        self.search.trace_add("write", lambda *_: self._filter_specs())
        for text, cmd, style in [("Nueva", self.new_and_open, "secondary-outline"),
                                 ("Actualizar", lambda: self.load_specs(), "secondary-outline")]:
            ttk.Button(bar, text=text, command=cmd, bootstyle=style).pack(side="right", padx=(6, 0))
        frame, self.spec_tree = make_tree(body, [("name", "Nombre", 260, True), ("v", "Versión", 80, False),
                                                 ("date", "Actualizada", 110, False), ("id", "ID", 300, True)],
                                          height=12)
        frame.grid(row=2, column=0, sticky="nsew")
        self.spec_tree.bind("<Double-1>", lambda e: self.edit_selected())
        actions = ttk.Frame(body)
        actions.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        ttk.Button(actions, text="Editar", bootstyle="primary", command=self.edit_selected).pack(side="left")
        ttk.Button(actions, text="Historial", bootstyle="secondary-outline",
                   command=self.show_history).pack(side="left", padx=6)
        ttk.Button(actions, text="Borrar", bootstyle="danger-outline", command=self.delete_selected).pack(side="left")
        self._spec_items: list[dict] = []

    def new_and_open(self) -> None:
        self.new_spec()
        self.show("studio")

    def load_specs(self) -> None:
        def done(data: dict) -> None:
            self._spec_items = data["items"]
            self._filter_specs()
            self.say(f"{data['total']} especificaciones guardadas")

        self.run(lambda: self.client.list_specs(1, 100), done)

    def _filter_specs(self) -> None:
        needle = self.search.get().strip().lower()
        items = [x for x in self._spec_items
                 if needle in x["especificacion"]["name"].lower() or needle in x["id"].lower()]
        fill_tree(self.spec_tree, [(x["especificacion"]["name"], f"v{x['current_version']}",
                                    x["updated_at"][:10], x["id"]) for x in items],
                  iids=[x["id"] for x in items])

    def _selected(self, tree, what: str) -> str | None:
        picked = tree.selection()
        if not picked:
            self.say(f"Selecciona {what} de la lista.", "warning")
            return None
        return picked[0]

    def edit_selected(self) -> None:
        sid = self._selected(self.spec_tree, "una especificación")
        if sid:
            self.load_spec(sid)

    def delete_selected(self) -> None:
        sid = self._selected(self.spec_tree, "una especificación")
        if not sid or not messagebox.askyesno("Borrar especificación",
                                              "¿Borrar esta especificación? El historial de versiones se conserva.",
                                              parent=self):
            return

        def done(_r) -> None:
            if self.spec_id.get() == sid:
                self.spec_id.set("")
            self.say("Especificación eliminada.", "success")
            self.load_specs()

        self.run(lambda: self.client.delete_spec(sid), done)

    def show_history(self) -> None:
        sid = self._selected(self.spec_tree, "una especificación")
        if not sid:
            return

        def done(versions: list[dict]) -> None:
            win = ttk.Toplevel(title="Historial de versiones", size=(420, 340), transient=self)
            frame, tree = make_tree(win, [("v", "Versión", 90, False), ("d", "Fecha", 260, True)], height=8)
            frame.pack(fill="both", expand=True, padx=14, pady=14)
            fill_tree(tree, [(f"v{v['version']}", v["created_at"][:19].replace("T", " ")) for v in versions],
                      iids=[str(v["version"]) for v in versions])

            def restore() -> None:
                picked = tree.selection()
                if not picked:
                    return
                win.destroy()
                self.run(lambda: self.client.restore_version(sid, int(picked[0])),
                         lambda r: (self.say(f"Restaurada como versión {r['current_version']}.", "success"),
                                    self.load_specs()))

            ttk.Button(win, text="Restaurar como nueva versión", bootstyle="primary",
                       command=restore).pack(pady=(0, 14))

        self.run(lambda: self.client.list_versions(sid), done)

    # -------------------------------------------------------------------- apis
    def _build_apis(self) -> None:
        body = self._page("apis")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(3, weight=1)
        head = ttk.Frame(body)
        head.grid(row=0, column=0, sticky="ew")
        self._heading(head, "APIs / Preview", "Revisa tus APIs antes de publicarlas.",
                      "La previsualización muestra el contrato y ejemplos. No ejecuta código generado ni persiste datos. "
                      "El despliegue público requiere infraestructura aislada y no está configurado.")
        bar = ttk.Frame(body)
        bar.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        ttk.Button(bar, text="Actualizar", bootstyle="secondary-outline", command=self.load_apis).pack(side="right")
        ttk.Button(bar, text="Visualizar API", bootstyle="primary", command=self.view_api).pack(side="left")
        ttk.Button(bar, text="Eliminar", bootstyle="danger-outline", command=self.delete_api).pack(side="left", padx=6)
        frame, self.api_tree = make_tree(body, [("name", "Nombre", 220, True), ("st", "Estado", 130, False),
                                                ("id", "ID", 280, True), ("note", "Nota", 300, True)], height=5)
        frame.grid(row=2, column=0, sticky="ew")
        self.api_tree.bind("<Double-1>", lambda e: self.view_api())
        self.detail = ttk.Labelframe(body, text=" Vista de contrato ", padding=12)
        self.detail.grid(row=3, column=0, sticky="nsew", pady=(12, 0))
        self.detail.columnconfigure(0, weight=1)
        self.detail.rowconfigure(1, weight=1)
        self.detail.rowconfigure(2, weight=2)
        self.detail_title = ttk.Label(self.detail, text="Selecciona una API y pulsa «Visualizar API».",
                                      font=self.f(11))
        self.detail_title.grid(row=0, column=0, sticky="w", pady=(0, 6))
        eframe, self.api_endpoints = make_tree(self.detail, [("m", "Método", 80, False), ("p", "Ruta", 280, True),
                                                             ("s", "Resumen", 260, True)], height=4)
        eframe.grid(row=1, column=0, sticky="nsew")
        jframe, self.api_json = make_text(self.detail, mono=True, dark=True, readonly=True, height=8, wrap="none")
        jframe.grid(row=2, column=0, sticky="nsew", pady=(8, 0))

    def load_apis(self) -> None:
        def done(records: list[dict]) -> None:
            self._api_rows = {r["id"]: r for r in records}
            fill_tree(self.api_tree, [(r["name"], status_label(r["status"]), r["id"], r["note"]) for r in records],
                      iids=[r["id"] for r in records])
            self.say(f"{len(records)} APIs preparadas")
            if not records:
                self.detail_title.configure(text="Aún no hay vistas preparadas. Guarda una especificación y pulsa "
                                                 "«Preparar preview» en el Generador.")

        self.run(self.client.list_apis, done)

    def view_api(self) -> None:
        api_id = self._selected(self.api_tree, "una API")
        if not api_id:
            return

        def done(data: dict) -> None:
            endpoints = data["respuesta"]["endpoints"]
            name = self._api_rows.get(api_id, {}).get("name", "API")
            self.detail_title.configure(text=f"{name} · simulación local")
            fill_tree(self.api_endpoints, [(e["method"], e["path"], e["summary"]) for e in endpoints])
            set_text(self.api_json, json.dumps(data, indent=2, ensure_ascii=False))
            self.say(f"Mostrando {len(endpoints)} endpoints de {name}.")

        self.run(lambda: self.client.preview_api(api_id), done)

    def delete_api(self) -> None:
        api_id = self._selected(self.api_tree, "una API")
        if not api_id or not messagebox.askyesno("Eliminar API", "¿Eliminar este registro de API?", parent=self):
            return

        def done(_r) -> None:
            fill_tree(self.api_endpoints, [])
            set_text(self.api_json, "")
            self.say("API eliminada.", "success")
            self.load_apis()

        self.run(lambda: self.client.delete_api(api_id), done)

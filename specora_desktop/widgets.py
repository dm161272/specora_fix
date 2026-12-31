"""Small reusable Tk/ttkbootstrap building blocks."""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont

import ttkbootstrap as ttk


class ScrollFrame(ttk.Frame):
    """Vertically scrollable frame whose body always matches the visible width."""

    def __init__(self, parent) -> None:
        super().__init__(parent)
        bg = ttk.Style().lookup("TFrame", "background") or "#f5f7fa"
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0, background=bg)
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vbar.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.vbar.grid(row=0, column=1, sticky="ns")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.body = ttk.Frame(self.canvas)
        self._win = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.bind_all(seq, self._on_wheel, add="+")

    def _inside(self, event) -> bool:
        widget = self.winfo_containing(event.x_root, event.y_root)
        while widget is not None:
            if widget is self:
                return True
            widget = widget.master
        return False

    def _on_wheel(self, event) -> None:
        if not self.winfo_ismapped() or not self._inside(event):
            return
        if getattr(event.widget, "winfo_class", lambda: "")() in {"Text", "Treeview", "TCombobox"}:
            return  # those scroll themselves
        if self.body.winfo_reqheight() <= self.canvas.winfo_height():
            return
        up = event.num == 4 or getattr(event, "delta", 0) > 0
        self.canvas.yview_scroll(-3 if up else 3, "units")


def reflow(container, widgets, breakpoint: int, weights: tuple[int, ...] | None = None) -> None:
    """Lay widgets out side by side, or stacked when the container is narrower than breakpoint."""
    state = {"stacked": None}
    weights = weights or tuple(1 for _ in widgets)

    def apply(_event=None) -> None:
        stacked = container.winfo_width() < breakpoint
        if stacked == state["stacked"]:
            return
        state["stacked"] = stacked
        for index in range(len(widgets)):
            container.columnconfigure(index, weight=0)
        for index, widget in enumerate(widgets):
            widget.grid_forget()
            if stacked:
                widget.grid(row=index, column=0, sticky="nsew", pady=(0, 12))
            else:
                widget.grid(row=0, column=index, sticky="nsew",
                            padx=(0, 12) if index < len(widgets) - 1 else 0)
        if stacked:
            container.columnconfigure(0, weight=1)
        else:
            for index, weight in enumerate(weights):
                container.columnconfigure(index, weight=weight)

    container.bind("<Configure>", apply)


def make_text(parent, *, mono=False, dark=False, readonly=False, height=10, wrap="word"):
    """Return (frame, text): a Text with scrollbars. `wrap="none"` adds a horizontal bar."""
    frame = ttk.Frame(parent)
    opts = dict(height=height, wrap=wrap, relief="flat", borderwidth=0, padx=10, pady=8, undo=True,
                font=tkfont.nametofont("TkFixedFont" if mono else "TkDefaultFont"))
    if dark:
        opts.update(background="#111827", foreground="#dce8ff", insertbackground="#ffffff",
                    selectbackground="#3b3fb8", selectforeground="#ffffff")
    else:
        opts.update(background="#ffffff", foreground="#172132", highlightthickness=1,
                    highlightbackground="#dce1e9", highlightcolor="#5856d6")
    text = tk.Text(frame, **opts)
    ybar = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
    text.configure(yscrollcommand=ybar.set)
    text.grid(row=0, column=0, sticky="nsew")
    ybar.grid(row=0, column=1, sticky="ns")
    if wrap == "none":
        xbar = ttk.Scrollbar(frame, orient="horizontal", command=text.xview)
        text.configure(xscrollcommand=xbar.set)
        xbar.grid(row=1, column=0, sticky="ew")
    frame.columnconfigure(0, weight=1)
    frame.rowconfigure(0, weight=1)
    if readonly:
        text.configure(state="disabled")
    return frame, text


def set_text(text: tk.Text, value: str) -> None:
    state = str(text.cget("state"))
    text.configure(state="normal")
    text.delete("1.0", "end")
    text.insert("1.0", value)
    text.edit_reset()
    text.configure(state=state)


def get_text(text: tk.Text) -> str:
    return text.get("1.0", "end-1c")


def make_tree(parent, columns: list[tuple[str, str, int, bool]], height: int = 6):
    """columns: (id, heading, width, stretch). Returns (frame, tree)."""
    frame = ttk.Frame(parent)
    tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show="headings",
                        height=height, selectmode="browse")
    tree._specora_headings = {ident: heading for ident, heading, _width, _stretch in columns}
    for ident, heading, width, stretch in columns:
        tree.heading(ident, text=heading, anchor="w")
        tree.column(ident, width=width, minwidth=60, stretch=stretch, anchor="w")
    ybar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=ybar.set)
    tree.grid(row=0, column=0, sticky="nsew")
    ybar.grid(row=0, column=1, sticky="ns")
    frame.columnconfigure(0, weight=1)
    frame.rowconfigure(0, weight=1)
    return frame, tree


def fill_tree(tree, rows: list[tuple], iids: list[str] | None = None) -> None:
    tree.delete(*tree.get_children())
    for index, row in enumerate(rows):
        tree.insert("", "end", iid=iids[index] if iids else None, values=row)

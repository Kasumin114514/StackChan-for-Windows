"""Shared appearance and layout for the StackChan control dashboard."""

import tkinter as tk
from tkinter import ttk


BACKGROUND = "#f5f3eb"
SIDEBAR = "#eeebdf"
PAPER = "#fffdf7"
INK = "#272820"
MUTED = "#605f53"
BORDER = "#dbd7c7"
YELLOW = "#eed274"
MINT = "#d3e6d6"
LILAC = "#e2dcf4"
FONT = "Yu Gothic UI"
SECTION_COLORS = {
    "face": ("#1a503c", "#d9ebdf"),
    "speech": ("#773b28", "#f3dfd4"),
    "neck": ("#614704", "#f7e7ac"),
    "camera": ("#4b3067", "#e8def3"),
}


def configure_theme(window):
    style = ttk.Style(window)
    style.theme_use("clam")
    style.configure(".", font=(FONT, 10), foreground=INK,
                    background=BACKGROUND, bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER)
    for name, color in (("Paper", PAPER), ("Sidebar", SIDEBAR)):
        style.configure(f"{name}.TFrame", background=color)
        style.configure(f"{name}.TLabel", background=color)
    style.configure("Card.TFrame", background=PAPER, borderwidth=1, relief="solid")
    style.configure("Hero.TFrame", background="#f9f0d4", borderwidth=1, relief="solid")
    style.configure("Hero.TLabel", background="#f9f0d4")
    style.configure("Title.TLabel", font=(FONT, 23, "bold"))
    style.configure("Title.Hero.TLabel", font=(FONT, 29, "bold"))
    style.configure("Heading.TLabel", font=(FONT, 13, "bold"))
    style.configure("Heading.Paper.TLabel", font=(FONT, 13, "bold"))
    style.configure("Brand.Sidebar.TLabel", font=("Segoe UI", 14, "bold"))
    style.configure("Muted.TLabel", foreground=MUTED)
    style.configure("Muted.Paper.TLabel", foreground=MUTED)
    for section, (foreground, background) in SECTION_COLORS.items():
        style.configure(f"{section}.Sidebar.TLabel", foreground=foreground, background=background,
                        font=(FONT, 11, "bold"), padding=(12, 4))
    style.configure("Muted.Hero.TLabel", foreground=MUTED)
    style.configure("Volume.Paper.TLabel", font=("Segoe UI", 28, "bold"))
    style.configure("TButton", background=PAPER, padding=(12, 7), focusthickness=1)
    style.map("TButton", background=[("disabled", "#edeae0"), ("pressed", "#e6e2d6"), ("active", "#f0ece1")],
              foreground=[("disabled", "#77756b")])
    style.configure("Primary.TButton", background=YELLOW, font=(FONT, 10, "bold"))
    style.map("Primary.TButton", background=[("disabled", "#edeae0"), ("pressed", "#d3ad41"), ("active", "#f5de90")])
    style.configure("Nav.TButton", background=SIDEBAR, bordercolor=SIDEBAR, relief="flat",
                    anchor="w", padding=(12, 9))
    style.map("Nav.TButton",
              background=[("selected", INK), ("pressed", "#d9d4c6"), ("active", "#e4dfd3")],
              foreground=[("selected", PAPER)], bordercolor=[("selected", INK), ("focus", MUTED)],
              focuscolor=[("selected", PAPER)])
    style.configure("TCombobox", padding=(8, 5), fieldbackground=PAPER, selectbackground=PAPER, selectforeground=INK)
    style.map("TCombobox", fieldbackground=[("readonly", PAPER)])
    style.configure("Horizontal.TScale", background=PAPER, troughcolor="#e5e0d1")
    return style


class ViewStack(ttk.Frame):
    """A single visible page with navigation outside the page area."""

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.pages = {}
        self.current = None
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

    def add(self, page, *, text):
        self.pages[text] = page

    def show(self, name):
        if self.current:
            self.pages[self.current].grid_remove()
        self.pages[name].grid(row=0, column=0, sticky="nsew")
        self.current = name


def card(parent, *, padding=18):
    return ttk.Frame(parent, style="Card.TFrame", padding=padding)


def page_heading(parent, title, detail):
    ttk.Label(parent, text=title, style="Title.TLabel").pack(anchor="w")
    ttk.Label(parent, text=detail, style="Muted.TLabel").pack(anchor="w", pady=(3, 16))


def tool_icon(parent, kind, color, surroundings=PAPER):
    icon = tk.Canvas(parent, width=36, height=36, background=surroundings, highlightthickness=0)
    icon.create_rectangle(0, 0, 36, 36, fill=color, outline="")
    if kind == "face":
        icon.create_rectangle(8, 9, 28, 27, outline=INK, width=2)
        icon.create_line(13, 15, 13, 19, fill=INK, width=2)
        icon.create_line(23, 15, 23, 19, fill=INK, width=2)
        icon.create_arc(14, 16, 22, 23, start=195, extent=150, style="arc", outline=INK, width=2)
    elif kind == "neck":
        icon.create_line(18, 8, 18, 28, fill=INK, width=2)
        icon.create_line(8, 18, 28, 18, fill=INK, width=2)
        for points in ((14, 12, 18, 8, 22, 12), (14, 24, 18, 28, 22, 24),
                       (12, 14, 8, 18, 12, 22), (24, 14, 28, 18, 24, 22)):
            icon.create_line(*points, fill=INK, width=2)
    elif kind == "speech":
        icon.create_rectangle(8, 8, 28, 24, outline=INK, width=2)
        icon.create_line(12, 24, 12, 29, 18, 24, fill=INK, width=2)
        icon.create_line(13, 14, 23, 14, fill=INK, width=2)
        icon.create_line(13, 19, 21, 19, fill=INK, width=2)
    else:
        icon.create_line(14, 9, 9, 9, 9, 14, fill=INK, width=2)
        icon.create_line(22, 9, 27, 9, 27, 14, fill=INK, width=2)
        icon.create_line(9, 22, 9, 27, 14, 27, fill=INK, width=2)
        icon.create_line(27, 22, 27, 27, 22, 27, fill=INK, width=2)
        icon.create_oval(15, 15, 21, 21, outline=INK, width=2)
    return icon


def draw_robot(canvas, event):
    """Draw an upright StackChan in the available space in the home banner."""
    scale = min(event.width / 284, event.height / 210)
    origin_x = (event.width - 284 * scale) / 2
    origin_y = (event.height - 210 * scale) / 2

    def points(*coords):
        return [offset + value * scale for offset, value in
                zip((origin_x, origin_y) * (len(coords) // 2), coords)]

    def oval(coords, color):
        canvas.create_oval(*points(*coords), fill=color, outline="")

    def line(coords, color, width=2):
        canvas.create_line(*points(*coords), fill=color, width=max(1, width * scale), capstyle="round")

    def rounded(x1, y1, x2, y2, radius, color):
        canvas.create_polygon(*points(x1 + radius, y1, x2 - radius, y1, x2, y1,
                                      x2, y1 + radius, x2, y2 - radius, x2, y2,
                                      x2 - radius, y2, x1 + radius, y2, x1, y2,
                                      x1, y2 - radius, x1, y1 + radius, x1, y1),
                              smooth=True, splinesteps=16, fill=color)

    canvas.delete("all")
    for x in range(30, 262, 19):
        for y in range(17, 202, 19):
            oval((x, y, x + 2, y + 2), "#ded2aa")
    oval((57, 172, 241, 195), "#e6d7ad")
    rounded(79, 155, 214, 185, 10, "#b69c57")
    rounded(73, 150, 208, 179, 10, "#efca66")
    rounded(118, 125, 171, 157, 5, "#b49b61")
    rounded(66, 40, 226, 138, 17, "#b69c57")
    rounded(60, 34, 220, 132, 17, INK)
    rounded(68, 42, 212, 124, 12, "#373930")
    rounded(75, 48, 205, 118, 10, MINT)
    oval((100, 68, 120, 88), INK)
    oval((161, 68, 181, 88), INK)
    oval((134, 97, 146, 102), INK)
    line((234, 57, 252, 57), "#ac8240")
    line((243, 48, 243, 66), "#ac8240")
    line((44, 108, 54, 108), "#ac8240")
    line((49, 103, 49, 113), "#ac8240")

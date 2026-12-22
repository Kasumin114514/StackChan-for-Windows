"""Face picker, local previews and per-user favorite looks for the desktop app."""
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import random
import tkinter as tk
from tkinter import ttk

import dashboard as ui
from avatar_faces import BASIC_PAGES, COLORS, GROUPS, INTERVAL, NATIVE, PRESETS, SEQUENCE, Style, render
from basic_faces import EXTRA
from PIL import ImageTk

FAVORITES = "★ 保存"
FAVORITE_FILE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "StackChan" / "avatar-favorites.json"


def read_favorites(path):
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
        return [Style(**item) for item in rows[:6]] if isinstance(rows, list) else []
    except (OSError, TypeError, ValueError, KeyError):
        return []


class FaceGallery:
    def __init__(self, views, robot):
        self.robot = robot
        self.page = page = ttk.Frame(views)
        views.add(page, text="表情・音量")
        self.look = Style.preset("grin")
        self.group = "基本"
        self.basic_group = "ごきげん"
        self.expanded = False
        self.recent = {}
        self.favorites = read_favorites(FAVORITE_FILE)
        self.live = tk.BooleanVar(page, False)
        self.motion = tk.BooleanVar(page, True)
        self.title = tk.StringVar(page)
        self.tip = tk.StringVar(page)
        self.tick = 0
        self.timer = self.pending = self.redraw = None
        self.preview_cache = {}
        self.busy = False
        self.mount_header(page)
        self.mount_footer(page)
        self.basic_bar = ttk.Frame(page)
        self.basic_tabs = {}
        style = ttk.Style(page)
        style.configure("Basics.TButton", font=(ui.FONT, 10, "bold"), padding=(2, 3))
        style.map("Basics.TButton", background=[("selected", ui.MINT), ("active", ui.YELLOW)],
                  foreground=[("selected", "#164636")], bordercolor=[("selected", "#669b81")])
        for i, name in enumerate(BASIC_PAGES):
            self.basic_bar.columnconfigure(i, weight=1, uniform="basic")
            b = ttk.Button(self.basic_bar, text=name, style="Basics.TButton", width=1,
                           command=lambda name=name: self.show_basics(name))
            b.grid(row=0, column=i, sticky="ew", padx=(0, 3))
            self.basic_tabs[name] = b
        self.basic_bar.pack(fill="x", pady=(6, 0))
        self.body = body = ttk.Frame(page)
        body.pack(fill="both", expand=True, pady=(9, 10))
        body.columnconfigure(0, weight=57, uniform="face")
        body.columnconfigure(1, weight=43, uniform="face")
        body.rowconfigure(0, weight=1)
        self.tiles = ttk.Frame(body)
        self.tiles.grid(row=0, column=0, sticky="nsew", padx=(0, 9))
        for j in range(3):
            self.tiles.columnconfigure(j, weight=1, uniform="tile")
        for i in (0, 1):
            self.tiles.rowconfigure(i, weight=1, uniform="row")
        self.buttons = []
        for i in range(6):
            b = tk.Button(self.tiles, relief="flat", bd=0, compound="top", anchor="center",
                          highlightthickness=1, highlightcolor=ui.INK, cursor="hand2", padx=0, pady=0,
                          font=(ui.FONT, 10, "bold"), command=lambda i=i: self.pick(i))
            b.grid(row=i//3, column=i%3, sticky="nsew", padx=3, pady=3)
            self.buttons.append(b)
        self.tiles.grid_propagate(False)
        self.tiles.bind("<Configure>", self.layout)
        self.mount_preview(body)
        self.select(self.look, send=False)
        self.page.bind("<Map>", self.start)
        self.page.bind("<Unmap>", self.pause)

    def mount_header(self, page):
        header = ttk.Frame(page)
        header.pack(fill="x", pady=(0, 9))
        ttk.Label(header, text="表情・音量", style="Title.TLabel").pack(side="left")
        ttk.Label(header, textvariable=self.robot.volume_text, width=5, anchor="e").pack(side="right")
        self.robot.volume_slider = ttk.Scale(header, from_=0, to=100, variable=self.robot.volume,
                                             command=self.robot.volume_changed, length=115)
        self.robot.volume_slider.pack(side="right", padx=(4, 0))
        ttk.Label(header, text="音量", style="Heading.TLabel").pack(side="right")
        bar = ttk.Frame(page)
        bar.pack(fill="x")
        self.tabs = {}
        style = ttk.Style(page)
        style.configure("Face.TButton", font=(ui.FONT, 10, "bold"), padding=(3, 6))
        style.map("Face.TButton", background=[("selected", ui.INK), ("active", ui.MINT)],
                  foreground=[("selected", ui.PAPER)])
        for n, name in enumerate((*GROUPS, FAVORITES)):
            bar.columnconfigure(n, weight=1)
            b = ttk.Button(bar, text=name, style="Face.TButton", width=1,
                           command=lambda name=name: self.switch(name))
            b.grid(row=0, column=n, sticky="ew", padx=(0, 3))
            self.tabs[name] = b
        ttk.Button(bar, text="おまかせ", style="Face.TButton", width=8, command=self.shuffle).grid(
            row=0, column=len(self.tabs), sticky="ew")

    def mount_footer(self, page):
        bottom = ttk.Frame(page)
        bottom.pack(side="bottom", fill="x")
        self.live_check = ttk.Checkbutton(bottom, text="自動送信", variable=self.live, command=self.auto_changed)
        self.live_check.pack(side="left")
        self.apply = ttk.Button(bottom, text="本体に送る", command=self.send, style="Primary.TButton", width=13)
        self.apply.pack(side="right")
        self.reset = ttk.Button(bottom, text="表情をリセット", command=self.reset_face, width=13)
        self.reset.pack(side="right", padx=(0, 8))
        ttk.Label(page, textvariable=self.tip, style="Muted.TLabel", anchor="w").pack(
            side="bottom", fill="x", pady=(5, 8))
        edits = ui.card(page, padding=(12, 7))
        edits.pack(side="bottom", fill="x")
        self.sliders = []
        self.values = []
        for j, name in enumerate(("左目", "右目", "口")):
            edits.columnconfigure(j, weight=1, uniform="ratio")
            cell = ttk.Frame(edits, style="Paper.TFrame")
            cell.grid(row=0, column=j, sticky="ew", padx=(0 if j == 0 else 12, 0))
            top = ttk.Frame(cell, style="Paper.TFrame")
            top.pack(fill="x")
            ttk.Label(top, text=name+"の開き", style="Paper.TLabel").pack(side="left")
            value = tk.StringVar(page)
            self.values.append(value)
            ttk.Label(top, textvariable=value, style="Muted.Paper.TLabel", width=5, anchor="e").pack(side="right")
            s = ttk.Scale(cell, from_=0, to=100, length=60, command=self.edit)
            s.pack(fill="x", pady=(3, 0))
            self.sliders.append(s)

    def mount_preview(self, parent):
        panel = ui.card(parent, padding=10)
        panel.grid(row=0, column=1, sticky="nsew", pady=3)
        panel.grid_propagate(False)
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(1, weight=1)
        top = ttk.Frame(panel, style="Paper.TFrame")
        top.grid(row=0, column=0, sticky="ew", pady=(0, 5))
        self.star = tk.Button(top, text="☆", font=("Yu Gothic UI", 14, "bold"), bd=0, padx=5, pady=0,
                              background=ui.PAPER, activebackground=ui.YELLOW, cursor="hand2",
                              command=self.toggle_favorite)
        self.star.pack(side="right")
        ttk.Label(top, textvariable=self.title, style="Heading.Paper.TLabel").pack(side="left")
        self.screen = tk.Canvas(panel, width=1, height=1, background=ui.PAPER, highlightthickness=0)
        self.screen.grid(row=1, column=0, sticky="nsew")
        self.screen.bind("<Configure>", self.layout)
        tools = ttk.Frame(panel, style="Paper.TFrame")
        tools.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        ttk.Style(parent).configure("Paper.TCheckbutton", background=ui.PAPER)
        self.animate = ttk.Checkbutton(tools, text="動き", variable=self.motion, command=self.edit,
                                       style="Paper.TCheckbutton", padding=1)
        self.animate.pack(side="right")
        self.palette = ttk.Combobox(tools, state="readonly", values=list(COLORS), width=6)
        self.palette.pack(side="left", fill="x", expand=True, padx=(0, 3))
        self.palette.bind("<<ComboboxSelected>>", self.edit)

    def layout(self, _event=None):
        if self.redraw is not None:
            self.page.after_cancel(self.redraw)
        self.redraw = self.page.after(45, self.paint_all)

    def paint_all(self):
        self.redraw = None
        self.preview_cache.clear()
        self.draw_tiles()
        self.preview()

    def start(self, _event=None):
        self.layout()
        if self.timer is None:
            self.timer = self.page.after(INTERVAL, self.advance)

    def pause(self, _event=None):
        if self.timer is not None:
            self.page.after_cancel(self.timer)
            self.timer = None
        self.cancel_auto()

    def advance(self):
        self.timer = None
        if not self.page.winfo_ismapped():
            return
        if self.look.animate or self.look.key in EXTRA:
            old = SEQUENCE[self.tick]
            self.tick = (self.tick+1) % len(SEQUENCE)
            if SEQUENCE[self.tick] != old:
                self.preview()
        self.timer = self.page.after(INTERVAL, self.advance)

    def preview(self):
        w, h = self.screen.winfo_width(), self.screen.winfo_height()
        r = min(w//4, h//3)
        if r < 4:
            return
        phase = SEQUENCE[self.tick] if self.look.animate or self.look.key in EXTRA else 0
        if phase not in self.preview_cache:
            self.preview_cache[phase] = ImageTk.PhotoImage(
                render(self.look, phase).resize((4*r, 3*r)), master=self.page)
        self.screen.delete("all")
        self.screen.create_image(w//2, h//2, image=self.preview_cache[phase])

    def choices(self):
        if self.group == FAVORITES:
            return self.favorites
        rows = BASIC_PAGES[self.basic_group] if self.group == "基本" else GROUPS[self.group]
        return [Style.preset(row[0]) for row in rows]

    def draw_tiles(self):
        if self.group == "基本":
            if not self.basic_bar.winfo_manager():
                self.basic_bar.pack(before=self.body, fill="x", pady=(6, 0))
            for name, b in self.basic_tabs.items():
                b.state(["selected"] if self.basic_group == name else ["!selected"])
        elif self.basic_bar.winfo_manager():
            self.basic_bar.pack_forget()
        for group, tab in self.tabs.items():
            tab.state(["selected"] if self.group == group else ["!selected"])
        options = self.choices()
        tw = self.tiles.winfo_width()//3
        th = self.tiles.winfo_height()//2
        r = max(4, min((tw-17)//4, (th-40)//3))
        for i, b in enumerate(self.buttons):
            if i >= len(options):
                b.configure(text="＋ 保存", image="", background=ui.PAPER, fg=ui.MUTED,
                            activebackground=ui.MINT, highlightbackground=ui.BORDER, takefocus=True)
                b.photo = None
                continue
            opt = options[i]
            selected = (opt == self.look if self.group == FAVORITES else opt.key == self.look.key)
            if getattr(b, "stamp", None) != (opt, r) or b.photo is None:
                b.photo = ImageTk.PhotoImage(render(opt).resize((4*r, 3*r)), master=self.page)
                b.stamp = (opt, r)
            b.configure(text=opt.name, image=b.photo, background=ui.YELLOW if selected else ui.PAPER,
                        fg=ui.INK, activebackground="#f9eab4", highlightbackground="#a98928" if selected else ui.BORDER)

    def pick(self, i):
        options = self.choices()
        if i < len(options):
            self.select(options[i])
        elif self.look not in self.favorites:
            self.toggle_favorite()
        else:
            self.tip.set("この表情は保存済みです。別の表情を選び、☆で保存できます。")

    def show_basics(self, name):
        self.basic_group = name
        self.switch("基本")

    def switch(self, name):
        self.group = name
        options = self.choices()
        if options:
            if name == FAVORITES:
                current = self.look if self.look in options else options[0]
            else:
                page = self.basic_group if name == "基本" else name
                current = self.recent.get(page, options[0])
            # Merely browsing categories does not trigger a USB command.
            self.select(current, send=False)
        else:
            self.draw_tiles()
            self.hint()

    def shuffle(self):
        basic = self.group == "基本" or (self.group == FAVORITES and self.look.native)
        pool = [k for k in PRESETS if (k in NATIVE) == basic and k != self.look.key]
        if self.robot.ready and not self.expanded:
            pool = [k for k in pool if k not in EXTRA]
        key = random.choice(pool)
        self.group = next(g for g, rows in GROUPS.items() if any(row[0] == key for row in rows))
        if basic:
            self.basic_group = next(n for n, rows in BASIC_PAGES.items() if any(r[0] == key for r in rows))
        self.select(Style.preset(key))

    def select(self, style, send=True):
        self.busy = True
        try:
            self.look = style
            self.title.set(style.name)
            self.motion.set(style.animate or style.key in EXTRA)
            self.animate.state(["disabled"] if style.native else ["!disabled"])
            self.palette.set(style.color or "標準色")
            self.palette.configure(state="disabled" if style.native else "readonly")
            for s, v in zip(self.sliders, style.ratios):
                s.set(v)
        finally:
            self.busy = False
        if self.tiles.winfo_width() > 1:
            self.draw_tiles()
        self.changed(send)

    def edit(self, _event=None):
        if self.busy:
            return
        values = [round(s.get()) for s in self.sliders]
        if self.look.native:
            self.look = replace(self.look, left=values[0], right=values[1], mouth=values[2])
        else:
            self.look = Style(self.look.key, self.palette.get(), *values, self.motion.get())
        self.changed()
        if self.group == FAVORITES:
            self.draw_tiles()

    def changed(self, send=True):
        if self.group != FAVORITES:
            self.recent[self.basic_group if self.group == "基本" else self.group] = self.look
        self.tick = 0
        self.preview_cache.clear()
        for var, v in zip(self.values, self.look.ratios):
            var.set(f"{v}%")
        self.star.configure(text="★" if self.look in self.favorites else "☆",
                            fg="#93640a" if self.look in self.favorites else ui.INK)
        self.preview()
        self.sync_send()
        self.hint()
        self.cancel_auto()
        if send and self.live.get() and self.robot.ready:
            self.pending = self.page.after(240, self.send)

    def hint(self):
        if self.group == FAVORITES and not self.favorites:
            self.tip.set("右上の☆で今の表情を保存できます。最大6件です。")
        elif self.look.key in EXTRA:
            if self.robot.ready and not self.expanded:
                self.tip.set("この基本表情には本体の更新が必要です。現在は「定番」を使えます。")
            else:
                self.tip.set("口パクと自動まばたきに対応。目の開きは左右別々に調整できます。")
        elif self.look.native:
            self.tip.set("定番の6種類は口パク対応。目は0%で閉じ、1%以上で開きます。")
        else:
            self.tip.set(("☆で保存できます。" if self.robot.ready else "未接続でも試せます。") +
                         "発話に合わせて口を動かすには「基本」を選びます。")

    def toggle_favorite(self):
        updated = self.favorites.copy()
        removing = self.look in updated
        if removing:
            updated.remove(self.look)
        elif len(updated) >= 6:
            self.tip.set("保存は6件までです。「★ 保存」で不要な表情を選び、★を押して外せます。")
            return
        else:
            updated.append(self.look)
        try:
            FAVORITE_FILE.parent.mkdir(parents=True, exist_ok=True)
            tmp = FAVORITE_FILE.with_suffix(".json.tmp")
            tmp.write_text(json.dumps([asdict(v) for v in updated], ensure_ascii=False), encoding="utf-8")
            tmp.replace(FAVORITE_FILE)
        except OSError:
            self.tip.set("お気に入りを保存できません。保存先の空き容量と権限をご確認ください。")
            return
        self.favorites = updated
        self.star.configure(text="☆" if removing else "★", fg=ui.INK if removing else "#93640a")
        self.draw_tiles()
        self.tip.set("お気に入りから外しました。" if removing else f"「★ 保存」に登録しました。  {len(updated)} / 6 件")

    def cancel_auto(self):
        if self.pending is not None:
            self.page.after_cancel(self.pending)
            self.pending = None

    def auto_changed(self):
        self.cancel_auto()
        if self.live.get():
            self.send()

    def sync_send(self):
        available = self.robot.ready and (self.expanded or self.look.key not in EXTRA)
        for b in (self.live_check, self.apply):
            b.state(["!disabled"] if available else ["disabled"])
        if not available:
            self.live.set(False)

    def set_connected(self, connected):
        if not connected:
            self.expanded = False
        self.sync_send()
        if not connected:
            self.cancel_auto()
            self.live.set(False)
        self.hint()

    def send(self):
        self.cancel_auto()
        if self.look.key in EXTRA and not self.expanded:
            self.hint()
            return
        if self.robot.ready:
            self.robot.state.set(f"「{self.look.name}」を送信中…")
            self.robot.send("face", self.look)

    def reset_face(self):
        self.group = "基本"
        self.basic_group = "定番"
        self.select(Style.preset("neutral"), send=False)
        if self.robot.ready:
            self.robot.send("face", None)
        else:
            self.robot.state.set("プレビューを通常の表情に戻しました。")

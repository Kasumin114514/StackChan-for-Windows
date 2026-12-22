"""Momentary four-way pad shared by the walk tab and enlarged preview."""
from math import hypot
import tkinter as tk
from tkinter import ttk
import dashboard as ui
from walk_link import MOVES

DEAD = .23


def steering(x, y, previous=0):
    """Screen axes, up is forward. A small bias prevents jitter on diagonals."""
    distance = hypot(x, y)
    if distance <= DEAD or (not previous and distance < DEAD + .035):
        return 0, 0.
    diff = abs(x) - abs(y)
    horizontal = diff > 0
    if previous and abs(diff) < .09 * distance:
        horizontal = abs(previous) == 2
    if horizontal:
        return (2 if x > 0 else -2), 1.
    return (1 if y < 0 else -1), min(1., (distance-DEAD) / (.965-DEAD))


def pad_speed(rates, maximum, power):
    """Select an attainable value between the minimum and the slider setting."""
    choices = [v for v in rates if v <= maximum]
    return choices[round(max(0., min(power, 1.)) * (len(choices)-1))]


class DirectionPad:
    def __init__(self, parent, owner):
        self.owner = owner
        self.card = ui.card(parent, padding=(9, 7))
        self.x = self.y = 0.
        self.last = None
        header = ttk.Frame(self.card, style="Paper.TFrame")
        header.pack(fill="x")
        ttk.Label(header, text="操作パネル", style="Heading.Paper.TLabel").pack(side="left")
        self.badge = tk.Label(header, font=(ui.FONT, 9, "bold"), padx=6, pady=2, bd=0)
        self.badge.pack(side="right")
        self.tip = ttk.Label(self.card, style="Muted.Paper.TLabel", font=(ui.FONT, 9), anchor="center")
        self.tip.pack(side="bottom", fill="x")
        self.canvas = c = tk.Canvas(self.card, bg=ui.PAPER, width=1, height=1,
                                     highlightthickness=0, takefocus=False)
        c.pack(fill="both", expand=True, pady=2)
        c.bind("<Configure>", self.resize)
        c.bind("<ButtonPress-1>", self.down)
        c.bind("<B1-Motion>", self.move)
        for event in ("<Leave>", "<ButtonRelease-1>", "<Unmap>"):
            c.bind(event, self.up)
        for event in ("<MouseWheel>", "<Up>", "<Down>"):
            c.bind(event, self.adjust)

    def geometry(self):
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        return w / 2, h / 2, max(1, min(108, w / 2 - 38, h / 2 - 3))

    def resize(self, event):
        self.up()
        self.draw()

    def down(self, event):
        cx, cy, r = self.geometry()
        inside = hypot(event.x-cx, event.y-cy) <= r+3
        on_label = abs(event.y-cy) <= 12 and abs(event.x-cx) <= r+40
        if r >= 32 and (inside or on_label) and self.owner.start_pad(self):
            self.canvas.focus_set()
            self.move(event)
        return "break"

    def move(self, event):
        if self.owner.contact is not self:
            return "break"
        cx, cy, r = self.geometry()
        if not (0 <= event.x < 2*cx and 0 <= event.y < 2*cy):
            return self.up()
        self.x, self.y = (event.x-cx)/r, (event.y-cy)/r
        direction, power = steering(self.x, self.y, self.owner.pad_dir)
        self.owner.steer(direction, power)
        return "break"

    def up(self, event=None):
        if self.owner.contact is self:
            self.owner.stop_if_active()
        return "break"

    def adjust(self, event):
        o = self.owner
        if o.contact is self and abs(o.pad_dir) == 1:
            if event.keysym in ("Up", "Down"):
                o.step_speed(o.live, 1 if event.keysym == "Up" else -1)
            elif event.delta:
                o.step_speed(o.live, 5 if event.delta > 0 else -5)
        return "break"

    def draw(self):
        o, c = self.owner, self.canvas
        cx, cy, r = self.geometry()
        if r < 3:
            return
        active = o.contact is self
        enabled = active or o.pad_ready()
        turns = o.turns_ready()
        direction = o.pad_dir if active else 0
        blocked = abs(direction)==2 and not turns
        x, y = (self.x, self.y) if active else (0., 0.)
        badge = "実機" if o.live else "画面のみ"
        tip = "押したままドラッグ ・ 離すと停止"
        if not enabled:
            if o.live and not o.state:
                badge, tip = "未接続", "実機に接続すると操作できます"
            elif o.live and not o.arm.get():
                badge, tip = "ロック中", "装着を確認してチェックを入れてください"
            else:
                badge, tip = "操作中", "停止後に操作できます"
        elif blocked:
            badge, tip = "旋回未調整", "左右の操作には旋回調整が必要です"
        elif active:
            badge = MOVES[direction]
            if o.live and direction and o.holding != direction:
                badge = "切替中"
            elif abs(direction) == 1:
                badge += f"  {o.drive_speed()}" + (" %" if o.live else " rpm")
            tip = "中央で停止 ・ 外側ほど速く" if abs(direction) != 2 else "その場で旋回 ・ 離すと停止"
        elif not turns:
            tip = "上下にドラッグ ・ 旋回は調整後"
        key = (cx, cy, enabled, turns, direction, badge, tip, x, y)
        if key == self.last:
            return
        self.last = key
        self.badge.configure(text=badge, fg="#20543e" if enabled else ui.MUTED,
                             bg=ui.YELLOW if blocked else ui.MINT if enabled else ui.SIDEBAR)
        self.tip.configure(text=tip)
        c.configure(cursor="hand2" if enabled else "arrow")
        c.delete("all")
        for d, start, dx, dy in ((1,45,0,-1), (-1,225,0,1), (-2,135,-1,0), (2,-45,1,0)):
            ok = enabled and (abs(d)==1 or turns)
            chosen = d == direction and ok
            bg = "#94d7b0" if chosen else ("#e3f1e6" if abs(d)==1 else "#f8ebc6") if ok else "#f0efe9"
            fg = "#154e39" if chosen else ui.INK if ok else "#938f85"
            c.create_arc(cx-r,cy-r,cx+r,cy+r,start=start,extent=90,fill=bg,outline=ui.PAPER,width=2)
            if chosen and dx == 0:
                # The directional badge stays visible while the knob travels through this sector.
                continue
            if dx:
                # Curved arrows indicate a turn in place, not a side step.
                if not chosen:
                    ax, ay = cx+dx*.62*r, cy
                    length = min(13, r*.16)
                    c.create_line(ax-dx*length,ay+length,ax,ay-length*1.65,ax+dx*length,ay+length,
                                  smooth=True,width=2,fill=fg,arrow="last",arrowshape=(6,7,3))
                c.create_text(cx+dx*(r+19),cy,text=MOVES[d],fill=fg,font=(ui.FONT,9,"bold"))
            else:
                c.create_text(cx,cy+dy*r*.62,text=MOVES[d],fill=fg,font=(ui.FONT,10,"bold"))
                a=cy+dy*r*.84
                c.create_polygon(cx-5,a+dy*-2,cx,a+dy*3,cx+5,a+dy*-2,fill=fg)
        c.create_oval(cx-r,cy-r,cx+r,cy+r,outline=ui.BORDER)
        dz = r*DEAD
        c.create_oval(cx-dz,cy-dz,cx+dz,cy+dz,fill=ui.PAPER,outline="#acb7ab",width=1)
        k = r*.83/max(1.,hypot(x,y))
        tx, ty = cx+x*k, cy+y*k
        if active:
            c.create_line(cx,cy,tx,ty,fill="#347452" if not blocked else ui.MUTED,width=4)
        radius = min(14, r*.155)
        c.create_oval(tx-radius,ty-radius,tx+radius,ty+radius,fill=ui.INK if enabled else "#a4a497",
                      outline=ui.PAPER,width=2)
        c.create_oval(tx-3,ty-3,tx+3,ty+3,fill=ui.YELLOW if enabled else ui.PAPER,outline="")

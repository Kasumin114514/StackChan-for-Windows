"""Strider preview and deliberate Wi-Fi control, independent of USB neck motion."""
from math import cos, radians, sin
import os
from pathlib import Path
import queue
import time
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import Image, ImageTk
import dashboard as ui
from walk_link import HOLD_SECONDS, MOVES, WalkSession, can_turn, last_host, remember_host, walk_rates
from walk_pad import DirectionPad, pad_speed
from walk_rig import LEGS, RIG, Phase, StriderRig, kinematics

GUIDE = Path(__file__).resolve().parents[1] / "docs" / "walking.html"
VIEWS = {"斜め": (34, 19), "正面": (0, 7), "右側": (90, 5), "上面": (180, 89.9)}
CALIB = ("未調整", "調整中", "調整済み", "調整失敗")


class WalkPanel:
    def __init__(self, views, robot):
        self.robot = robot
        self.root = robot.root
        self.views = views
        self.page = page = ttk.Frame(views)
        views.add(page, text="歩行")
        self.rig = self.link = self.state = self.timer = None
        self.pop = self.pop_canvas = self.image = None
        self.live = self.dirty = self.manual = False
        self.motion = self.holding = 0
        self.pad = self.pop_pad = self.contact = None
        self.pad_dir = 0
        self.power = 0.
        self.heading = self.world_x = self.world_y = 0.
        self.turn_origin = self.turn_elapsed = 0.
        self.frame = 0.
        self.last = time.monotonic()
        self.phase = Phase()
        self.yaw, self.elev = VIEWS["斜め"]
        self.zoom = 1.04
        self.drag = None
        self.status = tk.StringVar(page, "オフライン")
        self.address = tk.StringVar(page, last_host())
        self.arm = tk.BooleanVar(page)
        self.show_head = tk.BooleanVar(page, True)
        self.path = tk.BooleanVar(page, True)
        self.sway = tk.BooleanVar(page, True)
        self.flip = tk.BooleanVar(page)
        self.rpm = tk.IntVar(page, 40)
        self.speed_limit = 80
        self.rates = walk_rates(self.speed_limit)
        self.walk_speed = tk.IntVar(page, 20)
        self.explode = tk.DoubleVar(page, 0)
        self.degrees = tk.DoubleVar(page, 0)
        self.degree_label = tk.StringVar(page, "0°")
        self.rpm_label = tk.StringVar(page, "40 rpm")
        self.speed_label = tk.StringVar(page, "20 %")
        self.limit_label = tk.StringVar(page, "仮上限 80%")
        self.detail = tk.StringVar(page)
        self.note = tk.StringVar(page)
        theme = ttk.Style(page)
        theme.configure("W.TButton", padding=(5, 4), font=(ui.FONT, 10))
        theme.configure("Mode.W.TButton", padding=(9, 6), font=(ui.FONT, 10, "bold"))
        theme.map("Mode.W.TButton", background=[("selected", ui.INK), ("active", ui.MINT)],
                  foreground=[("selected", ui.PAPER)])
        theme.configure("WalkStop.TButton", background="#ffc1a8", padding=(9, 7), font=(ui.FONT, 10, "bold"))
        theme.configure("Hold.TButton", background=ui.MINT, padding=(3, 7), font=(ui.FONT, 10, "bold"))
        theme.map("Hold.TButton", background=[("disabled", "#eeeee6"), ("pressed", "#77c494"), ("active", "#b2dec3")])

        top = ttk.Frame(page)
        top.pack(fill="x", pady=(0, 6))
        ttk.Label(top, text="歩行", style="Title.TLabel").pack(side="left", padx=(0, 13))
        self.modes = []
        for flag, label in ((False, "3D プレビュー"), (True, "実機 Wi-Fi")):
            b = ttk.Button(top, text=label, style="Mode.W.TButton", command=lambda f=flag: self.switch(f))
            b.pack(side="left", padx=(0, 4))
            self.modes.append(b)
        ttk.Button(top, text="使い方", style="W.TButton", width=7, command=self.guide).pack(side="right")

        panel = ui.card(page, padding=(10, 8))
        panel.pack(side="bottom", fill="x", pady=(7, 0))
        phase = self.row(panel)
        self.angle_title = ttk.Label(phase, text="クランク", style="Paper.TLabel", width=8)
        self.angle_title.pack(side="left")
        self.angle = ttk.Scale(phase, from_=0, to=359.99, variable=self.degrees, command=self.scrub)
        self.angle.pack(side="left", fill="x", expand=True)
        ttk.Label(phase, textvariable=self.degree_label, style="Paper.TLabel", width=6, anchor="e").pack(side="left")
        self.reverse = ttk.Checkbutton(phase, text="逆", variable=self.flip, style="Paper.TCheckbutton",
                                       command=self.align)
        self.zero = ttk.Button(phase, text="位置合わせ", style="W.TButton", command=self.align)

        self.demo = ttk.Frame(panel, style="Paper.TFrame")
        controls = self.row(self.demo)
        self.forward = ttk.Button(controls, text="前進", style="Hold.TButton", width=7, command=lambda:self.play(1))
        self.forward.pack(side="left")
        ttk.Button(controls, text="後退", style="W.TButton", width=6, command=lambda:self.play(-1)).pack(
            side="left", padx=5)
        ttk.Button(controls, text="停止", style="WalkStop.TButton", width=6, command=self.stop).pack(side="left")
        self.preview_scale = self.speed_controls(controls)
        detail = self.row(self.demo)
        for label, flag in (("本体", self.show_head), ("足跡", self.path), ("揺れ", self.sway)):
            ttk.Checkbutton(detail, text=label, variable=flag, style="Paper.TCheckbutton",
                            command=self.redraw).pack(side="left", padx=(0,10))
        ttk.Label(detail, text="分解", style="Paper.TLabel").pack(side="left")
        ttk.Scale(detail, from_=0, to=1, variable=self.explode, length=64,
                  command=self.redraw).pack(side="left", fill="x", expand=True, padx=(7,5))
        ttk.Button(detail, text="戻す", style="W.TButton", width=5, command=self.reset).pack(side="right")

        self.wifi = ttk.Frame(panel, style="Paper.TFrame")
        link = self.row(self.wifi)
        ttk.Label(link, text="本体IP", style="Paper.TLabel").pack(side="left", padx=(0, 4))
        self.host = ttk.Combobox(link, width=12, textvariable=self.address, values=tuple(dict.fromkeys((self.address.get(), "strider.local", "192.168.4.1"))))
        self.host.pack(side="left", fill="x", expand=True)
        self.join = ttk.Button(link, text="接続", style="W.TButton", width=6, command=self.connect)
        self.join.pack(side="left", padx=5)
        self.check = ttk.Checkbutton(link, text="装着済・USBを外した", variable=self.arm, style="Paper.TCheckbutton",
                                     command=self.arm_changed)
        self.check.pack(side="right")
        options = self.row(self.wifi)
        self.live_scale = self.speed_controls(options, live=True)
        ttk.Label(options, textvariable=self.limit_label, width=9, style="Muted.Paper.TLabel").pack(side="left")
        self.cal_button = ttk.Button(options, style="W.TButton", text="旋回調整…", width=10, command=self.calibrate)
        self.cal_button.pack(side="right", padx=(5,0))
        self.arrows = {}
        moves = self.row(self.wifi)
        for i,(name,direction) in enumerate((("左旋回",-2),("前進",1),("後退",-1),("右旋回",2))):
            moves.columnconfigure(i, weight=1, uniform="movement")
            btn=ttk.Button(moves, text=name, style="Hold.TButton", width=1, takefocus=False)
            btn.grid(row=0,column=i,sticky="ew",padx=(0,5))
            btn.bind("<ButtonPress-1>",lambda e,d=direction:self.hold(d))
            btn.bind("<ButtonRelease-1>",self.release)
            btn.bind("<Leave>",self.release)
            if abs(direction) == 1:
                btn.bind("<MouseWheel>", self.hold_speed)
                btn.bind("<Up>", self.hold_speed)
                btn.bind("<Down>", self.hold_speed)
            self.arrows[direction]=btn
        self.halt = ttk.Button(moves,text="停止 Esc",style="WalkStop.TButton",width=9,command=self.stop)
        self.halt.grid(row=0,column=4,sticky="ew")
        self.message=ttk.Label(self.wifi, textvariable=self.note, style="Muted.Paper.TLabel", wraplength=458)
        self.message.pack(fill="x",pady=(4,0))
        self.wifi.bind("<Configure>", lambda e:self.message.configure(wraplength=max(1,e.width-4)))

        tools=ttk.Frame(page)
        tools.pack(fill="x",side="bottom",pady=(5,0))
        self.foot = ttk.Combobox(tools,values=list(LEGS.values()),state="readonly",width=5)
        self.foot.current(1)
        self.foot.pack(side="left")
        self.foot.bind("<<ComboboxSelected>>",self.redraw)
        ttk.Label(tools,textvariable=self.detail,style="Muted.TLabel",font=("Yu Gothic UI",10)).pack(
            side="left",padx=(6,0))
        bar=ttk.Frame(page)
        bar.pack(fill="x",pady=(0,5))
        for title in VIEWS:
            ttk.Button(bar,text=title,width=5,style="W.TButton",command=lambda t=title:self.view(t)).pack(
                side="left",padx=(0,4))
        self.big = ttk.Button(bar,text="拡大",style="W.TButton",width=5,command=self.expand)
        self.big.pack(side="left")
        ttk.Label(bar,textvariable=self.status,background=ui.MINT,foreground="#165237",
                  font=(ui.FONT,9,"bold"),padding=(6,4)).pack(side="right")
        self.canvas=self.viewport(page)
        self.root.bind("<Escape>",self.escape,add="+")
        self.root.bind("<FocusOut>",self.blur,add="+")
        self.root.bind("<Unmap>",self.unmap,add="+")
        page.bind("<Map>",self.enter)
        page.bind("<Unmap>",lambda e:self.leave())
        self.switch(False)

    @staticmethod
    def row(parent):
        row=ttk.Frame(parent,style="Paper.TFrame")
        row.pack(fill="x",pady=2)
        return row

    def viewport(self,parent):
        c=tk.Canvas(parent, width=1,height=1, highlightthickness=1,highlightbackground=ui.BORDER,
                    background="#f2f5f1",cursor="fleur")
        c.pack(fill="both",expand=True)
        c.bind("<Configure>",self.redraw)
        c.bind("<ButtonPress-1>",lambda e:setattr(self,"drag",(e.x,e.y)))
        c.bind("<B1-Motion>",self.orbit)
        c.bind("<MouseWheel>",self.wheel)
        c.bind("<Double-Button-1>",lambda e:self.view("斜め"))
        return c

    def mount_pad(self, parent):
        self.pad = DirectionPad(parent, self)

    def show_pads(self):
        for pad in (self.pad, self.pop_pad):
            if pad:
                pad.draw()

    def turns_ready(self):
        return not self.live or can_turn(self.state)

    def pad_ready(self):
        if not self.live:
            return True
        return bool(self.link and self.state and self.arm.get() and not self.holding
                    and self.state["calib"] != 1 and not self.state["drive"]
                    and self.link.pad_available())

    def start_pad(self, pad):
        if (self.contact or not self.pad_ready() or self.views.current != "歩行"
                or not self.page.winfo_ismapped() or not self.timer):
            return False
        self.motion = 0
        self.contact = pad
        self.last = time.monotonic()
        return True

    def clear_pad(self):
        self.contact = None
        self.pad_dir = 0
        self.power = 0.

    def drive_speed(self):
        maximum = self.walk_speed.get() if self.live else self.rpm.get()
        if self.contact and abs(self.pad_dir)==1:
            return pad_speed(self.rates if self.live else range(5,81), maximum, self.power)
        return maximum

    def steer(self, direction, power):
        self.pad_dir, self.power = direction, power
        if self.live:
            self.apply_pad()
        else:
            if self.motion != direction:
                self.last = time.monotonic()
                self.turn_origin = self.frame
                self.turn_elapsed = 0.
            self.motion = direction
            self.dirty = True
        self.show_pads()

    def apply_pad(self):
        if not self.contact or not self.live:
            return
        if not self.link or not self.state or not self.arm.get() or self.state["calib"] == 1:
            self.stop_if_active()
            return
        wanted = self.pad_dir
        if abs(wanted) == 2 and not self.turns_ready():
            wanted = 0
        if self.holding == wanted:
            return
        if self.holding:
            # Drop the old direction immediately. Never queue a movement in the worker.
            self.holding = 0
            self.link.stop()
            self.update()
        elif wanted and self.pad_ready():
            if self.link.press(wanted, self.rates[self.drive_speed()]):
                self.manual = False
                self.holding = wanted
                self.update()

    def guide(self):
        self.stop_if_active()
        try:
            os.startfile(str(GUIDE))
        except OSError:
            self.robot.state.set("歩行ガイドを開けません。docs フォルダを確認してください。")

    def switch(self, live):
        if self.link and self.live == live:
            return
        self.disconnect()
        self.live=live
        self.reset()
        for i,b in enumerate(self.modes):
            b.state(["selected"] if i==int(live) else ["!selected"])
        self.demo.pack_forget()
        self.wifi.pack_forget()
        self.reverse.pack_forget()
        self.zero.pack_forget()
        (self.wifi if live else self.demo).pack(fill="x")
        if live:
            self.reverse.pack(side="left",padx=3)
            self.zero.pack(side="left")
        self.big.state(["disabled"] if live else ["!disabled"])
        self.update()
        self.hint()

    def hint(self):
        if self.page.winfo_ismapped() and not self.link and self.robot.session is None:
            self.robot.state.set("歩行用ファーム搭載機と Wi-Fi で通信します。USBケーブルを外してください。"
                                 if self.live else "3D プレビューは実機を動かしません。接続なしで試せます。")

    def enter(self,event=None):
        if self.pad:
            self.pad.card.pack(fill="both",expand=True,pady=(10,0))
        self.hint()
        if self.timer is None:
            self.last=time.monotonic()
            self.dirty=True
            self.timer=self.root.after(10,self.tick)

    def leave(self):
        if self.pad:
            self.pad.card.pack_forget()
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer=None
        self.disconnect()
        self.shrink()

    def unmap(self,e):
        if e.widget==self.root:
            self.stop_if_active()

    def blur(self,e):
        if self.contact or (self.link and (self.holding or self.link.owned)):
            self.root.after_idle(self.check_focus)

    def check_focus(self):
        try:
            if not self.root.focus_displayof():
                self.stop_if_active()
        except (tk.TclError, KeyError):
            self.stop_if_active()

    def escape(self,event):
        if self.views.current=="歩行":
            if self.contact:
                self.stop_if_active()
            elif self.pop:
                self.shrink()
            else:
                self.stop()
            return "break"

    def expand(self):
        if self.live or self.pop:
            return
        self.pop=w=tk.Toplevel(self.root)
        w.title("Strider  |  3D プレビュー")
        w.geometry("920x690")
        w.minsize(535,420)
        row=ttk.Frame(w,padding=9)
        row.pack(fill="x")
        for name,cmd in (("前進",lambda:self.play(1)),("後退",lambda:self.play(-1)),("停止",self.stop),
                         ("視点を戻す",lambda:self.view("斜め")),("閉じる",self.shrink)):
            ttk.Button(row,text=name,command=cmd,width=9,style="W.TButton").pack(side="left",padx=3)
        speed_row=ttk.Frame(w,style="Paper.TFrame",padding=(9,5))
        speed_row.pack(fill="x",side="bottom")
        self.expanded_scale = self.speed_controls(speed_row)
        ttk.Label(w,textvariable=self.detail,padding=8).pack(side="bottom")
        self.pop_pad = DirectionPad(w, self)
        self.pop_pad.card.configure(width=220, height=252)
        self.pop_pad.card.pack_propagate(False)
        self.pop_pad.card.pack(side="right", padx=(6,8))
        self.pop_canvas=self.viewport(w)
        w.protocol("WM_DELETE_WINDOW",self.shrink)
        w.bind("<Escape>",lambda e:self.stop_if_active() if self.contact else self.shrink())
        self.redraw()

    def shrink(self):
        if self.pop:
            if self.contact:
                self.stop_if_active()
            self.pop_pad = None
            self.pop.destroy()
            self.pop=self.pop_canvas=self.expanded_scale=None
            self.redraw()

    def view(self,name):
        self.yaw,self.elev=VIEWS[name]
        self.yaw = (self.yaw + self.heading) % 360
        self.zoom=1.04
        self.redraw()

    def reset(self):
        self.clear_pad()
        self.motion=0
        self.heading=self.world_x=self.world_y=0.
        self.explode.set(0)
        self.frame=0.
        self.sway.set(True)
        self.path.set(True)
        self.show_head.set(True)
        self.degrees.set(0.)
        self.flip.set(False)
        self.manual=False
        self.phase.reset()
        self.view("斜め")

    def orbit(self,e):
        if self.drag:
            self.yaw=(self.yaw-(e.x-self.drag[0])*.53)%360
            self.elev=max(1.,min(89.9,self.elev+(e.y-self.drag[1])*.42))
            self.drag=(e.x,e.y)
            self.redraw()

    def wheel(self,e):
        self.zoom=max(.55,min(3.,self.zoom*(1.15 if e.delta>0 else 1/1.15)))
        self.redraw()

    def redraw(self,*_):
        self.dirty=True

    def speed_controls(self, parent, live=False):
        variable = self.walk_speed if live else self.rpm
        label = self.speed_label if live else self.rpm_label
        ttk.Label(parent, text="歩行速度", style="Paper.TLabel").pack(
            side="left", padx=(0 if live else 10, 5))

        def step_button(text, delta):
            ttk.Button(parent, text=text, width=2, style="W.TButton",
                       command=lambda: self.step_speed(live, delta)).pack(side="left")

        step_button("−", -1)
        scale = ttk.Scale(parent, from_=10 if live else 5, to=self.speed_limit if live else 80,
                          variable=variable, length=70, command=lambda v: self.set_speed(live, v))
        scale.pack(side="left", fill="x", expand=True, padx=5)
        scale.bind("<MouseWheel>", lambda e: self.step_speed(live, 5 if e.delta > 0 else -5))
        for key, step in (("Left", -1), ("Down", -1), ("Right", 1), ("Up", 1)):
            scale.bind("<"+key+">", lambda e, n=step: self.step_speed(live, n))
        step_button("＋", 1)
        ttk.Label(parent, textvariable=label, width=6 if live else 7, anchor="center",
                  font=(ui.FONT, 10, "bold"), style="Paper.TLabel").pack(side="left", padx=(4, 0))
        return scale

    def set_speed(self, live, value):
        value = round(float(value))
        if live:
            # Some firmware limits allow fewer distinct rates than the percentage range.
            value = min(self.rates, key=lambda rate: abs(rate - value))
            self.walk_speed.set(value)
            self.speed_label.set(f"{value} %")
        else:
            value = max(5, min(80, value))
            self.rpm.set(value)
            self.rpm_label.set(f"{value} rpm")

    def step_speed(self, live, delta):
        if live:
            values = tuple(self.rates)
            index = values.index(self.walk_speed.get())
            self.set_speed(True, values[max(0, min(len(values)-1, index + delta))])
        else:
            self.set_speed(False, self.rpm.get() + delta)
        self.show_pads()
        return "break"

    def hold_speed(self, event):
        if self.live and self.link and self.arm.get() and abs(self.holding) == 1:
            if event.keysym in ("Up", "Down"):
                return self.step_speed(True, 1 if event.keysym == "Up" else -1)
            if event.delta:
                return self.step_speed(True, 5 if event.delta > 0 else -5)
        return "break"

    def sync_speed_limit(self):
        limit = self.state["limit"] if self.state else 80
        if self.speed_limit != limit:
            current = self.walk_speed.get()
            self.speed_limit = limit
            self.rates = walk_rates(limit)
            self.live_scale.configure(to=limit)
            self.set_speed(True, current)
        self.limit_label.set(("上限 " if self.state else "仮上限 ") + f"{limit}%")

    def scrub(self,*_):
        if self.live and self.state and (self.state["drive"] or self.state["calib"]==1):
            return
        self.motion=0
        self.manual=self.live
        self.frame=-self.degrees.get()/3
        self.world_x=self.world_y=0.
        self.redraw()

    def play(self,direction):
        if not self.live and not self.contact:
            self.motion=direction
            self.last=time.monotonic()

    def align(self):
        if self.state and not self.holding and self.phase.align(self.degrees.get(),self.flip.get()):
            self.manual=False
            self.redraw()
            self.update()

    def connect(self):
        if self.link:
            self.disconnect()
            return
        if self.robot.session is not None:
            self.note.set("先に上部のUSB接続を切断し、ケーブルを外してください。")
            return
        self.phase.reset()
        self.flip.set(False)
        self.manual=False
        self.arm.set(False)
        try:
            self.link=WalkSession(self.address.get())
        except ValueError as exc:
            self.note.set(str(exc))
            return
        self.robot.state.set("歩行用ファームにWi-Fiで接続中…")
        self.update()

    def disconnect(self, message=None):
        self.clear_pad()
        self.motion=self.holding=0
        self.arm.set(False)
        self.flip.set(False)
        if self.link:
            link,self.link=self.link,None
            self.state=None
            if not link.close():
                message="通信終了待ちです。本体が停止したか確認してください。"
            elif link.failure:
                message=link.failure
            self.robot.state.set(message or "歩行用のWi-Fi操作を終了しました。")
        self.phase.reset()
        self.manual=False
        self.sync_speed_limit()
        self.update(message)

    def hold(self,d):
        if self.live and self.link and self.arm.get() and not self.holding and not self.contact:
            if self.link.press(d, self.rates[self.walk_speed.get()]):
                self.holding=d
                if abs(d) == 1:
                    self.arrows[d].focus_set()
                self.manual=False
                self.update()
        return "break"

    def release(self,event=None):
        if self.holding:
            self.stop_if_active()
        return "break"

    def stop_if_active(self):
        self.clear_pad()
        self.motion=self.holding=0
        if self.link:
            self.link.stop()
        self.update()

    def stop(self):
        self.clear_pad()
        self.motion=self.holding=0
        if self.link:
            self.link.stop(explicit=True)
        self.update()

    def arm_changed(self):
        if not self.arm.get():
            self.stop_if_active()
        self.update()

    def calibrate(self):
        link=self.link
        if not link or not self.arm.get() or self.holding or self.contact:
            return
        if messagebox.askyesno("Strider 旋回調整",
                "調整を始めると、脚が約8秒前進し、約8秒後退します。通信が切れても調整は続きます。"
                "\n\n平らな床で前方60 cm以上と後方の空間を確保し、他の操作端末を閉じてください。"
                "\n\n調整結果を本体に保存します。開始しますか？",
                parent=self.root,default=messagebox.NO):
            if link is self.link and link.start_calibration():
                self.manual=False
                self.note.set("調整中です。中止する場合は停止を押してください。")

    @staticmethod
    def enable(btn,enabled):
        btn.state(["!disabled"] if enabled else ["disabled"])

    def update(self,message=None):
        self.show_pads()
        state=self.state
        ready=bool(self.live and self.link and state)
        waiting=bool(self.link and not state)
        moving=bool(self.holding or (state and (state["drive"] or state["calib"]==1)))
        active=ready and self.arm.get()
        self.join.configure(text="切断" if self.link else "接続")
        self.host.configure(state="disabled" if self.link else "normal")
        self.enable(self.check,ready)
        self.enable(self.angle,not self.live or (ready and not moving))
        self.enable(self.zero,ready and not moving and self.phase.valid)
        self.enable(self.reverse,ready and not moving and self.phase.valid)
        self.enable(self.cal_button,active and not moving and not self.contact)
        self.enable(self.halt,ready)
        for d,btn in self.arrows.items():
            self.enable(btn,active and (not moving or self.holding==d) and (abs(d)==1 or can_turn(state)))
            btn.state(["pressed"] if d==self.holding else ["!pressed"])
        if not self.live:
            self.status.set("画面のみ  /  停止")
            return
        if not ready:
            self.status.set("接続中" if waiting else "未接続")
            self.note.set(message or ("Strider の状態を確認しています…" if waiting else
                          "歩行版が起動済みならIPを確認して接続。切り替えは「モード切替」→「歩行で起動」。"))
            return
        mode="調整中" if state["calib"]==1 else MOVES[state["drive"]]
        self.status.set(f'{mode}  /  {state["volt"]:.2f} V')
        pos=state["pos"]
        sync=("位置合わせ中" if self.manual else "位相補正済" if self.phase.aligned else "仮の位相")
        if not self.phase.valid:
            sync="角度保留"
        self.note.set(message or (f'サーボ {pos} · {sync} · 旋回{CALIB[state["calib"]]}　'
                      + ("旋回は固定速度" if abs(self.holding)==2 else
                         "長押し中はホイール・↑↓で変速" if active else "装着を確認して操作を有効にします。")))

    def poll(self,now):
        if self.contact and now - self.last > HOLD_SECONDS:
            self.stop_if_active()
        if self.holding and self.link:
            if not self.link.renew(self.rates[self.drive_speed()]):
                self.release()
        while self.link:
            try:
                event,payload=self.link.results.get_nowait()
            except queue.Empty:
                break
            if event=="error":
                self.disconnect(payload)
                return
            if event=="retry":
                self.state=None
                self.clear_pad()
                self.arm.set(False)
                self.robot.state.set(f"歩行 Wi-Fi の応答待ち　再試行 {payload}/2")
                self.update()
                continue
            when,data=payload
            first = self.state is None
            refresh_limit = first or self.speed_limit != data["limit"]
            self.state=data
            if first:
                host = self.link.resolved
                remember_host(host)
                self.address.set(host)
                self.host.configure(values=tuple(dict.fromkeys((host, "strider.local", "192.168.4.1"))))
                self.robot.state.set(f"歩行 Wi-Fi 接続済み　{host}　歩行前にUSBを外し、台の装着を確認してください。")
            if refresh_limit:
                self.sync_speed_limit()
            running=data["drive"]!=0 or data["calib"]==1
            if running:
                self.manual=False
            self.phase.sample(data["pos"],when,running)
            self.update()
        self.apply_pad()
        if self.state and not self.manual:
            frame=self.phase.value(now)
            if abs(frame-self.frame)>.002:
                self.frame=frame
                self.dirty=True

    def tick(self):
        self.timer=None
        now=time.monotonic()
        if self.live:
            self.poll(now)
        elif self.motion:
            dt=min(now-self.last,.15)
            if abs(self.motion)==2:
                # Preview only. The firmware doesn't report world heading.
                self.turn_elapsed += dt
                self.heading = (self.heading + self.motion * 22.5 * dt) % 360
                self.frame = self.turn_origin + 15*sin(self.turn_elapsed*6.2831853)
            else:
                old=kinematics(self.frame)[0]
                self.frame+=dt*self.motion*self.drive_speed()*2
                delta=kinematics(self.frame)[0]-old
                self.world_x+=delta*sin(radians(self.heading))
                self.world_y+=delta*cos(radians(self.heading))
            self.dirty=True
        self.last=now
        if self.dirty:
            try:
                self.paint()
            except (OSError, ValueError, RuntimeError, tk.TclError) as exc:
                self.disconnect("表示を停止しました。")
                self.robot.state.set(f"3D表示エラー  {exc}")
                return
        if self.page.winfo_ismapped():
            self.timer=self.root.after(max(8,int(40-1000*(time.monotonic()-now))) if self.motion or self.link else 42,
                                       self.tick)

    def paint(self):
        if self.rig is None:
            self.rig=StriderRig()
        canvas=self.pop_canvas or self.canvas
        w,h=canvas.winfo_width()-2,canvas.winfo_height()-2
        if min(w,h)<10:
            return
        self.dirty=False
        _,feet,support=kinematics(self.frame)
        flags=int(self.show_head.get()) | (2 if self.path.get() else 0) | (4 if self.sway.get() else 0) | 8
        scale=min(1,1080/w,745/h)
        rw,rh=int(w*scale),int(h*scale)
        pixels=self.rig.render(rw,rh,self.frame,self.yaw,self.elev,self.zoom,self.explode.get(),
                               self.world_y, flags, heading=self.heading, sideways=self.world_x)
        image=Image.frombytes("RGB",(rw,rh),pixels)
        if (rw,rh)!=(w,h):
            image=image.resize((w,h),Image.Resampling.BILINEAR)
        self.image=ImageTk.PhotoImage(image,master=canvas)
        canvas.delete('all')
        canvas.create_image(1,1,image=self.image,anchor='nw')
        angle=(-self.frame*3)%360
        if not self.manual:
            self.degrees.set(angle)
        self.degree_label.set(f"{round(angle)%360}°")
        if not self.live:
            self.status.set("画面のみ  /  "+MOVES[self.motion])
        which=max(0,self.foot.current())
        x,y,z=feet[which]
        self.detail.set(f"X {x:+.1f}   Y {y:+.1f}   Z {z:+.1f} mm    ·    "
                        + ("接地予測" if which in support else "遊脚予測"))
        def label(x,y,text,anchor="nw",color=ui.MUTED,size=9):
            canvas.create_text(x,y,text=text,fill=color,anchor=anchor,font=(ui.FONT,size,"bold"))
        label(12,10,"STRIDER   /   20 mm",color="#20685e")
        label(12,31,"右 +X   前 +Y   上 +Z")
        label(w-10,10,f"クランク  {round(angle)%360}°","ne")
        label(w-10,31,f"円板  {round(-angle)%360}°","ne")
        label(w-10,h-10,"ドラッグで回転  /  ホイールで拡縮","se",size=8)
        if h>=195:
            a,e=radians(self.yaw-self.heading),radians(self.elev)
            for name,dx,dy,col in (("X",-cos(a),sin(a)*sin(e),"#b14d33"),
                                    ("Y",sin(a),cos(a)*sin(e),"#297b59"),("Z",0,-cos(e),"#3458a6")):
                x,y=51,h-53
                canvas.create_line(x,y,x+dx*28,y+dy*28,fill=col,width=2,arrow='last')
                label(x+dx*38,y+dy*38,name,"center",col)

"""Dance controls and a preview of the commands acknowledged by StackChan."""
from math import cos, pi, radians, sin
import tkinter as tk
from tkinter import ttk
import time

import dashboard as ui
from dance_mode import DEFAULT_LEVEL, DANCE_PITCH, DanceRun, LEVELS, dance_target, light_preview, unavailable


TIMES = {"30秒": 30, "1分": 60, "停止まで": 0}
LIGHTS = {"red": "#ff676f", "green": "#55edb0", "blue": "#689dff"}
RAINBOW = ("#ff6872", "#ff9c51", "#ffdb65", "#63e991", "#45dada", "#619cff", "#b58cff", "#ff82ca")
STAGE = "#242436"


class DancePanel:
    def __init__(self, views, robot):
        self.robot = robot
        self.page = page = ttk.Frame(views)
        views.add(page, text="ダンス")
        self.job = None
        self.status = None
        self.demo = False
        self.level = DEFAULT_LEVEL
        self.yaw = self.turn_from = self.turn_to = 0
        self.phase = None
        self.rate_level = self.level
        self.started = None
        self.color = "rainbow"
        self.angle = self.target = self.initial = 0
        self.motion_at = 0
        self.badge = tk.StringVar(page, "待機中")
        self.hint = tk.StringVar(page)
        self.info = tk.StringVar(page)
        top = ttk.Frame(page)
        top.pack(fill="x", pady=(0, 9))
        ttk.Label(top, text="ダンス", style="Title.TLabel").pack(side="left")
        ttk.Label(top, textvariable=self.badge, font=(ui.FONT, 10, "bold"), background=ui.MINT,
                  foreground="#1a503c", padding=(12, 5)).pack(side="right")
        controls = ui.card(page, padding=(14, 11))
        controls.pack(side="bottom", fill="x", pady=(0, 0))
        row = ttk.Frame(controls, style="Paper.TFrame")
        row.pack(fill="x")
        ttk.Label(row, text="ダンスモード", style="Heading.Paper.TLabel").pack(side="left")
        self.length = ttk.Combobox(row, width=9, values=tuple(TIMES), state="readonly")
        self.length.current(0)
        self.length.pack(side="right")
        ttk.Label(row, text="時間", style="Muted.Paper.TLabel").pack(side="right", padx=9)
        options = ttk.Frame(controls, style="Paper.TFrame")
        options.pack(fill="x", pady=(9, 6))
        style = ttk.Style(page)
        style.configure("Level.TButton", font=(ui.FONT, 10, "bold"), padding=(1, 9))
        style.map("Level.TButton", background=[("selected", ui.INK), ("active", ui.LILAC)],
                  foreground=[("selected", ui.PAPER)])
        self.level_buttons = []
        for i, level in enumerate(LEVELS):
            options.columnconfigure(i, weight=1, uniform="level")
            b = ttk.Button(options, text=level.name, width=1, style="Level.TButton",
                           command=lambda i=i: self.choose(i))
            b.grid(row=0, column=i, padx=(0 if not i else 3, 0 if i == len(LEVELS)-1 else 3), sticky="ew")
            self.level_buttons.append(b)
        ttk.Label(controls, textvariable=self.info, style="Muted.Paper.TLabel").pack(anchor="w")
        actions = ttk.Frame(controls, style="Paper.TFrame")
        actions.pack(fill="x", pady=(12, 6))
        style.configure("Go.TButton", background=ui.YELLOW, font=(ui.FONT, 12, "bold"), padding=(8, 10))
        style.map("Go.TButton", background=[("disabled", "#edeae0"), ("pressed", "#d3ad41"), ("active", "#f5de90")])
        style.configure("Halt.TButton", background="#ffb8a8", font=(ui.FONT, 11, "bold"), padding=(8, 10))
        style.map("Halt.TButton", background=[("disabled", "#edeae0"), ("pressed", "#ff9280"), ("active", "#ffd0c3")])
        self.stop_button = ttk.Button(actions, text="停止  (Esc)", command=self.stop, style="Halt.TButton", width=12)
        self.stop_button.pack(side="right", fill="y", padx=(9, 0))
        self.demo_button = ttk.Button(actions, text="画面で試す", width=10, command=self.preview)
        self.demo_button.pack(side="left", fill="y", padx=(0, 8))
        self.start_button = ttk.Button(actions, text="ダンス開始", style="Go.TButton", command=self.start)
        self.start_button.pack(side="left", fill="both", expand=True)
        note = ttk.Label(controls, textvariable=self.hint, style="Muted.Paper.TLabel", wraplength=450)
        note.pack(fill="x")
        controls.bind("<Configure>", lambda e: note.configure(wraplength=max(1, e.width - 32)))
        self.canvas = tk.Canvas(page, width=1, height=1, background=STAGE, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, pady=(0, 12))
        self.canvas.bind("<Configure>", lambda e: self.draw())
        robot.root.bind("<Escape>", self.escape, add="+")
        self.choose(self.level)
        self.connection()

    def escape(self, _event):
        if self.job or self.demo:
            self.stop()
            return "break"

    def choose(self, index):
        self.level = index
        for i, button in enumerate(self.level_buttons):
            button.state(["selected"] if i == index else ["!selected"])
        if self.job:
            self.job.level = index
        level = LEVELS[index]
        self.info.set(f"{level.name}　左右 ±{level.yaw}°　上下 最大{2*level.pitch}°幅　／　約{level.interval:.2f}秒ごと")
        self.draw()

    def connection(self, status=None):
        self.status = status.copy() if status else None
        self.job = None
        self.reset_stage()
        self.update()

    def reset_stage(self):
        self.demo = False
        self.phase = None
        self.yaw = self.turn_from = self.turn_to = 0
        self.started = None
        self.angle = self.target = self.initial = 0
        self.color = "rainbow"
        self.badge.set("待機中")
        self.draw()

    def update(self, message=None):
        reason = unavailable(self.status)
        busy = bool(self.job or self.demo)
        self.demo_button.state(["disabled"] if busy else ["!disabled"])
        self.start_button.state(["disabled"] if busy or reason else ["!disabled"])
        self.stop_button.state(["!disabled"] if self.demo or (self.job and not self.job.cancel.is_set()) else ["disabled"])
        self.length.configure(state="disabled" if busy else "readonly")
        lights = "12灯が連続で変化します。" if self.status and self.status.get("dance_rgb") else "LEDは固定色を切り替えます。"
        note = (f"上下 {DANCE_PITCH[0]}～{DANCE_PITCH[1]}°。{lights}"
                "首の周りを空け、ケーブルに余裕を持たせてください。")
        self.hint.set(message or reason or note)

    def preview(self):
        if self.job or self.demo:
            return
        self.demo = True
        self.started = self.motion_at = self.phase_at = self.next_pose = time.monotonic()
        self.phase = 0.
        self.step = 0
        self.demo_seconds = TIMES[self.length.get()]
        self.update("画面だけで再生中です。実機の首とLEDは動きません。")
        self.refresh(self.started)

    def start(self):
        if self.demo or self.job or unavailable(self.status) or not self.robot.ready or self.robot.session is None:
            return
        self.robot.stop_follow()
        self.robot.stop_neck_input()
        self.job = DanceRun(self.level, TIMES[self.length.get()])
        self.badge.set("準備中")
        self.update("首の角度とRGB LEDを確認しています…")
        self.robot.send("dance", self.job)

    def stop(self):
        if self.demo:
            self.reset_stage()
            self.update()
        if self.job and not self.job.cancel.is_set():
            self.job.cancel.set()
            if self.robot.session:
                self.robot.session.changed.set()
            self.badge.set("停止中")
            self.update("ダンスを停止しています…")

    def reply(self, job, data):
        if job is not self.job:
            return
        if data.get("done"):
            self.job = None
            self.reset_stage()
            self.choose(self.level)
            self.update(data["message"])
            self.robot.state.set(data["message"])
        elif not job.cancel.is_set():
            if self.started is None:
                self.started = data["started"]
                self.yaw, self.angle = data["measured"]
                self.robot.state.set("ダンス中です。首とLEDを同期しています。")
            if data["measured"] is not None:
                (left, right), (bottom, top) = data["window"]
                self.info.set(f"{LEVELS[data['level']].name}　左右 {left}～{right}°　上下 {bottom}～{top}°")
                self.hint.set(("可動域に合わせて調整中。 " if data.get("adjusted") else "") +
                              "「停止」または Esc で終了します。別のタブに移ると停止します。")
                self.initial, self.turn_from = self.angle, self.yaw
                self.target, self.turn_to = data["pitch"], data["yaw"]
                self.motion_at = self.phase_at = time.monotonic()
                self.phase = data["phase"]
                self.rate_level = data["level"]
            self.color = data["color"]
            self.draw()

    def refresh(self, now):
        if self.demo:
            if self.demo_seconds and now - self.started >= self.demo_seconds:
                self.stop()
                return
            if now >= self.next_pose:
                self.turn_from, self.initial = self.yaw, self.angle
                self.turn_to, self.target = dance_target(
                    (0, 0), self.step, LEVELS[self.level], (self.turn_to, self.target))
                self.motion_at = now
                self.rate_level = self.level
                self.step += 1
                self.next_pose = now + LEVELS[self.level].interval
        elif self.job:
            self.job.heartbeat = now
            if self.started is None or self.job.cancel.is_set():
                return
        else:
            return
        elapsed = max(0, int(now - self.started))
        seconds = self.demo_seconds if self.demo else self.job.seconds
        n = max(0, seconds - elapsed) if seconds else elapsed
        mode = "画面のみ" if self.demo else "ダンス中"
        caption = f"{mode}　{LEVELS[self.rate_level].name}　{'残り ' if seconds else ''}{n//60:02d}:{n%60:02d}"
        if self.badge.get() != caption:
            self.badge.set(caption)
        t = max(0, min(1, (now - self.motion_at) / .50))
        blend = .5 - .5 * cos(pi * t)
        self.angle = self.initial + (self.target - self.initial) * blend
        self.yaw = self.turn_from + (self.turn_to - self.turn_from) * blend
        if self.phase is not None:
            self.phase = (self.phase + max(0., now-self.phase_at)*LEVELS[self.rate_level].rate) % 4
            self.phase_at = max(now, self.phase_at)
        self.draw()

    def draw(self):
        """Project yaw and pitch onto the stage and preview the two banks of lights."""
        c = self.canvas
        w, h = c.winfo_width(), c.winfo_height()
        if min(w, h) < 5:
            return
        c.delete("all")
        k = min(w / 440, h / 222)
        x, y = w/2, h/2
        def point(a, b):
            return x+a*k, y+b*k
        def oval(a, b, rx, ry, color):
            c.create_oval(*point(a-rx, b-ry), *point(a+rx, b+ry), fill=color, outline="")
        def box(a, b, width, height, r, color):
            l, u, right, bottom = a-width/2, b-height/2, a+width/2, b+height/2
            c.create_polygon(*[p for px, py in ((l+r,u),(right-r,u),(right,u),(right,u+r),
                             (right,bottom-r),(right,bottom),(right-r,bottom),(l+r,bottom),
                             (l,bottom),(l,bottom-r),(l,u+r),(l,u)) for p in point(px, py)],
                             smooth=True, splinesteps=14, fill=color)
        def stroke(points, color, width):
            c.create_line(*[p for pair in points for p in point(*pair)], fill=color, width=max(1, width*k),
                          capstyle="round", joinstyle="round")

        for i in range(-6, 7):
            stroke([(i*24, 47), (i*49, 112)], "#37364b", 1)
        for dy in (47, 60, 78, 102):
            stroke([(-302, dy), (302, dy)], "#37364b", 1)
        colors = (light_preview(self.phase, self.rate_level) if self.phase is not None else
                  [LIGHTS.get(self.color, RAINBOW[i % 8]) for i in range(12)])
        if self.phase is not None:
            # The device drives linear RGB. Lift the midtones for the monitor preview.
            colors = ["#%02x%02x%02x" % tuple(round(255*(b/255)**.55) for b in bytes.fromhex(c[1:]))
                      for c in colors]
        for side in (-1, 1):
            for i in range(6):
                n = i + (6 if side == 1 else 0)
                a, b = side*(119 + i*15), 28 - i*10
                color = colors[n]
                rgb = bytes.fromhex(color[1:])
                strength = 9 + (14 + self.level*10) * max(rgb)/255
                halo = "#%02x%02x%02x" % tuple((v+3*d)//4 for v,d in zip(rgb, (36,36,54)))
                box(a, b, 14, strength+6, 5, halo)
                box(a, b, 9, strength, 4, color)
                oval(a, 64 + (i%2)*5, 4.2, 2.3, color)
            for a, b, r in ((112,-65,7), (167,-77,4), (206,26,5)):
                a *= side
                stroke([(a-r,b),(a+r,b)], ui.YELLOW, 2)
                stroke([(a,b-r),(a,b+r)], ui.YELLOW, 2)
        oval(0, 84, 87, 9, "#161620")
        box(0, 54, 51, 42, 7, "#ad8b49")
        box(0, 71, 129, 27, 9, "#b58740")
        box(0, 66, 129, 24, 9, ui.YELLOW)
        for i in range(12):
            oval((i-5.5)*9, 66, 3.6, 3.6, colors[i])
        tilt = radians(self.angle)
        center = 38 - 54*cos(tilt) - 32*sin(tilt)
        dy = cos(tilt)
        yaw = radians(-self.yaw)
        dx, eye_x = cos(yaw), 35*sin(yaw)
        body_width = 176*abs(dx)+66*abs(sin(yaw))
        box(0, center+10*sin(tilt), body_width, 124*dy+abs(sin(tilt))*23, 16, "#978176")
        if dx <= .08:
            return
        box(eye_x, center, 174*dx, 122*dy, min(20, 48*dx), "#fff0c1")
        box(eye_x, center, 163*dx, 111*dy, min(16, 42*dx), "#17181f")
        box(eye_x, center, 146*dx, 94*dy, min(12, 37*dx), "#c5efd9")
        for a in (-34, 34):
            cx = eye_x + a*dx
            stroke([(cx-10*dx,center-4*dy),(cx,center-16*dy),(cx+10*dx,center-4*dy)], STAGE, 6*dx)
            oval(eye_x+a*1.2*dx,center+10*dy,10*dx,4*dy,"#ffa18c")
        oval(eye_x,center+14*dy,12*dx,11*dy,STAGE)
        oval(eye_x,center+19*dy,7*dx,4*dy,"#ff9384")

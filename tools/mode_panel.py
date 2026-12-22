"""Explicit mode selection. UI thread owns every Tk operation."""
from pathlib import Path
import queue
import subprocess
import threading
import tkinter as tk
from tkinter import ttk

import dashboard as ui

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "walking"
NAMES = {"normal": "通常", "walk": "歩行"}


def paired_port(ports):
    from mode_switch import CONFIG, paired
    import json
    try:
        cfg = json.loads(CONFIG.read_text("utf8"))
        return next((port for port in ports if paired(port, cfg)), None)
    except (OSError, ValueError, TypeError, ImportError, KeyError):
        return None


def last_mode():
    try:
        return NAMES.get((DATA / "selected.txt").read_text("utf8").strip())
    except (OSError, ValueError):
        return None


def switch_worker(port, target, initial, messages):
    args = [str(ROOT / "tools/python/python.exe"), "-I", "-B", "-X", "utf8",
            str(ROOT / "tools/mode_switch.py"), port, target]
    if initial:
        args.append("--install")
    try:
        with (DATA / "switch.log").open("w", encoding="utf8") as log:
            with subprocess.Popen(args, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW,
                                  text=True, encoding="utf8", errors="replace") as job:
                for line in job.stdout:
                    log.write(line)
                    log.flush()
                    if line.startswith("@@ "):
                        messages.put(("progress", line[3:].strip()))
            messages.put(("done", job.returncode == 0))
    except OSError:
        messages.put(("progress", "切り替えツールや記録フォルダを開けません。"))
        messages.put(("done", False))


def busy(robot):
    w = robot.walk
    if w.link and (w.arm.get() or not w.link.pad_available()):
        return "歩行・旋回調整を停止し、装着のチェックを外してください。"
    if robot.dance.job or robot.follow_started is not None or robot.speech_busy:
        return "ダンス・顔追従・発話が終わってから切り替えてください。"
    if robot.session and not robot.ready:
        return "USB接続処理の完了をお待ちください。"
    return ""


class ModeDialog:
    def __init__(self, app):
        self.app = app
        self.running = False
        self.port = app.port.get()
        self.window = w = tk.Toplevel(app.window)
        w.withdraw()
        w.transient(app.window)
        w.title("StackChan  |  モード切替")
        w.resizable(False, False)
        w.protocol("WM_DELETE_WINDOW", self.close)
        w.bind("<Escape>", lambda e: self.close())
        frame = ttk.Frame(w, padding=22)
        frame.pack(fill="both", expand=True)
        header = ttk.Frame(frame)
        header.pack(fill="x")
        ttk.Label(header, text="モード切替", style="Title.TLabel").pack(side="left")
        self.available = (DATA/"device.json").is_file() and (DATA/"runtime/esptool").is_dir()
        last = last_mode()
        self.initial = not last
        self.context = tk.StringVar(w)
        self.context.set(("USB 接続中  ·  通常" if app.robot.ready else "Wi-Fi 接続中  ·  歩行"
                          if app.robot.walk.state else f"前回の選択  ·  {last}" if last else
                          "初回セットアップ" if self.available else "接続方法"))
        ttk.Label(header, textvariable=self.context, foreground="#235b4b").pack(side="right")
        # Screen selection never starts a firmware operation.
        robot = app.robot
        self.current = ("llm" if app.views.current == robot.conversation.page_name else
                        "walk" if app.views.current == "歩行" else "normal")
        choices = ttk.Frame(frame)
        choices.pack(fill="x", pady=(16, 12))
        choices.columnconfigure((0, 1, 2), weight=1, uniform="mode")
        self.buttons = {}
        style = ttk.Style(w)
        for col, (key, title, detail, color, ink) in enumerate((
            ("normal", "通常モード", "表情・カメラ・ダンス", ui.MINT, "#1a503c"),
            ("llm", "Module LLM 会話モード", "LANで文字・音声会話", ui.LILAC, "#4b3067"),
            ("walk", "歩行モード", "3D表示・実機 Wi-Fi", "#f7e7ac", "#614704"),
        )):
            button_style = f"{key}.Mode.TButton"
            style.configure(button_style, background=color, foreground=ink,
                            padding=(12, 14), font=(ui.FONT, 11, "bold"))
            style.map(button_style,
                      background=[("disabled", "#edeae0"), ("pressed", ui.INK),
                                  ("selected", ink), ("active", ui.PAPER)],
                      foreground=[("disabled", "#77756b"), ("pressed", ui.PAPER),
                                  ("selected", ui.PAPER)])
            btn = ttk.Button(choices, text=title, style=button_style,
                             command=lambda mode=key: self.select_mode(mode))
            btn.grid(row=0, column=col, sticky="ew", padx=(0 if not col else 5, 0 if col == 2 else 5))
            if key == self.current:
                btn.state(["selected"])
            self.buttons[key] = btn
            ttk.Label(choices, text=detail, style="Muted.TLabel").grid(row=1, column=col, pady=(6, 0))
        self.llm = self.buttons["llm"]
        self.screen_note = ttk.Label(frame, foreground="#39486c", wraplength=545)
        self.screen_note.pack(anchor="w", pady=(0, 12))
        box = ui.card(frame, padding=15)
        box.pack(fill="x", pady=(0, 10))
        ttk.Label(box, text="実機の起動先を変更", style="Heading.Paper.TLabel").pack(anchor="w", pady=(0, 5))
        if self.available:
            desc = ("初回は16 MB全体を保存・照合し、2つ目の領域に通常版を追加します。"
                    if self.initial else
                    "通常版はUSB、歩行版はWi-Fiを使います。切り替えにはUSB接続が必要です。")
            desc += "\n再起動で首が動く場合があります。完了までUSBを抜かないでください。"
        else:
            desc = "このPCでは機体が未登録のため、起動先を変更できません。"
        ttk.Label(box, text=desc, wraplength=545, justify="left", style="Muted.Paper.TLabel").pack(anchor="w")
        self.ok = tk.BooleanVar(w)
        self.confirm = ttk.Checkbutton(box, text="動作を止め、四脚の台を外し、首の周囲を空けてUSB接続した",
                                       variable=self.ok, style="Paper.TCheckbutton", command=self.refresh)
        row = ttk.Frame(box, style="Paper.TFrame")
        self.normal = ttk.Button(row, style="Primary.TButton", command=lambda: self.start("normal"),
                                 text="通常版を追加して起動" if self.initial else "通常で起動")
        self.walk = ttk.Button(row, text="歩行で起動", command=lambda: self.start("walk"))
        if self.available:
            self.confirm.pack(anchor="w", pady=(14,10))
            row.pack(fill="x")
            self.normal.pack(side="left", expand=True, fill="x", padx=(0,6))
            self.walk.pack(side="left", expand=True, fill="x")
        self.info = tk.StringVar(w)
        self.bar = ttk.Progressbar(frame, mode="indeterminate")
        ttk.Label(frame, textvariable=self.info, foreground="#39486c", wraplength=484,
                  justify="left").pack(anchor="w", pady=(2,12))
        actions = ttk.Frame(frame)
        actions.pack(fill="x")
        self.back = ttk.Button(actions, text="閉じる", command=self.close)
        self.back.pack(side="right")
        self.wifi = ttk.Button(actions, text="歩行 Wi-Fi に接続", command=self.join)
        self.wifi.pack(side="left")
        self.usb = ttk.Button(actions, text="USB接続のみ", command=self.direct)
        if self.port and not app.robot.session and not app.robot.walk.link:
            self.usb.pack(side="left", padx=6)
        self.refresh()
        w.update_idletasks()
        host = app.window
        x = host.winfo_rootx() + (host.winfo_width()-w.winfo_reqwidth())//2
        y = host.winfo_rooty() + (host.winfo_height()-w.winfo_reqheight())//2
        w.geometry(f"+{max(0,x)}+{max(0,y)}")
        w.deiconify()
        w.grab_set()
        w.focus_set()

    def refresh(self):
        if self.running:
            return
        robot = self.app.robot
        active = self.app.views.current == robot.conversation.page_name
        blocked = busy(robot)
        for key, btn in self.buttons.items():
            disabled = blocked or (robot.walk.link and key != "walk")
            btn.state(["disabled"] if disabled else ["!disabled"])
        if robot.walk.link:
            note = "ほかのモードに移るには、歩行を止めて歩行 Wi-Fi を切断してください。"
        elif robot.ready and self.available and not self.initial:
            note = "通常版にUSB接続中です。実機を歩かせるには下の「歩行で起動」を使います。"
        else:
            note = "上のボタンで操作画面を開きます。本体は再起動しません。"
        self.screen_note.configure(text=blocked or note)
        if active and robot.conversation.turn is not None:
            blocked = "起動先を変更する場合は、先に会話を終了してください。"
        issue = blocked or ("" if self.port else "起動先の変更にはUSB接続とCOMポートの選択が必要です。")
        self.info.set((issue or f"対象  {self.port}　起動後もダンスや歩行は自動で始まりません。") if
                      self.available else "通常版の接続には上部の「接続」を使います。")
        allow = self.available and self.ok.get() and not issue
        self.normal.state(["!disabled"] if allow and not self.app.robot.ready else ["disabled"])
        self.walk.state(["!disabled"] if allow and not self.initial else ["disabled"])
        self.wifi.state(["disabled"] if robot.session or robot.walk.link else ["!disabled"])
        self.usb.state(["disabled"] if robot.session or robot.walk.link or not self.port else ["!disabled"])

    def close(self):
        if not self.running:
            self.window.grab_release()
            self.window.destroy()
            self.app.mode_dialog = None

    def select_mode(self, mode):
        if self.running:
            return
        self.refresh()
        if self.buttons[mode].instate(["disabled"]):
            return
        app = self.app
        self.close()
        if mode == "llm":
            # Selecting the open conversation again must preserve an active turn.
            app.show_page(app.robot.conversation.page_name)
        elif mode == "walk":
            walk = app.robot.walk
            if app.views.current != "歩行":
                app.show_page("歩行")
                # Last boot is a hint only. Never connect or arm automatically.
                live = not app.robot.session and last_mode() == "歩行"
                if not walk.link and walk.live != live:
                    walk.switch(live)
                if app.robot.session:
                    app.port_message.set("歩行の3Dプレビューです。実機の歩行には歩行版の起動とWi-Fi接続が必要です。")
        elif self.current == "llm" and app.before_conversation != "歩行":
            app.leave_conversation()
        else:
            app.show_page("ホーム")

    def direct(self):
        self.close()
        self.app.connect_robot(direct=True)

    def join(self):
        self.close()
        self.app.connect_walk()

    def start(self, target):
        if target not in ("normal", "walk"):
            raise ValueError("起動先が不明です。")
        self.refresh()
        button = self.normal if target == "normal" else self.walk
        if self.running or button.instate(["disabled"]):
            return
        if not self.app.robot.disconnect():
            self.info.set("通信の終了を待ってから、もう一度お試しください。")
            return
        self.target = target
        self.running = True
        for widget in (self.normal, self.walk, self.back, self.wifi, self.usb, self.confirm, *self.buttons.values()):
            widget.state(["disabled"])
        self.info.set("USB接続を確認しています。完了までUSBを抜かないでください。")
        self.bar.pack(fill="x", pady=(10,0))
        self.bar.start(12)
        self.messages = queue.SimpleQueue()
        threading.Thread(target=switch_worker, args=(self.port, target, self.initial, self.messages),
                         daemon=False).start()
        self.window.after(80, self.poll)

    def poll(self):
        while not self.messages.empty():
            kind, value = self.messages.get()
            if kind == "progress":
                self.info.set(value)
                continue
            self.running = False
            self.bar.stop()
            self.bar.pack_forget()
            if not value:
                msg = self.info.get()
                self.ok.set(False)
                self.back.state(["!disabled"])
                self.confirm.state(["!disabled"])
                self.refresh()
                self.info.set(msg + "\n記録は walking フォルダの switch.log にあります。")
                return
            self.close()
            app = self.app
            if self.target == "normal":
                if app.views.current in ("歩行", app.robot.conversation.page_name):
                    app.show_page("ホーム")
                app.port.set(self.port)
                app.connect_robot(direct=True)
            else:
                app.show_page("歩行")
                app.robot.walk.switch(True)
                app.robot.walk.set_speed(True,10)
                app.robot.walk.update("本体の起動を確認後、電源を切ってUSBを外し、台を装着してください。")
                app.port_message.set("歩行版を選びました。台の装着後に電源を入れ、実機 Wi-Fi の「接続」を押してください。")
            return
        self.window.after(80, self.poll)

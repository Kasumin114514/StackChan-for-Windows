"""Windows dashboard for USB controls, local conversation and Strider."""
import ctypes
import os
from pathlib import Path
import re
import sys
import tkinter as tk
from tkinter import messagebox, ttk
import winreg

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "最初にお読みください.txt"


def serial_ports():
    try:
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DEVICEMAP\SERIALCOMM")
    except FileNotFoundError:
        return []
    ports = set()
    with key:
        for index in range(winreg.QueryInfoKey(key)[1]):
            try:
                _, port, kind = winreg.EnumValue(key, index)
            except OSError as error:
                if error.winerror == 259:  # A device disconnected while enumerating.
                    break
                raise
            if kind == winreg.REG_SZ and re.fullmatch(r"COM[1-9][0-9]*", port, re.IGNORECASE):
                ports.add(port.upper())
    return sorted(ports, key=lambda port: int(port[3:]))


class StartScreen:
    def __init__(self, window):
        from robot_controls import RobotTabs
        import dashboard as ui

        self.window = window
        self.ui = ui
        window.title("StackChan | ｽﾀｯｸﾁｬﾝ")
        window.geometry("1240x720")
        window.minsize(1024, 650)
        self.style = ui.configure_theme(window)
        self.style.configure("Connected.Paper.TLabel", foreground="#245d41")
        self.style.configure("Compact.TButton", padding=(12, 4))
        self.style.configure("Nav.TButton", padding=(12, 5))
        self.style.configure("Menu.TButton", padding=(7, 4))
        # Both navigation surfaces use the same page keys. Displaying a page
        # never selects a boot slot and never starts a physical action.
        self.groups = (
            ("表情と反応", "face", ("表情・音量", "なでなで")),
            ("音声", "speech", ("セリフ",)),
            ("動き", "neck", ("首の操作", "ダンス", "歩行")),
            ("カメラ", "camera", ("顔追従",)),
        )

        shell = ttk.Frame(window)
        shell.pack(fill="both", expand=True)
        sidebar = ttk.Frame(shell, style="Sidebar.TFrame", padding=(14, 14, 14, 12))
        sidebar.pack(side="left", fill="y")
        brand = ttk.Frame(sidebar, style="Sidebar.TFrame", padding=(4, 0, 4, 12))
        brand.pack(fill="x")
        ui.tool_icon(brand, "face", ui.YELLOW, ui.SIDEBAR).pack(side="left", padx=(0, 9))
        ttk.Label(brand, text="StackChan", style="Brand.Sidebar.TLabel").pack(side="left")
        ttk.Separator(shell, orient="vertical").pack(side="left", fill="y")
        content = ttk.Frame(shell)
        content.pack(side="left", fill="both", expand=True)

        row = ttk.Frame(content, style="Paper.TFrame", padding=(20, 10))
        row.pack(fill="x")
        ttk.Label(row, text="USB接続", style="Heading.Paper.TLabel").pack(side="left", padx=(0, 12))
        self.port = ttk.Combobox(row, width=10, state="readonly", postcommand=self.refresh_ports)
        self.port.pack(side="left", padx=(0, 8))
        self.port.bind("<<ComboboxSelected>>", self.port_selected)
        ttk.Button(row, text="再検索", width=7, command=self.refresh_ports).pack(side="left", padx=(0, 8))
        self.start_button = ttk.Button(row, text="接続", width=7, style="Primary.TButton", command=self.connect_robot)
        self.start_button.pack(side="left", padx=(0, 6))
        self.stop_button = ttk.Button(row, text="切断", width=7, command=self.disconnect_robot)
        self.stop_button.pack(side="left", padx=(0, 6))
        self.camera_button = ttk.Button(row, text="カメラON", width=10, command=self.toggle_camera)
        self.camera_button.pack(side="left")
        self.mode_dialog = None
        self.before_conversation = "ホーム"
        self.style.configure("Conversation.TButton", background=ui.LILAC, foreground="#4b3067",
                             font=(ui.FONT, 10, "bold"), padding=(12, 4))
        self.style.configure("Walking.TButton", background="#f7e7ac", foreground="#614704",
                             font=(ui.FONT, 10, "bold"), padding=(12, 4))
        self.mode_button = ttk.Button(row, text="モード切替", style="Compact.TButton", command=self.open_modes)
        self.mode_button.pack(side="left", padx=(8,0))
        self.connection = ttk.Label(row, style="Muted.Paper.TLabel")
        self.connection.pack(side="right", padx=(8, 0))
        ttk.Separator(content).pack(fill="x")

        self.port_message = tk.StringVar(window)
        footer = ttk.Frame(content, style="Paper.TFrame", padding=(20, 9))
        footer.pack(side="bottom", fill="x")
        ttk.Separator(content).pack(side="bottom", fill="x")
        message = ttk.Label(footer, textvariable=self.port_message, style="Muted.Paper.TLabel")
        message.pack(fill="x")
        footer.bind("<Configure>", lambda event: message.configure(wraplength=max(1, event.width - 40)))

        workspace = ttk.Frame(content, padding=(20, 16))
        workspace.pack(fill="both", expand=True)
        workspace.rowconfigure(0, weight=1)
        workspace.columnconfigure(0, weight=1)
        workspace.columnconfigure(1, minsize=246)
        workspace.bind("<Configure>", lambda event: workspace.columnconfigure(
            1, minsize=max(246, min(310, event.width - 620))))
        self.views = ui.ViewStack(workspace)
        self.views.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        side = ttk.Frame(workspace)
        side.grid(row=0, column=1, sticky="nsew")
        camera_panel = ui.card(side, padding=14)
        camera_panel.pack(fill="x")
        self.nav = {}
        self.guide_button = ttk.Button(sidebar, text="使い方・初回セットアップ", style="Nav.TButton",
                                       command=self.open_guide)
        self.guide_button.pack(side="bottom", fill="x", pady=(5, 0))
        menu = ttk.Frame(sidebar, style="Sidebar.TFrame")
        menu.pack(fill="both", expand=True)
        menu.columnconfigure(0, weight=1)
        row = 0
        for title, kind, pages in (("", "", ("ホーム",)), *self.groups):
            if title:
                head = ttk.Label(menu, text=title, style=f"{kind}.Sidebar.TLabel")
                head.grid(row=row, column=0, sticky="ew", pady=(9, 3))
                row += 1
            for name in pages:
                button = ttk.Button(menu, text=name, style="Nav.TButton",
                                    command=lambda page=name: self.show_page(page))
                button.grid(row=row, column=0, sticky="nsew", pady=(0, 1))
                # Allow the rows to shrink proportionally on short displays.
                menu.rowconfigure(row, weight=1, uniform="nav")
                row += 1
                self.nav[name] = button

        self.build_home()
        self.robot = RobotTabs(window, self.views, self.port_message, camera_panel)
        self.robot.conversation.back_button.configure(command=self.leave_conversation)
        self.robot.walk.mount_pad(side)
        self.port_message.trace_add("write", self.update_connection)
        self.robot.camera_status.trace_add("write", self.update_camera_button)
        self.show_page("ホーム")
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh_ports()

    def leave_conversation(self):
        if self.views.current == self.robot.conversation.page_name:
            self.show_page(self.before_conversation)

    def show_page(self, name):
        if name == self.views.current:
            return
        conversation = self.robot.conversation
        entering = name == conversation.page_name
        leaving = self.views.current == conversation.page_name
        if entering:
            self.before_conversation = self.views.current or "ホーム"
        if name != "顔追従":
            self.robot.stop_follow()
        if self.views.current == "歩行":
            show_usb_hint = self.robot.session is None and not self.robot.walk.link
            self.robot.walk.leave()
            if show_usb_hint:
                self.port_message.set("未接続")
        if self.views.current == "ダンス":
            self.robot.dance.stop()
        if leaving:
            conversation.reset_connection(False)
        self.views.show(name)
        self.mode_button.configure(style="Conversation.TButton" if entering else
                                   "Walking.TButton" if name == "歩行" else "Compact.TButton")
        for title, button in self.nav.items():
            button.state(["selected"] if title == name else ["!selected"])
        if entering:
            conversation.enter()
        if (entering or leaving) and not self.robot.session:
            self.port_selected()

    def build_home(self):
        ui = self.ui
        page = ttk.Frame(self.views)
        self.views.add(page, text="ホーム")
        hero = ttk.Frame(page, style="Hero.TFrame", padding=(24, 20))
        hero.pack(fill="x")
        art = tk.Canvas(hero, width=234, height=190, background="#f9f0d4", highlightthickness=0)
        art.pack(side="right", fill="both", expand=True, padx=(12, 0))
        art.bind("<Configure>", lambda event: ui.draw_robot(art, event))
        copy = ttk.Frame(hero, style="Hero.TFrame", relief="flat", borderwidth=0)
        copy.pack(side="left", fill="y")
        ttk.Label(copy, text="ｽﾀｯｸﾁｬﾝを\n操作する", style="Title.Hero.TLabel").pack(anchor="w")
        ttk.Label(copy, text="通常はUSB、歩行はWi-Fi。\n会話や歩行は「モード切替」から。",
                  style="Muted.Hero.TLabel").pack(anchor="w", pady=(6, 14))
        actions = ttk.Frame(copy, style="Hero.TFrame")
        actions.pack(anchor="w")
        self.hero_button = ttk.Button(actions, text="USB接続", style="Primary.TButton", command=self.connect_from_home)
        self.hero_button.pack(side="left")
        self.walk_button = ttk.Button(actions, text="歩行 Wi-Fi 接続", style="Compact.TButton", command=self.connect_walk)
        self.walk_button.pack(side="left", padx=(8,0))

        ttk.Label(page, text="操作メニュー", style="Heading.TLabel").pack(anchor="w", pady=(20, 8))
        cards = ttk.Frame(page)
        cards.pack(fill="x")
        cards.columnconfigure((0, 1), weight=1, uniform="tool")
        self.home_links = {}
        for index, (title, kind, pages) in enumerate(self.groups):
            row, column = divmod(index, 2)
            tile = ui.card(cards, padding=(11, 10))
            tile.grid(row=row, column=column, sticky="nsew", padx=(0, 10 if column == 0 else 0), pady=(0, 9))
            heading = ttk.Frame(tile, style="Paper.TFrame")
            heading.pack(fill="x")
            ui.tool_icon(heading, kind, ui.SECTION_COLORS[kind][1]).pack(side="left", padx=(0, 9))
            ttk.Label(heading, text=title, style="Heading.Paper.TLabel").pack(side="left")
            links = ttk.Frame(tile, style="Paper.TFrame")
            links.pack(fill="x", pady=(8, 0))
            for i, name in enumerate(pages):
                links.columnconfigure(i, weight=1)
                link = ttk.Button(links, text=name, style="Menu.TButton", width=0,
                                  command=lambda page=name: self.show_page(page))
                link.grid(row=0, column=i, sticky="ew", padx=(4 if i else 0, 0))
                self.home_links[name] = link

    def open_modes(self):
        from mode_panel import ModeDialog, busy
        if self.mode_dialog:
            self.mode_dialog.window.lift()
            return
        issue = busy(self.robot)
        if issue:
            self.port_message.set(issue)
            return
        if not self.port.get():
            self.refresh_ports()
        self.mode_dialog = ModeDialog(self)

    def connect_walk(self):
        if self.robot.session:
            self.port_message.set("「モード切替」から「歩行で起動」を選んでください。")
            return
        self.show_page("歩行")
        w = self.robot.walk
        if not w.link:
            w.switch(True)
            w.connect()

    def connect_from_home(self):
        if self.robot.ready:
            self.show_page("表情・音量")
        elif self.port.get():
            self.connect_robot()
        else:
            self.port.focus_set()
            self.port_message.set("上のUSB接続欄で、本体のCOMポートを選んでください。")

    def update_connection(self, *_trace):
        session = self.robot.session
        ready = self.robot.ready
        selected = self.port.get()
        walk = self.robot.walk.link
        self.connection.configure(
            text=(("● 歩行 Wi-Fi" if self.robot.walk.state else "Wi-Fi 接続中…") if walk else f"● {session.port} 通常" if ready else
                  ("接続処理中…" if session else "○  未接続")),
            style="Connected.Paper.TLabel" if ready or self.robot.walk.state else "Muted.Paper.TLabel")
        self.start_button.state(["!disabled"] if not walk and selected and (not session or session.port != selected)
                                else ["disabled"])
        self.stop_button.state(["!disabled"] if session or walk else ["disabled"])
        self.hero_button.configure(text="表情・音量を開く" if ready else "USB接続")
        self.hero_button.state(["disabled"] if walk or (session and not ready) else ["!disabled"])
        self.walk_button.state(["disabled"] if session else ["!disabled"])
        self.update_camera_button()

    def update_camera_button(self, *_trace):
        active = self.robot.camera_started is not None
        self.camera_button.configure(text="カメラOFF" if active else "カメラON",
                                     style="Primary.TButton" if active else "TButton")
        ready = self.robot.ready and self.robot.camera_available
        self.camera_button.state(["!disabled"] if ready else ["disabled"])

    def toggle_camera(self):
        self.robot.toggle_camera()

    def connect_robot(self, direct=False):
        port = self.port.get()
        if port and not direct and not self.robot.session:
            from mode_panel import last_mode, paired_port
            if last_mode() != "通常" and paired_port([port]):
                self.open_modes()
                return
        if port:
            self.robot.connect(port)
            self.update_connection()

    def disconnect_robot(self):
        self.robot.disconnect()

    def close(self):
        if self.mode_dialog:
            self.mode_dialog.window.lift()
            return
        if self.robot.disconnect():
            self.window.destroy()

    def refresh_ports(self):
        selected = self.port.get()
        try:
            ports = serial_ports()
            message = "" if ports else "COMポートが見つかりません。USB接続を確認し、再検索してください。"
        except OSError:
            ports = []
            message = "COMポートを取得できませんでした。USB接続を確認し、再検索してください。"
        self.port.configure(values=ports)
        if selected not in ports:
            from mode_panel import paired_port
            self.port.set(paired_port(ports) or (ports[0] if len(ports) == 1 else ""))
        self.port_selected()
        if message and self.views.current not in ("歩行", self.robot.conversation.page_name):
            self.port_message.set(message)

    def port_selected(self, _event=None):
        selected = self.port.get()
        if self.views.current == self.robot.conversation.page_name and not self.robot.session:
            self.port_message.set("文字での会話にはLAN接続を使います。音声を使うときは通常版の本体をUSB接続してください。")
        elif self.views.current == "歩行" and self.robot.session is None:
            self.robot.walk.hint()
            self.update_connection()
        elif self.robot.session is None:
            from mode_panel import last_mode
            mode = last_mode()
            hint = "歩行版から戻すには「モード切替」→「通常で起動」を選択。" if mode == "歩行" else (
                "通常版を使うには「接続」を押してください。" if mode else "起動先を変更するには「モード切替」を開いてください。")
            self.port_message.set(f"{selected} を選択中。{hint}" if selected else
                                  "本体を抜き差しして、一覧で増減するCOMポートを選んでください。")
        else:
            self.update_connection()

    def open_guide(self):
        try:
            os.startfile(GUIDE)
        except OSError as error:
            messagebox.showerror("使い方を開けませんでした", str(error), parent=self.window)


def main():
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    window = tk.Tk()
    try:
        StartScreen(window)
    except (ImportError, OSError, ValueError) as error:
        messagebox.showerror("StackChan を起動できませんでした", str(error), parent=window)
        window.destroy()
        return 1
    window.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())

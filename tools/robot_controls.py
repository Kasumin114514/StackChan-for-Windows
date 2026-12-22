"""USB connection and controls on the main StackChan app screen."""

import base64
import json
from pathlib import Path
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

import dashboard as ui
from avatar_gallery import FaceGallery
from pet_panel import PetPanel
from dance_panel import DancePanel
from dance_mode import save_log
from walk_panel import WalkPanel
from avatar_faces import INTERVAL, SEQUENCE, encode_frames
from conversation import ConversationTab
from face_tracking import (DEAD_ZONE, DEFAULT_FACE_SENSITIVITY, DEFAULT_FOLLOW_SPEED, MAX_FACE_SENSITIVITY,
                           MAX_FOLLOW_SPEED, MIN_FACE_SENSITIVITY, NECK_HOME, NECK_LIMITS, FaceDetector, follow_target)
from microphone import read_packet, record_microphone, stop_microphone
from neck_preview import NeckPreview
from speech import synthesize
from speech_voices import DEFAULT, make_speech
from voice_picker import VoicePicker


PY_SERIAL_WHEEL = Path(__file__).resolve().parent / "wheels" / "pyserial-3.5-py2.py3-none-any.whl"
sys.path.insert(0, str(PY_SERIAL_WHEEL))
import serial


YAW_LIMIT, PITCH_LIMIT = NECK_LIMITS
POSE_INTERVAL = 0.115
POSE_TIMEOUT = 0.8
CAMERA_INTERVAL = 0.12
FOLLOW_INTERVAL = 0.55  # The firmware gives each neck command 500 ms to move.


class RobotSession:
    def __init__(self, port):
        self.port = port
        self.results = queue.SimpleQueue()
        self.requests = {}
        self.sprite_base = 0
        self.changed = threading.Event()
        self.stopping = threading.Event()
        self.lock = threading.Lock()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def submit(self, name, *request):
        with self.lock:
            self.requests[name] = request
        self.changed.set()

    def discard(self, *names):
        with self.lock:
            for name in names:
                self.requests.pop(name, None)

    def exchange(self, connection, command, field, *, capture=False, payload=None, drain=False):
        connection.write((command + "\n").encode("ascii"))
        until = time.monotonic() + (0.8 if drain and not capture else 4)
        buffer = bytearray()
        jpeg = None
        payload_sent = False
        while (drain or payload is not None or not self.stopping.is_set()) and time.monotonic() < until:
            line, _ = read_packet(connection, buffer, until)
            if not line:
                continue
            if payload is not None and line == b"READY":
                if payload_sent:
                    raise RuntimeError("データの送信準備が重複しました。")
                # Finish an accepted binary transfer before closing this USB connection.
                for index in range(0, len(payload), 1024):
                    chunk = payload[index:index + 1024]
                    if connection.write(chunk) != len(chunk):
                        raise RuntimeError("データの送信が途中で終了しました。")
                    time.sleep(.005)
                payload_sent = True
                until = time.monotonic() + 4
                continue
            if capture and line.startswith(b"IMG:"):
                size = line[4:].strip()
                if jpeg is not None or not size.isdigit() or len(size) > 6 or not 4 <= int(size) <= 256 * 1024:
                    raise RuntimeError("カメラのJPEGサイズが不正です。")
                jpeg = bytearray()
                while len(jpeg) < int(size):
                    if not drain and self.stopping.is_set():
                        return None
                    if time.monotonic() >= until:
                        raise RuntimeError("カメラ画像の受信が途中で終了しました。")
                    jpeg.extend(connection.read(int(size) - len(jpeg)))
                continue
            try:
                reply = json.loads(line)
            except (UnicodeError, ValueError):
                continue
            if not isinstance(reply, dict):
                continue
            if "event" in reply:
                if reply["event"] == "neck_position":
                    self.results.put(("pose", reply))
                continue
            if reply.get("status") in ("error", "unsupported"):
                return reply
            if field in reply:
                if payload is not None and (not payload_sent or reply.get("status") != "ok" or reply.get("size") != len(payload)):
                    raise RuntimeError("本体が受け取ったデータのサイズが一致しません。")
                if capture:
                    if (reply.get("status") != "ok" or reply["format"] != "jpeg" or jpeg is None or
                            len(jpeg) != reply.get("size") or not jpeg.startswith(b"\xff\xd8") or
                            not jpeg.endswith(b"\xff\xd9")):
                        raise RuntimeError("カメラの応答とJPEGデータが一致しません。")
                    reply["jpeg"] = jpeg
                return reply
        if drain or not self.stopping.is_set():
            if command == "STATUS":
                raise RuntimeError("USBの応答がありません。歩行版から戻すには「モード切替」→「通常で起動」を選んでください。")
            raise RuntimeError(f"本体から {command.partition(':')[0]} の応答がありません。")
        return None

    def show_face(self, connection, style):
        """Keep the previous loop playing until the entire new set has arrived."""
        if style is None:
            reply = self.exchange(connection, "FACE:reset", "face_reset")
            if reply and reply.get("status") == "ok" and reply["face_reset"] is not True:
                return {"status": "error", "error": "face reset"}
            return reply
        if style.native:
            ratios = ",".join(map(str, style.ratios))
            reply = self.exchange(connection, f"FACE_STYLE:{style.key},{ratios}", "face_style")
            if reply and reply.get("status") == "ok" and (
                    reply["face_style"] is not True or reply.get("face", style.key) != style.key):
                return {"status": "error", "error": "face style"}
            return reply
        # Use the same READY / payload / size acknowledgement as WAV. Complete
        # each accepted packet even if the user changes selection or disconnects.
        try:
            frames = encode_frames(style)
        except (OSError, ValueError, MemoryError):
            return {"status": "error", "error": "face encode"}
        base = self.sprite_base
        invalid = {"status": "error", "error": "face acknowledgement"}
        for index, jpeg in enumerate(frames):
            with self.lock:
                if "face" in self.requests or self.stopping.is_set():
                    return None
            slot = base + index
            reply = self.exchange(connection, f"SIMG:{slot},{len(jpeg)}", "sprite_image", payload=jpeg)
            if not reply or reply.get("status") != "ok":
                return reply
            if reply["sprite_image"] != slot:
                return invalid
        if self.stopping.is_set():
            return None
        reply = self.exchange(connection, f"SFRAME:{base}", "sprite_frame")
        if not reply or reply.get("status") != "ok":
            return reply
        if reply["sprite_frame"] != base or reply.get("size") != len(frames[0]):
            return invalid
        self.sprite_base = 4 if base == 0 else 0
        if style.animate and not self.stopping.is_set():
            slots = ",".join(str(base+i) for i in SEQUENCE)
            reply = self.exchange(connection, f"SANIM:{INTERVAL},{slots}", "sprite_anim")
            if not reply or reply.get("status") != "ok":
                return reply
            if (reply["sprite_anim"] is not True or reply.get("frames") != len(SEQUENCE)
                    or reply.get("interval_ms") != INTERVAL):
                return invalid
        return reply

    def run(self):
        detector = None
        try:
            connection = serial.Serial(baudrate=921600, timeout=0.2, write_timeout=0.5)
            connection.port = self.port
            connection.dtr = False
            connection.rts = False
            with connection:
                status = self.exchange(connection, "STATUS", "version")
                if status is None:
                    return
                if "version" not in status or "servo" not in status:
                    raise RuntimeError("撮影用ファームの状態を読み取れませんでした。")
                if status.get("mic_recording"):
                    stop_microphone(connection, bytearray())
                self.results.put(("status", status))
                last_neck = 0.0
                dance = None

                def dance_exchange(command, field):
                    # Complete a move already in flight and allow restoration during close().
                    return self.exchange(connection, command, field, drain=True)

                def dance_result(data):
                    self.results.put(("dance", (dance, data)))
                    if data.get("done"):
                        save_log(dance, data["message"])

                while dance is not None or not self.stopping.is_set():
                    delay = .2
                    if dance is not None:
                        if self.stopping.is_set():
                            dance.cancel.set()
                        delay = dance.poll(dance_exchange, dance_result)
                        if dance.done:
                            dance = None
                            continue
                    self.changed.wait(min(.2, delay))
                    if self.stopping.is_set() or (dance is not None and dance.cancel.is_set()):
                        continue
                    with self.lock:
                        if not self.requests:
                            self.changed.clear()
                            continue
                        name = next((key for key in self.requests if key not in ("pose", "camera-frame") and
                                     (key != "neck" or time.monotonic() >= last_neck + 0.12)), None)
                        if name is None:
                            name = next((key for key in self.requests if key in ("pose", "camera-frame")), None)
                        request = self.requests.pop(name) if name is not None else None
                    if request is None:
                        self.stopping.wait(0.03)
                        continue
                    if name == "dance":
                        dance, = request
                        continue
                    if name == "face":
                        style, = request
                        reply = self.show_face(connection, style)
                        if reply is not None:
                            if style is not None:
                                reply["face_label"] = style.name
                            self.results.put((name if style is not None else "reset", reply))
                        continue
                    if name == "camera-frame":
                        token, bounds, sensitivity = request
                        started = time.monotonic()
                        try:
                            if detector is None:
                                detector = FaceDetector()
                        except (OSError, RuntimeError) as error:
                            self.results.put((name, (token, started, sensitivity, None, str(error))))
                            continue
                        image = self.exchange(connection, "CAPTURE", "format", capture=True, drain=dance is not None)
                        if image is None:
                            continue
                        if image.get("status") != "ok":
                            self.results.put((name, (token, started, sensitivity, None,
                                                     "本体からカメラ画像を取得できませんでした。")))
                            continue
                        try:
                            frame = detector.detect(image["jpeg"], image["width"], image["height"], bounds, sensitivity)
                            self.results.put((name, (token, started, sensitivity, frame, "")))
                        except (OSError, ValueError, KeyError):
                            detector.close()
                            detector = None
                            self.results.put((name, (token, started, sensitivity, None,
                                                     "カメラ画像の顔検出に失敗しました。")))
                        continue
                    if name == "conversation-mic":
                        turn, finish = request
                        if turn.is_set():
                            continue
                        current = self.exchange(connection, "STATUS", "version")
                        if current is None:
                            continue
                        try:
                            if current.get("playing") or current.get("queued"):
                                raise ValueError("前の音声の再生が終わってから話してください。")
                            notify = lambda: self.results.put(("conversation-recording", turn))
                            wav = record_microphone(connection, finish, turn, self.stopping, notify)
                            if wav is not None:
                                self.results.put((name, (turn, wav, "")))
                        except ValueError as error:
                            self.results.put((name, (turn, None, str(error))))
                        continue
                    if name in ("speech", "conversation-speech"):
                        text, *options = request
                        turn = options[0] if name == "conversation-speech" else None
                        if turn is not None and turn.is_set():
                            continue
                        try:
                            if name == "speech":
                                audio = make_speech(text, self.stopping, options[0] if options else DEFAULT)
                            else:
                                audio = synthesize(text, self.stopping)
                            if audio is None or self.stopping.is_set() or (turn is not None and turn.is_set()):
                                continue
                        except (OSError, ValueError) as error:
                            reply = {"message": str(error)}
                        else:
                            reply = self.exchange(connection, f"WAV:{len(audio)}", "size", payload=audio)
                        if reply is not None:
                            self.results.put((name, (turn, reply) if turn is not None else reply))
                        continue
                    if name == "follow-neck":
                        tracking, command = request
                        reply = self.exchange(connection, command, "neck_sent")
                        if reply is not None:
                            self.results.put((name, (tracking, reply)))
                        continue
                    command, field = request
                    reply = self.exchange(connection, command, field)
                    if reply is not None:
                        self.results.put((name, reply))
                    if name == "neck":
                        last_neck = time.monotonic()
        except (OSError, RuntimeError) as error:
            if not self.stopping.is_set():
                self.results.put(("connection-error", str(error)))
        finally:
            if detector is not None:
                detector.close()

    def close(self):
        self.stopping.set()
        self.changed.set()
        self.thread.join(timeout=1)
        return not self.thread.is_alive()


class RobotTabs:
    def __init__(self, root, views, state, camera_panel):
        self.root = root
        self.state = state
        self.session = None
        self.ready = False
        self.calibrated = False
        self.neck_available = False
        self.neck_feedback = False
        self.camera_available = False
        self.position = (0, 0)
        self.measured = None
        self.sample_time = 0.0
        self.next_read = 0.0
        self.camera_started = None
        self.camera_waiting = False
        self.next_capture = 0.0
        self.camera_frame = None
        self.camera_photo = None
        self.follow_started = None
        self.follow_pending = False
        self.next_follow = 0.0
        self.speech_busy = False
        self.previous_face = None
        self.previous_follow_move = None
        self.dragging = False
        self.neck_timer = None
        self.volume_timer = None
        self.volume = tk.DoubleVar(root, value=0)
        self.volume_text = tk.StringVar(root, value="—")
        self.angles = tk.StringVar(root, value="左右 0°　上下 0°")
        self.neck_buttons = []
        self.gallery = FaceGallery(views, self)
        self.build_neck_tab(views)
        self.build_camera_panel(camera_panel)
        self.build_follow_tab(views)
        self.build_speech_tab(views)
        self.pet = PetPanel(views, self)
        self.dance = DancePanel(views, self)
        self.walk = WalkPanel(views, self)
        self.conversation = ConversationTab(root, views, self)
        self.enable_controls()
        root.after(60, self.refresh)

    def build_neck_tab(self, views):
        page = ttk.Frame(views)
        self.neck_page = page
        views.add(page, text="首の操作")
        ui.page_heading(page, "首の操作", "パッドをクリック・ドラッグするか、矢印キーで首を動かします。")
        row = ttk.Frame(page)
        row.pack(fill="x")
        row.columnconfigure((0, 1), weight=1, uniform="neck")
        motion = ui.card(row, padding=(14, 12))
        motion.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        ttk.Label(motion, textvariable=self.angles, style="Heading.Paper.TLabel").pack(anchor="w", pady=(0, 8))
        self.pad = tk.Canvas(motion, width=274, height=212, background="#30332a",
                             highlightthickness=2, highlightbackground=ui.BORDER,
                             highlightcolor="#977628", takefocus=True)
        self.pad.pack(fill="x")
        self.pad.bind("<Configure>", lambda _event: self.draw_pad())
        self.pad.bind("<ButtonPress-1>", self.press_pad)
        self.pad.bind("<B1-Motion>", self.drag_pad)
        self.pad.bind("<ButtonRelease-1>", self.release_pad)
        for key, delta in {"Left": (-5, 0), "Right": (5, 0), "Up": (0, 3), "Down": (0, -3)}.items():
            self.pad.bind(f"<{key}>", lambda _event, direction=delta: self.step_neck(direction))
        ttk.Label(motion, text="● 目標　○ 実機　　左右 ±100° / 上下 ±30°",
                  style="Muted.Paper.TLabel").pack(anchor="w", pady=(9, 0))
        preview = ui.card(row, padding=(14, 12))
        preview.grid(row=0, column=1, sticky="nsew")
        self.measured_text = tk.StringVar(self.root)
        self.pose_hint = tk.StringVar(self.root)
        ttk.Label(preview, textvariable=self.measured_text, style="Heading.Paper.TLabel").pack(
            anchor="w", pady=(0, 8))
        self.preview = NeckPreview(preview)
        self.preview.pack(fill="x")
        ttk.Label(preview, textvariable=self.pose_hint, style="Muted.Paper.TLabel").pack(anchor="w", pady=(7, 0))

        actions = ui.card(page, padding=(14, 10))
        actions.pack(fill="x", pady=(12, 0))
        home_row = ttk.Frame(actions, style="Paper.TFrame")
        home_row.pack(fill="x")
        for text, command, style in ((f"ホームに戻す（上 +{NECK_HOME[1]}°）", self.home, "Primary.TButton"),
                                     ("首の保持を解除", self.release, "TButton"),
                                     ("水平位置を登録", self.save_home, "TButton")):
            button = ttk.Button(home_row, text=text, command=command, style=style)
            button.pack(side="left", padx=(0, 8))
            self.neck_buttons.append(button)

    def build_camera_panel(self, panel):
        header = ttk.Frame(panel, style="Paper.TFrame")
        header.pack(fill="x", pady=(0, 9))
        ttk.Label(header, text="内蔵カメラ", style="Heading.Paper.TLabel").pack(side="left")
        self.camera_status = tk.StringVar(self.root, value="OFF")
        self.camera_status_label = ttk.Label(header, textvariable=self.camera_status, style="Muted.Paper.TLabel")
        self.camera_status_label.pack(side="right")
        self.camera_canvas = tk.Canvas(panel, width=216, height=210, background="#292c24", highlightthickness=0)
        self.camera_canvas.pack(fill="x")
        self.camera_canvas.bind("<Configure>", lambda _event: self.draw_camera())
        toolbar = ttk.Frame(panel, style="Paper.TFrame")
        toolbar.pack(fill="x", pady=(10, 0))
        self.camera_button = ttk.Button(toolbar, text="ONにする", style="Primary.TButton", command=self.toggle_camera)
        self.camera_button.pack(side="right")
        self.camera_text = tk.StringVar(self.root)
        caption = ttk.Label(toolbar, textvariable=self.camera_text, style="Muted.Paper.TLabel", wraplength=116)
        caption.pack(side="left", fill="x", expand=True, padx=(0, 6))
        toolbar.bind("<Configure>", lambda event: caption.configure(
            wraplength=max(80, event.width - self.camera_button.winfo_reqwidth() - 6)))

    def build_follow_tab(self, views):
        page = ttk.Frame(views)
        self.follow_page = page
        views.add(page, text="顔追従")
        ui.page_heading(page, "顔追従", "有効にすると、検出した顔の方向へ首を向けます。")
        detection = ui.card(page, padding=16)
        detection.pack(fill="x", pady=(0, 10))
        self.face_sensitivity = tk.IntVar(self.root, value=DEFAULT_FACE_SENSITIVITY)
        self.sensitivity_slider = self.build_follow_slider(
            detection, "顔検出の感度", self.face_sensitivity,
            (MIN_FACE_SENSITIVITY, MAX_FACE_SENSITIVITY), ("低め", "高め"))
        ttk.Label(detection, text="枠が出にくいときは上げ、誤検出が多いときは下げます。",
                  style="Muted.Paper.TLabel", wraplength=360).pack(anchor="w")

        options = ui.card(page, padding=16)
        options.pack(fill="x")
        self.follow_speed = tk.IntVar(self.root, value=DEFAULT_FOLLOW_SPEED)
        self.speed_slider = self.build_follow_slider(
            options, "首の動く速さ", self.follow_speed, (1, MAX_FOLLOW_SPEED), ("ゆっくり", "速く"))
        self.follow_button = ttk.Button(options, text="顔追従を開始", style="Primary.TButton",
                                        command=self.toggle_follow)
        self.follow_button.pack(anchor="w")
        self.follow_text = tk.StringVar(self.root, value="「顔追従を開始」で顔を画面の中央に合わせます。")
        status = ttk.Label(options, textvariable=self.follow_text, style="Muted.Paper.TLabel")
        status.pack(fill="x", pady=(9, 0))
        options.bind("<Configure>", lambda event: status.configure(wraplength=max(1, event.width - 32)))

    def build_follow_slider(self, parent, title, variable, value_range, labels):
        ttk.Label(parent, text=title, style="Heading.Paper.TLabel").pack(anchor="w")
        row = ttk.Frame(parent, style="Paper.TFrame")
        row.pack(fill="x", pady=(0, 5))
        ttk.Label(row, text=labels[0], style="Muted.Paper.TLabel").pack(side="left", padx=(0, 9))
        ttk.Label(row, text=labels[1], style="Muted.Paper.TLabel").pack(side="right", padx=(9, 0))
        scale = tk.Scale(row, from_=value_range[0], to=value_range[1], resolution=1,
                         variable=variable, orient="horizontal", background=ui.PAPER,
                         foreground=ui.INK, troughcolor="#e6e0cd", activebackground=ui.YELLOW,
                         borderwidth=1, relief="flat", highlightthickness=1,
                         highlightbackground=ui.PAPER, highlightcolor=ui.MUTED)
        scale.pack(side="left", fill="x", expand=True)
        variable.trace_add("write", self.follow_settings_changed)
        return scale

    def build_speech_tab(self, views):
        page = ttk.Frame(views)
        views.add(page, text="セリフ")
        ui.page_heading(page, "セリフ", "声を選んでPCで試聴できます。文章が空のときはサンプルを読み上げます。")
        self.voice_picker = VoicePicker(page, self)
        body = self.voice_picker.card
        editor = ttk.Frame(body, style="Paper.TFrame")
        editor.pack(fill="both", expand=True)
        self.speech_input = tk.Text(editor, width=38, height=2, undo=True, wrap="word", font=(ui.FONT, 13),
                                    background=ui.PAPER, foreground=ui.INK, insertbackground=ui.INK,
                                    highlightbackground=ui.BORDER, highlightcolor=ui.MUTED,
                                    highlightthickness=1, relief="flat", padx=10, pady=8)
        self.speech_input.pack(side="left", fill="both", expand=True)
        scrollbar = ttk.Scrollbar(editor, orient="vertical", command=self.speech_input.yview)
        scrollbar.pack(side="right", fill="y")
        self.speech_input.configure(yscrollcommand=scrollbar.set)
        self.speech_input.bind("<<Modified>>", self.speech_changed)
        self.speech_input.bind("<Control-Return>", self.speak)
        actions = ttk.Frame(body, style="Paper.TFrame")
        actions.pack(side="bottom", before=editor, fill="x", pady=(12, 0))
        self.speech_button = ttk.Button(actions, text="発言する", style="Primary.TButton", command=self.speak)
        self.speech_button.pack(side="left", padx=(0, 10))
        self.speech_text = tk.StringVar(self.root)
        ttk.Label(actions, textvariable=self.speech_text, style="Muted.Paper.TLabel", wraplength=390).pack(
            side="left", fill="x", expand=True)

    def speech_changed(self, _event):
        if self.speech_input.edit_modified():
            self.speech_input.edit_modified(False)
            self.update_speech_button()

    def update_speech_button(self):
        text = self.speech_input.get("1.0", "end-1c").strip()
        self.voice_picker.update()
        enabled = self.ready and not self.speech_busy and self.voice_picker.pending is None and bool(text)
        self.speech_button.state(["!disabled"] if enabled else ["disabled"])

    def speak(self, _event=None):
        text = self.speech_input.get("1.0", "end-1c").strip()
        if self.ready and not self.speech_busy and self.voice_picker.pending is None and text:
            self.speech_busy = True
            self.speech_text.set("音声を作成して本体へ送っています…")
            self.update_speech_button()
            self.send("speech", text, self.voice_picker.choice)
        return "break"

    def connect(self, port):
        if self.walk.link:
            self.state.set("歩行用Wi-Fiを切断し、通常ファームに戻してからUSBを接続してください。")
            return False
        if not self.disconnect():
            return False
        self.state.set(f"{port} に接続中…")
        self.session = RobotSession(port)
        return True

    def disconnect(self):
        self.walk.disconnect()
        self.dance.stop()
        self.voice_picker.cancel()
        self.pet.connection()
        self.conversation.cancel()
        self.stop_camera()
        if self.session is not None:
            if not self.session.close():
                self.state.set("本体との通信が終了するまでお待ちください。")
                return False
            self.session = None
        self.dance.connection()
        for attribute in ("volume_timer", "neck_timer"):
            timer = getattr(self, attribute)
            if timer is not None:
                self.root.after_cancel(timer)
                setattr(self, attribute, None)
        self.ready = self.neck_available = self.calibrated = self.dragging = False
        self.speech_busy = False
        self.neck_feedback = self.camera_available = False
        self.measured = None
        self.position = (0, 0)
        self.next_read = 0.0
        self.volume_text.set("—")
        self.enable_controls()
        self.state.set("未接続")
        return True

    def enable_controls(self):
        self.gallery.set_connected(self.ready)
        self.volume_slider.state(["!disabled"] if self.ready else ["disabled"])
        for button in self.neck_buttons:
            button.state(["!disabled"] if self.ready and self.neck_available else ["disabled"])
        self.draw_pad()
        self.show_feedback()
        self.update_camera_controls()
        self.speech_text.set("" if self.ready else "本体で話すにはUSBで接続してください。")
        self.update_speech_button()
        self.conversation.update_buttons()

    def refresh(self):
        if self.session is not None:
            try:
                while self.session is not None:
                    name, reply = self.session.results.get_nowait()
                    self.handle_reply(name, reply)
            except queue.Empty:
                pass
        self.conversation.refresh()
        now = time.monotonic()
        if self.ready:
            self.pet.refresh(now)
        self.dance.refresh(now)
        if self.measured is not None and now - self.sample_time > POSE_TIMEOUT:
            self.measured = None
            if self.follow_started is not None and self.sample_time >= self.follow_started:
                self.stop_follow("実機の角度を読み取れなかったため停止しました。")
            self.draw_pad()
            self.show_feedback()
        if (self.ready and self.neck_feedback and self.neck_available and self.calibrated and
                (self.neck_page.winfo_ismapped() or
                 (self.follow_page.winfo_ismapped() and self.camera_started is not None))):
            if now >= self.next_read:
                self.next_read = now + POSE_INTERVAL
                self.send("pose", "NECK:read", "neck_position")
        if (self.camera_started is not None and self.camera_canvas.winfo_ismapped() and
                not self.camera_waiting and now >= self.next_capture):
            self.next_capture = now + CAMERA_INTERVAL
            self.camera_waiting = True
            bounds = (max(1, min(1280, self.camera_canvas.winfo_width())),
                      max(1, min(960, self.camera_canvas.winfo_height())))
            self.send("camera-frame", self.camera_started, bounds, self.face_sensitivity.get())
        self.root.after(60, self.refresh)

    def handle_reply(self, name, reply):
        if name == "connection-error":
            self.disconnect()
            self.state.set(reply)
        elif name == "status":
            self.ready = True
            self.pet.connection(reply)
            self.dance.connection(reply)
            self.gallery.expanded = reply.get("basic_count") == 24
            self.neck_available = bool(reply["servo"])
            self.calibrated = bool(reply.get("home_calibrated"))
            self.neck_feedback = reply.get("neck_feedback") is True
            self.camera_available = bool(reply.get("camera"))
            volume = round(int(reply["volume"]) * 100 / 255)
            self.volume.set(volume)
            self.volume_text.set(f"{volume}%")
            self.enable_controls()
            if "yaw_min" in reply and not self.neck_available:
                self.state.set("通常版に接続済み。首は停止中です。USBを外して本体の電源を完全に切り、再起動してください。")
            else:
                self.state.set(f"{self.session.port} に接続しました。")
        elif name == "dance":
            self.dance.reply(*reply)
        elif name.startswith("pet-"):
            self.pet.reply(name, reply)
        elif name == "pose":
            self.read_feedback(reply)
        elif name == "camera-frame":
            self.show_camera_frame(*reply)
        elif name == "follow-neck":
            tracking, response = reply
            if tracking == self.follow_started:
                self.follow_pending = False
                if response.get("status") != "ok":
                    self.stop_follow("首に指令を送れなかったため、追従を停止しました。")
                else:
                    self.next_follow = time.monotonic() + FOLLOW_INTERVAL
        elif name == "conversation-recording":
            self.conversation.recording_started(reply)
        elif name == "conversation-mic":
            self.conversation.recorded(*reply)
        elif name == "conversation-speech":
            self.conversation.played(*reply)
        elif name == "speech":
            self.speech_busy = False
            error = reply.get("error")
            messages = {"queue full": "本体の再生待ちがいっぱいです。少し待ってから送ってください。",
                        "mic recording active": "本体で録音中です。録音終了後に送ってください。"}
            if reply.get("status") == "ok":
                message = "音声を本体に送りました。"
            else:
                message = reply.get("message") or messages.get(error, "本体が音声を受け付けませんでした。")
            self.speech_text.set(message)
            self.update_speech_button()
        elif reply.get("status") == "ok":
            if name == "save":
                self.calibrated = True
                if self.dance.status:
                    self.dance.status["home_calibrated"] = True
                    self.dance.update()
                self.position = (0, 0)
                self.measured = None
                self.next_read = 0.0
                self.draw_pad()
                self.show_feedback()
            elif name == "home":
                self.position = NECK_HOME
                self.draw_pad()
            elif name == "volume":
                self.volume_text.set(f"{round(int(reply['volume']) * 100 / 255)}%")
            messages = {"home": f"ホーム位置（上 +{NECK_HOME[1]}°）への到達を確認しました。", "save": "水平位置を登録しました。",
                        "release": "保持を解除しました。首を支えて、水平位置を合わせてください。",
                        "face": f"「{reply.get('face_label', '表情')}」を本体に反映しました。", "reset": "通常の表情に戻しました。",
                        "volume": "音量を反映しました。", "neck": "首に指令を送りました。"}
            self.state.set("首の到達を確認しました。" if name == "neck" and reply.get("neck_reached") else messages[name])
        else:
            error = reply.get("error", "")
            if name in ("neck", "home"):
                self.stop_neck_input()
            if name in ("face", "reset"):
                self.gallery.live.set(False)
                self.gallery.cancel_auto()
            messages = {"face encode": "表情の画像を作成できませんでした。",
                        "face acknowledgement": "表情の応答を確認できませんでした。もう一度送信してください。",
                        "ps_malloc failed": "本体のメモリ不足です。動きをオフにして再度お試しください。",
                        "home not calibrated": "先に首の水平位置を登録してください。",
                        "neck angle outside range": "登録位置でこの角度には動けません。",
                        "home position not reached": "目標に届かなかったため、首の保持を解除しました。",
                        "release neck before calibration": "先に首の保持を解除してください。",
                        "servo not ready": "首のサーボと本体の接続を確認してください。"}
            fallback = "撮影用ファームを更新してください。" if reply.get("status") == "unsupported" or error == "unknown command" else (
                f"本体が指令を受け付けませんでした。（{error}）")
            self.state.set(messages.get(error, fallback))

    def send(self, name, *request):
        if self.ready and self.session is not None:
            self.session.submit(name, *request)

    def read_feedback(self, reply):
        position = reply.get("neck_position")
        if (isinstance(position, list) and len(position) == 2 and
                all(type(axis) in (int, float) and abs(axis) <= 320 for axis in position)):
            self.sample_time = time.monotonic()
            measured = tuple(position)
        else:
            measured = None
        if self.measured != measured:
            self.measured = measured
            self.draw_pad()
            self.show_feedback()

    def show_feedback(self):
        self.preview.show_pose(self.measured)
        if self.measured is None:
            self.measured_text.set("実機　左右 —°　上下 —°")
            if not self.ready:
                hint = "USBで接続すると実機の角度を表示します。"
            elif not self.neck_available:
                hint = "首のサーボを認識できませんでした。"
            elif not self.neck_feedback:
                hint = "同期表示には撮影用ファームの更新が必要です。"
            elif not self.calibrated:
                hint = "先に首の水平位置を登録してください。"
            else:
                hint = "実機の角度を取得中…"
        else:
            yaw, pitch = self.measured
            self.measured_text.set(f"実機　左右 {yaw:+.1f}°　上下 {pitch:+.1f}°")
            hint = "登録した水平位置が 0°。本体から見て右が＋。"
        self.pose_hint.set(hint)
        self.update_follow_button()

    def update_follow_button(self):
        unavailable = self.follow_unavailable()
        self.follow_button.state(["disabled"] if unavailable else ["!disabled"])
        if unavailable:
            self.follow_text.set(unavailable)

    def follow_unavailable(self):
        if not self.ready:
            return "USBで本体に接続してください。"
        if not self.camera_available:
            return "本体のカメラを利用できません。"
        if not self.neck_available:
            return "首のサーボを認識できませんでした。"
        if not self.neck_feedback:
            return "追従には撮影用ファームの更新が必要です。"
        if not self.calibrated:
            return "先に「首の操作」で水平位置を登録してください。"
        return ""

    def update_camera_controls(self, error=""):
        active = self.camera_started is not None
        self.camera_button.configure(text="OFFにする" if active else "ONにする",
                                     style="TButton" if active else "Primary.TButton")
        self.camera_button.state(["!disabled"] if self.ready and self.camera_available else ["disabled"])
        if error:
            status, caption = "エラー", error
        elif not self.ready:
            status, caption = "OFF", "USBで本体に接続"
        elif not self.camera_available:
            status, caption = "OFF", "カメラを利用できません"
        elif not active:
            status, caption = "OFF", ""
        elif self.camera_frame is None:
            status, caption = "起動中", ""
        else:
            status, caption = "● ライブ", f"顔の検出  {len(self.camera_frame.boxes)} 件"
        if self.camera_status.get() != status:
            self.camera_status.set(status)
            self.camera_status_label.configure(style="Connected.Paper.TLabel" if self.camera_frame is not None
                                               else "Muted.Paper.TLabel")
        if self.camera_text.get() != caption:
            self.camera_text.set(caption)

    def toggle_camera(self):
        if self.camera_started is not None:
            self.stop_camera()
        elif self.ready and self.camera_available:
            self.camera_started = time.monotonic()
            self.next_capture = self.camera_started
            self.follow_text.set("映像と実機の角度を取得中…")
            self.update_camera_controls()
            self.draw_camera()

    def stop_camera(self, error=""):
        if self.camera_started is None:
            return
        self.camera_started = None
        self.camera_waiting = False
        if self.session is not None:
            self.session.discard("camera-frame")
        self.camera_frame = self.camera_photo = None
        self.stop_follow()
        self.follow_text.set("「顔追従を開始」で映像を表示し、顔を画面の中央に合わせます。")
        self.update_camera_controls(error)
        self.update_follow_button()
        self.draw_camera()

    def follow_settings_changed(self, *_trace):
        self.previous_face = None
        self.previous_follow_move = None

    def show_camera_frame(self, token, started, sensitivity, frame, error):
        if token != self.camera_started:
            return
        self.camera_waiting = False
        if error:
            self.stop_camera(error)
            return
        if sensitivity != self.face_sensitivity.get():
            return
        try:
            photo = tk.PhotoImage(master=self.root, data=base64.b64encode(frame.png))
        except tk.TclError:
            self.stop_camera("カメラの映像を表示できませんでした。")
            return
        first_frame = self.camera_frame is None
        self.camera_frame = frame
        self.camera_photo = photo
        if first_frame and self.follow_started is None:
            self.follow_text.set("顔追従の開始を待っています。")
        self.update_camera_controls()
        self.update_follow_button()
        self.draw_camera()
        self.process_face(started, frame.target_offset())

    def draw_camera(self):
        canvas = self.camera_canvas
        canvas.delete("all")
        if self.camera_photo is None:
            cx, cy = canvas.winfo_width() / 2, canvas.winfo_height() / 2 - 10
            canvas.create_rectangle(cx - 19, cy - 13, cx + 19, cy + 13, outline=ui.MINT, width=2)
            canvas.create_line(cx - 12, cy - 13, cx - 8, cy - 18, cx + 3, cy - 18, cx + 7, cy - 13,
                               fill=ui.MINT, width=2)
            canvas.create_oval(cx - 6, cy - 6, cx + 6, cy + 6, outline=ui.MINT, width=2)
            canvas.create_text(cx, cy + 37, text="映像取得中" if self.camera_started is not None
                               else "プレビュー停止中", fill=ui.MINT, font=(ui.FONT, 11))
            return
        photo, frame = self.camera_photo, self.camera_frame
        left = (canvas.winfo_width() - photo.width()) / 2
        top = (canvas.winfo_height() - photo.height()) / 2
        canvas.create_image(left, top, image=photo, anchor="nw")
        sx, sy = photo.width() / frame.width, photo.height() / frame.height
        for index, (x, y, w, h) in enumerate(frame.boxes):
            bounds = (left + x * sx, top + y * sy, left + (x + w) * sx, top + (y + h) * sy)
            color = ui.YELLOW if index == 0 and self.follow_started is not None else "#a9e9ba"
            canvas.create_rectangle(*bounds, outline=ui.INK, width=5)
            canvas.create_rectangle(*bounds, outline=color, width=3)
        if self.follow_started is not None:
            cx, cy = left + photo.width() / 2, top + photo.height() / 2
            marks = ((cx - 8, cy, cx + 8, cy), (cx, cy - 8, cx, cy + 8))
            for color, width in ((ui.INK, 4), (ui.YELLOW, 2)):
                for line in marks:
                    canvas.create_line(*line, fill=color, width=width)

    def toggle_follow(self):
        if self.follow_started is not None:
            self.stop_follow("顔追従を停止しました。")
            return
        if self.follow_unavailable():
            return
        if (self.measured is not None and time.monotonic() - self.sample_time <= POSE_TIMEOUT and
                follow_target(self.measured, (0, 0)) is None):
            self.follow_text.set("首を正面側へ戻してから開始してください。")
            return
        self.stop_neck_input()
        if self.camera_started is None:
            self.toggle_camera()
        self.follow_started = time.monotonic()
        self.next_follow = self.follow_started
        self.follow_button.configure(text="顔追従を停止")
        self.follow_text.set("最初の映像と首の角度を取得しています…")
        self.draw_camera()

    def stop_follow(self, message=None):
        if self.follow_started is not None:
            self.follow_started = None
            self.follow_pending = False
            self.previous_face = None
            self.previous_follow_move = None
            if self.session is not None:
                self.session.discard("follow-neck")
            self.follow_button.configure(text="顔追従を開始")
            self.follow_text.set(message or "顔追従を停止しました。")
            self.update_follow_button()
            self.draw_camera()

    def process_face(self, started, offset):
        if self.follow_started is None or started < self.follow_started:
            return
        if self.measured is None or time.monotonic() - self.sample_time > POSE_TIMEOUT:
            if started - self.follow_started >= 2:
                self.stop_follow("実機の角度を読み取れなかったため停止しました。")
            return
        previous, self.previous_face = self.previous_face, offset
        if offset is None:
            self.previous_follow_move = None
            self.follow_text.set("顔を探しています。見つかると追従します。")
            return
        if previous is None or max(abs(a - b) for a, b in zip(previous, offset)) > .4:
            self.previous_follow_move = None
            self.follow_text.set("顔を検出しました。位置を確認しています…")
            return
        if self.follow_pending or started < self.next_follow or self.sample_time < self.next_follow - POSE_INTERVAL:
            return
        target = follow_target(self.measured, offset, self.previous_follow_move, speed=self.follow_speed.get())
        if target is None:
            self.stop_follow("首を正面側へ戻してから開始してください。")
        elif all(abs(error) <= DEAD_ZONE for error in offset):
            self.previous_follow_move = None
            self.follow_text.set("顔が中央付近にあります。")
        elif target == tuple(round(angle) for angle in self.measured):
            self.follow_text.set(f"追従範囲（左右 ±{YAW_LIMIT}° / 上下 ±{PITCH_LIMIT}°）の端です。")
        elif (self.previous_follow_move is not None and target == self.previous_follow_move[1] and
              max(abs(current - previous) for current, previous in zip(self.measured, self.previous_follow_move[0])) < .5):
            self.stop_follow("首の実測角度が変わらなかったため、追従を停止しました。")
        else:
            self.follow_pending = True
            self.previous_follow_move = (self.measured, target)
            self.position = target
            self.draw_pad()
            self.send("follow-neck", self.follow_started, f"NECK:{target[0]},{target[1]},0")
            self.follow_text.set("検出した顔に向けて首を動かしています。")

    def volume_changed(self, _value):
        if not self.ready:
            return
        percent = round(self.volume.get())
        self.volume_text.set(f"{percent}%")
        if self.volume_timer is not None:
            self.root.after_cancel(self.volume_timer)
        self.volume_timer = self.root.after(130, self.apply_volume)

    def apply_volume(self):
        self.volume_timer = None
        self.send("volume", f"VOLUME:{round(self.volume.get() * 255 / 100)}", "volume")

    def draw_pad(self):
        canvas = self.pad
        width, height = max(canvas.winfo_width(), 2), max(canvas.winfo_height(), 2)
        cx, cy = width / 2, height / 2
        canvas.delete("all")
        for portion in (0.25, 0.5, 0.75):
            canvas.create_line(width * portion, 0, width * portion, height, fill="#545849")
            canvas.create_line(0, height * portion, width, height * portion, fill="#545849")
        yaw, pitch = self.position
        x = cx + yaw * (cx - 12) / YAW_LIMIT
        y = cy - pitch * (cy - 12) / PITCH_LIMIT
        canvas.create_oval(x - 6, y - 6, x + 6, y + 6, fill=ui.YELLOW, outline="")
        if self.measured is not None:
            actual_yaw, actual_pitch = self.clamp(*self.measured)
            actual_x = cx + actual_yaw * (cx - 12) / YAW_LIMIT
            actual_y = cy - actual_pitch * (cy - 12) / PITCH_LIMIT
            canvas.create_oval(actual_x - 10, actual_y - 10, actual_x + 10, actual_y + 10, outline=ui.MINT, width=2)
        self.angles.set(f"目標  左右 {yaw:+d}°　上下 {pitch:+d}°")
        if not self.ready:
            canvas.create_text(cx, cy + 34, text="本体に接続すると操作できます", fill=ui.PAPER, font=(ui.FONT, 10))
        elif not self.neck_available or not self.calibrated:
            hint = "水平位置を登録してください" if self.neck_available else "サーボを認識できませんでした"
            canvas.create_text(cx, cy + 34, text=hint, fill=ui.PAPER, font=(ui.FONT, 10))

    def read_pad(self, event):
        cx, cy = self.pad.winfo_width() / 2, self.pad.winfo_height() / 2
        self.position = self.clamp(round((event.x - cx) * YAW_LIMIT / max(1, cx - 12)),
                                   round((cy - event.y) * PITCH_LIMIT / max(1, cy - 12)))
        self.draw_pad()

    @staticmethod
    def clamp(yaw, pitch):
        return (max(-YAW_LIMIT, min(yaw, YAW_LIMIT)), max(-PITCH_LIMIT, min(pitch, PITCH_LIMIT)))

    def can_move(self):
        if self.ready and self.neck_available and self.calibrated:
            return True
        self.state.set("本体に接続し、首の水平位置を登録してください。")
        return False

    def press_pad(self, event):
        if self.can_move():
            self.stop_follow()
            self.pad.focus_set()
            self.dragging = True
            self.drag_pad(event)

    def drag_pad(self, event):
        if self.dragging:
            self.read_pad(event)
            if self.neck_timer is None:
                self.neck_timer = self.root.after(100, self.send_drag)

    def send_drag(self):
        self.neck_timer = None
        self.send_neck(False)

    def release_pad(self, event):
        if not self.dragging:
            return
        self.dragging = False
        if self.neck_timer is not None:
            self.root.after_cancel(self.neck_timer)
            self.neck_timer = None
        self.read_pad(event)
        self.send_neck(True)

    def send_neck(self, verify, *, name="neck"):
        yaw, pitch = self.position
        mode = (2 if self.neck_feedback else 1) if verify else 0
        self.send(name, f"NECK:{yaw},{pitch},{mode}", "neck_reached" if verify else "neck_sent")

    def step_neck(self, delta):
        if self.can_move():
            self.stop_follow()
            self.position = self.clamp(self.position[0] + delta[0], self.position[1] + delta[1])
            self.draw_pad()
            self.send_neck(True)
        return "break"

    def stop_neck_input(self):
        self.dragging = False
        if self.neck_timer is not None:
            self.root.after_cancel(self.neck_timer)
            self.neck_timer = None
        if self.session is not None:
            self.session.discard("neck")

    def home(self):
        if self.can_move():
            self.stop_follow()
            self.stop_neck_input()
            self.position = NECK_HOME
            self.draw_pad()
            # HOME:go on the current device has a fixed +6 degree offset.
            self.send_neck(True, name="home")

    def release(self):
        self.stop_follow()
        self.stop_neck_input()
        self.send("release", "HOME:release", "home_released")

    def save_home(self):
        self.stop_follow()
        if messagebox.askyesno("水平位置を登録",
                               "画面を真正面に向け、台座に対して垂直にしてください。\n現在位置を登録しますか？",
                               default=messagebox.NO, parent=self.root):
            self.stop_neck_input()
            self.send("save", "HOME:save", "home_saved")

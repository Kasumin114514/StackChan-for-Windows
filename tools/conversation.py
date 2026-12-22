"""Push-to-talk conversation using the StackChan microphone and a LAN Module LLM."""

import queue
import threading
import tkinter as tk
from tkinter import ttk

import dashboard as ui
from microphone import RECORD_SECONDS
from module_llm import ASR_MODEL, CHAT_MODEL, ModuleLLM, ModuleLLMConnectionError, read_saved_address


class ConversationTab:
    page_name = "Module LLM"

    def __init__(self, root, views, robot):
        self.robot = robot
        self.results = queue.SimpleQueue()
        self.turn = None
        self.finish_recording = None
        self.history = ()
        self.context = None
        self.question = ""
        self.api_state = tk.StringVar(root, value="off")
        self.status = tk.StringVar(root)
        self.address = tk.StringVar(root, value=read_saved_address())
        self.chat_model = tk.StringVar(root, value=CHAT_MODEL)
        self.asr_model = tk.StringVar(root, value=ASR_MODEL)
        self.text = tk.StringVar(root)
        self.build_page(views)

    def build_page(self, views):
        page = ttk.Frame(views)
        views.add(page, text=self.page_name)
        heading = ttk.Frame(page)
        heading.pack(fill="x", pady=(0, 10))
        ttk.Label(heading, text=self.page_name, style="Title.TLabel").pack(side="left")
        self.back_button = ttk.Button(heading, text="← 本体操作に戻る", style="Compact.TButton")
        self.back_button.pack(side="right")

        settings = ui.card(page, padding=(14, 10))
        settings.pack(fill="x", pady=(0, 10))
        settings.columnconfigure(1, weight=1)
        settings.columnconfigure(3, weight=1)
        self.connection_label = ttk.Label(settings, style="Muted.Paper.TLabel")
        self.connection_label.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 7))
        self.voice_label = ttk.Label(settings, style="Muted.Paper.TLabel")
        self.voice_label.grid(row=0, column=2, columnspan=3, sticky="e", pady=(0, 7))
        ttk.Label(settings, text="IPアドレス", style="Paper.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 8))
        self.address_entry = ttk.Entry(settings, textvariable=self.address, width=16)
        self.address_entry.grid(row=1, column=1, columnspan=3, sticky="ew", padx=(0, 8))
        self.check_button = ttk.Button(settings, text="接続確認", command=self.check_connection)
        self.check_button.grid(row=1, column=4)
        ttk.Label(settings, text="会話モデル", style="Paper.TLabel").grid(row=2, column=0, sticky="w", pady=(7, 0))
        self.chat_chooser = ttk.Combobox(settings, textvariable=self.chat_model, values=(CHAT_MODEL,), width=18)
        self.chat_chooser.grid(row=2, column=1, sticky="ew", pady=(7, 0), padx=(0, 12))
        ttk.Label(settings, text="音声認識モデル", style="Paper.TLabel").grid(row=2, column=2, pady=(7, 0), padx=(0, 8))
        self.asr_chooser = ttk.Combobox(settings, textvariable=self.asr_model, values=(ASR_MODEL,), width=14)
        self.asr_chooser.grid(row=2, column=3, columnspan=2, sticky="ew", pady=(7, 0))

        body = ui.card(page, padding=14)
        body.pack(fill="both", expand=True)
        header = ttk.Frame(body, style="Paper.TFrame")
        header.pack(fill="x", pady=(0, 8))
        ttk.Label(header, text="会話の内容", style="Heading.Paper.TLabel").pack(side="left")
        self.reset_button = ttk.Button(header, text="履歴を消す", command=self.clear_history)
        self.reset_button.pack(side="right")
        messages = ttk.Frame(body, style="Paper.TFrame")
        messages.pack(fill="both", expand=True)
        self.transcript = tk.Text(messages, state="disabled", wrap="word", height=5, width=42, font=(ui.FONT, 11),
                                  padx=10, pady=7, background="#f4f1e5", foreground=ui.INK, relief="flat",
                                  highlightbackground=ui.BORDER, highlightthickness=1)
        self.transcript.pack(side="left", fill="both", expand=True)
        self.transcript.tag_configure("user", foreground="#5d4c13", font=(ui.FONT, 10, "bold"))
        self.transcript.tag_configure("assistant", foreground="#245d41", font=(ui.FONT, 10, "bold"))
        scrollbar = ttk.Scrollbar(messages, orient="vertical", command=self.transcript.yview)
        scrollbar.pack(side="right", fill="y")
        self.transcript.configure(yscrollcommand=scrollbar.set)

        entry_row = ttk.Frame(body, style="Paper.TFrame")
        entry_row.pack(fill="x", pady=(9, 8))
        self.text_entry = ttk.Entry(entry_row, textvariable=self.text, width=28)
        self.text_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.text_entry.bind("<Return>", self.send_text)
        self.text_button = ttk.Button(entry_row, text="文字で送る", command=self.send_text)
        self.text_button.pack(side="right")
        controls = ttk.Frame(body, style="Paper.TFrame")
        controls.pack(fill="x")
        self.record_button = ttk.Button(controls, text="録音開始", style="Primary.TButton", command=self.record)
        self.record_button.pack(side="left", padx=(0, 8))
        self.cancel_button = ttk.Button(controls, text="中止", command=self.cancel)
        self.cancel_button.pack(side="left")
        status = ttk.Label(body, textvariable=self.status, style="Muted.Paper.TLabel")
        status.pack(fill="x", pady=(7, 0))
        body.bind("<Configure>", lambda event: status.configure(wraplength=max(1, event.width - 28)))
        self.api_state.trace_add("write", self.update_connection_label)
        self.address.trace_add("write", self.address_changed)
        self.text.trace_add("write", self.update_buttons)
        self.update_connection_label()
        self.update_buttons()

    def enter(self):
        self.reset_connection(True)
        if self.address.get().strip():
            self.check_connection()
        else:
            self.address_entry.focus_set()

    def update_connection_label(self, *_trace):
        state = self.api_state.get()
        label = {"off": "未接続", "disconnected": "未接続", "checking": "接続確認中…",
                 "connected": "接続確認済み", "failed": "接続エラー"}[state]
        self.connection_label.configure(text="LAN　" + label, style=(
            "Connected.Paper.TLabel" if state == "connected" else "Muted.Paper.TLabel"))

    def reset_connection(self, enabled):
        self.cancel()
        self.api_state.set("disconnected" if enabled else "off")
        self.status.set("「接続確認」を押してください。" if self.address.get().strip()
                        else "同じLANにあるLLM630のIPアドレスを入力してください。")
        self.update_buttons()

    def address_changed(self, *_trace):
        self.reset_connection(self.api_state.get() != "off")

    def update_buttons(self, *_trace):
        self.voice_label.configure(text="USB接続済み　文字・音声" if self.robot.ready else "USB未接続　文字のみ")
        idle = self.turn is None
        api_state = self.api_state.get()
        can_configure = idle and api_state != "off"
        can_converse = idle and api_state == "connected"
        for widget in (self.address_entry, self.chat_chooser, self.asr_chooser):
            widget.configure(state="normal" if can_configure else "disabled")
        self.text_entry.configure(state="normal" if can_converse else "disabled")
        for button, enabled in (
            (self.check_button, can_configure and bool(self.address.get().strip())),
            (self.text_button, can_converse and bool(self.text.get().strip())),
            (self.record_button, self.finish_recording is not None or (can_converse and self.robot.ready)),
            (self.cancel_button, not idle),
            (self.reset_button, idle),
        ):
            button.state(["!disabled"] if enabled else ["disabled"])

    def clear_history(self):
        self.history = ()
        self.transcript.configure(state="normal")
        self.transcript.delete("1.0", "end")
        self.transcript.configure(state="disabled")
        self.status.set("会話の履歴を消しました。")

    def add_message(self, role, text):
        self.transcript.configure(state="normal")
        self.transcript.insert("end", ("あなた" if role == "user" else "ｽﾀｯｸﾁｬﾝ") + "\n", role)
        self.transcript.insert("end", text + "\n\n")
        self.transcript.configure(state="disabled")
        self.transcript.see("end")

    def begin(self, *, models=True):
        state = self.api_state.get()
        if self.turn is not None or state == "off" or (models and state != "connected"):
            return False
        try:
            self.client = ModuleLLM(self.address.get())
            self.selected_chat = self.chat_model.get().strip()
            self.selected_asr = self.asr_model.get().strip()
            if models and not self.selected_chat:
                raise ValueError("会話モデルを入力してください。")
        except ValueError as error:
            self.status.set(str(error))
            return False
        if models:
            context = (self.client.connection, self.client.host, self.client.port, self.selected_chat)
            if context != self.context:
                self.history = ()
                self.context = context
        self.turn = threading.Event()
        self.update_buttons()
        return True

    def complete(self, status):
        self.turn = self.finish_recording = None
        self.record_button.configure(text="録音開始")
        self.status.set(status)
        self.update_buttons()

    def cancel(self):
        if self.turn is not None:
            self.turn.set()
            if self.robot.session is not None:
                self.robot.session.discard("conversation-mic", "conversation-speech")
            if self.api_state.get() == "checking":
                self.api_state.set("disconnected")
            self.complete("会話を中止しました。")

    def check_connection(self):
        if self.begin(models=False):
            self.api_state.set("checking")
            self.status.set("Module LLMに接続しています…")
            self.run_background("models", self.client.models)

    def send_text(self, _event=None):
        text = self.text.get().strip()
        if text and self.begin():
            self.text.set("")
            self.ask(text)
        return "break"

    def record(self):
        if self.finish_recording is not None:
            self.finish_recording.set()
            self.finish_recording = None
            self.record_button.configure(text="録音開始")
            self.status.set("録音を終了しています…")
            self.update_buttons()
        elif self.robot.ready and self.begin():
            if not self.selected_asr:
                self.complete("音声認識モデルを入力してください。")
                return
            self.finish_recording = threading.Event()
            self.record_button.configure(text="録音終了")
            self.status.set("本体のマイクを起動しています…")
            self.update_buttons()
            self.robot.send("conversation-mic", self.turn, self.finish_recording)

    def recording_started(self, turn):
        if turn is self.turn and self.finish_recording is not None:
            self.status.set(f"録音中です。話し終えたら「録音終了」を押してください（最大{RECORD_SECONDS}秒）。")

    def recorded(self, turn, wav, error):
        if turn is not self.turn:
            return
        self.finish_recording = None
        self.record_button.configure(text="録音開始")
        if error:
            self.complete(error)
            return
        self.status.set("Module LLMで音声を認識しています…")
        self.update_buttons()
        self.run_background("transcript", self.client.transcribe, self.selected_asr, wav)

    def ask(self, text):
        self.question = text
        self.add_message("user", text)
        self.status.set("Module LLMが返答を作っています…")
        self.run_background("answer", self.client.reply, self.selected_chat, text, self.history)

    def run_background(self, kind, action, *args):
        turn = self.turn

        def run():
            if turn.is_set():
                return
            try:
                result = action(*args)
            except ModuleLLMConnectionError as error:
                self.results.put((turn, "connection-error", str(error)))
            except ValueError as error:
                self.results.put((turn, "error", str(error)))
            else:
                self.results.put((turn, kind, result))

        threading.Thread(target=run, daemon=True).start()

    def refresh(self):
        while True:
            try:
                turn, kind, data = self.results.get_nowait()
            except queue.Empty:
                return
            if turn is not self.turn:
                continue
            if kind == "models":
                self.update_models(data)
            elif kind == "transcript":
                self.ask(data)
            elif kind == "answer":
                self.add_message("assistant", data)
                self.history = ((self.question, data),)
                if self.robot.ready:
                    self.status.set("返答をｽﾀｯｸﾁｬﾝに送っています…")
                    self.robot.send("conversation-speech", data, self.turn)
                else:
                    self.complete("返答を受け取りました。")
            else:
                if kind == "connection-error" or self.api_state.get() == "checking":
                    self.api_state.set("failed")
                self.complete(data)

    def update_models(self, models):
        speech_models = tuple(model for model in models if "whisper" in model.lower() or "sense-voice" in model.lower())
        chat_models = tuple(model for model in models
                            if model.lower().startswith(("qwen", "llama", "openbuddy", "deepseek")))
        self.chat_chooser.configure(values=chat_models or models)
        self.asr_chooser.configure(values=speech_models or models)
        if chat_models and self.chat_model.get() not in chat_models:
            self.chat_model.set(chat_models[0])
        if speech_models and self.asr_model.get() not in speech_models:
            self.asr_model.set(speech_models[0])
        if speech_models:
            status = f"Module LLMに接続しました（{len(models)}モデル）。"
        elif models:
            status = "接続できました。音声入力にはModule LLM側にWhisperを追加してください。"
        else:
            status = "接続できました。Module LLMに会話・音声認識モデルを追加してください。"
        self.api_state.set("connected")
        self.complete(status)

    def played(self, turn, reply):
        if turn is self.turn:
            if reply.get("status") == "ok":
                self.complete("返答をｽﾀｯｸﾁｬﾝに送りました。")
            else:
                self.complete(reply.get("message") or "返答の音声を本体に送れませんでした。")

"""Speaker, delivery style and PC audition controls for the speech tab."""
import queue
import threading
import tkinter as tk
from tkinter import ttk
import webbrowser

import dashboard as ui
from voice_presets import PLAYFUL, SOURCE
from speech_voices import VOICES, PIPER, read_selection, save_selection, listen, credit

TERMS = "https://github.com/VOICEVOX/voicevox_vvm#音声ライブラリ利用規約"
ZUNKO = "https://zunko.jp/con_ongen_kiyaku.html"
PARTNERS = "https://www.virvoxproject.com/voicevoxの利用規約"
GUIDES = {
    "ずんだもん": ZUNKO, "四国めたん": ZUNKO, "九州そら": ZUNKO,
    "春日部つむぎ": "https://tsumugi-official.studio.site/rule",
    "雨晴はう": "https://amehau.com/rules/amehare-hau-rule",
    "青山龍星": PARTNERS,
    "冥鳴ひまり": "https://meimeihimari.wixsite.com/himari/terms-of-use",
    "もち子さん": "https://vtubermochio.wixsite.com/mochizora/利用規約",
    "小夜/SAYO": "https://316soramegu.wixsite.com/sayo-official/guideline",
}


class VoicePicker:
    def __init__(self, page, robot):
        self.robot = robot
        self.page = page
        self.pending = None
        self.poll_id = None
        self.name, self.style = read_selection()
        notice = ui.card(page, padding=(12, 8))
        notice.pack(side="bottom", fill="x", pady=(9, 0))
        self.links = ttk.Frame(notice, style="Paper.TFrame")
        self.links.pack(fill="x")
        self.description = ttk.Label(notice, style="Paper.TLabel", justify="left", wraplength=455)
        self.description.pack(anchor="w", fill="x", pady=(4, 0))
        notice.bind("<Configure>", lambda e: self.description.configure(wraplength=max(200, e.width-30)))

        self.card = ui.card(page, padding=(14, 12))
        self.card.pack(fill="both", expand=True)
        row = ttk.Frame(self.card, style="Paper.TFrame")
        row.pack(fill="x", pady=(0, 10))
        row.columnconfigure(0, weight=5, uniform="options")
        row.columnconfigure(1, weight=4, uniform="options")
        for i, title in enumerate(("声", "話し方")):
            ttk.Label(row, text=title, style="Paper.TLabel").grid(row=0, column=i, sticky="w", pady=(0, 3))
        self.speaker = ttk.Combobox(row, state="readonly", values=tuple(VOICES), width=9, height=11)
        self.speaker.set(self.name)
        self.speaker.grid(row=1, column=0, sticky="ew", padx=(0, 8))
        self.speaker.bind("<<ComboboxSelected>>", self.change_speaker)
        self.delivery = ttk.Combobox(row, state="readonly", width=8)
        self.delivery.grid(row=1, column=1, sticky="ew", padx=(0, 8))
        self.delivery.bind("<<ComboboxSelected>>", self.change_style)
        self.preview = ttk.Button(row, text="PCで試聴", width=10, style="Compact.TButton", command=self.toggle)
        self.preview.grid(row=1, column=2, sticky="ns")
        title = ttk.Frame(self.card, style="Paper.TFrame")
        title.pack(fill="x", pady=(0, 6))
        ttk.Label(title, text="読み上げる文章", style="Heading.Paper.TLabel").pack(side="left")
        self.badge = ttk.Label(title, background=ui.MINT, foreground="#164636",
                               font=(ui.FONT, 10, "bold"), padding=(8, 3))
        self.badge.pack(side="right")
        self.render()
        page.bind("<Unmap>", self.cancel, add="+")

    @property
    def choice(self):
        return self.name, self.style

    def render(self):
        styles = VOICES[self.name]
        self.delivery.configure(values=styles, state="readonly" if len(styles)>1 else "disabled")
        self.delivery.set(self.style)
        self.badge.configure(text=credit(self.name))
        for item in self.links.winfo_children():
            item.destroy()
        if self.name == PIPER:
            links = (("Piper Plus つくよみちゃん", "https://huggingface.co/ayousanz/piper-plus-tsukuyomi-chan"),
                     ("つくよみちゃんコーパス（CV.夢前黎）", "https://tyc.rei-yumesaki.net/material/corpus/"))
            msg = ("つくよみちゃん（© Rei Yumesaki）の公開音声データを使用しています。\n"
                   "公開時は「Piper Plus:つくよみちゃん」と表記してください。\n"
                   "人への批判・攻撃、政治・宗教・思想への賛否の呼びかけ、強い刺激を含む表現の区分なしでの公開、"
                   "音声素材の再配布や声質の二次利用を許す公開は禁止です。")
        else:
            speaker = SOURCE if self.name == PLAYFUL else self.name
            links = (("VOICEVOX 利用条件", TERMS), (speaker+" の利用規約", GUIDES.get(speaker, TERMS)))
            msg = f"動画などで音声を公開するときは「{credit(self.name)}」と表記してください。"
            if self.name == PLAYFUL:
                msg = "四国めたんの話速・声の高さ・語尾を調整したアプリ独自の話し方です。\n" + msg
            if self.name == "青山龍星":
                msg += "\n企業が関わる利用には、ななはぴへの事前確認が必要です。"
            if self.name == "もち子さん":
                msg += "\n企業利用は事前確認が必要です。音声作品や素材、ゲームなどは個別の規約をご確認ください。"
        for title, url in links:
            link = ttk.Label(self.links, text=title, style="Paper.TLabel", cursor="hand2", takefocus=True,
                             foreground="#165c73", font=(ui.FONT, 10, "underline"))
            link.pack(side="left", padx=(0, 14))
            for key in ("<Button-1>", "<Return>"):
                link.bind(key, lambda e, target=url: webbrowser.open(target))
        self.description.configure(text=msg)

    def change_speaker(self, _event=None):
        name = self.speaker.get()
        if name != self.name:
            self.name = name
            self.style = VOICES[name][0]
            self.changed()

    def change_style(self, _event=None):
        self.style = self.delivery.get()
        self.changed()

    def changed(self):
        self.cancel()
        self.render()
        self.robot.speech_text.set("" if self.robot.ready else "本体で話すにはUSBで接続してください。")
        try:
            save_selection(*self.choice)
        except OSError:
            self.robot.speech_text.set("声の選択を保存できません。今回はこのまま使えます。")

    def update(self):
        busy = self.robot.speech_busy
        self.preview.state(["disabled"] if busy else ["!disabled"])
        self.speaker.configure(state="disabled" if busy else "readonly")
        self.delivery.configure(state="disabled" if busy or len(VOICES[self.name])<2 else "readonly")

    def cancel(self, _event=None):
        if self.pending is not None:
            self.pending.set()
            self.pending = None
            if self.poll_id is not None:
                self.page.after_cancel(self.poll_id)
                self.poll_id = None
            self.preview.configure(text="PCで試聴")
            self.robot.speech_text.set("")
            self.robot.update_speech_button()

    def toggle(self):
        if self.pending is not None:
            self.cancel()
            return
        if self.robot.speech_busy:
            return
        text = self.robot.speech_input.get("1.0", "end-1c").strip()
        choice = self.choice
        stopped = self.pending = threading.Event()
        done = queue.SimpleQueue()
        self.preview.configure(text="試聴を停止")
        self.robot.speech_text.set("入力文をPCで試聴中…" if text else "サンプルをPCで試聴中…")
        self.robot.update_speech_button()

        def play():
            try:
                listen(text, choice, stopped)
            except (OSError, ValueError) as exc:
                done.put(str(exc))
            else:
                done.put("")

        def poll():
            self.poll_id = None
            if stopped is not self.pending:
                return
            try:
                message = done.get_nowait()
            except queue.Empty:
                self.poll_id = self.page.after(70, poll)
            else:
                self.cancel()
                self.robot.speech_text.set(message or ("試聴が終わりました。" if self.robot.ready else
                                                      "本体で話すにはUSBで接続してください。"))

        threading.Thread(target=play, daemon=True).start()
        poll()

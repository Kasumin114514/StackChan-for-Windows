"""Preview and configure the K151's autonomous head-touch reactions."""
import tkinter as tk
from tkinter import ttk

import dashboard as ui
from avatar_faces import Style, render
from pet_catalog import GESTURES, CUES, MOTIONS
from PIL import ImageTk


class PetPanel:
    def __init__(self, views, robot):
        self.robot = robot
        self.page = page = ttk.Frame(views)
        views.add(page, text="なでなで")
        self.available = self.active = self.waiting = False
        self.saved = 7
        self.last_seq = None
        self.next_read = 0
        self.group = 0
        self.buttons = []
        self.cards = []
        self.flags = [tk.BooleanVar(page, True) for _ in range(3)]
        self.hint = tk.StringVar(page)
        self.message = tk.StringVar(page)
        self.live = tk.StringVar(page, "USB接続前でも15通りの反応を確認できます。")
        top = ttk.Frame(page)
        top.pack(fill="x", pady=(0, 6))
        ttk.Label(top, text="なでなで", style="Title.TLabel").pack(side="left")
        ttk.Label(top, text="Piper Plus:つくよみちゃん", foreground="#164636",
                  background=ui.MINT, padding=(9, 4)).pack(side="right")
        bar = ttk.Frame(page)
        bar.pack(fill="x")
        style = ttk.Style(page)
        style.configure("Pet.TButton", font=(ui.FONT, 10, "bold"), padding=(2, 6))
        style.map("Pet.TButton", background=[("selected", ui.INK), ("active", ui.MINT)],
                  foreground=[("selected", ui.PAPER)])
        for n, (name, _) in enumerate(GESTURES):
            bar.columnconfigure(n, weight=1, uniform="pet")
            b=ttk.Button(bar, text=name, width=1, style="Pet.TButton", command=lambda n=n: self.choose(n))
            b.grid(row=0, column=n, padx=2, sticky="ew")
            self.buttons.append(b)
        ttk.Label(page, textvariable=self.hint, style="Muted.TLabel").pack(anchor="w", pady=(6, 7))

        footer = ui.card(page, padding=(12, 9))
        footer.pack(side="bottom", fill="x", pady=(8, 0))
        options = ttk.Frame(footer, style="Paper.TFrame")
        options.pack(fill="x")
        self.save_button=ttk.Button(options, text="本体に保存", style="Primary.TButton",
                                    width=10, command=self.save)
        self.save_button.pack(side="right")
        for var,label in zip(self.flags, ("声", "表情", "首の動き")):
            ttk.Checkbutton(options, text=label, variable=var, style="Paper.TCheckbutton", command=self.update).pack(
                side="left", padx=(0, 12))
        ttk.Label(footer, textvariable=self.message, style="Muted.Paper.TLabel").pack(anchor="w", pady=(6, 0))
        ttk.Label(page, textvariable=self.live, anchor="w", padding=(10, 7), foreground="#164636",
                  background=ui.MINT).pack(side="bottom", fill="x", pady=(8, 0))
        cards = ttk.Frame(page)
        cards.pack(fill="both", expand=True)
        cards.columnconfigure(0, weight=1)
        for i in range(3):
            cards.rowconfigure(i, weight=1, uniform="entry")
            row=ui.card(cards,padding=(9, 4))
            row.grid(row=i, column=0, sticky="nsew", pady=2)
            preview=ttk.Label(row, style="Paper.TLabel")
            preview.pack(side="left", padx=(0, 12))
            button=ttk.Button(row, text="本体で試す", width=10, style="Compact.TButton",
                              command=lambda i=i: self.try_cue(i))
            button.pack(side="right")
            text=ttk.Frame(row, style="Paper.TFrame")
            text.pack(side="left", fill="x", expand=True)
            title=ttk.Label(text, font=(ui.FONT, 11, "bold"), style="Paper.TLabel")
            title.pack(anchor="w")
            details=ttk.Label(text, style="Muted.Paper.TLabel")
            details.pack(anchor="w")
            self.cards.append((preview, title, details, button))
        self.icons = {}
        self.choose(0)
        self.update()

    def choose(self, group):
        self.group=group
        for n,b in enumerate(self.buttons):
            b.state(["selected"] if n == group else ["!selected"])
        self.hint.set(GESTURES[group][1]+"。離した後、下の3通りを順不同で楽しめます。")
        for i,(preview,title,details,_) in enumerate(self.cards):
            key=group*3+i
            line,face,motion,label=CUES[key]
            if face not in self.icons:
                self.icons[face]=ImageTk.PhotoImage(render(Style.preset(face)).resize((76,57)),master=self.page)
            preview.configure(image=self.icons[face])
            title.configure(text=line)
            details.configure(text=f"{label}　／　{MOTIONS[motion]}")

    @property
    def mask(self):
        return sum(1<<i for i, flag in enumerate(self.flags) if flag.get())

    def connection(self, status=None):
        self.available=bool(status and type(status.get("pet_mask")) is int and 0<=status["pet_mask"]<=7)
        self.active=self.waiting=False
        self.last_seq=None
        self.next_read=0
        if self.available:
            self.saved=status["pet_mask"]
            for i,flag in enumerate(self.flags):
                flag.set(bool(self.saved & (1<<i)))
            self.live.set("頭に触れると、ここに反応が表示されます。" if status.get("head_touch")
                          else "頭のセンサーが見つかりません。本体で試すボタンは使えます。")
        else:
            self.live.set("なでなで対応ファームが必要です。" if status else "USB接続前でも15通りの反応を確認できます。")
        self.update()

    def update(self):
        self.save_button.state(["!disabled"] if self.available and not self.waiting and self.mask!=self.saved else ["disabled"])
        can_try=self.available and self.mask and not self.waiting and not self.active
        for *_,button in self.cards:
            button.state(["!disabled"] if can_try else ["disabled"])
        if not self.available:
            note="設定や試運転には、対応する本体をUSBで接続してください。"
        elif not self.mask:
            note="すべてオフです。" + ("保存すると反応を停止します。" if self.saved else "")
        elif self.mask != self.saved:
            note="未保存です。試すときは今のチェックを使います。"
        else:
            note="本体に保存済み。カラーの顔を表示中は表情を変えません。"
        self.message.set(note)

    def save(self):
        if self.available and not self.waiting:
            self.waiting=True
            self.robot.send("pet-save",f"PET:save,{self.mask}","pet_mask")
            self.update()

    def try_cue(self, i):
        if self.available and not self.active and self.mask and not self.waiting:
            self.waiting=True
            self.robot.send("pet-try",f"PET:try,{self.group*3+i},{self.mask}","pet_mask")
            self.update()

    def refresh(self, now):
        if self.available and self.page.winfo_ismapped() and now>=self.next_read and not self.waiting:
            self.next_read=now+.55
            self.robot.send("pet-read","PET:read","pet_mask")

    def reply(self, name, data):
        if name!="pet-read":
            self.waiting=False
        if data.get("status")!="ok":
            self.robot.state.set({"pet busy":"ひとつ前の反応が終わってから試してください。",
                                  "pet storage failed":"本体に設定を保存できませんでした。",
                                  "pet unavailable":"チェックを確認してください。表情のみの場合は基本の顔を選んでください。"}
                                 .get(data.get("error"),"なでなでの応答を確認できませんでした。"))
            self.update()
            return
        self.saved=data["pet_mask"]
        self.active=bool(data.get("active"))
        if name=="pet-save":
            self.robot.state.set("なでなでの設定を本体に保存しました。PCを外しても使えます。")
        seq=data.get("pet_seq")
        index=data.get("pet_id",-1)
        if seq!=self.last_seq and 0<=index<len(CUES):
            if self.last_seq is not None and not data.get("test"):
                self.choose(index//3)
            label="試運転" if data.get("test") else GESTURES[index//3][0]
            enabled="・".join(title for i,title in enumerate(("声","表情","首")) if data.get("actions",0)&(1<<i))
            self.live.set(f"前回　{label}　→　{CUES[index][3]}　（{enabled}）")
        self.last_seq=seq
        self.update()

"""Voice selection for the セリフ page. No server or account is required."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import wave

from nade_speech import synthesize_nade
from voice_presets import PLAYFUL, SOURCE, SAMPLE, DELIVERIES

TOOLS = Path(__file__).resolve().parent
PYTHON = Path(sys.executable).with_name("python.exe")
WORKER = TOOLS / "voicevox_worker.py"
CATALOG = TOOLS / "voicevox" / "speakers.json"
PREFERENCE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "StackChan" / "speech-voice.json"
PIPER = "つくよみちゃん"
DEFAULT = (PIPER, "なでたときの声")
DEMO = "こんにちは。スタックチャンです。今日は何をして遊ぼうかな？"
LIMIT = 4 * 1024 * 1024

try:
    _names = json.loads(CATALOG.read_text(encoding="utf-8"))
    VOICES = {DEFAULT[0]: (DEFAULT[1],), **{name: tuple(data) for name, data in _names.items() if data}}
    if SOURCE in VOICES and all(d.base in VOICES[SOURCE] for d in DELIVERIES.values()):
        VOICES = {DEFAULT[0]: (DEFAULT[1],), PLAYFUL: tuple(DELIVERIES), **VOICES}
except (OSError, ValueError, AttributeError, TypeError):
    VOICES = {DEFAULT[0]: (DEFAULT[1],)}


def read_selection():
    try:
        saved = json.loads(PREFERENCE.read_text(encoding="utf-8"))
        name, style = saved["speaker"], saved["style"]
        if style in VOICES[name]:
            return name, style
    except (OSError, KeyError, TypeError, ValueError):
        pass
    return DEFAULT


def save_selection(name, style):
    if style not in VOICES[name]:
        raise ValueError("未対応の声です。")
    PREFERENCE.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=PREFERENCE.parent, delete=False, mode="w", encoding="utf-8") as f:
        temp = Path(f.name)
        json.dump({"speaker":name, "style":style}, f, ensure_ascii=False)
    try:
        temp.replace(PREFERENCE)
    finally:
        temp.unlink(missing_ok=True)


def credit(name):
    if name == PIPER:
        return "Piper Plus:つくよみちゃん"
    if name == "もち子さん":
        return "VOICEVOX:もち子(cv 明日葉よもぎ)"
    return "VOICEVOX:" + (SOURCE if name == PLAYFUL else name)


def run_child(args, data, stopped, deadline):
    if stopped.is_set():
        return None, None
    with subprocess.Popen([str(PYTHON), "-I", "-B", "-X", "utf8", *args],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          cwd=TOOLS, creationflags=subprocess.CREATE_NO_WINDOW) as proc:
        try:
            until = time.monotonic() + deadline
            while not stopped.is_set():
                try:
                    out, _ = proc.communicate(input=data, timeout=.1)
                    return proc.returncode, out
                except subprocess.TimeoutExpired:
                    data = None
                    if time.monotonic() > until:
                        raise ValueError("時間がかかっています。文章を短くしてもう一度お試しください。")
            return None, None
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()


def make_speech(text, stopping, choice=DEFAULT):
    if stopping.is_set():
        return None
    name, style = choice
    if style not in VOICES.get(name, ()):
        raise ValueError("話者と話し方を選び直してください。")
    if name == PIPER:
        return synthesize_nade(text, stopping)
    if not text.strip() or '\x00' in text or len(text.encode("utf8")) > 16384:
        raise ValueError("読み上げる文章を確認してください。")
    request = json.dumps({"text": text, "speaker": name, "style": style}).encode("ascii")
    code, data = run_child([str(WORKER)], request, stopping, 60)
    if stopping.is_set() or code is None:
        return None
    if code == 3 or len(data)>LIMIT:
        raise ValueError("本体に送れる長さを超えました。セリフを分けてください。")
    if code:
        raise ValueError(f"{name}の合成に失敗しました。文章と同梱ファイルをご確認ください。")
    try:
        with wave.open(io.BytesIO(data)) as f:
            if (f.getframerate(), f.getnchannels(), f.getsampwidth()) != (24000,1,2) or not f.getnframes():
                raise ValueError("音声の形式が不正です。")
            if 44+2*f.getnframes() != len(data):
                raise ValueError("音声の長さが不正です。")
    except (EOFError, wave.Error) as exc:
        raise ValueError("VOICEVOXの音声を読み取れません。") from exc
    return data


def listen(text, choice, stopped):
    wav = make_speech(text or (SAMPLE if choice[0] == PLAYFUL else DEMO), stopped, choice)
    if not wav or stopped.is_set():
        return
    # The short-lived player only owns this preview. The stop button cannot
    # interrupt other players and never changes Windows' volume or mute state.
    code, _ = run_child(["-c", "import sys,winsound; winsound.PlaySound(sys.stdin.buffer.read(), "
                        "winsound.SND_MEMORY | winsound.SND_NODEFAULT)"], wav, stopped, 215)
    if code and not stopped.is_set():
        raise ValueError("PCの音声出力先を確認してください。")

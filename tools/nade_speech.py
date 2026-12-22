"""Local セリフ voice. Piper Plus:つくよみちゃん, the K151 head-pet model.

Matches xangi-stackchan's gen_nade_voices.py and tts.py. The model card,
corpus credits and upstream software licenses ship in tools/nade_voice.
"""
from array import array
from functools import lru_cache
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import time
import unicodedata
import wave


ROOT = Path(__file__).resolve().parents[1]
VOICE = ROOT / "tools" / "nade_voice"
EXE = VOICE / "PiperPlus.Cli.exe"
MODEL = VOICE / "tsukuyomi-chan-6lang-fp16.onnx"
CONFIG = VOICE / "config.json"
DICTIONARY = VOICE / "piper" / "open_jtalk_dic_utf_8-1.11"
NADE_HEADER = ROOT / "firmware/examples/cores3/main/nade_voices.h"
HEADER_HASH = "ad24250cda88c390b8f2e43d287dc756a964cac94bc1aeb6dbb2905d384db9b7"
MAX_WAV = 4 * 1024 * 1024
LANGUAGES = "ja-en-zh-es-fr-pt"


@lru_cache(maxsize=1)
def pet_lines():
    """Use the five unmodified recordings when the matching firmware source is local."""
    try:
        if NADE_HEADER.stat().st_size > 1500000:
            return {}
        source = NADE_HEADER.read_bytes()
    except OSError:
        return {}
    if hashlib.sha256(source).hexdigest() != HEADER_HASH:
        return {}
    pattern = r"// '(.+?)' \(\d+ bytes\)\s+static const uint8_t NADE_VOICE_\w+\[\] = \{([^}]+)\};"
    result = {}
    for text, samples in re.findall(pattern, source.decode("utf-8")):
        wav = bytes.fromhex("".join(re.findall(r"0x([a-fA-F0-9]{2})", samples)))
        with wave.open(io.BytesIO(wav), "rb") as w:
            if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (11025, 1, 2):
                return {}
        result[text] = wav
    return result


def utterances(text):
    # Keep the input out of the command line. Each JSON value is only plain text,
    # including strings that look like Piper switches or output file names.
    for line in text.splitlines():
        line = unicodedata.normalize("NFC", line.strip())
        line = re.sub(r"[ｦ-ﾟ]+", lambda m: unicodedata.normalize("NFKC", m[0]), line)
        while len(line) > 90:
            stop = max(line.rfind(c, 0, 90) for c in "。！？!?、，, 　")
            end = stop+1 if stop >= 25 else 90
            yield line[:end]
            line = line[end:].lstrip()
        if line:
            yield line


def pcm_to_wav(pcm):
    if not pcm or len(pcm) % 2:
        raise ValueError("読み上げる音声がありません。日本語の文章を入力してください。")
    if 44 + 2*((len(pcm)//2 + 1)//2) > MAX_WAV:
        raise ValueError("セリフが長過ぎます。文章を分けてください。")
    # 22050 -> 11025, equivalent to the original audioop.ratecv(..., 2, 1, 22050, 11025, None).
    samples = array("h", pcm)[::2]
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setparams((1, 2, 11025, 0, "NONE", ""))
        wav.writeframes(samples.tobytes())
    return buf.getvalue()


def synthesize_nade(text, stopping):
    if stopping.is_set():
        return None
    text = text.strip()
    if not text:
        raise ValueError("セリフを入力してください。")
    if len(text.encode("utf-8")) > 16384:
        raise ValueError("セリフを短くしてから送ってください。")
    original = pet_lines().get(text)
    if original is not None:
        return original
    required = (EXE, VOICE/"onnxruntime.dll", MODEL, CONFIG,
                *(DICTIONARY / f for f in ("char.bin", "matrix.bin", "sys.dic", "unk.dic")))
    if not all(f.is_file() for f in required):
        raise ValueError("なで声のファイルが不足しています。アプリのZIPをすべて展開してください。")

    data = "".join(json.dumps({"text": s}, ensure_ascii=True)+"\n" for s in utterances(text)).encode("ascii")
    cmd = [str(EXE), "--model", str(MODEL), "--config", str(CONFIG),
           "--json-input", "--output-raw", "--language", LANGUAGES,
           "--length-scale", "1.5", "--noise-scale", "0.667", "--noise-w", "0.8", "--quiet"]
    env = os.environ.copy()
    # Supply the bundled Open JTalk dictionary in Piper's local data tree.
    for key in ("APPDATA", "LOCALAPPDATA", "USERPROFILE", "HOME"):
        env[key] = str(VOICE)
    env["DOTNET_CLI_TELEMETRY_OPTOUT"] = "1"
    try:
        proc = subprocess.Popen(cmd, cwd=VOICE, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    except OSError as e:
        raise ValueError("つくよみちゃんを起動できません。音声ファイルの配置を確認してください。") from e
    with proc:
        until = time.monotonic()+35
        try:
            while not stopping.is_set():
                try:
                    pcm, _ = proc.communicate(input=data, timeout=.15)
                    break
                except subprocess.TimeoutExpired:
                    data = None
                    if time.monotonic() >= until:
                        raise ValueError("音声作成がタイムアウトしました。文章を短くしてお試しください。")
            else:
                return None
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
    if stopping.is_set():
        return None
    if proc.returncode:
        raise ValueError("つくよみちゃんの音声を作成できません。モデルと日本語辞書を確認してください。")
    return pcm_to_wav(pcm)

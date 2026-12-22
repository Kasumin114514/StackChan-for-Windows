"""Synthesize offline Japanese speech as a PCM WAV for the robot speaker."""

import io
from pathlib import Path
import subprocess
import time
import wave


EXE = Path(__file__).resolve().parents[1] / "StackChanWorker.exe"


def synthesize(text, stopping):
    data = text.encode("utf-8")
    if len(data) > 16384:
        raise ValueError("セリフを短くしてから送ってください。")
    with subprocess.Popen([str(EXE), "--speech-worker"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW) as worker:
        deadline = time.monotonic() + 15
        try:
            while not stopping.is_set():
                try:
                    audio, _ = worker.communicate(input=data, timeout=.15)
                    break
                except subprocess.TimeoutExpired:
                    data = None
                    if time.monotonic() >= deadline:
                        raise ValueError("音声の作成に時間がかかっています。セリフを短くして試してください。")
            else:
                return None
        finally:
            if worker.poll() is None:
                worker.kill()
                worker.communicate()
        if worker.returncode == 2:
            raise ValueError("Windowsに日本語の音声が見つかりません。")
        if worker.returncode == 3:
            raise ValueError("セリフを短くしてから送ってください。")
        if worker.returncode != 0:
            raise ValueError("Windowsで音声を作成できませんでした。")

    try:
        with wave.open(io.BytesIO(audio), "rb") as source:
            if source.getnchannels() != 1 or source.getsampwidth() != 2 or source.getnframes() == 0:
                raise ValueError("本体で再生できる音声形式を作成できませんでした。")
            rate = source.getframerate()
            samples = source.readframes(source.getnframes())
    except (wave.Error, EOFError) as error:
        raise ValueError("音声データを読み取れませんでした。") from error
    output = io.BytesIO()
    with wave.open(output, "wb") as pcm:
        pcm.setparams((1, 2, rate, 0, "NONE", ""))
        pcm.writeframes(samples)
    return output.getvalue()

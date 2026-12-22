"""Read microphone PCM packets and return a WAV after restoring speaker mode."""

import io
import json
import time
import wave


RECORD_SECONDS = 8
PCM_RATE = 16000
MIC_PREFIX = b"MIC_PCM:"


def read_packet(connection, buffer, until):
    buffer.extend(connection.readline(4096 - len(buffer)))
    if not buffer.endswith(b"\n"):
        if len(buffer) >= 4096:
            raise RuntimeError("本体からの応答が長すぎます。")
        return None, None
    line = bytes(buffer).rstrip(b"\r\n")
    buffer.clear()
    if not line.startswith(MIC_PREFIX):
        return line, None
    length = line[len(MIC_PREFIX):]
    if not length.isdigit() or len(length) > 4 or not 2 <= int(length) <= 4096 or int(length) % 2:
        raise RuntimeError("マイクから受け取ったデータのサイズが不正です。")
    pcm = bytearray()
    while len(pcm) < int(length) and time.monotonic() < until:
        pcm.extend(connection.read(int(length) - len(pcm)))
    if len(pcm) != int(length):
        raise RuntimeError("マイクの音声受信が途中で終了しました。")
    return None, pcm


def microphone_reply(connection, buffer, until, *, samples=None):
    line, pcm = read_packet(connection, buffer, until)
    if pcm is not None and samples is not None:
        samples.extend(pcm)
    if line and line.startswith(b"{"):
        try:
            packet = json.loads(line)
        except (ValueError, UnicodeError):
            return None
        if isinstance(packet, dict) and "event" not in packet and (packet.get("mode") or packet.get("status") == "error"):
            return packet
    return None


def stop_microphone(connection, buffer):
    connection.write(b"MIC_STOP\n")
    until = time.monotonic() + 2
    while time.monotonic() < until:
        reply = microphone_reply(connection, buffer, until)
        if reply and (reply.get("mode") == "speaker" or reply.get("error") == "not recording"):
            return
        if reply and reply.get("error"):
            break
    raise RuntimeError("本体をスピーカーに戻せませんでした。USB接続をし直してください。")


def record_microphone(connection, finish, cancelled, stopping, notify):
    if cancelled.is_set() or stopping.is_set():
        return None
    buffer, samples = bytearray(), bytearray()
    connection.write(b"MIC_START\n")
    try:
        until = time.monotonic() + 3
        reply = None
        while time.monotonic() < until:
            reply = microphone_reply(connection, buffer, until, samples=samples)
            if reply:
                break
        if not reply or reply.get("mode") != "recording":
            raise ValueError("本体のマイクを起動できませんでした。撮影用ファームを確認してください。")
        if (reply.get("sample_rate"), reply.get("channels"), reply.get("bits")) != (PCM_RATE, 1, 16):
            raise ValueError("本体のマイクが未対応の音声形式を返しました。")
        notify()
        until = time.monotonic() + RECORD_SECONDS
        while (not (finish.is_set() or cancelled.is_set() or stopping.is_set()) and
               time.monotonic() < until and len(samples) < RECORD_SECONDS * PCM_RATE * 2):
            microphone_reply(connection, buffer, until + .3, samples=samples)
    finally:
        stop_microphone(connection, buffer)
    if cancelled.is_set() or stopping.is_set():
        return None
    if len(samples) < PCM_RATE // 2:
        raise ValueError("録音が短すぎます。録音中の表示を確認してから話してください。")
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setparams((1, 2, PCM_RATE, 0, "NONE", ""))
        wav.writeframes(samples[:RECORD_SECONDS * PCM_RATE * 2])
    return output.getvalue()

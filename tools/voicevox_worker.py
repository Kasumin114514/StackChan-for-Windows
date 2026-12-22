"""Private CPU speech worker for the bundled VOICEVOX CORE 0.17.1 C API."""
import ctypes as C
from contextlib import ExitStack
import io
import json
import os
from pathlib import Path
import re
import sys
import unicodedata
import wave

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from voice_presets import PLAYFUL, SOURCE, DELIVERIES, adjust

LIB = BASE / "voicevox"
DICT = BASE / "nade_voice" / "piper" / "open_jtalk_dic_utf_8-1.11"
MAX_AUDIO = 4 * 1024 * 1024 - 44
PTR, STRING = C.c_void_p, C.c_char_p
OUT = C.POINTER(PTR)


class RuntimeOptions(C.Structure):
    _fields_ = [("filename", STRING)]


class InitOptions(C.Structure):
    _fields_ = [("acceleration_mode", C.c_int32), ("cpu_num_threads", C.c_uint16)]


class ModelOptions(C.Structure):
    _fields_ = [("on_existing", C.c_int32)]


class TtsOptions(C.Structure):
    _fields_ = [("enable_interrogative_upspeak", C.c_bool)]


class SynthesisOptions(C.Structure):
    _fields_ = [("enable_interrogative_upspeak", C.c_bool)]


def load_core():
    lib = C.CDLL(str(LIB/"voicevox_core.dll"))

    def bind(name, result, *args):
        func = getattr(lib, "voicevox_"+name)
        func.restype = result
        func.argtypes = list(args)
        setattr(lib, name, func)

    code = C.c_int32
    bind("onnxruntime_load_once", code, RuntimeOptions, OUT)
    bind("open_jtalk_rc_new", code, STRING, OUT)
    bind("open_jtalk_rc_delete", None, PTR)
    bind("synthesizer_new", code, PTR, PTR, InitOptions, OUT)
    bind("synthesizer_delete", None, PTR)
    bind("voice_model_file_open", code, STRING, OUT)
    bind("voice_model_file_delete", None, PTR)
    bind("make_default_load_voice_model_options", ModelOptions)
    bind("synthesizer_load_voice_model", code, PTR, PTR, ModelOptions)
    bind("synthesizer_tts", code, PTR, STRING, C.c_uint32, TtsOptions, C.POINTER(C.c_size_t), OUT)
    bind("synthesizer_create_audio_query", code, PTR, STRING, C.c_uint32, OUT)
    bind("synthesizer_synthesis", code, PTR, STRING, C.c_uint32, SynthesisOptions,
         C.POINTER(C.c_size_t), OUT)
    bind("string_free", None, PTR)
    bind("bytes_free", None, PTR)
    bind("error_result_to_message", STRING, code)
    return lib


def pieces(text):
    for line in text.splitlines():
        line = unicodedata.normalize("NFKC", line.strip())
        while len(line) > 85:
            cut = max(line.rfind(c, 0, 85) for c in "。！？!?、, ")
            cut = cut+1 if cut >= 22 else 85
            yield line[:cut]
            line = line[cut:].lstrip()
        if line:
            yield line


def make_audio(text, speaker, style):
    """Only speech styles listed by the model's public metadata are accepted."""
    table = json.loads((LIB/"speakers.json").read_text(encoding="utf-8"))
    direction = DELIVERIES[style] if speaker == PLAYFUL else None
    filename, key = table[SOURCE][direction.base] if direction else table[speaker][style]
    if not re.fullmatch(r"[0-9]+\.vvm", filename) or type(key) is not int or key < 0:
        raise ValueError("Invalid style")
    if not text.strip() or "\x00" in text or len(text.encode()) > 16384:
        raise ValueError("Invalid text")
    with os.add_dll_directory(str(LIB)), ExitStack() as stack:
        core = load_core()

        def check(result):
            if result:
                raise ValueError(core.error_result_to_message(result).decode("utf-8", "replace"))

        ort, jtalk, synth, model = PTR(), PTR(), PTR(), PTR()
        options = RuntimeOptions(str(LIB/"voicevox_onnxruntime.dll").encode())
        check(core.onnxruntime_load_once(options, C.byref(ort)))
        check(core.open_jtalk_rc_new(str(DICT).encode(), C.byref(jtalk)))
        stack.callback(core.open_jtalk_rc_delete, jtalk)
        check(core.synthesizer_new(ort, jtalk, InitOptions(1, 4), C.byref(synth)))  # CPU
        stack.callback(core.synthesizer_delete, synth)
        check(core.voice_model_file_open(str(LIB/filename).encode(), C.byref(model)))
        stack.callback(core.voice_model_file_delete, model)
        check(core.synthesizer_load_voice_model(synth, model, core.make_default_load_voice_model_options()))
        samples = bytearray()
        for phrase in pieces(text):
            ptr, size = PTR(), C.c_size_t()
            if direction:
                raw = PTR()
                check(core.synthesizer_create_audio_query(synth, phrase.encode(), key, C.byref(raw)))
                try:
                    query = json.loads(C.string_at(raw))
                finally:
                    core.string_free(raw)
                adjust(query, direction)
                payload = json.dumps(query, ensure_ascii=False, allow_nan=False).encode()
                check(core.synthesizer_synthesis(synth, payload, key, SynthesisOptions(True),
                                                 C.byref(size), C.byref(ptr)))
            else:
                check(core.synthesizer_tts(synth, phrase.encode(), key, TtsOptions(True),
                                           C.byref(size), C.byref(ptr)))
            try:
                if size.value > MAX_AUDIO + 4096:
                    raise OverflowError()
                chunk = C.string_at(ptr, size.value)
            finally:
                core.bytes_free(ptr)
            with wave.open(io.BytesIO(chunk), "rb") as wav:
                if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, 24000):
                    raise ValueError("Invalid WAV format")
                if len(samples)+2*wav.getnframes() > MAX_AUDIO:
                    raise OverflowError()
                samples.extend(wav.readframes(wav.getnframes()))
        if not samples:
            raise ValueError("Empty voice")
        out = io.BytesIO()
        with wave.open(out, "wb") as wav:
            wav.setparams((1, 2, 24000, 0, "NONE", ""))
            wav.writeframes(samples)
        return out.getvalue()


if __name__ == "__main__":
    try:
        request = json.loads(sys.stdin.buffer.read())
        sys.stdout.buffer.write(make_audio(**request))
    except OverflowError:
        sys.exit(3)
    except (KeyError, OSError, ValueError, wave.Error) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)

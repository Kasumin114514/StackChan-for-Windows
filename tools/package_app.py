"""Package the StackChan Windows app and its local runtime."""

from pathlib import Path
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "THIRD_PARTY_NOTICES.md", "firmware/LICENSE.upstream", "Strider/LICENSE.txt",
    "firmware/licenses/M5Stack-StackChan.txt", "firmware/licenses/M5Unified.txt",
    "firmware/licenses/M5CoreS3.txt", "firmware/licenses/MicroLink.txt",
    "firmware/licenses/wireguard-lwip.txt",
    "StackChan.exe", "StackChanWorker.exe", "最初にお読みください.txt", "tools/stackchan_app.py",
    "tools/mode_panel.py", "tools/mode_switch.py",
    "tools/dance_mode.py", "tools/dance_panel.py",
    "tools/walk_panel.py", "tools/walk_pad.py", "tools/walk_link.py", "tools/walk_rig.py", "docs/walking.html", "docs/walking.png",
    "tools/walk_assets/strider_view.dll", "tools/walk_assets/strider.bin.gz", "tools/walk_assets/positions.json",
    "tools/walk_assets/LICENSE-Strider.txt", "tools/walk_assets/LICENSE-M5-Hardware.txt",
    "tools/pet_panel.py", "tools/pet_catalog.py", "docs/petting.md",
    "tools/voice_presets.py", "tools/speech_voices.py", "tools/voice_picker.py", "tools/voicevox_worker.py", "docs/voices.md",
    "tools/nade_speech.py", "docs/nade-voice.md",
    "docs/basic-faces.png", "tools/basic_faces.py",
    "docs/avatar-faces.png", "tools/avatar_faces.py", "tools/avatar_gallery.py", "tools/M5Stack-Avatar-LICENSE.txt",
    "tools/dashboard.py", "tools/robot_controls.py", "tools/neck_preview.py", "tools/face_tracking.py", "tools/speech.py",
    "tools/conversation.py", "tools/module_llm.py", "tools/microphone.py", "docs/module_llm.md",
    "Setup-LLM630.cmd", "tools/setup_llm630.py", "tools/setup_llm630.sh",
    "tools/models/haarcascade_frontalface_default.xml", "tools/wheels/pyserial-3.5-py2.py3-none-any.whl",
    "opencv_world455.dll", "opencv_videoio_ffmpeg455_64.dll", "opencv_videoio_msmf455_64.dll",
    "msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll", "concrt140.dll",
    "tools/python/LICENSE.txt", "tools/python/pythonw.exe", "tools/python/python.exe",
    "tools/python/python312.dll", "tools/python/python3.dll",
    "tools/python/vcruntime140.dll", "tools/python/vcruntime140_1.dll", "deps/opencv/LICENSE",
)
DIRECTORIES = (
    "tools/voicevox", "tools/nade_voice", "tools/avatar_lib", "tools/python/DLLs", "tools/python/Lib", "tools/python/tcl", "deps/opencv/licenses",
)
EXCLUDED = {"__pycache__", "ensurepip", "site-packages", "test", "tests"}


def app_files():
    for name in FILES:
        yield ROOT / name
    for name in DIRECTORIES:
        directory = ROOT / name
        if not directory.is_dir():
            raise FileNotFoundError(directory)
        for path in sorted(directory.rglob("*")):
            relative = path.relative_to(directory)
            # ONNX Runtime creates a machine-specific optimized graph locally.
            if ".opt.onnx" in path.name:
                continue
            if path.is_file() and not EXCLUDED.intersection(relative.parts) and path.suffix != ".pyc":
                yield path


def main():
    release = ROOT / "release"
    release.mkdir(exist_ok=True)
    destination = release / "StackChan-Windows-x64.zip"
    with tempfile.NamedTemporaryFile(dir=release, suffix=".zip.tmp", delete=False) as tmp:
        temporary = Path(tmp.name)
    try:
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as archive:
            for path in app_files():
                archive.write(path, (Path("StackChan") / path.relative_to(ROOT)).as_posix())
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
    print(destination)


if __name__ == "__main__":
    main()

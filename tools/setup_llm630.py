"""Set up StackFlow on a LAN-connected LLM630 Compute Kit over Windows OpenSSH."""

import argparse
from contextlib import contextmanager, nullcontext
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import IPv4Address
import json
import os
from pathlib import Path
import re
from secrets import randbelow, token_hex
import shlex
import shutil
import subprocess
import sys
import threading
import time


TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

from module_llm import ASR_MODEL, CHAT_MODEL, ModuleLLM, read_saved_address, save_address
from speech import synthesize


CACHE = TOOLS.parent / ".cache" / "llm630"
REPO_POOL = "https://repo.llm.m5stack.com/m5stack-apt-repo/pool/jammy/ax630c/"
PACKAGE_DEB = re.compile(
    r"(?:lib-llm|llm-(?:sys|llm|whisper|openai-api|model-qwen2\.5-0\.5b-p256-ax630c|model-whisper-tiny))"
    r"_[a-z0-9.+~-]+_arm64\.deb", re.I)
SSH = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "OpenSSH" / "ssh.exe"
TEST_PHRASE = "こんにちは。今日はいい天気ですね。"


def uart_console(port=""):
    sys.path.insert(0, str(TOOLS / "wheels" / "pyserial-3.5-py2.py3-none-any.whl"))
    from serial.tools import list_ports, miniterm

    if not port:
        print("K143のUART端子をデータ通信対応USBケーブルでPCにつなぎます。")
        for device in sorted(list_ports.comports()):
            print(f"  {device.device}  {device.description}")
        port = input("K143をつないで追加されたCOM番号（例 COM7）を入力 > ").strip()
    if not re.fullmatch(r"COM[1-9][0-9]*", port.upper()):
        raise ValueError("K143のCOM番号を指定してください。")
    print("Enterでログイン画面を表示し、ログインして ifconfig を実行します。Ctrl+] で終了します。")
    sys.argv = [sys.argv[0], port.upper(), "115200", "--eol", "LF"]
    miniterm.main()


def cached_packages():
    try:
        entries = json.loads((CACHE / "manifest.json").read_text(encoding="utf-8"))
        if not isinstance(entries, list):
            return []
    except (OSError, ValueError):
        return []
    packages = []
    for entry in entries:
        try:
            name, url, size, digest = (entry[key] for key in ("file", "url", "size", "sha256"))
            if (PACKAGE_DEB.fullmatch(name) and re.fullmatch(re.escape(REPO_POOL) + r"[a-zA-Z0-9._/-]+", url)
                    and url.endswith("/" + name) and re.fullmatch(r"[a-f0-9]{64}", digest)
                    and type(size) is int and size > 0 and (CACHE / name).stat().st_size == size):
                packages.append((name, url, size, digest))
        except (KeyError, OSError, TypeError):
            continue
    return packages


@contextmanager
def package_transfer(packages):
    """Share the selected cache files over loopback for the duration of SSH setup."""
    token = token_hex(16)
    paths = {f"/{token}/{name}": CACHE / name for name, _, _, _ in packages}

    class CacheHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = paths.get(self.path)
            if path is None:
                self.send_error(404)
                return
            try:
                package = path.open("rb")
            except OSError:
                self.send_error(404)
                return
            with package:
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(os.fstat(package.fileno()).st_size))
                self.end_headers()
                try:
                    shutil.copyfileobj(package, self.wfile, length=1024 * 1024)
                except OSError:
                    return

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), CacheHandler) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield token, server.server_port
        finally:
            server.shutdown()
            worker.join()


def install(address):
    if not SSH.is_file():
        raise ValueError("Windowsのオプション機能「OpenSSH クライアント」を有効にしてください。")
    source = (TOOLS / "setup_llm630.sh").read_text(encoding="utf-8")
    command = [str(SSH), "-T", "-o", "ConnectTimeout=8", "-o", "ServerAliveInterval=15",
               "-o", "ServerAliveCountMax=4"]
    remote = ["sh", "-c", source, "stackchan-llm630"]
    packages = cached_packages()
    transfer = package_transfer(packages) if packages else nullcontext()
    with transfer as endpoint:
        if endpoint is not None:
            token, pc_port = endpoint
            print(f"PCに保存済みのパッケージ {len(packages)} 件を、K143のAPTと照合して使います。", flush=True)
            device_port = 49152 + randbelow(16384)
            command.extend(("-R", f"127.0.0.1:{device_port}:127.0.0.1:{pc_port}"))
            for name, url, size, digest in packages:
                remote.extend((url, f"http://127.0.0.1:{device_port}/{token}/{name}", digest, str(size)))
        else:
            print("M5Stackのリポジトリから必要なパッケージを取得します。", flush=True)
        subprocess.run([*command, f"root@{address}", shlex.join(remote)], check=True)


def verify(client, *, wait=False):
    deadline = time.monotonic() + (30 if wait else 0)
    while True:
        try:
            installed = {model.casefold(): model for model in client.models()}
            missing = [model for model in (CHAT_MODEL, ASR_MODEL) if model.casefold() not in installed]
            if missing:
                raise ValueError("APIのモデル一覧で確認できませんでした。 " + "、".join(missing))
            break
        except ValueError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(2)
    chat_model = installed[CHAT_MODEL.casefold()]
    asr_model = installed[ASR_MODEL.casefold()]
    print(f"モデル一覧 OK  {chat_model} / {asr_model}", flush=True)
    print("日本語のサンプル音声を文字起こししています。", flush=True)
    wav = synthesize(TEST_PHRASE, threading.Event())
    recognized = client.transcribe(asr_model, wav)
    print(f"文字起こし OK  {recognized}", flush=True)
    print("会話モデルで返答を生成しています。", flush=True)
    answer = client.reply(chat_model, recognized, ())
    print(f"返答生成 OK  {answer}")
    synthesize(answer, threading.Event())
    print("Windowsの日本語読み上げ OK")


def main():
    parser = argparse.ArgumentParser(description="LLM630 Compute Kit (K143)の会話セットアップ")
    parser.add_argument("ip", nargs="?", help="K143のLAN内IPv4アドレス")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="導入済みのモデル・文字起こし・返答生成を確認")
    mode.add_argument("--uart", nargs="?", const="", metavar="COM", help="K143のUARTコンソールを開く")
    args = parser.parse_args()
    try:
        if args.uart is not None:
            uart_console(args.uart)
            return 0
        address = args.ip
        if address is None:
            previous = read_saved_address()
            hint = f"［Enterで {previous}］" if previous else "［不明ならEnterでUARTを開く］"
            address = input(f"K143のLAN内IPv4アドレス {hint} > ").strip() or previous
            if not address:
                uart_console()
                print("控えたIPを入力するため、このセットアップをもう一度開いてください。")
                return 0
        address = str(IPv4Address(address))
        client = ModuleLLM(address)
        if client.host.startswith("127."):
            raise ValueError("K143のLAN内IPv4アドレスを指定してください。")
        if not args.check:
            print("接続先が手元のK143であることを確認し、SSHの案内に従ってください。", flush=True)
            install(address)
        verify(client, wait=not args.check)
        save_address(address)
        print("セットアップ完了。StackChan.exeで上部の「モード切替」から「Module LLM 会話モード」を選んでください。")
        return 0
    except subprocess.CalledProcessError as error:
        print(f"K143のセットアップが途中で終了しました（終了コード {error.returncode}）。")
        print("直前のメッセージを確認し、同じIPで再実行してください。")
    except (EOFError, KeyboardInterrupt):
        print("\nセットアップを中断しました。")
    except (OSError, ValueError) as error:
        print(f"セットアップを完了できませんでした。{error}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

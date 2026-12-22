"""Client for the StackFlow OpenAI-compatible API on a local Module LLM."""

import http.client
import ipaddress
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
from uuid import uuid4


CHAT_MODEL = "qwen2.5-0.5B-p256-ax630c"
ASR_MODEL = "whisper-tiny"
LOCAL_NETWORKS = tuple(ipaddress.ip_network(network) for network in
                       ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16", "fc00::/7"))
SYSTEM_PROMPT = "あなたはスタックチャンです。話し言葉の日本語で、短く自然に答えてください。"
ADDRESS_FILE = Path(__file__).resolve().parents[1] / ".cache" / "llm630-address.txt"


def read_saved_address():
    try:
        address = ADDRESS_FILE.read_text(encoding="utf-8").strip()
        ModuleLLM(address)
        return address
    except (OSError, ValueError):
        return ""


def save_address(address):
    ADDRESS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=ADDRESS_FILE.parent,
                            prefix="llm630-address-", delete=False) as output:
        temporary = Path(output.name)
        output.write(address + "\n")
    try:
        temporary.replace(ADDRESS_FILE)
    finally:
        temporary.unlink(missing_ok=True)


class ModuleLLMConnectionError(ValueError):
    """The local API could not be reached or the connection was interrupted."""


class ModuleLLM:
    def __init__(self, address):
        address = address.strip()
        if not address:
            raise ValueError("Module LLMのLAN内IPアドレスを入力してください。")
        try:
            url = urlsplit(address if "://" in address else "http://" + address)
            host = url.hostname
            if (url.scheme not in ("http", "https") or not host or url.username is not None or
                    url.query or url.fragment or url.path.rstrip("/") not in ("", "/v1")):
                raise ValueError
            ip = ipaddress.ip_address("127.0.0.1" if host == "localhost" else host)
            if not (ip.is_loopback or any(ip in network for network in LOCAL_NETWORKS)):
                raise ValueError
            port = url.port if url.port is not None else 8000
            if not port:
                raise ValueError
        except ValueError as error:
            raise ValueError("LAN内IPアドレスを入力してください（例 192.168.1.50:8000）。") from error
        self.host, self.port = str(ip), port
        self.connection = http.client.HTTPSConnection if url.scheme == "https" else http.client.HTTPConnection

    def request(self, path, *, body=None, content_type=None, timeout=60):
        connection = self.connection(self.host, self.port, timeout=timeout)
        headers = {"Accept": "application/json"}
        if content_type:
            headers["Content-Type"] = content_type
        try:
            connection.request("GET" if body is None else "POST", "/v1/" + path, body=body, headers=headers)
            response = connection.getresponse()
            data = response.read(1024 * 1024 + 1)
        except (OSError, http.client.HTTPException) as error:
            raise ModuleLLMConnectionError(
                "Module LLMに接続できませんでした。IPアドレスとAPIの起動状態を確認してください。") from error
        finally:
            connection.close()
        if not 200 <= response.status < 300:
            if response.status in (400, 404, 422):
                hint = "APIと選択したモデルを確認してください。"
            else:
                hint = "Module LLM側でサービスの状態を確認してください。"
            raise ValueError(f"Module LLMがHTTP {response.status}を返しました。{hint}")
        try:
            if len(data) > 1024 * 1024:
                raise ValueError
            payload = json.loads(data)
            if not isinstance(payload, dict):
                raise ValueError
            return payload
        except (ValueError, UnicodeError) as error:
            raise ValueError("Module LLMの応答を読み取れませんでした。") from error

    def models(self):
        result = self.request("models", timeout=5).get("data")
        if not isinstance(result, list):
            raise ValueError("Module LLMのモデル一覧を読み取れませんでした。")
        return tuple(dict.fromkeys(row["id"] for row in result[:200]
                                   if isinstance(row, dict) and isinstance(row.get("id"), str) and
                                   0 < len(row["id"]) <= 150 and row["id"].isprintable()))

    def transcribe(self, model, wav):
        boundary = "stackchan-" + uuid4().hex
        parts = []
        for name, value in (("model", model), ("language", "ja"), ("response_format", "json")):
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode("utf-8"))
        parts.extend((
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="recording.wav"\r\n'
            'Content-Type: audio/wav\r\n\r\n'.encode("utf-8"),
            wav, f"\r\n--{boundary}--\r\n".encode("ascii"),
        ))
        text = self.request("audio/transcriptions", body=b"".join(parts),
                            content_type=f"multipart/form-data; boundary={boundary}").get("text")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("音声を認識できませんでした。もう一度話すか、文字で入力してください。")
        return text.strip()

    def reply(self, model, prompt, history):
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        # Small Module LLM models have limited context. Include the most recent exchange.
        if history and len(prompt) < 100:
            question, answer = history[-1]
            messages.extend(({"role": "user", "content": question[:60]},
                             {"role": "assistant", "content": answer[:60]}))
        messages.append({"role": "user", "content": prompt})
        body = json.dumps({"model": model, "messages": messages, "stream": False,
                           "max_tokens": 96}, ensure_ascii=False).encode("utf-8")
        result = self.request("chat/completions", body=body, content_type="application/json")
        try:
            answer = result["choices"][0]["message"]["content"]
            if isinstance(answer, str) and answer.strip():
                return answer.strip()
        except (IndexError, KeyError, TypeError):
            pass
        raise ValueError("Module LLMから返答を取得できませんでした。")

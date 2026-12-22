"""Local Strider HTTP client. No queued movement and no automatic reconnect."""
from http.client import HTTPConnection, HTTPException
from ipaddress import IPv4Address, IPv4Network
import json
from math import isfinite
from pathlib import Path
import os
import tempfile
import queue
import socket
import threading
from time import monotonic
from urllib.parse import urlsplit

NETWORKS = tuple(IPv4Network(s) for s in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
MOVES = {1: "前進", -1: "後退", 2: "右旋回", -2: "左旋回", 0: "停止"}
HOLD_SECONDS = .34
POLL = .115
ADDRESS_FILE = Path(__file__).resolve().parents[1] / "walking" / "last-address.txt"


def parse_host(address):
    address = address.strip()
    if "://" not in address:
        address = "http://" + address
    try:
        uri = urlsplit(address)
        if uri.scheme != "http" or uri.path not in ("", "/") or uri.netloc.lower() != uri.hostname or uri.query or uri.fragment:
            raise ValueError
        if uri.hostname == "strider.local":
            return uri.hostname
        ip = IPv4Address(uri.hostname)
        if any(ip in net for net in NETWORKS) and (int(ip) & 255) not in (0, 255):
            return str(ip)
    except (ValueError, TypeError):
        pass
    raise ValueError("本体のローカルIPv4アドレスか strider.local を入力してください。")


def last_host(path=ADDRESS_FILE):
    try:
        return parse_host(path.read_text("utf8"))
    except (OSError, ValueError):
        return "strider.local"


def remember_host(host, path=ADDRESS_FILE):
    # Keep the verified address local to this app, outside the distribution ZIP.
    temp = None
    try:
        ip = parse_host(host)
        if ip == "strider.local" or last_host(path) == ip:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf8") as stream:
            temp = Path(stream.name)
            stream.write(ip)
        os.replace(temp, path)
    except (OSError, ValueError):
        if temp:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass


def request(host, path):
    conn = HTTPConnection(host, timeout=.38)
    try:
        conn.request("GET", "/api/" + path, headers={"Connection": "close", "Cache-Control": "no-store"})
        reply = conn.getresponse()
        if reply.status != 200 or reply.getheader("Content-Type", "").split(";")[0].strip() != "application/json":
            raise ValueError("Strider の応答ではありません。接続先と歩行用ファームを確認してください。")
        body = reply.read(2049)
        if len(body) > 2048:
            raise ValueError("本体からの応答が長すぎます。接続先を確認してください。")
        obj = json.loads(body)
        fields = {"drive": (-2, 2), "limit": (20, 100), "calib": (0, 3),
                  "center": (-1, 1151), "pos": (-1, 1023), "invert": (0, 1), "smile": (0, 1)}
        if (not isinstance(obj, dict) or any(type(obj.get(k)) is not int or not lo <= obj[k] <= hi
                                             for k, (lo, hi) in fields.items()) or
                type(obj.get("volt")) not in (int, float) or not isfinite(obj["volt"])):
            raise ValueError("Strider v1.1 の状態を読み取れません。機種と接続先を確認してください。")
        return obj
    finally:
        conn.close()


def walk_rates(limit):
    """Strider v1.1 setStick maps integer Y=15..100 to 10..limit percent."""
    if not 20 <= limit <= 100:
        raise ValueError("歩行速度の上限が範囲外です。")
    rates = {}
    for axis in range(15, 101):
        percent = 10 + (axis - 15) * (limit - 10) // 85
        rates.setdefault(percent, axis)
    return rates


def stick(direction, strength):
    if direction not in (1, -1, 2, -2):
        raise ValueError("方向が不正です。")
    strength = max(15, min(100, int(strength)))
    x = 0 if abs(direction) == 1 else (100 if direction > 0 else -100)
    y = 0 if x else direction*strength
    return f"stick?x={x}&y={y}"


def can_turn(data):
    return bool(data and data["calib"] == 2 and data["center"] >= 0)


class WalkSession:
    """A single producer services the firmware, including hold-to-run renewals."""
    def __init__(self, address, transport=request):
        self.host = parse_host(address)
        self.resolved = None
        self.transport = transport
        self.cv = threading.Condition()
        self.results = queue.SimpleQueue()
        self.state = None
        self.closing = self.stopping = self.owned = self.calibrate = False
        self.direction = 0
        self.strength = 30
        self.kick = False
        self.failure = None
        self.expires = 0.
        self.thread = threading.Thread(target=self._work, daemon=True, name="Strider WiFi")
        self.thread.start()

    def press(self, direction, strength):
        with self.cv:
            if (not self.state or self.closing or self.stopping or self.calibrate or self.direction
                    or self.state["calib"] == 1 or self.state["drive"] != 0
                    or direction not in (-2, -1, 1, 2)
                    or (abs(direction) == 2 and not can_turn(self.state))):
                return False
            self.kick = True
            self.direction = direction
            self.strength = strength
            self.expires = monotonic()+HOLD_SECONDS
            self.cv.notify()
            return True

    def pad_available(self):
        """A new direction may start only after the previous stop was acknowledged."""
        with self.cv:
            return bool(self.state and not (self.closing or self.stopping or self.owned
                        or self.calibrate or self.direction or self.state["drive"]
                        or self.state["calib"] == 1))

    def renew(self, strength):
        with self.cv:
            if self.direction and monotonic() < self.expires:
                self.expires = monotonic()+HOLD_SECONDS
                self.strength = strength
                return True
            return False

    def start_calibration(self):
        with self.cv:
            if (self.closing or self.direction or self.stopping or self.owned or self.calibrate or not self.state
                    or self.state["drive"] or self.state["calib"] == 1):
                return False
            self.calibrate = True
            self.cv.notify()
            return True

    def stop(self, explicit=False):
        with self.cv:
            self.stopping |= bool(self.owned or self.direction or self.calibrate or (explicit and self.state))
            self.direction = 0
            self.kick = False
            self.calibrate = False
            self.cv.notify()

    def close(self):
        with self.cv:
            self.closing = True
            self.stop()
        # The worker sends a final stop on the existing connection target.
        self.thread.join(timeout=.95)
        return not self.thread.is_alive()

    def _work(self):
        deadline = 0.
        try:
            host = self.host
            if host == "strider.local":
                try:
                    host = parse_host(socket.gethostbyname(host))
                except socket.gaierror:
                    with self.cv:
                        if self.closing:
                            return
                        self.cv.wait(.18)
                        if self.closing:
                            return
                    host = parse_host(socket.gethostbyname(host))
            self.resolved = host
            misses = 0
            while True:
                with self.cv:
                    now = monotonic()
                    if self.direction and now >= self.expires:
                        self.stop()
                    if self.stopping:
                        path = "stop"
                    elif self.closing:
                        break
                    elif self.calibrate:
                        self.calibrate = False
                        path = "calibrate"
                        self.owned = True
                    elif now < deadline and not self.kick:
                        self.cv.wait(min(deadline-now, .06))
                        continue
                    elif self.direction:
                        self.kick = False
                        path = stick(self.direction, self.strength)
                        self.owned = True
                    else:
                        path = "state"
                try:
                    data = self.transport(host, path)
                except (HTTPException, OSError):
                    with self.cv:
                        # An idle status request may hit a sleeping radio. A loss during
                        # motion, calibration or a pending command still stops the run.
                        if (path != "state" or self.owned or self.direction or self.calibrate or
                                self.stopping or self.closing or misses >= 2 or
                                (self.state and (self.state["drive"] or self.state["calib"] == 1))):
                            raise
                        self.state = None
                        misses += 1
                        self.results.put(("retry", misses))
                        deadline = monotonic() + .12
                    continue
                misses = 0
                when = monotonic()
                with self.cv:
                    if path == "stop":
                        if data["drive"] or data["calib"] == 1:
                            raise ValueError("停止の応答を確認できません。実機を確認してください。")
                        self.owned = self.stopping = False
                    elif path.startswith("stick") and self.direction and data["drive"] != self.direction:
                        raise ValueError("本体が歩行指令を受け付けませんでした。")
                    elif path == "state" and self.owned and not self.direction and data["calib"] != 1:
                        self.owned = False
                    self.state = data
                    deadline = when + (POLL if self.owned or data["drive"] or data["calib"] == 1 else .26)
                    self.results.put(("state", (when, data)))
        except (HTTPException, OSError, ValueError, OverflowError) as exc:
            if isinstance(exc, socket.gaierror):
                text = "strider.local が見つかりません。本体の操作用QRの下にあるIPを入力してください。"
            elif type(exc) is ValueError:
                text = str(exc)
            elif not self.state and not self.owned:
                text = f"{host} から応答がありません。Wi-Fiと本体IPを確認し、IPが変わったら strider.local で再接続してください。"
            else:
                text = "通信が切れました。歩行用Wi-Fi、IP、電源を確認してください。"
            with self.cv:
                self.closing = True
                self.direction = 0
            if self.owned or self.stopping:
                try:
                    final = self.transport(host, "stop")
                    if final["drive"] or final["calib"] == 1:
                        raise ValueError
                    text += " 停止応答を受信しました。"
                except (HTTPException, OSError, ValueError, OverflowError):
                    text += " 停止未確認。実機を確認してください。"
            self.failure = text
            self.results.put(("error", text))

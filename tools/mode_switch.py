"""USB boot selection for the paired StackChan. No transport commands move the robot."""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import sys
import time
import zlib

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "walking"
CONFIG = DATA / "device.json"
APPS = (0x10000, 0x650000)
SLOT = 0x640000
SECTOR = 4096
OTA = 0xE000
TOTAL = 0x1000000
FILES = ("firmware/stackchan-strider-v1.1.0.bin", "normal.bin")
MODES = ("walk", "normal")
VERSION = "cores3-main-0.24-desktop.9"


class ModeError(Exception):
    pass


def require(ok, reason):
    if not ok:
        raise ModeError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def report(msg):
    print("\n@@ " + msg, flush=True)


def sector(seq):
    # ESP-IDF esp_ota_select_entry_t with OTA_IMG_UNDEFINED, like the original.
    raw = struct.pack("<I", seq)
    return raw + b"\xff"*24 + struct.pack("<I", zlib.crc32(raw, 0xffffffff)) + b"\xff"*(SECTOR-32)


def selection(ota):
    require(len(ota) == SECTOR*2, "起動情報を取得できません。")
    seqs = []
    for i in range(2):
        page = ota[SECTOR*i:SECTOR*(i+1)]
        seq = int.from_bytes(page[:4], "little")
        if page in (b"\xff"*SECTOR, bytes(4) + b"\xff"*(SECTOR-4)):
            continue
        require(0 < seq < 0xfffffffe and page == sector(seq) and (seq-1) % 2 == i,
                "未対応の起動情報です。書き換えずに中止しました。")
        seqs.append(seq)
    require(seqs and max(seqs)-min(seqs) <= 1, "起動先を特定できません。")
    return max(seqs)


def save_exclusive(path, blob):
    with path.open("xb") as f:
        f.write(blob)
        f.flush()
        os.fsync(f.fileno())
    require(path.read_bytes() == blob, "保存内容が一致しません。")


def load_images(cfg):
    images = tuple((DATA / name).read_bytes() for name in FILES)
    for image, digest in zip(images, cfg["images"], strict=True):
        require(1024 < len(image) <= SLOT and sha(image) == digest and image[0] == 0xe9
                and image[12:14] == b"\x09\x00" and image[23] == 1 and
                hashlib.sha256(image[:-32]).digest() == image[-32:],
                "PC側の起動用ファイルが一致しません。")
    require(VERSION.encode() in images[1], "通常版のバージョンが違います。")
    return images


def change(flash, cfg, images, target, install, backup_root, progress=report):
    require(target in MODES, "不明な起動先です。")
    selected = MODES.index(target)
    progress("起動領域と歩行版を照合しています")
    head = flash.read(0, APPS[0])
    require(sha(head[:0x9000]) == cfg["layout"], "起動プログラムか領域配置が変わっています。")
    old = head[OTA:APPS[0]]
    seq = selection(old)
    active = (seq-1) % 2
    require(flash.matches(APPS[0], images[0]), "この機体に登録した歩行版と一致しません。")
    installed = flash.matches(APPS[1], images[1])
    if not installed:
        require(install and selected == 1 and active == 0 and seq == 1 and sha(old) == cfg["original_ota"],
                "通常版が未導入か、別のファームに変更されています。")
        progress("初回のみ本体全体を保存します。USBは接続したままにしてください")
        snapshot = bytearray()
        for i in range(16):
            snapshot.extend(flash.read(i<<20, 1<<20))
            progress(f"本体をバックアップしています　{i+1} / 16 MB")
        snapshot = bytes(snapshot)
        require(len(snapshot) == TOTAL and snapshot[:APPS[0]] == head and
                snapshot[APPS[0]:APPS[0]+len(images[0])] == images[0] and
                sha(snapshot[APPS[1]:APPS[1]+SLOT]) == cfg["original_slot"],
                "未使用領域の内容または機体構成が変わっています。導入を中止しました。")
        progress("バックアップを実機と照合しています")
        dest = backup_root / datetime.now().strftime("%Y%m%d-%H%M%S-%f-before-dual")
        dest.mkdir(parents=True)
        save_exclusive(dest / "full-flash.bin", snapshot)
        require(flash.matches(0, snapshot), "バックアップが実機と一致しません。")
        record = dict(device=cfg["device"], full_sha256=sha(snapshot), images=list(map(sha,images)),
                      active=active, verified=True, offset=APPS[1], size=len(images[1]))
        save_exclusive(dest / "manifest.json", json.dumps(record, indent=2).encode())
        progress("通常版を2つ目の起動領域へ追加しています")
        flash.write(APPS[1], images[1])
        progress("通常版を読み戻して照合しています")
        require(flash.read(APPS[1], len(images[1])) == images[1], "通常版の照合に失敗しました。歩行版を維持します。")
    if active == selected:
        progress("指定した起動先が既に選択されています")
        return seq
    progress("次回の起動先を切り替えています")
    require(flash.read(OTA, 2*SECTOR) == old, "起動情報が変化したので中止しました。")
    # Write only the inactive record. The current boot choice remains intact.
    offset = SECTOR * selected
    page = sector(seq+1)
    flash.write(OTA + offset, page)
    result = flash.read(OTA, 2*SECTOR)
    require(result == old[:offset] + page + old[offset+SECTOR:] and selection(result) == seq+1,
            "起動先の照合に失敗しました。電源と本体の表示を確認してください。")
    return seq+1


class Flash:
    def __init__(self, esp, cmds):
        self.esp = esp
        self.cmds = cmds

    def matches(self, address, data):
        # Use the same on-device verification operation as esptool verify-flash.
        return self.esp.flash_md5sum(address, len(data)).lower() == hashlib.md5(data).hexdigest()

    def read(self, address, size):
        data = self.cmds.read_flash(self.esp, address, size, no_progress=True)
        require(data and len(data) == size, "本体からの読み込みが途中で止まりました。")
        return data

    def write(self, address, data):
        require((address in (OTA, OTA+SECTOR) and len(data) == SECTOR) or
                (address == APPS[1] and 1024 < len(data) <= SLOT), "書き込み範囲が不正です。")
        self.cmds.write_flash(self.esp, [(address, data)], no_progress=True)

def paired(port, cfg):
    from serial.tools.list_ports import comports
    return any(p.device.upper() == port and p.vid == 0x303a and p.pid == 0x1001
               and (p.serial_number or "").upper() == cfg["device"] for p in comports())


def status(port, cfg):
    import serial
    until = time.monotonic() + 16
    while time.monotonic() < until:
        if not paired(port, cfg):
            time.sleep(.35)
            continue
        try:
            s = serial.Serial(port=None, baudrate=921600, timeout=.18, write_timeout=.4)
            s.port = port
            s.dtr = s.rts = False
            with s:
                send = 0
                while time.monotonic() < until:
                    if time.monotonic() >= send:
                        s.write(b"STATUS\n")
                        send = time.monotonic() + .7
                    raw = s.readline(2048)
                    if not raw.startswith(b"{"):
                        continue
                    try:
                        data = json.loads(raw)
                    except ValueError:
                        continue
                    if isinstance(data, dict) and data.get("version") == VERSION:
                        return data
        except serial.SerialException:
            time.sleep(.3)
    raise ModeError("通常版の起動先は選択済みですが、USB応答は未確認です。再検索して「接続」をお試しください。")


def run(port, target, install=False):
    cfg = json.loads(CONFIG.read_text("utf8"))
    images = load_images(cfg)
    sys.path.insert(0, str(DATA / "runtime"))
    from esptool import cmds
    require(re.fullmatch(r"COM[1-9][0-9]*", port) and paired(port, cfg),
            "登録した本体が見つかりません。本体をUSB接続して「再検索」でポートを選び直してください。")
    report(f"{port} の機体を確認しています")
    with cmds.connect_esp(port=port, chip="esp32s3", connect_attempts=3) as rom:
        esp = rom
        try:
            require(rom.CHIP_NAME == "ESP32-S3" and not rom.secure_download_mode and
                    bytes(rom.read_mac()).hex(":").upper() == cfg["device"],
                    "登録されていない機体です。")
            require(not rom.get_secure_boot_enabled() and not rom.get_flash_encryption_enabled(),
                    "この本体の保護設定には対応していません。")
            esp = cmds.run_stub(rom)
            esp.change_baud(921600)
            cmds.attach_flash(esp)
            require(cmds.detect_flash_size(esp) == "16MB", "想定したメモリ容量と異なります。")
            seq = change(Flash(esp, cmds), cfg, images, target, install, ROOT / "backups")
        finally:
            cmds.reset_chip(esp)
    marker = DATA / "selected.txt"
    pending = marker.with_suffix(".tmp")
    pending.write_text(target, "utf8")
    pending.replace(marker)
    report("本体を再起動しています")
    if target == "normal":
        data = status(port, cfg)
        fields = ("version", "servo", "yaw_min", "yaw_max", "torque", "home_calibrated", "camera", "dance_rgb", "stack_led")
        print(json.dumps({k:data.get(k) for k in fields}), flush=True)
        report("通常版の起動を確認しました" if data.get("servo") else
               "通常版が起動しました。首の制御は無効です。本体の電源を完全に切って入れ直してください。")
    else:
        report("歩行版の起動先を確認しました。本体画面で起動を確認してください。")
    return seq


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("port")
    parser.add_argument("target", choices=MODES)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    try:
        run(args.port, args.target, args.install)
    except Exception as error:
        print(type(error).__name__, str(error), file=sys.stderr, flush=True)
        report(str(error) if isinstance(error, ModeError) else
               "通信またはファイル確認に失敗しました。USBの接続と他アプリのCOM使用を確認してください。")
        sys.exit(1)

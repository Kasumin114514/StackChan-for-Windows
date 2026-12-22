"""Offline regression tests. No serial port, camera, or firmware required."""
import dataclasses
import io
from pathlib import Path
import queue
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import avatar_gallery as gallery
from avatar_faces import COLORS, GROUPS, PRESETS, NATIVE, SEQUENCE, INTERVAL, Style, encode_frames, render
from PIL import Image
from robot_controls import RobotSession


class StubLink:
    def __init__(self):
        self.lines = queue.SimpleQueue()
        self.frames = {}
        self.commands = []
        self.remaining = 0
        self.current = None

    def write(self, chunk):
        if self.remaining:
            self.frames[self.current].extend(chunk)
            self.remaining -= len(chunk)
            if self.remaining == 0:
                self.ack(sprite_image=self.current, size=len(self.frames[self.current]))
        else:
            cmd, data = chunk.decode("ascii").strip().split(":")
            self.commands.append(cmd)
            if cmd == "SIMG":
                self.current, self.remaining = map(int, data.split(","))
                self.frames[self.current] = bytearray()
                self.lines.put(b"READY\n")
            elif cmd == "SFRAME":
                self.ack(sprite_frame=int(data), size=len(self.frames[int(data)]))
            elif cmd == "SANIM":
                interval, *slots = map(int, data.split(","))
                assert 50 <= interval <= 5000 and len(slots) <= 16 and all(k in self.frames for k in slots)
                assert slots == [slots[0]+i for i in SEQUENCE]
                self.ack(sprite_anim=True, frames=len(slots), interval_ms=interval)
            elif cmd == "FACE_STYLE":
                key, *ratios = data.split(",")
                assert key in NATIVE and len(ratios) == 3 and all(0 <= int(r) <= 100 for r in ratios)
                self.ack(face_style=True)
            elif cmd == "FACE" and data == "reset":
                self.ack(face_reset=True)
            else:
                raise AssertionError(chunk)
        return len(chunk)

    def ack(self, **fields):
        import json
        self.lines.put((json.dumps(dict(status="ok", **fields))+"\n").encode())

    def readline(self, limit):
        return self.lines.get_nowait()


class FacesTest(unittest.TestCase):
    def test_render(self):
        self.assertEqual(len(PRESETS), 48)
        self.assertEqual(len(NATIVE), 24)
        self.assertEqual(sum(map(len, GROUPS.values())), len(PRESETS))
        for key in PRESETS:
            style = Style.preset(key)
            for value in (0, 1, 50, 100):
                opt = dataclasses.replace(style, left=value, right=100-value, mouth=value)
                self.assertEqual(render(opt).size, (320, 240))
            if not style.native:
                for color in COLORS:
                    im = render(dataclasses.replace(style, color=color))
                    self.assertTrue(any(lo != hi for lo, hi in im.getextrema()))
                frames = encode_frames(style)
                self.assertEqual(len(frames), 4)
                for data in frames:
                    with Image.open(io.BytesIO(data)) as im:
                        im.load()
                        self.assertEqual(im.size, (320, 240))
                        self.assertEqual(im.mode, "RGB")
                        self.assertFalse(im.info.get('progressive'))
                        self.assertLess(len(data), 512*1024)

    def test_basic_parts(self):
        from avatar_faces import BASIC_PAGES
        from basic_faces import EXTRA
        from generate_basic_faces import generate
        self.assertEqual([len(rows) for rows in BASIC_PAGES.values()], [6]*4)
        self.assertEqual(len(EXTRA), 18)
        self.assertEqual(len({render(Style.preset(k)).tobytes() for k in EXTRA}), 18)
        for k in EXTRA:
            look = Style.preset(k)
            self.assertTrue(look.native)
            self.assertNotEqual(render(look).tobytes(), render(dataclasses.replace(look,mouth=100)).tobytes())
            self.assertNotEqual(render(look).tobytes(), render(look,3).tobytes())
        header = Path(__file__).resolve().parents[1]/"firmware/examples/cores3/main/basic_parts.h"
        self.assertEqual(header.read_text(encoding="utf-8"), generate())

    def test_favorites(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)/"saved.json"
            p.write_text('[{"key":"none"}]', encoding="utf8")
            self.assertEqual(gallery.read_favorites(p), [])
            p.write_text('[{"key":"cat","color":"ミント","mouth":41}]', encoding="utf8")
            self.assertEqual(gallery.read_favorites(p), [Style("cat", "ミント", mouth=41)])

    def test_protocol(self):
        s = RobotSession.__new__(RobotSession)
        s.stopping, s.lock, s.requests, s.sprite_base = threading.Event(), threading.Lock(), {}, 0
        link = StubLink()
        for key in NATIVE:
            self.assertTrue(s.show_face(link, Style.preset(key))["face_style"])
        for key in ("smile", "cat", "love"):
            reply = s.show_face(link, Style.preset(key))
            self.assertEqual(reply['interval_ms'], INTERVAL)
        self.assertEqual(len(link.frames), 8)
        still = dataclasses.replace(Style.preset("wink"), animate=False)
        self.assertIn("sprite_frame", s.show_face(link, still))
        self.assertEqual(link.commands[-1], "SFRAME")
        s.requests["face"] = (None,)
        self.assertIsNone(s.show_face(link, still))
        self.assertTrue(s.show_face(link, None)["face_reset"])


if __name__ == "__main__":
    unittest.main()

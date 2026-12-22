"""Millimetre-scale Strider assembly. See walk_assets for the upstream licenses."""
from ctypes import CDLL, c_int, c_float, c_void_p, c_char_p, create_string_buffer
import gzip
import hashlib
import json
import math
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "walk_assets"
RIG = json.loads((ASSETS / "positions.json").read_bytes())
LEGS = {"RR": "右後", "RF": "右前", "LR": "左後", "LF": "左前"}


def interpolate(a, b, t):
    return a + (b - a) * t


def kinematics(frame):
    """Forward travel is only for the preview grid, never real-world odometry."""
    laps, phase = divmod(frame, 120)
    i = int(phase)
    t = phase - i
    j = (i+1) % 120
    feet = RIG["feet"]
    xyz = [interpolate(feet[i*12+k], feet[j*12+k], t) for k in range(12)]
    travel = laps*RIG["forward"][120] + interpolate(RIG["forward"][i], RIG["forward"][i+1], t)
    return travel, [xyz[n:n+3] for n in range(0, 12, 3)], RIG["support"][i]


class StriderRig:
    def __init__(self):
        self.data = gzip.decompress((ASSETS / "strider.bin.gz").read_bytes())
        if hashlib.sha256(self.data).hexdigest() != RIG["hash"]:
            raise ValueError("3Dデータの整合性を確認できません。")
        self.lib = dll = CDLL(str(ASSETS / "strider_view.dll"))
        dll.rig_create.argtypes = [c_char_p, c_int]
        dll.rig_create.restype = c_void_p
        dll.rig_release.argtypes = [c_void_p]
        dll.rig_release.restype = None
        dll.rig_draw_steered.argtypes = [c_void_p, c_int, c_int] + [c_float]*6 + [c_int, c_void_p, c_float, c_float]
        dll.rig_draw_steered.restype = c_int
        self.obj = dll.rig_create(self.data, len(self.data))
        if not self.obj:
            raise ValueError("3Dモデルを読み込めません。")
        self.size = 0

    def render(self, w, h, frame, azimuth, elevation, zoom, explode, travel, flags, heading=0., sideways=0.):
        if w*h*3 != self.size:
            self.buffer = create_string_buffer(w*h*3)
            self.size = w*h*3
        if not self.lib.rig_draw_steered(self.obj, w, h, min(frame % 120., 119.99998),
                                 math.radians(azimuth), math.radians(elevation), zoom,
                                 explode, travel, flags, self.buffer, math.radians(heading), sideways):
            raise ValueError("3Dビューの描画範囲を確認してください。")
        return self.buffer.raw

    def close(self):
        if self.obj:
            self.lib.rig_release(self.obj)
            self.obj = None

    def __del__(self):
        if getattr(self, 'obj', None):
            self.close()


class Phase:
    """Map absolute yaw samples to a crank phase relative to a manual reference."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.raw = self.last = None
        self.sampled = self.velocity = self.frame = self.start = self.goal = 0.
        self.span = .12
        self.zero = 0.
        self.sign = 1
        self.aligned = False
        self.valid = False
        self.rejected = 0

    def align(self, crank, reverse=False):
        if not self.valid:
            return False
        self.sign = -1 if reverse else 1
        self.zero = self.raw - self.sign * crank * 3.2
        self.start = self.goal = self.frame = -crank/3.
        self.aligned = True
        return True

    def sample(self, pos, now, driving):
        self.raw = pos
        self.valid = 10 < pos < 1015
        if not self.valid:
            return
        if self.last is not None:
            dt = max(.02, now - self.last_time)
            delta = (pos - self.last + 576) % 1152 - 576
            if abs(delta) > 1800*dt + 40 and self.rejected < 2:
                self.valid = False
                self.rejected += 1
                return
            self.velocity = -self.sign * delta * 120 / (1152*dt) if driving else 0.
            self.span = min(.22, dt)
        self.rejected = 0
        self.last, self.last_time = pos, now
        self.start = self.value(now)
        dest = (self.zero-pos)*self.sign*120/1152
        self.goal = dest + 120*round((self.start-dest)/120)
        self.sampled = now

    def value(self, now):
        # Smooth two real samples. Freeze on missing data, do not infer travel or heading.
        t = min(1., max(0., (now-self.sampled)/self.span))
        self.frame = interpolate(self.start, self.goal, t)
        return self.frame

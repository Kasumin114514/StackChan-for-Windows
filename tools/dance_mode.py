"""A USB dance is a series of single, bounded moves. The device never loops on its own."""
from dataclasses import dataclass
from math import cos, sin, tau
import threading
from collections import deque
import json
import os
from pathlib import Path
import tempfile
import time

from face_tracking import NECK_LIMITS


# A figure eight, a side sweep and a nod. Mirror the order of left/right each lap.
PATH = (
    (0, -1), (.68, -.64), (1, .13), (.62, .88),
    (0, .17), (-.58, -.65), (-1, -.06), (-.64, .91),
    (0, 0), (.78, -.54), (.86, .35), (0, 1),
    (-.83, .49), (-.86, -.52), (0, -.26), (0, .72),
)


# A small ellipse for the quietest mode. The fastest mode makes wider
# diagonal cuts with intermediate poses instead of jumping between end stops.
SWAY = (
    (0, -1), (.71, -.71), (1, 0), (.71, .71),
    (0, 1), (-.71, .71), (-1, 0), (-.71, -.71),
) * 2
BURST = (
    (0, -1), (.85, -.38), (1, .72), (.1, .13),
    (-.8, -.78), (-1, .3), (-.18, 1), (.76, .18),
    (0, -.85), (-.9, -.24), (-.35, .94), (.56, .15),
    (1, -.82), (.2, .38), (-.72, .89), (-.6, -.27),
)

# The existing continuous RGB firmware accepts only dance1/2/3. Keep the
# hardware profile independent of the five app modes, including in previews.
RGB_RATES = (.42, .76, 1.12)


@dataclass(frozen=True)
class Level:
    name: str
    yaw: int
    pitch: int
    interval: float
    colors: tuple
    light_interval: float
    rgb_profile: int
    path: tuple = PATH

    @property
    def rate(self):
        return RGB_RATES[self.rgb_profile-1]


LEVELS = (
    Level("そよそよ", 6, 4, 1.28, ("blue", "green", "rainbow", "red"), .64, 1, SWAY),
    Level("ゆったり", 9, 5, .94, ("green", "blue", "rainbow", "red"), .46, 1),
    Level("ノリノリ", 16, 6, .71, ("red", "rainbow", "blue", "green", "rainbow", "blue"), .34, 2),
    Level("全力", 23, 7, .55, ("rainbow", "red", "blue", "rainbow", "green", "red", "rainbow", "blue"), .26, 3),
    Level("超全力", 36, 8, .50, ("rainbow", "blue", "red", "green", "rainbow", "red", "blue", "green"), .24, 3, BURST),
)
DEFAULT_LEVEL = next(i for i, mode in enumerate(LEVELS) if mode.name == "ノリノリ")


# Only the dance uses this inner envelope. Leave the manual/follow limits intact.
EDGE_MARGIN = 4
FAST_MARGIN = 6
TRACK_TOLERANCE = 4
RECHECK = .15
# K151-R uses a horizontal reference near the bottom of its pitch travel.
# These are app-relative commands, not absolute mechanical angles.
DANCE_PITCH = (8, 24)
NORMAL_BOUNDS = ((-NECK_LIMITS[0], NECK_LIMITS[0]), DANCE_PITCH)
LOG_PATH = Path(__file__).resolve().parents[1] / "logs" / "last-dance.json"


def save_log(job, message, path=LOG_PATH):
    """Save a bounded diagnostic on completion. Never delay a motion or an emergency stop."""
    log = {"ended": time.strftime("%Y-%m-%d %H:%M:%S"),
           "mode": LEVELS[job.level].name, "duration_setting": job.seconds,
           "message": message, "initial_pose": job.initial_pose, "events": list(job.history)}
    tmp = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf8", delete=False) as f:
            tmp = Path(f.name)
            json.dump(log, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except OSError:
        if tmp:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass


def dance_window(origin, level, bounds=NORMAL_BOUNDS):
    """Fit the whole path into the usable range instead of clipping individual poses."""
    yaw, pitch = origin
    (left, right), (bottom, top) = bounds
    # Retain some yaw travel for small modes even at the outermost start.
    margin = FAST_MARGIN if level.interval <= .50 else EDGE_MARGIN
    edge = max(NECK_LIMITS[0] - margin, abs(yaw) - level.yaw + 3)
    left = max(yaw - level.yaw, -edge, left)
    right = min(yaw + level.yaw, edge, right)
    # Shift the whole vertical stroke so low starting poses still get a full arc.
    bottom, top = max(DANCE_PITCH[0], bottom), min(DANCE_PITCH[1], top)
    center = max(bottom + level.pitch, min(top - level.pitch, pitch))
    return (left, right), (max(bottom, center - level.pitch), min(top, center + level.pitch))


def dance_target(origin, step, level, previous=None, bounds=NORMAL_BOUNDS):
    lap, pose = divmod(step, len(level.path))
    u, v = level.path[pose]
    if lap % 2:
        u = -u
    if origin[0] > 0:
        u = -u
    if origin[1] > sum(DANCE_PITCH)/2:
        v = -v
    def pose_axis(pair, weight):
        lo, hi = pair
        if hi-lo == 3 and 0 < abs(weight) < 1:
            # In a four-position window, reserve the endpoints for the peaks.
            return lo + 1 + int(weight > 0)
        return round(lo + (weight+1)*.5*(hi-lo))
    yaw, pitch = dance_window(origin, level, bounds)
    target = (pose_axis(yaw, u), pose_axis(pitch, v))
    # Changing choreography mid-loop can put the next pose on the opposite side.
    # Limit each transition to the excursion used by the full-speed routine.
    prior = origin if previous is None else previous
    # The entire vertical band fits within one 25 degree transition.
    return max(prior[0] - 36, min(prior[0] + 36, target[0])), target[1]


def light_preview(phase, index):
    """Match the on-device hue and moving highlights before RGB565 quantization."""
    colors = []
    for n in range(12):
        u = n/12
        hue = u + phase + .11*sin(tau*(.5*phase-u))
        crest = .5 + .5*cos(tau*(2*u-1.75*phase))
        wash = .5 + .5*sin(tau*(u+.75*phase))
        light = 44 + (80+38*LEVELS[index].rgb_profile)*(.32*wash+.68*crest**2)
        glint = 16*crest**3
        def channel(h):
            return round(glint + (light-glint)*min(1, max(0, abs(6*(h%1)-3)-1)))
        colors.append("#%02x%02x%02x" % (channel(hue), channel(hue-1/3), channel(hue+1/3)))
    return colors


PATTERNS = ("off", "red", "green", "blue", "white", "rainbow", "thinking", "talking", "error")


class DanceError(Exception):
    """A rejected command or poor tracking. Stop issuing moves until the user intervenes."""


class TrackingFault(DanceError):
    """Do not try another pose while the neck position is uncertain."""


class OutsideRange(DanceError):
    """The firmware rejected this pair before writing either axis."""


def unavailable(status):
    if not status:
        return "USBで本体に接続すると、ダンスを開始できます。"
    if not status.get("servo") or not status.get("neck_feedback"):
        return "首のサーボと角度の読み取りに対応した本体が必要です。"
    if not status.get("home_calibrated"):
        return "「首の操作」で水平位置を登録してください。"
    if not status.get("stack_led") or status.get("stack_led_pattern") not in PATTERNS:
        return "本体のRGB LEDを認識できません。接続を確認してください。"
    return ""


def position(reply):
    pair = reply.get("neck_position")
    if (reply.get("status") != "ok" or not isinstance(pair, list) or len(pair) != 2 or
            any(type(x) not in (float, int) or not abs(x) <= limit + .5 for x, limit in zip(pair, NECK_LIMITS))):
        raise TrackingFault("首の角度を確認できません。「首の操作」でホームに戻してください。")
    return tuple(pair)


class DanceRun:
    """Only the serial worker calls poll(). The UI changes level, heartbeat and cancel."""

    def __init__(self, level, seconds):
        self.level = level
        self.seconds = seconds
        self.cancel = threading.Event()
        self.heartbeat = time.monotonic()
        self.origin = self.target = self.started = self.previous_led = None
        self.next_move = 0.
        self.next_color = float("inf")
        self.step = 0
        self.continuous = False
        self.color = None
        self.color_index = 0
        self.bounds = NORMAL_BOUNDS
        self.recheck = None
        self.extra_check = False
        self.done = False
        self.initial_pose = None
        self.history = deque(maxlen=96)
        self.late_turn = False

    def _record(self, event, **details):
        elapsed = 0.0 if self.started is None else time.monotonic() - self.started
        self.history.append({"seconds": round(elapsed, 3), "event": event, **details})

    def _begin(self, exchange):
        status = exchange("STATUS", "version")
        issue = unavailable(status)
        if issue:
            raise DanceError(issue)
        if status.get("mic_recording") or status.get("playing") or status.get("queued"):
            raise DanceError("録音や発話が終わってから開始してください。")
        if "pet_mask" in status:
            pet = exchange("PET:read", "pet_mask")
            if pet.get("status") != "ok" or pet.get("active") or pet.get("overlay"):
                raise DanceError("なでなでの反応が終わってから開始してください。")
        angles = position(exchange("NECK:read", "neck_position"))
        if angles[1] < -10:
            raise DanceError("開始位置が低すぎます。首の向きと水平位置を確認してください。")
        self.initial_pose = angles
        self.origin = (round(angles[0]), max(DANCE_PITCH[0], min(DANCE_PITCH[1], round(angles[1]))))
        self._record("start", measured=angles, return_to=self.origin)
        self.previous_led = status["stack_led_pattern"]
        self.continuous = status.get("dance_rgb") is True
        self.started = time.monotonic()

    def _move(self, exchange, target):
        if not (-NECK_LIMITS[0] <= target[0] <= NECK_LIMITS[0] and DANCE_PITCH[0] <= target[1] <= DANCE_PITCH[1]):
            raise DanceError("ダンスの可動範囲を超える指令を中止しました。")
        self._record("move", target=target, mode=LEVELS[self.level].name)
        reply = exchange(f"NECK:{target[0]},{target[1]},0", "neck_sent")
        if reply.get("status") == "error" and reply.get("error") == "neck angle outside range":
            raise OutsideRange("登録位置で動かせる角度を確認できないため停止しました。")
        if reply.get("status") != "ok" or reply.get("neck_sent") is not True:
            raise DanceError("首の指令を受け付けなかったため停止しました。")

    def _narrow(self, rejected):
        # The firmware does not name the failing axis. Keep any outward excursion
        # within the last accepted position on that side. Never probe the end stop.
        prior = self.target or self.origin
        revised = []
        for (lo, hi), home, last, new in zip(self.bounds, self.origin, prior, rejected):
            # The beginning of this dance, not zero, is the known reference.
            if new > max(last, home):
                hi = min(hi, max(last, home))
            elif new < min(last, home):
                lo = max(lo, min(last, home))
            revised.append((lo, hi))
        if tuple(revised) == self.bounds:
            return False
        self.bounds = tuple(revised)
        return True

    def _next_pose(self, level):
        # At a narrow boundary two adjacent samples can round to the same pose.
        # Skip duplicates without sending a burst of commands.
        for offset in range(len(level.path)):
            step = self.step + offset
            target = dance_target(self.origin, step, level, self.target, self.bounds)
            if target != self.target:
                return step, target
        raise DanceError("ダンスに必要な可動範囲がありません。首の水平位置を確認してください。")

    def _trim_late_edges(self):
        revised = []
        for (lo, hi), home, t, before, limit in zip(self.bounds, self.origin, self.target,
                                                   self.recheck, NECK_LIMITS):
            if abs(t) >= limit - 7 and abs(t - before) > TRACK_TOLERANCE:
                if t > home and before < t:
                    hi = min(hi, max(home, t - 2))
                elif t < home and before > t:
                    lo = max(lo, min(home, t + 2))
            revised.append((lo, hi))
        self.bounds = tuple(revised)

    def _tracking(self, measured):
        errors = tuple(abs(t-m) for t, m in zip(self.target, measured))
        self._record("check", target=self.target, measured=measured,
                     error=[round(e, 3) for e in errors])
        if max(errors) <= TRACK_TOLERANCE:
            if self.recheck is not None:
                self.late_turn = True
                # After a late arrival near an end, turn back earlier on subsequent
                # passes. Never extend a limit or change the registered zero.
                self._trim_late_edges()
            self.recheck = None
            self.extra_check = False
            return True
        if self.recheck is not None:
            # Only give a moving servo one more read. No further neck command
            # until both axes meet the original tracking tolerance.
            closing = all(err <= TRACK_TOLERANCE or
                          (err <= 8 and abs(t-before) - err >= 1 and (t-before)*(t-now) > 0)
                          for err, before, now, t in zip(errors, self.recheck, measured, self.target))
            if self.extra_check or not closing:
                axis = "左右" if errors[0] > errors[1] else "上下"
                raise TrackingFault(f"首が目標に届かないため停止しました（{axis}の差 {max(errors):.1f}°）。周囲と首を確認してください。")
            self.extra_check = True
        self.recheck = measured
        self.next_move = time.monotonic() + RECHECK
        self.next_color = float("inf")
        return False

    def _light(self, exchange, pattern):
        self.color = pattern
        reply = exchange("STACKLED:" + pattern, "stack_led")
        if reply.get("status") != "ok" or reply.get("stack_led") != pattern:
            raise DanceError("LEDの指令を受け付けなかったため停止しました。")
        return reply

    def _finish(self, exchange, notify, message="", *, return_neck=True, release=True):
        problems = []
        # A timer or Esc can also expire during a position recheck. Avoid a
        # return move then, and never re-energize a possible obstruction.
        if self.recheck is not None:
            return_neck = False
            if not message:
                message = "首の到達確認中にダンスを停止しました。"
        if self.color is not None:
            try:
                self._light(exchange, self.previous_led)
            except (DanceError, OSError, RuntimeError):
                problems.append("LED")
        if not return_neck and self.target is not None and release:
            try:
                reply = exchange("HOME:release", "home_released")
                if reply.get("status") != "ok" or reply.get("home_released") is not True:
                    raise DanceError
                message += " 首の保持を解除しました。"
            except (DanceError, OSError, RuntimeError):
                message += " 首の保持解除は未確認です。"
        if return_neck and self.target is not None:
            try:
                self._move(exchange, self.origin)
            except (DanceError, OSError, RuntimeError):
                problems.append("首")
        if problems:
            message += "・".join(problems) + "を元に戻せませんでした。本体を確認してください。"
        if return_neck and "首" not in problems and self.target is not None and self.origin[1] != round(self.initial_pose[1]):
            message = (message or "ダンスを停止しました。") + f" 上下は範囲内の {self.origin[1]}° に設定しました。"
        message = message or "ダンスを停止しました。"
        self._record("stop", reason=message)
        self.done = True
        notify({"done": True, "message": message})

    def poll(self, exchange, notify):
        """Return seconds to the next deadline, without sleeping or stacking missed steps."""
        try:
            return self._poll(exchange, notify)
        except DanceError as exc:
            self._finish(exchange, notify, str(exc), return_neck=False, release=isinstance(exc, TrackingFault))
        except (OSError, RuntimeError):
            # A broken link must not result in more neck commands.
            self._finish(exchange, notify, "USB通信が途切れたため停止しました。", return_neck=False, release=False)
            raise

    def _poll(self, exchange, notify):
        now = time.monotonic()
        if self.cancel.is_set():
            return self._finish(exchange, notify)
        if now - self.heartbeat > 2:
            return self._finish(exchange, notify, "アプリの応答が2秒以上途切れたため停止しました。")
        if self.started is None:
            self._begin(exchange)
            now = time.monotonic()
        if self.seconds and now - self.started >= self.seconds:
            return self._finish(exchange, notify, "時間になったのでダンスを終了しました。")
        if self.cancel.is_set():
            return self._finish(exchange, notify)
        moving = now >= self.next_move
        if moving:
            measured = self.initial_pose
            if self.target is not None:
                measured = position(exchange("NECK:read", "neck_position"))
                if not self._tracking(measured):
                    return RECHECK
            if self.cancel.is_set():
                return self._finish(exchange, notify)
            if time.monotonic() - self.heartbeat > 2:
                return self._finish(exchange, notify, "アプリの応答が2秒以上途切れたため停止しました。")
            index = self.level
            level = LEVELS[index]
            step, target = self._next_pose(level)
            try:
                self._move(exchange, target)
            except OutsideRange:
                if not self._narrow(target):
                    raise
                if self.cancel.is_set() or time.monotonic() - self.heartbeat > 2:
                    return self._finish(exchange, notify)
                step, target = self._next_pose(level)
                self._move(exchange, target)  # One fallback, only for this explicit rejection.
            self.target = target
            self.step = step + 1
            now = time.monotonic()
            # The servo uses a 500 ms goal time. After a delayed arrival give
            # large reversals two more LED frames to settle before the first read.
            settle = self.late_turn and level.interval <= .55 and abs(target[0]-measured[0]) >= 24
            self.next_move = now + level.interval + (.065 if settle else 0)
            self.next_color = float("inf") if self.continuous else now + level.light_interval
        elif now >= self.next_color:
            index = self.level
            level = LEVELS[index]
            self.next_color = float("inf")
            if self.next_move - now < .20:
                return self.next_move - now
        else:
            return min(self.next_color, self.next_move) - now

        if self.cancel.is_set():
            return self._finish(exchange, notify)
        if self.continuous:
            # One heartbeat per move. Rendering and interpolation run on the device.
            pattern = f"dance{level.rgb_profile}"
        else:
            colors = level.colors
            if colors[self.color_index % len(colors)] == self.color:
                self.color_index += 1
            pattern = colors[self.color_index % len(colors)]
            self.color_index += 1
        reply = self._light(exchange, pattern)
        window = dance_window(self.origin, level, self.bounds)
        notify({"color": self.color, "yaw": self.target[0], "pitch": self.target[1],
                "phase": reply.get("phase"), "level": index, "started": self.started,
                "adjusted": self.late_turn or any(lo != round(start)-span or hi != round(start)+span
                               for (lo, hi), start, span in zip(window, self.initial_pose, (level.yaw, level.pitch))),
                "window": window,
                "measured": measured if moving else None})
        return max(0., min(self.next_color, self.next_move) - time.monotonic())

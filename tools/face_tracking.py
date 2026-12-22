"""Face location in local camera frames and bounded visual steering."""

from dataclasses import dataclass
from math import dist, hypot
from pathlib import Path
import struct
import subprocess


EXE = Path(__file__).resolve().parents[1] / "StackChanWorker.exe"
MODEL = Path(__file__).resolve().parent / "models" / "haarcascade_frontalface_default.xml"
NECK_LIMITS = (100, 30)
NECK_HOME = (0, 15)  # Yaw, pitch relative to the registered horizontal pose.
DEAD_ZONE = .08  # ±4% of the full image width and height around its center.
STEERING_GAIN = (15, 12)
FOLLOW_TURN_LIMITS = (4, 7, 10, 14, 18)
MAX_FOLLOW_SPEED = len(FOLLOW_TURN_LIMITS)
DEFAULT_FOLLOW_SPEED = MAX_FOLLOW_SPEED
MIN_FACE_SENSITIVITY = 1
DEFAULT_FACE_SENSITIVITY = 3
MAX_FACE_SENSITIVITY = 5


@dataclass(frozen=True)
class FaceFrame:
    png: bytes
    width: int
    height: int
    boxes: tuple[tuple[int, int, int, int], ...]

    def target_offset(self):
        if not self.boxes:
            return None
        x, y, w, h = self.boxes[0]
        return (2 * x + w) / self.width - 1, 1 - (2 * y + h) / self.height


class FaceDetector:
    def __init__(self):
        self.worker = subprocess.Popen([str(EXE), "--face-worker-live", str(MODEL)], stdin=subprocess.PIPE,
                                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                       creationflags=subprocess.CREATE_NO_WINDOW)
        if self.worker.stdout.readline().strip() != b"ready":
            self.close()
            raise RuntimeError("顔検出を起動できません。アプリのファイル一式を確認してください。")

    def detect(self, jpeg, width, height, bounds, sensitivity=DEFAULT_FACE_SENSITIVITY):
        if type(width) is not int or type(height) is not int or not (1 <= width <= 640 and 1 <= height <= 480):
            raise ValueError("Invalid camera dimensions.")
        if type(sensitivity) is not int or not MIN_FACE_SENSITIVITY <= sensitivity <= MAX_FACE_SENSITIVITY:
            raise ValueError("Invalid face sensitivity.")
        preview_width, preview_height = bounds
        header = struct.pack("<IIIIII", len(jpeg), width, height, preview_width, preview_height, sensitivity)
        self.worker.stdin.write(header + jpeg)
        self.worker.stdin.flush()
        length, count, *coordinates = map(int, self.worker.stdout.readline(4096).split())
        if not (8 <= length <= 4 * 1024 * 1024 and 0 <= count <= 64 and len(coordinates) == count * 4):
            raise ValueError("Invalid face preview response.")
        boxes = []
        for index in range(0, len(coordinates), 4):
            x, y, w, h = coordinates[index:index + 4]
            if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > width or y + h > height:
                raise ValueError("Face bounding box is outside the image.")
            boxes.append((x, y, w, h))
        png = self.worker.stdout.read(length)
        if len(png) != length or not png.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("Incomplete face preview image.")
        return FaceFrame(png, width, height, tuple(boxes))

    def close(self):
        if self.worker.poll() is None:
            self.worker.terminate()
        self.worker.wait(timeout=2)
        self.worker.stdin.close()
        self.worker.stdout.close()


def follow_target(pose, offset, previous_move=None, *, speed=DEFAULT_FOLLOW_SPEED):
    """Aim both axes at the same point, shortening the move without changing its direction."""
    if type(speed) is not int or not 1 <= speed <= MAX_FOLLOW_SPEED:
        raise ValueError("Invalid face-follow speed.")
    turn_limit = FOLLOW_TURN_LIMITS[speed - 1]
    current = tuple(map(round, pose))
    if any(abs(angle) > limit for angle, limit in zip(current, NECK_LIMITS)):
        return None
    if all(abs(error) <= DEAD_ZONE for error in offset):
        return current

    correction = tuple(error * gain for error, gain in zip(offset, STEERING_GAIN))
    scale = 1.0
    if previous_move is not None:
        previous_pose, previous_target = previous_move
        if dist(pose, previous_pose) < .5:
            # Advance along the same direction when the last command barely moved the head.
            length = hypot(*correction)
            along = sum((target - angle) * component
                        for target, angle, component in zip(previous_target, pose, correction)) / length
            if along > 0:
                scale = max(1.0, (along + 1) / length)

    # Aim at the closest allowed point if one axis reaches its limit.
    delta = tuple(max(-limit, min(limit, angle + component * scale)) - angle
                  for angle, component, limit in zip(pose, correction, NECK_LIMITS))
    travel = hypot(*delta)
    scale = turn_limit / travel if travel > turn_limit else 1.0
    return tuple(round(angle + component * scale) for angle, component in zip(pose, delta))

"""Orthographic view of StackChan's yaw and pitch relative to its base."""

from math import cos, radians, sin, tau
import tkinter as tk

import dashboard as ui


VIEW_YAW = radians(22)
VIEW_PITCH = radians(23)
JOINT_HEIGHT = 1.24


def head_transform(yaw, pitch):
    # The camera's right appears on the viewer's left when looking at the front of the robot.
    yaw, pitch = radians(-yaw), radians(pitch)
    sy, cy = sin(yaw), cos(yaw)
    sp, cp = sin(pitch), cos(pitch)

    def transform(x, y, z):
        # Pitch around the head's horizontal hinge, then yaw around the vertical base axis.
        local_depth = z * cp - y * sp
        return x * cy + local_depth * sy, JOINT_HEIGHT + y * cp + z * sp, local_depth * cy - x * sy

    return transform


class NeckPreview(tk.Canvas):
    def __init__(self, parent):
        super().__init__(parent, width=300, height=212, background="#f4f1e5", highlightthickness=0)
        self.pose = None
        self.bind("<Configure>", lambda _event: self.draw())

    def show_pose(self, pose):
        if self.pose != pose:
            self.pose = pose
            self.draw()

    def draw(self):
        self.delete("all")
        width, height = self.winfo_width(), self.winfo_height()
        scale = min(width / 5.4, height / 3.25)
        cx, cy = width * .54, height * .78
        sy, cyaw = sin(VIEW_YAW), cos(VIEW_YAW)
        sp, cp = sin(VIEW_PITCH), cos(VIEW_PITCH)

        def project(point):
            x, y, z = point
            depth = x * sy + z * cyaw
            return cx + scale * (x * cyaw - z * sy), cy - scale * (y * cp - depth * sp), depth * cp + y * sp

        def line(start, end, **kwargs):
            self.create_line(*project(start)[:2], *project(end)[:2], **kwargs)

        def polygon(vertices, color, outline=""):
            points = [coord for vertex in vertices for coord in project(vertex)[:2]]
            self.create_polygon(*points, fill=color, outline=outline)

        def box(low, high, colors, transform):
            x, y, z = low
            xx, yy, zz = high
            vertices = [transform(*point) for point in (
                (x, y, z), (xx, y, z), (xx, yy, z), (x, yy, z),
                (x, y, zz), (xx, y, zz), (xx, yy, zz), (x, yy, zz))]
            faces = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 4, 7, 3),
                     (1, 2, 6, 5), (3, 7, 6, 2), (0, 1, 5, 4))
            visible = []
            for indexes, color in zip(faces, colors):
                face = [vertices[index] for index in indexes]
                points = [project(point) for point in face]
                a, b, c = points[:3]
                if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) < 0:
                    visible.append((sum(point[2] for point in points), face, color))
            for _, face, color in sorted(visible, key=lambda section: section[0]):
                polygon(face, color, "#4c483b")

        for index in range(-3, 4):
            point = index * .55
            line((point, 0, -1.65), (point, 0, 1.65), fill="#ddd7c5")
            line((-1.65, 0, point), (1.65, 0, point), fill="#ddd7c5")
        origin = (-1.34, 0, 1.65)
        for label, end, color in (("X", (-2.17, 0, 1.65), "#a1473f"),
                                  ("Y", (-1.34, .8, 1.65), "#376c5e"),
                                  ("Z", (-1.34, 0, 2.43), "#4e5997")):
            line(origin, end, arrow="last", fill=color, width=2)
            x, y, _ = project(end)
            self.create_text(x, y - 9, text=label, fill=color, font=("Segoe UI", 9, "bold"))

        def base(x, y, z):
            return x, y, z

        box((-1.03, .02, -.66), (1.03, .24, .66),
            ("#bd964f", "#ddba62", "#b48b48", "#c39a50", "#f2d384", "#a67c42"), base)
        box((-.29, .24, -.25), (.29, JOINT_HEIGHT, .25),
            ("#8c7754", "#b49965", "#8c7754", "#a68b5e", "#c3aa76", "#7b6746"), base)
        head = head_transform(*(self.pose or (0, 0)))
        box((-1.03, -.26, -.49), (1.03, 1.02, .40),
            ("#4a4c42", "#292c24", "#464a3e", "#484b41", "#626457", "#393c34"), head)
        # The screen is painted in the head's front plane only when that plane faces the viewer.
        if project(head(0, 0, .40))[2] > project(head(0, 0, 0))[2]:
            polygon([head(x, y, .405) for x, y in ((-.87, -.12), (.87, -.12), (.87, .86), (-.87, .86))],
                    ui.MINT if self.pose is not None else "#d9d8cb")
            for x, y, rx, ry in ((-.36, .46, .114, .135), (.36, .46, .114, .135), (0, .18, .085, .033)):
                polygon([head(x + rx * cos(tau * i / 20), y + ry * sin(tau * i / 20), .410)
                         for i in range(20)], ui.INK)

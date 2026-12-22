"""M5Stack-Avatar 0.10 based PC previews and original 320x240 face sprites.

Adapted from Face.cpp, Eye.cpp, Mouth.cpp, faces/FaceTemplates.hpp and
Mouths.cpp in https://github.com/stack-chan/m5stack-avatar (MIT, Shinya
Ishikawa, see M5Stack-Avatar-LICENSE.txt). Left/right are the robot's.
"""
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from math import cos, pi, sin
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "avatar_lib"))
from PIL import Image, ImageDraw
import basic_faces as mono

# Background, foreground, blush, accent. The battery occupies x=254..312, y=4..32.
COLORS = {
    "ミント": ("#c0f1de", "#143d40", "#ff9598", "#008d80"),
    "さくら": ("#ffd9e2", "#592d46", "#ff8ca1", "#cf3261"),
    "レモン": ("#ffe495", "#472d28", "#ff9a73", "#db522e"),
    "ソーダ": ("#c5eaff", "#122e51", "#ff9da7", "#1c79ce"),
    "すみれ": ("#e2d9ff", "#3d275a", "#ff93b2", "#7954c6"),
    "夜空": ("#151a36", "#fff9de", "#ee7999", "#ffcf59"),
    "黒板": ("#061515", "#76ffcb", "#f18baf", "#fff497"),
}
# key, label, eyes, mouth, decoration, palette, starting mouth opening
GROUPS = {
    "きもち": [
        ("smile", "にっこり", "arch", "u", "cheek", "ミント", 26),
        ("love", "ときめき", "heart", "omega", "hearts", "さくら", 10),
        ("wink", "ウインク", "gloss", "u", "spark", "レモン", 35),
        ("shy", "てれちゃう", "glance", "omega", "blush", "さくら", 0),
        ("laugh", "大笑い", "squeeze", "u", "joy", "ソーダ", 95),
        ("proud", "どやっ", "smug", "smirk", "spark", "すみれ", 0),
    ],
    "反応": [
        ("wow", "びっくり", "ring", "o", "shock", "レモン", 80),
        ("tear", "うるうる", "watery", "worry", "cry", "ソーダ", 8),
        ("mad", "ぷんすか", "mad", "worry", "anger", "さくら", 28),
        ("dizzy", "ぐるぐる", "spiral", "wave", "sweat", "すみれ", 8),
        ("panic", "あせあせ", "dot", "wave", "panic", "ミント", 35),
        ("hmm", "はてな", "uneven", "flat", "question", "ソーダ", 0),
    ],
    "どうぶつ": [
        ("cat", "ねこ", "cat", "omega", "cat", "レモン", 0),
        ("dog", "いぬ", "puppy", "dog", "dog", "ミント", 65),
        ("bunny", "うさぎ", "gloss", "omega", "bunny", "さくら", 10),
        ("bear", "くま", "dot", "bear", "bear", "レモン", 5),
        ("chick", "ひよこ", "dot", "beak", "chick", "レモン", 30),
        ("fox", "きつね", "smug", "omega", "fox", "さくら", 8),
    ],
    "あそび": [
        ("star", "キラキラ", "star", "u", "spark", "夜空", 60),
        ("cool", "クール", "shades", "smirk", "glint", "ミント", 0),
        ("dream", "すやすや", "rest", "o", "sleep", "すみれ", 12),
        ("code", "ロボット", "digital", "equalizer", "panel", "黒板", 32),
        ("oops", "電池切れ", "cross", "wave", "battery", "ソーダ", 5),
        ("ribbon", "おめかし", "lashes", "u", "bow", "さくら", 18),
    ],
    "基本": [(key, name, "", "", "", "", 0) for key, name in (
        ("neutral", "ふつう"), ("happy", "うれしい"), ("sad", "かなしい"),
        ("doubt", "考え中"), ("sleepy", "ねむい"), ("angry", "おこる"))],
}
BASIC_PAGES = {"定番": GROUPS.pop("基本")}
for name, rows in mono.PAGES.items():
    BASIC_PAGES[name] = [(key, label, "", "", "", "", mouth) for key, label, _, _, _, mouth in rows]
GROUPS = {"基本": [r for page in BASIC_PAGES.values() for r in page], **GROUPS}
PRESETS = {row[0]: row for group in GROUPS.values() for row in group}
NATIVE = {r[0] for r in GROUPS["基本"]}
# Four unique frames, held for unequal durations. No USB traffic during playback.
SEQUENCE = (0, 0, 1, 1, 0, 0, 2, 2, 0, 0, 0, 3, 0, 0, 1, 0)
INTERVAL = 155


@dataclass(frozen=True)
class Style:
    key: str
    color: str
    left: int = 100
    right: int = 100
    mouth: int = 0
    animate: bool = True

    def __post_init__(self):
        if self.key not in PRESETS or type(self.animate) is not bool:
            raise ValueError("Unknown face")
        if self.native:
            if self.color != "" or self.animate:
                raise ValueError("Basic faces use firmware colors and motion")
        elif self.color not in COLORS:
            raise ValueError("Unknown palette")
        if any(type(v) is not int or not 0 <= v <= 100 for v in self.ratios):
            raise ValueError("Bad ratio")

    @property
    def name(self):
        return PRESETS[self.key][1]

    @property
    def native(self):
        return self.key in NATIVE

    @property
    def ratios(self):
        return self.left, self.right, self.mouth

    @classmethod
    def preset(cls, key):
        row = PRESETS[key]
        left = mono.EXTRA[key][4] if key in mono.EXTRA else (0 if key == "wink" else 100)
        return cls(key, row[5], left=left,
                   mouth=row[6], animate=key not in NATIVE)


def basic(style, d):
    # The firmware's Eye::draw treats every positive opening as open.
    for x, y, side, ratio in ((90, 93, -1, style.right), (230, 96, 1, style.left)):
        box = (x-8, y-8, x+8, y+8)
        if not ratio:
            d.rectangle((x-8, y-2, x+8, y+2), "white")
        elif style.key == "happy":
            d.arc(box, 180, 360, "white", 3)
        elif style.key == "sleepy":
            d.chord(box, 0, 180, "white")
        else:
            d.ellipse(box, "white")
            if style.key in ("angry", "sad"):
                edge = side if style.key == "sad" else -side
                d.polygon([(x-8, y-8), (x+8, y-8), (x+8*edge, y)], "black")
    # Stock Effect::draw also distinguishes neutral and doubt.
    if style.key == "doubt":
        d.polygon([(290,95),(283,110),(297,110)], "white")
        d.ellipse((283,103,297,117), "white")
    elif style.key == "happy":
        d.ellipse((268,44,280,56), "white")
        d.ellipse((280,44,292,56), "white")
        d.polygon([(268,50),(292,50),(280,64)], "white")
    elif style.key == "sad":
        for x,h in ((255,15),(270,22),(285,30)):
            d.rectangle((x,0,x+2,h),"white")
    elif style.key == "sleepy":
        for x,y,r in ((290,40,10),(270,52,6)):
            d.ellipse((x-r,y-r,x+r,y+r),outline="white",width=2)
    elif style.key == "angry":
        for dx in (-1,1):
            for dy in (-1,1):
                d.line([(280+dx*3,50+dy*12),(280+dx*3,50+dy*3),
                        (280+dx*12,50+dy*3)],"white",3)
    w, h = 90 - .40*style.mouth, 4 + .56*style.mouth
    d.rectangle((163-w/2, 148-h/2, 163+w/2, 148+h/2), "white")


@lru_cache(maxsize=60)
def render(style, phase=0):
    """Render in logical LCD coordinates. Draw at 3x for smooth small details."""
    if style.native:
        im = Image.new("RGB", (320, 240), "black")
        if style.key in mono.EXTRA:
            mono.preview(style, im, blink=phase == 3, gaze=(0, 2, -2, 0)[phase],
                         breath=(0, -2, 2, 0)[phase])
        else:
            basic(style, ImageDraw.Draw(im))
        return im
    _, _, eyes, mouth, deco, _, _ = PRESETS[style.key]
    bg, ink, pink, accent = COLORS[style.color]
    light, blue = "#ffffff", "#329ceb"
    if style.color in ("夜空", "黒板"):
        light = bg
        blue = "#83dbff"
    im = Image.new("RGB", (960, 720), bg)
    d = ImageDraw.Draw(im)
    beat = (0, 1, -1, 0)[phase]
    dy = -4*beat
    dx = 4*beat if deco in ("panic", "sweat", "question", "cat", "blush") else 0

    def pt(x, y):
        return round((x+dx)*3), round((y+dy)*3)

    def box(x, y, w, h):
        return pt(x-w, y-h) + pt(x+w, y+h)

    def oval(x, y, w, h, fill=ink):
        d.ellipse(box(x, y, w, h), fill)

    def rect(x, y, w, h, r, fill=ink):
        d.rounded_rectangle(box(x, y, w, h), radius=r*3, fill=fill)

    def poly(points, fill=ink):
        d.polygon([pt(*p) for p in points], fill)

    def line(points, width=6, fill=ink):
        d.line([pt(*p) for p in points], fill, round(width*3), joint="curve")
        for x, y in (points[0], points[-1]):
            oval(x, y, width/2, width/2, fill)

    def curve(x, y, w, h, width=6, fill=ink):
        line([(x-w*cos(t*pi/24), y+h*sin(t*pi/24)) for t in range(25)], width, fill)

    def star(x, y, r, color, n=4, squash=1):
        angles = [i*pi/n - pi/2 for i in range(2*n)]
        poly([(x+r*cos(a)*(1 if i%2 == 0 else .40), y+r*squash*sin(a)*(1 if i%2 == 0 else .40))
              for i, a in enumerate(angles)], color)

    def heart(x, y, r, color, squash=1):
        a = [i*pi/36 for i in range(72)]
        poly([(x+r*sin(t)**3, y-squash*r*(13*cos(t)-5*cos(2*t)-2*cos(3*t)-cos(4*t))/16) for t in a], color)

    def drop(x, y, size):
        poly([(x, y-size*1.75), (x-size*.93, y), (x+size*.93, y)], blue)
        oval(x, y, size, size, blue)
        oval(x-2, y-1, size*.22, size*.33, "#edfcff")

    # Face accessories and cheeks sit behind the eyes.
    for side in (-1, 1):
        x = 160 + side*74
        if deco in ("cat", "fox"):
            poly([(x-40, 68), (x+side*26, 16), (x+40, 68)])
            poly([(x-22, 68), (x+side*23, 35), (x+25, 68)], pink)
            for k in (-1, 0, 1):
                line([(x+side*22, 152+k*8), (x+side*57, 152+k*14)], 4)
        if deco == "bunny":
            rect(x, 26, 25, 43, 22)
            rect(x, 26, 13, 32, 13, pink)
        if deco == "bear":
            oval(x+side*16, 44, 30, 28)
            oval(x+side*16, 44, 16, 15, pink)
        if deco == "dog":
            rect(x+side*49, 74, 22, 48, 21, accent)
            line([(x-12, 68), (x+12, 68)], 6)
        if deco in ("cheek", "blush", "hearts", "joy", "bunny", "dog", "chick", "spark", "bow", "bear"):
            oval(160+side*109, 148, 20, 10, pink)
        if deco == "blush":
            for k in range(3):
                line([(x+side*28+k*9, 139), (x+side*20+k*9, 156)], 3, accent)
        if deco == "panel":
            for j in range(3):
                rect(x+side*(36+8*j), 155, 2, 6, 1, accent)
        if deco == "joy":
            for j in (0, 1):
                line([(x+side*(36+6*j), 71+17*j), (x+side*(50+6*j), 56+28*j)], 5, accent)
        if deco == "hearts":
            heart(x+side*35, 54-5*beat*side, 11+side*beat*2, accent)
        if deco == "spark":
            star(x+side*42, 64-6*side, 14+beat*side*5, accent)
            star(x+side*56, 83-6*side, 6, accent)
    if deco == "bow":
        for side in (-1, 1):
            poly([(102, 43), (102+side*36, 21), (102+side*36, 65)], accent)
        oval(102, 43, 11, 11, ink)
        oval(102, 43, 7, 7, pink)
    if deco == "chick":
        for delta in (-14, 0, 14):
            line([(160+delta*.6, 59), (160+delta*1.4, 39-8*(delta==0))], 8)
    if deco in ("sweat", "panic"):
        drop(273, 73+beat*9, 11)
        if deco == "panic":
            drop(46, 92-beat*9, 8)
            line([(67, 73), (99, 61)], 6)
            line([(221, 61), (253, 73)], 6)
    if deco == "shock":
        for i in (-1, 0, 1):
            line([(160+18*i, 65), (160+32*i, 32+12*abs(i)-4*beat)], 7, accent)
    if deco == "question":
        d.arc(box(167, 47, 15, 14), 180, 440, accent, 20)
        line([(170, 60), (168, 67)], 7, accent)
        oval(168, 78, 4, 4, accent)
    if deco == "sleep":
        for x, y, r in [(206, 66, 7), (235, 42-beat*5, 10)]:
            line([(x-r, y-r), (x+r, y-r), (x-r, y+r), (x+r, y+r)], 4, accent)
    if deco == "battery":
        rect(160, 49, 30, 14, 5)
        rect(160, 49, 26, 10, 2, bg)
        rect(193, 49, 3, 6, 2)
        rect(141, 49, 4, 7, 1, "#ff4d4d" if phase != 1 else bg)
    if deco == "anger":
        for a in (-1, 1):
            for b in (-1, 1):
                line([(249+a*4, 54+b*15), (249+a*6, 54+b*6), (249+a*15, 54+b*4)], 4, accent)

    # M5Stack-Avatar's left eye is on the viewer's right.
    for side, ratio in ((-1, style.right), (1, style.left)):
        x, y = 160+side*71, 109
        blink = phase == 3 and eyes not in ("rest", "digital", "cross", "shades", "spiral")
        v = 0 if blink else ratio/100
        if v < .03:
            if style.key == "wink" and side == 1:
                line([(x+21, y-10), (x-18, y+1), (x+21, y+10)], 8)
            else:
                line([(x-19, y+3), (x+19, y+3)], 7)
            continue
        if eyes == "arch":
            curve(x, y+6, 23, -20*v, 10)
        elif eyes == "squeeze":
            line([(x+side*20, y-17*v), (x-side*16, y), (x+side*20, y+17*v)], 10)
        elif eyes == "rest":
            curve(x, y, 24, 10*v, 7)
        elif eyes == "heart":
            heart(x, y, 33+beat*4, accent, v)
        elif eyes == "star":
            star(x, y, 37+beat*4, accent, 5, v)
            star(x-4, y-5*v, 11, ink, 4, v)
        elif eyes == "cross":
            for k in (-1, 1):
                line([(x-18, y+18*k*v), (x+18, y-18*k*v)], 9)
        elif eyes == "spiral":
            line([(x+t*1.72*cos(t+beat*.9), y+v*t*1.72*sin(t+beat*.9)) for t in (k*.12 for k in range(135))], 6)
        elif eyes == "ring":
            oval(x, y, 30, 32*v)
            oval(x, y, 23, 25*v, light)
            oval(x, y, 9, 11*v)
        elif eyes == "digital":
            rect(x, y, 15, 29*v, min(5, 29*v))
            for z in range(-2, 3):
                rect(x, y+z*11*v, 15, 1, 0, bg)
        elif eyes == "shades":
            rect(x, y, 58, 33*v, 16*v)
            for k in (0, 12):
                line([(x-34+k+beat*6, y+14*v), (x-12+k+beat*6, y-14*v)], 4, bg)
            line([(146, y-9*v), (174, y-9*v)], 9)
        elif eyes in ("smug", "mad"):
            oval(x, y, 23, 22*v)
            poly([(x-25, y-24*v), (x+25, y-24*v), (x+25, y-2*v-side*9*v), (x-25, y-2*v+side*9*v)], bg)
            if eyes == "mad":
                line([(x-23, y-26+side*11), (x+23, y-26-side*11)], 8)
            else:
                line([(x-23, y-22-6*side), (x+23, y-22-6*side)], 5)
        elif eyes in ("dot", "uneven", "glance"):
            r = 11 if eyes == "dot" else (19 if eyes == "uneven" and side > 0 else 13)
            u = x+12+beat*3 if eyes == "glance" else x
            oval(u, y, r, r*v*1.24)
            if eyes == "uneven":
                line([(x-15, y-37-side*8), (x+15, y-42-side*8)], 6)
        else:
            r = {"gloss":23, "cat":21, "watery":32, "puppy":24, "lashes":28}[eyes]
            oval(x, y, r, (r+6)*v)
            oval(x-7, y-10*v, .33*r, .35*r*v, light)
            oval(x+9, y+7*v, .14*r, .14*r*v, light)
            if eyes == "lashes":
                for j in (0, 1):
                    line([(x+side*(18+6*j), y-(21-7*j)*v), (x+side*(25+10*j), y-(33-13*j)*v)], 5)
            if eyes == "watery":
                curve(x, y-38, 18, 8, 5)
                oval(x, y+24*v, 23, 8*v, blue)
                drop(x+side*15, 156+9*beat, 9)

    # Omega, U and dog muzzles follow the upstream two-arc and ellipse constructions.
    q = style.mouth/100
    y = 164
    if mouth == "u":
        curve(160, y-5, 29, 17+q*14, 7)
        if q > .02:
            poly([(160-29*cos(t*pi/24), y-5+(17+q*14)*sin(t*pi/24)) for t in range(25)]+
                 [(160-29*cos(t*pi/24), y-5+17*(1-q)*sin(t*pi/24)) for t in reversed(range(25))])
            if q > .44:
                oval(160, y+6+q*9, 14, 8*q, pink)
    elif mouth in ("omega", "dog", "bear"):
        if mouth == "bear":
            oval(160, y, 48, 37, "#fff2d7" if style.color not in ("夜空", "黒板") else bg)
        if q:
            rect(160, y+9+13*q, 13, 5+14*q, 10)
            rect(160, y+10+13*q, 9, 3+12*q, 8, pink)
        if mouth != "omega" or deco in ("cat", "fox", "bunny"):
            oval(160, y-14, 12, 8)
            line([(160, y-11), (160, y)], 5)
        for side in (-1, 1):
            curve(160+side*16, y, 16, 12, 6)
    elif mouth == "beak":
        poly([(122, y), (160, y-16), (198, y), (160, y+13+21*q)], "#e77829")
        curve(160, y, 32, 5*q, 4)
    elif mouth == "o":
        oval(160, y, 11+q*10, 4+q*25)
    elif mouth == "smirk":
        line([(130, y), (148, y+5), (172, y+4), (189, y-7)], 7)
        if q:
            oval(157, y+6, 19, q*18)
    elif mouth == "equalizer":
        for j in range(-4, 5):
            rect(160+12*j, y, 4, 4+(7+6*sin(j+beat*2))*(.5+q), 2, accent)
    elif mouth == "wave":
        line([(128+2*j, y+6*sin(j*pi/8)) for j in range(33)], 6+q*11)
    elif mouth == "worry":
        curve(160, y+9, 26, -13, 6+q*13)
    else:
        rect(160, y, 24-10*q, 3+q*18, 3)
    return im.resize((320, 240), Image.Resampling.LANCZOS)


def encode_frames(style):
    frames = []
    for phase in range(4 if style.animate else 1):
        out = BytesIO()
        render(style, phase).save(out, "JPEG", quality=92, subsampling=0, progressive=False)
        frames.append(out.getvalue())
    return frames

"""Monochrome eye and mouth parts for M5Stack-Avatar and the desktop preview.

Coordinates use the stock 320x240 LCD positions. The firmware generator
encodes horizontal strokes of each part, never entire face images.
"""
from functools import lru_cache
from math import cos, pi, sin
from PIL import Image, ImageDraw

# key, Japanese name, eye, mouth, default left eye, default mouth opening
PAGES = {
    "ごきげん": [
        ("grin", "にこっ", "dot", "smile", 100, 0),
        ("oneeye", "片目パチッ", "wink", "smirk", 0, 0),
        ("blush", "ぽっ", "blush", "omega", 100, 0),
        ("jolly", "にぱっ", "chevron", "laugh", 100, 38),
        ("gleam", "わくわく", "star", "smile", 100, 14),
        ("content", "ご満悦", "arch", "omega", 100, 0),
    ],
    "リアクション": [
        ("startled", "きょとん", "ring", "round", 100, 30),
        ("sideeye", "じと目", "half", "short", 100, 0),
        ("weep", "しょんぼり", "tear", "frown", 100, 0),
        ("fluster", "あわわ", "sweat", "wave", 100, 12),
        ("sulk", "むすっ", "stern", "pout", 100, 0),
        ("puzzled", "困った", "brow", "tilt", 100, 0),
    ],
    "いろいろ": [
        ("doze", "すやぁ", "rest", "round", 100, 6),
        ("blank", "ぼんやり", "slit", "long", 100, 0),
        ("mischief", "にやり", "raised", "smirk", 100, 0),
        ("stare", "じーっ", "pupil", "short", 100, 0),
        ("flutter", "きゅん", "heart", "smile", 100, 0),
        ("defeat", "とほほ", "cross", "wave", 100, 0),
    ],
}
EXTRA = {row[0]: row for rows in PAGES.values() for row in rows}
EYE_STEPS, MOUTH_STEPS = 20, 25


def step(value, steps):
    return (int(value)*steps+50)//100


def brush(w, h):
    im = Image.new("1", (w,h))
    d = ImageDraw.Draw(im)
    def oval(x, y, rx, ry, color=1):
        d.ellipse((round(x-rx), round(y-ry), round(x+rx), round(y+ry)), color)
    def line(points, width=4):
        pts = [(round(x), round(y)) for x, y in points]
        d.line(pts, 1, width, joint="curve")
        for x, y in [pts[0], pts[-1]]:
            oval(x, y, (width-1)//2, (width-1)//2)
    return im, d, oval, line


@lru_cache(maxsize=None)
def eye(shape, side, amount):
    im, d, oval, line = brush(80, 80)
    x, y = 40, 40
    f = amount/EYE_STEPS
    if shape in ("blush", "wink"):
        for k in (-1, 0, 1):
            cx = x+side*13+k*7
            line([(cx+2, y+17), (cx-2, y+24)], 2)
    if shape == "sweat" and side > 0:
        d.polygon([(x+23,y-23),(x+19,y-12),(x+27,y-12)],1)
        oval(x+23,y-12,4,5)
    if shape == "brow":
        line([(x-13,y-21+side*6), (x+13,y-21-side*6)], 4)
    if shape == "stern":
        line([(x-12,y-16-side*6), (x+12,y-16+side*6)], 5)
    if shape == "raised" and side == 1:
        line([(x-11,y-15),(x+10,y-24)],4)
    if shape == "tear":
        line([(x-12,y-19+side*5),(x+12,y-19-side*5)],3)
        for i in (-1,1):
            line([(x+6*i,y+8),(x+6*i,y+27)],3)
    if amount == 0:
        if shape == "wink" and side == 1:
            line([(x+10, y-6), (x-9,y), (x+10,y+6)], 4)
        else:
            line([(x-10,y),(x+10,y)])
    elif shape in ("arch","rest"):
        height = (-10 if shape=="arch" else 8)*f
        line([(x-12*cos(t*pi/16), y+height*sin(t*pi/16)) for t in range(17)],5)
    elif shape == "chevron":
        line([(x-12,y+5*f),(x,y-8*f),(x+12,y+5*f)],5)
    elif shape == "star":
        points = []
        for k in range(10):
            r = 16 if k%2==0 else 7
            a = pi*k/5-pi/2
            points.append((round(x+r*cos(a)),round(y+r*sin(a)*f)))
        d.polygon(points, 1)
    elif shape == "heart":
        angles = [i*pi/30 for i in range(60)]
        d.polygon([(round(x+15*sin(a)**3),
                    round(y-f*(13*cos(a)-5*cos(2*a)-2*cos(3*a)-cos(4*a)))) for a in angles],1)
    elif shape == "cross":
        for k in (-1,1):
            line([(x-10,y-k*10*f),(x+10,y+k*10*f)],5)
    elif shape in ("ring","pupil"):
        oval(x,y,14,15*f)
        if amount>=4:
            oval(x,y,10,11*f,0)
            if shape=="pupil":
                oval(x,y,5,6*f)
    elif shape == "half":
        oval(x,y,11,10*f)
        d.rectangle((x-12,0,x+12,y-2),0)
        line([(x-12,y-2),(x+12,y-2)],3)
    elif shape == "slit":
        line([(x-10,y),(x+10,y)],max(2,round(6*f)))
    else:
        r = 6 if shape in ("blush","sweat") else 8
        oval(x, y, r, max(1,r*f))
    return im


@lru_cache(maxsize=None)
def lip(shape, amount):
    im, d, oval, line = brush(104, 80)
    x, y = 52, 40
    q = amount/MOUTH_STEPS
    if shape in ("round","pout"):
        oval(x,y, (7 if shape=="round" else 13)+q*9,(5 if shape=="round" else 3)+q*23)
    elif shape in ("long","short"):
        w = round((44 if shape=="long" else 23)-q*7)
        h = round(2+q*24)
        d.rectangle((x-w,y-h,x+w,y+h),1)
    else:
        w = 34 if shape=="laugh" else (24 if shape=="omega" else 29)
        for i in range(-w,w+1):
            t = i/w
            a = 1-t*t
            if shape == "omega":
                z = 9*(1-(2*abs(t)-1)**2)-5
            elif shape=="smirk":
                z = 6*a-8*t-2
            elif shape=="wave":
                z = 4*sin(t*pi*2)
            elif shape=="tilt":
                z = -7*t
            elif shape=="frown":
                z = 7-14*a
            else:
                z = 15*a-7
            top = y+round(z*(1-q)-q*17*a)-2
            bottom = y+round(z*(1-q)+q*26*a)+2
            d.line((x+i,top,x+i,bottom),1)
    return im


def preview(style, target, blink=False, gaze=0, breath=0):
    _, _, eyes, mouth, _, _ = EXTRA[style.key]
    for side, x, y, value in ((-1,90,93,style.right),(1,230,96,style.left)):
        part = eye(eyes, side, 0 if blink else step(value,EYE_STEPS))
        target.paste("white",(x-40+gaze,y-40+breath,x+40+gaze,y+40+breath),part)
    part = lip(mouth, step(style.mouth,MOUTH_STEPS))
    target.paste("white",(111,108+breath,215,188+breath),part)

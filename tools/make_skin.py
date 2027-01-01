#!/usr/bin/env python3
"""Build the Swellz MPC skin from the original chassis render and live controls."""
import argparse
import json
import math
import os
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, overlay_component)
import gc_mark
import bent_board  # noqa: E402
import bent_spec  # noqa: E402

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
FONT_SERIF = os.path.join(HERE, "fonts", "DejaVuSerif-Bold.ttf")

W, HT = 1280, 628
PARAMS = ["Level", "Control", "Length", "Vol", "Tone", "Switch", "Mode", "Speed", "Sync", "Age", "Width",
          "Engage", "Motor", "Bias", "Gap", "Erase", "Scrape", "Bleed", "Var", "Bend"]
P = {n: i for i, n in enumerate(PARAMS)}
CHOICES = {
    "Switch": ["1", "2", "3", "4", "1+2", "2+3", "3+4", "1+3", "2+4", "1+2+3", "2+3+4", "All"],
    "Mode": ["Echo", "Repeat", "Swell"],
    "Sync": ["Off", "1/16", "1/8", "1/8d", "1/4", "1/4d", "1/2", "1 bar"],
    "Var": ["Stock", "Slip", "Howl"],
}
BOOLS = ["Engage", "Bend"]
HEAD_MASK = [0x1, 0x2, 0x4, 0x8, 0x3, 0x6, 0xC, 0x5, 0xA, 0x7, 0xE, 0xF]

# Native anchor coordinates from the offline studio render.
CHASSIS = os.path.join(HERE, "chassis")
with open(os.path.join(CHASSIS, "anchors.json"), encoding="utf-8") as f:
    ANCHOR = json.load(f)
FACE_PARAMS = ("Control", "Length", "Vol", "Switch")
KSTRIP = 90
MARGIN = 26                               # wood showing round the deck
GAP = 22                                  # wood between the machine and the deck


def _machine_right():
    """The machine's right-most solid pixel on the screen, read off the plate."""
    a = np.asarray(Image.open(os.path.join(CHASSIS, "machine.png")).convert("RGBA"))[..., 3]
    return int(np.where((a > 200).any(axis=0))[0].max())


PX, PY = _machine_right() + GAP, MARGIN   # the deck: right of the machine, on the desk
PW, PH = W - MARGIN - PX, HT - 2 * MARGIN
COL_CX = tuple(PX + (PW - 312) // 2 + 156 * i for i in range(3))
ROW_CY = tuple(PY + 122 + 118 * i for i in range(4))
CELL_W = 136
DKNOB = 70
NAME_DY = 22
VAL_H = 23
QGAP = 5
COLS = [
    ("SWELL", ["Control", "Length", "Vol", "Tone"]),
    ("HEADS", ["Switch", "Mode", "Speed", "Sync"]),
    ("OURS", ["Age", "Width", "Level", "Engage"]),
]
NAMES = {
    "Control": "RECORD DRIVE",
    "Length": "LENGTH",
    "Vol": "ECHO VOLUME",
    "Tone": "TONE",
    "Switch": "HEAD SELECT",
    "Mode": "MODE",
    "Speed": "MOTOR",
    "Sync": "SYNC",
    "Age": "AGE",
    "Width": "WIDTH",
    "Level": "OUTPUT",
}
INK = (231, 218, 184)
VAL_COL = (244, 226, 183)


def H(name):
    return "Parameter %d" % P[name]


def font(path, size):
    return ImageFont.truetype(path, size)


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def tracked(d, xy, text, fnt, fill, track=1.2):
    widths = [d.textlength(ch, font=fnt) for ch in text]
    x = xy[0] - (sum(widths) + track * (len(text) - 1)) / 2
    for ch, width in zip(text, widths):
        d.text((x, xy[1]), ch, font=fnt, fill=fill, anchor="lm")
        x += width + track


def bitmap(a):
    return Image.fromarray(np.uint8(np.clip(a, 0, 255)))


def blank(w, h):
    return Image.new("RGBA", (w, h))


def pointer_strip(size, frames, face=None):
    """Fixed room light, moving index. Face cap centres come from the camera projection."""
    ss = 3
    s = size * ss
    base = blank(s, s) if face else deck_knob(s)
    strip = blank(size, size * frames)
    for i in range(frames):
        a = math.radians(-140 + 280 * i / (frames - 1))
        if face:
            origin, right, top = np.array(ANCHOR[face])
            center = (origin - np.round(origin) + size / 2) * ss
            direction = ((right - origin) * math.sin(a) + (top - origin) * math.cos(a)) * ss
        else:
            center = np.array((s * 0.48, s * 0.429))
            direction = np.array((s * 0.272 * math.sin(a), -s * 0.256 * math.cos(a)))
        points = [tuple(center + direction * t) for t in (0.32, 0.97)]
        im = base.copy()
        d = ImageDraw.Draw(im)
        d.line(points, fill=(37, 28, 18), width=ss * 4)
        d.line(points, fill=(255, 239, 197), width=ss * 2)
        strip.paste(im.resize((size, size), Image.Resampling.LANCZOS), (0, i * size))
    return strip


def deck_knob(s):
    """Lit fluted phenolic, spun brass cap and the small fixed dial marks outside it."""
    yy, xx = (np.indices((s, s), dtype=float) + 0.5) / s
    shadow = np.exp(-((((xx - 0.53) / 0.335) ** 2 + ((yy - 0.60) / 0.30) ** 2) ** 2) * 1.8)
    a = np.zeros((s, s, 4))
    a[:, :, 3] = shadow * 152

    def coat(r, limit, colour):
        mask = r < limit
        a[mask, :3] = np.broadcast_to(colour, (s, s, 3))[mask]
        a[mask, 3] = 255

    x, y = (xx - 0.48) / 0.36, (yy - 0.50) / 0.34
    rad = np.hypot(x, y)
    phi = np.arctan2(y, x)
    light = np.cos(phi + 2.27)

    def tint(rgb, l):
        return np.asarray(rgb) * np.asarray(l)[..., None]

    coat(rad, 1.08, tint((109, 96, 70), 0.74 + 0.33 * light))
    coat(rad, 0.994, tint((31, 29, 25), 0.85 + 0.38 * light))
    flutes = (0.5 + 0.5 * np.cos(phi * 29)) ** 3
    coat(rad, 0.87, tint((63, 55, 44), 0.42 + 0.30 * (1 + light) + 0.39 * flutes))
    x, y = (xx - 0.48) / 0.288, (yy - 0.429) / 0.268
    rad = np.hypot(x, y)
    phi = np.arctan2(y, x)
    l = np.cos(phi + 2.20)
    coat(rad, 1.0, tint((145, 125, 85), 0.64 + 0.42 * l))
    coat(
        rad,
        0.91,
        tint((207, 183, 130), 0.76 + 0.24 * np.cos(phi * 2 + 0.5) + 0.11 * l + 0.023 * np.cos(rad * 123)),
    )
    im = bitmap(a)
    d = ImageDraw.Draw(im)
    for i in range(13):
        a0 = math.radians(-140 + 280 * i / 12)
        r1 = 0.426 if i % 3 else 0.413
        r2 = 0.46
        d.line(
            [(s * (0.48 + r * math.sin(a0)), s * (0.48 - r * math.cos(a0))) for r in (r1, r2)],
            fill=(186, 167, 123, 245),
            width=max(2, s // 105),
        )
    return im


def eye_strip():
    size = 34
    yy, xx = (np.indices((size * 3, size * 3)) + 0.5) / (size * 1.5) - 1
    rad = np.hypot(xx, yy / 0.89)
    angle = np.arctan2(yy, xx)
    strip = blank(size, size * 2)
    for frame in range(2):
        fan = (0.4 + 0.6 * np.abs(np.cos(angle + 1.57)) ** 0.55) * np.exp(-(((rad - 0.58) / 0.26) ** 2))
        glow = fan * (0.92 if frame else 0.10)
        colours = np.array((6, 22, 16)) + glow[..., None] * np.array((135, 228, 143))
        colours[rad < 0.22] = [20, 40, 31]
        colours += np.exp(-(((xx + 0.30) / 0.24) ** 2 + ((yy + 0.49) / 0.09) ** 2))[..., None] * 135
        im = bitmap(np.dstack((colours, np.where(rad < 0.97, 255, 0))))
        strip.paste(im.resize((size, size), Image.Resampling.LANCZOS), (0, frame * size))
    return strip


def lever_image(on):
    state = "on" if on else "off"
    im = Image.open(os.path.join(CHASSIS, "lever_" + state + ".png")).convert("RGBA")
    if im.size != (88, 104):
        raise ValueError("Unexpected lever render dimensions: %s" % (im.size,))
    # Fade only the edge of the tile into the full frame, where the path tracer's
    # denoising neighbourhood differs from the small region render.
    yy, xx = np.indices((im.height, im.width))
    distance = np.minimum.reduce([xx, yy, im.width - 1 - xx, im.height - 1 - yy])
    im.putalpha(bitmap(np.minimum(distance / 5, 1) * 255))
    return im


def foot_image(on):
    w, h = CELL_W, DKNOB + NAME_DY + VAL_H
    im = blank(w * 3, h * 3)
    d = ImageDraw.Draw(im)
    cx = w * 1.5
    d.rounded_rectangle(
        (cx - 90, 42, cx + 90, 167), radius=20, fill=(13, 15, 13), outline=(106, 98, 75), width=3
    )
    col = (194, 180, 138) if on else (109, 104, 86)
    d.rounded_rectangle((cx - 81, 50, cx + 81, 158), radius=14, fill=col)
    d.rounded_rectangle(
        (cx - 73, 54 if on else 67, cx + 73, 133 if on else 151),
        radius=10,
        fill=(226, 212, 174) if on else (158, 152, 131),
    )
    d.ellipse((cx - 11, 83, cx + 11, 105), fill=(65, 109, 73) if on else (58, 56, 48))
    tracked(d, (cx, (DKNOB + NAME_DY / 2) * 3), "ECHO", font(FONT_SEMI, 51), INK, 3)
    tracked(
        d,
        (cx, (DKNOB + NAME_DY + VAL_H / 2) * 3),
        "ENGAGED" if on else "BYPASS",
        font(FONT_SEMI, 45),
        VAL_COL,
        3,
    )
    return im.resize((w, h), Image.Resampling.LANCZOS)


def head_box():
    pts = ANCHOR["heads"]
    x = int(min(p[0] for p in pts)) - 10
    y = int(min(p[1] for p in pts)) - 10
    return x, y, int(max(p[0] for p in pts)) - x + 12, int(max(p[1] for p in pts)) - y + 12


def heads_strip():
    x, y, w, h = head_box()
    strip = blank(w, h * 12)
    for i, mask in enumerate(HEAD_MASK):
        im = blank(w * 3, h * 3)
        d = ImageDraw.Draw(im)
        for j, (hx, hy) in enumerate(ANCHOR["heads"]):
            if mask & (1 << j):
                px, py = (hx - x) * 3, (hy - y) * 3
                for rx, ry, c in [(18, 11, (175, 106, 38)), (13, 8, (255, 188, 68)), (7, 5, (255, 245, 188))]:
                    d.ellipse((px - rx, py - ry, px + rx, py + ry), fill=c)
        strip.paste(im.resize((w, h), Image.Resampling.LANCZOS), (0, i * h))
    return strip


def desk():
    """Behind everything: the butcher-block desk, same camera and lights (render_chassis.py -- --desk)."""
    im = Image.open(os.path.join(CHASSIS, "desk.png")).convert("RGBA")
    if im.size != (W, HT):
        raise ValueError("tools/chassis/desk.png must be %dx%d" % (W, HT))
    return im


def on_face(x, y):
    """A point given in the 0.1.2 framing, moved with the machine (the framing is a plain scale and shift)."""
    old0, old1 = np.array((117.09, 515.74)), np.array((660.47, 520.04))   # Control and Switch centres in 0.1.2
    new0 = np.array(ANCHOR["Control"][0])
    k = (ANCHOR["Switch"][0][0] - new0[0]) / (old1[0] - old0[0])
    return tuple(new0 + k * (np.array((x, y)) - old0))


def lay_panel(im, pan, x, y):
    """Lay the deck on the desk: a tight contact shadow and a wider soft one, thrown right and down."""
    a = pan.getchannel("A")
    for dx, dy, blur, alpha in ((2, 3, 2.5, 150), (7, 10, 13, 115)):
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.paste((18, 10, 4, alpha), (x + dx, y + dy), a)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    im.alpha_composite(pan, (x, y))


def draw_machine(im):
    im.alpha_composite(Image.open(os.path.join(CHASSIS, "machine.png")).convert("RGBA"))
    d = ImageDraw.Draw(im)
    bx, by = ANCHOR["brand"]
    mark = gc_mark.mask(98)
    gc_mark.stamp(im, bx - mark.width / 2, by - mark.height / 2, mark.width, INK)
    mx, my = ANCHOR["model"]
    tracked(d, (mx - 27, my - 3), "FREE / NOON    74 · 148 · 222 · 296 ms", font(FONT_MED, 16), INK, 0.45)
    lx, ly = ANCHOR["lever"]
    tracked(d, (lx, ly + 47), "ECHO   /   BYPASS", font(FONT_SEMI, 16), (37, 35, 23), 0.8)
    for n, (hx, hy) in enumerate(ANCHOR["heads"], 1):
        tracked(d, (hx, on_face(0, 380)[1]), str(n), font(FONT_SEMI, 17), (38, 35, 22), 0)
    tracked(d, on_face(283, 380), "HEADS", font(FONT_SEMI, 16), (38, 35, 22), 1.3)
    for p, name in zip(FACE_PARAMS, ["CONTROL", "LENGTH OF SWELL", "ECHO VOLUME", "HEAD SELECT"]):
        x, y = ANCHOR["legends"][p]
        tracked(d, (x, y + 2), name, font(FONT_SEMI, 17), INK, 0.7)
    tracked(d, ANCHOR["pilot_label"], "ECHO", font(FONT_SEMI, 15), INK, 0.9)


def draw_deck(im):
    x, y, w, h = PX, PY, PW, PH
    # A single milled rail and an inked insert keep the deck quieter than the transport.
    yy, xx = np.indices((h, w))
    rng = np.random.default_rng(76)
    noise = rng.normal(0, 1.4, (h, w))
    light = 10 * np.exp(-(((xx - 70) / 270) ** 2) - ((yy - 50) / 385) ** 2) - 4 * yy / h + noise
    insert = bitmap(np.array([31, 35, 31]) + light[..., None]).convert("RGBA")
    mask = Image.new("L", (w, h))
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=12, fill=255)
    insert.putalpha(mask)
    lay_panel(im, insert, x, y)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((x, y, x + w - 1, y + h - 1), radius=12, outline=(109, 101, 75), width=2)
    d.rounded_rectangle((x + 3, y + 3, x + w - 4, y + h - 4), radius=10, outline=(62, 66, 55))
    d.text((x + 23, y + 13), "Control deck", font=font(FONT_SERIF, 26), fill=INK)
    d.text((x + w - 22, y + 28), "Q-LINK", anchor="rm", font=font(FONT_SEMI, 17), fill=(206, 185, 137))
    d.line((x + 18, y + 51, x + w - 19, y + 51), fill=(119, 114, 86))
    for (title, params), cx in zip(COLS, COL_CX):
        tracked(d, (cx, y + 68), title, font(FONT_SEMI, 18), (224, 197, 137), 2.6)
        for p, cy in zip(params, ROW_CY):
            if p == "Engage":
                continue
            tracked(d, (cx, cy + DKNOB / 2 + NAME_DY / 2), NAMES[p], font(FONT_SEMI, 17), INK, 0.9)
            vy = cy + DKNOB // 2 + NAME_DY
            d.rounded_rectangle(
                (cx - 47, vy, cx + 47, vy + VAL_H - 1), radius=5, fill=(19, 23, 20), outline=(85, 84, 65)
            )
    for sx in (COL_CX[0] + 78, COL_CX[1] + 78):
        d.line((sx, y + 60, sx, y + h - 12), fill=(78, 80, 64))
    for sx in (x + 11, x + w - 12):
        for sy in (y + 11, y + h - 12):
            d.ellipse((sx - 3, sy - 3, sx + 3, sy + 3), fill=(118, 111, 87))
            d.line((sx - 2, sy + 1, sx + 2, sy - 1), fill=(41, 41, 32))


def frames_of(p):
    return len(CHOICES[p]) if p in CHOICES else 128


def face_widgets():
    wg = []
    for p in FACE_PARAMS:
        cx, cy = ANCHOR[p][0]
        frames = frames_of(p)
        wg.append(
            dict(
                kind="face",
                param=p,
                x=round(cx) - KSTRIP // 2,
                y=round(cy) - KSTRIP // 2,
                size=KSTRIP,
                strip="face_%s.png" % p,
                frames=frames,
            )
        )
    ex, ey = map(round, ANCHOR["eye"])
    wg.append(dict(kind="led", param="Engage", x=ex - 17, y=ey - 17, size=34, strip="led_eye.png", frames=2))
    lx, ly = map(round, ANCHOR["lever"])
    wg.append(
        dict(
            kind="button",
            param="Engage",
            x=lx - 44,
            y=ly - 61,
            w=88,
            h=104,
            on="lever_on.png",
            off="lever_off.png",
        )
    )
    wx, wy, ww, wh = head_box()
    wg.append(dict(kind="display", param="Switch", x=wx, y=wy, w=ww, h=wh, strip="heads.png", nframes=12))
    return wg


def deck_widgets():
    wg = []
    for c, ((title, params), cx) in enumerate(zip(COLS, COL_CX)):
        for p, cy in zip(params, ROW_CY):
            if p == "Engage":
                bw, bh = CELL_W, DKNOB + NAME_DY + VAL_H
                wg.append(
                    dict(
                        kind="button",
                        param=p,
                        x=cx - bw // 2,
                        y=cy - DKNOB // 2,
                        w=bw,
                        h=bh,
                        on="foot_on.png",
                        off="foot_off.png",
                        col=c,
                    )
                )
            else:
                wg.append(
                    dict(
                        kind="knob",
                        param=p,
                        cx=cx,
                        cy=cy,
                        size=DKNOB,
                        frames=frames_of(p),
                        strip="deck_%d.png" % frames_of(p),
                        col=c,
                    )
                )
    return wg


def all_widgets():
    return face_widgets() + deck_widgets()


def widget_box(wd):
    if wd["kind"] == "knob":
        return wd["cx"] - CELL_W // 2, wd["cy"] - wd["size"] // 2, CELL_W, wd["size"] + NAME_DY + VAL_H
    if wd["kind"] in ("face", "led"):
        return wd["x"], wd["y"], wd["size"], wd["size"]
    return wd["x"], wd["y"], wd["w"], wd["h"]


def column_qrect(col):
    boxes = [widget_box(wd) for wd in deck_widgets() if wd.get("col") == col]
    every = [widget_box(wd) for wd in deck_widgets() if wd.get("col") is not None]
    gap = QGAP
    l = min(b[0] for b in boxes) - gap
    t = min(b[1] for b in every) - gap
    r = max(b[0] + b[2] for b in boxes) + gap
    btm = max(b[1] + b[3] for b in every) + gap
    return "%d %d %d %d" % (l, t, r - l, btm - t)


def pedal_qrects():
    return [column_qrect(c) for c in range(3)]


def label(kind, colour, height, just="horizontallyCentred verticallyCentred"):
    return Obj([("version", 1),
                ("textStyle", obj(("version", 1),
                                  ("font", obj(("version", 1), ("name", "Titillium Web"), ("style", "SemiBold"), ("height", float(height)))),
                                  ("colour", colour), ("justification", just), ("case", "Original"))),
                ("type", kind), ("handleName", "Data")])


def focus_child(w, h):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", "ffffffff"),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def acts():
    return [action("Mouse Down", "Q-Link", "Data", ""),
            action("Double Click", "Show Overlay", "Data", "knob overlay"),
            action("Enter Pressed", "Show Overlay", "Data", "knob overlay")]


def knob_cell_def(strip, size, frames):
    w, h = CELL_W, size + NAME_DY + VAL_H
    kx = (w - size) // 2
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(strip, frames), "%d 0 %d %d" % (kx, size, size), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(VAL_COL), 18.0),
                      "%d %d %d %d" % ((w - 112) // 2, size + NAME_DY, 112, VAL_H), "No", "Show", "Always")]
    return component_definition(acts(), children, "00000000")


def face_knob_def(strip, size, frames):
    children = [focus_child(size, size),
                entry("knob", "Knob", knob_filmstrip_data(strip, frames), "0 0 %d %d" % (size, size), "No", "Show", "Always")]
    return component_definition(acts(), children, "00000000")


def build_tui(widgets, defs_extra):
    defs = list(defs_extra.items())
    bgc = "ff5e4330"                          # the desk's brown, so a late image never flashes dark
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(), bgc)))
    ch = []
    for wd in widgets:
        p = wd["param"]
        remap = [("Data", H(p))]
        k = wd["kind"]
        if k == "knob":
            name = "knob_%d" % wd["frames"]
            x, y, w, h = widget_box(wd)
            ch.append(entry(p + " deck", name, obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (x, y, w, h), "Yes", "Hide", "Always", remap=remap))
        elif k == "face":
            ch.append(entry(p + " face", "face_"+p, obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["size"], wd["size"]), "Yes", "Hide", "Always", remap=remap))
        elif k == "button":
            ch.append(entry(p + " %d" % wd["x"], "Button", button_data(wd["on"], wd["off"], 1, 1),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "led":
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                        ("numFrames", wd["frames"]), ("handleName", "Data"))
            ch.append(entry(p + " led", "Image", strip, "%d %d %d %d" % (wd["x"], wd["y"], wd["size"], wd["size"]),
                            "No", "Hide", "Always", remap=remap))
        elif k == "display":
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                        ("numFrames", wd["nframes"]), ("handleName", "Data"))
            ch.append(entry("heads", "Image", strip, "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]),
                            "No", "Hide", "Always", remap=remap))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs = [obj(("version", 1), ("tabName", "PEDAL"), ("fnKeyIndex", 0), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], ch, bgc, bg_image="bg_pedal.png")),
                ("qlinkBoundsData", pedal_qrects())),
            obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 1), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], bchildren, bgc, bg_image="bg_bent.png")),
                ("qlinkBoundsData", brects))]
    replacements = []
    for n, c in CHOICES.items():
        replacements.append(obj(("key", H(n)), ("value", list(c))))
    for n in BOOLS:
        replacements.append(obj(("key", H(n)), ("value", ["Off", "On"])))
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


def build_qlinks():
    def qmap(groups):
        m = {}
        for c, params in enumerate(groups):
            for r, p in enumerate(params):
                if p:
                    m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    face = [list(params) for _, params in COLS] + [[None] * 4]
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap(face))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"),
                   ("Q-Links", qmap(bent_spec.qlink_columns(bent_spec.SPEC))))]
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", qmap(face)))


def frame_of(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


DEMO = {"Level": 64, "Control": 72, "Length": 78, "Vol": 68, "Tone": 58, "Switch": 6, "Mode": 1,
        "Speed": 64, "Sync": 0, "Age": 18, "Width": 0, "Engage": 1}
DEMO_TEXT = {"Level": "+0.0 dB", "Control": "57 %", "Length": "61 %", "Vol": "54 %", "Tone": "Bass 1",
             "Switch": "3+4", "Mode": "Repeat", "Speed": "296 ms", "Sync": "Off", "Age": "14 %", "Width": "0 %"}


def norm_of(p):
    v = DEMO.get(p, 0)
    if p in CHOICES:
        return v / max(1, len(CHOICES[p]) - 1)
    if p in BOOLS:
        return float(v)
    return v / 127.0


def render_preview(bg, widgets, assets, qrects=None):
    im = bg.copy()
    d = ImageDraw.Draw(im, "RGBA")
    vf = font(FONT_SEMI, 17)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        if k == "knob":
            s = wd["size"]
            fi = int(round(norm_of(p) * (wd["frames"] - 1)))
            im.alpha_composite(frame_of(assets[wd["strip"]], fi, wd["frames"]), (wd["cx"] - s // 2, wd["cy"] - s // 2))
            tracked(d, (wd["cx"], wd["cy"] - s // 2 + s + NAME_DY + VAL_H / 2), DEMO_TEXT.get(p, ""), vf, rgba(VAL_COL), track=0.4)
        elif k == "face":
            fi = int(round(norm_of(p) * (wd["frames"] - 1)))
            im.alpha_composite(frame_of(assets[wd["strip"]], fi, wd["frames"]), (wd["x"], wd["y"]))
        elif k == "button":
            im.alpha_composite(assets[wd["on"] if norm_of(p) >= 0.5 else wd["off"]], (wd["x"], wd["y"]))
        elif k == "led":
            im.alpha_composite(frame_of(assets[wd["strip"]], int(DEMO.get(p, 0)), wd["frames"]), (wd["x"], wd["y"]))
        elif k == "display":
            fi = int(round(norm_of(p) * (wd["nframes"] - 1)))
            im.alpha_composite(frame_of(assets[wd["strip"]], fi, wd["nframes"]), (wd["x"], wd["y"]))
    for q in (qrects or []):
        x, y, w, h = map(int, q.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=8, outline=(255, 176, 48, 255), width=3)
    return im


def check_params(path):
    with open(path, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(PARAMS)))
    for p in params:
        if p["name"] in CHOICES and p.get("choices") and p["choices"] != CHOICES[p["name"]]:
            sys.exit("make_skin: choices of %s differ: %s" % (p["name"], p["choices"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--marker-font", default="sedgwick")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    for p in FACE_PARAMS:
        save("face_%s.png" % p, pointer_strip(KSTRIP, frames_of(p), p))
    save("led_eye.png", eye_strip())
    save("lever_on.png", lever_image(True))
    save("lever_off.png", lever_image(False))
    save("foot_on.png", foot_image(True))
    save("foot_off.png", foot_image(False))
    save("heads.png", heads_strip())
    made = set()
    for wd in deck_widgets():
        if wd["kind"] == "knob" and wd["frames"] not in made:
            made.add(wd["frames"])
            save("deck_%d.png" % wd["frames"], pointer_strip(DKNOB, wd["frames"]))

    bg = desk()
    draw_machine(bg)
    draw_deck(bg)
    bg_rgb = bg.convert("RGB")
    bg_rgb.save(os.path.join(a.out, "bg_pedal.png"), optimize=True)

    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    defs = {}
    for p in FACE_PARAMS:
        defs["face_"+p] = face_knob_def("face_%s.png" % p, KSTRIP, frames_of(p))
    for wd in deck_widgets():
        if wd["kind"] != "knob":
            continue
        key = "knob_%d" % wd["frames"]
        if key not in defs:
            defs[key] = knob_cell_def(wd["strip"], DKNOB, wd["frames"])
    tui = build_tui(all_widgets(), defs)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        render_preview(bg, all_widgets(), assets, pedal_qrects()).convert("RGB").save(os.path.join(a.preview, "Swellz - PEDAL.png"))
        render_preview(bg, all_widgets(), assets, None).convert("RGB").save(os.path.join(a.preview, "Swellz - PEDAL (clean).png"))
        bent_clean = bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO)
        bent_clean.convert("RGB").save(os.path.join(a.preview, "Swellz - BENT (clean).png"))
        bent_framed = bent_clean.copy()
        fd = ImageDraw.Draw(bent_framed)
        for q in bent_board.qlink_rects():
            qx, qy, qw, qh = map(int, q.split())
            fd.rounded_rectangle([qx, qy, qx + qw, qy + qh], radius=8, outline=(255, 176, 48, 255), width=3)
        bent_framed.convert("RGB").save(os.path.join(a.preview, "Swellz - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()

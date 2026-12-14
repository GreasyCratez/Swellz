"""bent_spec.py - Swellz's BENT page: the drum machine's board after a circuit bender got to it.

Olive solder mask (the colour of the case, gone dark), a vinyl record leaning on the drum in the copper, REV GC-76.

  MOTOR   a finger on the drum motor          -> the speed wanders
  BIAS    the record-head bias pot pulled low -> thin, more bent
  GAP     the head gap opened up              -> the top falls away
  ERASE   the erase head barely wiping        -> the previous revolution ghosts
  SCRAPE  a dry bearing                       -> flutter and dropouts
  BLEED   a leak between the head switches    -> closed heads stay a little open
  VAR     Stock / Slip (the belt kicks) / Howl (the loop peaks and sings)
  BEND    down = the stock machine

Q-Links in columns: Motor, Bias, Gap, Erase | Scrape, Bleed, Var, BEND.
The two-column layout, the olive mask and the mascot are registered here, so bent_board.py stays the shared copy.
"""

import bent_board as bb

bb.MASKS.setdefault("olive", dict(sub=(36, 32, 12), pour=(92, 78, 28), hi=(128, 108, 36), hi2=(168, 142, 52),
                                  hatch=(150, 126, 44), panel=(18, 16, 8), line=(236, 224, 190),
                                  dim=(206, 190, 140), edge=(28, 24, 8), bevel=(120, 100, 32)))

_mascot = bb.mascot_mask


def _drum_mask(kind, x, y, s=1.0):
    """A vinyl record, top-down, with a crate sitting on the label. Reads as a record, not a thumbprint."""
    if kind != "record drum":
        return _mascot(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def ell(cx, cy, rx, ry, fill=255):
        a, b = T(cx - rx, cy - ry), T(cx + rx, cy + ry)
        d.ellipse([bb.P(a[0]), bb.P(a[1]), bb.P(b[0]), bb.P(b[1])], fill=fill)

    def poly(points, fill=255):
        d.polygon(bb.pts([T(*q) for q in points]), fill=fill)

    ell(80, 80, 70, 70)
    ell(80, 80, 22, 22, 0)
    for k in range(3):
        ell(80, 80, 36 + k * 10, 36 + k * 10, 0)
        ell(80, 80, 34 + k * 10, 34 + k * 10)
    poly([(62, 108), (108, 108), (108, 148), (62, 148)])
    for k in range(3):
        poly([(68, 116 + k * 10), (102, 116 + k * 10), (102, 120 + k * 10), (68, 120 + k * 10)], 0)
    dots.append((T(80, 80)[0], T(80, 80)[1], 2.5 * s))
    return m, extras, dots


bb.mascot_mask = _drum_mask

COL_X = (40, 962)
ROW_Y = (44, 186, 328, 470)


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14
RPAD = -14


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


M1 = (430, 150)          # the drum motor
HD = (620, 168)          # the record head
U1 = (780, 150)          # record amplifier
C1 = (700, 250)          # coupling into the head
U2 = (500, 340)          # a playback amplifier
EM = (860, 300)          # the level eye
C9 = (640, 430)          # the erase-head coupling, the one the bender lifts
R1 = (800, 470)          # bias trimmer


def parts(d, lyr):
    _ = lyr
    bb.dip(d, M1[0], M1[1], 8, 110, 44, ["MOTOR", "71 RPM"], print_size=13)
    bb.silk_text(d, (M1[0] - 78, M1[1] - 40), "M1", 14)
    bb.film_box(d, HD[0], HD[1], 54, 28, "REC", col=(186, 150, 60))
    bb.silk_text(d, (HD[0] - 20, HD[1] - 36), "HD1", 13)
    bb.dip(d, U1[0], U1[1], 8, 100, 40, ["RECORD", "12AX7"], print_size=13)
    bb.silk_text(d, (U1[0] + 58, U1[1] - 8), "U1", 14)
    bb.electrolytic(d, C1[0], C1[1], 16, "")
    bb.silk_text(d, (C1[0] + 28, C1[1] - 8), "C1", 13)
    bb.dip(d, U2[0], U2[1], 8, 110, 44, ["PLAY", "12AX7"], print_size=13)
    bb.silk_text(d, (U2[0] - 78, U2[1] - 40), "U2", 14)
    bb.led(d, EM[0], EM[1], 12, (80, 220, 110))
    bb.silk_text(d, (EM[0] + 20, EM[1] - 8), "V1 EYE", 13)
    bb.electrolytic(d, C9[0], C9[1], 18, "")
    bb.silk_text(d, (C9[0] + 30, C9[1] - 8), "C9 ERASE", 13)
    bb.ceramic(d, R1[0], R1[1], 11, "BIAS")
    bb.silk_text(d, (R1[0] - 16, R1[1] + 22), "R7", 13)
    bb.glass_diode(d, 560, 470, (214, 190, 140), (20, 20, 20))
    bb.silk_text(d, (540, 492), "D1", 12)


SPEC = dict(
    mask="olive",
    title="SWELLZ",
    rev="REV GC-76",
    mascot=("record drum", 390, 250, 0.55),
    seed=76,
    top=[
        dict(kind="knob", param="Motor", name="Motor", pad_dx=LPAD, to=(M1[0] - 40, M1[1] + 10),
             path=bb.route_hv(lpad(0), (M1[0] - 40, M1[1] + 10))),
        dict(kind="knob", param="Bias", name="Bias", pad_dx=LPAD, to=(R1[0] - 20, R1[1]),
             path=bb.route_hv(lpad(1), (R1[0] - 20, R1[1]))),
        dict(kind="knob", param="Gap", name="Gap", pad_dx=LPAD, to=(HD[0] - 20, HD[1] + 8),
             path=bb.route_hv(lpad(2), (HD[0] - 20, HD[1] + 8))),
        dict(kind="knob", param="Erase", name="Erase", pad_dx=LPAD, to=(C9[0] - 16, C9[1]),
             path=bb.route_hv(lpad(3), (C9[0] - 16, C9[1]))),
    ],
    bottom=[
        dict(kind="knob", param="Scrape", name="Scrape", pad_dx=RPAD, to=(M1[0] + 40, M1[1] + 30),
             path=bb.route_hv(rpad(0), (M1[0] + 40, M1[1] + 30))),
        dict(kind="knob", param="Bleed", name="Bleed", pad_dx=RPAD, to=(U2[0] + 40, U2[1]),
             path=bb.route_hv(rpad(1), (U2[0] + 40, U2[1]))),
        dict(kind="seg", param="Var", name="Var", options=["Stock", "Slip", "Howl"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(M1[0] + 60, M1[1]), (HD[0] - 30, HD[1])],
        [(HD[0] + 30, HD[1]), (U1[0] - 50, U1[1])],
        [(U1[0] + 50, U1[1] + 10), (U2[0] + 50, U2[1] - 10)],
        [(U2[0] - 50, U2[1] + 16), (C9[0], C9[1] - 20)],
        [(C9[0] + 20, C9[1]), (R1[0] - 10, R1[1] - 16)],
    ],
    parts=parts,
    tape=[(720, 360, 64, 18, -6, 76)],
    wires=[
        ((M1[0] - 8, M1[1] + 16), (360, 200), (360, 110), (M1[0] + 16, M1[1] - 12), (226, 60, 60)),
        ((R1[0] - 8, R1[1] - 8), (760, 360), (740, 210), (U1[0] - 20, U1[1] + 22), (240, 180, 40)),
        ((C9[0] + 8, C9[1] + 8), (720, 480), (760, 300), (HD[0] + 16, HD[1] + 16), (60, 140, 220)),
    ],
    leads=[((U2[0] + 20, U2[1] + 16), (HD[0] - 8, HD[1] + 18), 18, 150, (220, 40, 40), 70)],
    glue=[(C9[0], C9[1], 30, 24)],
    kapton=[(HD[0], HD[1] + 24, 60, 12, 4, 76)],
    sticker=(850, 372),
    notes=[
        (332, 48, "finger on the motor", 16, -1),
        (640, 528, "bias too low", 16, 1),
        (548, 78, "open the gap", 16, -1),
        (340, 508, "erase barely wipes", 16, 1),
        (800, 58, "dry bearing", 16, 1),
        (840, 200, "heads leak", 16, -1),
        (348, 424, "slip or howl", 16, -1),
        (800, 528, "flip it", 16, 1),
    ],
    arrows=[],
    skulls=[(1180, 80, 9)],
    stars=[(360, 300), (900, 160)],
    tag=(450, 200),
    legend=(583, 560),
    mark=(514, 540),
    mark_w=92,
)

PRODUCT = "Swellz"
TABS = ["PEDAL", "BENT"]
ACTIVE = 1
DEMO = {"Motor": (0.35, "35 %"), "Bias": (0.2, "20 %"), "Gap": (0.0, "Off"), "Erase": (0.45, "45 %"),
        "Scrape": (0.15, "15 %"), "Bleed": (0.5, "50 %"), "Var": (0, ""), "Bend": (1, "")}

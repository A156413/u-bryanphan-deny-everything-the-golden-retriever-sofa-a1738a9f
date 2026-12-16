#!/usr/bin/env python3
"""Deny Everything: a golden retriever, an exploded sofa cushion, total innocence.

Stdlib-only editorial cartoon renderer. Draws at 2x with scanline fills,
box-downsamples, and writes a 1024x1024 PNG to /output/entry.png
(or ./output/entry.png when /output is not writable, for local runs).
"""
import math
import os
import struct
import zlib

SS = 2
W = H = 1024
CW = W * SS

# ---- palette (limited, punchy) ----
INK = (38, 42, 52)
CREAM = (250, 238, 205)
WALL_LINE = (232, 205, 155)
FLOOR = (196, 132, 82)
FLOOR_LINE = (166, 104, 60)
RUG = (224, 92, 82)
RUG_IN = (238, 138, 116)
TEAL = (31, 122, 120)
TEAL_D = (22, 92, 94)
TEAL_L = (58, 152, 148)
GOLD = (233, 168, 58)
GOLD_D = (198, 128, 34)
GOLD_L = (247, 199, 102)
MUZZLE = (252, 231, 184)
WHITE = (255, 253, 247)
FLUFF_SH = (203, 220, 228)
PINK = (244, 150, 140)
CORAL = (224, 92, 82)

buf = bytearray(bytes(CREAM) * (CW * CW))


def _row_fill(y, x0, x1, col):
    if y < 0 or y >= CW:
        return
    x0 = max(0, int(x0)); x1 = min(CW - 1, int(x1))
    if x1 < x0:
        return
    s = (y * CW + x0) * 3
    buf[s:s + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


def rect(x0, y0, x1, y1, col):
    for y in range(int(y0 * SS), int(y1 * SS) + 1):
        _row_fill(y, x0 * SS, x1 * SS, col)


def ellipse(cx, cy, rx, ry, col, rot=0.0):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    if rot == 0.0:
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            _row_fill(y, cx - dx, cx + dx, col)
        return
    # rotated ellipse: solve quadratic per scanline
    c, s = math.cos(rot), math.sin(rot)
    ext = math.sqrt((rx * c) ** 2 + (ry * s) ** 2)
    exty = math.sqrt((rx * s) ** 2 + (ry * c) ** 2)
    A = (c / rx) ** 2 + (s / ry) ** 2
    for y in range(int(cy - exty), int(cy + exty) + 1):
        dy = y - cy
        B = 2 * dy * c * s * (1 / rx ** 2 - 1 / ry ** 2)
        C = dy * dy * ((s / rx) ** 2 + (c / ry) ** 2) - 1
        disc = B * B - 4 * A * C
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        _row_fill(y, cx + (-B - sq) / (2 * A), cx + (-B + sq) / (2 * A), col)


def circle(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)


def polygon(pts, col):
    P = [(x * SS, y * SS) for x, y in pts]
    ys = [p[1] for p in P]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(P)
        for i in range(n):
            x0, y0 = P[i]; x1, y1 = P[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _row_fill(y, xs[i], xs[i + 1], col)


def rrect(x0, y0, x1, y1, r, col):
    rect(x0 + r, y0, x1 - r, y1, col)
    rect(x0, y0 + r, x1, y1 - r, col)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r), (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, col)


def stamp_path(pts, r, col):
    """Thick polyline by stamping circles along it."""
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]; x1, y1 = pts[i + 1]
        d = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(d / max(1.0, r * 0.55)))
        for k in range(steps + 1):
            t = k / steps
            circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, col)


def line(x0, y0, x1, y1, r, col):
    stamp_path([(x0, y0), (x1, y1)], r, col)


def bez(p0, p1, p2, p3, r, col):
    pts = []
    for k in range(41):
        t = k / 40; u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    stamp_path(pts, r, col)


def arc(cx, cy, rx, ry, a0, a1, r, col):
    pts = []
    n = max(8, int(abs(a1 - a0) * 30))
    for k in range(n + 1):
        a = a0 + (a1 - a0) * k / n
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    stamp_path(pts, r, col)


def ellipse_outline(cx, cy, rx, ry, r, col, rot=0.0):
    pts = []
    for k in range(73):
        a = 2 * math.pi * k / 72
        x, y = rx * math.cos(a), ry * math.sin(a)
        pts.append((cx + x * math.cos(rot) - y * math.sin(rot),
                    cy + x * math.sin(rot) + y * math.cos(rot)))
    stamp_path(pts, r, col)


def poly_outline(pts, r, col):
    stamp_path(pts + [pts[0]], r, col)


def fluff(cx, cy, scale, seed=0):
    """A cloud of cushion stuffing: dark underlay, white puffs, grey curls.

    Revision: every clump is jittered deterministically from its seed so the
    stuffing reads as torn, irregular batting instead of a row of identical
    cartoon clouds, and the shading curls move with the seed too.
    """
    puffs = [(-0.55, 0.08, 0.42), (-0.22, -0.22, 0.5), (0.18, -0.28, 0.55),
             (0.55, 0.02, 0.44), (0.05, 0.18, 0.52), (-0.35, 0.28, 0.36),
             (0.42, 0.3, 0.38)]
    if seed % 2:
        puffs = [(-x, y, r) for x, y, r in puffs]
    jittered = []
    for i, (dx, dy, r) in enumerate(puffs):
        jx = 0.09 * math.sin(seed * 12.9898 + i * 78.233)
        jy = 0.08 * math.cos(seed * 26.651 + i * 41.7)
        jr = 1.0 + 0.16 * math.sin(seed * 7.13 + i * 19.19)
        jittered.append((dx + jx, dy + jy, r * jr))
    puffs = jittered
    for dx, dy, r in puffs:
        circle(cx + dx * scale, cy + dy * scale, r * scale + 4.5, INK)
    for dx, dy, r in puffs:
        circle(cx + dx * scale, cy + dy * scale, r * scale, WHITE)
    # soft shading curls, placed differently in every clump
    ox = 0.22 * math.sin(seed * 3.7)
    arc(cx + ox * scale, cy + 0.16 * scale, 0.30 * scale, 0.15 * scale,
        math.pi * 0.2, math.pi * 0.8, 2.4, FLUFF_SH)
    arc(cx - ox * scale, cy - 0.08 * scale, 0.20 * scale, 0.11 * scale,
        math.pi * 1.15, math.pi * 1.75, 2.0, FLUFF_SH)


def blend(a, b, t):
    """Linear colour mix, for faking translucency on the flat buffer."""
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def soft_shadow(cx, cy, rx, ry, base, depth=0.30, layers=7):
    """Concentric ellipses stepping from base colour toward ink.

    A hard-edged cartoon still needs grounding: layered blends give the
    sofa and the dog a soft contact shadow instead of a floating cut-out.
    """
    for k in range(layers, 0, -1):
        t = depth * (1 - k / (layers + 1)) ** 1.6
        ellipse(cx, cy, rx * k / layers, ry * k / layers,
                blend(base, INK, t))


def fur_strokes(cx, cy, spread_x, spread_y, n, col, seed=0, droop=16):
    """Short curved feather strokes scattered deterministically in a patch.

    Golden coats are not flat fills: a handful of darker/lighter arcs over
    the haunches, ears and tail base reads as feathering at cartoon scale.
    """
    for i in range(n):
        px = cx + spread_x * math.sin(seed * 9.31 + i * 2.39996)
        py = cy + spread_y * math.cos(seed * 5.77 + i * 1.71321)
        lean = 7 * math.sin(seed * 3.3 + i * 4.1)
        bez((px, py), (px + lean, py + droop * 0.55),
            (px + lean * 1.6, py + droop * 0.85),
            (px + lean * 1.9, py + droop), 2.6, col)


def tuft_button(cx, cy, fabric):
    """A deep-buttoned upholstery dimple: dark pit, button, radiating creases."""
    ellipse(cx, cy, 17, 13, blend(fabric, INK, 0.35))
    for a in (0.5, 2.2, 3.6, 5.3):
        line(cx + 13 * math.cos(a), cy + 10 * math.sin(a),
             cx + 30 * math.cos(a), cy + 23 * math.sin(a),
             2.4, blend(fabric, INK, 0.22))
    circle(cx, cy, 6.5, INK)
    circle(cx, cy, 4.2, blend(fabric, INK, 0.55))
    circle(cx - 1.6, cy - 1.6, 1.5, blend(fabric, WHITE, 0.5))


def stitch_dashes(pts, col, dash=13, gap=9, r=2.4):
    """Dashed stitching along a polyline (cushion piping seams)."""
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]; x1, y1 = pts[i + 1]
        d = math.hypot(x1 - x0, y1 - y0)
        if d == 0:
            continue
        ux, uy = (x1 - x0) / d, (y1 - y0) / d
        s = 0.0
        while s < d:
            e = min(d, s + dash)
            line(x0 + ux * s, y0 + uy * s, x0 + ux * e, y0 + uy * e, r, col)
            s = e + gap


# ---------- stroke font for the speech bubble ----------
GLYPH = {
    'A': [[(0, 1), (.5, 0), (1, 1)], [(.22, .62), (.78, .62)]],
    'C': [[(.92, .22), (.62, 0), (.25, .08), (0, .35), (0, .68), (.28, .95), (.65, 1), (.92, .8)]],
    'E': [[(.85, 0), (0, 0), (0, 1), (.85, 1)], [(0, .5), (.68, .5)]],
    'G': [[(.92, .25), (.6, 0), (.25, .08), (0, .38), (0, .7), (.3, .97), (.68, 1), (.95, .82), (.95, .55), (.55, .55)]],
    'H': [[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, .5), (1, .5)]],
    'I': [[(.5, 0), (.5, 1)], [(.18, 0), (.82, 0)], [(.18, 1), (.82, 1)]],
    'K': [[(0, 0), (0, 1)], [(.9, 0), (0, .52)], [(.28, .38), (.92, 1)]],
    'L': [[(0, 0), (0, 1), (.85, 1)]],
    'N': [[(0, 1), (0, 0), (1, 1), (1, 0)]],
    'O': [[(.5, 0), (.88, .1), (1, .42), (1, .62), (.85, .92), (.5, 1), (.15, .92), (0, .62), (0, .4), (.14, .1), (.5, 0)]],
    'R': [[(0, 1), (0, 0), (.68, 0), (.95, .18), (.92, .42), (.65, .55), (0, .55)], [(.5, .55), (.95, 1)]],
    'S': [[(.9, .18), (.6, 0), (.25, .06), (.05, .28), (.25, .48), (.75, .55), (.95, .74), (.75, .97), (.35, 1), (.08, .85)]],
    'T': [[(0, 0), (1, 0)], [(.5, 0), (.5, 1)]],
    'W': [[(0, 0), (.22, 1), (.5, .3), (.78, 1), (1, 0)]],
    '.': [[(.5, .92), (.52, .98)]],
    "'": [[(.5, 0), (.42, .22)]],
    '!': [[(.5, 0), (.5, .68)], [(.5, .9), (.52, .97)]],
}


def text(s, cx, cy, size, col, weight=4.2, tracking=0.72):
    w = len(s) * size * tracking
    x = cx - w / 2
    for ch in s:
        if ch != ' ' and ch in GLYPH:
            for stroke in GLYPH[ch]:
                stamp_path([(x + px * size * 0.62, cy - size / 2 + py * size)
                            for px, py in stroke], weight, col)
        x += size * tracking


def draw():
    # ---- room ----
    rect(0, 0, 1024, 1024, CREAM)
    for x in range(64, 1024, 128):          # wallpaper stripes
        rect(x, 0, x + 3, 768, WALL_LINE)
    # picture rail + skirting board, so the wall reads as a room, not a void
    rect(0, 26, 1024, 33, WALL_LINE)
    rect(0, 33, 1024, 36, blend(CREAM, INK, 0.12))
    rect(0, 736, 1024, 768, blend(CREAM, FLOOR, 0.35))
    line(0, 736, 1024, 736, 3, blend(CREAM, INK, 0.25))
    rect(0, 768, 1024, 1024, FLOOR)
    for y in (820, 880, 945):
        rect(0, y, 1024, y + 4, FLOOR_LINE)
    # staggered plank end-joints + a few grain streaks on the boards
    for jx, jy in ((210, 768), (640, 768), (420, 824), (880, 824),
                   (150, 884), (560, 884), (330, 949), (790, 949)):
        rect(jx, jy, jx + 4, jy + 52, FLOOR_LINE)
    for gx, gy, gl in ((90, 800, 130), (700, 852, 170), (260, 918, 140),
                       (820, 982, 120), (120, 988, 180)):
        line(gx, gy, gx + gl, gy + 3, 2.2, blend(FLOOR, INK, 0.16))
    line(0, 768, 1024, 768, 4, INK)
    # rug, with a woven border ring and fringe ticks at both ends
    ellipse(512, 918, 430, 92, INK)
    ellipse(512, 918, 422, 85, RUG)
    ellipse_outline(512, 918, 392, 74, 3, blend(RUG, WHITE, 0.35))
    ellipse(512, 918, 340, 62, RUG_IN)
    ellipse_outline(512, 918, 340, 62, 3, RUG)
    for k in range(9):
        fy = 862 + k * 14
        line(74, fy, 96, fy + 4, 3, blend(RUG, INK, 0.25))
        line(928, fy + 4, 950, fy, 3, blend(RUG, INK, 0.25))
    # soft contact shadow grounding the whole sofa on the rug
    soft_shadow(512, 852, 448, 52, RUG_IN, depth=0.34)

    # tilted picture frame (the blast reached the wall)
    polygon([(66, 92), (236, 66), (258, 226), (88, 254)], INK)
    polygon([(80, 104), (226, 82), (244, 214), (98, 238)], WHITE)
    # little bone in the frame
    line(128, 190, 198, 132, 13, GOLD_L)
    for bx, by in ((122, 178), (138, 202), (192, 120), (208, 144)):
        circle(bx, by, 15, GOLD_L)
        circle(bx, by, 15, GOLD_L)
    ellipse_outline(165, 161, 72, 62, 2, FLUFF_SH, rot=-0.15)

    # ---- sofa ----
    # legs
    for lx in (150, 838):
        polygon([(lx, 800), (lx + 34, 800), (lx + 26, 852), (lx + 6, 852)], INK)
    # backrest
    rrect(96, 318, 928, 660, 70, INK)
    rrect(106, 328, 918, 650, 62, TEAL)
    # back cushions seams
    line(375, 345, 375, 620, 4, TEAL_D)
    line(650, 345, 650, 620, 4, TEAL_D)
    arc(240, 470, 120, 110, math.pi * 1.15, math.pi * 1.85, 4, TEAL_L)
    arc(785, 470, 120, 110, math.pi * 1.15, math.pi * 1.85, 4, TEAL_L)
    # deep-buttoned tufting on the two back cushions that survived
    for bx, by in ((196, 428), (288, 428), (196, 528), (288, 528),
                   (738, 428), (830, 428), (738, 528), (830, 528)):
        tuft_button(bx, by, TEAL)
    # contrast stitching tracing the top roll of the backrest
    stitch_dashes([(150, 352), (360, 336), (664, 336), (874, 352)],
                  blend(TEAL_L, WHITE, 0.45), dash=14, gap=10, r=2.6)
    # seat base
    rrect(96, 640, 928, 812, 46, INK)
    rrect(106, 650, 918, 802, 38, TEAL_D)
    # surviving side cushions (squashed, askew)
    ellipse(252, 648, 168, 58, INK, rot=-0.06)
    ellipse(252, 648, 158, 50, TEAL_L, rot=-0.06)
    ellipse(778, 648, 168, 58, INK, rot=0.07)
    ellipse(778, 648, 158, 50, TEAL_L, rot=0.07)
    # arms, with piped front panels and a worn highlight on each roll
    for ax in (78, 806):
        rrect(ax, 486, ax + 140, 806, 58, INK)
        rrect(ax + 10, 496, ax + 130, 796, 50, TEAL)
        ellipse(ax + 70, 540, 46, 30, TEAL_L)
        ellipse_outline(ax + 70, 662, 44, 104, 3.2, TEAL_D)
        stitch_dashes([(ax + 70, 566), (ax + 70, 758)],
                      blend(TEAL_L, WHITE, 0.4), dash=11, gap=9, r=2.2)
        arc(ax + 70, 540, 34, 20, math.pi * 1.1, math.pi * 1.7, 4,
            blend(TEAL_L, WHITE, 0.45))

    # ---- the explosion: burst cushion centre, behind the dog ----
    # jagged torn fabric starburst
    cx, cy = 512, 600
    pts = []
    for k in range(28):
        a = 2 * math.pi * k / 28
        r = 300 if k % 2 == 0 else 205
        pts.append((cx + r * 1.25 * math.cos(a), cy + r * 0.78 * math.sin(a)))
    polygon(pts, INK)
    pts2 = [(cx + (x - cx) * 0.96, cy + (y - cy) * 0.94) for x, y in pts]
    polygon(pts2, WHITE)
    # Revision: dashed stitching just inside the burst seam, so the white
    # starburst reads as a ripped cushion seam rather than a lightning bolt.
    seam = [(cx + (x - cx) * 0.90, cy + (y - cy) * 0.87) for x, y in pts]
    for i in range(len(seam)):
        x0, y0 = seam[i]; x1, y1 = seam[(i + 1) % len(seam)]
        for t in (0.08, 0.38, 0.68):
            line(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                 x0 + (x1 - x0) * (t + 0.16), y0 + (y1 - y0) * (t + 0.16),
                 2.6, TEAL_D)
    # torn teal flaps hanging off the burst
    for fx, fy, ang in ((300, 520, -0.7), (724, 512, 0.7), (352, 700, -2.4), (676, 706, 2.4)):
        tip = (fx + 95 * math.cos(ang), fy + 95 * math.sin(ang))
        polygon([(fx - 34, fy), (fx + 34, fy), tip], INK)
        polygon([(fx - 26, fy), (fx + 26, fy),
                 (fx + 78 * math.cos(ang), fy + 78 * math.sin(ang))], TEAL)
    # escaped spring, left
    spring = []
    for k in range(61):
        t = k / 60
        spring.append((318 - 120 * t + 16 * math.sin(t * math.pi * 7),
                       560 - 150 * t + 16 * math.cos(t * math.pi * 7)))
    stamp_path(spring, 5, INK)
    stamp_path(spring, 2.2, (150, 165, 180))

    # fluff drifts on the seat, either side of the dog
    fluff(258, 600, 95, 1)
    fluff(772, 596, 100, 2)
    fluff(512, 726, 130, 3)

    # ================= THE DOG =================
    # Revision: tail lifted high and clear of the seat fluff (it used to be
    # buried behind a clump, leaving only a yellow pill). Feathered underside
    # strokes sell "golden retriever", wag arcs sell "delighted with himself".
    bez((648, 748), (824, 786), (936, 648), (902, 492), 32, INK)
    bez((648, 748), (824, 786), (936, 648), (902, 492), 23, GOLD)
    bez((720, 780), (848, 748), (922, 640), (898, 510), 9, GOLD_L)
    ellipse(902, 492, 30, 38, INK, rot=0.35)       # rounded feathered tip
    ellipse(902, 492, 22, 30, GOLD, rot=0.35)
    ellipse(896, 500, 11, 22, GOLD_L, rot=0.35)
    arc(940, 470, 30, 54, -0.5, 1.1, 5, INK)      # wag motion
    arc(964, 466, 30, 74, -0.5, 1.1, 5, INK)

    # haunches
    ellipse(392, 742, 104, 88, INK, rot=0.35)
    ellipse(392, 742, 94, 79, GOLD, rot=0.35)
    ellipse(634, 742, 104, 88, INK, rot=-0.35)
    ellipse(634, 742, 94, 79, GOLD, rot=-0.35)
    # body, sitting up very straight and proper
    polygon([(512, 452), (618, 540), (648, 800), (376, 800), (406, 540)], INK)
    polygon([(512, 464), (606, 546), (634, 792), (390, 792), (418, 546)], GOLD)
    # cream chest bib
    ellipse(512, 640, 92, 152, MUZZLE)
    for k in range(5):  # chest feathering
        arc(512, 566 + k * 42, 62 - k * 4, 26, math.pi * 0.12, math.pi * 0.88, 3.5, GOLD_L)
    # coat feathering: darker guard hairs on the haunches and shoulders,
    # pale undercoat wisps along the bib edge — flat gold read as plastic
    fur_strokes(396, 716, 58, 44, 14, GOLD_D, seed=3, droop=22)
    fur_strokes(630, 716, 58, 44, 14, GOLD_D, seed=7, droop=22)
    fur_strokes(448, 556, 30, 52, 9, blend(GOLD, GOLD_D, 0.55), seed=11)
    fur_strokes(578, 556, 30, 52, 9, blend(GOLD, GOLD_D, 0.55), seed=13)
    fur_strokes(512, 690, 52, 66, 12, blend(MUZZLE, GOLD_L, 0.45),
                seed=17, droop=20)
    # Revision: one front leg dead straight and proper; the other is raised
    # palm-out in the universal "stop — wasn't me" denial gesture (drawn
    # after the crater mound below, so the paw sits in front of the fluff).
    for lx in (508,):
        rrect(lx, 648, lx + 68, 812, 24, INK)
        rrect(lx + 7, 655, lx + 61, 805, 18, GOLD_L)
        ellipse(lx + 34, 812, 44, 21, INK)
        ellipse(lx + 34, 810, 37, 16, MUZZLE)
        line(lx + 20, 800, lx + 20, 818, 3, GOLD_D)
        line(lx + 48, 800, lx + 48, 818, 3, GOLD_D)
    # hind paws peeking out
    for px, sgn in ((352, -1), (672, 1)):
        ellipse(px, 816, 52, 24, INK, rot=sgn * 0.15)
        ellipse(px, 814, 44, 18, GOLD_L, rot=sgn * 0.15)

    # Revision: the crater. A ring of stuffing mounded up around his haunches
    # and overlapping the base of his body, so he is planted IN the exploded
    # cushion, sunk into the hole he made — not sitting in front of the sofa.
    fluff(348, 776, 74, 21)
    fluff(676, 776, 74, 22)
    fluff(440, 820, 66, 23)
    fluff(592, 822, 62, 24)
    # front leg + paw redrawn on top of the mound, still primly placed
    rrect(508, 706, 576, 812, 24, INK)
    rrect(515, 712, 569, 805, 18, GOLD_L)
    ellipse(542, 812, 44, 21, INK)
    ellipse(542, 810, 37, 16, MUZZLE)
    line(528, 800, 528, 818, 3, GOLD_D)
    line(556, 800, 556, 818, 3, GOLD_D)

    # Revision: the denial paw — raised, palm out, toe beans to camera.
    bez((452, 640), (384, 628), (340, 596), (324, 556), 30, INK)
    bez((452, 640), (384, 628), (340, 596), (324, 556), 21, GOLD)
    ellipse(316, 528, 47, 54, INK, rot=-0.18)
    ellipse(316, 528, 39, 46, MUZZLE, rot=-0.18)
    ellipse(316, 546, 19, 15, PINK)               # main pad
    for tx, ty in ((286, 504), (316, 494), (346, 504)):
        ellipse(tx, ty, 10, 13, INK, rot=-0.18)
        ellipse(tx, ty, 7, 10, PINK, rot=-0.18)
    # little "nope" motion ticks beside the paw
    line(244, 482, 264, 504, 5, INK)
    line(230, 528, 258, 536, 5, INK)
    # blunt claw tips peeking over the toe beans + leg feathering behind
    for tx, ty in ((286, 488), (316, 478), (346, 488)):
        polygon([(tx - 5, ty), (tx + 5, ty), (tx, ty - 11)], INK)
    fur_strokes(392, 618, 26, 20, 7, GOLD_D, seed=29, droop=18)

    # Revision: shorter, wavier feathered ears (the long straight pair read
    # "hound puppy"; a golden's ears end at the jaw with a feathered edge).
    ellipse(388, 378, 60, 104, INK, rot=0.30)
    ellipse(388, 378, 50, 95, GOLD_D, rot=0.30)
    ellipse(636, 378, 60, 104, INK, rot=-0.30)
    ellipse(636, 378, 50, 95, GOLD_D, rot=-0.30)
    arc(382, 404, 28, 64, math.pi * 0.6, math.pi * 1.45, 5, GOLD)
    arc(642, 404, 28, 64, math.pi * 1.55, math.pi * 2.4, 5, GOLD)
    for ex in (374, 650):                         # feather scallops, in-ear
        for k in range(2):
            arc(ex, 412 + k * 28, 16, 11,
                math.pi * 0.1, math.pi * 0.9, 4, GOLD)

    # head
    ellipse(512, 382, 148, 138, INK)
    ellipse(512, 382, 139, 129, GOLD)
    ellipse(512, 330, 96, 66, GOLD_L)            # forehead light
    # muzzle
    ellipse(512, 452, 84, 62, INK)
    ellipse(512, 452, 76, 55, MUZZLE)
    # nose
    ellipse(512, 424, 34, 24, INK)
    ellipse(500, 416, 11, 7, (120, 128, 140))
    # Revision: a one-sided smirk — flat on one side, curling up on the
    # other. Butter wouldn't melt, and he knows it.
    line(512, 446, 512, 464, 4.5, INK)
    arc(490, 456, 24, 13, math.pi * 0.05, math.pi * 0.72, 4.5, INK)
    arc(540, 452, 27, 17, math.pi * 0.28, math.pi * 0.98, 5, INK)
    circle(565, 458, 4.5, INK)                    # smirk dimple
    # whisker dots on the muzzle
    for wx, wy in ((468, 448), (478, 462), (556, 448), (546, 462)):
        circle(wx, wy, 2.6, GOLD_D)
    # cheeks, smaller — smug, not bashful
    ellipse(410, 454, 20, 11, PINK)
    ellipse(614, 454, 20, 11, PINK)
    # centre forehead cowlick + a second, smaller nose shine: the two
    # details that stop the head reading as a smooth plush toy
    bez((512, 262), (498, 244), (482, 240), (468, 248), 5, GOLD_D)
    bez((518, 260), (522, 240), (536, 232), (550, 238), 5, GOLD_D)
    ellipse(526, 430, 6, 4, (92, 100, 112))
    fur_strokes(512, 300, 66, 20, 8, blend(GOLD_L, GOLD_D, 0.4),
                seed=23, droop=13)
    # Revision: half-lidded side-eye. Pupils pushed hard to one side under
    # lowered lids is the classic guilty-dog tell; wide round eyes just
    # read "cute puppy" and let him off the hook.
    for ex in (452, 572):
        ellipse(ex, 368, 27, 30, INK)
        ellipse(ex, 370, 21, 24, WHITE)
        circle(ex - 12, 372, 10.5, INK)           # pupil averted, hard left
        circle(ex - 16, 367, 3.4, WHITE)
        ellipse(ex, 340, 26, 14, GOLD)            # lowered lid
        arc(ex, 348, 25, 14, math.pi * 1.08, math.pi * 1.92, 5.5, INK)
    # Revision: asymmetric brows — one arched high ("who, me?"), the other
    # flat and unimpressed. Symmetry is innocence; this is a performance.
    arc(452, 314, 35, 20, math.pi * 1.10, math.pi * 1.90, 6.5, GOLD_D)
    arc(572, 330, 34, 13, math.pi * 1.18, math.pi * 1.82, 6.5, GOLD_D)
    # one guilty sweat drop, flying off despite the calm
    polygon([(682, 318), (664, 356), (700, 356)], INK)
    circle(682, 356, 18, INK)
    polygon([(682, 326), (670, 354), (694, 354)], (140, 205, 235))
    circle(682, 355, 13, (140, 205, 235))
    circle(676, 350, 4, WHITE)
    # a halo of evidence: fluff wig on his head + one bit on the ear
    fluff(512, 238, 62, 4)
    fluff(648, 300, 34, 5)
    fluff(376, 306, 30, 6)

    # torn cushion shells in the foreground, stuffing spilling out
    for sx, sgn in ((238, -1), (788, 1)):
        shell = [(sx - 92, 742), (sx - 58, 690), (sx - 20, 722), (sx + 18, 684),
                 (sx + 52, 720), (sx + 92, 700), (sx + 84, 766), (sx - 80, 770)]
        polygon(shell, INK)
        polygon([(sx + (x - sx) * 0.92, y + 6) for x, y in shell], TEAL)
        fluff(sx, 706, 52, sx)
    # the smoking gun: a tuft of stuffing still in the corner of his mouth
    fluff(586, 478, 26, 12)

    # ---- airborne + floor fluff everywhere ----
    # Revision: floor drifts knocked out of their neat symmetrical row —
    # an explosion does not tidy up after itself.
    for fx, fy, fs, sd in ((196, 392, 46, 1), (838, 380, 52, 2), (150, 700, 58, 3),
                           (884, 706, 62, 4), (262, 884, 70, 5), (756, 866, 64, 6),
                           (498, 916, 52, 7), (108, 862, 44, 8), (922, 888, 54, 9),
                           (700, 300, 34, 10), (318, 286, 36, 11),
                           (392, 856, 40, 25), (640, 902, 44, 26)):
        fluff(fx, fy, fs, sd)
    # Revision: physical evidence on the rug — torn teal fabric scraps,
    # two popped cushion buttons, and a trail of paw prints in the fluff
    # leading straight back to the scene of the crime.
    for sx, sy, ang in ((356, 936, 0.4), (700, 944, -0.5), (168, 946, 1.1)):
        raw = [(-46, -6), (-18, -20), (22, -14), (48, 4), (18, 18), (-24, 14)]
        pts = [(sx + x * math.cos(ang) - y * math.sin(ang),
                sy + (x * math.sin(ang) + y * math.cos(ang)) * 0.62)
               for x, y in raw]
        polygon(pts, INK)
        polygon([(sx + (x - sx) * 0.84, sy + (y - sy) * 0.84) for x, y in pts], TEAL)
        for ox in (-24, 2):                       # torn stitching, rotated
            x0 = sx + ox * math.cos(ang); y0 = sy + ox * math.sin(ang) * 0.62
            x1 = sx + (ox + 15) * math.cos(ang)
            y1 = sy + (ox + 15) * math.sin(ang) * 0.62
            line(x0, y0 - 3, x1, y1 - 3, 2.6, WHITE)
    for bx, by in ((452, 952), (596, 938)):
        circle(bx, by, 15, INK)
        circle(bx, by, 11, CORAL)
        for hx, hy in ((-4, -4), (4, -4), (-4, 4), (4, 4)):
            circle(bx + hx, by + hy, 2.2, INK)
    for px, py, rot in ((430, 884, -0.3), (478, 862, 0.25), (530, 880, -0.2)):
        ellipse(px, py, 13, 10, GOLD_D, rot=rot)
        for tx, ty in ((-13, -13), (0, -17), (13, -13)):
            ellipse(px + tx, py + ty, 5, 7, GOLD_D, rot=rot)
    # little flying bits with motion ticks
    for fx, fy in ((240, 300), (796, 272), (660, 196), (356, 176), (128, 520)):
        fluff(fx, fy, 20, fx)
        line(fx - 34, fy + 22, fx - 16, fy + 12, 4, INK)
        line(fx + 16, fy + 26, fx + 34, fy + 34, 4, INK)

    # ---- atmosphere: settled dust still hanging in the air ----
    # Tiny pale motes drifting in the light, denser near the burst; they
    # sell "this happened seconds ago" better than more big fluff would.
    for i in range(46):
        mx = 512 + 430 * math.sin(i * 2.39996 + 0.7)
        my = 470 + 330 * math.cos(i * 1.71321 + 2.1)
        if 430 < mx < 600 and 230 < my < 520:
            continue  # keep the accused's face clean
        r = 2.2 + 1.8 * abs(math.sin(i * 3.7))
        circle(mx, my, r, blend(CREAM, WHITE, 0.75))
    # ---- speech bubble: the denial ----
    # Revision: bubble tail swung clear of the fluff wig so it visibly
    # points at the accused (it used to vanish behind the wig).
    polygon([(618, 168), (612, 276), (686, 192)], INK)
    polygon([(624, 166), (622, 256), (674, 188)], WHITE)
    rrect(452, 34, 986, 196, 58, INK)
    rrect(461, 43, 977, 187, 50, WHITE)
    text("IT WAS LIKE THAT", 719, 92, 41, INK, weight=4.8, tracking=0.68)
    text("WHEN I GOT HERE.", 719, 152, 41, INK, weight=4.8, tracking=0.68)
    # hand-underlined emphasis on LIKE THAT — he has rehearsed this line
    bez((694, 124), (770, 119), (862, 127), (938, 121), 3.6, CORAL)


def write_png(path):
    # box downsample SSxSS -> 1024x1024
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        row0 = (y * SS) * CW * 3
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                s = row0 + dy * CW * 3 + x * SS * 3
                for dx in range(SS):
                    i = s + dx * 3
                    r += buf[i]; g += buf[i + 1]; b += buf[i + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)
    return len(png)


def main():
    draw()
    try:
        size = write_png("/output/entry.png")
        print(f"wrote /output/entry.png {W}x{H} {size} bytes")
    except OSError:
        size = write_png(os.path.join("output", "entry.png"))
        print(f"wrote output/entry.png {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()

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
    """A cloud of cushion stuffing: dark underlay, white puffs, grey curls."""
    puffs = [(-0.55, 0.08, 0.42), (-0.22, -0.22, 0.5), (0.18, -0.28, 0.55),
             (0.55, 0.02, 0.44), (0.05, 0.18, 0.52), (-0.35, 0.28, 0.36),
             (0.42, 0.3, 0.38)]
    if seed % 2:
        puffs = [(-x, y, r) for x, y, r in puffs]
    for dx, dy, r in puffs:
        circle(cx + dx * scale, cy + dy * scale, r * scale + 4.5, INK)
    for dx, dy, r in puffs:
        circle(cx + dx * scale, cy + dy * scale, r * scale, WHITE)
    # soft shading curls
    arc(cx - 0.05 * scale, cy + 0.16 * scale, 0.34 * scale, 0.16 * scale,
        math.pi * 0.2, math.pi * 0.8, 2.4, FLUFF_SH)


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
    rect(0, 768, 1024, 1024, FLOOR)
    for y in (820, 880, 945):
        rect(0, y, 1024, y + 4, FLOOR_LINE)
    line(0, 768, 1024, 768, 4, INK)
    # rug
    ellipse(512, 918, 430, 92, INK)
    ellipse(512, 918, 422, 85, RUG)
    ellipse(512, 918, 340, 62, RUG_IN)
    ellipse_outline(512, 918, 340, 62, 3, RUG)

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
    # seat base
    rrect(96, 640, 928, 812, 46, INK)
    rrect(106, 650, 918, 802, 38, TEAL_D)
    # surviving side cushions (squashed, askew)
    ellipse(252, 648, 168, 58, INK, rot=-0.06)
    ellipse(252, 648, 158, 50, TEAL_L, rot=-0.06)
    ellipse(778, 648, 168, 58, INK, rot=0.07)
    ellipse(778, 648, 158, 50, TEAL_L, rot=0.07)
    # arms
    for ax in (78, 806):
        rrect(ax, 486, ax + 140, 806, 58, INK)
        rrect(ax + 10, 496, ax + 130, 796, 50, TEAL)
        ellipse(ax + 70, 540, 46, 30, TEAL_L)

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
    # tail, wagging out to the right (he is delighted with himself)
    bez((640, 760), (790, 800), (862, 720), (848, 620), 30, INK)
    bez((640, 760), (790, 800), (862, 720), (848, 620), 22, GOLD)
    bez((700, 788), (800, 782), (850, 712), (846, 636), 9, GOLD_L)
    arc(872, 600, 42, 66, -0.5, 1.1, 5, INK)      # wag motion
    arc(900, 596, 42, 84, -0.5, 1.1, 5, INK)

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
    # front legs: dead straight, paws primly together
    for lx in (444, 524):
        rrect(lx, 648, lx + 56, 812, 22, INK)
        rrect(lx + 7, 655, lx + 49, 805, 17, GOLD_L)
        ellipse(lx + 28, 812, 40, 21, INK)
        ellipse(lx + 28, 810, 33, 16, MUZZLE)
        line(lx + 16, 800, lx + 16, 818, 3, GOLD_D)
        line(lx + 40, 800, lx + 40, 818, 3, GOLD_D)
    # hind paws peeking out
    for px, sgn in ((352, -1), (672, 1)):
        ellipse(px, 816, 52, 24, INK, rot=sgn * 0.15)
        ellipse(px, 814, 44, 18, GOLD_L, rot=sgn * 0.15)

    # ears (floppy, darker gold) behind head
    ellipse(384, 392, 62, 128, INK, rot=0.28)
    ellipse(384, 392, 52, 118, GOLD_D, rot=0.28)
    ellipse(640, 392, 62, 128, INK, rot=-0.28)
    ellipse(640, 392, 52, 118, GOLD_D, rot=-0.28)
    arc(378, 420, 30, 82, math.pi * 0.6, math.pi * 1.45, 5, GOLD)
    arc(646, 420, 30, 82, math.pi * 1.55, math.pi * 2.4, 5, GOLD)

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
    # mouth: a tiny, flat, butter-wouldn't-melt line with a smirk
    line(512, 446, 512, 466, 4.5, INK)
    arc(488, 458, 26, 15, math.pi * 0.05, math.pi * 0.75, 4.5, INK)
    arc(538, 456, 26, 15, math.pi * 0.25, math.pi * 0.95, 4.5, INK)
    # cheeks
    ellipse(408, 452, 26, 15, PINK)
    ellipse(616, 452, 26, 15, PINK)
    # eyes: wide, innocent, looking pointedly AWAY (up-left)
    for ex in (452, 572):
        ellipse(ex, 368, 27, 31, INK)
        ellipse(ex, 368, 21, 25, WHITE)
        circle(ex - 9, 356, 11, INK)             # pupil averted
        circle(ex - 13, 351, 3.6, WHITE)
    # raised brows: who, me?
    arc(452, 322, 34, 18, math.pi * 1.12, math.pi * 1.88, 6, GOLD_D)
    arc(572, 322, 34, 18, math.pi * 1.12, math.pi * 1.88, 6, GOLD_D)
    # a halo of evidence: fluff wig on his head + one bit on the ear
    fluff(512, 238, 62, 4)
    fluff(648, 300, 34, 5)
    fluff(376, 306, 30, 6)

    arc(884, 548, 30, 52, -0.6, 1.0, 5, INK)   # tail wag, still going
    arc(908, 544, 30, 68, -0.6, 1.0, 5, INK)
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
    for fx, fy, fs, sd in ((196, 392, 46, 1), (838, 380, 52, 2), (150, 700, 58, 3),
                           (884, 706, 62, 4), (286, 872, 66, 5), (742, 880, 72, 6),
                           (512, 902, 58, 7), (120, 880, 48, 8), (918, 872, 50, 9),
                           (700, 300, 34, 10), (318, 286, 36, 11)):
        fluff(fx, fy, fs, sd)
    # little flying bits with motion ticks
    for fx, fy in ((240, 300), (796, 272), (660, 196), (356, 176), (896, 500), (128, 520)):
        fluff(fx, fy, 20, fx)
        line(fx - 34, fy + 22, fx - 16, fy + 12, 4, INK)
        line(fx + 16, fy + 26, fx + 34, fy + 34, 4, INK)

    # ---- speech bubble: the denial ----
    polygon([(600, 168), (560, 262), (668, 190)], INK)
    polygon([(606, 166), (574, 244), (656, 186)], WHITE)
    rrect(452, 34, 986, 196, 58, INK)
    rrect(461, 43, 977, 187, 50, WHITE)
    text("IT WAS LIKE THAT", 719, 92, 41, INK, weight=4.8, tracking=0.68)
    text("WHEN I GOT HERE.", 719, 152, 41, INK, weight=4.8, tracking=0.68)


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

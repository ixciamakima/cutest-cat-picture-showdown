#!/usr/bin/env python3
"""Cutest Cat Picture Showdown — entry program (pure stdlib, no network).

Draws one AI-generated-style picture of a kitten reaching for a butterfly
with a tiny self-contained vector rasterizer, and writes it to
/output/entry.png (1024x1024 PNG, well under the 1 MiB gate).

Concept: "First Butterfly" — a tiny orange kitten sitting in soft morning
light, both front paws raised, big glossy eyes fixed on a butterfly
fluttering just out of reach. One clear idea, warm palette, clean frame.
"""
import math
import os
import struct
import sys
import zlib

W = H = 1024
fb = bytearray(W * H * 3)


# ---------------------------------------------------------------- rasterizer
def span(y, x0, x1, rgb, a=255):
    """Fill pixels x0..x1 (inclusive) on row y with rgb at alpha a (0-255)."""
    if y < 0 or y >= H:
        return
    x0 = int(x0)
    x1 = int(x1)
    if x1 < 0 or x0 >= W:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    r, g, b = rgb
    o = (y * W + x0) * 3
    n = x1 - x0 + 1
    if a >= 255:
        fb[o:o + n * 3] = bytes((r, g, b)) * n
        return
    ia = 255 - a
    for _ in range(n):
        fb[o] = (r * a + fb[o] * ia) // 255
        fb[o + 1] = (g * a + fb[o + 1] * ia) // 255
        fb[o + 2] = (b * a + fb[o + 2] * ia) // 255
        o += 3


def ellipse(cx, cy, rx, ry, rgb, a=255):
    """Filled ellipse with 1px edge anti-aliasing."""
    y0 = max(0, int(math.floor(cy - ry)))
    y1 = min(H - 1, int(math.ceil(cy + ry)))
    for y in range(y0, y1 + 1):
        t = (y + 0.5 - cy) / ry
        if abs(t) >= 1.0:
            continue
        dx = rx * math.sqrt(1.0 - t * t)
        lo_f, hi_f = cx - dx, cx + dx
        lo = int(math.ceil(lo_f))
        hi = int(math.floor(hi_f))
        if hi - 1 >= lo:
            span(y, lo, hi - 1, rgb, a)
        if lo_f < lo:
            span(y, lo - 1, lo - 1, rgb, int(a * (lo - lo_f)))
        if hi_f > hi:
            span(y, hi, hi, rgb, int(a * (hi_f - hi)))


def blob(cx, cy, rx, ry, rot_deg, rgb, a=255, n=28):
    """Filled rotated ellipse, as a polygon (used for paws, wings, ears)."""
    rot = math.radians(rot_deg)
    cr, sr = math.cos(rot), math.sin(rot)
    pts = []
    for i in range(n):
        t = 2.0 * math.pi * i / n
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
    poly(pts, rgb, a)


def poly(pts, rgb, a=255):
    """Filled polygon (scanline)."""
    ys = [p[1] for p in pts]
    y0 = max(0, int(math.floor(min(ys))))
    y1 = min(H - 1, int(math.ceil(max(ys))))
    n = len(pts)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x0, y0p = pts[i]
            x1, y1p = pts[(i + 1) % n]
            if (y0p <= yc < y1p) or (y1p <= yc < y0p):
                t = (yc - y0p) / (y1p - y0p)
                xs.append(x0 + t * (x1 - x0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(y, xs[i], xs[i + 1], rgb, a)


def quad_line(x0, y0, x1, y1, w, rgb, a=255):
    """Thick line as a quad (whiskers, mouth, antennae, stems)."""
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L * w / 2.0, dx / L * w / 2.0
    poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
          (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], rgb, a)


def glow(cx, cy, r, rgb, a_max, layers=14):
    """Soft radial glow: concentric discs, large+faint to small+strong."""
    for k in range(layers, 0, -1):
        f = k / layers
        ellipse(cx, cy, r * f, r * f, rgb, int(a_max * (1.0 - f) * (1.0 - f) + a_max * 0.06))


def vgrad(stops):
    """Vertical gradient; stops = [(y_frac, (r,g,b)), ...] sorted by y."""
    for y in range(H):
        f = y / (H - 1)
        for i in range(len(stops) - 1):
            f0, c0 = stops[i]
            f1, c1 = stops[i + 1]
            if f0 <= f <= f1:
                t = 0.0 if f1 == f0 else (f - f0) / (f1 - f0)
                rgb = (int(c0[0] + (c1[0] - c0[0]) * t),
                       int(c0[1] + (c1[1] - c0[1]) * t),
                       int(c0[2] + (c1[2] - c0[2]) * t))
                break
        else:
            rgb = stops[-1][1]
        o = y * W * 3
        fb[o:o + W * 3] = bytes(rgb) * W


# ------------------------------------------------------------------- palette
CREAM = (255, 243, 224)
FUR = (246, 165, 92)        # warm orange tabby
FUR_DARK = (224, 123, 57)   # stripe orange
FUR_DEEP = (196, 96, 38)
PINK = (247, 168, 184)
PINK_DEEP = (242, 140, 160)
BROWN = (122, 74, 33)       # soft outline brown
DARK = (43, 26, 18)         # pupils
AMBER = (201, 123, 45)
AMBER_LT = (232, 163, 61)
AMBER_DK = (166, 94, 28)
LEAF = (139, 178, 120)
LEAF_DK = (110, 150, 96)
SKY_TOP = (255, 243, 226)
SKY_MID = (255, 227, 199)
SKY_BOT = (255, 205, 176)


# ------------------------------------------------------------------- scene
def draw_background():
    vgrad([(0.0, SKY_TOP), (0.55, SKY_MID), (1.0, SKY_BOT)])
    # morning sun glow, upper left
    glow(185, 150, 260, (255, 236, 180), 150)
    glow(185, 150, 130, (255, 244, 205), 170)
    # soft bokeh
    for (x, y, r, c, a) in [
            (880, 120, 46, (255, 255, 255), 60),
            (120, 420, 60, (255, 214, 190), 55),
            (930, 480, 38, (255, 255, 255), 55),
            (70, 700, 44, (255, 190, 170), 50),
            (900, 700, 52, (255, 220, 200), 50),
            (300, 90, 26, (255, 255, 255), 70),
            (640, 80, 30, (255, 230, 210), 60)]:
        glow(x, y, r, c, a, layers=8)
    # grassy ground
    for y in range(868, H):
        t = (y - 868) / (H - 868)
        g = (int(150 + (120 - 150) * t), int(188 + (160 - 188) * t),
             int(128 + (104 - 128) * t))
        o = y * W * 3
        fb[o:o + W * 3] = bytes(g) * W
    ellipse(512, 872, 620, 26, (168, 200, 140), 160)  # soft hill lip


def draw_grass_and_flowers():
    # grass blades
    blades = [(150, 985), (330, 995), (700, 965), (860, 990), (60, 1005)]
    for (x, y) in blades:
        poly([(x - 6, y), (x - 2, y - 34), (x + 3, y - 16),
              (x + 7, y - 38), (x + 9, y)], LEAF, 210)
    # tiny daisies
    for (x, y, s) in [(205, 962, 11), (845, 948, 12), (120, 905, 9),
                      (925, 1000, 10), (420, 1005, 9)]:
        for k in range(5):
            ang = 2 * math.pi * k / 5 - math.pi / 2
            ellipse(x + int(s * 0.9 * math.cos(ang)),
                    y + int(s * 0.9 * math.sin(ang)), s * 0.55, s * 0.55,
                    (255, 255, 255), 255)
        ellipse(x, y, s * 0.45, s * 0.45, (255, 196, 66), 255)


def draw_butterfly():
    cx, cy = 812, 182
    # wings (upper + lower, each side), warm orange with dark rim
    blob(cx - 52, cy - 34, 56, 40, -28, (255, 159, 67), 255)
    blob(cx + 52, cy - 34, 56, 40, 28, (255, 159, 67), 255)
    blob(cx - 44, cy + 34, 42, 30, 24, (255, 183, 102), 255)
    blob(cx + 44, cy + 34, 42, 30, -24, (255, 183, 102), 255)
    # wing spots
    ellipse(cx - 58, cy - 40, 13, 16, (255, 255, 255), 220)
    ellipse(cx + 58, cy - 40, 13, 16, (255, 255, 255), 220)
    ellipse(cx - 46, cy + 38, 9, 11, (224, 123, 57), 230)
    ellipse(cx + 46, cy + 38, 9, 11, (224, 123, 57), 230)
    # body + antennae
    blob(cx, cy, 9, 34, 0, (90, 52, 30), 255)
    quad_line(cx - 4, cy - 30, cx - 22, cy - 62, 4, (90, 52, 30), 255)
    quad_line(cx + 4, cy - 30, cx + 22, cy - 62, 4, (90, 52, 30), 255)
    ellipse(cx - 24, cy - 64, 5, 5, (90, 52, 30), 255)
    ellipse(cx + 24, cy - 64, 5, 5, (90, 52, 30), 255)


def draw_kitten():
    # ---- soft ground shadow
    glow(512, 962, 250, (120, 70, 40), 70, layers=10)
    # ---- tail curling on the right, tip up
    tail_pts = [(716, 884, 52), (772, 872, 50), (822, 838, 46),
                (852, 792, 42), (858, 742, 36), (838, 700, 30)]
    for (x, y, r) in tail_pts:
        ellipse(x, y, r, r, FUR, 255)
    for (x, y, r) in [(800, 858, 46), (848, 786, 40), (852, 726, 32)]:
        ellipse(x, y, r * 0.55, r * 0.32, FUR_DARK, 235)
    ellipse(838, 700, 30, 30, CREAM, 255)  # pale tail tip
    # ---- body (sitting)
    ellipse(512, 812, 218, 172, FUR, 255)
    ellipse(512, 836, 168, 138, CREAM, 255)  # cream chest/belly
    # haunches
    ellipse(330, 880, 92, 78, FUR, 255)
    ellipse(694, 880, 92, 78, FUR, 255)
    ellipse(330, 888, 62, 52, CREAM, 255)
    ellipse(694, 888, 62, 52, CREAM, 255)
    # body side stripes
    for (x, y, rot) in [(330, 760, -24), (694, 760, 24), (316, 820, -14),
                        (708, 820, 14)]:
        blob(x, y, 34, 10, rot, FUR_DARK, 215)
    # ---- ears (behind head)
    poly([(322, 340), (352, 168), (474, 268)], FUR, 255)
    poly([(702, 340), (672, 168), (550, 268)], FUR, 255)
    poly([(352, 312), (368, 208), (440, 268)], PINK, 255)
    poly([(672, 312), (656, 208), (584, 268)], PINK, 255)
    # ---- head (big, dominant)
    ellipse(512, 472, 218, 208, FUR, 255)
    # forehead stripes
    blob(452, 292, 40, 11, -14, FUR_DARK, 225)
    blob(512, 282, 42, 11, 0, FUR_DARK, 225)
    blob(572, 292, 40, 11, 14, FUR_DARK, 225)
    # cheek stripes
    blob(330, 520, 30, 9, -30, FUR_DARK, 200)
    blob(694, 520, 30, 9, 30, FUR_DARK, 200)
    # cream muzzle
    ellipse(512, 588, 118, 78, CREAM, 255)
    # blush
    glow(362, 566, 42, PINK, 90, layers=6)
    glow(662, 566, 42, PINK, 90, layers=6)
    # ---- eyes: big, glossy, gazing up-right at the butterfly
    for (ex, ey, tilt) in [(428, 462, -8), (596, 462, 8)]:
        ellipse(ex, ey, 58, 68, (255, 255, 255), 255)          # white
        ellipse(ex, ey, 52, 62, AMBER, 255)                    # iris
        ellipse(ex, ey + 16, 50, 46, AMBER_DK, 235)            # iris shade
        ellipse(ex, ey - 14, 46, 34, AMBER_LT, 235)            # iris light
        blob(ex + 9, ey - 9, 19, 44, tilt, DARK, 255)          # pupil
        ellipse(ex - 17, ey - 24, 15, 17, (255, 255, 255), 255)  # highlight
        ellipse(ex + 14, ey + 20, 6, 7, (255, 255, 255), 235)   # sparkle
    # ---- nose, mouth, whiskers
    poly([(492, 552), (532, 552), (512, 574)], PINK_DEEP, 255)
    ellipse(512, 554, 12, 6, (255, 255, 255), 160)
    quad_line(512, 574, 512, 590, 5, (138, 75, 42), 255)
    quad_line(512, 590, 498, 602, 5, (138, 75, 42), 255)
    quad_line(498, 602, 484, 598, 5, (138, 75, 42), 255)
    quad_line(512, 590, 526, 602, 5, (138, 75, 42), 255)
    quad_line(526, 602, 540, 598, 5, (138, 75, 42), 255)
    for (sx, sy, ex, ey) in [
            (400, 566, 268, 540), (402, 586, 276, 580), (404, 606, 288, 622),
            (624, 566, 756, 540), (622, 586, 748, 580), (620, 606, 736, 622)]:
        quad_line(sx, sy, ex, ey, 4, (255, 250, 240), 220)
    # ---- raised front paws reaching up beside the face (drawn last,
    # in front of the head, so the "reaching for the butterfly" reads)
    for (px, py, rot) in [(342, 556, -24), (682, 556, 24)]:
        blob(px, py, 58, 88, rot, FUR, 255)
        ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        cxp, cyp = px - 6 * sa, py - 6 * ca  # paw pad centre, toward top
        ellipse(int(cxp), int(cyp), 40, 52, CREAM, 255)
        for (dx, dy) in [(-19, -38), (0, -44), (19, -38)]:
            bx = cxp + dx * ca - dy * sa
            by = cyp + dx * sa + dy * ca
            ellipse(int(bx), int(by), 8, 10, PINK_DEEP, 255)
        ellipse(int(cxp), int(cyp - 18), 13, 9, PINK, 255)  # main pad


# ------------------------------------------------------------------- png out
def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none
        o = y * W * 3
        raw += fb[o:o + W * 3]
    data = zlib.compress(bytes(raw), 9)
    png = (b"\x89PNG\r\n\x1a\n"
           + _chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + _chunk(b"IDAT", data)
           + _chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def _chunk(tag, payload):
    c = struct.pack(">I", len(payload)) + tag + payload
    return c + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)


def main():
    draw_background()
    draw_butterfly()
    draw_kitten()
    draw_grass_and_flowers()
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
    except OSError:
        out = "entry.png"
    try:
        n = write_png(out)
    except OSError:
        out = "entry.png"
        n = write_png(out)
    print(f"wrote {out} {n} bytes (1024x1024)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

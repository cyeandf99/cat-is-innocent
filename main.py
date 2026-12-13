#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

Pure-stdlib procedural illustration. A smug, haloed orange cat sits upright
with one paw raised as if swearing innocence -- the raised paw is dipped in
teal paint, and a trail of teal pawprints leads from the tipped paint can
straight to the cat. Rendered at 2x with a tiny scanline rasterizer, then
box-downsampled (SWAR byte averaging) for clean anti-aliased edges.
"""
import math
import os
import struct
import sys
import zlib

S = 2                 # supersample factor
W = 1024 * S
H = 1024 * S

# palette (bold flat, high contrast at thumbnail size)
INK = (58, 36, 24)        # warm dark brown outlines
WALL = (255, 241, 214)    # cream
WALL_SHADE = (250, 226, 190)
FLOOR = (232, 184, 125)   # warm tan
FLOOR_LINE = (205, 152, 96)
BASEBOARD = (255, 252, 244)
ORANGE = (245, 146, 44)
ORANGE_DARK = (217, 111, 26)
CREAM = (255, 246, 230)
PINK = (244, 141, 160)
BLUSH = (250, 178, 165)
TEAL = (0, 158, 168)      # the paint: the one clue colour
TEAL_DARK = (0, 122, 134)
TEAL_LIGHT = (64, 196, 204)
GOLD = (250, 197, 49)
SILVER = (196, 203, 209)
SILVER_DARK = (141, 152, 161)
SKY = (168, 224, 238)
WHITE = (255, 255, 255)
EYE_GREEN = (46, 139, 87)


class Canvas:
    def __init__(self):
        self.buf = bytearray(W * H * 3)

    def _span(self, y, x0, x1, col):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W, x1)
        if x1 <= x0:
            return
        i = (y * W + x0) * 3
        self.buf[i:i + (x1 - x0) * 3] = bytes(col) * (x1 - x0)

    def rect(self, x, y, w, h, col):
        x0, x1 = int(x * S), int((x + w) * S)
        for yy in range(int(y * S), int((y + h) * S)):
            self._span(yy, x0, x1, col)

    def rrect(self, x, y, w, h, r, col):
        self.rect(x + r, y, w - 2 * r, h, col)
        self.rect(x, y + r, w, h - 2 * r, col)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.ellipse(cx, cy, r, r, col)

    def ellipse(self, cx, cy, rx, ry, col, rot=0.0):
        if rot:
            pts = []
            ca, sa = math.cos(rot), math.sin(rot)
            for i in range(40):
                t = 2 * math.pi * i / 40
                ex, ey = rx * math.cos(t), ry * math.sin(t)
                pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
            self.poly(pts, col)
            return
        cy_d, ry_d = cy * S, ry * S
        for yy in range(int(cy_d - ry_d), int(cy_d + ry_d) + 1):
            t = (yy + 0.5 - cy_d) / ry_d
            if -1.0 <= t <= 1.0:
                dx = rx * S * math.sqrt(1.0 - t * t)
                self._span(yy, int(cx * S - dx), int(cx * S + dx), col)

    def poly(self, pts, col):
        pts = [(x * S, y * S) for x, y in pts]
        ys = [p[1] for p in pts]
        n = len(pts)
        for yy in range(max(0, int(min(ys))), min(H, int(max(ys)) + 1)):
            yc = yy + 0.5
            xs = []
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= yc < y1) or (y1 <= yc < y0):
                    xs.append(x0 + (yc - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, int(xs[i]), int(xs[i + 1]), col)

    def line(self, p1, p2, width, col):
        """Thick round-capped segment."""
        (x1, y1), (x2, y2) = p1, p2
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                   (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col)
        self.ellipse(x1, y1, width / 2, width / 2, col)
        self.ellipse(x2, y2, width / 2, width / 2, col)

    def outline_line(self, p1, p2, width, col, ink=INK, ow=7):
        self.line(p1, p2, width + 2 * ow, ink)
        self.line(p1, p2, width, col)

    def curve(self, pts, width, col):
        """Thick polyline through points (Catmull-Rom smoothed)."""
        pts = [pts[0]] + list(pts) + [pts[-1]]
        path = []
        for i in range(len(pts) - 3):
            p0, p1, p2, p3 = pts[i:i + 4]
            steps = max(4, int(math.hypot(p2[0] - p1[0], p2[1] - p1[1]) / 6))
            for j in range(steps):
                t = j / steps
                t2, t3 = t * t, t * t * t
                path.append(tuple(
                    0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t +
                           (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2 +
                           (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                    for k in (0, 1)))
        path.append(pts[-2])
        r = width / 2
        for x, y in path:
            self.ellipse(x, y, r, r, col)
        return path

    def outline_curve(self, pts, width, col, ink=INK, ow=7):
        self.curve(pts, width + 2 * ow, ink)
        self.curve(pts, width, col)

    def blob(self, cx, cy, rx, ry, col, wobble=0.16, seed=0.0):
        pts = []
        for i in range(48):
            t = 2 * math.pi * i / 48
            k = 1 + wobble * math.sin(3 * t + seed) + 0.6 * wobble * math.sin(5 * t + seed * 2)
            pts.append((cx + rx * k * math.cos(t), cy + ry * k * math.sin(t)))
        self.poly(pts, col)


def pawprint(cv, cx, cy, scale, rot, col=TEAL, squash=1.0):
    """One bold pawprint: main pad + four toes, rotated as a group."""
    ca, sa = math.cos(rot), math.sin(rot)

    def place(dx, dy, rx, ry, r):
        x = cx + (dx * ca - dy * sa) * scale
        y = cy + (dx * sa + dy * ca) * scale * squash
        cv.ellipse(x, y, rx * scale, ry * scale * squash, col, rot + r)

    place(0, 14, 27, 25, 0)                       # main pad
    for dx, dy, r in ((-37, -16, -0.5), (-13, -30, -0.15),
                      (13, -30, 0.15), (37, -16, 0.5)):
        place(dx, dy, 13, 17, r)                  # toes


def draw():
    cv = Canvas()

    # ---- room -------------------------------------------------------------
    cv.rect(0, 0, 1024, 664, WALL)
    cv.rect(0, 664, 1024, 360, FLOOR)
    for i, y in enumerate(range(730, 1024, 74)):          # floor planks
        cv.rect(0, y, 1024, 5, FLOOR_LINE)
        for x in range((i % 2) * 220 + 120, 1024, 440):   # plank seams
            cv.rect(x, y - 69, 5, 69, FLOOR_LINE)
    cv.rect(0, 640, 1024, 26, BASEBOARD)
    cv.rect(0, 640, 1024, 5, WALL_SHADE)

    # window, top left
    cv.rrect(64, 64, 272, 330, 14, INK)
    cv.rrect(78, 78, 244, 302, 8, SKY)
    cv.ellipse(258, 150, 40, 40, GOLD)                    # sun
    cv.blob(160, 150, 46, 22, WHITE, 0.25, 1.0)           # clouds
    cv.blob(196, 138, 44, 20, WHITE, 0.25, 3.0)
    cv.blob(150, 300, 48, 22, WHITE, 0.25, 5.0)
    cv.rect(192, 78, 14, 302, INK)
    cv.rect(78, 222, 244, 14, INK)
    cv.rrect(48, 390, 304, 20, 8, INK)                    # sill


    # ---- the crime scene: tipped paint can + spill ------------------------
    cv.ellipse(210, 916, 150, 26, (214, 162, 104))       # soft shadow
    # can lying on its side, mouth facing right
    cv.rrect(96, 726, 196, 178, 26, INK)
    cv.rrect(104, 734, 180, 162, 20, SILVER)
    cv.rect(104, 782, 180, 66, TEAL)                      # label band
    cv.rect(104, 782, 180, 10, TEAL_DARK)
    pawprint(cv, 194, 812, 0.52, 0.0, WHITE)              # label paw
    cv.ellipse(284, 815, 30, 89, INK)                     # rim
    cv.ellipse(284, 815, 22, 79, SILVER_DARK)
    cv.ellipse(284, 815, 15, 68, TEAL)                    # paint inside mouth
    cv.ellipse(108, 815, 14, 81, SILVER_DARK)             # base end shading
    # handle flopped on the floor
    cv.curve([(120, 742), (96, 690), (150, 664), (206, 692)], 9, SILVER_DARK)
    # paint dripping from the mouth into the puddle
    cv.blob(352, 900, 118, 40, TEAL, 0.22, 0.7)
    cv.blob(330, 888, 74, 28, TEAL_LIGHT, 0.2, 2.1)
    for x, y, r in ((452, 928, 13), (486, 884, 9), (300, 948, 10), (416, 952, 8)):
        cv.ellipse(x, y, r, r * 0.62, TEAL)              # splatter

    # ---- pawprint trail: puddle -> cat ------------------------------------
    pawprint(cv, 440, 836, 0.95, 0.42, squash=0.85)

    # ---- the cat ------------------------------------------------------------
    cx = 712
    cv.ellipse(cx + 16, 946, 238, 40, (214, 162, 104))   # shadow

    # tail curling round the right side to the front
    tail = [(852, 790), (928, 856), (918, 938), (812, 972), (706, 962)]
    cv.outline_curve(tail, 62, ORANGE)
    for p1, p2 in (((908, 884), (872, 902)), ((884, 940), (848, 922))):             # tail stripes
        cv.line(p1, p2, 17, ORANGE_DARK)

    # sitting pear-shaped body
    body = []
    for i in range(49):
        t = 2 * math.pi * i / 48
        rx = 196 + 34 * max(0.0, math.sin(t))             # wider at the base
        body.append((cx + rx * math.cos(t), 716 + 238 * math.sin(t)))
    cv.poly([(x + (7 if x > cx else -7), y + (7 if y > 716 else -7))
             for x, y in body], INK)
    cv.poly(body, ORANGE)
    # haunches
    for hx in (cx - 152, cx + 152):
        cv.ellipse(hx, 862, 74, 94, INK)
        cv.ellipse(hx, 862, 66, 86, ORANGE)
        cv.line((hx - 34, 806), (hx + 6, 842), 15, ORANGE_DARK)  # haunch stripe
    # white chest
    cv.ellipse(cx, 742, 104, 168, CREAM)
    cv.ellipse(cx, 600, 84, 74, CREAM)

    # planted front leg (viewer right)
    cv.outline_line((cx + 88, 700), (cx + 96, 896), 74, ORANGE)
    cv.ellipse(cx + 98, 916, 56, 34, INK)
    cv.ellipse(cx + 98, 916, 48, 27, ORANGE)
    for dx in (-18, 4, 26):                               # toe lines
        cv.line((cx + 98 + dx, 900), (cx + 98 + dx, 926), 6, INK)

    # raised front leg (viewer left) -- the sworn-innocent paw, dipped in paint
    cv.outline_line((cx - 118, 668), (cx - 212, 566), 76, ORANGE)
    px, py = cx - 228, 540
    cv.ellipse(px, py, 70, 70, INK)
    cv.ellipse(px, py, 62, 62, ORANGE)
    # teal paint covering the pad and toes of the raised paw
    cv.ellipse(px, py + 16, 34, 27, TEAL)
    for dx, dy in ((-38, -22), (-14, -36), (12, -36), (36, -20)):
        cv.ellipse(px + dx, py + dy, 13, 17, TEAL)
    cv.line((px - 8, py + 40), (px - 10, py + 66), 13, TEAL)   # a drip
    cv.ellipse(px - 10, py + 74, 9, 12, TEAL)

    # ears
    for ex, flip in ((cx - 138, -1), (cx + 138, 1)):
        cv.poly([(ex - 62 * flip, 268), (ex + 30 * flip, 118),
                 (ex + 74 * flip, 252)], INK)
        cv.poly([(ex - 48 * flip, 258), (ex + 28 * flip, 140),
                 (ex + 60 * flip, 244)], ORANGE)
        cv.poly([(ex - 26 * flip, 244), (ex + 26 * flip, 168),
                 (ex + 42 * flip, 234)], PINK)

    # head
    cv.ellipse(cx, 372, 192, 176, INK)
    cv.ellipse(cx, 372, 184, 168, ORANGE)
    # forehead stripes
    for dx, tilt in ((-58, -14), (0, 0), (58, 14)):
        cv.line((cx + dx, 222), (cx + dx + tilt, 272), 17, ORANGE_DARK)
    # cheek stripes
    for sgn in (-1, 1):
        cv.line((cx + sgn * 172, 420), (cx + sgn * 128, 432), 14, ORANGE_DARK)
        cv.line((cx + sgn * 166, 462), (cx + sgn * 126, 462), 14, ORANGE_DARK)

    # muzzle
    cv.ellipse(cx, 474, 96, 62, CREAM)
    cv.ellipse(cx - 118, 462, 34, 22, BLUSH)              # blush
    cv.ellipse(cx + 118, 462, 34, 22, BLUSH)
    # nose + tiny innocent mouth
    cv.poly([(cx - 22, 448), (cx + 22, 448), (cx, 472)], INK)
    cv.poly([(cx - 16, 451), (cx + 16, 451), (cx, 468)], PINK)
    cv.curve([(cx, 472), (cx - 4, 490), (cx - 26, 494), (cx - 38, 484)], 7, INK)
    cv.curve([(cx, 472), (cx + 4, 490), (cx + 26, 494), (cx + 38, 484)], 7, INK)

    # huge guileless eyes, staring straight at the viewer
    for ex in (cx - 82, cx + 82):
        cv.ellipse(ex, 366, 54, 64, INK)
        cv.ellipse(ex, 366, 47, 57, WHITE)
        cv.ellipse(ex, 372, 30, 38, EYE_GREEN)
        cv.ellipse(ex, 372, 17, 26, INK)
        cv.ellipse(ex - 11, 352, 10, 13, WHITE)
        cv.ellipse(ex + 12, 392, 6, 8, WHITE)
        # raised innocent brows
        cv.curve([(ex - 42, 276), (ex - 8, 258), (ex + 34, 264)], 10, INK)

    # whiskers
    for sgn in (-1, 1):
        for dy, tilt in ((-16, -26), (2, -4), (20, 20)):
            cv.line((cx + sgn * 66, 462 + dy),
                    (cx + sgn * 178, 462 + dy + tilt), 6, (255, 255, 255))

    # tilted halo, because of course
    hx, hy, tilt = cx + 6, 128, -0.10
    ring = []
    for i in range(65):
        t = 2 * math.pi * i / 64
        ex, ey = 138 * math.cos(t), 32 * math.sin(t)
        ring.append((hx + ex * math.cos(tilt) - ey * math.sin(tilt),
                     hy + ex * math.sin(tilt) + ey * math.cos(tilt)))
    cv.curve(ring, 21, INK)
    cv.curve(ring, 13, GOLD)
    for sx, sy, r in ((hx - 196, 96, 13), (hx + 204, 150, 10), (hx + 168, 62, 8)):
        cv.poly([(sx, sy - r), (sx + r * 0.32, sy - r * 0.32), (sx + r, sy),
                 (sx + r * 0.32, sy + r * 0.32), (sx, sy + r),
                 (sx - r * 0.32, sy + r * 0.32), (sx - r, sy),
                 (sx - r * 0.32, sy - r * 0.32)], GOLD)  # sparkles

    # foreground pawprints, in front of the cat: the trail ends at its feet
    pawprint(cv, 558, 966, 1.02, 0.5, squash=0.75)
    pawprint(cv, 700, 960, 0.96, 0.38, squash=0.75)

    return cv.buf


def _avg_bytes(a, b):
    """Per-byte floor average of two equal-length bytes, SWAR via big ints."""
    x = int.from_bytes(a, "big")
    y = int.from_bytes(b, "big")
    mask = int.from_bytes(b"\x7f" * len(a), "big")
    return ((x & y) + (((x ^ y) >> 1) & mask)).to_bytes(len(a), "big")


def downsample(buf):
    """2048x2048 RGB -> 1024x1024 RGB by 2x2 box average."""
    out = bytearray(1024 * 1024 * 3)
    row = W * 3
    for y in range(1024):
        top = bytes(buf[2 * y * row:(2 * y + 1) * row])
        bot = bytes(buf[(2 * y + 1) * row:(2 * y + 2) * row])
        line = bytearray(1024 * 3)
        for ch in range(3):
            avg = _avg_bytes(_avg_bytes(top[ch::6], top[ch + 3::6]),
                             _avg_bytes(bot[ch::6], bot[ch + 3::6]))
            line[ch::3] = avg
        out[y * 3072:(y + 1) * 3072] = line
    return bytes(out)


def png_bytes(rgb, size=1024):
    raw = bytearray()
    stride = size * 3
    for y in range(size):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    data = png_bytes(downsample(draw()))
    if len(sys.argv) > 1:
        target = sys.argv[1]
    elif os.environ.get("MAKEFUN_OUTPUT_DIR"):
        target = os.path.join(os.environ["MAKEFUN_OUTPUT_DIR"], "entry.png")
    else:
        target = "/output/entry.png"
    try:
        os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
        with open(target, "wb") as fh:
            fh.write(data)
    except OSError:
        fallback = os.path.join("out", "entry.png")
        os.makedirs("out", exist_ok=True)
        with open(fallback, "wb") as fh:
            fh.write(data)


if __name__ == "__main__":
    main()

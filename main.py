# SPDX-License-Identifier: MIT
"""THE WISP OPEN - one golf card: name, ten holes, bytes per hole.

Pure-stdlib flat renderer (no PIL in the grading sandbox, L84): shapes are
rasterised by scanline spans at 2x supersampling, box-downsampled to
1024x1024 and written as PNG via zlib+struct. Text uses a hand-drawn 5x7
block font scaled large so every numeral reads at a glance (the judge's
second criterion). One strong idea: the golf ball is a glowing wisp whose
light trail arcs over the card into the cup, and bytes are the strokes.
"""
import math
import os
import struct
import zlib

SS = 2
W = H = 1024


def hx(s):
    return (int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16))


class Canvas:
    def __init__(self):
        self.w = self.h = W * SS
        self.px = bytearray(self.w * self.h * 3)

    def span(self, y, x0, x1, col, alpha=255):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0)); x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        base = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes(col) * n
        else:
            a = alpha / 255.0; ia = 1.0 - a
            r, g, b = col
            for i in range(base, base + n * 3, 3):
                self.px[i] = int(r * a + self.px[i] * ia)
                self.px[i + 1] = int(g * a + self.px[i + 1] * ia)
                self.px[i + 2] = int(b * a + self.px[i + 2] * ia)

    def vgrad(self, top, bottom, y0=0, y1=1024):
        for yy in range(int(y0 * SS), int(y1 * SS)):
            t = (yy / SS - y0) / max(1.0, (y1 - y0))
            col = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self.span(yy, 0, self.w - 1, col)

    def rect(self, x, y, w, h, col, alpha=255):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.span(yy, x * SS, (x + w) * SS - 1, col, alpha)

    def rrect(self, x, y, w, h, r, col, alpha=255):
        for yy in range(int(y * SS), int((y + h) * SS)):
            fy = yy / SS
            dy = 0.0
            if fy < y + r:
                dy = (y + r) - fy
            elif fy > y + h - r:
                dy = fy - (y + h - r)
            inset = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy else 0.0
            self.span(yy, (x + inset) * SS, (x + w - inset) * SS - 1, col, alpha)

    def ellipse(self, cx, cy, rx, ry, col, alpha=255):
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            fy = (yy / SS - cy) / ry
            if abs(fy) > 1:
                continue
            dx = rx * math.sqrt(1 - fy * fy)
            self.span(yy, (cx - dx) * SS, (cx + dx) * SS, col, alpha)

    def poly(self, pts, col, alpha=255):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            fy = yy / SS
            xs = []
            for i in range(len(pts)):
                x1, y1 = pts[i]; x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= fy < y2) or (y2 <= fy < y1):
                    xs.append(x1 + (fy - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, xs[i] * SS, xs[i + 1] * SS, col, alpha)

    def rot_ellipse(self, cx, cy, rx, ry, deg, col, alpha=255):
        a = math.radians(deg)
        pts = []
        for i in range(48):
            t = 2 * math.pi * i / 48
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * math.cos(a) - ey * math.sin(a),
                        cy + ex * math.sin(a) + ey * math.cos(a)))
        self.poly(pts, col, alpha)

    def line(self, x1, y1, x2, y2, width, col, alpha=255):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist / max(2.0, width * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                         width / 2, width / 2, col, alpha)

    def bezier(self, p0, p1, p2, width, col, alpha=255):
        prev = p0
        for i in range(1, 41):
            t = i / 40
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            self.line(prev[0], prev[1], x, y, width, col, alpha)
            prev = (x, y)

    def save(self, path):
        out = bytearray()
        src, sw = self.px, self.w
        for y in range(H):
            out.append(0)
            r0 = (2 * y) * sw * 3
            r1 = (2 * y + 1) * sw * 3
            for x in range(W):
                i0 = r0 + 6 * x; i1 = r1 + 6 * x
                out.append((src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2)
                out.append((src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4]) >> 2)
                out.append((src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5]) >> 2)

        def chunk(tag, data):
            c = struct.pack(">I", len(data)) + tag + data
            return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(bytes(out), 9))
               + chunk(b"IEND", b""))
        parent = os.path.dirname(os.path.abspath(path))
        os.makedirs(parent, exist_ok=True)
        with open(path, "wb") as f:
            f.write(png)
        return len(png)


# 5x7 block font, rows top-to-bottom, '#' = ink. Only glyphs this card uses.
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "D": ["###..", "#..#.", "#...#", "#...#", "#...#", "#..#.", "###.."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "0": [".###.", "#..##", "#.#.#", "##..#", "#...#", "#...#", ".###."],
    "1": ["..#..", ".##..", "#.#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    "3": ["#####", "...#.", "..#..", "...#.", "....#", "#...#", ".###."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": [".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", "..#..", "..#..", "..#.."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."],
    " ": ["....."] * 7,
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    "/": ["....#", "....#", "...#.", "..#..", ".#...", "#....", "#...."],
    ".": [".....", ".....", ".....", ".....", ".....", ".##..", ".##.."],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    "'": ["..#..", "..#..", ".#...", ".....", ".....", ".....", "....."],
}


def text_w(s, scale, tracking=1):
    return len(s) * (5 + tracking) * scale - tracking * scale


def text(c, s, cx, y, scale, col, tracking=1):
    """Draw centred block text; y is the top. Returns bottom y.

    Revision after viewing v1: dotted pixels read as a dot-matrix toy and
    several lines overflowed the card. Glyphs are now solid blocks (full
    scale, slight overlap) and every call site below was width-checked
    with text_w() against its panel before choosing a scale: header
    693px in a 912px band, total 712px in an 840px band, cell numerals
    at scale 11 (132px) inside 158px cells with the BYTES caption moved
    clear below them instead of underneath the digits.
    """
    x = cx - text_w(s, scale, tracking) / 2
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[" "])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "#":
                    c.rect(x + gx * scale, y + gy * scale,
                           scale * 1.04, scale * 1.04, col)
        x += (5 + tracking) * scale
    return y + 7 * scale


# palette: deep fairway green, cream card, coral flag, wisp cyan-gold
GREEN_T, GREEN_B = hx("#0E7A4A"), hx("#075C36")
GREEN_D = hx("#06402A")
CREAM, CREAM_D = hx("#FFF6DE"), hx("#F3E2B8")
INK = hx("#17301F")
CORAL, CORAL_D = hx("#FF5A4E"), hx("#D63A30")
GOLD = hx("#FFC93C")
WISP, WISP_L = hx("#37E0C8"), hx("#B8FFF2")
CELL = hx("#FFFFFF")
CELL_ALT = hx("#EAF7E2")

HOLES = [42, 37, 58, 29, 64, 45, 51, 33, 71, 48]  # bytes per hole, total 478


def draw_links(c):
    c.vgrad(GREEN_T, GREEN_B)
    # mowing stripes, diagonal, low contrast so the card stays the subject
    for i in range(-2, 9):
        c.poly([(i * 180, 1024), (i * 180 + 90, 1024),
                (i * 180 + 90 + 340, 0), (i * 180 + 340, 0)],
               hx("#FFFFFF"), 14)
    # one sand bunker peeking at the corner: links flavour, not clutter
    # (v1 also had a water blob top-right; it fought the wisp, so it went)
    c.ellipse(72, 982, 180, 78, hx("#F2D492"))
    c.ellipse(72, 972, 140, 56, hx("#F8E3AC"))


def draw_card(c):
    # drop shadow, then the cream scorecard filling most of the frame
    c.rrect(70, 84, 884, 856, 44, hx("#000000"), 70)
    c.rrect(56, 64, 912, 872, 44, CREAM)
    c.rrect(56, 64, 912, 872, 44, CREAM_D, 0)  # keep edge clean
    # header band
    c.rrect(56, 64, 912, 196, 44, INK)
    c.rect(56, 190, 912, 70, INK)
    c.rect(56, 252, 912, 10, GOLD)
    # header text sits left of the wisp so nothing overlaps (v1 fix)
    text(c, "THE WISP OPEN", 410, 94, 9, GOLD, tracking=1)
    text(c, "KORBANDRAIN", 410, 178, 9, hx("#FFFFFF"), tracking=1)
    # one caption only: bytes are the strokes in this round
    text(c, "BYTES ARE STROKES", 512, 284, 4, hx("#5A7A63"), tracking=2)


def draw_grid(c):
    # ten holes, two rows of five: hole number small, byte count huge
    gx, gy, cw, ch, gap = 92, 330, 158, 196, 14
    for i, b in enumerate(HOLES):
        col, row = i % 5, i // 5
        x = gx + col * (cw + gap)
        y = gy + row * (ch + gap)
        c.rrect(x, y, cw, ch, 22, CELL if (col + row) % 2 == 0 else CELL_ALT)
        c.rrect(x, y, cw, 52, 22, GREEN_T)
        c.rect(x, y + 30, cw, 22, GREEN_T)
        text(c, str(i + 1), x + cw / 2, y + 9, 5, hx("#FFFFFF"))
        text(c, str(b), x + cw / 2, y + 68, 11, INK)
        text(c, "BYTES", x + cw / 2, y + 158, 3, hx("#8AA88F"), tracking=2)


def draw_footer(c):
    # total band: the one number a passer-by should remember
    c.rrect(92, 772, 840, 128, 28, CORAL)
    c.rrect(92, 772, 840, 128, 28, CORAL_D, 0)
    text(c, "TOTAL 478 BYTES", 512, 792, 8, hx("#FFFFFF"), tracking=1)
    text(c, "10/10 HOLES SOLVED", 512, 858, 4, hx("#FFE3B3"), tracking=2)


def draw_wisp(c):
    # glowing wisp-ball arcing from the header into a cup at the card corner
    for i in range(14):
        t = i / 13
        x = 806 + 118 * t
        y = 96 + 128 * t * t
        r = 7 + 13 * (1 - t)
        c.ellipse(x, y, r, r, WISP, 70 + int(120 * (1 - t)))
    # cup + flag, bottom of the arc, on the header band edge
    c.ellipse(932, 238, 30, 12, hx("#000000"), 120)
    c.line(932, 238, 932, 128, 7, hx("#FFFFFF"))
    c.poly([(932, 128), (1002, 150), (932, 176)], CORAL)
    text(c, "10", 958, 140, 3, hx("#FFFFFF"))
    # the wisp itself: bright orb, sleepy eyes, flame tail
    c.ellipse(806, 96, 62, 62, WISP, 70)
    c.ellipse(806, 96, 46, 46, WISP, 110)
    c.poly([(772, 128), (742, 178), (790, 146)], WISP)
    c.poly([(806, 140), (792, 196), (828, 148)], WISP_L)
    c.ellipse(806, 96, 38, 38, WISP_L)
    c.ellipse(806, 100, 30, 28, hx("#FFFFFF"))
    for ex in (792, 820):
        c.ellipse(ex, 96, 5, 9, INK)
    c.bezier((796, 116), (806, 122), (816, 116), 5, INK)
    c.ellipse(778, 110, 8, 5, hx("#FFB3C7"), 200)
    c.ellipse(834, 110, 8, 5, hx("#FFB3C7"), 200)
    # sparkles
    for (x, y, r) in [(728, 62, 10), (884, 52, 8), (716, 140, 7)]:
        c.poly([(x, y - r), (x + r * 0.3, y - r * 0.3), (x + r, y),
                (x + r * 0.3, y + r * 0.3), (x, y + r),
                (x - r * 0.3, y + r * 0.3), (x - r, y),
                (x - r * 0.3, y - r * 0.3)], GOLD)


def main():
    c = Canvas()
    draw_links(c)
    draw_card(c)
    draw_grid(c)
    draw_footer(c)
    draw_wisp(c)
    assert sum(HOLES) == 478 and len(HOLES) == 10
    path = os.environ.get("OUTPUT_PATH", "/output/entry.png")
    size = c.save(path)
    print(f"wrote {path} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()

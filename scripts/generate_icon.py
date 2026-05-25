"""
Generate resources/icons/icon.png for the github_installer plugin.

Design: 32x32 RGBA
  - Dark blue rounded-square background
  - White GitHub octocat-inspired circle at top (source)
  - Bold white down-arrow (install/download)
  - White box outline at bottom (destination plugin)
"""
import struct
import zlib
from pathlib import Path

W = H = 32

# RGBA tuples
T  = (  0,   0,   0,   0)   # transparent
BG = ( 31,  35,  40, 255)   # #1F2328  GitHub dark surface
AC = ( 47, 129,  82, 255)   # #2F8152  GitHub green accent (border)
WH = (255, 255, 255, 255)   # white
GR = ( 63, 185, 108, 255)   # #3FB96C  bright green (arrow)
DK = ( 13,  17,  23, 255)   # #0D1117  GitHub darkest


def px(pixels, x, y, c):
    if 0 <= x < W and 0 <= y < H:
        pixels[y][x] = c


def filled_rect(pixels, x1, y1, x2, y2, c):
    for y in range(max(0, y1), min(H, y2 + 1)):
        for x in range(max(0, x1), min(W, x2 + 1)):
            pixels[y][x] = c


def filled_circle(pixels, cx, cy, r, c):
    for y in range(H):
        for x in range(W):
            if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                pixels[y][x] = c


def rounded_rect(pixels, x1, y1, x2, y2, r, c):
    for y in range(y1, y2 + 1):
        for x in range(x1, x2 + 1):
            dx = max(x1 + r - x, 0, x - (x2 - r))
            dy = max(y1 + r - y, 0, y - (y2 - r))
            if dx * dx + dy * dy <= r * r:
                if 0 <= x < W and 0 <= y < H:
                    pixels[y][x] = c


def build():
    pixels = [[T] * W for _ in range(H)]

    # ── Background ───────────────────────────────────────────────────────
    rounded_rect(pixels, 0, 0, 31, 31, 6, BG)

    # Subtle green border glow (1-px inset)
    for corner_r, color in [(6, AC), (5, BG)]:
        rounded_rect(pixels, 1, 1, 30, 30, corner_r - 1, color if corner_r == 6 else BG)

    # Re-fill interior so border is just outline
    rounded_rect(pixels, 1, 1, 30, 30, 5, BG)

    # ── GitHub circle (source) ────────────────────────────────────────────
    # Solid white circle  ⬤  at the top (represents "from GitHub")
    filled_circle(pixels, 15, 7, 4, WH)
    # Dark cutout to make it a ring (ring = "source / remote")
    filled_circle(pixels, 15, 7, 2, BG)

    # ── Arrow shaft ──────────────────────────────────────────────────────
    # 4 px wide, connects ring to arrowhead
    filled_rect(pixels, 13, 11, 18, 19, GR)

    # ── Arrowhead (solid triangle, pointing down) ─────────────────────────
    rows = [
        ( 8, 23),  # y=19  widest row (16 px)
        ( 9, 22),
        (10, 21),
        (11, 20),
        (12, 19),
        (13, 18),
        (14, 17),
        (15, 16),  # y=26  tip (2 px)
    ]
    for i, (x1, x2) in enumerate(rows):
        filled_rect(pixels, x1, 19 + i, x2, 19 + i, GR)

    # ── Destination box (installed plugin / package) ──────────────────────
    # Outlined rectangle at the bottom
    bx1, bx2, by1, by2 = 5, 26, 28, 30
    filled_rect(pixels, bx1, by1, bx2, by2, WH)      # filled white …
    filled_rect(pixels, bx1+2, by1+1, bx2-2, by2-1, BG)  # … with dark interior

    return pixels


# ── PNG encoder (pure stdlib) ─────────────────────────────────────────────────

def _chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', crc)


def encode_png(pixels: list) -> bytes:
    ihdr = struct.pack('>IIBBBBB', W, H, 8, 6, 0, 0, 0)  # RGBA, 8-bit
    raw = b''.join(
        b'\x00' + b''.join(bytes(p) for p in row)
        for row in pixels
    )
    return (
        b'\x89PNG\r\n\x1a\n'
        + _chunk(b'IHDR', ihdr)
        + _chunk(b'IDAT', zlib.compress(raw, 9))
        + _chunk(b'IEND', b'')
    )


def main():
    out = Path(__file__).parent.parent / 'github_installer' / 'resources' / 'icons' / 'icon.png'
    out.parent.mkdir(parents=True, exist_ok=True)
    png = encode_png(build())
    out.write_bytes(png)
    print(f'Generated {out}  ({len(png)} bytes, {W}x{H} RGBA)')


if __name__ == '__main__':
    main()

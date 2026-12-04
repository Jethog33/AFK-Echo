"""Main menu pictures, drawn in the same flat "device" style as the console pictures on the
emulator tiles: light plastic bodies, soft shading, a few coloured details. Drawn once with
Pillow at 4x size and scaled down so the edges are smooth. Original artwork."""
import math

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageTk
except Exception:  # pragma: no cover - Pillow is optional
    Image = None

K = 4  # supersampling

BODY = (226, 228, 234)
BODY_DARK = (176, 180, 192)
EDGE = (120, 126, 142)
INK = (46, 50, 62)
SCREEN = (34, 40, 58)
RED, BLUE, GREEN, YELLOW = (226, 72, 72), (64, 128, 232), (70, 186, 120), (240, 190, 60)


def _canvas(size):
    s = size * K
    return Image.new("RGBA", (s, s), (0, 0, 0, 0)), s


def _shadow(img, s, box, radius):
    """A soft drop shadow under the main shape, like the console pictures have."""
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(sh)
    x0, y0, x1, y1 = box
    d.rounded_rectangle((x0 + s * 0.01, y0 + s * 0.035, x1 + s * 0.01, y1 + s * 0.035), radius,
                        fill=(0, 0, 0, 110))
    return Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(s * 0.025)))


def _shade(d, box, radius, top, bottom, outline=EDGE, width=None):
    """A rounded shape lit from above: lighter top, darker lower band, thin outline."""
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, radius, fill=bottom, outline=outline, width=width or K * 2)
    d.rounded_rectangle((x0 + K * 2, y0 + K * 2, x1 - K * 2, y0 + (y1 - y0) * 0.72), max(1, radius - K * 2),
                        fill=top)


def _joystick(size):
    """An old-fashioned joystick: a box-shaped base seen a little from above, a stick with a red ball on
    top, and a round fire button in the base's corner."""
    img, s = _canvas(size)
    cx = s / 2
    # base: top face (a slanted trapezoid) over a front face
    bw, top_y, front_y, bot_y = s * 0.78, s * 0.56, s * 0.7, s * 0.86
    inset = s * 0.07
    x0, x1 = cx - bw / 2, cx + bw / 2
    img = _shadow(img, s, (x0, top_y, x1, bot_y), s * 0.04)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((x0, front_y - s * 0.02, x1, bot_y), s * 0.035, fill=BODY_DARK, outline=EDGE,
                        width=K * 2)
    d.polygon([(x0 + inset, top_y), (x1 - inset, top_y), (x1, front_y), (x0, front_y)], fill=BODY,
              outline=EDGE, width=K * 2)
    d.line((x0 + K * 2, front_y, x1 - K * 2, front_y), fill=EDGE, width=K * 2)
    # little feet / ridge lines on the front
    for i in range(3):
        gy = front_y + (bot_y - front_y) * (0.35 + i * 0.2)
        d.line((cx - bw * 0.18, gy, cx + bw * 0.18, gy), fill=(160, 164, 178), width=K * 2)
    # fire button in the top-left corner of the base
    fx, fy, fr = x0 + bw * 0.2, top_y + (front_y - top_y) * 0.5, s * 0.06
    d.ellipse((fx - fr, fy - fr * 0.55 + s * 0.02, fx + fr, fy + fr * 0.55 + s * 0.02), fill=(150, 40, 40))
    d.ellipse((fx - fr, fy - fr * 0.55, fx + fr, fy + fr * 0.55), fill=RED, outline=INK, width=K)
    d.ellipse((fx - fr * 0.55, fy - fr * 0.35, fx + fr * 0.2, fy - fr * 0.05), fill=(244, 128, 128))
    # stick: a rubber boot on the base, a dark shaft leaning slightly, a red ball on top
    sx, sy = cx + bw * 0.06, top_y + (front_y - top_y) * 0.45
    d.ellipse((sx - s * 0.09, sy - s * 0.035, sx + s * 0.09, sy + s * 0.035), fill=INK)
    d.ellipse((sx - s * 0.06, sy - s * 0.05, sx + s * 0.06, sy + s * 0.015), fill=(70, 74, 88))
    tx, ty = sx + s * 0.05, s * 0.24
    shaft = s * 0.032
    d.polygon([(sx - shaft, sy - s * 0.02), (sx + shaft, sy - s * 0.02), (tx + shaft * 0.8, ty),
               (tx - shaft * 0.8, ty)], fill=INK)
    d.line((sx - shaft * 0.3, sy - s * 0.03, tx - shaft * 0.3, ty + s * 0.01), fill=(96, 100, 116), width=K * 2)
    br = s * 0.105
    d.ellipse((tx - br, ty - br * 1.05, tx + br, ty + br * 0.95), fill=(170, 44, 44), outline=INK, width=K)
    d.ellipse((tx - br * 0.92, ty - br * 1.0, tx + br * 0.8, ty + br * 0.6), fill=RED)
    d.ellipse((tx - br * 0.55, ty - br * 0.75, tx - br * 0.05, ty - br * 0.3), fill=(250, 160, 160))
    return img


def _cartridge(size):
    img, s = _canvas(size)
    w, h = s * 0.6, s * 0.76
    cx, cy = s / 2, s * 0.5
    x0, y0, x1, y1 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
    img = _shadow(img, s, (x0, y0, x1, y1), s * 0.05)
    d = ImageDraw.Draw(img)
    n = w * 0.16
    pts = [(x0 + s * 0.03, y0), (x1 - n, y0), (x1, y0 + n), (x1, y1 - s * 0.03), (x1 - s * 0.03, y1),
           (x0 + s * 0.03, y1), (x0, y1 - s * 0.03), (x0, y0 + s * 0.03)]
    d.polygon(pts, fill=BODY_DARK, outline=EDGE, width=K * 2)
    d.polygon([(x0 + K * 2, y0 + K * 3), (x1 - n - K, y0 + K * 3), (x1 - K * 2, y0 + n + K),
               (x1 - K * 2, y0 + h * 0.74), (x0 + K * 2, y0 + h * 0.74)], fill=BODY)
    # grip ridges at the top
    for i in range(4):
        gy = y0 + h * (0.06 + i * 0.035)
        d.line((x0 + w * 0.2, gy, x1 - w * 0.32, gy), fill=BODY_DARK, width=K * 2)
    # coloured label with a play mark
    lx0, ly0, lx1, ly1 = x0 + w * 0.13, y0 + h * 0.24, x1 - w * 0.13, y0 + h * 0.64
    d.rounded_rectangle((lx0, ly0, lx1, ly1), s * 0.02, fill=(52, 92, 200), outline=INK, width=K)
    d.rounded_rectangle((lx0 + K * 3, ly0 + K * 3, lx1 - K * 3, ly0 + (ly1 - ly0) * 0.45), s * 0.015,
                        fill=(86, 132, 236))
    mx, my, t = (lx0 + lx1) / 2, (ly0 + ly1) / 2, s * 0.07
    d.polygon([(mx - t * 0.7, my - t), (mx - t * 0.7, my + t), (mx + t, my)], fill=(255, 255, 255))
    # contacts
    for i in range(6):
        gx = x0 + w * (0.17 + i * 0.13)
        d.rectangle((gx - s * 0.012, y1 - h * 0.15, gx + s * 0.012, y1 - h * 0.04), fill=(214, 172, 70))
    return img


def _gear(size):
    img, s = _canvas(size)
    cx, cy = s / 2, s * 0.49
    ro, ri, teeth = s * 0.4, s * 0.31, 9
    img = _shadow(img, s, (cx - ri, cy - ri, cx + ri, cy + ri), ri)
    d = ImageDraw.Draw(img)
    pts = []
    for i in range(teeth * 4):
        a = 2 * math.pi * i / (teeth * 4) - math.pi / 2
        r = ro if (i % 4) in (1, 2) else ri
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    d.polygon(pts, fill=BODY_DARK, outline=EDGE, width=K * 2)
    rr = ri * 0.86
    d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=BODY, outline=EDGE, width=K)
    d.pieslice((cx - rr, cy - rr, cx + rr, cy + rr), 20, 160, fill=(204, 208, 218))
    h = s * 0.12
    d.ellipse((cx - h * 1.6, cy - h * 1.6, cx + h * 1.6, cy + h * 1.6), fill=(150, 156, 172), outline=EDGE,
              width=K)
    d.ellipse((cx - h, cy - h, cx + h, cy + h), fill=SCREEN)
    return img


def _power(size):
    img, s = _canvas(size)
    cx, cy, R = s / 2, s * 0.49, s * 0.38
    img = _shadow(img, s, (cx - R, cy - R, cx + R, cy + R), R)
    d = ImageDraw.Draw(img)
    d.ellipse((cx - R, cy - R, cx + R, cy + R), fill=BODY_DARK, outline=EDGE, width=K * 2)
    r2 = R * 0.84
    d.ellipse((cx - r2, cy - r2, cx + r2, cy + r2), fill=(58, 62, 76))
    d.pieslice((cx - r2, cy - r2, cx + r2, cy + r2), 200, 340, fill=(78, 84, 100))
    r, wd = R * 0.46, int(s * 0.055)
    d.arc((cx - r, cy - r, cx + r, cy + r), 300, 240, fill=RED, width=wd)
    d.line((cx, cy - r * 1.15, cx, cy - r * 0.05), fill=RED, width=wd)
    for y in (cy - r * 1.15, cy - r * 0.05):
        d.ellipse((cx - wd / 2, y - wd / 2, cx + wd / 2, y + wd / 2), fill=RED)
    return img


_DRAW = {"emulators": _joystick, "play": _cartridge, "settings": _gear, "exit": _power}
_CACHE = {}


def menu_icon(name, size):
    """A Tk picture of the main menu icon, or None without Pillow."""
    if Image is None or name not in _DRAW:
        return None
    k = (name, size)
    if k not in _CACHE:
        big = _DRAW[name](size)
        _CACHE[k] = ImageTk.PhotoImage(big.resize((size, size), Image.LANCZOS))
    return _CACHE[k]

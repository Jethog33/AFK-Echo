"""The animated background: layered waves, drifting specks and click ripples."""
import math
import random
import time

import tkinter as tk

from . import prefs


# ---------------------------------------------------------------------------
# Animated background: slow layered waves and drifting specks of light
# ---------------------------------------------------------------------------
class WaveBackground:
    """Slow layered waves and drifting specks of light. Clicking the background sends a ripple."""
    LAYERS = [  # (amplitude, wavelength, speed, height fraction); colours come from the theme
        (38, 1.25, 0.18, 0.58),
        (30, 0.95, -0.26, 0.68),
        (24, 0.70, 0.34, 0.78),
    ]
    GLOW = 0.55

    def __init__(self, canvas, opt):
        self.c = canvas
        self.opt = opt                    # opt(key) -> setting value
        self.t = 0.0
        self.w = self.h = 0
        self.items = []
        self.specks = []
        self.ripples = []                 # [x, y, start_time, ring_items]
        self.rand = random.Random(7)
        self._apply_theme()
        canvas.bind("<Configure>", self._resize, add="+")
        canvas.bind("<Button-1>", self._click, add="+")
        self._step()

    def _apply_theme(self):
        self.TOP, self.BOTTOM, self.colors, self.speck_colors = prefs.THEMES.get(self.opt("bg_theme"),
                                                                                 prefs.THEMES["Ocean"])

    def restyle(self):
        """Rebuild after a background setting changes."""
        self._apply_theme()
        self.w = self.h = 0
        self._resize(None)

    def color_at(self, y):
        """Approximate background colour at height y (used so tile corners blend in)."""
        h = max(self.h, 1)
        for (fill, _line), layer in reversed(list(zip(self.colors, self.LAYERS))):
            if y > h * (layer[3] + 0.03):
                return fill
        f = min(1.0, max(0.0, y / (h * self.GLOW)))
        return "#%02x%02x%02x" % tuple(int(a + (b - a) * f) for a, b in zip(self.TOP, self.BOTTOM))

    def _resize(self, e):
        w, h = (e.width, e.height) if e is not None else (self.c.winfo_width(), self.c.winfo_height())
        if (w, h) == (self.w, self.h):
            return
        self.w, self.h = w, h
        self.c.delete("bg")
        bands = 24
        for i in range(bands):
            f = i / (bands - 1)
            col = "#%02x%02x%02x" % tuple(int(a + (b - a) * f) for a, b in zip(self.TOP, self.BOTTOM))
            self.c.create_rectangle(0, int(h * self.GLOW * i / bands), w, int(h * self.GLOW * (i + 1) / bands) + 1,
                                    fill=col, outline="", tags="bg")
        self.c.create_rectangle(0, int(h * self.GLOW), w, h, fill="#%02x%02x%02x" % self.BOTTOM, outline="",
                                tags="bg")
        self.items = []
        for fill, line in self.colors:
            poly = self.c.create_polygon(0, 0, 0, 0, 0, 0, fill=fill, outline="", smooth=True, tags="bg")
            ln = self.c.create_line(0, 0, 0, 0, fill=line, width=2, smooth=True, tags="bg")
            self.items.append((poly, ln))
        self.specks = []
        if self.opt("bg_specks"):
            for _ in range(int(self.opt("bg_speck_count") or 28)):
                x, y = self.rand.uniform(0, w), self.rand.uniform(0, h)
                r = self.rand.uniform(1, 2.6)
                it = self.c.create_oval(x - r, y - r, x + r, y + r, fill=self.rand.choice(self.speck_colors),
                                        outline="", tags="bg")
                self.specks.append([it, x, y, r, self.rand.uniform(6, 16), self.rand.uniform(0, 6.28)])
        self.ripples = []
        self.c.tag_lower("bg")
        self._draw_waves()

    def _click(self, e):
        if not self.opt("ripples") or e.widget is not self.c:
            return
        layer = self._wave_at(e.x, e.y)
        if layer is not None:      # only the wave that was clicked ripples
            self.ripples.append([e.x, e.y, time.time(), [], layer])

    def _wave_y(self, layer, x):
        """Height of a wave's crest line at x right now (without ripples)."""
        amp, wl, speed, frac = self.LAYERS[layer]
        amp *= prefs.WAVE_HEIGHT.get(self.opt("bg_wave_height"), 1.0)
        k = ((x + 40) / max(self.w + 80, 1)) * math.pi * 2 / wl
        return self.h * frac + amp * math.sin(k + self.t * speed * 2) + amp * 0.45 * math.sin(k * 2.3 - self.t * speed * 3)

    def _wave_at(self, x, y):
        """Which wave is under the point: the front-most one whose body covers it. Just above a wave's
        crest counts as that wave too; higher up in the sky is no wave."""
        tops = [self._wave_y(i, x) for i in range(len(self.LAYERS))]
        for i in reversed(range(len(tops))):
            if y >= tops[i]:
                return i
        return 0 if y >= tops[0] - 40 else None

    def _ripple_offsets(self, xs, base, now, layer=None):
        """Vertical push for each x from every active ripple (a travelling, fading ring)."""
        if not self.ripples:
            return [0.0] * len(xs)
        k = prefs.RIPPLE.get(self.opt("ripple_strength"), 1.0)
        out = [0.0] * len(xs)
        for rx, ry, t0, _r, lay in self.ripples:
            if layer is not None and lay != layer:
                continue
            age = now - t0
            front = 320 * age
            env = 34 * k * math.exp(-age * 1.5)
            for i, x in enumerate(xs):
                d = abs(x - rx) - front
                out[i] += env * math.exp(-(d / 90) ** 2) * math.cos(d / 26)
        return out

    def _draw_waves(self, now=None):
        if not self.items:
            return
        now = now or time.time()
        w, h = self.w, self.h
        n = 64 if self.ripples else 18
        amp_k = prefs.WAVE_HEIGHT.get(self.opt("bg_wave_height"), 1.0)
        xs = [-40 + (w + 80) * i / n for i in range(n + 1)]
        for li, ((poly, ln), (amp, wl, speed, frac)) in enumerate(zip(self.items, self.LAYERS)):
            base = h * frac
            amp *= amp_k
            push = self._ripple_offsets(xs, base, now, li)
            pts = []
            for i, x in enumerate(xs):
                k = (i / n) * math.pi * 2 / wl
                y = base + amp * math.sin(k + self.t * speed * 2) + amp * 0.45 * math.sin(k * 2.3 - self.t * speed * 3)
                pts += [x, y + push[i]]
            self.c.coords(ln, *pts)
            # Doubled corner points keep the smoothed shape square at the screen edges.
            lo = h + 40
            self.c.coords(poly, *([-40, lo, -40, lo, -40, pts[1], -40, pts[1]] + pts +
                                  [w + 40, pts[-1], w + 40, pts[-1], w + 40, lo, w + 40, lo]))

    def _step(self):
        fps_ms = max(30, int(1000 / max(1, int(self.opt("bg_fps") or 20))))
        try:
            visible = self.c.winfo_ismapped() and self.c.winfo_toplevel().state() != "iconic"
        except tk.TclError:
            return
        if visible and not self._app_active():      # clicked out of AFK Echo: the background holds still
            self.c.after(250, self._step)
            return
        animate = self.opt("bg_animate")
        if visible and self.items and (animate or self.ripples):
            now = time.time()
            dt = fps_ms / 1000.0
            if animate:
                self.t += dt * prefs.SPEED.get(self.opt("bg_speed"), 1.0)
            # Expanding rings fade out, then the ripple ends.
            for rp in list(self.ripples):
                age = now - rp[2]
                if age > 2.2:
                    for it in rp[3]:
                        self.c.delete(it)
                    self.ripples.remove(rp)
                    continue
                for j, it in enumerate(rp[3]):
                    r = max(0, 320 * age - j * 60)
                    self.c.coords(it, rp[0] - r, rp[1] - r * 0.35, rp[0] + r, rp[1] + r * 0.35)
                    self.c.itemconfigure(it, outline=self._fade(self.colors[2][1], age / 2.2))
            self._draw_waves(now)
            if animate:
                for s in self.specks:
                    it, x, y, r, v, ph = s
                    y -= v * dt
                    x += math.sin(self.t * 0.6 + ph) * 0.25
                    if y < -5:
                        y = self.h + 5
                        x = self.rand.uniform(0, self.w)
                    s[1], s[2] = x, y
                    self.c.coords(it, x - r, y - r, x + r, y + r)
        self.c.after(fps_ms, self._step)

    def _app_active(self):
        """True while AFK Echo's window (or one of its pop-ups) is the active window."""
        try:
            return self.c.focus_get() is not None
        except (KeyError, tk.TclError):      # focus is on a widget Tk can't name (a menu, say): still ours
            return True

    def _fade(self, col, f):
        a = tuple(int(col[i:i + 2], 16) for i in (1, 3, 5))
        b = self.BOTTOM
        return "#%02x%02x%02x" % tuple(int(x + (y - x) * min(1, f)) for x, y in zip(a, b))

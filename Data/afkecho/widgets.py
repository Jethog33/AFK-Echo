"""Drawing helpers and the building blocks of each screen: tiles, the tile grid and the Board layout."""
import math
import time

import tkinter as tk
import tkinter.font as tkfont

from . import menuicons
from .i18n import tr
from .theme import GLASS, GOLD, LINE, MUTED, OPTS, TEXT, TILE, TILE_HI, UI, UI_LIGHT, play_sound


# ---------------------------------------------------------------------------
# Tiles
# ---------------------------------------------------------------------------
def rounded(c, x1, y1, x2, y2, r, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2,
           x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


_FONTS, _FITS = {}, {}


def _wrap(text, font, width):
    """Split text into lines no wider than width (long words are broken too)."""
    lines, cur = [], ""
    for word in text.split():
        while font.measure(word) > width:          # a single word wider than the tile
            cut = len(word)
            while cut > 1 and font.measure(word[:cut]) > width:
                cut -= 1
            if cur:
                lines.append(cur)
                cur = ""
            lines.append(word[:cut])
            word = word[cut:]
        test = f"{cur} {word}".strip()
        if font.measure(test) <= width:
            cur = test
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def fit_text(text, size, width, max_h, bold=True, min_size=9, max_lines=99):
    """Make a title fit a box: shrink the font a little if needed, then end with "…" if it still
    doesn't fit. Returns (text with line breaks, font size). Results are remembered."""
    k = (text, size, width, max_h, bold, min_size, max_lines)
    if k in _FITS:
        return _FITS[k]
    res = None
    for s in range(size, min_size - 1, -1):
        fk = (s, bold)
        if fk not in _FONTS:
            _FONTS[fk] = tkfont.Font(family=UI, size=s, weight="bold" if bold else "normal")
        f = _FONTS[fk]
        lh = f.metrics("linespace")
        rows = max(1, min(max_lines, int(max_h // lh)))
        lines = _wrap(text, f, width)
        if len(lines) <= rows and (s == min_size or all(f.measure(w) <= width for w in text.split())):
            res = ("\n".join(lines), s)      # fits, without breaking a word in two (unless it must)
            break
    if res is None:                                   # smallest size and still too long: cut it short
        lines = lines[:rows]
        last = lines[-1]
        while last and f.measure(last + "…") > width:
            last = last[:-1]
        lines[-1] = last.rstrip(" -:,") + "…"
        res = ("\n".join(lines), min_size)
    _FITS[k] = res
    return res


class Tile(tk.Canvas):
    """A rounded tile with optional picture, title and subtitle. Focus = highlighted.
    top: small text shown above the picture. icon: a function that draws a vector icon."""

    def __init__(self, master, w, h, title, sub="", command=None, glyph=None, pic_h=None, dim=False,
                 badge=None, badge_color=None, title_size=13, bg=GLASS, top=None, icon=None, star=None,
                 on_star=None, snug=False, gold=False):
        super().__init__(master, width=w, height=h, bg=bg, highlightthickness=0, bd=0, takefocus=1,
                         cursor="hand2")
        self.w, self.h, self.title, self.sub, self.command = w, h, title, sub, command
        self.glyph, self.pic_h, self.dim, self.badge, self.badge_color = glyph, pic_h, dim, badge, badge_color
        self.title_size, self.top, self.icon = title_size, top, icon
        self.star, self.on_star = star, on_star
        self.snug = snug          # picture at the top, title right underneath it
        self.gold = gold          # every trophy earned: gold border (and sparkles, see twinkle)
        self.dead = False         # set when destroyed, so background work can skip it (no Tk calls off-thread)
        self.bind("<Destroy>", lambda e: setattr(self, "dead", True), add="+")
        self.img = None
        self.focused = False
        self.grid_owner = None
        self.badge_open, self.badge_goal, self.badge_job = 0.0, 0.0, None   # tag corner: 0 closed .. 1 open
        self.bind("<Enter>", lambda e: OPTS["hover"] and self.focus_set())
        self.bind("<Enter>", lambda e: self._badge_hover(True), add="+")
        self.bind("<Leave>", lambda e: self._badge_hover(False), add="+")
        self.bind("<FocusIn>", lambda e: self._set_focus(True))
        self.bind("<FocusOut>", lambda e: self._set_focus(False))
        self.bind("<Button-1>", self._click)
        self.bind("<Return>", lambda e: self.activate())
        self.bind("<space>", lambda e: self.activate())
        for k, d in (("<Left>", (-1, 0)), ("<Right>", (1, 0)), ("<Up>", (0, -1)), ("<Down>", (0, 1))):
            self.bind(k, lambda e, d=d: self.grid_owner and self.grid_owner.move(self, *d))
        self.draw()

    def _click(self, e):
        if self._star_hit(e.x, e.y):
            self.star = not self.star
            self.draw()
            if self.on_star:
                self.on_star(self.star)
            return
        self.focus_set()
        self.activate()

    def activate(self):
        if self.command:
            if OPTS["sound_select"]:
                play_sound("select")
            self.command()

    def _set_focus(self, f):
        self.focused = f
        self.draw()
        if f and self.grid_owner:
            self.grid_owner.on_focus(self)

    def set_image(self, img):
        self.img = img
        self.draw()

    def draw(self):
        self.delete("all")
        w, h = self.w, self.h
        pad = 2
        fill = TILE_HI if self.focused else TILE
        if self.gold:
            rounded(self, pad, pad, w - pad, h - pad, 18, fill=fill, outline=GOLD, width=4 if self.focused else 3)
            if self.focused:
                rounded(self, pad + 4, pad + 4, w - pad - 4, h - pad - 4, 15, fill="", outline=TEXT, width=1)
        else:
            rounded(self, pad, pad, w - pad, h - pad, 18, fill=fill,
                    outline=TEXT if self.focused else LINE, width=3 if self.focused else 1)
        top_h = 0
        if self.top:
            top_h = 24
            self.create_text(w / 2, pad + 17, text=self.top, fill=MUTED, font=(UI, 9), width=w - 24)
        pic_h = self.pic_h if self.pic_h is not None else h - 70 - top_h
        cy = pad + 10 + top_h + pic_h / 2
        ty = None
        if self.img is not None and self.snug:
            self.create_image(w / 2, pad + 10 + top_h, image=self.img, anchor="n")
            ty = pad + 10 + top_h + self.img.height() + 8
        elif self.img is not None:
            self.create_image(w / 2, cy, image=self.img)
        elif self.icon:
            self.icon(self, w / 2, cy, min(pic_h, w) * 0.72, MUTED if self.dim else TEXT, fill)
        elif self.glyph:
            self.create_text(w / 2, cy, text=self.glyph, fill=TEXT if not self.dim else MUTED,
                             font=(UI_LIGHT, int(min(pic_h, w) * 0.42)))
        if ty is None:
            ty = pad + 18 + top_h + pic_h if pic_h else h / 2 - (10 if self.sub else 0)
        title, size, sub = self.title, self.title_size, self.sub
        if pic_h:   # keep long titles inside the tile (room left under the picture, minus the subtitle)
            if sub:
                sub = fit_text(sub, 10, w - 24, 99, bold=False, min_size=10, max_lines=1)[0]
            room = h - pad - 8 - ty - (17 if sub else 0)
            if room > 8:
                title, size = fit_text(self.title, self.title_size, w - 16 if w < 120 else w - 24, room,
                                       min_size=8 if size <= 9 else 9)
        tid = self.create_text(w / 2, ty, text=title, fill=MUTED if self.dim else TEXT, width=w - 20,
                               font=(UI, size, "bold"), justify="center",
                               anchor="n" if pic_h else "center")
        if sub:
            bb = self.bbox(tid) if pic_h else None
            sy = (bb[3] + 2 if bb else ty + self.title_size + 12) if pic_h else h / 2 + 18
            self.create_text(w / 2, sy, text=sub, fill=MUTED, width=w - 24, font=(UI, 10),
                             justify="center", anchor="n" if pic_h else "center")
        self._draw_badge()

    # ------------------------------------------------------------- tag and favorite: colored corners
    # The tag (PLAY / NOT OWNED ...) sits in the top-left corner and the favorite in the top-right one
    # (the tag takes the right corner on tiles without a favorite). Pointing at the tile slides them out
    # into labels.
    CORNER = 34       # length of the corner's two straight edges
    RADIUS = 18       # the tile's own corner rounding
    FAV_ON, FAV_OFF = "FAVORITE", "+ FAVORITE"

    def _label_w(self, text):
        f = _FONTS.get(("corner",))
        if f is None:
            f = _FONTS[("corner",)] = tkfont.Font(family=UI, size=8, weight="bold")
        return f.measure(text) + 16

    def _corner(self, left, color, text, row=0, label_color=None):
        pad, r, c, p = 2, self.RADIUS, self.CORNER, self.badge_open
        sx = 1 if left else -1
        x0 = pad if left else self.w - pad      # the tile's outer edge on that side
        if color:
            # The tile's rounded corner, then a straight cut across: a colored triangle in the corner.
            pts = [x0, pad + c]
            for i in range(9):
                a = math.pi / 2 * i / 8
                pts += [x0 + sx * (r - r * math.cos(a)), pad + r - r * math.sin(a)]
            pts += [x0 + sx * c, pad]
            self.create_polygon(pts, fill=color, outline="", tags="badge")
        if p <= 0 or not text:
            return
        fill = label_color or color or MUTED
        bw = min(self._label_w(text), self.w - 2 * pad - 12)
        x1 = x0 + sx * (6 + bw * p)
        y = pad + 6 + row * 26
        rounded(self, min(x0 + sx * 6, x1), y, max(x0 + sx * 6, x1), y + 22, 9, fill=fill, outline="",
                tags="badge")
        if p >= 0.75:
            self.create_text((x0 + sx * 6 + x1) / 2, y + 11, text=text, fill="#0b0f1d",
                             font=(UI, 8, "bold"), tags="badge")

    def _draw_badge(self):
        self.delete("badge")
        tag = tr(self.badge) if self.badge and OPTS["badges"] else ""
        fav = self.star is not None
        fav_text = tr(self.FAV_ON if self.star else self.FAV_OFF) if fav else ""
        # Both labels in one row when they fit side by side; otherwise the favorite goes underneath.
        row = 1 if tag and fav and self._label_w(tag) + self._label_w(fav_text) + 18 > self.w - 4 else 0
        if tag:
            self._corner(fav, self.badge_color or OPTS["accent"], tag)
        if fav:
            # A favorite shows a gold corner; other games show the corner only while pointed at.
            self._corner(False, GOLD if self.star else ("#4a5170" if self.badge_open > 0 else ""),
                         fav_text, row, label_color=GOLD if self.star else MUTED)

    def _star_hit(self, x, y):
        """A click on the favorite corner, or on its label when it is open."""
        if self.star is None:
            return False
        pad, c = 2, self.CORNER
        if x > self.w - pad - c and y < pad + c and (self.w - pad - x) + (y - pad) <= c:
            return True
        if self.badge_open > 0:
            tag = tr(self.badge) if self.badge and OPTS["badges"] else ""
            fav_text = tr(self.FAV_ON if self.star else self.FAV_OFF)
            row = 1 if tag and self._label_w(tag) + self._label_w(fav_text) + 18 > self.w - 4 else 0
            y0 = pad + 6 + row * 26
            bw = min(self._label_w(fav_text), self.w - 2 * pad - 12)
            return x > self.w - pad - 6 - bw and y0 <= y <= y0 + 22
        return False

    def _badge_hover(self, inside):
        self.badge_goal = 1.0 if inside else 0.0
        if ((self.badge and OPTS["badges"]) or self.star is not None) and not self.badge_job:
            self._badge_step()

    def _badge_step(self):
        self.badge_job = None
        if self.dead:
            return
        goal = self.badge_goal
        step = 0.25 if goal > self.badge_open else -0.34
        self.badge_open = min(1.0, self.badge_open + step) if step > 0 else max(0.0, self.badge_open + step)
        self._draw_badge()
        if self.badge_open != goal:
            self.badge_job = self.after(16, self._badge_step)

    def twinkle(self, t):
        """Little gold sparkles that travel round the border of a finished game."""
        self.delete("spark")
        w, h = self.w, self.h
        per = 2 * (w + h)
        for i in range(4):
            d = ((t * 0.012 + i / 4) % 1) * per
            if d < w:
                x, y = d, 3
            elif d < w + h:
                x, y = w - 3, d - w
            elif d < 2 * w + h:
                x, y = w - (d - w - h), h - 3
            else:
                x, y = 3, h - (d - 2 * w - h)
            r = 2.5 + 4.5 * abs(math.sin(t * 0.21 + i * 1.7))
            q = r * 0.28
            self.create_polygon(x, y - r, x + q, y - q, x + r, y, x + q, y + q, x, y + r, x - q, y + q,
                                x - r, y, x - q, y - q, fill="#fff3c4", outline="", tags="spark")



# Original vector icons for the main menu (drawn, so they look sharp at any size).
def icon_joystick(c, cx, cy, s, col, bg):
    """An old-fashioned joystick: box base, stick with a ball on top, fire button."""
    bw = s * 0.8
    rounded(c, cx - bw / 2, cy + s * 0.12, cx + bw / 2, cy + s * 0.38, s * 0.05, fill=col, outline="")
    c.create_oval(cx - bw * 0.36, cy + s * 0.15, cx - bw * 0.18, cy + s * 0.23, fill=bg, outline="")
    sx, sy = cx + s * 0.05, cy + s * 0.2
    c.create_line(sx, sy, sx + s * 0.04, cy - s * 0.28, fill=col, width=max(2, s * 0.06), capstyle="round")
    r = s * 0.11
    c.create_oval(sx + s * 0.04 - r, cy - s * 0.28 - r, sx + s * 0.04 + r, cy - s * 0.28 + r, fill=col, outline="")
    c.create_oval(sx - s * 0.09, sy - s * 0.03, sx + s * 0.09, sy + s * 0.03, fill=bg, outline="")


def icon_cartridge(c, cx, cy, s, col, bg):
    w, h = s * 0.62, s * 0.8
    x0, y0, x1, y1 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
    n = w * 0.18
    c.create_polygon(x0, y0, x1 - n, y0, x1, y0 + n, x1, y1, x0, y1, fill=col, outline="")
    lx0, ly0, lx1, ly1 = x0 + w * 0.14, y0 + h * 0.2, x1 - w * 0.14, y0 + h * 0.62
    c.create_rectangle(lx0, ly0, lx1, ly1, fill=bg, outline="")
    mx, my, t = (lx0 + lx1) / 2, (ly0 + ly1) / 2, s * 0.09
    c.create_polygon(mx - t * 0.7, my - t, mx - t * 0.7, my + t, mx + t, my, fill=col, outline="")
    for i in range(5):
        gx = x0 + w * (0.22 + i * 0.14)
        c.create_line(gx, y1 - h * 0.16, gx, y1 - h * 0.05, fill=bg, width=max(2, s / 40))


def icon_gear(c, cx, cy, s, col, bg):
    ro, ri, teeth = s * 0.40, s * 0.31, 8
    pts = []
    for i in range(teeth * 4):
        a = 2 * math.pi * i / (teeth * 4)
        r = ro if (i % 4) in (1, 2) else ri
        pts += [cx + r * math.cos(a), cy + r * math.sin(a)]
    c.create_polygon(pts, fill=col, outline="")
    h = s * 0.13
    c.create_oval(cx - h, cy - h, cx + h, cy + h, fill=bg, outline="")


def icon_power(c, cx, cy, s, col, bg):
    r, wd = s * 0.33, max(4, s / 11)
    c.create_arc(cx - r, cy - r, cx + r, cy + r, start=122, extent=296, style="arc", outline=col, width=wd)
    c.create_line(cx, cy - r - wd * 0.4, cx, cy - r * 0.05, fill=col, width=wd, capstyle="round")


def menu_icon(name, fallback):
    """Main menu picture in the console-picture style; the plain vector icon if Pillow is missing."""
    def draw(c, cx, cy, s, col, bg):
        img = menuicons.menu_icon(name, int(s * 1.25))
        if img is None:
            fallback(c, cx, cy, s, col, bg)
        else:
            c.create_image(cx, cy, image=img)
    return draw


def fit_tiles(n, width, height, max_w=250, min_w=84):
    """The largest tile size (w, h, gap) that fits n tiles in width x height. Tiles are a little taller than
    wide. When even the smallest size can't fit them all, the smallest size is used and the page scrolls."""
    for cols in range(1, max(1, n) + 1):
        gap = 18 if cols <= 6 else 12 if cols <= 10 else 8
        tw = (width - (cols - 1) * gap) / cols
        if tw < min_w:
            break
        tw = min(tw, max_w)
        th = tw * 1.1
        rows = -(-n // cols)
        if rows * (th + gap) <= height:
            return int(tw), int(th), gap
    return min_w, int(min_w * 1.1), 8


class TileGrid:
    """Moves focus between tiles with the arrow keys."""

    def __init__(self, parent, cols, gap=18, scroller=None, on_edge=None):
        self.parent, self.cols, self.gap, self.scroller, self.on_edge = parent, cols, gap, scroller, on_edge
        self.tiles = []

    def add(self, tile, layout=True):
        i = len(self.tiles)
        if layout:
            tile.grid(row=i // self.cols, column=i % self.cols, padx=self.gap // 2, pady=self.gap // 2)
        tile.grid_owner = self
        self.tiles.append(tile)
        return tile

    def move(self, tile, dx, dy):
        i = self.tiles.index(tile)
        j = i + dx + dy * self.cols
        if 0 <= j < len(self.tiles) and not (dx and (j // self.cols) != (i // self.cols)):
            self.tiles[j].focus_set()
        elif self.on_edge:
            self.on_edge(dx, dy)

    def on_focus(self, tile):
        if self.scroller:
            self.scroller.see(tile)


class CanvasText:
    """A text item on the background canvas that behaves like a Label for configure/cget."""

    def __init__(self, canvas, item):
        self.c, self.item = canvas, item

    def configure(self, text=None, **kw):
        if text is not None:
            kw["text"] = text
        try:
            self.c.itemconfigure(self.item, **kw)
        except tk.TclError:
            pass
    config = configure

    def cget(self, key):
        return self.c.itemcget(self.item, key)


class Board:
    """Lays a screen's content straight onto the animated background (no panels behind it),
    with an optional centred tile grid that scrolls."""

    def __init__(self, dash, scroll=False):
        self.d, self.c, self.scroll = dash, dash.body, scroll
        self.offset = 0
        self.max_off = 0
        self.items = []          # (item, (relx, px), y, after_grid)
        self.tiles, self.tg = [], None
        self.tw = self.th = self.gap = 0
        self.grid_y = self.clip_top = 0
        self.max_cols = 99
        self.pager = None
        dash.board = self
        dash._layout = self.layout

    def _y(self, y, h):
        return h * y if isinstance(y, float) else y

    def text(self, x, y, text, fill=TEXT, font=None, anchor="w", after=False, width=0, scroll=False):
        it = self.c.create_text(0, 0, text=tr(text), fill=fill, font=font or (UI, 11), anchor=anchor, width=width,
                                tags=("fg", "grid") if after else "fg")
        self.items.append((it, x, y, "scroll" if scroll else after))
        return CanvasText(self.c, it)

    def window(self, x, y, widget, anchor="w", after=False, scroll=False):
        it = self.c.create_window(0, 0, window=widget, anchor=anchor, tags=("fg", "grid") if after else "fg")
        self.items.append((it, x, y, "scroll" if scroll else after))
        return it

    def row(self, x, y, parts, gap=8):
        """parts: widgets or ("text", str, fill, font); placed left to right from x."""
        rx, off = x
        for p in parts:
            if isinstance(p, tuple):
                t = self.text((rx, off), y, p[1], p[2], p[3])
                self.c.update_idletasks()
                bb = self.c.bbox(t.item)
                off += (bb[2] - bb[0] if bb else 60) + gap
            else:
                self.window((rx, off), y, p)
                off += p.winfo_reqwidth() + gap
        return off

    def grid(self, tiles, tw, th, gap, y, tilegrid, max_cols=99):
        self.tiles, self.tw, self.th, self.gap, self.grid_y = tiles, tw, th, gap, y
        self.clip_top = y - 6
        self.max_cols = max_cols
        self.tg = tilegrid
        tilegrid.scroller = self
        for t in tiles:
            t._board_item = self.c.create_window(0, 0, window=t, anchor="nw", tags=("fg", "grid"))

    def clear_grid(self):
        for t in self.tiles:
            t.destroy()
        self.c.delete("grid")
        self.items = [i for i in self.items if not i[3]]
        self.tiles = []
        self.offset = 0

    def cols_for(self, width):
        return max(1, min(self.max_cols, (width - 60 + self.gap) // (self.tw + self.gap)))

    def layout(self):
        c = self.c
        w, h = max(c.winfo_width(), 200), max(c.winfo_height(), 200)
        bottom = self.grid_y
        if self.tiles:
            cols = self.cols_for(w)
            self.tg.cols = cols
            rows = -(-len(self.tiles) // cols)
            x0 = (w - (cols * self.tw + (cols - 1) * self.gap)) / 2
            for i, t in enumerate(self.tiles):
                r, k = divmod(i, cols)
                y = self.grid_y + r * (self.th + self.gap) - self.offset
                c.coords(t._board_item, x0 + k * (self.tw + self.gap), y)
                bgc = self.d.waves.color_at(y + self.th / 2)
                if t.cget("bg") != bgc:
                    t.configure(bg=bgc)
                c.itemconfigure(t._board_item, state="hidden" if y < self.clip_top or y > h else "normal")
            bottom = self.grid_y + rows * (self.th + self.gap)
        end = bottom
        for it, (rx, off), y, after in self.items:
            if not c.type(it):
                continue
            if after == "scroll":
                yy = y - self.offset
                c.coords(it, w * rx + off, yy)
                c.itemconfigure(it, state="hidden" if yy < self.clip_top or yy > h - 16 else "normal")
                end = max(end, y + 40)
                continue
            yy = bottom + y - self.offset if after else self._y(y, h)
            c.coords(it, w * rx + off, yy)
            if c.type(it) == "window":
                wdg = c.nametowidget(c.itemcget(it, "window"))
                if isinstance(wdg, Tile):
                    wdg.configure(bg=self.d.waves.color_at(yy))
            if after:
                end = max(end, bottom + y + 40)
                if c.type(it) == "window":
                    c.itemconfigure(it, state="hidden" if yy < self.clip_top else "normal")
        self.max_off = max(0, end - (h - 44)) if self.scroll else 0
        if self.tiles and self.offset > self.max_off:
            rh = self._row_h()
            snapped = -(-self.max_off // rh) * rh
            if self.offset > snapped:
                self.offset = snapped
                self.layout()

    def _row_h(self):
        return self.th + self.gap

    def see(self, tile):
        """Scroll by whole rows so the focused tile is fully visible."""
        if not self.scroll or tile not in self.tiles:
            return
        h = max(self.c.winfo_height(), 200)
        rh = self._row_h()
        r = self.tiles.index(tile) // max(1, self.tg.cols)
        first = self.offset // rh
        fit = max(1, (h - 44 - self.grid_y + self.gap) // rh)
        if r < first:
            first = r
        elif r >= first + fit:
            first = r - fit + 1
        if first * rh != self.offset:
            self.offset = first * rh
            self.layout()

    def wheel(self, steps):
        if self.scroll and self.tiles:
            rh = self._row_h()
            self.offset = max(0, min(-(-self.max_off // rh) * rh, self.offset + steps * rh))
            self.layout()
        elif self.scroll:
            self.offset = max(0, min(self.max_off, self.offset + steps * 72))
            self.layout()
        elif self.pager and time.time() - getattr(self.d, "_last_page", 0) > 0.35:   # one page per flick
            self.d._last_page = time.time()
            self.pager(0, 1 if steps > 0 else -1)

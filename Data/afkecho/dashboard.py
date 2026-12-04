"""Console-style dashboard: big tiles, system art and game box covers.

Screens: Home (Start / Exit) -> Menu (Emulators / Games / Exit)
  -> Emulators (a tile per system) -> Catalog (that system's games with covers)
  -> Games (every game you have, across systems)
Mouse, keyboard (arrows, Enter, Esc) and controllers that map to the keyboard all work.
"""
import os
import re
import shutil
import time
import urllib.parse
import webbrowser

import tkinter as tk
from tkinter import ttk

from . import catalog, controller, covers, custom, games, help as guide, i18n, installer, manual, net, prefs, selfupdate, transfer, trophies, years
from .i18n import tr
from .config import APP_VERSION, OS
from .artwork import ImageLoader
from .background import WaveBackground
from .theme import ACCENT, BG, BG2, GLASS, GOLD, GOOD, LINE, MUTED, OPTS, TEXT, TILE, TILE_HI, UI, UI_LIGHT, WARN, play_sound
from .widgets import Board, CanvasText, Tile, TileGrid, fit_tiles, icon_cartridge, icon_gear, icon_joystick, icon_power, menu_icon, rounded

try:  # Pillow gives smooth resizing; without it AFK Echo falls back to Tk's built-in scaling.
    from PIL import Image, ImageTk
except Exception:  # pragma: no cover - optional
    Image = ImageTk = None


# ---------------------------------------------------------------------------
# The dashboard
# ---------------------------------------------------------------------------
class Dashboard(tk.Frame):
    def __init__(self, app):
        super().__init__(app, bg=BG)
        self.app = app
        self.cfg = app.cfg
        self.art = ImageLoader(app, app.cfg.cache_dir)
        self.trophies = trophies.Trophies(app.cfg)
        self.years = years.YearFinder(app.cfg.cache_dir)
        self._gold_tiles = []
        self._spark_t = 0
        self.art.allow_download = lambda: self.opt("download_art")
        self.art.region = lambda: self.opt("region")
        self.art.sgdb_key = lambda: (self.opt("sgdb_key") or "").strip()
        if self.opt("image_workers") in ("2", "6"):      # older default: move up to the faster one
            self.cfg.settings.data["image_workers"] = "12"
            self.cfg.settings.save()
        if self.cfg.settings.data.get("emu_tile_size") == "Medium" and not self.cfg.settings.data.get("emu_fit_v1"):
            self.cfg.settings.data["emu_tile_size"] = "Fit to screen"     # the old default: now fits the screen
        self.cfg.settings.data["emu_fit_v1"] = True
        if not self.cfg.settings.data.get("game_folders_v1"):   # once: folders for emulators installed before
            for emu_id in list(self.cfg.installed.data):
                try:
                    installer.make_game_folders(self.cfg, emu_id)
                except Exception:
                    pass
            self.cfg.settings.data["game_folders_v1"] = True
            self.cfg.settings.save()
        if self.opt("image_workers") != "12":
            self.art.set_workers(int(self.opt("image_workers")))
        self.stack = []
        self.overlay = None
        self.catalog_cache = {}
        self.board = None
        self._layout = None
        # Everything sits on one canvas so the animated background shows behind all of it.
        self.body = c = tk.Canvas(self, bg=BG, highlightthickness=0, bd=0)
        c.pack(fill="both", expand=True)
        self.app.base_scaling = float(self.app.tk.call("tk", "scaling"))
        self.apply_settings(initial=True)
        self.waves = WaveBackground(c, self.opt)
        self.back_btn = tk.Label(c, text="‹  " + tr("Back"), bg=TILE, fg=TEXT, font=(UI, 12, "bold"), padx=16, pady=6,
                                 cursor="hand2")
        self.back_btn.bind("<Button-1>", lambda e: self.back())
        self.back_btn.bind("<Enter>", lambda e: self.back_btn.configure(bg=TILE_HI))
        self.back_btn.bind("<Leave>", lambda e: self.back_btn.configure(bg=TILE))
        self._back_item = c.create_window(36, 34, window=self.back_btn, anchor="w", state="hidden", tags="chrome")
        self.info_btn = tk.Label(c, text="i", bg=TILE, fg=TEXT, font=(UI, 12, "bold"), width=2, pady=3,
                                 cursor="hand2")
        self.info_btn.bind("<Button-1>", lambda e: self.show_screen_help())
        self.info_btn.bind("<Enter>", lambda e: self.info_btn.configure(bg=TILE_HI))
        self.info_btn.bind("<Leave>", lambda e: self.info_btn.configure(bg=TILE))
        self._info_item = c.create_window(0, 34, window=self.info_btn, anchor="e", tags="chrome")
        self.crumb = CanvasText(c, c.create_text(36, 34, text="", fill=MUTED, font=(UI, 12), anchor="w",
                                                 tags="chrome"))
        self.clock = CanvasText(c, c.create_text(0, 34, text="", fill=TEXT, font=(UI_LIGHT, 16), anchor="e",
                                                 tags="chrome"))
        self.status = CanvasText(c, c.create_text(0, 34, text="", fill=MUTED, font=(UI, 10), anchor="e",
                                                  tags="chrome"))
        c.bind("<Configure>", lambda e: self._relayout(), add="+")
        self.bind_all("<Escape>", lambda e: self.opt("esc_back") and self.back(), add="+")
        self.bind_all("<MouseWheel>", self._wheel, add="+")
        self.bind_all("<Button-4>", lambda e: self._wheel(e, -1), add="+")
        self.bind_all("<Button-5>", lambda e: self._wheel(e, 1), add="+")
        self._tick()
        self._last_sig = self._disk_sig()
        self.pad = controller.Gamepad()
        self._pad_held, self._pad_next = set(), {}
        self.after(500, self._pad_loop)
        self.after(1000, self._sparkle)
        self.show_home()
        if not self.opt("language_chosen"):
            self.after(400, self.language_overlay)

    def language_overlay(self):
        """First start: pick the language of the menus. English is first and already selected."""
        self.cfg.settings.data["language_chosen"] = True
        self.cfg.settings.save()

        def pick(name):
            self.close_overlay()
            if name != self.opt("language"):
                self.set_opt("language", name)
                self.refresh_current()
        self.show_overlay(tr("Choose your language"), tr("You can change it any time in Settings › Display."),
                          [(name, lambda n=name: pick(n)) for name in i18n.LANGUAGES], width=1180, info=False)

    def _sparkle(self):
        """Animate the sparkles on finished games that are on screen."""
        self._gold_tiles = [t for t in self._gold_tiles if not t.dead]
        if self._gold_tiles and self.opt("trophy_sparkle") and self.winfo_viewable():
            self._spark_t += 1
            for t in self._gold_tiles:
                try:
                    t.twinkle(self._spark_t)
                except tk.TclError:
                    t.dead = True
        self.after(110, self._sparkle)

    # ------------------------------------------------------------- basics
    def _tick(self):
        fmt = "%H:%M" if self.opt("clock_24h") else "%I:%M %p"
        self.clock.configure(text=time.strftime(fmt).lstrip("0") if self.opt("show_clock") else "")
        self.after(15000, self._tick)

    def set_status(self, text):
        self.status.configure(text=text if self.opt("show_status") else "")
        low = text.lower()
        if self.opt("sound_error") and ("failed" in low or "couldn't" in low or low.startswith("error")):
            play_sound("error")

    # ------------------------------------------------------------- game controller
    _REPEAT = {"Slow": (0.5, 0.2), "Normal": (0.38, 0.12), "Fast": (0.28, 0.07)}

    def _pad_loop(self):
        """Read the controller about 30 times a second and turn presses into actions."""
        delay = 33
        try:
            if self.opt("controller_enabled") and self.pad.available:
                player = self.opt("controller_player")
                held = self.pad.poll(None if player == "Any" else int(player), self.opt("controller_deadzone"))
                if held or self._pad_held:
                    self._pad_buttons(held)
                elif not self.pad.connected:
                    delay = 250              # nothing plugged in: check less often
            else:
                delay = 500
        except Exception:
            delay = 500
        self.after(delay, self._pad_loop)

    def _pad_buttons(self, held):
        now = time.time()
        first, every = self._REPEAT.get(self.opt("controller_repeat"), self._REPEAT["Normal"])
        for b in held:
            if b not in self._pad_held:
                self._pad_press(b)
                self._pad_next[b] = now + first
            elif b in ("up", "down", "left", "right") and now >= self._pad_next.get(b, now + 1):
                self._pad_press(b)            # holding a direction keeps moving
                self._pad_next[b] = now + every
        self._pad_held = set(held)

    def _pad_tiles(self):
        root = self.overlay if self.overlay is not None else self.body
        out, todo = [], [root]
        while todo:
            w = todo.pop(0)
            for c in w.winfo_children():
                if isinstance(c, Tile) and c.winfo_ismapped():
                    out.append(c)
                todo.append(c)
        return out

    def _pad_press(self, b):
        if not self.winfo_ismapped() or self.app.state() == "iconic":
            return
        swap = self.opt("controller_layout").startswith("Nintendo")
        if swap and b in ("a", "b"):
            b = "b" if b == "a" else "a"
        focus = self.focus_get()
        tiles = self._pad_tiles()
        if b in ("up", "down", "left", "right"):
            if isinstance(focus, Tile) and focus in tiles:
                focus.event_generate("<" + b.capitalize() + ">")
            elif tiles:
                tiles[0].focus_set()
            elif self.board and b in ("up", "down"):
                self.board.wheel(-1 if b == "up" else 1)      # screens without tiles (Settings) scroll
        elif b == "a":
            if isinstance(focus, Tile) and focus in tiles:
                focus.activate()
            elif tiles:
                tiles[0].focus_set()
        elif b == "b":
            if self.overlay is not None:
                self.close_overlay()
            else:
                self.back()
        elif b == "x":
            if self.overlay is None:
                self.show_screen_help()
        elif b == "y":
            if isinstance(focus, Tile) and focus.star is not None:     # star / unstar the game
                focus.star = not focus.star
                focus.draw()
                if focus.on_star:
                    focus.on_star(focus.star)
        elif b in ("lb", "rb"):
            if self.overlay is None and self.board and self.board.pager:
                self.board.pager(0, -1 if b == "lb" else 1)
        elif b == "start":
            self.close_overlay()
            if self.stack and self.stack[-1][0] != "menu":
                self.show_home()
        elif b == "back":
            if self.overlay is None and (not self.stack or self.stack[-1][0] != "settings"):
                self.go("settings")

    def controller_report(self):
        if not self.pad.available:
            return self.pad.error or "Controllers aren't supported on this system."
        self.pad.poll(None)
        if not self.pad.connected:
            return ("No controller found. Plug one in (or turn it on), then check again. On Windows, "
                    "Xbox controllers work directly; PlayStation and other controllers work through "
                    "Steam or DS4Windows.")
        nums = ", ".join(str(n) for n in self.pad.connected)
        return f"Controller found (player {nums}). Move with the d-pad or left stick and press A to open."

    # ------------------------------------------------------------- disk changes
    def _disk_sig(self):
        """A cheap fingerprint of what's installed and what's in the Games folder."""
        sig = [tuple(sorted(self.cfg.installed.data))]
        for root, dirs, files in os.walk(self.cfg.bios_dir):
            sig.append((root, len(files), len(dirs)))
            if len(sig) > 3000:
                break
        return hash(tuple(sig))

    def recheck_disk(self):
        """Called when AFK Echo gets focus again: if emulators or games were added or removed, redraw."""
        try:
            installer.verify_installs(self.cfg)
        except Exception:
            pass
        sig = self._disk_sig()
        if sig != getattr(self, "_last_sig", None):
            changed = hasattr(self, "_last_sig")
            self._last_sig = sig
            if changed and self.overlay is None and self.stack and \
                    self.stack[-1][0] in ("emulators", "games", "catalog", "menu"):
                self.catalog_cache.clear()
                self.refresh_current()

    # ------------------------------------------------------------- settings
    def opt(self, key):
        return self.cfg.settings.data.get(key, prefs.DEFAULTS.get(key))

    def set_opt(self, key, value):
        self.cfg.settings.data[key] = value
        self.cfg.settings.save()
        self.apply_settings(key)

    def apply_settings(self, key=None, initial=False):
        """Make settings take effect right away."""
        app = self.app
        OPTS.update(hover=self.opt("hover_focus"), badges=self.opt("show_badges"),
                    sound_select=self.opt("sound_select"),
                    accent=prefs.ACCENTS.get(self.opt("accent"), ACCENT))
        net.DOWNLOAD_TIMEOUT = prefs.TIMEOUT.get(self.opt("download_timeout"), 60)
        net.set_github_token(self.opt("github_token"))
        net.set_contact(self.opt("wiki_contact"))
        i18n.set_language(self.opt("language"))
        if hasattr(self, "back_btn"):
            self.back_btn.configure(text="‹  " + tr("Back"))
        if key in (None, "ui_scale"):
            app.tk.call("tk", "scaling", app.base_scaling * prefs.SCALE.get(self.opt("ui_scale"), 1.0))
        if key in (None, "fullscreen", "start_maximized"):
            try:
                app.attributes("-fullscreen", bool(self.opt("fullscreen")))
                if not self.opt("fullscreen") and key in (None, "start_maximized"):
                    if self.opt("start_maximized"):
                        app.state("zoomed") if OS == "windows" else app.attributes("-zoomed", True)
                    elif key == "start_maximized":
                        app.state("normal") if OS == "windows" else app.attributes("-zoomed", False)
            except tk.TclError:
                pass
        if key == "image_workers":
            self.art.set_workers(int(self.opt("image_workers")))
        if key and key.startswith(("bg_", "ripple")) and hasattr(self, "waves"):
            self.waves.restyle()
        if key in ("show_clock", "clock_24h"):
            self._tick()
        if key == "show_status" and not self.opt("show_status"):
            self.status.configure(text="")
        if initial:
            return
        self._relayout()

    def _relayout(self):
        c = self.body
        w = max(c.winfo_width(), 1)
        if (self.stack and self.stack[-1][0] == "emulators" and self.opt("emu_tile_size") not in prefs.EMU_TILE
                and getattr(self, "_emu_fit_size", None)):
            ow, oh = self._emu_fit_size
            if abs(ow - w) > 24 or abs(oh - c.winfo_height()) > 24:
                self._emu_fit_size = (w, c.winfo_height())
                if getattr(self, "_refit_job", None):
                    self.after_cancel(self._refit_job)
                self._refit_job = self.after(200, lambda: (setattr(self, "_refit_job", None),
                                                           self.stack and self.stack[-1][0] == "emulators"
                                                           and self.refresh_current()))
        back = len(self.stack) > 1
        c.itemconfigure(self._back_item, state="normal" if back else "hidden")
        c.coords(self.crumb.item, 36 + (self.back_btn.winfo_reqwidth() + 18 if back else 0), 34)
        c.itemconfigure(self.crumb.item, state="normal" if self.opt("show_crumbs") else "hidden")
        c.coords(self._info_item, w - 24, 34)
        c.coords(self.clock.item, w - 66, 34)
        c.coords(self.status.item, w - 180, 34)
        if self._layout:
            self._layout()

    def _wheel(self, e, direction=None):
        if not self.winfo_ismapped() or self.overlay is not None or not self.board:
            return
        step = direction if direction is not None else (-1 if e.delta > 0 else 1)
        self.board.wheel(step * int(self.opt("scroll_rows") or 1))

    def _clear(self):
        self.close_overlay()
        self.body.delete("fg")
        self._layout = None
        self.board = None
        for w in self.body.winfo_children():
            if w is not self.back_btn and w is not self.info_btn:
                w.destroy()

    def go(self, name, *args):
        self.stack.append((name, args))
        self._render(name, args)

    def back(self):
        if not self.winfo_ismapped():
            return
        if self.overlay:
            self.close_overlay()
            return
        if len(self.stack) > 1:
            self.stack.pop()
            name, args = self.stack[-1]
            self._render(name, args)

    def _render(self, name, args):
        self._clear()
        getattr(self, "_screen_" + name)(*args)
        self._relayout()

    def _crumbs(self, *parts):
        self.crumb.configure(text="  ›  ".join(tr(p) for p in parts))

    def show_home(self):
        self.stack = []
        self.go("menu")

    def refresh_current(self):
        if self.stack:
            name, args = self.stack[-1]
            off = self.board.offset if self.board else 0
            self._render(name, args)
            if self.board and off:
                self.board.offset = off
                self.board.layout()

    # ------------------------------------------------------------- screens
    def _screen_menu(self):
        self._crumbs("Home")
        b = Board(self)
        g = TileGrid(self.body, cols=4)
        size = 230
        tiles = [
            Tile(self.body, size, size, tr("Emulators"), icon=menu_icon("emulators", icon_joystick), command=lambda: self.go("emulators"),
                 title_size=20),
            Tile(self.body, size, size, tr("Play"), icon=menu_icon("play", icon_cartridge), command=lambda: self.go("games"),
                 title_size=20),
            Tile(self.body, size, size, tr("Settings"), icon=menu_icon("settings", icon_gear), command=lambda: self.go("settings"),
                 title_size=20),
            Tile(self.body, size, size, tr("Exit"), icon=menu_icon("exit", icon_power), command=self.exit, title_size=20),
        ]
        for i, t in enumerate(tiles):
            g.add(t, layout=False)
            b.window((0.5, (i - 1.5) * (size + 26)), 0.48, t, anchor="center")
        tiles[0].focus_set()

    def exit(self):
        if self.opt("confirm_exit"):
            self.show_overlay(tr("Close AFK Echo?"), "Any downloads still running will stop.",
                              [("Close AFK Echo", self.app.quit_app), ("Cancel", self.close_overlay)])
        else:
            self.app.quit_app()

    def _console_state(self, cid):
        c = catalog.CONSOLE_BY_ID[cid]
        if c.get("experimental"):
            return "future", None
        eid = self.app._emulator_for(cid)
        if eid:
            return ("update" if eid in self.app.updates else "ready"), eid
        return "missing", self.app._emulator_for(cid, installed_only=False)

    def _screen_emulators(self):
        self._crumbs("Home", "Emulators")
        b = Board(self, scroll=True)
        b.text((0, 36), 92, "Emulators", TEXT, (UI_LIGHT, 30))
        if self.opt("emu_tile_size") in prefs.EMU_TILE:
            b.text((0, 36), 128, "Pick a system: download its emulator, or open its games once it's installed.",
                   MUTED, (UI, 11))
        shown = []
        for m in catalog.makers_in_order():
            for c in [c for c in catalog.CONSOLES if c["maker"] == m]:
                state, eid = self._console_state(c["id"])
                if state == "future" and not self.opt("show_future"):
                    continue
                if self.opt("installed_only") and state not in ("ready", "update"):
                    continue
                shown.append((c, state, eid))
        size = self.opt("emu_tile_size")
        if size in prefs.EMU_TILE:
            tw, th, pic = prefs.EMU_TILE[size]
            gap, top_text, title_size, grid_y = 18, True, 11, 160
        else:   # "Fit to screen": as big as possible while every system fits without scrolling
            self.update_idletasks()
            W, H = self.body.winfo_width(), self.body.winfo_height()
            self._emu_fit_size = (W, H)
            grid_y = 124
            tw, th, gap = fit_tiles(len(shown), max(W, 600) - 60, max(H, 400) - grid_y - 44)
            top_text = tw >= 175
            title_size = 11 if tw >= 150 else 10 if tw >= 115 else 9
            # room for the picture: what's left after the maker line, two lines of name and the emulator line
            pic = th - 30 - (24 if top_text else 0) - 2 * (title_size + 6) - (16 if tw >= 130 else 0)
        g = TileGrid(self.body, cols=4, gap=gap)
        tiles = []
        for c, state, eid in shown:
            if state == "future":
                sub, badge, col = tr("Not released yet"), "SOON", MUTED
            elif state == "ready":
                sub, badge, col = catalog.EMULATORS[eid]["name"], "READY", GOOD
            elif state == "update":
                sub, badge, col = catalog.EMULATORS[eid]["name"], "UPDATE", WARN
            else:
                sub, badge, col = (catalog.EMULATORS[eid]["name"] if eid else ""), None, None
            if c.get("test") and state != "future":
                badge, col = "TEST", WARN            # only early research emulators exist for this system
            initials = "".join(w[0] for w in re.findall(r"[A-Za-z0-9]+", c["name"].split(" (")[0])[:3]).upper()
            name = c["name"].split(" (")[0]
            if tw < 130:
                sub = ""      # small tiles: picture and a short name only (the pop-up has the rest)
                first = re.split(r" / | & ", name)[0]
                name = first if len(first) >= 5 else name
            t = Tile(self.body, tw, th, name, sub, pic_h=pic, dim=(state == "future"),
                     glyph=initials, top=f"{c['maker']}  ·  {c['year']}" if top_text else None,
                     badge=badge, badge_color=col, title_size=title_size,
                     command=lambda cid=c["id"]: self.open_system(cid))
            g.add(t, layout=False)
            tiles.append(t)
            self.art.system_icon(c["id"], pic - 4, lambda img, t=t: t.winfo_exists() and img and t.set_image(img))
        b.grid(tiles, tw, th, gap, grid_y, g)
        if not tiles:
            b.text((0.5, 0), 0.45, "No systems to show. Change what's listed in Settings › Emulators.", MUTED,
                   (UI, 14), anchor="center")
        if tiles:
            tiles[0].focus_set()

    def open_system(self, cid):
        state, eid = self._console_state(cid)
        if state == "future":
            c = catalog.CONSOLE_BY_ID[cid]
            self.show_overlay(c["name"], c["experimental"], [("Close", self.close_overlay)])
        elif state in ("ready", "update"):
            self.go("catalog", cid)
        else:
            self.emulator_overlay(cid)

    # ------------------------------------------------------------- overlays
    def _snapshot(self):
        """A blurred, darkened picture of the current screen to sit behind a pop-up (None if unavailable)."""
        if not self.opt("blur_popups") or Image is None:
            return None
        try:
            from PIL import ImageGrab, ImageFilter, ImageEnhance
            self.update_idletasks()
            c = self.body
            x, y, w, h = c.winfo_rootx(), c.winfo_rooty(), c.winfo_width(), c.winfo_height()
            k = 1.0
            if OS == "windows":   # Windows may report scaled coordinates; the screenshot uses real pixels
                import ctypes
                try:
                    if not ctypes.windll.user32.IsProcessDPIAware():
                        k = ctypes.windll.user32.GetDpiForWindow(self.app.winfo_id()) / 96.0 or 1.0
                except Exception:
                    k = 1.0
            im = ImageGrab.grab(bbox=(int(x * k), int(y * k), int((x + w) * k), int((y + h) * k)),
                                all_screens=(OS == "windows"))
            small = im.convert("RGB").resize((max(1, w // 6), max(1, h // 6)))
            small = small.filter(ImageFilter.GaussianBlur(3))
            im = ImageEnhance.Brightness(small.resize((w, h), Image.BILINEAR)).enhance(0.55)
            return ImageTk.PhotoImage(im)
        except Exception:
            return None

    def show_screen_help(self):
        if not self.stack:
            return
        title, text = guide.screen_text(self.stack[-1][0])
        self.show_overlay(tr("How to use: {title}", title=tr(title)), text, [("Got it", self.close_overlay)], width=760,
                          info=False)

    def show_overlay(self, title, text, buttons, width=620, info=True):
        # Reuse the blurred picture when one pop-up replaces another.
        snap = getattr(self.overlay, "snap", None) if self.overlay is not None else None
        self.close_overlay()
        snap = snap or self._snapshot()
        shade = tk.Canvas(self.body, bg="#03050b", highlightthickness=0, bd=0)
        shade.place(relx=0, rely=0, relwidth=1, relheight=1)
        shade.snap = snap
        if snap is not None:
            shade.create_image(0, 0, image=snap, anchor="nw")
        box = tk.Frame(shade, bg=BG2, highlightthickness=1, highlightbackground=LINE, padx=30, pady=26)
        box.place(relx=0.5, rely=0.5, anchor="center", width=width)
        tk.Label(box, text=title, bg=BG2, fg=TEXT, font=(UI_LIGHT, 22), wraplength=width - 110,
                 justify="left").pack(anchor="w")
        body = tk.Label(box, text=tr(text), bg=BG2, fg=MUTED, font=(UI, 11), wraplength=width - 60, justify="left")
        body.pack(anchor="w", pady=(8, 16))
        if info:
            # "i": shows (or hides) what each button in this pop-up does.
            emu_names = [catalog.EMULATORS[e]["name"][:22] for e in catalog.EMULATORS]
            tips = tk.Label(box, text=guide.popup_text([b[0] for b in buttons], emu_names), bg="#141c38",
                            fg=TEXT, font=(UI, 10), wraplength=width - 80, justify="left", padx=10, pady=8)
            ib = tk.Label(box, text="i", bg=TILE, fg=TEXT, font=(UI, 12, "bold"), width=2, pady=3, cursor="hand2")
            ib.place(relx=1.0, x=6, y=-10, anchor="ne")

            def toggle(e):
                if tips.winfo_ismapped():
                    tips.pack_forget()
                else:
                    tips.pack(anchor="w", fill="x", after=body, pady=(0, 12))
            ib.bind("<Button-1>", toggle)
        extra = tk.Frame(box, bg=BG2)
        extra.pack(fill="x")
        row = tk.Frame(box, bg=BG2)
        row.pack(fill="x", pady=(14, 0))
        g = TileGrid(row, cols=max(1, len(buttons)), gap=10)
        first = None
        for label, cmd in buttons:
            bw = min(170, (width - 60) // max(1, len(buttons)) - 12)
            t = g.add(Tile(row, bw, 52, tr(label), command=cmd, pic_h=0, title_size=11, bg=BG2))
            first = first or t
        shade.bind("<Button-1>", lambda e: self.close_overlay() if e.widget is shade else None)
        self.overlay = shade
        if first:
            first.focus_set()
        return box, body, extra, row

    def close_overlay(self):
        if self.overlay is not None:
            self.overlay.destroy()
            self.overlay = None

    def _progress(self, parent):
        bar = ttk.Progressbar(parent, mode="determinate", maximum=100, length=540)
        bar.pack(fill="x", pady=(4, 2))
        pct = tk.Label(parent, text="0%", bg=BG2, fg=TEXT, font=(UI, 12, "bold"))
        pct.pack(anchor="e")

        def update(done, total, label=""):
            if not bar.winfo_exists():
                return
            if total:
                p = int(done * 100 / total)
                bar.configure(value=p)
                pct.configure(text=f"{p}%   {label}{done / 1048576:.1f} of {total / 1048576:.1f} MB")
            else:
                bar.configure(mode="indeterminate")
                bar.start(12)
                pct.configure(text=f"{label}{done / 1048576:.1f} MB")
        return update

    # ------------------------------------------------------------- download every emulator
    def download_all_overlay(self):
        """Settings › Emulators › Download all emulators: work out what's missing and how big it is,
        then ask before downloading anything."""
        if getattr(self, "_all_job", None):
            self._all_progress_overlay()
            return
        box, body, extra, row = self.show_overlay(tr("Download all emulators"),
                                                  tr("Checking which emulators you don't have yet..."),
                                                  [("Cancel", self.close_overlay)], width=760)
        installed = {e for e, r in self.cfg.installed.data.items() if e in catalog.EMULATORS}
        recommended = []
        for c in catalog.CONSOLES:
            emus = [e for e in c["emulators"] if e in catalog.EMULATORS]
            pref = (self.cfg.settings.data.get("preferred_emulator") or {}).get(c["id"])
            if emus and not c.get("experimental"):
                recommended.append(pref if pref in emus else emus[0])
        wanted = [e for e in catalog.EMULATORS if e not in installed]

        def work():
            from concurrent.futures import ThreadPoolExecutor as Pool

            def look(eid):
                emu = catalog.EMULATORS[eid]
                if emu["source"] == "page":
                    return eid, "page", None
                try:
                    rel = catalog.latest_release(eid)
                except catalog.NoDownload:
                    return eid, "page", None
                except Exception:
                    return eid, "unknown", None       # couldn't check now: tried again when downloading
                if not rel.size and rel.url:
                    rel.size = net.content_length(rel.url)
                return eid, "ok", rel
            with Pool(6) as pool:
                return list(pool.map(look, wanted))

        def show(found):
            if not body.winfo_exists():
                return
            auto = [(e, r) for e, kind, r in found if kind in ("ok", "unknown")]
            manual = [e for e, kind, r in found if kind == "page"]
            rec = [(e, r) for e, r in auto if e in recommended]

            def size_of(items):
                total = sum(r.size for e, r in items if r and r.size)
                unknown = sum(1 for e, r in items if not (r and r.size))
                return total, unknown

            def gb(n):
                return f"{n / 1073741824:.1f} GB" if n >= 1073741824 else f"{n / 1048576:.0f} MB"
            if not auto:
                self.show_overlay(tr("Download all emulators"),
                                  tr("Every emulator AFK Echo can download by itself is already installed.") +
                                  ("\n\n" + tr("{n} more can only be downloaded from their own websites.",
                                                n=len(manual)) if manual else ""),
                                  [("Close", self.close_overlay)], width=760)
                return
            t_all, u_all = size_of(auto)
            t_rec, u_rec = size_of(rec)
            lines = [tr("All emulators: {n} to download, about {size}.", n=len(auto), size=gb(t_all))]
            if rec and len(rec) < len(auto):
                lines.append(tr("Recommended only (one per system): {n}, about {size}.", n=len(rec), size=gb(t_rec)))
            if u_all:
                lines.append(tr("The size of {n} of them isn't known until they download.", n=u_all))
            lines.append(tr("Skipped: {n} already installed.", n=len(installed)))
            if manual:
                lines.append(tr("{n} can only be downloaded from their own websites, so they're not included.",
                                n=len(manual)))
            buttons = [("Download all", lambda: self.download_all(auto))]
            if rec and len(rec) < len(auto):
                buttons.append(("Recommended only", lambda: self.download_all(rec)))
            buttons.append(("Cancel", self.close_overlay))
            self.show_overlay(tr("Download all emulators"), "\n".join(lines), buttons, width=760)
        self.app.run_bg(work, show, lambda e: body.winfo_exists() and body.configure(text=str(e)))

    def download_all(self, items):
        """Install the given (emulator, release) pairs one after another in the background."""
        order = sorted(items, key=lambda it: (it[0] != "retroarch", catalog.EMULATORS[it[0]]["name"].lower()))
        job = self._all_job = dict(items=order, i=0, name="", done=0, total=0, ok=[], failed=[], stop=False)

        class Stopped(Exception):
            pass

        def progress(d, t):
            if job["stop"]:
                raise Stopped()
            job["done"], job["total"] = d, t
            now = time.time()
            if now - job.get("shown", 0) > 0.25:        # a few screen updates a second is plenty
                job["shown"] = now
                self.app.ui(self._all_tick)

        def work():
            for i, (eid, rel) in enumerate(order):
                if job["stop"]:
                    break
                job.update(i=i, name=catalog.EMULATORS[eid]["name"], done=0, total=(rel.size if rel else 0))
                self.app.ui(self._all_tick)
                if eid in self.cfg.installed.data:       # e.g. RetroArch, installed along with a core
                    continue
                self.app.busy.add(eid)
                try:
                    installer.install(self.cfg, eid, rel, progress=progress,
                                      log=lambda m: self.app.ui(self.set_status, m))
                    job["ok"].append(eid)
                    self.app.updates.pop(eid, None)
                except Stopped:
                    break
                except Exception as e:
                    job["failed"].append((eid, str(e)))
                finally:
                    self.app.busy.discard(eid)
            return job

        def done(job):
            self._all_job = None
            if self.opt("sound_done"):
                play_sound("done")
            if self.stack and self.stack[-1][0] == "emulators":
                self.refresh_current()
            text = tr("Installed {n} emulators.", n=len(job["ok"]))
            if job["stop"]:
                text += " " + tr("Stopped before the rest.")
            if job["failed"]:
                text += "\n\n" + tr("These didn't install:") + "\n" + "\n".join(
                    f"• {catalog.EMULATORS[e]['name']}: {msg[:120]}" for e, msg in job["failed"][:8])
            self.set_status(tr("Installed {n} emulators.", n=len(job["ok"])))
            self.show_overlay(tr("Download all emulators"), text, [("Close", self.close_overlay)], width=760)

        def fail(e):
            self._all_job = None
            self.show_overlay(tr("Download failed"), str(e), [("Close", self.close_overlay)])
        self.app.run_bg(work, done, fail)
        self._all_progress_overlay()

    def _all_progress_overlay(self):
        job = self._all_job
        if not job:
            return

        def stop():
            job["stop"] = True
            self.close_overlay()
            self.set_status(tr("Stopping after the current download..."))
        box, body, extra, row = self.show_overlay(tr("Downloading all emulators"), "",
                                                  [("Run in background", self.close_overlay), ("Stop", stop)],
                                                  width=760)
        self._all_widgets = (body, self._progress(extra))
        self._all_tick()

    def _all_tick(self):
        job = self._all_job
        if not job:
            return
        line = tr("{i} of {n}: {name}", i=job["i"] + 1, n=len(job["items"]), name=job["name"])
        self.set_status(tr("Downloading all emulators") + f" · {line}")
        body, update = getattr(self, "_all_widgets", (None, None))
        if body is not None and body.winfo_exists():
            body.configure(text=line)
            update(job["done"], job["total"])

    def emulator_overlay(self, cid):
        c = catalog.CONSOLE_BY_ID[cid]
        eid = self.app._emulator_for(cid, installed_only=False)
        emu = catalog.EMULATORS[eid]
        others = [e for e in c["emulators"] if e != eid]
        text = f"{emu['desc']}"
        if c.get("test"):
            text = c["test"] + "\n\n" + text
        if emu.get("note"):
            text += f"\n\n{emu['note']}"
        manual = emu["source"] == "page"
        buttons = [("Open download page" if manual else "Download", lambda: self.download_emulator(cid, eid)),
                   ("Games", lambda: (self.close_overlay(), self.go("catalog", cid)))]
        if others:
            buttons.append(("Other emulators", lambda: self.choose_emulator(cid)))
        buttons.append(("Cancel", self.close_overlay))
        self.show_overlay(f"{c['name'].split(' (')[0]}  ·  {emu['name']}", text, buttons)

    def choose_emulator(self, cid):
        c = catalog.CONSOLE_BY_ID[cid]

        def pick(e):
            self.cfg.settings.data.setdefault("preferred_emulator", {})[cid] = e
            self.cfg.settings.save()
            self.close_overlay()
            self.refresh_current()
            self.open_system(cid)
        buttons = [(catalog.EMULATORS[e]["name"][:22], lambda e=e: pick(e)) for e in c["emulators"][:4]]
        self.show_overlay(tr("Choose an emulator for {name}", name=c["name"].split(" (")[0]),
                          "The first one is the recommended choice.", buttons, width=820)

    def manual_guide(self, eid, page=None):
        """Step-by-step pop-up for an emulator that has to be downloaded from its own website."""
        emu = catalog.EMULATORS[eid]
        page = page or emu.get("page") or emu.get("site")
        folder = installer.install_dir(self.cfg, eid)
        exe = (emu.get("exe", {}).get(OS) or [""])[0]
        exe = "" if "*" in exe else exe
        hint = manual.file_hint(eid, OS) or tr("the version for your system (64-bit if there is a choice), "
                                               "usually a .zip file")
        steps = [tr("Press Open download page. The official {name} website opens in your browser.", name=emu["name"]),
                 tr("Download {file}.", file=hint),
                 tr("Press Open folder. It opens the folder AFK Echo made for it: {folder}", folder=folder),
                 tr("Unpack (extract) everything from the download into that folder. If it's an installer "
                    "(.exe), run it and choose that folder as the install location.")]
        steps += manual.extras(eid)
        steps.append(tr("Come back to AFK Echo. It finds {exe} in the folder by itself, or press Check now, and "
                        "{name} shows as installed.", exe=exe or tr("the program"), name=emu["name"]))
        text = "\n\n".join(f"{i}.  {t}" for i, t in enumerate(steps, 1))

        def open_page():
            if page:
                webbrowser.open(page)

        def open_folder():
            os.makedirs(folder, exist_ok=True)
            installer.open_path(folder)

        def check():
            rec = installer.detect_manual_install(self.cfg, eid)
            if rec:
                self.set_status(f"{emu['name']} is installed.")
                self.show_overlay(tr("{name} is ready", name=emu["name"]),
                                  tr("Found {name}. It's installed and ready to use.", name=emu["name"]),
                                  [("Close", lambda: (self.close_overlay(), self.refresh_current()))])
            else:
                self.show_overlay(tr("Set up {name}", name=emu["name"]),
                                  tr("{name} isn't in {folder} yet. Unpack the download there, then press "
                                     "Check now again.", name=emu["name"], folder=folder),
                                  [("Back to the steps", lambda: self.manual_guide(eid, page)),
                                   ("Open folder", open_folder), ("Close", self.close_overlay)])
        os.makedirs(folder, exist_ok=True)
        self.show_overlay(tr("Set up {name}", name=emu["name"]), text,
                          [("Open download page", open_page), ("Open folder", open_folder),
                           ("Check now", check), ("Close", self.close_overlay)], width=980)

    def download_emulator(self, cid, eid):
        emu = catalog.EMULATORS[eid]
        if emu["source"] == "page":
            self.close_overlay()
            self.app.manual_install(eid, emu["page"])
            return
        box, body, extra, row = self.show_overlay(tr("Downloading {name}", name=emu["name"]),
                                                  "Getting the latest version from the official source...",
                                                  [("Run in background", self.close_overlay)])
        update = self._progress(extra)
        self.app.busy.add(eid)

        def work():
            rel = self.app.updates.get(eid) or catalog.latest_release(eid)
            self.app.ui(lambda: body.winfo_exists() and body.configure(text=tr("Version {v}", v=rel.version)))
            return installer.install(self.cfg, eid, rel,
                                     progress=lambda d, t: self.app.ui(update, d, t),
                                     log=lambda m: self.app.ui(self.set_status, m))

        def done(rec):
            self.app.busy.discard(eid)
            self.app.updates.pop(eid, None)
            self.set_status(f"{emu['name']} is installed.")
            if self.stack and self.stack[-1][0] == "emulators":
                self.refresh_current()
            if self.opt("sound_done"):
                play_sound("done")
            if self.opt("open_catalog_after_install"):
                self.show_overlay(tr("{name} is ready", name=emu["name"]), "Open the game catalog for this system?",
                                  [("Open games", lambda: (self.close_overlay(), self.go("catalog", cid))),
                                   ("Close", self.close_overlay)])

        def fail(e):
            self.app.busy.discard(eid)
            if isinstance(e, catalog.NoDownload):
                self.show_overlay(f"{emu['name']}", str(e), [
                    ("Open download page", lambda: (self.close_overlay(), self.app.manual_install(eid, e.page))),
                    ("Close", self.close_overlay)])
            else:
                page = emu.get("page") or emu.get("site")
                buttons = [("Try again", lambda: self.download_emulator(cid, eid))]
                if page:
                    buttons.append(("Open download page",
                                    lambda: (self.close_overlay(), self.app.manual_install(eid, page))))
                buttons.append(("Close", self.close_overlay))
                self.show_overlay(tr("Download failed"), str(e), buttons)
        self.app.run_bg(work, done, fail)

    # ------------------------------------------------------------- catalogs
    def _load_games(self, cid, done):
        """Load (and on first use download) the game list for a system in the background."""
        c = catalog.CONSOLE_BY_ID[cid]

        def work():
            if games.GameDatabase.available(cid) and (self.app.db.load(cid) is None or self.app.db.is_stale(cid)):
                self.app.ui(self.set_status, f"Downloading the {c['name']} game list...")
                try:
                    self.app.db.fetch(cid)
                except net.NetError as e:
                    self.app.ui(self.set_status, f"Couldn't download the game list: {e}")
            for plat in c.get("hh") or []:
                if not self.app.hh.load(plat).get("complete"):
                    self.app.ui(self.set_status, "Downloading the free homebrew list...")
                    try:
                        self.app.hh.refresh(plat)
                    except net.NetError:
                        pass
            return games.list_games(self.cfg, self.app.hh, cid, db=self.app.db)
        self.app.run_bg(work, done, lambda e: self.set_status(f"Couldn't load games: {e}"))

    def _emulator_button(self, cid):
        """Button next to a system's name: start its emulator on its own, or offer to install it."""
        eid = self.app._emulator_for(cid)
        if eid:
            text, color = "▶  " + tr("Open {name}", name=catalog.EMULATORS[eid]["name"]), OPTS["accent"]

            def click(e):
                self.app.current = cid
                if self.app.launch_emulator(eid) is not None and self.opt("minimize_on_launch"):
                    self.app.after(800, self.app.iconify)
        else:
            eid = self.app._emulator_for(cid, installed_only=False)
            if not eid:
                return None
            text, color = "+  " + tr("Install {name}", name=catalog.EMULATORS[eid]["name"]), TILE

            def click(e):
                self.emulator_overlay(cid)
        btn = tk.Label(self.body, text=text, bg=color, fg=TEXT, font=(UI, 10, "bold"), padx=14, pady=6,
                       cursor="hand2")
        btn.bind("<Button-1>", click)
        return btn

    def _search_row(self, b, query, filters, flt, on_change):
        """Search box plus filter buttons, placed straight on the background."""
        qv = tk.StringVar(value=query)
        ent = tk.Entry(self.body, textvariable=qv, bg=TILE, fg=TEXT, insertbackground=TEXT, relief="flat",
                       font=(UI, 12), width=30, highlightthickness=1, highlightbackground=LINE,
                       highlightcolor=OPTS["accent"])
        parts = [ent, ("text", "Search", MUTED, (UI, 10))]
        for name in filters:
            btn = tk.Label(self.body, text=tr(name), bg=OPTS["accent"] if name == flt else TILE, fg=TEXT,
                           font=(UI, 10, "bold"), padx=12, pady=5, cursor="hand2")
            btn.bind("<Button-1>", lambda e, n=name: on_change(qv.get(), n))
            parts.append(btn)
        b.row((0, 36), 140, parts)
        ent.bind("<Return>", lambda e: on_change(qv.get(), flt))
        ent.bind("<Down>", lambda e: b.tiles and b.tiles[0].focus_set())
        return ent

    # ------------------------------------------------------------- favorites
    @staticmethod
    def fav_key(g):
        return f"{g.console}:{games.norm_title(g.title)}"

    def is_fav(self, g):
        return self.fav_key(g) in (self.opt("favorites") or [])

    def set_fav(self, g, on):
        favs = [f for f in (self.opt("favorites") or []) if f != self.fav_key(g)]
        if on:
            favs.append(self.fav_key(g))
        self.cfg.settings.data["favorites"] = favs
        self.cfg.settings.save()
        self.set_status(f"{'Added' if on else 'Removed'} {g.title} {'to' if on else 'from'} favorites.")

    def _screen_catalog(self, cid, page=0, query="", flt=None):
        flt = flt or self.opt("catalog_filter") or "All"
        if flt not in ("All", "My games"):      # the "Free homebrew" button was removed
            flt = "All"
        c = catalog.CONSOLE_BY_ID[cid]
        self.app.current = cid
        self._crumbs("Home", "Emulators", c["name"].split(" (")[0])
        b = Board(self)
        title = ("text", c["name"].split(" (")[0], TEXT, (UI_LIGHT, 30))
        launch = self._emulator_button(cid)
        b.row((0, 36), 92, [title, launch] if launch else [title], gap=18)
        self._search_row(b, query, ("All", "My games"), flt,
                         lambda q, n: self._replace("catalog", cid, 0, q, n))
        info = b.text((1, -36), 140, "", MUTED, (UI, 10), anchor="e")

        def show(lst):
            if self.board is not b:
                return
            self.catalog_cache[cid] = lst
            q = query.strip().lower()
            items = [g for g in lst if (not q or q in g.title.lower())]
            if not self.opt("show_not_owned"):
                items = [g for g in items if g.path or g.remote]
            if not self.opt("show_homebrew"):
                items = [g for g in items if g.path or not g.remote]
            region = self.opt("region")
            if region and region != "Any":
                items = [g for g in items if g.path or g.remote or
                         any(region in r for r in (g.info or {}).get("regions", []))]
            if flt == "My games":
                items = [g for g in items if g.path]
            self._cover_grid(b, info, items, page,
                             lambda p: self._replace("catalog", cid, p, query, flt), self.game_overlay)
        if cid in self.catalog_cache:
            show(self.catalog_cache[cid])
        else:
            b.text((0.5, 0), 60, "Loading games...", MUTED, (UI, 14), anchor="n", after=True)
            b.grid_y = 180
        self._load_games(cid, show)

    def _replace(self, name, *args):
        if self.stack:
            self.stack[-1] = (name, args)
        self._render(name, args)

    def _cover_grid(self, b, info, items, page, goto, on_click, on_fav=None):
        b.clear_grid()
        self.update_idletasks()
        tw, th, pic = prefs.COVER.get(self.opt("cover_size"), prefs.COVER["Medium"])
        gap, top = 16, 180
        w, h = max(self.body.winfo_width(), 900), max(self.body.winfo_height(), 500)
        cols = max(2, (w - 60 + gap) // (tw + gap))
        rows = max(1, (h - top - 50) // (th + gap))
        per = cols * rows
        pages = max(1, -(-len(items) // per))
        page = min(page, pages - 1)
        info.configure(text=tr("{n} games   ·   page {p} of {pages}", n=f"{len(items):,}", p=page + 1, pages=pages))

        def edge(dx, dy):
            if dx > 0 or dy > 0:
                if page + 1 < pages:
                    goto(page + 1)
            elif page > 0:
                goto(page - 1)
        g = TileGrid(self.body, cols=cols, gap=gap, on_edge=edge)
        b.pager = edge            # the mouse wheel flips pages
        tiles = []
        for game in items[page * per:(page + 1) * per]:
            if game.path:
                badge, col = "PLAY", GOOD
                if game.status == "Update available":
                    badge, col = "UPDATE", WARN
            elif game.remote:
                badge, col = "FREE", OPTS["accent"]
            else:
                badge, col = "NOT OWNED", MUTED       # commercial game you don't have a copy of
            sub = game.developer or ", ".join((game.info or {}).get("regions", [])[:2])
            t = g.add(Tile(self.body, tw, th, game.title, sub, pic_h=pic, title_size=10, badge=badge,
                           badge_color=col, command=lambda gm=game: on_click(gm), snug=True,
                           star=self.is_fav(game), gold=bool(game.path) and self.trophies.is_complete(game),
                           on_star=lambda on, gm=game: (self.set_fav(gm, on), on_fav and on_fav())),
                      layout=False)
            t.game = game
            if t.gold:
                self._gold_tiles.append(t)
            self.art.cover(game, tw - 24, pic - 6, lambda img, t=t: t.winfo_exists() and img and t.set_image(img),
                           alive=lambda t=t: not t.dead)
            tiles.append(t)
        b.grid(tiles, tw, th, gap, top, g, max_cols=cols)
        # Load the next two pages' covers in the background so flipping pages is instant.
        for game in items[(page + 1) * per:(page + 3) * per]:
            self.art.cover(game, tw - 24, pic - 6, prefetch=True)
        if not items:
            b.text((0.5, 0), 40, "No games here yet.", MUTED, (UI, 14), anchor="n", after=True)
        nav = [(label, p) for label, p in (("‹  " + tr("Previous"), page - 1), (tr("Next") + "  ›", page + 1)) if 0 <= p < pages]
        for i, (label, p) in enumerate(nav):
            btn = tk.Label(self.body, text=label, bg=TILE, fg=TEXT, font=(UI, 11, "bold"), padx=16, pady=6,
                           cursor="hand2")
            btn.bind("<Button-1>", lambda e, p=p: goto(p))
            x = 0 if len(nav) == 1 else (-75 if i == 0 else 75)
            b.window((0.5, x), 0, btn, anchor="n", after=True)
        b.layout()
        if tiles:
            tiles[0].focus_set()

    def _all_known_games(self, progress):
        """Every game in every system's game list (downloading lists that are missing), without the
        ones you own. Kept in memory, so searching and paging stay quick."""
        cache = getattr(self, "_all_games", None)
        if cache is not None:
            return cache
        ids = [c["id"] for c in catalog.CONSOLES
               if not c.get("experimental") and games.GameDatabase.available(c["id"])]
        out = []
        for i, cid in enumerate(ids):
            c = catalog.CONSOLE_BY_ID[cid]
            if self.app.db.outdated(cid):
                progress(f"Getting game lists: {i + 1} of {len(ids)} ({c['name']})...")
                try:
                    self.app.db.fetch(cid)
                except Exception:
                    pass
            short = c["name"].split(" (")[0]
            for k, e in ((self.app.db.load(cid) or {}).get("games") or {}).items():
                out.append(games.Game(key="db:" + k, console=cid, title=e["title"], source="Game list",
                                      developer=short, status="Not owned", info=e))
        self._all_games = out
        return out

    def _screen_games(self, page=0, query="", flt="Mine"):
        if flt not in ("Mine", "Favorites", "All"):
            flt = "Mine"
        self._crumbs("Home", "Play")
        b = Board(self)
        b.text((0, 36), 92, "Play", TEXT, (UI_LIGHT, 30))
        b.text((1, -36), 100, "Every game for every system" if flt == "All" else
               tr("From your Games folder: {path}", path=self.cfg.bios_dir), MUTED, (UI, 10), anchor="e")
        self._search_row(b, query, ("Mine", "Favorites", "All"), flt,
                         lambda q, n: self._replace("games", 0, q, n))
        info = b.text((1, -36), 140, "", MUTED, (UI, 10), anchor="e")
        waiting = b.text((0.5, 0), 60, "Looking for your games..." if flt != "All" else
                         "Loading every game list...", MUTED, (UI, 14), anchor="n", after=True)
        b.grid_y = 180

        def progress(text):
            self.app.ui(lambda: self.board is b and waiting.configure(text=text))

        def work():
            out = []
            loose = games.loose_games(self.cfg, self.app.db)
            for c in catalog.CONSOLES:
                if c.get("experimental"):
                    continue
                found = games.scan_roms(self.cfg, c["id"], loose=loose)
                if found and games.GameDatabase.available(c["id"]) and self.app.db.outdated(c["id"]):
                    try:      # get the facts (year, developer...) for systems you have games for
                        self.app.ui(self.set_status, f"Getting game details for {c['name']}...")
                        self.app.db.fetch(c["id"])
                        self.app.ui(self.set_status, "")
                    except Exception:
                        pass
                db_entries = (self.app.db.load(c["id"]) or {}).get("games", {})
                for p in found:
                    t = games.nice_title(p)
                    out.append(games.Game(key="local:" + p, console=c["id"], title=t, source="Your files",
                                          path=p, status="Downloaded",
                                          info=db_entries.get(games.norm_title(t), {}),
                                          developer=c["name"].split(" (")[0]))
            for key, rec in self.cfg.games.data.items():
                if os.path.exists(rec.get("path", "")):
                    cid = next((c["id"] for c in catalog.CONSOLES
                                if rec["path"].lower().endswith(tuple(c["ext"])) and
                                os.path.abspath(rec["path"]).startswith(
                                    os.path.abspath(self.cfg.console_rom_dir(c["id"])))), None)
                    if cid:
                        out.append(games.Game(key=key, console=cid, title=games.nice_title(rec["path"]).split("__")[-1],
                                              source="Free homebrew", path=rec["path"], status="Downloaded",
                                              developer=catalog.CONSOLE_BY_ID[cid]["name"].split(" (")[0]))
            if flt == "All":      # add every other known game; the ones you own stay first in the list
                mine = {(g.console, games.norm_title(g.title)) for g in out}
                out += [g for g in self._all_known_games(progress)
                        if (g.console, games.norm_title(g.title)) not in mine]
            out.sort(key=lambda g: g.title.lower())
            return out

        def done(lst):
            if self.board is not b:
                return
            q = query.strip().lower()
            if q:
                lst = [g for g in lst if q in g.title.lower() or q in (g.developer or "").lower()]
            favs = set(self.opt("favorites") or [])
            is_fav = lambda g: self.fav_key(g) in favs     # noqa: E731 - a set is much faster for big lists
            if flt == "Favorites":
                lst = [g for g in lst if is_fav(g)]
            order = self.opt("games_sort")
            if order == "System":
                lst.sort(key=lambda g: (g.developer or "", g.title.lower()))
            elif order == "Newest first":
                lst.sort(key=lambda g: -(os.path.getmtime(g.path) if g.path and os.path.exists(g.path) else 0))
            if self.opt("favorites_first"):
                lst.sort(key=lambda g: not is_fav(g))   # stable: keeps the order above within each group
            if flt == "All":
                lst.sort(key=lambda g: not g.path)      # games you have come before the rest
            self._cover_grid(b, info, lst, page, lambda p: self._replace("games", p, query, flt),
                             self.game_overlay,
                             on_fav=lambda: self.after(150, lambda: self._replace("games", page, query, flt)))
        self.app.run_bg(work, done)

    # ------------------------------------------------------------- settings screen
    def _screen_settings(self, cat="Display"):
        self._crumbs("Home", "Settings")
        b = Board(self, scroll=True)
        b.clip_top = 150
        b.text((0, 36), 92, "Settings", TEXT, (UI_LIGHT, 30))
        b.text((0, 36), 126, "Changes are saved and take effect right away.", MUTED, (UI, 11))
        # Categories down the left.
        for i, (name, _rows) in enumerate(prefs.CATEGORIES):
            lab = tk.Label(self.body, text=tr(name), bg=OPTS["accent"] if name == cat else TILE, fg=TEXT,
                           font=(UI, 11, "bold"), width=16, anchor="w", padx=14, pady=7, cursor="hand2")
            lab.bind("<Button-1>", lambda e, n=name: self._replace("settings", n))
            b.window((0, 36), 176 + i * 46, lab, anchor="w")
        rows = dict(prefs.CATEGORIES)[cat]
        y = 176
        x0 = 300
        for key, label, help_text, kind, options in rows:
            if kind == "systems":
                y = self._system_rows(b, x0, y)
                continue
            b.text((0, x0), y - (9 if help_text else 0), label, TEXT, (UI, 12, "bold"), scroll=True)
            if help_text:
                b.text((0, x0), y + 13, help_text, MUTED, (UI, 9), scroll=True, width=520)
            ctl = self._setting_control(key, kind, options, label)
            if ctl is not None:
                b.window((1, -60), y, ctl, anchor="e", scroll=True)
            y += 66
        if cat == "About":
            b.text((0, x0), y + 10, f"AFK Echo {APP_VERSION}\n" + tr("Emulators, games and settings live in:") + f"\n{self.cfg.home}",
                   MUTED, (UI, 10), scroll=True)

    def _pill(self, text, on=False, cmd=None, width=None):
        lab = tk.Label(self.body, text=text, bg=OPTS["accent"] if on else TILE, fg=TEXT, font=(UI, 10, "bold"),
                       padx=14, pady=6, cursor="hand2", width=width)
        if cmd:
            lab.bind("<Button-1>", cmd)
        lab.bind("<Enter>", lambda e: not on and lab.configure(bg=TILE_HI))
        lab.bind("<Leave>", lambda e: not on and lab.configure(bg=TILE))
        return lab

    def _setting_control(self, key, kind, options, label):
        val = self.opt(key)
        if kind == "bool":
            def flip(e):
                self.set_opt(key, not self.opt(key))
                self.refresh_current()
            return self._pill(tr("On" if val else "Off"), bool(val), flip, width=6)
        if kind == "choice":
            def cycle(e, lab=None):
                i = options.index(self.opt(key)) if self.opt(key) in options else 0
                step = -1 if e.x < e.widget.winfo_width() / 3 else 1
                self.set_opt(key, options[(i + step) % len(options)])
                self.refresh_current()
            return self._pill(f"‹   {tr(str(val))}   ›", False, cycle, width=18)
        if kind in ("secret", "text"):
            v = tk.StringVar(value=val or "")
            ent = tk.Entry(self.body, textvariable=v, show="•" if kind == "secret" else "", bg=TILE, fg=TEXT, insertbackground=TEXT,
                           relief="flat", font=(UI, 11), width=28, highlightthickness=1, highlightbackground=LINE,
                           highlightcolor=OPTS["accent"])

            def save(e=None):
                if v.get().strip() != (self.opt(key) or ""):
                    self.set_opt(key, v.get().strip())
                    if key in ("ra_user", "ra_key"):
                        self.trophies.forget_ids()
                    if key == "wiki_contact":
                        net.set_contact(v.get().strip())
                        self.art.forget_misses()       # Wikipedia may answer now: look again
                    if key == "sgdb_key":
                        self.art.forget_misses()       # look again for covers that weren't found
                    self.set_status(tr("{label} saved.", label=tr(label)))
            ent.bind("<Return>", save)
            ent.bind("<FocusOut>", save)
            return ent
        if kind == "path":
            box = tk.Frame(self.body, bg=GLASS)
            shown = val or tr("Default")
            tk.Label(box, text=shown if len(shown) < 46 else "…" + shown[-44:], bg=GLASS, fg=MUTED,
                     font=(UI, 9)).pack(side="left", padx=(0, 10))

            def change(e):
                from tkinter import filedialog
                d = filedialog.askdirectory(title=label, initialdir=val or self.cfg.home)
                if d:
                    self.set_opt(key, os.path.normpath(d))
                    self.cfg.create_folders()
                    self.catalog_cache.clear()
                    self.refresh_current()

            def reset(e):
                self.set_opt(key, "")
                self.cfg.create_folders()
                self.catalog_cache.clear()
                self.refresh_current()
            self._pill(tr("Change"), False, change).pack(in_=box, side="left", padx=2)
            self._pill(tr("Default"), False, reset).pack(in_=box, side="left", padx=2)
            return box
        if kind == "action":
            word = {"reset_all": "Reset", "favorites_clear": "Reset", "ra_site": "Open", "sgdb_site": "Open", "ra_check": "Check",
                    "download_all": "Download", "add_console": "Add", "add_emulator": "Add", "add_game": "Add",
                    "manage_additions": "Open"}
            return self._pill(tr(word.get(key, "Run")), False,
                              lambda e: self._setting_action(key, label))
        return None

    def _system_rows(self, b, x0, y):
        """One row per system that has more than one emulator: pick which one AFK Echo uses."""
        prefs_map = self.cfg.settings.data.setdefault("preferred_emulator", {})
        for c in catalog.CONSOLES:
            emus = [e for e in c["emulators"] if e in catalog.EMULATORS]
            if c.get("experimental") or len(emus) < 2:
                continue
            cur = prefs_map.get(c["id"]) if prefs_map.get(c["id"]) in emus else emus[0]
            b.text((0, x0), y, f"{c['name'].split(' (')[0]}", TEXT, (UI, 11), scroll=True)

            def cycle(e, cid=c["id"], emus=emus):
                cur = prefs_map.get(cid) if prefs_map.get(cid) in emus else emus[0]
                step = -1 if e.x < e.widget.winfo_width() / 3 else 1
                prefs_map[cid] = emus[(emus.index(cur) + step) % len(emus)]
                self.cfg.settings.save()
                self.refresh_current()
            name = catalog.EMULATORS[cur]["name"] + (f"  ({tr('recommended')})" if cur == emus[0] else "")
            b.window((1, -60), y, self._pill(f"‹   {name}   ›", False, cycle, width=36), anchor="e", scroll=True)
            y += 48
        return y

    def _setting_action(self, key, label):

        def wipe(folder):
            n = 0
            if os.path.isdir(folder):
                for f in os.listdir(folder):
                    p = os.path.join(folder, f)
                    try:
                        shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
                        n += 1
                    except OSError:
                        pass
            return n
        if key == "open_emulators":
            os.makedirs(self.cfg.emulators_dir, exist_ok=True)
            installer.open_path(self.cfg.emulators_dir)
        elif key == "open_games":
            os.makedirs(self.cfg.bios_dir, exist_ok=True)
            installer.open_path(self.cfg.bios_dir)
        elif key == "open_data":
            installer.open_path(self.cfg.data_dir)
        elif key == "transfer":
            self.transfer_overlay()
        elif key == "app_update_now":
            self.check_app_update(quiet=False)
        elif key == "check_now":
            self.app.check_emulator_updates(prompt=True)
        elif key == "download_all":
            self.download_all_overlay()
        elif key == "ra_site":
            webbrowser.open(trophies.SITE)
        elif key == "sgdb_site":
            webbrowser.open(covers.SGDB_KEY_PAGE)
        elif key == "ra_check":
            self.set_status(tr("Checking your RetroAchievements sign-in..."))

            def ok(r):
                self.show_overlay(tr("Signed in"), tr("RetroAchievements knows you as {user} ({points} points). "
                                                      "Trophies will show in each game's pop-up.",
                                                      user=r[0], points=f"{r[1]:,}"),
                                  [("Close", self.close_overlay)])
            self.app.run_bg(self.trophies.check_account, ok,
                            lambda e: self.show_overlay(tr("Couldn't sign in"), tr(str(e)),
                                                        [("Close", self.close_overlay)]))
        elif key == "controller_check":
            self.show_overlay(tr("Controller"), self.controller_report(), [("Close", self.close_overlay)])
        elif key == "clear_art":
            self.art.mem.clear()
            self.set_status(f"Cleared {wipe(self.art.dir)} saved picture(s).")
        elif key == "clear_lists":
            self.catalog_cache.clear()
            self.app.db._mem.clear()
            self._all_games = None
            self.set_status(f"Cleared {wipe(self.app.db.dir)} saved game list(s).")
        elif key == "clear_temp":
            self.set_status(f"Cleared {wipe(self.cfg.temp_dir)} leftover download(s).")
        elif key == "favorites_clear":
            self.show_overlay(tr("Clear all favorites?"), "Every star is removed. Your games stay where they are.",
                              [("Clear favorites", lambda: (self.cfg.settings.data.update(favorites=[]),
                                                            self.cfg.settings.save(), self.close_overlay(),
                                                            self.set_status("Favorites cleared."))),
                               ("Cancel", self.close_overlay)])
        elif key in ("add_console", "add_emulator", "add_game"):
            self.addition_form(key[4:])
        elif key == "manage_additions":
            self.additions_overlay()
        elif key == "reset_all":
            def reset():
                keep = {k: self.cfg.settings.data.get(k) for k in ("favorites", "github_token", "language",
                                                                  "language_chosen", "ra_user", "ra_key", "sgdb_key", "wiki_contact",
                                                                  "custom_consoles", "custom_emulators", "custom_games")}
                for k, v in prefs.DEFAULTS.items():
                    self.cfg.settings.data[k] = list(v) if isinstance(v, list) else v
                self.cfg.settings.data.update(keep)
                self.cfg.settings.save()
                self.close_overlay()
                self.apply_settings()
                self.waves.restyle()
                self.refresh_current()
                self.set_status("All settings are back to their defaults.")
            self.show_overlay(tr("Reset all settings?"), "Every setting goes back to its default. Favorites, your "
                              "language and your GitHub and RetroAchievements sign-ins are kept.", [("Reset", reset), ("Cancel", self.close_overlay)])

    # ------------------------------------------------------------- AFK Echo's own updates
    def check_app_update(self, quiet=True):
        """Look on GitHub for a newer AFK Echo. quiet: at start, say nothing unless there is one (and not
        the version the user chose to skip)."""
        if not quiet:
            self.set_status(tr("Looking for a new version of AFK Echo..."))

        def found(u):
            if u is None:
                if not quiet:
                    self.set_status(tr("AFK Echo {v} is the newest version.", v=APP_VERSION))
                return
            if quiet and self.cfg.settings.data.get("skip_app_version") == u.version:
                return
            if quiet and self.overlay is not None:        # don't cover another pop-up: ask a bit later
                self.after(20000, lambda: found(u))
                return
            notes = re.sub(r"^#+\s*|^-{3,}\s*$", "", u.notes, flags=re.M).replace("**", "")
            notes = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", notes)          # [text](link) -> text
            notes = re.sub(r"\n{3,}", "\n\n", notes).strip()
            notes = (notes[:700] + "...") if len(notes) > 700 else notes
            size = f" ({u.size / 1048576:.0f} MB)" if u.size else ""
            text = tr("AFK Echo {new} is out. You have {old}.", new=u.version, old=APP_VERSION) + "\n\n" + \
                tr("Updating replaces only the program{size}. Your games, emulators, favorites and settings stay "
                   "where they are, and the current version is kept in Data so nothing is lost.", size=size)
            if notes:
                text += "\n\n" + notes

            def skip():
                self.cfg.settings.data["skip_app_version"] = u.version
                self.cfg.settings.save()
                self.close_overlay()
            self.show_overlay(tr("Update AFK Echo?"), text,
                              [("Update now", lambda: self._app_update_run(u)),
                               ("Release page", lambda: webbrowser.open(u.page)),
                               ("Skip this version", skip), ("Later", self.close_overlay)], width=760)

        def fail(e):
            if not quiet:
                self.set_status(tr("Couldn't check for a new AFK Echo: {e}", e=e))
        self.app.run_bg(selfupdate.check, found, fail)

    def _app_update_run(self, u):
        stop = {"flag": False}
        _, body, extra, _ = self.show_overlay(tr("Updating AFK Echo"), tr("Downloading AFK Echo {v}...", v=u.version),
                                              [("Stop", lambda: stop.update(flag=True))], width=760)
        update = self._progress(extra)

        def work():
            return selfupdate.install(u, self.cfg.home, self.cfg.temp_dir,
                                      progress=lambda d, t: self.app.ui(update, d, t, ""),
                                      cancel=lambda: stop["flag"])

        def restart():
            import subprocess
            import sys
            subprocess.Popen([sys.executable, selfupdate.program_file()], cwd=os.path.dirname(selfupdate.program_file()),
                             close_fds=True)
            self.app.quit_app()

        def done(v):
            self.show_overlay(tr("AFK Echo is updated"),
                              tr("AFK Echo {v} is installed. Restart AFK Echo to use it. Your games, emulators "
                                 "and settings are unchanged.", v=v),
                              [("Restart now", restart), ("Later", self.close_overlay)])

        def fail(e):
            self.show_overlay(tr("Update failed"), tr("Nothing was changed. {e}", e=e) if not stop["flag"]
                              else tr("Update stopped. Nothing was changed."),
                              [("Release page", lambda: webbrowser.open(u.page)), ("Close", self.close_overlay)])
        self.app.run_bg(work, done, fail)

    # ------------------------------------------------------------- transfer to another copy
    def transfer_overlay(self, target=None, replace_newer=False):
        """Settings › Folders › Transfer to another copy: pick the other AFK Echo folder, see what will be
        copied and how big it is, then copy. Nothing in this copy is moved or removed."""
        if getattr(self, "_transfer_job", None):
            self.set_status(tr("A transfer is already running."))
            return
        if not target:
            from tkinter import filedialog
            target = filedialog.askdirectory(title=tr("Pick the other AFK Echo folder"),
                                             initialdir=os.path.dirname(self.cfg.home), mustexist=True)
            if not target:
                return
            target = os.path.normpath(target)
        _, body, _, _ = self.show_overlay(tr("Transfer to another copy"), tr("Working out what to copy..."),
                                          [("Cancel", self.close_overlay)], width=760)

        def gb(n):
            return f"{n / 1073741824:.1f} GB" if n >= 1073741824 else f"{n / 1048576:.0f} MB"

        def show(p):
            if not body.winfo_exists():
                return
            info = p.summary()
            lines = [tr("To: {folder}", folder=target), "",
                     tr("Copies your emulators, games, BIOS files, saved pictures, installed-emulator list, "
                        "favorites and settings. Nothing in this copy is moved or removed.")]
            if info["shared"]:
                lines.append(tr("Both copies already use these folders, so they're not copied: {f}",
                                f=", ".join(info["shared"])))
            lines += ["", tr("{n} files to copy, {size}.", n=f"{info['files']:,}", size=gb(info["bytes"]))]
            if info["same"]:
                lines.append(tr("{n} files are already there and the same; they're skipped.", n=f"{info['same']:,}"))
            if info["newer"]:
                lines.append(tr("{n} files in the other copy are newer than yours; they're kept unless you "
                                "choose Replace newer too.", n=f"{info['newer']:,}"))
            free = info["free"]
            if free is not None:
                lines.append(tr("Free space there: {size}.", size=gb(free)))
            buttons = []
            if free is not None and info["bytes"] > free:
                lines += ["", tr("There isn't enough free space on that drive. Free up {size} and try again.",
                                 size=gb(info["bytes"] - free))]
            else:
                lines += ["", tr("Close the other copy of AFK Echo first if it's open.")]
                buttons.append(("Transfer", lambda: self._transfer_run(p)))
            if info["newer"] and not replace_newer:
                buttons.append(("Replace newer too", lambda: self.transfer_overlay(target, replace_newer=True)))
            buttons.append(("Cancel", self.close_overlay))
            self.show_overlay(tr("Transfer to another copy"), "\n".join(lines), buttons, width=760)

        def fail(e):
            self.show_overlay(tr("Can't transfer"), tr(str(e)), [("Choose another folder", lambda: (
                self.close_overlay(), self.transfer_overlay())), ("Close", self.close_overlay)])
        self.app.run_bg(lambda: transfer.plan(self.cfg.home, target, replace_newer), show, fail)

    def _transfer_run(self, p):
        stop = {"flag": False}
        self._transfer_job = stop
        _, body, extra, _ = self.show_overlay(tr("Transferring..."), tr("Copying to {folder}", folder=p.dst),
                                              [("Stop copying", lambda: stop.update(flag=True))], width=760)
        update = self._progress(extra)

        def progress(done, total, name):
            self.app.ui(update, done, total, (name[:40] + "   ") if name else "")

        def done(r):
            self._transfer_job = None
            text = tr("Copied {n} files to {folder}.", n=f"{r['copied']:,}", folder=p.dst)
            if r["cancelled"]:
                text = tr("Stopped. {n} files were copied; the rest weren't. Run the transfer again to finish; "
                          "copied files are skipped.", n=f"{r['copied']:,}")
            else:
                text += "\n\n" + tr("Start AFK Echo from that folder: your emulators, games and settings are there.")
            if r["failed"]:
                text += "\n\n" + tr("{n} files couldn't be copied (in use or no permission). The first: {f}",
                                      n=len(r["failed"]), f=r["failed"][0])
            self.show_overlay(tr("Transfer finished") if not r["cancelled"] else tr("Transfer stopped"), text,
                              [("Close", self.close_overlay)], width=760)
            self.set_status(tr("Transfer finished.") if not r["cancelled"] else tr("Transfer stopped."))

        def fail(e):
            self._transfer_job = None
            self.show_overlay(tr("Transfer failed"), tr(str(e)), [("Close", self.close_overlay)])
        self.app.run_bg(lambda: transfer.run(p, progress, lambda: stop["flag"]), done, fail)

    # ------------------------------------------------------------- your additions
    def addition_form(self, kind):
        """Pop-up form to add a console, an emulator or a game (Settings › Your additions)."""
        data = self.cfg.settings.data
        consoles = sorted(catalog.CONSOLES, key=lambda c: c["name"].lower())
        names = [c["name"] for c in consoles]
        fields = {"console": [("name", "Name", ""), ("maker", "Maker", custom.MAKER), ("year", "Release year", ""),
                              ("ext", "Game file types (for example .iso .bin)", "")],
                  "emulator": [("name", "Name", ""), ("console", "System it plays", None),
                               ("repo", "GitHub repo (owner/name, optional)", ""),
                               ("site", "Website (optional)", ""),
                               ("exe", "Program file (for example myemu.exe, optional)", "")],
                  "game": [("console", "System", None), ("title", "Title", ""), ("year", "Release year", "")]}[kind]
        title = {"console": "Add a console", "emulator": "Add an emulator", "game": "Add a game"}[kind]
        text = {"console": "It gets its own tile and a folder in Games. Until you add an emulator for it, "
                           "its tile says SOON.",
                "emulator": "Pick the system it plays. With a GitHub repo, AFK Echo downloads it like the built-in "
                            "ones. Otherwise it opens the website: unpack the download into the folder AFK Echo "
                            "opens and it's found by itself.",
                "game": "It's listed in that system's games as NOT OWNED until you put the game's file in "
                        "its Games folder."}[kind]
        vars_ = {}

        def save():
            v = {k: var.get().strip() for k, var in vars_.items()}
            need = "title" if kind == "game" else "name"
            if not v.get(need):
                err.configure(text=tr("Please fill in the {field}.", field=tr("Title" if need == "title" else "Name")))
                return
            if v.get("year") and not re.fullmatch(r"\d{4}", v["year"]):
                err.configure(text=tr("The year should be four digits, like 2027."))
                return
            cid = consoles[names.index(v["console"])]["id"] if v.get("console") in names else None
            if kind == "console":
                taken = set(catalog.CONSOLE_BY_ID)
                item = dict(id=custom.new_id(v["name"], taken), name=v["name"], maker=v["maker"] or custom.MAKER,
                            year=v["year"], ext=custom.parse_exts(v["ext"]))
            elif kind == "emulator":
                repo = re.sub(r"^https?://github\.com/|\.git$|/$", "", v["repo"])
                if repo and not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
                    err.configure(text=tr("The GitHub repo should look like owner/name."))
                    return
                site = v["site"]
                if site and not re.match(r"https?://", site):
                    site = "https://" + site
                item = dict(id=custom.new_id(v["name"], set(catalog.EMULATORS)), name=v["name"], repo=repo,
                            site=site, exe=v["exe"], consoles=[cid] if cid else [])
            else:
                if not cid:
                    err.configure(text=tr("Please pick a system."))
                    return
                taken = {g.get("id") for g in data.get("custom_games") or []}
                item = dict(id=custom.new_id(v["title"], taken), console=cid, title=v["title"], year=v["year"])
            data.setdefault("custom_" + kind + "s", []).append(item)
            self.cfg.settings.save()
            custom.apply(data)
            self.catalog_cache.clear()
            if kind == "console":
                self.cfg.console_rom_dir(item["id"], create=True)      # its folder in Games, ready for games
            self.close_overlay()
            self.set_status(tr("Added {name}.", name=item.get("name") or item.get("title")))
            self.refresh_current()

        box, body, extra, row = self.show_overlay(tr(title), text, [("Save", save), ("Cancel", self.close_overlay)],
                                                  width=640, info=False)
        first = None
        for key, label, default in fields:
            tk.Label(extra, text=tr(label), bg=BG2, fg=MUTED, font=(UI, 10)).pack(anchor="w", pady=(6, 2))
            var = tk.StringVar(value=default or "")
            if default is None:      # a system picker
                cur = self.app.current if self.app.current in catalog.CONSOLE_BY_ID else None
                var.set(catalog.CONSOLE_BY_ID[cur]["name"] if cur else names[0])
                st = ttk.Style(self)
                st.configure("Pick.TCombobox", arrowcolor=TEXT, padding=4)
                st.map("Pick.TCombobox", fieldbackground=[("readonly", TILE)], foreground=[("readonly", TEXT)],
                       selectbackground=[("readonly", TILE)], selectforeground=[("readonly", TEXT)],
                       background=[("readonly", TILE_HI)])
                w = ttk.Combobox(extra, textvariable=var, values=names, state="readonly", font=(UI, 11),
                                 style="Pick.TCombobox", height=16)
            else:
                w = tk.Entry(extra, textvariable=var, bg=TILE, fg=TEXT, insertbackground=TEXT, relief="flat",
                             font=(UI, 12), highlightthickness=1, highlightbackground=LINE,
                             highlightcolor=OPTS["accent"])
                w.bind("<Return>", lambda e: save())
                first = first or w
            w.pack(fill="x", ipady=4)
            vars_[key] = var
        err = tk.Label(extra, text="", bg=BG2, fg=WARN, font=(UI, 10))
        err.pack(anchor="w", pady=(8, 0))
        if first:
            first.focus_set()

    def additions_overlay(self):
        """Everything added in Settings › Your additions, each with a Remove button."""
        data = self.cfg.settings.data
        items = ([("console", c["id"], c.get("name", "")) for c in data.get("custom_consoles") or []] +
                 [("emulator", e["id"], e.get("name", "")) for e in data.get("custom_emulators") or []] +
                 [("game", g["id"], g.get("title", "") + "  ·  " +
                   catalog.CONSOLE_BY_ID.get(g.get("console"), {}).get("name", "?"))
                  for g in data.get("custom_games") or []])
        text = "Nothing added yet. Use Add a console, Add an emulator or Add a game." if not items else \
            "Removing a console also removes the games you added for it. Files in your folders are kept."
        box, body, extra, row = self.show_overlay(tr("Your additions"), text, [("Close", self.close_overlay)],
                                                  width=700, info=False)

        def drop(kind, item_id):
            custom.remove(data, kind, item_id)
            if kind == "emulator":
                self.cfg.installed.data.pop(item_id, None)      # the program's files stay in Emulators
                self.cfg.installed.save()
            self.cfg.settings.save()
            custom.apply(data)
            self.catalog_cache.clear()
            self.additions_overlay()
            self.refresh_current()
        kinds = {"console": "Console", "emulator": "Emulator", "game": "Game"}
        for kind, item_id, name in items[:14]:
            line = tk.Frame(extra, bg=BG2)
            line.pack(fill="x", pady=3)
            tk.Label(line, text=tr(kinds[kind]), bg=BG2, fg=MUTED, font=(UI, 10), width=10, anchor="w").pack(side="left")
            tk.Label(line, text=name, bg=BG2, fg=TEXT, font=(UI, 11), anchor="w").pack(side="left", fill="x",
                                                                                         expand=True)
            rm = tk.Label(line, text=tr("Remove"), bg=TILE, fg=TEXT, font=(UI, 10, "bold"), padx=12, pady=4,
                          cursor="hand2")
            rm.bind("<Button-1>", lambda e, k=kind, i=item_id: drop(k, i))
            rm.pack(side="right")
        if len(items) > 14:
            tk.Label(extra, text=tr("…and {n} more.", n=len(items) - 14), bg=BG2, fg=MUTED,
                     font=(UI, 10)).pack(anchor="w")

    # ------------------------------------------------------------- one game
    def game_overlay(self, g):
        c = catalog.CONSOLE_BY_ID[g.console]
        if g.info is None:
            g.info = {}
        e = g.info
        if not e.get("year") and self.years.known(g):
            e["year"] = self.years.known(g)
        facts = [c["name"].split(" (")[0]]
        if e.get("year"):
            facts.append(tr("Released {year}", year=e["year"]))
        for k, label in (("developer", "Developer"), ("publisher", "Publisher"),
                         ("genre", "Genre")):
            if e.get(k):
                facts.append(f"{tr(label)}: {e[k]}")
        if e.get("regions"):
            facts.append(tr("Regions") + ": " + ", ".join(e["regions"]))
        if g.path:
            earned, total = self.trophies.progress(g)
            facts.append(tr("Trophies") + f": {earned} / {total}" + ("  ★" if earned >= total else ""))
        q = urllib.parse.quote_plus
        short = c["name"].split(" (")[0].split(" / ")[0]
        links = [("Wikipedia", f"https://en.wikipedia.org/w/index.php?search={q(g.title + ' ' + short + ' video game')}")]
        if g.path:
            text = "   ·   ".join(facts) + "\n\n" + tr("In your collection: {path}", path=g.path)
            buttons = [("Play", lambda: self.play(g))]
        elif g.remote:
            text = "   ·   ".join(facts + [tr("Free homebrew") + (f" · {g.license}" if g.license else "")])
            buttons = [("Download", lambda: self.download_game(g))]
            if g.info_url:
                links.insert(0, ("Homebrew page", g.info_url))
        else:
            ext = ", ".join(catalog.CONSOLE_BY_ID[g.console]["ext"][:3])
            text = ("   ·   ".join(facts) + "\n\n"
                    + tr("This is a commercial game, so AFK Echo can't download it. If you own it, put your copy in "
                         "the {console} folder inside Games: {folder}. Open Games folder opens that folder for you.",
                         console=catalog.CONSOLE_BY_ID[g.console]["name"],
                         folder=os.path.join(os.path.basename(self.cfg.bios_dir),
                                             os.path.basename(self.cfg.console_rom_dir(g.console))))
                    + "\n\n"
                    + tr("You can put in the whole .zip or .7z file just as it is, or only the game file itself"
                         "{ext}. AFK Echo finds it and lists it here ready to play (this system's emulator reads "
                         "the .zip directly)." if games.zip_native(g.console) else
                         "You can put in the whole .zip, .7z or .rar file just as it is, or only the game file itself"
                         "{ext}. AFK Echo finds it and lists it here ready to play, and unzips it for you the first "
                         "time you press Play.", ext=f" ({ext})" if ext else ""))
            buttons = [("Open Games folder", lambda: self.open_console_folder(g.console))]
        for label, url in links[:4 - min(len(buttons), 1)]:
            buttons.append((label, lambda u=url: webbrowser.open(u)))
        buttons = buttons[:3] + [("Trophies", lambda: self.trophy_overlay(g)), ("Find", lambda: self.find_overlay(g)),
                                 ("Close", self.close_overlay)]
        box, body, extra, row = self.show_overlay(g.title, text, buttons, width=980)
        if not e.get("year") and self.years.known(g) is None:
            # The game list has no year for it: look it up online and add it to this pop-up when found.
            head = "   ·   ".join(facts)

            def found(year):
                if not year:
                    return
                e["year"] = year
                new = "   ·   ".join(facts[:1] + [tr("Released {year}", year=year)] + facts[1:])
                if body.winfo_exists() and body.cget("text").startswith(head):
                    body.configure(text=new + body.cget("text")[len(head):])
            self.app.run_bg(lambda: self.years.lookup(g, c["name"].split(" (")[0].split(" / ")[0]), found,
                            lambda err: None)
        cover = tk.Label(extra, bg=BG2)
        cover.pack(anchor="w")
        self.art.cover(g, 168 - 24, 184, lambda img: cover.winfo_exists() and img and cover.configure(image=img))

    # ------------------------------------------------------------- trophies
    def trophy_overlay(self, g, info=None, error=None, loading=None):
        """The game's trophies: RetroAchievements' list with what you've earned, or, when the game has none
        there, one "Completed the game" trophy you tick off yourself."""
        T = self.trophies
        if loading is None and info is None and error is None:
            loading = T.signed_in()
            if loading:
                self.app.run_bg(lambda: T.fetch(g),
                                lambda r: (self._ra_year(g, r), self._trophy_alive(g) and (
                                    self.trophy_overlay(g, info=r), self.refresh_tile_gold(g))),
                                lambda e: self._trophy_alive(g) and self.trophy_overlay(g, error=str(e)))
        title = tr("Trophies: {title}", title=g.title)
        back = ("Back", lambda: self.game_overlay(g))
        close = ("Close", self.close_overlay)
        if info and info.get("total"):
            earned, total = info["earned"], info["total"]
            text = (tr("{earned} of {total} trophies earned ({pct}%)", earned=earned, total=total,
                       pct=round(100 * earned / total))
                    + "\n" + tr("Trophies are earned while you play in an emulator that's signed in to "
                                 "RetroAchievements, for example RetroArch: Settings › Achievements."))
            rows = [(a["title"], a["desc"] + (f"   ·   {a['points']} pts" if a.get("points") else "")
                     + (f"   ·   {a['earned']}" if a["earned"] else ""), bool(a["earned"]))
                    for a in info["achievements"]]
            buttons = [("Refresh", lambda: self.trophy_overlay(g)),
                       ("RetroAchievements", lambda: webbrowser.open(f"{trophies.SITE}/game/{info['ra']}")),
                       back, close]
        else:
            done = g and T.progress(g)[0] >= 1 and not T.has_real(g)
            if loading:
                text = tr("Looking up this game's trophies...")
            elif error:
                text = tr(error)
            elif info is not None:
                text = tr("RetroAchievements has no trophies for this game, so it gets one of its own. "
                          "Mark it when you finish the game.")
            else:
                text = tr("Sign in to RetroAchievements in Settings › Trophies to see this game's trophies. "
                          "Until then it has one of its own: mark it when you finish the game.")
            rows = [(tr("Completed the game"), tr("Play the game through to the end."), done)]
            buttons = [("Mark as not completed" if done else "Mark as completed",
                        lambda: (T.set_completed(g, not done), self.refresh_tile_gold(g),
                                 self.trophy_overlay(g, info=info, error=error, loading=False)))]
            if not T.signed_in():
                buttons.append(("Settings", lambda: (self.close_overlay(), self.go("settings", "Trophies"))))
            buttons += [back, close]
        box, body, extra, row = self.show_overlay(title, text, buttons, width=980)
        self.overlay.trophy_game = g
        earned = sum(1 for r in rows if r[2])
        bar = tk.Canvas(extra, width=900, height=12, bg=BG2, highlightthickness=0)
        bar.pack(anchor="w", pady=(0, 10))
        rounded(bar, 1, 1, 899, 11, 5, fill=TILE, outline="")
        if earned:
            rounded(bar, 1, 1, max(12, 898 * earned / max(1, len(rows))), 11, 5, fill=GOLD, outline="")
        lst = tk.Text(extra, height=min(16, max(3, len(rows) * 3)), bg=BG2, fg=TEXT, relief="flat", wrap="word",
                      font=(UI, 10), highlightthickness=0, bd=0, padx=4, cursor="arrow")
        lst.tag_configure("got", foreground=GOLD, font=(UI, 11, "bold"))
        lst.tag_configure("not", foreground=MUTED, font=(UI, 11, "bold"))
        lst.tag_configure("desc", foreground=MUTED, lmargin1=26, lmargin2=26, spacing3=6)
        for name, desc, got in rows:
            lst.insert("end", ("★  " if got else "☆  ") + name + "\n", "got" if got else "not")
            lst.insert("end", desc + "\n", "desc")
        lst.configure(state="disabled")
        if len(rows) > 5:
            sb = ttk.Scrollbar(extra, orient="vertical", command=lst.yview)
            lst.configure(yscrollcommand=sb.set)
            sb.pack(side="right", fill="y")
        lst.pack(anchor="w", fill="x")

    def _ra_year(self, g, info):
        """RetroAchievements knows release dates too: use one when the game list has no year."""
        if info.get("year") and not (g.info or {}).get("year") and not self.years.known(g):
            self.years.remember(g, info["year"])
            if g.info is not None:
                g.info["year"] = info["year"]

    def _trophy_alive(self, g):
        return self.overlay is not None and getattr(self.overlay, "trophy_game", None) is g

    def refresh_tile_gold(self, g):
        """A game's trophies changed: redraw its tile if it's on screen."""
        if self.board:
            for t in self.board.tiles:
                if getattr(t, "game", None) is g:
                    gold = bool(g.path) and self.trophies.is_complete(g)
                    if gold != t.gold:
                        t.gold = gold
                        t.draw()
                        if gold:
                            self._gold_tiles.append(t)

    def _watch_game(self, g, proc):
        """Check trophies when a game starts, and again when its emulator closes."""
        def refresh():
            if self.trophies.signed_in() and g.path:
                self.app.run_bg(lambda: self.trophies.fetch(g), lambda r: (self._ra_year(g, r), self.refresh_tile_gold(g)),
                                lambda e: None)
        refresh()
        if proc is None or not hasattr(proc, "poll"):
            return

        def wait():
            if proc.poll() is None:
                self.after(2000, wait)
            else:
                refresh()
        self.after(2000, wait)

    def find_overlay(self, g):
        """Legitimate places to get a game: official stores that sell it today, used copies, or for
        free homebrew its own page. AFK Echo never lists ROM download sites."""
        c = catalog.CONSOLE_BY_ID[g.console]
        short = c["name"].split(" (")[0].split(" / ")[0]
        q, qp = urllib.parse.quote_plus, urllib.parse.quote
        title = g.title
        if g.remote:
            places = [("Homebrew page", g.info_url)] if g.info_url else []
            places.append(("itch.io", f"https://itch.io/search?q={q(title)}"))
            text = "This is free homebrew. Get it from its author's page, or here with the Download button."
        else:
            store = {"Nintendo": ("Nintendo eShop", f"https://www.nintendo.com/us/search/#q={q(title)}&cat=gme"),
                     "Sony": ("PlayStation Store", f"https://store.playstation.com/en-us/search/{qp(title)}"),
                     "Microsoft": ("Xbox Store", f"https://www.xbox.com/en-US/search/results/games?q={q(title)}"),
                     }.get(c["maker"])
            places = [store] if store else []
            places += [("Steam", f"https://store.steampowered.com/search/?term={q(title)}"),
                       ("GOG", f"https://www.gog.com/en/games?query={q(title)}"),
                       ("eBay", f"https://www.ebay.com/sch/i.html?_nkw={q(title + ' ' + short)}"),
                       ("PriceCharting", f"https://www.pricecharting.com/search-products?type=prices&q="
                                         f"{q(title + ' ' + short)}")]
            text = (tr("Official stores that may sell it today (re-releases and remasters), and used copies of the "
                       "original. Each button searches that site for this game in your web browser.") + "\n\n"
                    + tr("AFK Echo doesn't list ROM download sites. If you own the game, copy it from your own disc "
                         "or cartridge into {folder}.", folder=self.cfg.console_rom_dir(g.console)))
        buttons = [(label, lambda u=url: webbrowser.open(u)) for label, url in places]
        buttons.append(("Back", lambda: self.game_overlay(g)))
        self.show_overlay(tr("Where to get {title}", title=title), text, buttons, width=1000)

    def open_console_folder(self, cid):
        folder = self.cfg.console_rom_dir(cid, create=True)
        installer.open_path(folder)
        self.set_status(f"Opened {folder}. Put your games there, then come back to AFK Echo.")

    def download_game(self, g):
        box, body, extra, row = self.show_overlay(tr("Downloading {name}", name=g.title), "Free homebrew game",
                                                  [("Run in background", self.close_overlay)], width=660)
        update = self._progress(extra)

        def work():
            return games.download_game(self.cfg, g, progress=lambda d, t: self.app.ui(update, d, t))

        def done(path):
            g.path, g.status = path, "Downloaded"
            self.catalog_cache.pop(g.console, None)
            if self.opt("sound_done"):
                play_sound("done")
            self.show_overlay(tr("{name} is ready", name=g.title), "Downloaded to your Games folder.",
                              [("Play", lambda: self.play(g)), ("Close", self.close_overlay)])

        def fail(e):
            self.show_overlay(tr("Download failed"), str(e), [("Close", self.close_overlay)])
        self.app.run_bg(work, done, fail)

    def play(self, g):
        self.close_overlay()
        eid = self.app._emulator_for(g.console)
        if not eid:
            self.emulator_overlay(g.console)
            return
        self.app.current = g.console
        if installer.needs_unpack(self.cfg, g.path, g.console):
            # Zipped game: unpack it once in the background, then start it.
            self.show_overlay(tr("Getting {name} ready", name=g.title), "Unpacking the game (first time only)...",
                              [("Run in background", self.close_overlay)])

            def done(path):
                self.close_overlay()
                self._watch_game(g, self.app.launch_emulator(eid, rom=g.path))
                self.set_status(f"Starting {g.title} in {catalog.EMULATORS[eid]['name']}...")

            def fail(e):
                self.show_overlay(tr("Couldn't unpack the game"), str(e), [("Close", self.close_overlay)])
            self.app.run_bg(lambda: installer.prepare_rom(self.cfg, g.path, g.console), done, fail)
            return
        self._watch_game(g, self.app.launch_emulator(eid, rom=g.path))
        self.set_status(f"Starting {g.title} in {catalog.EMULATORS[eid]['name']}...")
        if self.opt("minimize_on_launch"):
            self.app.after(800, self.app.iconify)


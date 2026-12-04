"""Pictures: system art and box covers, downloaded in the background and made into Tk images on
the UI thread. Misses are remembered so a game with no picture isn't asked about again for a day."""
import hashlib
import io
import os
import random
import re
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import tkinter as tk

from . import catalog, covers, games, net

try:  # Pillow gives smooth resizing; without it AFK Echo falls back to Tk's built-in scaling.
    from PIL import Image, ImageTk
except Exception:  # pragma: no cover - optional
    Image = ImageTk = None


# AFK Echo's own system pictures (Switch and Switch 2 in handheld mode, and systems the icon set lacks).
SYSTEM_ART = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "systems")
ICON_BASE = "https://raw.githubusercontent.com/libretro/retroarch-assets/master/xmb/systematic/png/"
THUMB_BASE = "https://raw.githubusercontent.com/libretro-thumbnails/{repo}/master/Named_Boxarts/{name}.png"
ICON_NAMES = {"ps3": "Sony - PlayStation 3 (PSN)", "switch": "Nintendo - Switch",
              "switch2": "Nintendo - Switch", "ps5": "Sony - PlayStation 5", "xboxone": "Microsoft - Xbox One", "astrocade": "Bally - Astrocade",
              "ngage": "Nokia - N-Gage", "ps4": "Sony - PlayStation 4"}


def system_names(cid):
    return catalog.art_systems(cid)


def thumb_safe(name):
    return re.sub(r'[&*/:`<>?\\|"]', "_", name)


# ---------------------------------------------------------------------------
# Image loading: downloads in the background, Tk images made on the UI thread
# ---------------------------------------------------------------------------
# Marks "no picture exists" for a day. Renamed from ".none" when Wikipedia covers were added,
# so games marked missing before that are looked up again.
MISSING = ".nocover10"     # renamed when Wikipedia covers were fixed, so earlier misses are retried


class _Later:
    """The quick picture sources had nothing; these slow ones are still to try."""
    __slots__ = ("urls", "missing", "wait")

    def __init__(self, urls, missing, wait=0.0):
        self.urls, self.missing, self.wait = urls, missing, wait   # wait > 0: the site asked us to pause


class ImageLoader:
    """Pictures for tiles. Downloads run on a pool of threads that keep their connections open;
    finished pictures are saved small on disk so they show instantly next time."""

    def __init__(self, app, cache_dir):
        self.app = app
        self.dir = os.path.join(cache_dir, "art")
        os.makedirs(self.dir, exist_ok=True)
        self.pool = ThreadPoolExecutor(max_workers=12)
        self.ahead = ThreadPoolExecutor(max_workers=4)     # loads the next page in the background
        # Backup sources that must be asked slowly (Wikipedia) get their own small queue, so they never
        # hold up the box art that's quick to get.
        self.slow = ThreadPoolExecutor(max_workers=12)   # mostly waiting: Wikipedia lookups are sent in groups
        self.mem = {}
        self.allow_download = lambda: True
        self.index = covers.CoverIndex(cache_dir)
        self.region = lambda: "Any"
        self.sgdb_key = None

    def set_workers(self, n):
        old, self.pool = self.pool, ThreadPoolExecutor(max_workers=max(1, n))
        old.shutdown(wait=False)

    def _path(self, key, w, h):
        return os.path.join(self.dir, hashlib.sha1(f"{key}|{w}x{h}".encode()).hexdigest() + ".png")

    def _fetch_to_disk(self, urls, path, w, h, slow_ok=True, missing=0):
        """Try each address in turn; save the first picture found. Returns a PIL image, True, or None.
        urls may be a function that works the addresses out (run here, off the UI thread).
        With slow_ok=False it stops at the first slow backup source and returns _Later(rest, missing)."""
        if callable(urls):
            try:
                urls = urls()
            except Exception:
                return None      # couldn't check (e.g. offline): don't mark the picture as missing
            if not urls:        # the art library has nothing for this game
                self._mark_missing(path)
                return None
        total = missing + len(urls)
        retry = None
        for i, url in enumerate(urls):
            if callable(url):        # a backup source that is only asked when the ones before it failed
                if not slow_ok:
                    return _Later(urls[i:], missing)
                found = url()
                if not found:
                    wait = max(net.pause_left(), covers.steam_pause_left())
                    if found is False and wait > 0 and retry is None:   # the site said "wait": try the
                        retry = (i, wait)                                   # others now, this one later
                    missing += found is None      # None: it has no picture; False: it couldn't be asked
                    continue
                if isinstance(found, (list, tuple)):     # several addresses, best first
                    urls[i + 1:i + 1] = list(found[1:])
                    total += len(found) - 1
                    found = found[0]
                url = found
            if isinstance(url, str) and "wikimedia.org" in url:
                url = net.clean_wiki_image(url)
            try:
                data = net.fetch_bytes(url)
            except net.NotFound:
                missing += 1
                continue
            except net.Busy as e:  # the picture server asked us to slow down: try the rest, this one later
                covers.note_problem(f"Picture server busy, will retry in {net.pause_left(url):.0f}s: {e}")
                if retry is None:
                    retry = (i, max(net.pause_left(url), 5.0))
                continue
            except Exception as e:
                covers.note_problem(f"Picture download failed: {e}")
                continue
            try:
                if Image:
                    im = Image.open(io.BytesIO(data))
                    im.load()
                    if im.mode not in ("RGB", "RGBA"):
                        im = im.convert("RGBA")
                    im.thumbnail((w, h), Image.LANCZOS)
                    im.save(path + ".tmp", "PNG")
                    os.replace(path + ".tmp", path)
                    return im
                with open(path + ".tmp", "wb") as f:
                    f.write(data)
                os.replace(path + ".tmp", path)
                return True
            except Exception:
                continue
        if retry is not None:          # nothing else had a picture: ask the busy site again later
            return _Later(urls[retry[0]:], 0, retry[1])
        # Remember "no picture exists" only when every address said so, not after a network hiccup.
        if urls and missing == total:
            self._mark_missing(path)
        return None

    @staticmethod
    def _mark_missing(path):
        try:
            open(path + MISSING, "w").close()
        except OSError:
            pass

    def _known_missing(self, path):
        return os.path.exists(path + MISSING) and time.time() - os.path.getmtime(path + MISSING) < 86400

    def get(self, key, urls, w, h, callback, alive=None):
        """callback(PhotoImage or None) runs on the UI thread.
        alive() -> False skips the download (the tile went away before its turn came)."""
        mk = (key, w, h)
        if mk in self.mem:
            callback(self.mem[mk])
            return
        path = self._path(key, w, h)
        if os.path.exists(path):
            callback(self._make(mk, path, w, h))
            return
        if not self.allow_download() or self._known_missing(path):
            callback(None)
            return

        def work():
            if alive is not None and not alive():
                return
            if os.path.exists(path):          # the look-ahead loader may have fetched it meanwhile
                self.app.ui(lambda: callback(self._make(mk, path, w, h)))
                return
            res = self._fetch_to_disk(urls, path, w, h, slow_ok=False)
            if isinstance(res, _Later):
                later_turn(res, 0)
                return
            deliver(res)

        def later_turn(later, tries):
            if later.wait <= 0:
                self.slow.submit(finish, later, tries)
            elif tries < 12:     # asked to slow down: try again once the pause is over (a little spread out)
                t = threading.Timer(later.wait + random.uniform(1, 8), lambda: self.slow.submit(finish, later, tries + 1))
                t.daemon = True
                t.start()
            else:
                covers.note_problem(f"Gave up on a picture after {tries} tries: {str(later.urls[:1])[:120]}")
                deliver(None)

        def finish(later, tries=0):
            if alive is not None and not alive():
                return
            res = self._fetch_to_disk(later.urls, path, w, h, missing=later.missing)
            if isinstance(res, _Later):
                later_turn(res, tries)
                return
            deliver(res)

        def deliver(res):
            if res is None:
                self.app.ui(lambda: callback(None))
            elif res is True:
                self.app.ui(lambda: callback(self._make(mk, path, w, h)))
            else:   # turn the already-decoded picture into a Tk image on the UI thread
                self.app.ui(lambda: callback(self._from_pil(mk, res)))
        self.pool.submit(work)

    def prefetch(self, key, urls, w, h):
        """Download a picture to the disk cache in the background without showing it."""
        path = self._path(key, w, h)
        if (key, w, h) in self.mem or os.path.exists(path) or not self.allow_download() or \
                self._known_missing(path):
            return
        # Only the quick sources: a page you haven't opened yet shouldn't use up Wikipedia's patience.
        self.ahead.submit(lambda: os.path.exists(path) or self._fetch_to_disk(urls, path, w, h, slow_ok=False))

    def _from_pil(self, mk, im):
        try:
            img = ImageTk.PhotoImage(im)
        except Exception:
            return None
        self.mem[mk] = img
        return img

    def _make(self, mk, path, w, h):
        try:
            if Image:
                im = Image.open(path)
                if im.width > w or im.height > h:
                    im.thumbnail((w, h), Image.LANCZOS)
                img = ImageTk.PhotoImage(im)
            else:
                img = tk.PhotoImage(file=path)
                f = max(1, -(-img.width() // w), -(-img.height() // h))
                if f > 1:
                    img = img.subsample(f)
        except Exception:
            return None
        self.mem[mk] = img
        return img

    def system_icon(self, cid, size, callback):
        own = os.path.join(SYSTEM_ART, cid + ".png")   # AFK Echo's own drawing for this system
        if os.path.exists(own):
            callback(self._make(("own:" + cid, size, size), own, size, size))
            return
        names = [ICON_NAMES[cid]] if cid in ICON_NAMES else system_names(cid)[:2]
        urls = [ICON_BASE + urllib.parse.quote(n + ".png") for n in names]
        self.get("icon:" + cid + ":" + "|".join(names), urls, size, size, callback)

    def forget_misses(self):
        """Forget which pictures weren't found, so they are looked up again."""
        try:
            for n in os.listdir(self.dir):
                if n.endswith(MISSING):
                    try:
                        os.remove(os.path.join(self.dir, n))
                    except OSError:
                        pass
        except OSError:
            pass

    def cover(self, game, w, h, callback=None, alive=None, prefetch=False):
        urls = []
        if game.remote and game.remote.get("kind") == "hh":
            e = game.remote["entry"]
            for shot in e.get("shots") or []:
                urls.append(games.HomebrewHubCatalog.file_url(e["slug"], shot))
        else:
            info = game.info or {}
            names = list(info.get("names") or [])
            if game.path:
                names.insert(0, os.path.splitext(os.path.basename(game.path))[0])
            # Box art is filed under the full release name, e.g. "Star Fox 64 (USA)".
            names = list(dict.fromkeys(n for n in names if n))
            regions = [r for r in info.get("regions", []) if r] + ["USA", "World", "Europe", "Japan"]
            guessed = []
            for t in (game.title, games.base_title(game.title)):
                for r in regions:
                    guessed.append(f"{t} ({r})")
                guessed.append(t)
            # Only systems the art library really has (PS5 has none): asking for others wastes GitHub's hourly limit.
            known = system_names(game.console)
            systems = list(dict.fromkeys(([info["system"]] if info.get("system") in known else []) + known))[:2]
            for n in list(dict.fromkeys(names + guessed))[:8]:
                for sysname in systems:
                    urls.append(THUMB_BASE.format(repo=sysname.replace(" ", "_"),
                                                  name=urllib.parse.quote(thumb_safe(n))))
            pref = self.region()
            order = ([pref] if pref and pref != "Any" else []) + ["USA", "World", "Europe", "Japan"]
            fallback, title, year = urls[:10], game.title, str(info.get("year") or "")
            console = game.console
            tdb = covers.serial_urls(game.console, info.get("serials"))

            def resolve():
                # Look the game up in the art library's list of pictures; guess only if that list is unavailable.
                found, index_ok = self.index.urls(systems, names, title, order)
                if found:
                    return found
                # Not in the art library (or its list couldn't be loaded): GameTDB by the game's ID,
                # then Wikipedia (asked only if needed), then guessed library addresses.
                key = self.sgdb_key() if self.sgdb_key else ""
                sgdb = [lambda: covers.sgdb_cover(title, key)] if key else []
                wiki = [lambda: covers.wiki_cover(title, year)]
                steam = [lambda: covers.steam_cover(title)] if console in covers.STEAM_SYSTEMS else []
                later = steam + wiki if console in covers.STEAM_FIRST else wiki + steam
                search = [lambda: covers.wiki_search_cover(title)]      # search Wikipedia for box art
                store = [lambda: covers.msstore_cover(title)] if console in covers.STEAM_SYSTEMS else []
                shot = [lambda: covers.wiki_screenshot(title)]          # no box art: a gameplay screenshot
                if console in covers.MSSTORE_FIRST:
                    return tdb + sgdb + store + later + ([] if index_ok else fallback) + search + shot
                return tdb + sgdb + later + ([] if index_ok else fallback) + search + store + shot
            urls = resolve
        key = "cover3:" + game.console + ":" + game.key   # same key: covers already saved are kept
        if prefetch:
            self.prefetch(key, urls, w, h)
        else:
            self.get(key, urls, w, h, callback, alive)

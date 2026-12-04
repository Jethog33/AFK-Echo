"""Finding box art: match a game to the exact file name in the libretro-thumbnails library.

The library names each picture after one release, e.g. "Legend of Zelda, The - Ocarina of Time (USA).png".
Guessing that name often misses (different region, revision or punctuation), so AFK Echo downloads
the list of every picture for a system once (cached for two weeks) and picks the closest match:
exact name, then same title in your preferred region, then a fuzzy title match. If a game has no box
art, its title screen or a screenshot is used instead.
"""
import difflib
import html
import json
import os
import re
import threading
import time
import unicodedata
import urllib.parse

from . import net
from .config import write_json

KINDS = ["Named_Boxarts", "Named_Titles", "Named_Snaps"]
INDEX_URL = "https://thumbnails.libretro.com/{system}/{kind}/"
TREE_URL = "https://api.github.com/repos/libretro-thumbnails/{repo}/git/trees/master?recursive=1"
RAW_URL = "https://raw.githubusercontent.com/libretro-thumbnails/{repo}/master/{kind}/{name}.png"
MAX_AGE = 14 * 86400
WIKI_API = "https://en.wikipedia.org/w/api.php"
_BRACKETS = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]")
_BAD_TAGS = re.compile(r"\((?:beta|proto|demo|sample|kiosk|pirate|unl|hack)[^)]*\)", re.I)


def safe_name(name):
    """The library replaces these characters with _ in file names."""
    return re.sub(r'[&*/:`<>?\\|"]', "_", name)


def key(name):
    t = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()   # Pokémon -> Pokemon
    t = _BRACKETS.sub("", t).strip().lower()
    m = re.match(r"^(.*?), (the|a|an)((?: - |: |_ ).*)?$", t)
    if m:
        t = f"{m.group(2)} {m.group(1)}{m.group(3) or ''}"
    t = t.replace("&", " ").replace(" and ", " ")
    return re.sub(r"[^a-z0-9]+", "", t)


class CoverIndex:
    def __init__(self, cache_dir):
        self.dir = os.path.join(cache_dir, "thumbindex")
        _LOG["path"] = os.path.join(cache_dir, "cover-problems.log")
        os.makedirs(self.dir, exist_ok=True)
        self.mem = {}          # (system, kind) -> {"names": set, "keys": {key: [names]}} or None
        self.failed = {}       # (system, kind) -> time of last failure
        self.locks = {}
        self.lock = threading.Lock()

    # ------------------------------------------------------------- loading the list of pictures
    def _file(self, system, kind):
        return os.path.join(self.dir, re.sub(r"[^A-Za-z0-9]+", "_", f"{system}_{kind}") + ".json")

    def _fetch(self, system, kind):
        names = []
        try:   # the library's own web server lists every file
            html = net.get_text(INDEX_URL.format(system=urllib.parse.quote(system), kind=kind), timeout=15)
            names = [urllib.parse.unquote(h)[:-4] for h in re.findall(r'href="([^"?/]+\.png)"', html)]
        except net.NetError:
            names = []
        if not names:   # backup: the same list from GitHub
            data = net.get_json(TREE_URL.format(repo=system.replace(" ", "_")), timeout=15)
            prefix = kind + "/"
            names = [t["path"][len(prefix):-4] for t in data.get("tree", [])
                     if t.get("path", "").startswith(prefix) and t["path"].endswith(".png")]
        return names

    def names(self, system, kind):
        k = (system, kind)
        if k in self.mem:
            return self.mem[k]
        with self.lock:
            lk = self.locks.setdefault(k, threading.Lock())
        with lk:   # only one thread downloads a given list; the others wait for it
            if k in self.mem:
                return self.mem[k]
            if time.time() - self.failed.get(k, 0) < 600:
                return None
            path = self._file(system, kind)
            names = None
            try:
                if time.time() - os.path.getmtime(path) < MAX_AGE:
                    with open(path, encoding="utf-8") as f:
                        names = json.load(f)
            except (OSError, ValueError):
                names = None
            if names is None:
                try:
                    names = self._fetch(system, kind)
                except Exception as e:
                    note_problem(f"Picture list for {system} / {kind} failed: {e}")
                    names = None
                if not names:
                    self.failed[k] = time.time()
                    return None
                try:
                    write_json(path, names)
                except OSError:
                    pass
            keys = {}
            for n in names:
                keys.setdefault(key(n), []).append(n)
            entry = {"names": set(names), "keys": keys, "keylist": list(keys)}
            self.mem[k] = entry
            return entry

    # ------------------------------------------------------------- matching
    @staticmethod
    def _rank(name, regions):
        """Lower is better: wanted region first, clean releases before betas/demos."""
        low = name.lower()
        r = next((i for i, reg in enumerate(regions) if f"({reg.lower()}" in low or f", {reg.lower()}" in low),
                 len(regions))
        return (bool(_BAD_TAGS.search(name)), r, low.count("("), len(name))

    def match(self, system, kind, wanted, title, regions):
        idx = self.names(system, kind)
        if idx is None:
            return None, False
        for w in wanted:                       # 1. the exact release name
            s = safe_name(w)
            if s in idx["names"]:
                return s, True
        for t in [title] + list(wanted):       # 2. same title, best region
            hits = idx["keys"].get(key(t))
            if hits:
                return min(hits, key=lambda n: self._rank(n, regions)), True
        k = key(title)                         # 3. close spelling (punctuation, small typos)
        if len(k) >= 4:
            close = difflib.get_close_matches(k, idx["keylist"], n=1, cutoff=0.9)
            if close:
                return min(idx["keys"][close[0]], key=lambda n: self._rank(n, regions)), True
        return None, True

    def urls(self, systems, wanted, title, regions):
        """Addresses of the best picture: box art, else title screen, else screenshot.
        Returns (urls, index_worked)."""
        any_index = False
        for kind in KINDS:
            for system in systems:
                name, ok = self.match(system, kind, wanted, title, regions)
                any_index = any_index or ok
                if name:
                    return [RAW_URL.format(repo=system.replace(" ", "_"), kind=kind,
                                           name=urllib.parse.quote(name))], True
        return [], any_index


_LOG = {"path": None, "count": 0}


def note_problem(text):
    """Keep the first few cover problems of each run in Data/cache/cover-problems.log, to see why
    covers are missing on a given PC."""
    if not _LOG["path"] or _LOG["count"] >= 400:
        return
    _LOG["count"] += 1
    try:
        with open(_LOG["path"], "a" if _LOG["count"] > 1 else "w", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S  ") + text + "\n")
    except OSError:
        pass


def _wiki_cands(title, year=""):
    base = _BRACKETS.sub("", title).strip()
    if not base:
        return []
    names = [base]
    plain = _CONSOLE_EDITION.sub("", base).strip()
    if plain and plain != base:            # "... – Nintendo Switch 2 Edition" -> the game's own article
        names.append(plain)
    if " - " in base:                      # "Ratchet & Clank - Tools of Destruction" -> "...: Tools of..."
        names.append(base.replace(" - ", ": ", 1))
    m = re.match(r"^(.*?) - .*\b(edition|collection|director's cut|complete|goty)\b", base, re.I)
    if m:                                  # "Dead Island - Zombie of the Year Edition" -> "Dead Island"
        names.append(m.group(1))
    m = re.match(r"^(.*?), (The|A|An)\b(.*)$", base)
    if m:                                  # "Godfather, The" -> "The Godfather"
        names.append(f"{m.group(2)} {m.group(1)}{m.group(3)}")
    cands = []
    for n in names:
        if year:
            cands.append(f"{n} ({year} video game)")
        cands += [f"{n} (video game)", n]
    return list(dict.fromkeys(cands))[:9]


def _wiki_pick(cands, alias, pages):
    for c in cands:
        t = c
        for _ in range(3):
            t = alias.get(t, t)
        p = pages.get(t)
        if not p or p.get("missing"):
            continue
        desc = ((p.get("pageprops") or {}).get("wikibase-shortdesc") or "").lower()
        src = (p.get("thumbnail") or {}).get("source")
        if not src or not is_game_desc(desc) or "series" in desc or "franchise" in desc:
            continue
        # The article must be about this game: same name, or one Wikipedia sends this name to.
        if t != c or key(t.split(" (")[0]) == key(c.split(" (")[0]):
            return net.clean_wiki_image(src)
    return None


# Wikipedia answers up to 50 titles in one request, so lookups for the covers on screen are
# gathered for a moment and sent together: about ten games per request instead of one.
_WIKI = {"lock": threading.Lock(), "wake": threading.Event(), "queue": [], "thread": None,
         "known": None, "dirty": 0}
_WIKI_MAX_TITLES = 50


def _wiki_known():
    if _WIKI["known"] is None:
        _WIKI["known"] = {}
        if _LOG["path"]:
            try:
                with open(os.path.join(os.path.dirname(_LOG["path"]), "wikicovers2.json"), encoding="utf-8") as f:
                    data = json.load(f)
                cutoff = time.time() - 30 * 86400
                _WIKI["known"] = {k: v for k, v in data.items() if isinstance(v, list) and v[1] > cutoff}
            except (OSError, ValueError):
                pass
    return _WIKI["known"]


def _wiki_save():
    if _LOG["path"] and _WIKI["dirty"]:
        try:
            write_json(os.path.join(os.path.dirname(_LOG["path"]), "wikicovers2.json"), _WIKI["known"])
            _WIKI["dirty"] = 0
        except OSError:
            pass


def _wiki_worker():
    while True:
        _WIKI["wake"].wait()
        time.sleep(0.25)                   # let the other covers on screen join this request
        with _WIKI["lock"]:
            batch, titles = [], []
            while _WIKI["queue"]:
                item = _WIKI["queue"][0]
                new = [c for c in item["cands"] if c not in titles]
                if titles and len(titles) + len(new) > _WIKI_MAX_TITLES:
                    break
                titles += new
                batch.append(_WIKI["queue"].pop(0))
            if not _WIKI["queue"]:
                _WIKI["wake"].clear()
        if not batch:
            continue
        q = urllib.parse.urlencode(dict(action="query", format="json", formatversion="2", redirects="1",
                                        titles="|".join(titles), prop="pageimages|pageprops",
                                        piprop="thumbnail", pithumbsize="320", pilicense="any",
                                        pilimit="max", ppprop="wikibase-shortdesc"))
        try:
            data = net.get_json(f"{WIKI_API}?{q}", timeout=20)
            query = data.get("query") or {}
            alias = {}
            for step in (query.get("normalized") or []) + (query.get("redirects") or []):
                alias[step.get("from")] = step.get("to")
            pages = {p.get("title"): p for p in query.get("pages") or []}
            known = _wiki_known()
            for item in batch:
                item["result"] = _wiki_pick(item["cands"], alias, pages)
                known[item["key"]] = [item["result"] or "", time.time()]
            _WIKI["dirty"] += len(batch)
            if _WIKI["dirty"] >= 20:
                _wiki_save()
        except net.Busy:
            for item in batch:
                item["result"] = False     # Wikipedia asked us to wait: try these again later
        except Exception as e:             # noqa: BLE001
            note_problem(f"Wikipedia lookup for {len(batch)} games failed: {e}")
            for item in batch:
                item["result"] = False
        for item in batch:
            item["done"].set()


def wiki_cover(title, year=""):
    """Backup for games the art library has no picture of (it has very few PS3 covers, for example):
    the cover shown on the game's Wikipedia article. Only articles described as a video game count,
    so a film or book with the same name is never used. Returns a picture address, None when there
    is none, or False when Wikipedia couldn't be reached."""
    cands = _wiki_cands(title, year)
    if not cands:
        return None
    k = "|".join(cands)
    with _WIKI["lock"]:
        hit = _wiki_known().get(k)
        if hit:
            return hit[0] or None
        item = {"cands": cands, "key": k, "done": threading.Event(), "result": False}
        _WIKI["queue"].append(item)
        if _WIKI["thread"] is None or not _WIKI["thread"].is_alive():
            _WIKI["thread"] = threading.Thread(target=_wiki_worker, daemon=True, name="wiki-covers")
            _WIKI["thread"].start()
        _WIKI["wake"].set()
    if not item["done"].wait(120):
        with _WIKI["lock"]:
            if item in _WIKI["queue"]:
                _WIKI["queue"].remove(item)
        return False
    return item["result"]


# Cover sets filed by the game's ID (its serial), for systems the main art library covers poorly:
#   GameTDB (art.gametdb.com): GameCube/Wii/Wii U ("GW7E69"), DS/3DS, Switch ("AZM3A") and PS3 ("BLUS30443").
#   xlenore/ps2-covers and xlenore/psx-covers on GitHub (the sets PCSX2 and DuckStation download from).
#   jimbob4000/hexflow-covers on GitHub: PS Vita, PSP and PS1 covers.
_GAMETDB = {"gc": "wii", "wii": "wii", "wiiu": "wiiu", "nds": "ds", "3ds": "3ds", "ps3": "ps3", "switch": "switch"}
_RAW = "https://raw.githubusercontent.com/"
_SONY_SERIAL = re.compile(r"[A-Z]{4}\d{5}")
_SONY_REGION = {"U": 0, "A": 0, "E": 1, "B": 1, "F": 1}      # 3rd/4th letter: US first, then Europe


def _sony_order(serial):
    if serial[:2] == "PC":                                  # Vita: PCSA/PCSE US, PCSB/PCSF Europe
        return {"A": 0, "E": 0, "B": 1, "F": 1}.get(serial[3], 2)
    return _SONY_REGION.get(serial[2], 2) if serial[2] in "UEJPK" else 2


def _tdb_region(console, serial):
    if console == "ps3":
        p = serial[:4]
        if p[2:3] == "U" or p in ("NPUB", "NPUA"):
            return ["US"]
        if p[2:3] == "J" or p in ("NPJB", "NPJA"):
            return ["JA"]
        if p[2:3] == "K":
            return ["KO"]
        return ["EN"]
    if console == "switch":
        return ["US", "EN", "JA"]
    code = serial[3:4]
    return {"E": ["US"], "J": ["JA"], "K": ["KO"], "P": ["EN"], "D": ["DE"], "F": ["FR"],
            "S": ["ES"], "I": ["IT"], "U": ["AU", "EN"]}.get(code, ["EN"])


def serial_urls(console, serials):
    """Box art addresses for a game's IDs (empty for systems none of these sets cover)."""
    serials = [s for s in dict.fromkeys(serials or []) if s]
    if console in ("ps1", "ps2", "psp", "vita"):
        ids = sorted((m.group(0) for s in serials for m in [_SONY_SERIAL.match(s)] if m), key=_sony_order)
        ids = list(dict.fromkeys(ids))[:3]
        urls = []
        for sid in ids:
            dashed = sid[:4] + "-" + sid[4:]
            if console == "ps2":
                urls.append(f"{_RAW}xlenore/ps2-covers/main/covers/default/{dashed}.jpg")
            elif console == "ps1":
                urls.append(f"{_RAW}xlenore/psx-covers/main/covers/default/{dashed}.jpg")
                urls.append(f"{_RAW}jimbob4000/hexflow-covers/main/Covers/PS1/{sid}.png")
            elif console == "psp":
                urls.append(f"{_RAW}jimbob4000/hexflow-covers/main/Covers/PSP/{sid}.png")
            else:
                urls.append(f"{_RAW}jimbob4000/hexflow-covers/main/Covers/PSVita/{sid}.png")
        return urls[:6]
    return gametdb_urls(console, serials)


def gametdb_urls(console, serials):
    """Box art addresses on GameTDB for a game's IDs (empty for systems GameTDB doesn't cover)."""
    plat = _GAMETDB.get(console)
    if not plat:
        return []
    ids = []
    for serial in serials or []:
        if console == "ps3":
            m = re.match(r"[A-Z]{4}\d{5}", serial)        # "BLES00728ANZ" -> "BLES00728"
            serial = m.group(0) if m else ""
        elif console in ("gc", "wii", "wiiu") and len(serial) != 6:
            serial = ""                                    # disc codes like "DLDOLGW7PEUR" aren't IDs
        elif console == "switch" and not re.fullmatch(r"[A-Z0-9]{5}", serial):
            serial = ""                                    # Switch IDs are 5 characters, e.g. "AZM3A"
        if serial and serial not in ids:
            ids.append(serial)
    order = {"US": 0, "EN": 1, "AU": 2, "JA": 3}
    ids.sort(key=lambda s: order.get(_tdb_region(console, s)[0], 2))
    urls = []
    exts = ("jpg", "png") if console == "switch" else ("png", "jpg")
    for serial in ids[:3]:
        for reg in _tdb_region(console, serial):
            for ext in exts:
                urls.append(f"https://art.gametdb.com/{plat}/cover/{reg}/{serial}.{ext}")
    return urls[:8]


# ---------------------------------------------------------------------------
# SteamGridDB (optional, needs the user's own free API key): covers for games no free source has.
# ---------------------------------------------------------------------------
SGDB_API = "https://www.steamgriddb.com/api/v2/"
SGDB_KEY_PAGE = "https://www.steamgriddb.com/profile/preferences/api"
_sgdb_state = {"bad_key": None}


def _sgdb_get(path, key):
    return net.get_json(SGDB_API + path, max_age=30 * 86400, timeout=15,
                        headers={"Authorization": f"Bearer {key}", "Accept": "application/json"})


def sgdb_cover(title, key):
    """A portrait cover from SteamGridDB for this title: a picture address, None when it has none,
    or False when it couldn't be reached (try again later)."""
    base = _BRACKETS.sub("", title).strip()
    if not key or not base or _sgdb_state["bad_key"] == key:
        return None
    names = [base]
    if " - " in base:
        names.append(base.replace(" - ", ": ", 1))
    m = re.match(r"^(.*?), (The|A|An)\b(.*)$", base)
    if m:
        names.insert(0, f"{m.group(2)} {m.group(1)}{m.group(3)}")
    try:
        for name in names:
            found = (_sgdb_get("search/autocomplete/" + urllib.parse.quote(name, safe=""), key) or {}).get("data") or []
            if not found:
                continue
            want = _norm(name)
            game = next((g for g in found if _norm(g.get("name", "")) == want), None)
            if game is None:
                game = next((g for g in found if _norm(g.get("name", "")).startswith(want)), None)
            if game is None:
                continue                  # only similar names: better no picture than the wrong one
            grids = (_sgdb_get(f"grids/game/{game['id']}?dimensions=600x900,342x482,660x930"
                               "&types=static&nsfw=false&humor=false", key) or {}).get("data") or []
            for g in grids:
                url = g.get("thumb") or g.get("url")
                if url:
                    return url
            return None
    except net.NetError as e:
        if "HTTP 401" in str(e) or "HTTP 403" in str(e):
            _sgdb_state["bad_key"] = key
            note_problem("SteamGridDB didn't accept the API key in Settings.")
            return None
        note_problem(f"SteamGridDB lookup for {title!r} failed: {str(e).replace(key, '***')}")
        return False
    except (ValueError, KeyError, TypeError):
        return None
    return None


def _norm(t):
    return re.sub(r"[^a-z0-9]+", " ", t.lower().replace("&", " and ")).strip()


# Steam's store search (no key needed) has tall cover art for most newer games that also came out on PC.
# It fills the gaps for PS4/PS5/Xbox/Switch games that the art library and Wikipedia have no picture of.
STEAM_SEARCH = "https://store.steampowered.com/api/storesearch/?"
STEAM_ART = "https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{id}/"
STEAM_SYSTEMS = {"ps3", "ps4", "ps5", "x360", "xboxone", "switch", "switch2", "wiiu", "vita"}
STEAM_FIRST = {"ps4", "ps5", "xboxone", "switch2"}   # Wikipedia rarely has these covers: ask Steam first
MSSTORE_FIRST = {"xboxone"}                   # the Microsoft Store sells nearly every Xbox game: ask it first
_STEAM = {"lock": threading.Lock(), "next": 0.0, "pause_until": 0.0, "known": None, "dirty": 0}
_STEAM_GAP = 0.4
_TM = re.compile(r"[™®©]")


def _steam_key(name):
    name = _TM.sub("", name or "").lower().replace("&", " and ")
    name = re.sub(r"\s*\((usa|europe|japan|world|[a-z]{2}(, ?[a-z]{2})*)\)", "", name)
    return re.sub(r"[^a-z0-9]+", "", name)


def steam_pause_left():
    return max(0.0, _STEAM["pause_until"] - time.time())


def _steam_file():
    return os.path.join(os.path.dirname(_LOG["path"]), "steam-covers5.json") if _LOG["path"] else None


def _steam_known():
    if _STEAM["known"] is None:
        _STEAM["known"] = {}
        path = _steam_file()
        if path:
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                cutoff = time.time() - 30 * 86400
                _STEAM["known"] = {k: v for k, v in data.items() if isinstance(v, list) and v[1] > cutoff}
            except (OSError, ValueError):
                pass
    return _STEAM["known"]


_CONSOLE_EDITION = re.compile(r"\s*[:\-–—]?\s*\b(?:console|ps4|ps5|playstation \d|xbox one|xbox series x\|?s?|"
                              r"(?:nintendo )?switch(?: 2)?)\s+edition(?:\s*\+.*)?$|"
                              r"\s+for (?:ps4|ps5|playstation \d|nintendo switch(?: 2)?)$", re.I)


def _plain(text):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s'&]", " ", _TM.sub("", text))).strip()


STEAM_SUGGEST = "https://store.steampowered.com/search/suggest?"


def _steam_suggest(term):
    """Games from the Steam store's type-ahead list, as [{"id", "name", "tiny_image"}]. Called with
    the Steam lock held and spaced like the main search."""
    wait = _STEAM["next"] - time.time()
    if wait > 0:
        time.sleep(wait)
    try:
        q = urllib.parse.urlencode({"term": term, "f": "games", "cc": "US", "realm": "1", "l": "english"})
        page = net.get_text(STEAM_SUGGEST + q, timeout=15)
    except net.NetError as e:
        note_problem(f"Steam suggestions for {term!r} failed: {e}")
        return []
    finally:
        _STEAM["next"] = time.time() + _STEAM_GAP
    found = []
    for block in re.split(r"<a ", page)[1:]:
        app = re.search(r'data-ds-appid="(\d+)"', block)
        name = re.search(r'class="match_name[^"]*"[^>]*>(.*?)</div>', block, re.S)
        img = re.search(r'<img src="([^"]+)"', block)
        if app and name:
            found.append({"type": "app", "id": int(app.group(1)), "name": html.unescape(name.group(1)).strip(),
                          "tiny_image": img.group(1) if img else ""})
    return found


def _steam_pick(items, want):
    apps = [i for i in items if isinstance(i, dict) and i.get("id") and i.get("type", "app") == "app"]
    for i in apps:
        if _steam_key(i.get("name")) == want:
            return i
    # Steam adds labels in brackets: "Accolade Sports Collection (QUByte Classics)".
    for i in apps:
        if _steam_key(re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", "", i.get("name") or "")) == want:
            return i
    # "Alan Wake 2" may be listed as "Alan Wake 2: Deluxe Edition"; only a subtitle after a colon/dash
    for i in apps:
        k = _steam_key(re.split(r"\s[:\-–]\s|:\s", i.get("name") or "")[0])
        if k == want and len(want) >= 6:
            return i
    return None


def steam_cover(title):
    """Tall cover art from the Steam store for a game also sold on PC. Returns a list of picture
    addresses (best first), None when Steam has no such game, or False when Steam couldn't be asked."""
    title = _CONSOLE_EDITION.sub("", _BRACKETS.sub("", title or "").strip()).replace(" - ", ": ")   # "Anno 1800 Console Edition"
    m = re.match(r"^(.*?), (The|A|An)\b(.*)$", title)
    if m:                                  # "Godfather, The" -> "The Godfather"
        title = f"{m.group(2)} {m.group(1)}{m.group(3)}"
    want = _steam_key(title)
    if len(want) < 3:
        return None
    with _STEAM["lock"]:
        hit = _steam_known().get(want)
        if hit:
            return hit[0] or None
        if time.time() < _STEAM["pause_until"]:
            return False
        wait = _STEAM["next"] - time.time()
        if wait > 0:
            time.sleep(wait)
        try:
            # Plain words only: Steam's search finds little when the term has ":" or "-" in it.
            term = _plain(title)
            q = urllib.parse.urlencode({"term": term, "l": "english", "cc": "US"})
            data = net.get_json(STEAM_SEARCH + q, timeout=15)
        except net.NetError as e:
            if "429" in str(e) or "403" in str(e):
                _STEAM["pause_until"] = time.time() + 120
            note_problem(f"Steam lookup failed: {e}")
            return False
        finally:
            _STEAM["next"] = time.time() + _STEAM_GAP
        if not isinstance(data, dict) or "items" not in data:     # not a real answer: don't remember it
            _STEAM["pause_until"] = time.time() + 60
            note_problem(f"Steam lookup for {title!r} gave an unexpected answer: {str(data)[:120]}")
            return False
        item = _steam_pick(data.get("items") or [], want)
        if not item:     # the store's own type-ahead list finds names the search above misses
            item = _steam_pick(_steam_suggest(term), want)
            if not item and ":" in title:
                item = _steam_pick(_steam_suggest(_plain(title.split(":")[0])), want)
        if not item and _STEAM.setdefault("logged", 0) < 40:
            _STEAM["logged"] += 1
            names = [i.get("name") for i in (data.get("items") or [])[:4] if isinstance(i, dict)]
            note_problem(f"Steam has no exact match for {title!r} (total {data.get('total')}): {names}")
        urls = []
        if item:
            base = STEAM_ART.format(id=item["id"])
            tiny = item.get("tiny_image") or ""
            hashed = tiny.split("?")[0].rsplit("/", 1)[0] + "/" if "/apps/" in tiny else base
            urls = list(dict.fromkeys([base + "library_600x900.jpg",
                                       hashed + "library_600x900.jpg", hashed + "header.jpg", base + "header.jpg"]))
        _steam_known()[want] = [urls, time.time()]
        _STEAM["dirty"] += 1
        if _STEAM["dirty"] >= 10 and _steam_file():
            try:
                write_json(_steam_file(), _STEAM["known"])
                _STEAM["dirty"] = 0
            except OSError:
                pass
        return urls or None


_NOT_VIDEO = re.compile(r"\b(?:board|card|tabletop|dice|party|parlor|drinking|role-playing game book|gamebook)"
                        r" game\b|\bgame show\b|\bfilm\b|\bnovel\b|\balbum\b|\bsong\b|developer|publisher|company|"
                        r"studio|\bengine\b|character|console\b|platform\b|website|esports|tournament|league")


def is_game_desc(desc):
    """Wikipedia's one-line description says it's a video game ("2024 fighting game", "video game")."""
    return bool(re.search(r"\bgames?\b", desc or "")) and not _NOT_VIDEO.search(desc or "")


# Last resort: search Wikipedia for the game instead of guessing the article's exact name. Finds
# articles whose name differs a little ("Alice Gear Aegis CS" vs "Alice Gear Aegis CS: Concerto ...").
_WSEARCH = {"lock": threading.Lock(), "known": None, "dirty": 0}


def _wsearch_file():
    return os.path.join(os.path.dirname(_LOG["path"]), "wikisearch2.json") if _LOG["path"] else None


def _wsearch_known():
    if _WSEARCH["known"] is None:
        _WSEARCH["known"] = {}
        path = _wsearch_file()
        if path:
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                cutoff = time.time() - 30 * 86400
                _WSEARCH["known"] = {k: v for k, v in data.items() if isinstance(v, list) and v[1] > cutoff}
            except (OSError, ValueError):
                pass
    return _WSEARCH["known"]


def _close_enough(article, want):
    """The article is about this game: same name once brackets and punctuation are gone, or the article's
    name is this one plus a subtitle ("Alice Gear Aegis CS" -> "Alice Gear Aegis CS: Concerto of Simulatrix")."""
    a = _steam_key(re.sub(r"\s*\([^)]*\)", "", article))
    if not a or not want:
        return False
    if a == want:
        return True
    # Only the article may add a subtitle: "Alice Gear Aegis" is a different game from "Alice Gear Aegis CS".
    return len(want) >= 8 and a.startswith(want)


def wiki_search_cover(title):
    """Returns a picture address, None when Wikipedia has nothing, or False when it couldn't be asked."""
    base = _CONSOLE_EDITION.sub("", _BRACKETS.sub("", title or "").strip()).replace(" - ", ": ")
    want = _steam_key(base)
    if len(want) < 4:
        return None
    with _WSEARCH["lock"]:
        hit = _wsearch_known().get(want)
    if hit:
        return hit[0] or None
    q = urllib.parse.urlencode(dict(action="query", format="json", formatversion="2", generator="search",
                                    gsrsearch=f"{base} video game", gsrlimit="5", gsrnamespace="0",
                                    prop="pageimages|pageprops", piprop="thumbnail", pithumbsize="320",
                                    pilicense="any", ppprop="wikibase-shortdesc"))
    try:
        data = net.get_json(f"{WIKI_API}?{q}", timeout=20)
    except net.NetError as e:
        if not isinstance(e, net.Busy):
            note_problem(f"Wikipedia search for {title!r} failed: {e}")
        return False
    found = ""
    pages = sorted((data.get("query") or {}).get("pages") or [], key=lambda p: p.get("index", 99))
    good = []
    for p in pages:
        desc = ((p.get("pageprops") or {}).get("wikibase-shortdesc") or "").lower()
        src = (p.get("thumbnail") or {}).get("source")
        if src and is_game_desc(desc) and "series" not in desc and _close_enough(p.get("title", ""), want):
            exact = _steam_key(re.sub(r"\s*\([^)]*\)", "", p.get("title", ""))) == want
            good.append((not exact, src))      # an article with exactly this name wins
    if good:
        found = net.clean_wiki_image(min(good, key=lambda g: g[0])[1])
    with _WSEARCH["lock"]:
        _wsearch_known()[want] = [found, time.time()]
        _WSEARCH["dirty"] += 1
        if _WSEARCH["dirty"] >= 10 and _wsearch_file():
            try:
                write_json(_wsearch_file(), _WSEARCH["known"])
                _WSEARCH["dirty"] = 0
            except OSError:
                pass
    return found or None


# No box art anywhere: a screenshot of the game from its Wikipedia article (articles about newer games
# usually show gameplay further down the page, even when their box art isn't on the site).
_WSHOT = {"lock": threading.Lock(), "known": None, "dirty": 0}
_SHOT_GOOD = re.compile(r"screen ?shot|gameplay|in-?game|screen|\bshot\b|combat|battle|level|stage|hud", re.I)
_SHOT_BAD = re.compile(r"logo|icon|wordmark|title|cover|box ?art|flag|symbol|commons|wiki|edit|question|portal|"
                       r"disambig|padlock|lock-|stub|signature|map|award|\.svg$|\.gif$|photo|portrait|"
                       r"headshot|\(cropped\)", re.I)


def _wshot_file():
    return os.path.join(os.path.dirname(_LOG["path"]), "wikishots.json") if _LOG["path"] else None


def _wshot_known():
    if _WSHOT["known"] is None:
        _WSHOT["known"] = {}
        path = _wshot_file()
        if path:
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                cutoff = time.time() - 30 * 86400
                _WSHOT["known"] = {k: v for k, v in data.items() if isinstance(v, list) and v[1] > cutoff}
            except (OSError, ValueError):
                pass
    return _WSHOT["known"]


def _wshot_remember(want, url):
    with _WSHOT["lock"]:
        _wshot_known()[want] = [url, time.time()]
        _WSHOT["dirty"] += 1
        if _WSHOT["dirty"] >= 5 and _wshot_file():
            try:
                write_json(_wshot_file(), _WSHOT["known"])
                _WSHOT["dirty"] = 0
            except OSError:
                pass


def wiki_screenshot(title):
    """A gameplay screenshot from the game's Wikipedia article. Returns a picture address, None when the
    article has none, or False when Wikipedia couldn't be asked."""
    base = _CONSOLE_EDITION.sub("", _BRACKETS.sub("", title or "").strip()).replace(" - ", ": ")
    want = _steam_key(base)
    if len(want) < 3:
        return None
    with _WSHOT["lock"]:
        hit = _wshot_known().get(want)
    if hit:
        return hit[0] or None
    try:
        # 1. the article: search, then keep a game article with this name (or this name plus a subtitle)
        q = urllib.parse.urlencode(dict(action="query", format="json", formatversion="2", generator="search",
                                        gsrsearch=f"{base} game", gsrlimit="6", gsrnamespace="0",
                                        prop="pageprops", ppprop="wikibase-shortdesc"))
        pages = sorted((net.get_json(f"{WIKI_API}?{q}", timeout=20).get("query") or {}).get("pages") or [],
                       key=lambda p: p.get("index", 99))
        arts = [p["title"] for p in pages if _close_enough(p.get("title", ""), want) and
                is_game_desc(((p.get("pageprops") or {}).get("wikibase-shortdesc") or "").lower())]
        if not arts:
            _wshot_remember(want, "")
            return None
        # 2. the pictures on that page; screenshots first
        q = urllib.parse.urlencode(dict(action="query", format="json", formatversion="2", titles=arts[0],
                                        prop="images", imlimit="50"))
        pages = (net.get_json(f"{WIKI_API}?{q}", timeout=20).get("query") or {}).get("pages") or []
        files = [i["title"] for p in pages for i in p.get("images") or []
                 if re.search(r"\.(jpe?g|png|webp)$", i.get("title", ""), re.I)]
        files = [f for f in files if not _SHOT_BAD.search(f)]
        files.sort(key=lambda f: not _SHOT_GOOD.search(f))
        if not files:
            _wshot_remember(want, "")
            return None
        # 3. a 320-pixel copy of the best one
        q = urllib.parse.urlencode(dict(action="query", format="json", formatversion="2", titles=files[0],
                                        prop="imageinfo", iiprop="url", iiurlwidth="320"))
        pages = (net.get_json(f"{WIKI_API}?{q}", timeout=20).get("query") or {}).get("pages") or []
        info = ((pages[0].get("imageinfo") or [{}])[0]) if pages else {}
        url = net.clean_wiki_image(info.get("thumburl") or info.get("url") or "")
    except net.NetError as e:
        if not isinstance(e, net.Busy):
            note_problem(f"Wikipedia screenshot lookup for {title!r} failed: {e}")
        return False
    _wshot_remember(want, url)
    return url or None


# ---------------------------------------------------------------------------
# Microsoft Store: many console games that are on neither Wikipedia nor Steam are sold for Xbox,
# and the store's search box suggestions carry each game's box art.
# ---------------------------------------------------------------------------
MSSTORE_SUGGEST = ("https://www.microsoft.com/msstoreapiprod/api/autosuggest?market=en-us"
                   "&clientId=7F27B536-CF6B-4C65-8638-A0F8CBDFCA65&sources=DCatAll-Products"
                   "&filter=+ClientType:StoreWeb&counts=8&")
_MS = {"lock": threading.Lock(), "next": 0.0, "pause_until": 0.0, "known": None, "dirty": 0, "logged": 0}


def _ms_file():
    return os.path.join(os.path.dirname(_LOG["path"]), "msstore-covers4.json") if _LOG["path"] else None


def _ms_known():
    if _MS["known"] is None:
        _MS["known"] = {}
        path = _ms_file()
        if path:
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                cutoff = time.time() - 30 * 86400
                _MS["known"] = {k: v for k, v in data.items() if isinstance(v, list) and v[1] > cutoff}
            except (OSError, ValueError):
                pass
    return _MS["known"]


def _ms_suggestions(data):
    """(name, picture address) pairs from the store's answer, wherever they sit in it."""
    out = []
    stack = [data]
    while stack:
        d = stack.pop()
        if isinstance(d, list):
            stack.extend(reversed(d))
        elif isinstance(d, dict):
            name, img = d.get("Title") or d.get("title"), d.get("ImageUrl") or d.get("imageUrl")
            if isinstance(name, str) and isinstance(img, str) and img:
                if img.startswith("//"):
                    img = "https:" + img
                out.append((name, img.split("?")[0] + "?w=360&h=480&mode=scale&q=90"))
            stack.extend(reversed([v for v in d.values() if isinstance(v, (list, dict))]))
    return out


_ADDON = re.compile(r"\b(?:pack|dlc|season pass|pass|bundle|soundtrack|upgrade|costume|outfit|skin|episode|"
                    r"expansion|add-?on|map|track|car|character|chapter|kit|set|coins?|points|credits|currency|"
                    r"vehicle|weapon|mission|level|stage|content|bonus|booster)s?\b", re.I)
_STORE_EDITION = re.compile(r"\s+[\-–:]\s+[^:\-–]*\b(?:edition|bundle)$", re.I)


def _words(text):
    return set(re.findall(r"[a-z0-9]+", _TM.sub("", text).lower().replace("&", " and ")))


def _same_words(a, b):
    """The same words in another order: "3D Billiards - Pool & Snooker - Remastered"."""
    wa = _words(a)
    return len(wa) >= 4 and wa == _words(b)


def msstore_cover(title):
    """Box art from the Microsoft Store's suggestions. Returns a picture address, None when the store
    has no game with this name, or False when it couldn't be asked."""
    title = _CONSOLE_EDITION.sub("", _BRACKETS.sub("", title or "").strip()).replace(" - ", ": ")
    m = re.match(r"^(.*?), (The|A|An)\b(.*)$", title)
    if m:
        title = f"{m.group(2)} {m.group(1)}{m.group(3)}"
    want = _steam_key(title)
    if len(want) < 3:
        return None
    with _MS["lock"]:
        hit = _ms_known().get(want)
        if hit:
            return hit[0] or None
        if time.time() < _MS["pause_until"]:
            return False
        wait = _MS["next"] - time.time()
        if wait > 0:
            time.sleep(wait)
        try:
            data = net.get_json(MSSTORE_SUGGEST + urllib.parse.urlencode({"query": _plain(title)}), timeout=15,
                                headers={"Accept": "application/json"})
        except net.NetError as e:
            _MS["pause_until"] = time.time() + 120
            note_problem(f"Microsoft Store lookup failed: {e}")
            return False
        except ValueError as e:     # not JSON
            _MS["pause_until"] = time.time() + 600
            note_problem(f"Microsoft Store gave an unexpected answer: {e}")
            return False
        finally:
            _MS["next"] = time.time() + 0.5
        sugg = _ms_suggestions(data)
        url = ""
        for name, img in sugg:      # same name, once the store's edition/platform labels are taken off
            clean = _CONSOLE_EDITION.sub("", re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", "", _TM.sub("", name)))
            clean = _STORE_EDITION.sub("", clean)       # "... - Vault Edition", never a "... - Bus Pack"
            if _steam_key(clean) == want or _same_words(clean, title):     # add-ons ("Bus Bound - Bus Pack") never match
                url = img
                break
        if not url:     # "8 To Glory - The Official Game of the PBR": the store adds a subtitle after a dash
            for name, img in sugg:
                parts = re.split(r"\s[\-–]\s", _TM.sub("", name), maxsplit=1)
                if len(parts) == 2 and len(want) >= 6 and _steam_key(parts[0]) == want and \
                        not _ADDON.search(parts[1]):
                    url = img
                    break
        if _MS["logged"] < 40:
            _MS["logged"] += 1
            note_problem(f"Microsoft Store for {title!r}: {'found' if url else 'no match'} "
                         f"{[n for n, _ in sugg[:5]]}")
        _ms_known()[want] = [url, time.time()]
        _MS["dirty"] += 1
        if _MS["dirty"] >= 5 and _ms_file():
            try:
                write_json(_ms_file(), _MS["known"])
                _MS["dirty"] = 0
            except OSError:
                pass
        return url or None

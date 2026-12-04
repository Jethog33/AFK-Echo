"""Per-console game lists.

Only two kinds of games are listed:
  1. Freely distributable homebrew from public catalogs (Homebrew Hub for
     GB/GBC/GBA/NES, plus GitHub releases of open-source homebrew).
  2. Games the user already owns: ROM/disc files found in their ROM folders.
Commercial ROMs are never downloaded.
"""
import json
import os
import re
import time
import urllib.parse
import zipfile

from . import catalog, custom, net
from .config import write_json

HH_API = "https://hh3.gbdev.io/api"
HH_SITE = "https://hh.gbdev.io/game/"
HH_TYPES = {"game", "homebrew", "demo"}   # skip ROM hacks, music and tools

# Hand-picked open-source homebrew published as GitHub releases, for consoles
# Homebrew Hub does not cover. Users can add more from the Games tab.
BUILTIN_GITHUB_HOMEBREW = [
    dict(console="nes", title="Thwaite", repo="pinobatch/thwaite-nes", asset=r"\.nes$",
         developer="Damian Yerrick", license="Open source"),
]


class Game:
    __slots__ = ("key", "console", "title", "source", "developer", "license", "path",
                 "remote", "status", "info_url", "version", "info")

    def __init__(self, key, console, title, source, developer="", license="", path=None,
                 remote=None, status="", info_url=None, version="", info=None):
        self.key, self.console, self.title, self.source = key, console, title, source
        self.developer, self.license, self.path, self.remote = developer, license, path, remote
        self.status, self.info_url, self.version = status, info_url, version
        self.info = info or {}


# ---------------------------------------------------------------------------
# Full game lists (titles and facts only) from the libretro-database
# ---------------------------------------------------------------------------
DB_BASE = "https://raw.githubusercontent.com/libretro/libretro-database/master/"
DB_FORMAT = 6     # bump when the saved game lists gain new facts, so old ones are fetched again
MAME_HASH = "https://raw.githubusercontent.com/mamedev/mame/master/hash/"
WIKI_PARSE = "https://en.wikipedia.org/w/api.php?action=parse&prop=wikitext&format=json&formatversion=2&redirects=1&page="
# The same page as finished HTML: used when the wikitext builds its table with templates (newer lists do).
WIKI_HTML = "https://en.wikipedia.org/w/api.php?action=parse&prop=text&format=json&formatversion=2&redirects=1&page="
# Download-only lists also hold add-ons, updates, themes and re-released older games: leave those out.
_DIGITAL_SKIP = re.compile(r"^[0-9a-f]{16}\b|\((?:Addon|Update|Title Update|Unlock Key|Soundtrack|Static Theme|"
                           r"Dynamic Theme|Video|PlayView|Web TV|Annual Subscription|Album|Legit CIA|upgrade|"
                           r"Virtual Console|Virtual Wii|PS2 Classics|PSone Classics|PS one Classics|Live|"
                           r"2x Bass Pedal|pro|RB3 version|Stackable|Unknown|Neo Geo|NG|PCE|TG16|Avatar|Wallpaper|GOD|Wii)\)"
                           r"|^(?:BBC iPlayer|Amazon(?: Prime)? Video|Netflix|Hulu(?: Plus)?|YouTube|VUDU|Crackle|Qore|"
                           r"Clan en|TVN Player|Plex|Twitch|Spotify|Crunchyroll|Vevo|Napster|Sky Go|Now TV|Maxdome)\b",
                           re.I)
# Where release years can be found, per system ("{}" is the database name, e.g. "Nintendo - GameCube").
YEAR_SOURCES = ("metadat/releaseyear/{}.dat", "metadat/{}.dat", "dat/{}.dat")
# Discs and downloads in the lists that aren't games: system updates, cheat discs, magazine and service discs.
_NOT_A_GAME = re.compile(r"\bfirmware\b|\bFW\b(?: Update)?$|^Action Replay\b|\bAging Disc\b|^Cube CD \d+$|"
                         r"SD Media Launcher|Cheat Construction|^Advance Connector|^Advance Game Port|"
                         r"^CD (?:avec|exclusif)\b|\bDemo Disc\b|\bSystem Update\b", re.I)
_SKIP_TAGS = re.compile(r"\((?:DLC|Theme|Avatars?)\)|\((?:[^)]*\b(?:Beta|Proto|Demo|Sample|Kiosk|Pirate|Program|Test|Debug|"
                        r"Prototype|Promo|Trial|Preview)\b[^)]*)\)|\[BIOS\]|\bBIOS\b", re.I)
_BRACKETS = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]")
_FIELD = re.compile(r'^\s*(name|description|region|releaseyear|developer|publisher|genre)\s+"?([^"\n]*?)"?\s*$',
                    re.M)


def base_title(name):
    return _BRACKETS.sub("", name).strip()


def norm_title(name):
    t = base_title(name).lower()
    # "Legend of Zelda, The - A Link to the Past" -> "the legend of zelda - a link to the past"
    m = re.match(r"^(.*?), (the|a|an)((?: - |: ).*)?$", t)
    if m:
        t = f"{m.group(2)} {m.group(1)}{m.group(3) or ''}"
    return re.sub(r"[^a-z0-9]+", "", t.replace("&", "and"))


def parse_dat(text, digital=False):
    """Parse a clrmamepro DAT into {norm_title: entry}, merging regional versions."""
    games = {}
    for block in re.split(r"\n\s*game\s*\(", text)[1:]:
        head = block.split("rom (", 1)[0]
        f = {}
        for k, v in _FIELD.findall(head):
            f.setdefault(k, v.strip())
        name = f.get("name")
        if not name or _SKIP_TAGS.search(name) or (digital and _DIGITAL_SKIP.search(name)):
            continue
        title = base_title(name)
        if not title:
            continue
        key = norm_title(title)
        e = games.get(key)
        if e is None:
            e = games[key] = dict(title=title, regions=[], names=[], year=f.get("releaseyear", ""),
                                  developer=f.get("developer", ""), publisher=f.get("publisher", ""),
                                  genre=f.get("genre", ""))
        if len(e["names"]) < 3:
            e["names"].append(name)       # full names, used to find box art
        for s in re.findall(r'serial\s+"([^"]+)"', block):   # disc/cartridge IDs, used to find box art
            for one in s.split(","):
                one = re.sub(r"[^A-Za-z0-9]", "", one).upper()
                if one and one not in e.setdefault("serials", []) and len(e["serials"]) < 4:
                    e["serials"].append(one)
        reg = f.get("region") or ", ".join(re.findall(r"\((USA|Europe|Japan|World|Korea|Asia|Brazil|"
                                                      r"Australia|France|Germany|Spain|Italy|China)[^)]*\)", name))
        for r in [x.strip() for x in reg.split(",") if x.strip()]:
            if r not in e["regions"]:
                e["regions"].append(r)
        for k in ("year", "developer", "publisher", "genre"):
            src = "releaseyear" if k == "year" else k
            if not e[k] and f.get(src):
                e[k] = f[src]
    return games


def parse_mame_list(text):
    """A MAME software list (hash/*.xml) as {norm_title: entry}."""
    import html
    games = {}
    for m in re.finditer(r'<software name="[^"]*"(?P<attrs>[^>]*)>(?P<body>.*?)</software>', text, re.S):
        if 'cloneof="' in m.group("attrs"):
            continue                                         # another version of a game already listed
        body = m.group("body")
        d = re.search(r"<description>(.*?)</description>", body)
        if not d:
            continue
        name = html.unescape(d.group(1)).strip()
        if _SKIP_TAGS.search(name) or re.search(r"\((?:prototype|hack|bootleg)", name, re.I):
            continue
        title = base_title(name)
        if not title:
            continue
        y = re.search(r"<year>(\d{4})</year>", body)
        pub = re.search(r"<publisher>(.*?)</publisher>", body)
        pub = html.unescape(pub.group(1)) if pub else ""
        games.setdefault(norm_title(title), dict(title=title, regions=[], names=[name], year=y.group(1) if y else "",
                                                 developer="", publisher="" if "unknown" in pub else pub, genre=""))
    return games


def _wiki_plain(t):
    t = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", t)          # [[link|text]] -> text
    t = re.sub(r"\{\{[^{}]*\}\}", "", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = t.replace("''", "").replace("&amp;", "&").replace("&nbsp;", " ")
    return " ".join(t.split()).strip(" |!")


def parse_wiki_list(text):
    """A Wikipedia "List of ... games" table as {norm_title: entry}: the title is the first cell of each
    row (in italics), the year the earliest release year in the row."""
    games = {}
    for row in re.split(r"\n\|-[^\n]*", text)[1:]:
        lines = [ln for ln in row.strip().split("\n") if ln.startswith(("|", "!"))]
        if not lines:
            continue
        first = lines[0]
        cell = re.split(r"\|\||!!", first)[0]
        m = re.search(r"''\s*(\[\[[^\]]+\]\]|[^'\n]+?)\s*''", cell)
        if not m:
            continue
        title = _wiki_plain(m.group(1))
        title = re.sub(r"\s*\((?:video game|[^)]*game)\)$", "", title, flags=re.I).strip()
        if not title or len(title) > 120 or title.lower() in ("title", "game"):
            continue
        years = re.findall(r"\b(19[7-9]\d|20[0-4]\d)\b", row)
        e = games.setdefault(norm_title(title), dict(title=title, regions=[], names=[title], year="",
                                                     developer="", publisher="", genre=""))
        if years and (not e["year"] or min(years) < e["year"]):
            e["year"] = min(years)
    return games


class _WikiTables(__import__("html.parser").parser.HTMLParser):
    """Rows of every "wikitable" in a rendered Wikipedia page: [[cell text, ...], ...] with, per row,
    whether its first cell is in italics (game titles are)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.depth, self.row, self.cell, self.skip = [], 0, None, None, []
        self.italic = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table":
            self.depth += 1 if (self.depth or "wikitable" in (a.get("class") or "")) else 0
        elif not self.depth:
            return
        elif tag == "tr":
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []
            self.italic = False
        elif self.skip and tag == self.skip[-1][0]:
            self.skip[-1][1] += 1                # same tag nested inside a hidden one
        elif tag in ("sup", "style", "script") or "display:none" in (a.get("style") or "").replace(" ", ""):
            self.skip.append([tag, 1])
        elif tag == "i" and self.cell is not None and not "".join(self.cell).strip():
            self.italic = True

    def handle_endtag(self, tag):
        if not self.depth:
            return
        if tag == "table":
            self.depth -= 1
        elif self.skip and tag == self.skip[-1][0]:
            self.skip[-1][1] -= 1
            if not self.skip[-1][1]:
                self.skip.pop()
        elif tag in ("td", "th") and self.cell is not None and self.row is not None:
            self.row.append((" ".join("".join(self.cell).split()), self.italic))
            self.cell = None
        elif tag == "tr" and self.row:
            self.rows.append(self.row)
            self.row = None

    def handle_data(self, data):
        if self.cell is not None and not self.skip:
            self.cell.append(data)


def parse_wiki_html(text):
    """A rendered Wikipedia "List of ... games" page as {norm_title: entry}: the title is the first cell
    of each table row when it's in italics, the year the earliest year in the row."""
    p = _WikiTables()
    try:
        p.feed(text or "")
    except Exception:
        pass
    games = {}
    for row in p.rows:
        title, italic = row[0]
        if not italic or len(row) < 2:
            continue
        title = re.sub(r"\s*\[[^\]]*\]$", "", title).strip(" †‡*§")
        title = re.sub(r"\s*\((?:video game|[^)]*game)\)$", "", title, flags=re.I).strip()
        if not title or len(title) > 120 or title.lower() in ("title", "game"):
            continue
        years = re.findall(r"\b(19[7-9]\d|20[0-4]\d)\b", " ".join(c for c, _ in row[1:]))
        e = games.setdefault(norm_title(title), dict(title=title, regions=[], names=[title], year="",
                                                     developer="", publisher="", genre=""))
        if years and (not e["year"] or min(years) < e["year"]):
            e["year"] = min(years)
    return games


def _db_signature(console_id):
    return "|".join("/".join(p) for p in catalog.GAME_DATABASES.get(console_id, []))


class GameDatabase:
    """Downloads and caches each system's full game list (no game files)."""

    def __init__(self, cache_dir):
        self.dir = os.path.join(cache_dir, "gamelists")
        os.makedirs(self.dir, exist_ok=True)
        self._mem = {}

    def _file(self, console_id):
        return os.path.join(self.dir, f"{console_id}.json")

    @staticmethod
    def available(console_id):
        return bool(catalog.GAME_DATABASES.get(console_id))

    def load(self, console_id):
        if console_id in self._mem:
            return self._mem[console_id]
        try:
            with open(self._file(console_id), "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return None
        self._mem[console_id] = data
        return data

    def outdated(self, console_id):
        """True if the list is missing or was saved by an older AFK Echo (without box-art names or years)."""
        data = self.load(console_id)
        return data is None or data.get("v") != DB_FORMAT or not self._same_sources(console_id, data) \
            or not data.get("games")         # an empty list (the page couldn't be read): try again

    @staticmethod
    def _same_sources(console_id, data):
        """False when the system's list now comes from more (or other) sources than when it was saved."""
        saved = data.get("src")
        if saved is None:              # saved before sources were recorded: only the single-source lists match
            return all(len(p) == 2 and p[0] not in ("mame", "wiki") for p in catalog.GAME_DATABASES.get(console_id, [])) \
                and console_id not in ("wiiu", "3ds", "ps3", "psp", "x360")
        return saved == _db_signature(console_id)

    def is_stale(self, console_id, max_age=7 * 86400):
        data = self.load(console_id)
        if data is not None and (data.get("v") != DB_FORMAT or not self._same_sources(console_id, data)):
            return True
        try:
            return time.time() - os.path.getmtime(self._file(console_id)) > max_age
        except OSError:
            return True

    @staticmethod
    def _add_years(merged, names):
        """Release years are kept in separate lists in the same database, and which list has them
        depends on the system (cartridge systems, PlayStation, GameCube/Wii...). Use every one that
        exists, keeping the earliest year across regions."""
        for name in names:
            for path in YEAR_SOURCES:
                try:
                    text = net.get_text(DB_BASE + urllib.parse.quote(path.format(name)), timeout=60)
                except net.NetError:
                    continue
                for block in re.split(r"\n\s*game\s*\(", text)[1:]:
                    m = re.search(r'^\s*(?:comment|name)\s+"([^"]+)"', block, re.M)
                    y = re.search(r'releaseyear\s+"?(\d{4})', block)
                    if not (m and y):
                        continue
                    e = merged.get(norm_title(m.group(1)))
                    if e is None:
                        continue
                    if not e.get("year") or y.group(1) < str(e["year"]):
                        e["year"] = y.group(1)
                    # These lists also carry the game's ID (e.g. GameCube "GW7E69"), used to find box art.
                    for s in re.findall(r'serial\s+"([^"]+)"', block)[:1]:
                        s = re.sub(r"[^A-Za-z0-9]", "", s).upper()
                        ids = e.setdefault("serials", [])
                        if s and s not in ids:
                            ids.insert(0, s)
                            del ids[6:]

    def _part_file(self, part):
        import hashlib
        h = hashlib.sha1("/".join(part).encode("utf-8")).hexdigest()[:16]
        return os.path.join(self.dir, "parts", h + ".json")

    def _fetch_part(self, part):
        """One source of a system's list. Raises net.NetError (or returns {}) when it can't be read."""
        folder, name = part[0], part[1]
        if folder == "mame":
            return parse_mame_list(net.get_text(MAME_HASH + urllib.parse.quote(name) + ".xml", timeout=90))
        if folder == "wiki":
            data = net.get_json(WIKI_PARSE + urllib.parse.quote(name), timeout=60)
            found = parse_wiki_list((data.get("parse") or {}).get("wikitext") or "")
            if len(found) < 20 and data.get("parse"):
                # The page exists but its table is built by templates: read the finished page instead.
                page = net.get_json(WIKI_HTML + urllib.parse.quote(name), timeout=90)
                more = parse_wiki_html((page.get("parse") or {}).get("text") or "")
                if len(more) > len(found):
                    found = more
            return found
        url = DB_BASE + urllib.parse.quote(f"{folder}/{name}.dat")
        return parse_dat(net.get_text(url, timeout=90), digital=len(part) > 2 and part[2] == "digital")

    def fetch(self, console_id, progress=None):
        """Download a system's full list. Each source falls back, in order, to: another way of reading it
        (Wikipedia's finished page), Wikidata, and the last copy of that source that downloaded fine.
        A list is never replaced by a much smaller one because a source was down."""
        merged = {}
        parts = catalog.GAME_DATABASES.get(console_id, [])
        art = catalog.art_systems(console_id)
        problems, from_saved = [], 0
        for i, part in enumerate(parts):
            folder, name = part[0], part[1]
            try:
                found = self._fetch_part(part)
            except Exception as e:  # a source that is down or changed: fall back below
                problems.append(f"{name}: {e}")
                found = {}
            pf = self._part_file(part)
            if found:
                try:
                    os.makedirs(os.path.dirname(pf), exist_ok=True)
                    write_json(pf, found)
                except OSError:
                    pass
            else:
                try:
                    with open(pf, encoding="utf-8") as f:
                        found = json.load(f)
                    from_saved += 1
                except (OSError, ValueError):
                    found = {}
            for k, e in found.items():
                if k in merged:
                    for r in e["regions"]:
                        if r not in merged[k]["regions"]:
                            merged[k]["regions"].append(r)
                else:
                    plain = folder not in ("mame", "wiki") and len(part) == 2
                    e["system"] = name if plain or not art else art[0]
                    merged[k] = e
            if progress:
                progress(i + 1, len(parts))
        if len(merged) < 50 and console_id in WIKIDATA_PLATFORMS:
            try:
                for k, e in wikidata_games(WIKIDATA_PLATFORMS[console_id]).items():
                    if k not in merged:
                        if art:
                            e["system"] = art[0]
                        merged[k] = e
            except Exception as e:  # Wikidata down too
                problems.append(f"Wikidata: {e}")
        old = self.load(console_id) or {}
        old_games = old.get("games") or {}
        keep = bool(old_games) and (not merged or (len(merged) < len(old_games) // 2 and
                                                   old.get("src") == _db_signature(console_id)))
        if keep:                                 # a source was down: the saved list is more complete
            try:
                os.utime(self._file(console_id))  # don't retry on every visit; try again in a week
            except OSError:
                pass
            return len(old_games)
        if not merged:
            raise net.NetError("No game list source could be reached. " + "; ".join(problems[:3]))
        self._add_years(merged, [p[1] for p in parts if p[0] not in ("mame", "wiki")])
        data = dict(updated=time.time(), games=merged, v=DB_FORMAT, src=_db_signature(console_id))
        write_json(self._file(console_id), data)
        self._mem[console_id] = data
        return len(merged)


# ---------------------------------------------------------------------------
# Wikidata: a second source for systems whose list comes from Wikipedia
# ---------------------------------------------------------------------------
WIKIDATA_SPARQL = "https://query.wikidata.org/sparql?format=json&query="
# The system's name(s) on Wikidata (its "platform" property on each game).
WIKIDATA_PLATFORMS = {
    "switch2": ["Nintendo Switch 2"],
    "ps5": ["PlayStation 5"],
    "ps4": ["PlayStation 4"],
    "xboxone": ["Xbox One", "Xbox Series X and Series S", "Xbox Series X", "Xbox Series S"],
}


def wikidata_games(platform_names):
    """{norm_title: entry} for every video game Wikidata lists on these platforms."""
    labels = " ".join('"%s"@en' % n.replace('"', "") for n in platform_names)
    query = ("SELECT ?name (MIN(?date) AS ?d) WHERE { VALUES ?pl { %s } ?platform rdfs:label ?pl . "
             "?item wdt:P400 ?platform ; wdt:P31 wd:Q7889 ; rdfs:label ?name . FILTER(LANG(?name) = \"en\") "
             "OPTIONAL { ?item wdt:P577 ?date } } GROUP BY ?item ?name" % labels)
    data = net.get_json(WIKIDATA_SPARQL + urllib.parse.quote(query), timeout=90,
                        headers={"Accept": "application/sparql-results+json"})
    games = {}
    for b in (data.get("results") or {}).get("bindings") or []:
        title = ((b.get("name") or {}).get("value") or "").strip()
        if not title or len(title) > 120:
            continue
        year = ((b.get("d") or {}).get("value") or "")[:4]
        e = games.setdefault(norm_title(title), dict(title=title, regions=[], names=[title], year="",
                                                     developer="", publisher="", genre=""))
        if year.isdigit() and (not e["year"] or year < e["year"]):
            e["year"] = year
    return games


# ---------------------------------------------------------------------------
# Homebrew Hub
# ---------------------------------------------------------------------------
def _dev_name(d):
    if isinstance(d, str):
        return d
    if isinstance(d, dict):
        return d.get("name", "")
    if isinstance(d, list):
        return ", ".join(_dev_name(x) for x in d if x)
    return ""


def _hh_default_file(entry):
    files = entry.get("files") or []
    playable = [f for f in files if f.get("playable")] or files
    for f in playable:
        if f.get("default"):
            return f
    return playable[0] if playable else None


def _hh_fingerprint(entry):
    f = _hh_default_file(entry) or {}
    return "|".join(str(x) for x in (f.get("filename"), f.get("version"), f.get("date"), entry.get("date")))


def _hh_page(platform, page):
    # The API's default order is newest-added first, which lets refresh() stop early.
    q = urllib.parse.urlencode({"platform": platform, "page": page, "page_elements": 10})
    return net.get_json(f"{HH_API}/search?{q}", max_age=0, timeout=30)


class HomebrewHubCatalog:
    """Caches the Homebrew Hub catalog per platform in the AFK Echo cache folder."""

    def __init__(self, cache_dir):
        self.dir = os.path.join(cache_dir, "homebrewhub")
        os.makedirs(self.dir, exist_ok=True)

    def _file(self, platform):
        return os.path.join(self.dir, f"{platform}.json")

    def load(self, platform):
        try:
            with open(self._file(platform), "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return {"entries": {}, "complete": False, "updated": 0}
        if any("shots" not in e for e in data.get("entries", {}).values()):
            data["complete"] = False      # older cache without screenshots: fetch again
        return data

    def save(self, platform, data):
        write_json(self._file(platform), data)

    def refresh(self, platform, progress=None):
        """Fetch new entries (newest first). Full download the first time.

        Returns the number of new or changed entries."""
        data = self.load(platform)
        entries = data["entries"]
        changed = 0
        page, total_pages = 1, 1
        while page <= total_pages:
            res = _hh_page(platform, page)
            total_pages = int(res.get("page_total") or 1)
            all_known = True
            for e in res.get("entries", []):
                slug = e.get("slug")
                if not slug or e.get("typetag") not in HH_TYPES:
                    continue
                slim = dict(slug=slug, title=e.get("title") or slug, developer=_dev_name(e.get("developer")),
                            license=e.get("license") or e.get("gameLicense") or "",
                            typetag=e.get("typetag"), file=_hh_default_file(e), fp=_hh_fingerprint(e),
                            shots=[x for x in (e.get("screenshots") or []) if isinstance(x, str)][:2])
                old = entries.get(slug)
                if old is None or old.get("fp") != slim["fp"]:
                    all_known = False
                    changed += 1
                entries[slug] = slim
            if progress:
                progress(page, total_pages)
            # Once we have the whole catalog, stop at the first page with nothing new.
            if data.get("complete") and all_known:
                break
            page += 1
        if page > total_pages:
            data["complete"] = True
        data["updated"] = time.time()
        self.save(platform, data)
        return changed

    @staticmethod
    def entry_manifest(slug):
        return net.get_json(f"{HH_API}/entry/{urllib.parse.quote(slug)}.json", max_age=0)

    @staticmethod
    def file_url(slug, filename):
        return f"{HH_API}/entry/{urllib.parse.quote(slug)}/{urllib.parse.quote(filename)}"


def platforms_for(console_id):
    return catalog.CONSOLE_BY_ID[console_id].get("hh") or []


# ---------------------------------------------------------------------------
# GitHub homebrew
# ---------------------------------------------------------------------------
def github_homebrew_latest(entry):
    data = net.get_json(f"https://api.github.com/repos/{entry['repo']}/releases/latest", max_age=1200)
    rx = re.compile(entry.get("asset") or r".", re.I)
    exts = tuple(catalog.CONSOLE_BY_ID[entry["console"]]["ext"]) + (".zip",)
    assets = [a for a in data.get("assets", []) if rx.search(a["name"]) and a["name"].lower().endswith(exts)]
    if not assets:
        return None
    a = assets[0]
    return dict(version=data.get("tag_name", ""), url=a["browser_download_url"], filename=a["name"],
                fp=f"{data.get('tag_name')}|{a['name']}|{a.get('updated_at')}")


def github_entries(cfg, console_id):
    items = [e for e in BUILTIN_GITHUB_HOMEBREW if e["console"] == console_id]
    items += [e for e in cfg.settings.data.get("custom_homebrew", []) if e.get("console") == console_id]
    return items


# ---------------------------------------------------------------------------
# Local ROM scanning
# ---------------------------------------------------------------------------


def nice_title(filename):
    if os.path.basename(filename).upper() == "EBOOT.BIN":
        return ps3_title(filename)
    if os.path.basename(filename).lower() == "microsoftgame.config":   # unpacked Xbox game: its folder's name
        filename = os.path.basename(os.path.dirname(filename)) or filename
        base = _BRACKETS.sub("", filename.replace("_", " "))
        return " ".join(base.split()).strip() or filename
    base = os.path.splitext(os.path.basename(filename))[0]
    base = _BRACKETS.sub("", base.replace("_", " "))      # drop "(USA)", "[!]" and similar tags
    return " ".join(base.split()).strip() or os.path.basename(filename)


def _ext_owners():
    owners = {}
    for c in catalog.CONSOLES:
        if c.get("experimental"):
            continue
        for e in c["ext"]:
            owners.setdefault(e.lower(), []).append(c["id"])
    return owners


# ---------------------------------------------------------------------------
# Zipped games: a .zip / .7z dropped into Games is a game if it holds a game file.
# ---------------------------------------------------------------------------
ARCHIVE_EXTS = (".zip", ".7z", ".rar")
_members_cache = {}
_disk_cache = {"dir": None, "data": None}
PS3_BOOT = "PS3_GAME/USRDIR/EBOOT.BIN"


def set_cache_dir(path):
    """Where the list of files inside each archive is remembered between runs."""
    if _disk_cache["dir"] != path:
        _disk_cache.update(dir=path, data=None)


def _archive_store():
    if _disk_cache["data"] is None:
        data = {}
        if _disk_cache["dir"]:
            try:
                with open(os.path.join(_disk_cache["dir"], "archives.json"), encoding="utf-8") as f:
                    data = json.load(f)
            except (OSError, ValueError):
                data = {}
        _disk_cache["data"] = data
    return _disk_cache["data"]


def _save_archive_store():
    if _disk_cache["dir"] and _disk_cache["data"] is not None:
        try:
            os.makedirs(_disk_cache["dir"], exist_ok=True)
            write_json(os.path.join(_disk_cache["dir"], "archives.json"), _disk_cache["data"])
        except OSError:
            pass


def zip_native(console_id):
    """Systems whose games ARE zip files (arcade ROM sets, Game & Watch...): keep those zips as they are."""
    return ".zip" in catalog.CONSOLE_BY_ID[console_id]["ext"]


def _list_with_tools(path):
    """File names inside a .7z / .rar using 7-Zip, or Windows' own tar.exe. None if neither can read it."""
    import shutil
    import subprocess
    from . import installer
    tool = installer._find_7z_tool()
    if tool:
        try:
            r = subprocess.run([tool, "l", "-ba", "-slt", path], capture_output=True, timeout=120,
                               **installer._no_window())
            if r.returncode == 0:
                names, cur, is_dir = [], None, False
                for line in r.stdout.decode("utf-8", "replace").splitlines() + [""]:
                    if line.startswith("Path = "):
                        cur, is_dir = line[7:].strip(), False
                    elif line.startswith(("Folder = +", "Attributes = D")):
                        is_dir = True
                    elif not line.strip() and cur:
                        if not is_dir:
                            names.append(cur.replace("\\", "/"))
                        cur = None
                return names
        except (OSError, subprocess.SubprocessError):
            pass
    tar = shutil.which("tar")
    if tar:
        try:
            r = subprocess.run([tar, "-tf", path], capture_output=True, timeout=300, **installer._no_window())
            if r.returncode == 0:
                lines = r.stdout.decode("utf-8", "replace").splitlines()
                return [n.replace("\\", "/") for n in lines if n.strip() and not n.endswith(("/", "\\"))]
        except (OSError, subprocess.SubprocessError):
            pass
    return None


def archive_members(path):
    """File names inside a .zip, .7z or .rar (remembered; empty if it can't be read).

    .zip is read directly. .7z uses py7zr when installed, otherwise 7-Zip or Windows' tar.exe;
    .rar uses 7-Zip or tar.exe."""
    try:
        st = os.stat(path)
    except OSError:
        return []
    key = f"{os.path.abspath(path)}|{int(st.st_mtime)}|{st.st_size}"
    if key in _members_cache:
        return _members_cache[key]
    store = _archive_store()
    if key in store:
        _members_cache[key] = store[key]
        return store[key]
    low = path.lower()
    names = None
    if low.endswith(".zip"):
        try:
            with zipfile.ZipFile(path) as z:
                names = [i.filename for i in z.infolist() if not i.is_dir()]
        except Exception:
            names = None          # unusual zip: let 7-Zip / tar have a go
    elif low.endswith(".7z"):
        try:
            import py7zr
            with py7zr.SevenZipFile(path, "r") as z:
                names = [f.filename for f in z.list() if not f.is_directory]
        except Exception:
            names = None
    if names is None:
        names = _list_with_tools(path)
    if names is None:
        _members_cache[key] = []
        return []                 # nothing could read it: try again next time (7-Zip may get installed)
    names = [n.replace("\\", "/") for n in names]
    _members_cache[key] = names
    store[key] = names
    _save_archive_store()
    return names


def ps3_boot(names):
    """The PS3 game's start file (…/PS3_GAME/USRDIR/EBOOT.BIN) in a list of names, or None."""
    for n in names:
        u = n.replace("\\", "/").upper()
        if u == PS3_BOOT or u.endswith("/" + PS3_BOOT):
            return n
    return None


def _sfo_title(path):
    """The TITLE field of a PS3 PARAM.SFO file, or ''."""
    import struct
    try:
        with open(path, "rb") as f:
            b = f.read(65536)
        if b[:4] != b"\0PSF":
            return ""
        key_start, data_start, count = struct.unpack("<III", b[8:20])
        for i in range(count):
            ko, _fmt, ln, _mx, do = struct.unpack("<HHIII", b[20 + i * 16:36 + i * 16])
            k = b[key_start + ko:b.index(b"\0", key_start + ko)].decode("ascii", "ignore")
            if k == "TITLE":
                return b[data_start + do:data_start + do + ln].split(b"\0")[0].decode("utf-8", "ignore").strip()
    except (OSError, ValueError, struct.error):
        pass
    return ""


def ps3_title(boot):
    """Name for a PS3 game folder, from its EBOOT.BIN path: the folder's name, or the title in PARAM.SFO
    when the folder is only named by its ID (BLUS12345)."""
    usrdir = os.path.dirname(boot)
    game = os.path.dirname(usrdir)                      # PS3_GAME (disc) or the game folder (installed)
    root = os.path.dirname(game) if os.path.basename(game).upper() == "PS3_GAME" else game
    name = os.path.basename(root)
    if not name or re.fullmatch(r"[A-Z]{4}\d{5}", name):
        t = _sfo_title(os.path.join(game, "PARAM.SFO"))
        if t:
            return t
    return nice_title(name + ".x") if name else "PS3 game"


def archive_game_files(path, exts=None, console=None):
    """The game files packed inside an archive, or [] when it isn't a packed game
    (for example an arcade ROM set full of chip dumps)."""
    names = archive_members(path)
    if not names:
        return []
    boot = ps3_boot(names)
    if boot:                                           # a PS3 game folder, packed up
        return [boot] if console in (None, "ps3") else []
    owners = _ext_owners()
    games_inside = [n for n in names if _full_ext(n) in (exts or owners) and _full_ext(n) not in ARCHIVE_EXTS]
    sheets = [n for n in games_inside if n.lower().endswith((".cue", ".gdi", ".m3u"))]
    if not games_inside:
        return []
    if not sheets and len(names) > 4:
        return []   # lots of loose files with no disc sheet: an arcade set, not a packed game
    return games_inside


def archive_console(path, db=None):
    """Which console a packed game is for, from the files inside (None if unclear)."""
    owners = _ext_owners()
    inner = archive_game_files(path)
    if inner and ps3_boot(inner):
        return "ps3"
    sets = [set(c for c in owners.get(_full_ext(n), []) if not zip_native(c)) for n in inner]
    sets = [x for x in sets if x]
    # A file type only one system uses (.n64, .gba, .nds...) settles it.
    unique = {next(iter(x)) for x in sets if len(x) == 1}
    if len(unique) == 1:
        return next(iter(unique))
    if not sets:
        return None
    cands = set.intersection(*sets) or set.union(*sets)
    # Shared types (.cue, .iso, .bin...): look the title up in each system's game list.
    key = norm_title(nice_title(os.path.basename(path)))
    hits = [cid for cid in cands if db and (db.load(cid) or {}).get("games", {}).get(key)]
    return hits[0] if len(hits) == 1 else None


def _full_ext(name):
    low = name.lower()
    return ".tar.gz" if low.endswith(".tar.gz") else os.path.splitext(low)[1]


def loose_games(cfg, db=None):
    """Game files put in the Games folder but not in a console's folder.

    Returns {console_id: [paths]}, plus "?" for files that couldn't be matched.
    A file is matched by an extension only one console uses (.n64, .gba, .nds...),
    or for shared extensions (.iso, .bin, .cue...) by its title in a game list."""
    root = cfg.bios_dir
    out = {}
    if not os.path.isdir(root):
        return out
    console_dirs = set()
    for c in catalog.CONSOLES:
        for d in cfg._console_folders_in_games(c["id"]):
            console_dirs.add(os.path.normcase(os.path.abspath(d)))
    owners = _ext_owners()
    for r, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d.lower() != "bios"
                   and os.path.normcase(os.path.abspath(os.path.join(r, d))) not in console_dirs]
        sheet_dirs = any(f.lower().endswith((".cue", ".gdi", ".m3u")) for f in files)
        for f in files:
            ext = _full_ext(f)
            p = os.path.join(r, f)
            if ext in ARCHIVE_EXTS:
                cid = archive_console(p, db)
                if cid:
                    out.setdefault(cid, []).append(p)
                    continue
            cands = owners.get(ext)
            if not cands or (sheet_dirs and ext in (".bin", ".raw", ".img")):
                continue
            if len(cands) == 1:
                out.setdefault(cands[0], []).append(p)
                continue
            key = norm_title(nice_title(f))
            hits = [cid for cid in cands if db and (db.load(cid) or {}).get("games", {}).get(key)]
            if len(hits) == 1:
                out.setdefault(hits[0], []).append(p)
            else:
                out.setdefault("?", []).append(p)
    return out


def _drop_packed_copies(paths):
    """An unpacked copy wins over the archive it came from (both in the folder): list the game once."""
    unpacked = {norm_title(nice_title(p)) for p in paths if not p.lower().endswith(ARCHIVE_EXTS)}
    return [p for p in paths if not (p.lower().endswith(ARCHIVE_EXTS) and norm_title(nice_title(p)) in unpacked)]


def _ps3_folder_boot(root, dirs):
    """EBOOT.BIN of an unpacked PS3 game in this folder (disc layout PS3_GAME/USRDIR, or installed USRDIR)."""
    for d in dirs:
        if d.upper() == "PS3_GAME":
            for u in ("USRDIR", "usrdir"):
                p = os.path.join(root, d, u, "EBOOT.BIN")
                if os.path.isfile(p):
                    return p
    for d in dirs:
        if d.upper() == "USRDIR":
            p = os.path.join(root, d, "EBOOT.BIN")
            if os.path.isfile(p) and os.path.isfile(os.path.join(root, "PARAM.SFO")):
                return p
    return None


def scan_roms(cfg, console_id, limit=20000, db=None, loose=None):
    c = catalog.CONSOLE_BY_ID[console_id]
    exts = tuple(e.lower() for e in c["ext"])
    homebrew_dir = os.path.join(cfg.console_rom_dir(console_id), "homebrew")
    found = []
    seen = set()
    set_cache_dir(cfg.cache_dir)
    for folder in cfg.rom_folders(console_id):
        if not os.path.isdir(folder):
            continue
        for root, dirs, files in os.walk(folder):
            dirs[:] = [d for d in dirs if d.lower() != "bios"]   # BIOS files aren't games
            if os.path.abspath(root).startswith(os.path.abspath(homebrew_dir)):
                continue
            if console_id == "ps3":
                boot = _ps3_folder_boot(root, dirs)
                if boot:
                    dirs[:] = []                                 # a whole game: don't list the files inside
                    if boot not in seen:
                        seen.add(boot)
                        found.append(boot)
                    continue
            # A .cue/.gdi/.m3u describes the disc; don't also list its .bin tracks.
            sheet_dirs = any(f.lower().endswith((".cue", ".gdi", ".m3u")) for f in files)
            for f in files:
                low = f.lower()
                if not low.endswith(exts):
                    # A zipped game for this console, e.g. "Star Fox 64 (USA).zip" in Games/Nintendo 64.
                    if not (low.endswith(ARCHIVE_EXTS)
                            and archive_game_files(os.path.join(root, f), exts, console_id)):
                        continue
                if sheet_dirs and low.endswith((".bin", ".raw", ".img")):
                    continue
                p = os.path.join(root, f)
                if p in seen:
                    continue
                seen.add(p)
                found.append(p)
                if len(found) >= limit:
                    return _drop_packed_copies(found)
    if loose is None:
        loose = loose_games(cfg, db)
    for p in loose.get(console_id, []):
        if p not in seen:
            seen.add(p)
            found.append(p)
    return _drop_packed_copies(found)


# ---------------------------------------------------------------------------
# Building the list shown in the GUI
# ---------------------------------------------------------------------------
def list_games(cfg, hh, console_id, db=None):
    games = []
    downloaded = cfg.games.data
    # 1. The user's own ROMs.
    owned = {}
    for p in scan_roms(cfg, console_id, db=db):
        g = Game(key="local:" + p, console=console_id, title=nice_title(p),
                 source="Your files", path=p, status="Downloaded")
        owned.setdefault(norm_title(g.title), g)
        games.append(g)
    # 1b. Every game released for the system, from the public game database.
    data = db.load(console_id) if db else None
    if data:
        for k, e in data["games"].items():
            if _NOT_A_GAME.search(e.get("title", "")):
                continue
            mine = owned.get(k)
            if mine:
                mine.info = e          # enrich the user's own file with the database facts
                continue
            games.append(Game(key="db:" + k, console=console_id, title=e["title"], source="Game list",
                              developer=e.get("developer") or e.get("publisher", ""),
                              license=", ".join(e.get("regions", [])[:3]), status="Not owned", info=e))
    # 1c. Games the user added in Settings › Your additions (e.g. ones that aren't out yet).
    listed = {norm_title(g.title) for g in games}
    for title, year in custom.games_for(cfg.settings.data, console_id):
        if norm_title(title) in listed:
            continue
        listed.add(norm_title(title))
        games.append(Game(key="my:" + norm_title(title), console=console_id, title=title, source="Added by you",
                          status="Not owned", info={"year": year} if year else {}))
    # 2. Homebrew Hub.
    for plat in platforms_for(console_id):
        for slug, e in hh.load(plat)["entries"].items():
            key = f"hh:{plat}:{slug}"
            rec = downloaded.get(key)
            status = "Not downloaded"
            path = None
            if rec and os.path.exists(rec.get("path", "")):
                path = rec["path"]
                newer = rec.get("update_available") or (rec.get("cfp") and rec["cfp"] != e.get("fp"))
                status = "Update available" if newer else "Downloaded"
            if not e.get("file") and not path:
                continue
            games.append(Game(key=key, console=console_id, title=e["title"], source="Homebrew Hub",
                              developer=e.get("developer", ""), license=e.get("license", ""),
                              path=path, remote=dict(kind="hh", slug=slug, platform=plat, entry=e),
                              status=status, info_url=HH_SITE + slug))
    # 3. GitHub homebrew.
    for entry in github_entries(cfg, console_id):
        key = f"gh:{entry['repo']}"
        rec = downloaded.get(key)
        path = rec["path"] if rec and os.path.exists(rec.get("path", "")) else None
        status = "Downloaded" if path else "Not downloaded"
        if path and rec.get("update_available"):
            status = "Update available"
        games.append(Game(key=key, console=console_id, title=entry["title"], source="GitHub homebrew",
                          developer=entry.get("developer", ""), license=entry.get("license", ""), path=path,
                          remote=dict(kind="gh", entry=entry), status=status,
                          info_url=f"https://github.com/{entry['repo']}"))
    order = {"Your files": 0, "Homebrew Hub": 1, "GitHub homebrew": 1, "Game list": 2}
    games.sort(key=lambda g: (order.get(g.source, 3), g.title.lower()))
    return games


def _store_download(cfg, key, path, fp, version="", cfp=None):
    # fp: fingerprint of what we downloaded; cfp: catalog-list fingerprint at that time.
    cfg.games.data[key] = dict(path=path, fp=fp, version=version, downloaded_at=time.time(),
                               update_available=False, cfp=cfp)
    cfg.games.save()


def _unzip_rom(zip_path, console_id):
    """Some homebrew ships zipped; pull out the ROM so emulators can open it."""
    exts = tuple(catalog.CONSOLE_BY_ID[console_id]["ext"])
    out_dir = os.path.dirname(zip_path)
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            if info.filename.lower().endswith(exts) and not info.is_dir():
                dest = os.path.join(out_dir, os.path.basename(info.filename))
                with z.open(info) as s, open(dest, "wb") as d:
                    d.write(s.read())
                return dest
    return zip_path


def download_game(cfg, game, progress=None):
    """Download (or re-download) a homebrew game. Returns its local path."""
    folder = os.path.join(cfg.console_rom_dir(game.console), "homebrew")
    os.makedirs(folder, exist_ok=True)
    r = game.remote
    if r["kind"] == "hh":
        manifest = HomebrewHubCatalog.entry_manifest(r["slug"])
        f = _hh_default_file(manifest)
        if not f:
            raise net.NetError("This entry has no downloadable file.")
        safe = re.sub(r"[^\w.\- ]", "_", os.path.basename(f["filename"]))
        dest = os.path.join(folder, f"{r['slug']}__{safe}")
        net.download(HomebrewHubCatalog.file_url(r["slug"], f["filename"]), dest, progress=progress)
        if dest.lower().endswith(".zip"):
            dest = _unzip_rom(dest, game.console)
        _store_download(cfg, game.key, dest, _hh_fingerprint(manifest), f.get("version") or "",
                        cfp=(r.get("entry") or {}).get("fp"))
        return dest
    latest = github_homebrew_latest(r["entry"])
    if not latest:
        raise net.NetError("The project's latest release has no ROM file to download.")
    safe = re.sub(r"[^\w.\- ]", "_", latest["filename"])
    dest = os.path.join(folder, safe)
    net.download(latest["url"], dest, progress=progress)
    if dest.lower().endswith(".zip"):
        dest = _unzip_rom(dest, game.console)
    _store_download(cfg, game.key, dest, latest["fp"], latest["version"])
    return dest


def check_game_update(cfg, game):
    """True if a newer version of a downloaded homebrew game exists."""
    rec = cfg.games.data.get(game.key)
    if not rec or not game.remote:
        return False
    r = game.remote
    if r["kind"] == "hh":
        fp = _hh_fingerprint(HomebrewHubCatalog.entry_manifest(r["slug"]))
    else:
        latest = github_homebrew_latest(r["entry"])
        fp = latest["fp"] if latest else rec.get("fp")
    has = fp != rec.get("fp")
    if rec.get("update_available") != has:
        rec["update_available"] = has
        cfg.games.save()
    return has


def check_all_downloaded(cfg, hh, log=None):
    """Startup check: refresh catalogs for downloaded homebrew and mark updates."""
    updates = []
    for key, rec in list(cfg.games.data.items()):
        try:
            if key.startswith("gh:"):
                repo = key[3:]
                entry = next((e for e in BUILTIN_GITHUB_HOMEBREW + cfg.settings.data.get("custom_homebrew", [])
                              if e["repo"] == repo), None)
                if not entry:
                    continue
                latest = github_homebrew_latest(entry)
                if latest and latest["fp"] != rec.get("fp"):
                    rec["update_available"] = True
                    updates.append(entry["title"])
            elif key.startswith("hh:"):
                _, plat, slug = key.split(":", 2)
                e = hh.load(plat)["entries"].get(slug)
                if e and rec.get("cfp") and e.get("fp") != rec["cfp"]:
                    rec["update_available"] = True
                    updates.append(e.get("title", slug))
        except net.NetError as ex:
            if log:
                log(f"Could not check {key}: {ex}")
    cfg.games.save()
    return updates

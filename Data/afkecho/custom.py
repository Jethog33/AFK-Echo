"""Consoles, emulators and games you add yourself (Settings › Your additions).

They are kept in settings.json and merged into the built-in catalog when AFK Echo starts and whenever
they change, so they show up next to the built-in ones: a console gets its tile and Games folder, an
emulator can be installed (from a GitHub repo automatically, otherwise from its website) and launched,
and a game is listed in its console's game list.
"""
import re

from . import catalog
from .config import OS

KEYS = ("custom_consoles", "custom_emulators", "custom_games")
MAKER = "Added by you"
_NO_EMU = ("You added this system. When an emulator for it exists, add it in Settings › Your additions "
           "and pick this system.")
_base = {}      # the built-in emulator list of each console, before anything was added


def new_id(name, taken):
    """A short id for something new, never the same as a built-in or earlier one."""
    root = "my_" + (re.sub(r"[^a-z0-9]+", "_", (name or "").lower()).strip("_") or "item")
    i, cid = 2, root
    while cid in taken:
        cid, i = f"{root}_{i}", i + 1
    return cid


def parse_exts(text):
    """".iso, bin  .CHD" -> [".iso", ".bin", ".chd"]"""
    out = []
    for part in re.split(r"[\s,;]+", (text or "").lower()):
        part = part.strip(".* ")
        if part and "." + part not in out:
            out.append("." + part)
    return out


def _emulator(e):
    exe = {OS: [e["exe"].lower()]} if e.get("exe") else {}
    desc = e.get("desc") or "An emulator you added."
    if e.get("repo"):
        d = catalog._gh(e["name"], e["repo"], desc, site=e.get("site") or None, exe=exe)
    else:
        site = e.get("site") or "https://www.google.com/search?q=" + re.sub(r"\s+", "+", e["name"] + " emulator")
        d = catalog._page(e["name"], site, desc, exe=exe,
                          note="Download it from its website, then unpack it into the folder AFK Echo opens. "
                               "AFK Echo finds it there by itself.")
    d["custom"] = True
    return d


def apply(settings):
    """Merge the user's additions (settings.data) into catalog.CONSOLES / CONSOLE_BY_ID / EMULATORS."""
    # Start again from the built-in catalog, so removed items disappear.
    catalog.CONSOLES[:] = [c for c in catalog.CONSOLES if not c.get("custom")]
    for cid in [k for k, v in catalog.CONSOLE_BY_ID.items() if v.get("custom")]:
        del catalog.CONSOLE_BY_ID[cid]
    for eid in [k for k, v in catalog.EMULATORS.items() if v.get("custom")]:
        del catalog.EMULATORS[eid]
    for c in catalog.CONSOLES:
        c["emulators"] = list(_base.setdefault(c["id"], list(c["emulators"])))

    for c in settings.get("custom_consoles") or []:
        if not c.get("id") or c["id"] in catalog.CONSOLE_BY_ID:
            continue
        try:
            year = int(c.get("year") or 0)
        except ValueError:
            year = 0
        entry = catalog._c(c["id"], c.get("name") or c["id"], c.get("maker") or MAKER, year or 9999,
                           list(c.get("ext") or []), [])
        entry["custom"] = True
        catalog.CONSOLES.append(entry)
        catalog.CONSOLE_BY_ID[c["id"]] = entry
    for e in settings.get("custom_emulators") or []:
        if not e.get("id") or not e.get("name") or e["id"] in catalog.EMULATORS:
            continue
        catalog.EMULATORS[e["id"]] = _emulator(e)
        for cid in e.get("consoles") or []:
            c = catalog.CONSOLE_BY_ID.get(cid)
            if c is not None and e["id"] not in c["emulators"]:
                c["emulators"].append(e["id"])
    for c in catalog.CONSOLES:
        if c.get("custom"):
            c["experimental"] = None if c["emulators"] else _NO_EMU
    catalog.CONSOLES.sort(key=lambda c: (c["year"], c["name"]))


def games_for(settings, console_id):
    """[(title, year)] the user added for this console."""
    return [(g["title"], g.get("year") or "") for g in settings.get("custom_games") or []
            if g.get("console") == console_id and g.get("title")]


def remove(settings, kind, item_id):
    """Take an addition out again. Removing a console also removes the games added for it."""
    key = {"console": "custom_consoles", "emulator": "custom_emulators", "game": "custom_games"}[kind]
    settings[key] = [x for x in settings.get(key) or [] if x.get("id") != item_id]
    if kind == "console":
        settings["custom_games"] = [g for g in settings.get("custom_games") or [] if g.get("console") != item_id]
        for e in settings.get("custom_emulators") or []:
            e["consoles"] = [c for c in e.get("consoles") or [] if c != item_id]

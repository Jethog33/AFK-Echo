"""Trophies: a game's achievements from RetroAchievements (with the player's own progress), or, when a game
has no achievements there, one "Completed the game" trophy the player ticks off themselves.

RetroAchievements needs the player's username and their own Web API key (retroachievements.org > Settings).
Progress is saved in Data/trophies.json so tiles can show finished games without going online.
"""
import hashlib
import json
import os
import re
import threading
import time
import urllib.parse
import zipfile

from . import games, net
from .config import write_json

API = "https://retroachievements.org/API/"
SITE = "https://retroachievements.org"
BADGE = "https://media.retroachievements.org/Badge/{}.png"
LIST_AGE = 7 * 86400          # how long a system's list of games with achievements is reused

# AFK Echo system -> RetroAchievements system IDs (from rcheevos' rc_consoles.h)
RA_SYSTEMS = {
    "nes": (7, 81), "snes": (3,), "n64": (2,), "gc": (16,), "wii": (19,), "wiiu": (20,), "gb": (4, 6),
    "gba": (5,), "vb": (28,), "nds": (18, 78), "3ds": (62,), "pokemini": (24,), "gw": (60,), "ps1": (12,),
    "ps2": (21,), "ps3": (82,), "psp": (41,), "sg1000": (33,), "sms": (11,), "genesis": (1,), "segacd": (9, 10),
    "saturn": (39,), "dreamcast": (40,), "gg": (15,), "pico": (68,), "xbox": (22,), "a2600": (25,),
    "a5200": (50,), "a7800": (51,), "jaguar": (17, 77), "lynx": (13,), "pce": (8, 76), "pcfx": (49,),
    "neogeo": (56, 27), "ngp": (14,), "wswan": (53,), "odyssey": (23,), "channelf": (57,), "intv": (45,),
    "coleco": (44,), "vectrex": (46,), "3do": (43,), "cdi": (42,), "handhelds": (63, 69), "ngage": (61,),
    "arcade": (27,), "c64": (30, 34, 35), "msx": (29,), "zx": (59, 37), "japanpc": (52, 47, 48, 58),
    "dos": (26,),
}
_HASHABLE_MB = 64             # only fingerprint files up to this size (bigger discs are matched by title)


class TrophyError(Exception):
    pass


def game_key(g):
    return f"{g.console}:{games.norm_title(g.title)}"


def _ra_norm(title):
    # RetroAchievements writes "Legend of Zelda, The: A Link to the Past"; No-Intro uses " - ".
    return games.norm_title(title.replace(": ", " - "))


class Trophies:
    def __init__(self, cfg):
        self.cfg = cfg
        self.file = os.path.join(cfg.data_dir, "trophies.json")
        self.lock = threading.Lock()
        try:
            with open(self.file, encoding="utf-8") as f:
                self.data = json.load(f)
        except (OSError, ValueError):
            self.data = {}
        self.data.setdefault("progress", {})     # game key -> {earned, total, ra, checked}
        self.data.setdefault("completed", [])    # game keys ticked off by hand
        self.data.setdefault("ids", {})          # game key -> [RetroAchievements game ID (0 = none), when]
        self._lists = {}

    # ---------------------------------------------------------------- account
    def account(self):
        s = self.cfg.settings.data
        return (s.get("ra_user") or "").strip(), (s.get("ra_key") or "").strip()

    def signed_in(self):
        return all(self.account())

    def _get(self, endpoint, max_age=0, **params):
        user, key = self.account()
        params = dict(params, y=key)
        url = API + endpoint + "?" + urllib.parse.urlencode(params)
        try:
            return net.get_json(url, max_age=max_age, timeout=30)
        except net.NetError as e:
            msg = str(e).replace(key, "…") if key else str(e)
            if "HTTP 401" in msg or "HTTP 403" in msg:
                raise TrophyError("RetroAchievements didn't accept the username or Web API key. "
                                  "Check them in Settings › Trophies.") from None
            raise TrophyError(msg.split(" for ")[0] if "HTTP" in msg else
                              "Couldn't reach RetroAchievements. Check your internet connection.") from None
        except ValueError:
            raise TrophyError("RetroAchievements sent an answer AFK Echo couldn't read.") from None

    def check_account(self):
        """Returns the account's display name and points, or raises TrophyError."""
        user, _key = self.account()
        if not user or not _key:
            raise TrophyError("Enter your RetroAchievements username and Web API key first.")
        d = self._get("API_GetUserProfile.php", u=user)
        if not isinstance(d, dict) or not d.get("User"):
            raise TrophyError("RetroAchievements didn't find that user.")
        return d["User"], d.get("TotalPoints", 0)

    # ---------------------------------------------------------------- matching a game
    def _system_list(self, ra_system):
        if ra_system not in self._lists:
            data = self._get("API_GetGameList.php", max_age=LIST_AGE, i=ra_system, f=1, h=1)
            titles, hashes = {}, {}
            for e in data if isinstance(data, list) else []:
                t = e.get("Title") or ""
                if "~" in t or not e.get("NumAchievements"):      # ~Hack~, ~Homebrew~ etc. and empty sets
                    continue
                titles.setdefault(_ra_norm(t), e["ID"])
                for h in e.get("Hashes") or []:
                    hashes[h.lower()] = e["ID"]
            self._lists[ra_system] = (titles, hashes)
        return self._lists[ra_system]

    @staticmethod
    def _fingerprints(path):
        """MD5s RetroAchievements may know this file by (whole file, and NES without its 16-byte header)."""
        out = []
        try:
            if zipfile.is_zipfile(path):
                with zipfile.ZipFile(path) as z:
                    files = [i for i in z.infolist() if not i.is_dir()]
                    if len(files) != 1 or files[0].file_size > _HASHABLE_MB << 20:
                        return out
                    data = z.read(files[0])
            elif os.path.getsize(path) <= _HASHABLE_MB << 20:
                with open(path, "rb") as f:
                    data = f.read()
            else:
                return out
        except (OSError, zipfile.BadZipFile, RuntimeError):
            return out
        out.append(hashlib.md5(data).hexdigest())
        if data[:4] == b"NES\x1a":
            out.append(hashlib.md5(data[16:]).hexdigest())
        return out

    def find_id(self, g):
        key = game_key(g)
        known = self.data["ids"].get(key)
        if known and (known[0] or time.time() - known[1] < LIST_AGE):   # "none" is checked again weekly
            return known[0]
        systems = RA_SYSTEMS.get(g.console, ())
        found = 0
        prints = self._fingerprints(g.path) if g.path and os.path.isfile(g.path) else []
        for s in systems:
            titles, hashes = self._system_list(s)
            found = next((hashes[p] for p in prints if p in hashes), 0)
            if found:
                break
        if not found:
            want = games.norm_title(g.title)
            for s in systems:
                found = self._system_list(s)[0].get(want, 0)
                if found:
                    break
        with self.lock:
            self.data["ids"][key] = [found, int(time.time())]
        self.save()
        return found

    # ---------------------------------------------------------------- progress
    def fetch(self, g):
        """Look the game up online. Returns {"ra": id, "title", "achievements": [...], "earned", "total"};
        ra is 0 when RetroAchievements has no achievements for it. Saves the progress."""
        if not self.signed_in():
            raise TrophyError("Sign in to RetroAchievements in Settings › Trophies to see this game's trophies.")
        if g.console not in RA_SYSTEMS:
            return self._record(g, dict(ra=0, achievements=[], earned=0, total=0))
        gid = self.find_id(g)
        if not gid:
            return self._record(g, dict(ra=0, achievements=[], earned=0, total=0))
        user, _key = self.account()
        d = self._get("API_GetGameInfoAndUserProgress.php", g=gid, u=user)
        if not isinstance(d, dict):
            raise TrophyError("RetroAchievements sent an answer AFK Echo couldn't read.")
        items = []
        for a in sorted((d.get("Achievements") or {}).values(), key=lambda a: (a.get("DisplayOrder") or 0, a["ID"])):
            when = a.get("DateEarnedHardcore") or a.get("DateEarned")
            items.append(dict(title=a.get("Title", ""), desc=a.get("Description", ""), points=a.get("Points", 0),
                              earned=(when or "")[:10], badge=a.get("BadgeName", "")))
        earned = sum(1 for a in items if a["earned"])
        released = re.match(r"(\d{4})", d.get("Released") or "")
        return self._record(g, dict(ra=gid, title=d.get("Title", ""), achievements=items, earned=earned,
                                    total=len(items), year=released.group(1) if released else ""))

    def _record(self, g, info):
        with self.lock:
            self.data["progress"][game_key(g)] = dict(ra=info["ra"], earned=info["earned"], total=info["total"],
                                                      checked=int(time.time()))
        self.save()
        return info

    def progress(self, g):
        """(earned, total) for this game as last seen, counting the hand-made trophy when it has no real ones."""
        key = game_key(g)
        p = self.data["progress"].get(key)
        if p and p.get("total"):
            return p["earned"], p["total"]
        return (1 if key in self.data["completed"] else 0), 1

    def has_real(self, g):
        p = self.data["progress"].get(game_key(g))
        return bool(p and p.get("total"))

    def is_complete(self, g):
        earned, total = self.progress(g)
        return total > 0 and earned >= total

    def set_completed(self, g, done):
        key = game_key(g)
        with self.lock:
            lst = [k for k in self.data["completed"] if k != key]
            if done:
                lst.append(key)
            self.data["completed"] = lst
        self.save()

    def forget_ids(self):
        """After the account changes: look every game up again."""
        with self.lock:
            self.data["ids"] = {}
            self.data["progress"] = {}
        self._lists = {}
        self.save()

    def save(self):
        with self.lock:
            write_json(self.file, self.data)

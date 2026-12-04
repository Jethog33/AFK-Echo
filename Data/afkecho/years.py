"""Release years for games the game lists have no year for.

Looks the game up on Wikipedia, checks on Wikidata that the page really is a video game, and takes its
earliest publication date. Falls back to the first sentence of the article ("X is a 1997 racing game").
Answers (and misses) are saved in the cache folder, so each game is looked up at most once a month.
"""
import json
import os
import re
import threading
import time
import urllib.parse

from . import games, net
from .config import write_json

WIKI = "https://en.wikipedia.org/w/api.php?"
WIKIDATA = "https://www.wikidata.org/w/api.php?"
RETRY_MISS = 30 * 86400
# Wikidata "instance of" values that mean a game: video game, video game compilation, expansion pack,
# remake, episodic video game, browser game, video game remaster
GAME_KINDS = {"Q7889", "Q16070115", "Q209163", "Q61476", "Q21125433", "Q848991", "Q65963104", "Q1066707"}
_SENTENCE = re.compile(r"\b(?:is|was) (?:a|an) (?:[\w'-]+ ){0,2}?((?:19[6-9]|20[0-4])\d)\b")
_RELEASED = re.compile(r"\breleased (?:[\w,]+ ){0,5}?(?:in |on )?(?:\w+ )?(?:\d{1,2}, )?((?:19[6-9]|20[0-4])\d)\b")
_SUFFIX = re.compile(r"\s*\((?:[^)]*video game|[^)]*\bgame)\)$", re.I)


def _tokens(t):
    return set(re.findall(r"[a-z0-9]+", games.base_title(t).lower().replace("&", "and")))


def same_game(page_title, title):
    """Is this Wikipedia page about the game called title? Allows small differences (subtitles, "The")."""
    a, b = games.norm_title(_SUFFIX.sub("", page_title)), games.norm_title(title)
    if not a or not b:
        return False
    if a == b:
        return True
    ta, tb = _tokens(_SUFFIX.sub("", page_title)) - {"the", "a", "an"}, _tokens(title) - {"the", "a", "an"}
    if not ta or not tb:
        return False
    if {t for t in ta if t.isdigit()} != {t for t in tb if t.isdigit()}:
        return False           # "Star Fox" is not "Star Fox 64"; "Burnout 2" is not "Burnout 3"
    shared = len(ta & tb)
    # every word of the shorter name appears in the longer one, and they share most of their words
    return shared == min(len(ta), len(tb)) and shared / max(len(ta), len(tb)) >= 0.6


def year_from_text(text):
    first = (text or "").split("\n")[0]
    m = _SENTENCE.search(first) or _RELEASED.search(first)
    return m.group(1) if m else None


class YearFinder:
    def __init__(self, cache_dir):
        self.file = os.path.join(cache_dir, "years.json")
        self.lock = threading.Lock()
        try:
            with open(self.file, encoding="utf-8") as f:
                self.data = json.load(f)
        except (OSError, ValueError):
            self.data = {}

    @staticmethod
    def key(g):
        return f"{g.console}:{games.norm_title(g.title)}"

    def known(self, g):
        """The saved year (a string), "" if it was looked up recently and not found, None if never tried."""
        hit = self.data.get(self.key(g))
        if not hit:
            return None
        if hit[0]:
            return str(hit[0])
        return "" if time.time() - hit[1] < RETRY_MISS else None

    def remember(self, g, year):
        with self.lock:
            self.data[self.key(g)] = [str(year or ""), int(time.time())]
            write_json(self.file, self.data)

    def lookup(self, g, system_name):
        """Find the year online (call from a worker thread). Returns it as a string, or ""."""
        k = self.known(g)
        if k is not None:
            return k
        year = ""
        try:
            year = self._wikipedia(g.title, system_name)
        except (net.NetError, ValueError, KeyError, TypeError):
            return ""          # offline or a bad answer: don't remember the miss, try again next time
        self.remember(g, year)
        return year

    def _wikipedia(self, title, system_name):
        name = games.base_title(title)
        for q in (f"{name} {system_name} video game", f"{name} video game"):
            params = dict(action="query", format="json", formatversion=2, generator="search", gsrsearch=q,
                          gsrlimit=5, prop="extracts|pageprops", exintro=1, explaintext=1, exsentences=2,
                          ppprop="wikibase_item", redirects=1)
            d = json.loads(net.get_text(WIKI + urllib.parse.urlencode(params), timeout=20))
            pages = sorted((d.get("query") or {}).get("pages") or [], key=lambda p: p.get("index", 99))
            for p in pages:
                if not same_game(p.get("title", ""), name):
                    continue
                qid = (p.get("pageprops") or {}).get("wikibase_item")
                ok, year = self._wikidata(qid) if qid else (None, None)
                text = p.get("extract") or ""
                if ok is False and "game" not in text.split(". ")[0]:
                    continue           # not a game (a film, a book, a character...)
                year = year or year_from_text(text)
                if year:
                    return year
        return ""

    @staticmethod
    def _wikidata(qid):
        """(is it a game?, earliest publication year). (None, None) when Wikidata can't tell."""
        params = dict(action="wbgetentities", format="json", ids=qid, props="claims")
        d = json.loads(net.get_text(WIKIDATA + urllib.parse.urlencode(params), timeout=20))
        claims = ((d.get("entities") or {}).get(qid) or {}).get("claims") or {}

        def values(prop):
            for c in claims.get(prop, []):
                v = ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value")
                if v is not None:
                    yield v
        kinds = {v.get("id") for v in values("P31") if isinstance(v, dict)}
        if kinds and not kinds & GAME_KINDS:
            return False, None
        years = sorted(m.group(1) for v in values("P577") if isinstance(v, dict)
                       for m in [re.match(r"[+]?(\d{4})-", v.get("time", ""))] if m and m.group(1) > "1950")
        return (True if kinds else None), (years[0] if years else None)

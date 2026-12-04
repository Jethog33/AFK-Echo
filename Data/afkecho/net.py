"""HTTP helpers: JSON fetching with a small disk cache, and file downloads."""
import hashlib
import http.client
import json
import os
import re
import ssl
import threading as _threading
import time
import urllib.error
import urllib.parse
import urllib.request

from .config import APP_VERSION, write_json

USER_AGENT = f"AFKEcho/{APP_VERSION} (+desktop emulator launcher)"
_github_token = ""


class NetError(Exception):
    pass


_contact = ""


def set_contact(contact):
    """Contact (web address or email) sent to Wikipedia with each request, as its rules ask."""
    global _contact
    _contact = (contact or "").strip()[:200]


def _honest_ua():
    return f"AFKEcho/{APP_VERSION} ({_contact}; desktop emulator launcher)" if _contact else USER_AGENT


def set_github_token(token):
    global _github_token
    _github_token = (token or "").strip()


# Some official sites (e.g. dolphin-emu.org) refuse requests that don't look like a web browser.
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/130.0 Safari/537.36")


# Wikipedia turns away requests that pretend to be a browser; it wants the program to say who it is.
_HONEST_UA_HOSTS = ("api.github.com", "wikipedia.org", "wikimedia.org", "wikidata.org", "retroachievements.org",
                    "www.steamgriddb.com", "git.ryujinx.app", "ryujinx.app")


def _request(url, accept=None):
    host = urllib.parse.urlsplit(url).hostname or ""
    if any(host == h or host.endswith("." + h) for h in _HONEST_UA_HOSTS):
        headers = {"User-Agent": _honest_ua(), "Accept": "application/json, */*;q=0.5"}
    else:
        headers = {"User-Agent": BROWSER_UA, "Accept-Language": "en-US,en;q=0.9",
                   "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}
    if accept:
        headers["Accept"] = accept
    if _github_token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {_github_token}"
    return urllib.request.Request(url, headers=headers)


# Wikipedia and Wikidata answer "429 Too Many Requests" when asked too often. Their requests go one at a
# time with a short pause between them, and after a 429 none are sent until the wait they ask for is over.
_POLITE_HOSTS = ("wikipedia.org", "wikidata.org", "wikimedia.org")
_POLITE_GAP = 0.35
# Pictures on upload.wikimedia.org are limited much harder than the API, and on their own counter,
# so they get their own queue with a longer pause, and a 429 there doesn't stop the lookups.
_IMAGE_HOST = "upload.wikimedia.org"
_IMAGE_GAP = 1.2
_polite = {"lock": _threading.Lock(), "next": 0.0, "pause_until": 0.0, "strikes": 0}
_polite_img = {"lock": _threading.Lock(), "next": 0.0, "pause_until": 0.0, "strikes": 0}


class Busy(NetError):
    """The site asked AFK Echo to slow down; try again later (nothing is wrong with the address)."""


def _is_polite(url):
    host = urllib.parse.urlsplit(url).hostname or ""
    return any(host == h or host.endswith("." + h) for h in _POLITE_HOSTS)


def _gate(url):
    host = urllib.parse.urlsplit(url).hostname or ""
    return (_polite_img, _IMAGE_GAP) if host == _IMAGE_HOST else (_polite, _POLITE_GAP)


def pause_left(url=None):
    """Seconds until Wikipedia (or its picture server, for a picture address) may be asked again."""
    state = _gate(url)[0] if url else _polite
    return max(0.0, state["pause_until"] - time.time())


def clean_wiki_image(url):
    """Drop the tracking tags Wikipedia adds to picture addresses (utm_source=...)."""
    u = urllib.parse.urlsplit(url)
    if not u.query or "utm_" not in u.query:
        return url
    q = [(k, v) for k, v in urllib.parse.parse_qsl(u.query, keep_blank_values=True) if not k.startswith("utm_")]
    return urllib.parse.urlunsplit(u._replace(query=urllib.parse.urlencode(q)))


class _PoliteTurn:
    def __init__(self, url):
        self.on = _is_polite(url)
        if self.on:
            self.state, self.gap = _gate(url)

    def __enter__(self):
        if not self.on:
            return self
        if time.time() < self.state["pause_until"]:
            raise Busy("Wikipedia asked AFK Echo to wait a little")
        self.state["lock"].acquire()
        if time.time() < self.state["pause_until"]:      # a request just before this one was refused
            self.state["lock"].release()
            raise Busy("Wikipedia asked AFK Echo to wait a little")
        wait = self.state["next"] - time.time()
        if wait > 0:
            time.sleep(wait)
        return self

    def __exit__(self, *exc):
        if self.on:
            if exc[0] is None:
                self.state["strikes"] = 0       # answered: the wait after the next "slow down" starts short again
            self.state["next"] = time.time() + self.gap
            self.state["lock"].release()
        return False


def _slow_down(retry_after, url=None):
    try:
        wait = float(retry_after)
    except (TypeError, ValueError):
        wait = 30.0
    state = _gate(url)[0] if url else _polite
    # Each "slow down" in a row doubles the wait (10 s, 20 s, 40 s ... up to 5 minutes), so a site that
    # keeps refusing gets real quiet time instead of a new request every few seconds.
    state["strikes"] = state.get("strikes", 0) + 1
    wait = max(wait, 10.0 * 2 ** (state["strikes"] - 1))
    state["pause_until"] = time.time() + min(max(wait, 10.0), 300.0)


def get_text(url, timeout=30, headers=None):
    try:
        with _PoliteTurn(url):
            req = _request(url)
            for k, v in (headers or {}).items():
                req.add_header(k, v)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code in (429, 503) and _is_polite(url):
            _slow_down(e.headers.get("Retry-After") if e.headers else None, url)
            raise Busy(f"HTTP {e.code} (asked to slow down) for {url}") from e
        if e.code == 403 and "api.github.com" in url:
            raise NetError("GitHub rate limit reached. Wait an hour, or add a GitHub "
                           "token in Settings.") from e
        raise NetError(f"HTTP {e.code} for {url}") from e
    except (urllib.error.URLError, OSError) as e:
        raise NetError(f"Could not reach {url}: {e}") from e


class Cache:
    def __init__(self, folder):
        self.folder = folder
        os.makedirs(folder, exist_ok=True)

    def _path(self, key):
        return os.path.join(self.folder, hashlib.sha1(key.encode()).hexdigest() + ".json")

    def get(self, key, max_age):
        p = self._path(key)
        try:
            if time.time() - os.path.getmtime(p) <= max_age:
                with open(p, "r", encoding="utf-8") as f:
                    return json.load(f)
        except (OSError, ValueError):
            pass
        return None

    def put(self, key, value):
        write_json(self._path(key), value)


_cache = None


def init_cache(folder):
    global _cache
    _cache = Cache(folder)


def get_json(url, max_age=0, timeout=30, headers=None):
    """Fetch JSON. If max_age > 0, reuse a cached copy younger than max_age seconds."""
    if _cache and max_age > 0:
        hit = _cache.get(url, max_age)
        if hit is not None:
            return hit
    data = json.loads(get_text(url, timeout=timeout, headers=headers))
    if _cache:
        _cache.put(url, data)
    return data


def get_cached_page(url, max_age=1800):
    if _cache:
        hit = _cache.get("page:" + url, max_age)
        if hit is not None:
            return hit
    text = get_text(url)
    if _cache:
        _cache.put("page:" + url, text)
    return text


def content_length(url):
    """Size of the file at url in bytes (from a HEAD request, cached with last_modified), or 0."""
    try:
        last_modified(url)
    except NetError:
        return 0
    if _cache:
        hit = _cache.get("len:" + url, 1200)
        if hit is not None:
            return hit
    return 0


def last_modified(url):
    """Return the Last-Modified header of url (cached for 20 minutes), or ''."""
    key = "lm:" + url
    if _cache:
        hit = _cache.get(key, 1200)
        if hit is not None:
            return hit
    req = _request(url)
    req.method = "HEAD"
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            val = r.headers.get("Last-Modified") or ""
            if _cache:
                try:
                    _cache.put("len:" + url, int(r.headers.get("Content-Length") or 0))
                except ValueError:
                    pass
    except urllib.error.HTTPError as e:
        raise NetError(f"HTTP {e.code} for {url}") from e
    except (urllib.error.URLError, OSError) as e:
        raise NetError(f"Could not reach {url}: {e}") from e
    if val:
        from email.utils import parsedate_to_datetime
        try:
            val = parsedate_to_datetime(val).strftime("%Y-%m-%d %H:%M")
        except (TypeError, ValueError):
            pass
    if _cache:
        _cache.put(key, val)
    return val


DOWNLOAD_TIMEOUT = 60


def download(url, dest, progress=None, cancel=None):
    """Download url to dest. progress(done_bytes, total_bytes_or_0)."""
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    req = _request(url)
    try:
        with urllib.request.urlopen(req, timeout=DOWNLOAD_TIMEOUT) as r, open(tmp, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            done = 0
            while True:
                if cancel and cancel():
                    raise NetError("Download cancelled")
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
        os.replace(tmp, dest)
    except urllib.error.HTTPError as e:
        raise NetError(f"HTTP {e.code} downloading {url}") from e
    except (urllib.error.URLError, OSError) as e:
        raise NetError(f"Download failed: {e}") from e
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
    return dest


# ---------------------------------------------------------------------------
# Fast small-file fetching for pictures: each worker thread keeps its connection to a
# server open and reuses it, instead of a fresh connection (and TLS handshake) per picture.
# ---------------------------------------------------------------------------
_tls = _threading.local()


class NotFound(NetError):
    pass


def _uses_proxy(scheme):
    try:
        return bool(urllib.request.getproxies().get(scheme))
    except Exception:
        return True


def fetch_bytes(url, timeout=20):
    """GET a small file and return its bytes. Raises NotFound for a 404, NetError otherwise."""
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ("http", "https") or _uses_proxy(u.scheme) or _is_polite(url):
        return _fetch_plain(url, timeout)
    conns = getattr(_tls, "conns", None)
    if conns is None:
        conns = _tls.conns = {}
    key = (u.scheme, u.netloc)
    target = u.path + ("?" + u.query if u.query else "")
    for attempt in (0, 1):
        conn = conns.get(key)
        if conn is None:
            if u.scheme == "https":
                conn = http.client.HTTPSConnection(u.netloc, timeout=timeout, context=ssl.create_default_context())
            else:
                conn = http.client.HTTPConnection(u.netloc, timeout=timeout)
            conns[key] = conn
        try:
            conn.request("GET", target, headers={"User-Agent": USER_AGENT, "Connection": "keep-alive"})
            r = conn.getresponse()
            data = r.read()
            if r.status == 200:
                return data
            if r.status == 404:
                raise NotFound(f"HTTP 404 {url}")
            if r.status in (301, 302, 307, 308) and r.getheader("Location"):
                return _fetch_plain(urllib.parse.urljoin(url, r.getheader("Location")), timeout)
            raise NetError(f"HTTP {r.status} {url}")
        except NetError:
            raise
        except (http.client.HTTPException, OSError):
            # The server closed the kept connection (or it broke): reconnect once, then use the plain path.
            try:
                conn.close()
            except Exception:
                pass
            conns.pop(key, None)
            if attempt:
                return _fetch_plain(url, timeout)
    return _fetch_plain(url, timeout)


def _why(err):
    """The first words of a refusal page, which usually say why (kept short, for the problems log)."""
    try:
        text = err.read(4000).decode("utf-8", "replace")
    except Exception:
        return ""
    text = re.sub(r"(?is)<(style|script|head)\b.*?</\1>", " ", text)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()[:300]


def _fetch_plain(url, timeout=20):
    try:
        with _PoliteTurn(url):
            with urllib.request.urlopen(_request(url), timeout=timeout) as r:
                return r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise NotFound(f"HTTP 404 {url}") from e
        if e.code in (429, 503) and _is_polite(url):
            _slow_down(e.headers.get("Retry-After") if e.headers else None, url)
            raise Busy(f"HTTP {e.code} (asked to slow down) {url} {_why(e)}") from e
        raise NetError(f"HTTP {e.code} {url} {_why(e)}") from e
    except (urllib.error.URLError, OSError) as e:
        raise NetError(f"Download failed: {e}") from e

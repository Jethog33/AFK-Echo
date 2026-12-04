"""AFK Echo's own updates: at start, look for a newer release on GitHub. Nothing is installed without the
user saying so. Updating replaces only the program files; Games, Emulators and the settings in Data stay.
The files it replaces are kept in Data/_previous version (safe to delete)."""
import os
import re
import shutil
import time

from . import net
from .config import APP_DIR, APP_VERSION, safe_replace

# The repo's current name first; GitHub keeps the older address working after a rename.
REPOS = ("Jethog33/AFK-Echo", "Jethog33/EmuHub")
PAGE = "https://github.com/{repo}/releases/latest"
# Program files and folders, relative to the AFK Echo folder. Everything else is the user's.
PROGRAM = ("Data/afkecho", "Data/AFKEcho.pyw", "Data/assets", "Data/requirements.txt", "docs",
           "Start AFK Echo (Windows).bat", "Start AFK Echo (Mac and Linux).sh", "HOW TO START.txt",
           "README.md", "LICENSE")
BACKUP = os.path.join("Data", "_previous version (safe to delete)")


class Update:
    def __init__(self, version, url, size, notes, page):
        self.version, self.url, self.size, self.notes, self.page = version, url, size, notes, page


def _ver(text):
    """'v1.2.10' -> (1, 2, 10); anything without numbers -> ()."""
    return tuple(int(n) for n in re.findall(r"\d+", (text or "").split("-")[0])[:4])


def newer(tag, current=APP_VERSION):
    a, b = _ver(tag), _ver(current)
    return bool(a) and a > b


def check():
    """The newest release if it's newer than this copy, else None. Raises net.NetError if GitHub
    can't be reached."""
    last = None
    for repo in REPOS:
        try:
            rel = net.get_json(f"https://api.github.com/repos/{repo}/releases/latest", max_age=3600)
        except net.NetError as e:
            last = e
            continue
        tag = rel.get("tag_name") or ""
        if not newer(tag):
            return None
        zips = [a for a in rel.get("assets") or [] if a.get("name", "").lower().endswith(".zip")]
        if not zips:
            return None
        a = zips[0]
        return Update(tag.lstrip("vV"), a["browser_download_url"], a.get("size") or 0,
                      (rel.get("body") or "").strip(), rel.get("html_url") or PAGE.format(repo=repo))
    if last:
        raise last
    return None


def _program_root(folder):
    """The AFK Echo folder inside an unpacked release (the one with Data/AFKEcho.pyw)."""
    for root, dirs, files in os.walk(folder):
        if os.path.exists(os.path.join(root, "Data", "AFKEcho.pyw")):
            return root
        if root.count(os.sep) - folder.count(os.sep) > 3:
            dirs[:] = []
    return None


def install(update, home, temp_dir, progress=None, cancel=None):
    """Download the release and put its program files in place of these. Returns the new version."""
    from . import installer
    os.makedirs(temp_dir, exist_ok=True)
    zpath = os.path.join(temp_dir, f"AFK-Echo-{update.version}.zip")
    net.download(update.url, zpath, progress=progress, cancel=cancel)
    out = os.path.join(temp_dir, f"AFK-Echo-{update.version}")
    shutil.rmtree(out, ignore_errors=True)
    installer.extract(zpath, out)
    new = _program_root(out)
    if not new:
        raise net.NetError("The download doesn't look like AFK Echo (no Data/AFKEcho.pyw in it).")
    backup = os.path.join(home, BACKUP)
    shutil.rmtree(backup, ignore_errors=True)
    done = []                                         # (installed path, kept old path or None)
    try:
        for rel in PROGRAM:
            src = os.path.join(new, *rel.split("/"))
            if not os.path.exists(src):
                continue
            dst = os.path.join(home, *rel.split("/"))
            keep = None
            if os.path.exists(dst):                   # keep the old one until the new one is in place
                keep = os.path.join(backup, *rel.split("/"))
                os.makedirs(os.path.dirname(keep), exist_ok=True)
                safe_replace(dst, keep)
            done.append((dst, keep))
            if os.path.isdir(src):
                shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
            else:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
    except Exception:
        for dst, keep in reversed(done):              # put this version back exactly as it was
            try:
                if os.path.isdir(dst):
                    shutil.rmtree(dst)
                elif os.path.exists(dst):
                    os.remove(dst)
                if keep:
                    safe_replace(keep, dst)
            except OSError:
                pass
        raise
    for p in (zpath, out):
        try:
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        except OSError:
            pass
    with open(os.path.join(home, "Data", ".updated"), "w", encoding="utf-8") as f:
        f.write(f"{APP_VERSION} -> {update.version} {time.strftime('%Y-%m-%d %H:%M')}")
    return update.version


def program_file():
    return os.path.join(APP_DIR, "AFKEcho.pyw")

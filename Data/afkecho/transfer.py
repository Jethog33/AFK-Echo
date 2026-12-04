"""Settings › Folders › Transfer to another copy: copy this copy's emulators, games, settings and saved
pictures into another AFK Echo folder, for example a newer version that was just unpacked.

It only ever copies: nothing in this copy is moved or removed. A file the other copy already has is
skipped when it's the same, and also when the other copy's file is newer, unless the user chose to
replace newer files. Paths saved in the settings files (where each emulator is installed, extra game
folders) are rewritten to point into the other copy."""
import json
import os
import shutil

from .config import write_json

# Program files of every name AFK Echo has had: one of these in <folder>/Data means it's a copy of it.
_PROGRAMS = ("AFKEcho.pyw", "Stickbay.pyw", "EmuHub.pyw")
# Data files merged entry by entry (never overwritten wholesale).
_STORES = ("installed.json", "games.json")
# Data/cache sub-folders worth taking along: saved pictures, game lists, years. Logs and temp files stay.
_CACHE_SKIP = {"temp"}
_SKIP_FILES = (".log",)


class TransferError(Exception):
    pass


def is_copy(folder):
    """True if folder is an AFK Echo folder (the one with the start files and Data)."""
    data = os.path.join(folder, "Data")
    return os.path.isdir(data) and any(os.path.exists(os.path.join(data, p)) for p in _PROGRAMS)


def _read(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _folders(home):
    """(emulators folder, games folder) of the copy in home, honouring its own custom folder settings."""
    s = _read(os.path.join(home, "Data", "settings.json"), {})
    emu = (s.get("emulators_folder") or "").strip() or os.path.join(home, "Emulators")
    games = (s.get("games_folder") or "").strip() or os.path.join(home, "Games")
    return os.path.normpath(emu), os.path.normpath(games)


def _same(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def _inside(path, folder):
    p, f = os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(folder))
    return p == f or p.startswith(f.rstrip(os.sep) + os.sep)


class Plan:
    """What a transfer from src_home to dst_home would do. Built by plan(); run with run()."""

    def __init__(self, src, dst, replace_newer=False):
        self.src, self.dst, self.replace_newer = src, dst, replace_newer
        self.copy = []          # (source file, target file, size)
        self.newer = []         # target file is newer than ours: kept unless replace_newer
        self.same = 0           # already there and identical
        self.renames = []       # (old prefix, new prefix) for paths saved in the data files
        self.shared = []        # folders both copies already use (custom folders): nothing to copy

    @property
    def bytes(self):
        return sum(n for _, _, n in self.copy)

    def free_space(self):
        try:
            return shutil.disk_usage(self.dst).free
        except OSError:
            return None

    def summary(self):
        return dict(files=len(self.copy), bytes=self.bytes, newer=len(self.newer), same=self.same,
                    free=self.free_space(), shared=list(self.shared))


def plan(src_home, dst_home, replace_newer=False):
    if not os.path.isdir(dst_home):
        raise TransferError("That folder doesn't exist.")
    if _same(src_home, dst_home):
        raise TransferError("That's this copy of AFK Echo. Pick the folder of the other copy.")
    if not is_copy(dst_home):
        raise TransferError("That folder isn't a copy of AFK Echo. Pick the folder that has the "
                            "Start AFK Echo files and the Data folder in it.")
    if _inside(dst_home, src_home) or _inside(src_home, dst_home):
        raise TransferError("One copy is inside the other. Pick a folder outside this copy.")
    p = Plan(src_home, dst_home, replace_newer)
    s_emu, s_games = _folders(src_home)
    d_emu, d_games = _folders(dst_home)
    pairs = [(s_emu, d_emu), (s_games, d_games),
             (os.path.join(src_home, "Data", "cache"), os.path.join(dst_home, "Data", "cache"))]
    for i, (a, b) in enumerate(pairs[:2]):
        if _same(a, b) or not _inside(a, src_home):
            # A folder of its own outside this copy (Settings › Folders): the other copy uses it too.
            p.shared.append(a)
            pairs[i] = (a, a)
        else:
            p.renames.append((a, b))
    p.renames.append((src_home, dst_home))
    for a, b in pairs:
        if _same(a, b) or not os.path.isdir(a):
            continue
        for root, dirs, files in os.walk(a):
            if root == a and a.endswith("cache"):
                dirs[:] = [d for d in dirs if d not in _CACHE_SKIP]
            # never copy one copy's folder into itself (a games folder that holds the other copy, say)
            dirs[:] = [d for d in dirs if not _inside(os.path.join(root, d), dst_home)]
            for f in files:
                if f.lower().endswith(_SKIP_FILES):
                    continue
                s = os.path.join(root, f)
                t = os.path.join(b, os.path.relpath(s, a))
                try:
                    st = os.stat(s)
                except OSError:
                    continue
                try:
                    tt = os.stat(t)
                except OSError:
                    p.copy.append((s, t, st.st_size))
                    continue
                if tt.st_size == st.st_size and abs(tt.st_mtime - st.st_mtime) < 2:
                    p.same += 1
                elif tt.st_mtime > st.st_mtime + 2 and not replace_newer:
                    p.newer.append(t)
                else:
                    p.copy.append((s, t, st.st_size))
    return p


def _rewrite(value, renames):
    """Paths inside saved data that point into the old copy, pointed into the new one."""
    if isinstance(value, str):
        for old, new in renames:
            if _inside(value, old) and os.path.isabs(value):
                return os.path.join(new, os.path.relpath(value, old))
        return value
    if isinstance(value, list):
        return [_rewrite(v, renames) for v in value]
    if isinstance(value, dict):
        return {k: _rewrite(v, renames) for k, v in value.items()}
    return value


def merge_data(p):
    """Add this copy's installed emulators, downloaded homebrew and settings to the other copy's data.
    Entries the other copy already has (and that still exist there) are kept."""
    sd, dd = os.path.join(p.src, "Data"), os.path.join(p.dst, "Data")
    for name in _STORES:
        ours = _read(os.path.join(sd, name), {})
        theirs = _read(os.path.join(dd, name), {})
        for key, rec in ours.items():
            mine = theirs.get(key)
            still_there = isinstance(mine, dict) and os.path.exists(mine.get("path") or mine.get("exe") or "")
            if not still_there:
                theirs[key] = _rewrite(rec, p.renames)
        if theirs:
            write_json(os.path.join(dd, name), theirs, indent=1)
    ours = _read(os.path.join(sd, "settings.json"), {})
    theirs = _read(os.path.join(dd, "settings.json"), None)
    if theirs is None:                           # a fresh copy: take every setting
        merged = _rewrite(ours, p.renames)
    else:                                        # keep their settings, add our lists and sign-ins
        merged = dict(theirs)
        for k, v in ours.items():
            if k not in merged or merged[k] in ("", None, [], {}):
                merged[k] = _rewrite(v, p.renames)
            elif isinstance(v, list) and isinstance(merged[k], list):
                merged[k] = merged[k] + [x for x in _rewrite(v, p.renames) if x not in merged[k]]
            elif isinstance(v, dict) and isinstance(merged[k], dict):
                add = _rewrite(v, p.renames)
                merged[k] = dict(add, **merged[k])
    s_emu, s_games = _folders(p.src)
    for key, folder in (("emulators_folder", s_emu), ("games_folder", s_games)):
        if folder in p.shared:                   # both copies use this folder from now on
            merged[key] = folder
        elif ours.get(key):                      # a custom folder inside this copy moves along
            merged[key] = _rewrite(ours[key], p.renames)
    write_json(os.path.join(dd, "settings.json"), merged, indent=1)


def run(p, progress=None, cancelled=lambda: False):
    """Copy the planned files, then merge the data files. progress(done_bytes, total_bytes, file)."""
    total, done = p.bytes, 0
    copied, failed = 0, []
    for s, t, n in p.copy:
        if cancelled():
            break
        if progress:
            progress(done, total, os.path.basename(s))
        try:
            os.makedirs(os.path.dirname(t), exist_ok=True)
            part = t + ".afkecho-part"
            shutil.copy2(s, part)
            os.replace(part, t)
            copied += 1
        except OSError as e:
            failed.append(f"{s}: {e}")
            try:
                os.remove(t + ".afkecho-part")
            except OSError:
                pass
        done += n
    if not cancelled():
        merge_data(p)
    if progress:
        progress(done, total, "")
    return dict(copied=copied, failed=failed, cancelled=cancelled())

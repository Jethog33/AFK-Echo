"""Paths, settings and persistent state for AFK Echo."""
import json
import os
import platform
import re
import sys
import threading
import time

APP_NAME = "AFK Echo"
APP_VERSION = "1.0.0"


def current_os():
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "mac"
    return "linux"


def current_arch():
    m = platform.machine().lower()
    if m in ("arm64", "aarch64", "armv8", "armv8l"):
        return "arm64"
    return "x64"


OS = current_os()
ARCH = current_arch()

# The program itself lives in the "Data" folder; Games and Emulators sit next to Data
# at the top of the AFK Echo folder, beside the two start files.
DATA_NAME = "Data"
APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_HOME = os.path.dirname(APP_DIR) if os.path.basename(APP_DIR) == DATA_NAME else APP_DIR


def data_dir_for(home):
    """Settings, cache and logs: <home>/Data. Moves an older "AFK Echo data" folder in, once."""
    data = os.path.join(home, DATA_NAME)
    old = os.path.join(home, "AFK Echo data")
    if os.path.isdir(old) and not os.path.exists(os.path.join(data, "settings.json")):
        os.makedirs(data, exist_ok=True)
        for name in os.listdir(old):
            if not os.path.exists(os.path.join(data, name)):
                try:
                    os.replace(os.path.join(old, name), os.path.join(data, name))
                except OSError:
                    pass
        try:
            os.rmdir(old)
        except OSError:
            pass
    os.makedirs(data, exist_ok=True)
    return data


def safe_replace(src, dst, tries=8):
    """os.replace that waits out a brief lock (OneDrive or antivirus scanning the file)."""
    for i in range(tries):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if i == tries - 1:
                raise
            time.sleep(0.15 * (i + 1))


def write_json(path, data, indent=None):
    """Write JSON through a temporary file so a crash never leaves a half-written file."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=indent)
    safe_replace(tmp, path)


def _norm(text):
    return re.sub(r"[^a-z0-9]+", "", text.lower().replace("&", "and"))


def folder_name(text):
    """Turn a console/emulator name into a friendly Windows-safe folder name."""
    text = text.split(" (")[0] if len(text) > 32 else text
    for ch in '<>:"/\\|?*':
        text = text.replace(ch, "-")
    return " ".join(text.replace("&", "and").split()).strip(" .")


class Store:
    """A small thread-safe JSON file store."""

    def __init__(self, path, default):
        self.path = path
        self.lock = threading.RLock()
        self.data = default
        try:
            with open(path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(default, dict) and isinstance(loaded, dict):
                merged = dict(default)
                merged.update(loaded)
                self.data = merged
            else:
                self.data = loaded
        except (OSError, ValueError):
            pass

    def save(self):
        with self.lock:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            write_json(self.path, self.data, indent=2)


class Config:
    def __init__(self, home=None):
        boot = os.environ.get("AFKECHO_HOME") or os.environ.get("STICKBAY_HOME") or os.environ.get("EMUHUB_HOME") or home or DEFAULT_HOME
        self.home = boot
        self.data_dir = data_dir_for(self.home)
        from .prefs import DEFAULTS
        defaults = dict(DEFAULTS)
        defaults.update({
            "rom_folders": {},          # console_id -> [extra folders]
            "custom_homebrew": [],      # user-added GitHub homebrew entries
            "preferred_emulator": {},   # console_id -> emulator_id
        })
        self.settings = Store(os.path.join(self.data_dir, "settings.json"), defaults)
        # installed emulators: id -> {version, version_key, path, exe, installed_at}
        self.installed = Store(os.path.join(self.data_dir, "installed.json"), {})
        # downloaded homebrew games: key -> {...}
        self.games = Store(os.path.join(self.data_dir, "games.json"), {})

    def _custom_dir(self, key):
        p = (self.settings.data.get(key) or "").strip() if hasattr(self, "settings") else ""
        return os.path.normpath(p) if p else None

    @property
    def emulators_dir(self):
        return self._custom_dir("emulators_folder") or os.path.join(self.home, "Emulators")

    @property
    def roms_dir(self):
        # Games live inside the Emulators folder, so there is one place for everything.
        return os.path.join(self.emulators_dir, "ROMs")

    @property
    def bios_dir(self):
        # "Games": one folder per console for its games, with a BIOS subfolder for firmware.
        return self._custom_dir("games_folder") or os.path.join(self.home, "Games")

    @property
    def cache_dir(self):
        return os.path.join(self.data_dir, "cache")

    @property
    def temp_dir(self):
        d = os.path.join(self.data_dir, "temp")
        os.makedirs(d, exist_ok=True)
        return d

    # ---- Games folder: Games/<console>/ holds your games, Games/<console>/BIOS/ its BIOS files.
    def _console_folders_in_games(self, console_id):
        """Existing subfolders of Games that belong to this console (matched by name or alias)."""
        from .catalog import console_folder_keys
        keys = console_folder_keys(console_id)
        found = []
        try:
            for n in sorted(os.listdir(self.bios_dir)):
                p = os.path.join(self.bios_dir, n)
                if os.path.isdir(p) and _norm(n) in keys:
                    found.append(p)
        except OSError:
            pass
        return found

    def console_rom_dir(self, console_id, create=False):
        """Where this console's games go: Games/<console>. Only created when needed."""
        from .catalog import CONSOLE_BY_ID
        existing = self._console_folders_in_games(console_id)
        d = existing[0] if existing else os.path.join(self.bios_dir, folder_name(CONSOLE_BY_ID[console_id]["name"]))
        if create:
            os.makedirs(d, exist_ok=True)
        return d

    def console_bios_dir(self, console_id, create=False):
        d = os.path.join(self.console_rom_dir(console_id), "BIOS")
        if create:
            os.makedirs(d, exist_ok=True)
        return d

    def create_folders(self):
        """Both top folders start empty; console folders are made only when needed."""
        os.makedirs(self.emulators_dir, exist_ok=True)
        os.makedirs(self.bios_dir, exist_ok=True)

    def rom_folders(self, console_id):
        from .catalog import CONSOLE_BY_ID
        folders = self._console_folders_in_games(console_id) or [self.console_rom_dir(console_id)]
        # Older layout (Emulators/ROMs/<console>) is still scanned if it exists.
        legacy = os.path.join(self.roms_dir, folder_name(CONSOLE_BY_ID[console_id]["name"]))
        if legacy not in folders:
            folders.append(legacy)
        for f in self.settings.data.get("rom_folders", {}).get(console_id, []):
            if f not in folders:
                folders.append(f)
        return folders

    def add_rom_folder(self, console_id, folder):
        rf = self.settings.data.setdefault("rom_folders", {})
        lst = rf.setdefault(console_id, [])
        if folder not in lst:
            lst.append(folder)
            self.settings.save()

    def remove_rom_folder(self, console_id, folder):
        lst = self.settings.data.get("rom_folders", {}).get(console_id, [])
        if folder in lst:
            lst.remove(folder)
            self.settings.save()

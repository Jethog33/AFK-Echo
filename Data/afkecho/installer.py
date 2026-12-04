"""Download, extract, update, locate and launch emulators."""
import fnmatch
import hashlib
import os
import shutil
import stat
import subprocess
import tarfile
import tempfile
import time
import zipfile

from . import catalog, net
from .config import OS, folder_name


class InstallError(Exception):
    pass


class ExeNotFound(InstallError):
    """The emulator's folder exists but its program file couldn't be identified."""

    def __init__(self, msg, folder):
        super().__init__(msg)
        self.folder = folder


# ---------------------------------------------------------------------------
# Archive extraction (with path-traversal protection)
# ---------------------------------------------------------------------------
def _safe_join(root, member):
    dest = os.path.realpath(os.path.join(root, member))
    if not (dest == os.path.realpath(root) or dest.startswith(os.path.realpath(root) + os.sep)):
        raise InstallError(f"Unsafe path in archive: {member}")
    return dest


def _extract_zip(path, out):
    """Unpack a .zip. Python reads the usual zips; ones packed with a method it doesn't have (Deflate64,
    which Windows and many tools use for files over 2 GB, or PPMd/LZMA) go to another unpacker."""
    try:
        _extract_zip_py(path, out)
    except NotImplementedError:
        try:
            import importlib
            importlib.import_module("zipfile_deflate64")     # optional add-on: teaches zipfile Deflate64
            _reset_dir(out)
            _extract_zip_py(path, out)
            return
        except (ImportError, NotImplementedError):
            pass
        _reset_dir(out)
        _extract_zip_other(path, out)


def _reset_dir(out):
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out, exist_ok=True)


def _zip_complete(path, out):
    """True when every file listed in the zip is in out at its full size."""
    try:
        with zipfile.ZipFile(path) as z:
            for info in z.infolist():
                if info.is_dir():
                    continue
                p = os.path.join(out, *info.filename.replace("\\", "/").split("/"))
                if not os.path.isfile(p) or os.path.getsize(p) != info.file_size:
                    return False
        return True
    except (OSError, zipfile.BadZipFile):
        return False


def _dir_size(folder):
    total = 0
    for root, _d, files in os.walk(folder):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def _extract_zip_other(path, out):
    """Unpack a zip Python can't: 7-Zip, then Windows' own zip support, then tar.exe."""
    tool = _find_7z_tool()
    if tool:
        r = subprocess.run([tool, "x", "-y", f"-o{out}", path], capture_output=True, **_no_window())
        if r.returncode == 0 and _zip_complete(path, out):
            return
        _reset_dir(out)
    if OS == "windows":
        env = dict(os.environ, AFKECHO_SRC=os.path.abspath(path), AFKECHO_DST=os.path.abspath(out))
        scripts = [
            # .NET's zip reader (it knows Deflate64)
            "Add-Type -AssemblyName System.IO.Compression.FileSystem; "
            "[System.IO.Compression.ZipFile]::ExtractToDirectory($env:AFKECHO_SRC, $env:AFKECHO_DST)",
            # File Explorer's own "Extract all" (no windows, yes to all)
            "$s = New-Object -ComObject Shell.Application; "
            "$s.Namespace($env:AFKECHO_DST).CopyHere($s.Namespace($env:AFKECHO_SRC).Items(), 1556)",
        ]
        for script in scripts:
            try:
                subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                                "-Command", script], capture_output=True, env=env, **_no_window())
            except OSError:
                break
            last, still = -1, 0
            while True:                  # Explorer can still be writing when PowerShell returns
                if _zip_complete(path, out):
                    return
                if not script.startswith("$s"):
                    break
                size = _dir_size(out)
                still = still + 1 if size == last else 0
                if still >= 30:          # nothing written for a minute: it has stopped
                    break
                last = size
                time.sleep(2)
            _reset_dir(out)
    tar = shutil.which("tar")
    if tar:
        r = subprocess.run([tar, "-xf", path, "-C", out], capture_output=True, **_no_window())
        if r.returncode == 0 and _zip_complete(path, out):
            return
    raise InstallError(f"{os.path.basename(path)} uses a kind of zip compression (Deflate64) that this PC "
                       "couldn't unpack. Install 7-Zip (7-zip.org) and press Play again, or unpack it yourself "
                       "into its console folder in Games.")


def _extract_zip_py(path, out):
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            dest = _safe_join(out, info.filename)
            if info.is_dir():
                os.makedirs(dest, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with z.open(info) as src, open(dest, "wb") as dst:
                shutil.copyfileobj(src, dst)
            mode = (info.external_attr >> 16) & 0o777
            if mode and OS != "windows":
                os.chmod(dest, mode | stat.S_IRUSR | stat.S_IWUSR)


def _extract_tar(path, out):
    with tarfile.open(path) as t:
        for m in t.getmembers():
            _safe_join(out, m.name)
        try:
            t.extractall(out, filter="data")
        except TypeError:  # Python < 3.12
            t.extractall(out)


def _find_7z_tool():
    names = ["7z", "7za", "7zz", "7zr"]
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    if OS == "windows":
        for base in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                     os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
            p = os.path.join(base, "7-Zip", "7z.exe")
            if os.path.exists(p):
                return p
    return None


def _extract_7z(path, out):
    """Unpack a .7z (py7zr, 7-Zip or Windows' tar.exe) or a .rar (7-Zip or tar.exe)."""
    is_rar = path.lower().endswith(".rar")
    try:
        if is_rar:
            raise ImportError
        import py7zr  # optional dependency
        with py7zr.SevenZipFile(path, "r") as z:
            for name in z.getnames():
                _safe_join(out, name)
            z.extractall(out)
        return
    except ImportError:
        pass
    except Exception:  # unsupported 7z filter etc. -> try external tools below
        pass
    tool = _find_7z_tool()
    if tool:
        r = subprocess.run([tool, "x", "-y", f"-o{out}", path], capture_output=True, **_no_window())
        if r.returncode == 0:
            return
    # Windows 10/11 ship bsdtar (tar.exe), which can read most .7z files.
    tar = shutil.which("tar")
    if tar:
        r = subprocess.run([tar, "-xf", path, "-C", out], capture_output=True, **_no_window())
        if r.returncode == 0:
            return
    if is_rar:
        raise InstallError(f"Couldn't unpack {os.path.basename(path)}. Install 7-Zip (7-zip.org), then try again.")
    raise InstallError(f"Couldn't unpack {os.path.basename(path)}. Install 7-Zip (7-zip.org) or run "
                       "'pip install py7zr', then try again.")


def _mount_dmg_copy_app(path, out):
    mnt = tempfile.mkdtemp(prefix="afkecho-dmg-")
    subprocess.run(["hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", mnt, path],
                   check=True, capture_output=True)
    try:
        apps = [n for n in os.listdir(mnt) if n.endswith(".app")]
        if not apps:
            raise InstallError("No .app found inside the disk image.")
        for a in apps:
            shutil.copytree(os.path.join(mnt, a), os.path.join(out, a), symlinks=True)
    finally:
        subprocess.run(["hdiutil", "detach", mnt, "-quiet"], capture_output=True)


def extract(path, out, sfx=False):
    n = path.lower()
    os.makedirs(out, exist_ok=True)
    if n.endswith(".zip"):
        _extract_zip(path, out)
    elif n.endswith((".tar.gz", ".tgz", ".tar.xz", ".tar.bz2", ".tar")):
        _extract_tar(path, out)
    elif n.endswith((".7z", ".rar")):
        _extract_7z(path, out)
    elif n.endswith(".dmg"):
        _mount_dmg_copy_app(path, out)
    elif n.endswith(".exe") and sfx:
        # 7-Zip self-extracting archive (e.g. MAME): -o<dir> -y extracts silently.
        r = subprocess.run([path, f"-o{out}", "-y"], capture_output=True, **_no_window())
        if r.returncode != 0:
            raise InstallError("The self-extracting archive failed to unpack.")
    else:
        # Single-file app (AppImage, portable exe): just place it.
        dest = os.path.join(out, os.path.basename(path))
        shutil.copy2(path, dest)
        if OS != "windows":
            os.chmod(dest, os.stat(dest).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    _flatten_single_dir(out)


def _flatten_single_dir(out):
    entries = [e for e in os.listdir(out) if not e.startswith("__MACOSX")]
    if len(entries) == 1:
        inner = os.path.join(out, entries[0])
        if os.path.isdir(inner) and not inner.endswith(".app"):
            tmp = out + ".flat"
            os.rename(inner, tmp)
            shutil.rmtree(out)
            os.rename(tmp, out)


def _merge_tree(src, dst):
    """Copy src over dst, overwriting program files but keeping user files."""
    for root, dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        target = os.path.join(dst, rel) if rel != "." else dst
        os.makedirs(target, exist_ok=True)
        for f in files:
            s = os.path.join(root, f)
            d = os.path.join(target, f)
            if os.path.islink(s):
                if os.path.lexists(d):
                    os.remove(d)
                os.symlink(os.readlink(s), d)
            else:
                shutil.copy2(s, d)


# ---------------------------------------------------------------------------
# Finding the executable
# ---------------------------------------------------------------------------
_SKIP = ("uninst", "unins0", "update", "crash", "vc_redist", "vcredist", "dxsetup", "helper",
         "elevate", "7z", "setup", "installer", "room")


def find_executable(emu_id, folder, hints_only=False):
    emu = catalog.EMULATORS[emu_id]
    hints = emu.get("exe", {}).get(OS, [])
    candidates = []
    for root, dirs, files in os.walk(folder):
        names = list(files)
        if OS == "mac":
            apps = [d for d in dirs if d.endswith(".app")]
            names += apps
            dirs[:] = [d for d in dirs if not d.endswith(".app")]
        for n in names:
            p = os.path.join(root, n)
            low = n.lower()
            depth = os.path.relpath(root, folder).count(os.sep)
            for i, h in enumerate(hints):
                if fnmatch.fnmatch(low, h):
                    candidates.append((0, i, depth, p))
                    break
            else:
                if hints_only:
                    continue
                if OS == "windows" and low.endswith(".exe") and not any(s in low for s in _SKIP):
                    candidates.append((1, 0, depth, p))
                elif OS == "linux" and low.endswith(".appimage"):
                    candidates.append((1, 0, depth, p))
                elif OS == "mac" and low.endswith(".app"):
                    candidates.append((1, 0, depth, p))
    if OS == "linux":
        candidates = [c for c in candidates if os.path.isfile(c[3]) and
                      (os.access(c[3], os.X_OK) or c[3].lower().endswith(".appimage"))]
    if not candidates:
        return None
    candidates.sort()
    return candidates[0][3]


def install_dir(cfg, emu_id):
    rec = cfg.installed.data.get(emu_id)
    if rec and rec.get("path") and os.path.isdir(rec["path"]) and \
            catalog.EMULATORS[emu_id]["source"] != "core":
        return rec["path"]
    return os.path.join(cfg.emulators_dir, folder_name(catalog.EMULATORS[emu_id]["name"]))


def detect_manual_install(cfg, emu_id):
    """For page-only emulators the user unpacks into our folder; pick it up."""
    if catalog.EMULATORS[emu_id]["source"] == "core":
        return cfg.installed.data.get(emu_id)
    folder = install_dir(cfg, emu_id)
    if not os.path.isdir(folder):
        return None
    exe = find_executable(emu_id, folder)
    if exe:
        new = emu_id not in cfg.installed.data
        rec = cfg.installed.data.get(emu_id) or {}
        if rec.get("exe") != exe:
            rec.update(dict(version=rec.get("version", "manual"), version_key=rec.get("version_key", "manual"),
                            path=folder, exe=exe, installed_at=time.time()))
            cfg.installed.data[emu_id] = rec
            cfg.installed.save()
            if new:
                make_game_folders(cfg, emu_id)       # a place for this system's games, as after a download
        return rec
    return None


def verify_installs(cfg):
    """Check every installed emulator and downloaded game is still on disk.
    Drops the ones that were deleted or moved away; re-finds programs that moved within their folder;
    picks up emulators newly placed in the Emulators folder. Returns (removed_emulators, removed_games, found)."""
    removed = []
    ra_ok = False
    rec = cfg.installed.data.get("retroarch")
    if rec:
        exe = rec.get("exe", "")
        if not os.path.exists(exe) and os.path.isdir(rec.get("path", "")):
            exe = find_executable("retroarch", rec["path"]) or ""
            if exe:
                rec["exe"] = exe
        ra_ok = bool(exe) and os.path.exists(exe)
    for eid in list(cfg.installed.data):
        rec = cfg.installed.data[eid]
        emu = catalog.EMULATORS.get(eid)
        if emu is None:
            continue
        if emu["source"] == "core":
            ok = ra_ok and os.path.exists(rec.get("core", ""))
        elif eid == "retroarch":
            ok = ra_ok
        else:
            ok = os.path.exists(rec.get("exe", ""))
            if not ok and os.path.isdir(rec.get("path", "")):
                exe = find_executable(eid, rec["path"])
                if exe:
                    rec["exe"], ok = exe, True
        if not ok:
            cfg.installed.data.pop(eid, None)
            removed.append(eid)
    for eid, emu in catalog.EMULATORS.items():
        if emu["source"] != "core" and eid not in cfg.installed.data:
            try:
                detect_manual_install(cfg, eid)
            except OSError:
                pass
    found = scan_emulators_folder(cfg)
    gone_games = [k for k, r in cfg.games.data.items() if not os.path.exists(r.get("path", ""))]
    for k in gone_games:
        cfg.games.data.pop(k, None)
    cfg.installed.save()
    if gone_games:
        cfg.games.save()
    return removed, gone_games, found


def scan_emulators_folder(cfg):
    """Find emulators the user extracted into Emulators/ under any folder name."""
    found = []
    root = cfg.emulators_dir
    if not os.path.isdir(root):
        return found
    used = {os.path.normcase(os.path.abspath(r.get("path", ""))) for r in cfg.installed.data.values()}
    for name in sorted(os.listdir(root)):
        folder = os.path.join(root, name)
        if not os.path.isdir(folder) or name == "ROMs" or os.path.normcase(os.path.abspath(folder)) in used:
            continue
        for eid, emu in catalog.EMULATORS.items():
            if emu["source"] == "core" or eid in cfg.installed.data or not emu.get("exe", {}).get(OS):
                continue
            exe = find_executable(eid, folder, hints_only=True)
            if exe:
                cfg.installed.data[eid] = dict(version="manual", version_key="manual", path=folder, exe=exe,
                                               installed_at=time.time())
                found.append(eid)
                break
    if found:
        cfg.installed.save()
    return found


def install(cfg, emu_id, release=None, progress=None, log=None):
    """Download and install (or update in place). Returns the installed record."""
    log = log or (lambda m: None)
    emu = catalog.EMULATORS[emu_id]
    if emu["source"] == "core":
        return _install_core(cfg, emu_id, release, progress, log)
    if release is None:
        release = catalog.latest_release(emu_id)
    folder = install_dir(cfg, emu_id)
    os.makedirs(cfg.emulators_dir, exist_ok=True)
    work = tempfile.mkdtemp(prefix=f"afkecho-{emu_id}-", dir=cfg.temp_dir)
    try:
        archive = os.path.join(work, release.filename)
        log(f"Downloading {emu['name']} {release.version}...")
        net.download(release.url, archive, progress=progress)
        log(f"Unpacking {emu['name']}...")
        staging = os.path.join(work, "x")
        extract(archive, staging, sfx=emu.get("sfx", False))
        if os.path.isdir(folder):
            _merge_tree(staging, folder)
        else:
            shutil.move(staging, folder)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    exe = find_executable(emu_id, folder)
    if not exe:
        raise InstallError(f"Installed {emu['name']} but could not find its program file in {folder}.")
    if OS != "windows" and os.path.isfile(exe):
        os.chmod(exe, os.stat(exe).st_mode | stat.S_IXUSR)
    _post_install(emu_id, folder)
    rec = dict(version=release.version, version_key=release.version_key, path=folder,
               exe=exe, installed_at=time.time())
    cfg.installed.data[emu_id] = rec
    cfg.installed.save()
    make_game_folders(cfg, emu_id, log)
    log(f"{emu['name']} {release.version} is ready.")
    return rec


def make_game_folders(cfg, emu_id, log=None):
    """Make Games/<console> for each console this emulator plays, so there is a place to put games.
    Folders that already exist (under any of the console's names) are left as they are."""
    made = []
    for c in catalog.consoles_for_emulator(emu_id):
        try:
            if cfg._console_folders_in_games(c["id"]):
                continue
            d = cfg.console_rom_dir(c["id"], create=True)
            made.append(d)
        except OSError:
            pass
    if made and log:
        names = ", ".join(os.path.basename(d) for d in made)
        log(f"Made a game folder for {names} in {cfg.bios_dir}.")
    return made


def _post_install(emu_id, folder):
    # Keep settings next to the program so updates and uninstalls stay tidy.
    markers = {"duckstation": "portable.txt", "dolphin": "portable.txt", "pcsx2": "portable.ini",
               "ppsspp": None, "cemu": None}
    m = markers.get(emu_id)
    if m and OS == "windows":
        p = os.path.join(folder, m)
        if not os.path.exists(p):
            open(p, "a").close()


def uninstall(cfg, emu_id):
    if catalog.EMULATORS[emu_id]["source"] == "core":
        rec = cfg.installed.data.pop(emu_id, None)
        if rec and rec.get("core") and os.path.exists(rec["core"]):
            os.remove(rec["core"])
        cfg.installed.save()
        return
    folder = install_dir(cfg, emu_id)
    shutil.rmtree(folder, ignore_errors=True)
    cfg.installed.data.pop(emu_id, None)
    if emu_id == "retroarch":  # its cores lived inside it
        for k in [k for k in cfg.installed.data if catalog.EMULATORS.get(k, {}).get("source") == "core"]:
            cfg.installed.data.pop(k, None)
    cfg.installed.save()


def check_update(cfg, emu_id):
    """Return (release, has_update). Raises on network errors / NoDownload."""
    rec = cfg.installed.data.get(emu_id)
    rel = catalog.latest_release(emu_id)
    if not rec:
        return rel, False
    return rel, rec.get("version_key") != rel.version_key and rec.get("version_key") != "manual"


# ---------------------------------------------------------------------------
# Launching
# ---------------------------------------------------------------------------
def open_path(path):
    """Open a folder (or file) in Explorer / Finder / the file manager."""
    if OS == "windows":
        os.startfile(path)  # noqa: S606 - opening a folder for the user
    else:
        subprocess.Popen(["open" if OS == "mac" else "xdg-open", path])


def _no_window():
    if OS == "windows":
        return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
    return {}


def _install_core(cfg, emu_id, release, progress, log):
    """Install RetroArch if needed, then download (or update) one libretro core."""
    emu = catalog.EMULATORS[emu_id]
    ra = cfg.installed.data.get("retroarch")
    if not ra or not os.path.exists(ra.get("exe", "")):
        log("Installing RetroArch first (it runs this core)...")
        ra = install(cfg, "retroarch", progress=progress, log=log)
    if release is None:
        release = catalog.latest_release(emu_id)
    ext = ".dll" if OS == "windows" else ".so"
    cores = os.path.join(ra["path"], "cores")
    os.makedirs(cores, exist_ok=True)
    log(f"Downloading {emu['name']}...")
    tmp = tempfile.mkdtemp(prefix="afkecho-core-")
    target = None
    try:
        z = os.path.join(tmp, release.filename)
        net.download(release.url, z, progress=progress)
        with zipfile.ZipFile(z) as zf:
            for info in zf.infolist():
                if info.filename.endswith(ext):
                    target = os.path.join(cores, os.path.basename(info.filename))
                    with zf.open(info) as src, open(target, "wb") as dst:
                        shutil.copyfileobj(src, dst)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if not target:
        raise InstallError(f"The {emu['name']} download did not contain a core file.")
    rec = dict(version=release.version, version_key=release.version_key, path=ra["path"], exe=ra["exe"],
               core=target, installed_at=time.time())
    cfg.installed.data[emu_id] = rec
    cfg.installed.save()
    make_game_folders(cfg, emu_id, log)
    log(f"{emu['name']} is ready.")
    return rec


def build_command(emu_id, exe, rom=None, console=None, core_path=None):
    emu = catalog.EMULATORS[emu_id]
    args = emu.get("args", ["{rom}"])
    extra = []
    if rom:
        if args == "retroarch":
            extra = (["-L", core_path] if core_path else []) + [rom]
        elif args == "mame":
            extra = [os.path.splitext(os.path.basename(rom))[0], "-rompath", os.path.dirname(rom)]
        else:
            # "{dir}": the game's folder, for emulators that take a whole unpacked game folder (XCL).
            import pathlib
            uri = pathlib.Path(os.path.abspath(rom)).as_uri()
            extra = [a.replace("{rom}", rom).replace("{dir}", os.path.dirname(rom)).replace("{uri}", uri)
                     for a in args]
    if exe.lower().endswith(".jar"):                   # Java emulators: run the .jar with Java
        java = shutil.which("javaw") or shutil.which("java")
        if not java:
            raise InstallError(f"{emu['name']} needs Java. Install it from java.com, then try again.")
        return [java, "-jar", exe] + extra
    if OS == "mac" and exe.endswith(".app"):
        return ["open", "-n", "-a", exe] + (["--args"] + extra if extra else [])
    return [exe] + extra


# Where each emulator looks for BIOS files, relative to its install folder.
_BIOS_TARGETS = {"duckstation": "bios", "pcsx2": "bios", "opencdi": "bios"}


def sync_bios(cfg, emu_id, console=None):
    """Copy the user's BIOS files from Games/<console> to where the emulator reads them."""
    emu = catalog.EMULATORS[emu_id]
    rec = cfg.installed.data.get(emu_id) or {}
    if emu["source"] == "core":
        target = os.path.join(rec.get("path", ""), "system")
    elif emu_id in _BIOS_TARGETS:
        target = os.path.join(rec.get("path", ""), _BIOS_TARGETS[emu_id])
    else:
        return 0
    if not rec.get("path"):
        return 0
    consoles = [console] if console else [c["id"] for c in catalog.consoles_for_emulator(emu_id)]
    copied = 0
    for cid in consoles:
        src = cfg.console_bios_dir(cid)
        for root, _dirs, files in os.walk(src):
            for f in files:
                if f.lower() == "read me.txt":
                    continue
                s = os.path.join(root, f)
                d = os.path.join(target, os.path.relpath(s, src))
                if not os.path.exists(d) or os.path.getmtime(d) < os.path.getmtime(s):
                    os.makedirs(os.path.dirname(d), exist_ok=True)
                    shutil.copy2(s, d)
                    copied += 1
    return copied


# ---------------------------------------------------------------------------
# Zipped games: unpacked once into "Data/unpacked" the first time they're played.
# ---------------------------------------------------------------------------
def needs_unpack(cfg, rom, console):
    from . import games
    if not rom or not rom.lower().endswith(games.ARCHIVE_EXTS):
        return False
    if console and games.zip_native(console):
        return False                      # arcade sets etc. are played as zips
    return not os.path.exists(_unpacked_marker(cfg, rom))


def _unpack_dir(cfg, rom):
    st = os.stat(rom)
    h = hashlib.sha1(f"{os.path.abspath(rom)}|{st.st_size}|{int(st.st_mtime)}".encode()).hexdigest()[:12]
    old = os.path.join(cfg.data_dir, "unpacked", h)
    if os.path.exists(os.path.join(old, ".done")):
        return old                     # unpacked before games moved out of OneDrive: keep using it
    return os.path.join(unpacked_root(cfg), h)


def _unpacked_marker(cfg, rom):
    try:
        return os.path.join(_unpack_dir(cfg, rom), ".done")
    except OSError:
        return ""


def prepare_rom(cfg, rom, console, log=None):
    """Return the file to give the emulator: the game itself, or for a zipped game the
    main file inside it (unpacked on first play, reused afterwards)."""
    from . import games
    if not rom or not rom.lower().endswith(games.ARCHIVE_EXTS) or (console and games.zip_native(console)):
        return rom
    out = _unpack_dir(cfg, rom)
    marker = os.path.join(out, ".done")
    if not os.path.exists(marker):
        if log:
            log(f"Unpacking {os.path.basename(rom)} (first time only, big games take a few minutes)...")
        if os.path.isdir(out):
            shutil.rmtree(out, ignore_errors=True)
        need = os.path.getsize(rom)
        try:
            free = shutil.disk_usage(cfg.data_dir).free
        except OSError:
            free = need * 2
        if free < need * 1.1:
            gb = lambda b: f"{b / 1e9:.1f} GB"
            raise InstallError(f"Not enough free space to unpack {os.path.basename(rom)}: it needs at least "
                               f"{gb(need)} and {gb(free)} is free. Free up space, or unpack it yourself into "
                               f"its console folder in Games and AFK Echo will list the unpacked game.")
        extract(rom, out)
        open(marker, "w").close()
        _trim_unpacked(cfg, keep=out)
    try:
        os.utime(out, None)        # marks this unpacked game as recently played
    except OSError:
        pass
    exts = [e.lower() for e in catalog.CONSOLE_BY_ID[console]["ext"]] if console else []
    order = [".m3u", ".cue", ".gdi", ".chd"] + [e for e in exts if e not in (".m3u", ".cue", ".gdi", ".chd")]
    files = []
    for root, _d, fs in os.walk(out):
        for f in fs:
            if f != ".done":
                files.append(os.path.join(root, f))
    boot = games.ps3_boot([os.path.relpath(f, out) for f in files])
    if boot:                                   # a PS3 game folder: RPCS3 starts it from EBOOT.BIN
        return os.path.join(out, boot)
    for e in order:
        hits = sorted(f for f in files if f.lower().endswith(e))
        if hits:
            return hits[0]
    if files:
        return max(files, key=os.path.getsize)
    raise InstallError(f"{os.path.basename(rom)} is empty.")


def _trim_unpacked(cfg, keep, max_games=8):
    """Keep only the most recently played unpacked games, so the folder doesn't grow forever."""
    root = unpacked_root(cfg)
    try:
        dirs = [os.path.join(root, d) for d in os.listdir(root)]
    except OSError:
        return
    dirs.sort(key=lambda d: os.path.getmtime(d), reverse=True)
    for d in dirs[max_games:]:
        if os.path.abspath(d) != os.path.abspath(keep):
            shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------------------
# OneDrive: some emulators refuse to start from a OneDrive folder (Ryujinx exits with "not intended to be
# run from a OneDrive folder"), and unpacked games shouldn't fill up OneDrive either. When AFK Echo lives in
# OneDrive, those go to a local folder instead: %LOCALAPPDATA%\EmuHub (its first name).
# ---------------------------------------------------------------------------
NO_ONEDRIVE = {"ryujinx"}


def in_onedrive(path):
    p = os.path.normcase(os.path.abspath(path))
    for var in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        root = os.environ.get(var)
        if root and (p + os.sep).startswith(os.path.normcase(os.path.abspath(root)) + os.sep):
            return True
    return any(part.startswith("onedrive") for part in p.replace("\\", "/").split("/"))


def local_dir():
    """AFK Echo's folder outside OneDrive (on Windows %LOCALAPPDATA%\\EmuHub)."""
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    # Still "EmuHub", the program's first name: emulator copies and unpacked games already live there.
    return os.path.join(base, "EmuHub")


def unpacked_root(cfg):
    if OS == "windows" and in_onedrive(cfg.data_dir) and not in_onedrive(local_dir()):
        return os.path.join(local_dir(), "unpacked")
    return os.path.join(cfg.data_dir, "unpacked")


def _run_copy(cfg, emu_id, exe, log=None):
    """For emulators that won't start inside OneDrive: keep a copy of the emulator's folder in
    %LOCALAPPDATA%\\EmuHub\\Emulators and start that one. Only new or changed files are copied, so after
    an update the copy catches up on the next start."""
    rec = cfg.installed.data.get(emu_id) or {}
    src = rec.get("path") or os.path.dirname(exe)
    if not os.path.isdir(src) or not (exe + os.sep).startswith(os.path.join(src, "")):
        src = os.path.dirname(exe)
    dst = os.path.join(local_dir(), "Emulators", os.path.basename(os.path.normpath(src)))
    if in_onedrive(dst):
        return exe
    told = False
    for root, _dirs, files in os.walk(src):
        target = os.path.join(dst, os.path.relpath(root, src))
        for f in files:
            s, d = os.path.join(root, f), os.path.join(target, f)
            try:
                ss = os.stat(s)
                if os.path.exists(d):
                    ds = os.stat(d)
                    if ds.st_size == ss.st_size and int(ds.st_mtime) >= int(ss.st_mtime):
                        continue
                if log and not told:
                    log(f"Copying {catalog.EMULATORS[emu_id]['name']} out of OneDrive so it can start...")
                    told = True
                os.makedirs(target, exist_ok=True)
                shutil.copy2(s, d)
            except OSError:
                continue
    local = os.path.join(dst, os.path.relpath(exe, src))
    return local if os.path.exists(local) else exe


def launch(cfg, emu_id, rom=None, console=None, log=None):
    if catalog.EMULATORS[emu_id].get("uwp"):
        # Games set up with WinDurango are registered with Windows and start from the Start menu.
        raise InstallError(f"Games set up with {catalog.EMULATORS[emu_id]['name']} start from the Windows Start "
                           "menu, not from AFK Echo. " + catalog.EMULATORS[emu_id].get("note", ""))
    rec = cfg.installed.data.get(emu_id) or detect_manual_install(cfg, emu_id)
    if not rec:
        raise InstallError(f"{catalog.EMULATORS[emu_id]['name']} is not installed yet.")
    if rom:
        rom = prepare_rom(cfg, rom, console, log)
    exe = rec.get("exe") or ""
    if catalog.EMULATORS[emu_id]["source"] != "core" and not os.path.exists(exe):
        # Find the program automatically, wherever it sits inside the emulator's folder.
        folder = rec.get("path") or install_dir(cfg, emu_id)
        exe = find_executable(emu_id, folder) if os.path.isdir(folder) else None
        if not exe:
            raise ExeNotFound(f"Couldn't find {catalog.EMULATORS[emu_id]['name']}'s program in {folder}.", folder)
        rec["exe"] = exe
        cfg.installed.data[emu_id] = rec
        cfg.installed.save()
    core_path = None
    if catalog.EMULATORS[emu_id]["source"] == "core":
        ra = cfg.installed.data.get("retroarch") or {}
        exe = ra.get("exe") or exe
        core_path = rec.get("core")
        if not exe or not os.path.exists(exe) or not core_path or not os.path.exists(core_path):
            raise InstallError("RetroArch or this core is missing. Click Download & install again.")
        cmd = [exe, "-L", core_path] + ([rom] if rom else [])
    else:
        if emu_id in NO_ONEDRIVE and OS == "windows" and in_onedrive(exe):
            exe = _run_copy(cfg, emu_id, exe, log)
        cmd = build_command(emu_id, exe, rom, console, core_path)
    try:
        n = sync_bios(cfg, emu_id, console) if cfg.settings.data.get("sync_bios", True) else 0
        if n and log:
            log(f"Copied {n} BIOS file(s) from your Games folder.")
    except OSError:
        pass
    cwd = os.path.dirname(exe) if not exe.endswith(".app") else None
    return subprocess.Popen(cmd, cwd=cwd, close_fds=True)

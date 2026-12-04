"""AFK Echo's main window: owns the settings, the background-task queue and the
emulator actions. Everything you see is drawn by dashboard.Dashboard."""
import os
import queue
import sys
import threading
import time
import traceback
import webbrowser

import tkinter as tk
from tkinter import filedialog, messagebox

from . import catalog, custom, games, installer, net
from .config import APP_DIR, APP_NAME, DEFAULT_HOME, OS, Config, data_dir_for
from .installer import open_path


# Pictures must only be freed on the main thread: Python's garbage collector can run on a download
# thread, and freeing a Tk picture there crashes the program. Pictures dropped on another thread are
# parked here and freed by App._poll a moment later.
_GRAVEYARD = []


def _install_safe_image_delete():
    on_main = lambda: threading.current_thread() is threading.main_thread()   # noqa: E731
    tk_del = tk.Image.__del__

    def image_del(self):
        if on_main():
            tk_del(self)
        elif getattr(self, "name", None):
            _GRAVEYARD.append((self.tk, self.name))
            self.name = None
    tk.Image.__del__ = image_del
    try:
        from PIL import ImageTk
    except Exception:
        return
    pil_del = ImageTk.PhotoImage.__del__

    def photo_del(self):
        if on_main():
            pil_del(self)
            return
        photo = getattr(self, "_PhotoImage__photo", None)
        if photo is not None and getattr(photo, "name", None):
            _GRAVEYARD.append((photo.tk, photo.name))
            photo.name = None
    ImageTk.PhotoImage.__del__ = photo_del


_install_safe_image_delete()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.cfg = Config()
        custom.apply(self.cfg.settings.data)       # consoles/emulators/games added in Settings › Your additions
        self.cfg.create_folders()
        # Make sure what AFK Echo remembers still matches what's on disk before any tiles are drawn.
        try:
            gone, gone_games, _found = installer.verify_installs(self.cfg)
        except Exception:
            gone, gone_games = [], []
        net.init_cache(self.cfg.cache_dir)
        net.set_github_token(self.cfg.settings.data.get("github_token"))
        net.set_contact(self.cfg.settings.data.get("wiki_contact"))
        self.hh = games.HomebrewHubCatalog(self.cfg.cache_dir)
        self.db = games.GameDatabase(self.cfg.cache_dir)
        self.q = queue.Queue()
        self.updates = {}         # emu_id -> Release with a newer version
        self.busy = set()         # emu ids being downloaded
        self.current = None       # console id of the screen being shown
        self._last_focus_scan = 0

        self.title(APP_NAME)
        self._set_icon()
        self.geometry("1280x800")
        if OS == "windows" and self.cfg.settings.data.get("start_maximized", True):
            try:
                self.state("zoomed")
            except tk.TclError:
                pass
        self.minsize(960, 600)
        self.after(300, self._bring_to_front)
        self.after(100, self._poll)

        from .dashboard import Dashboard
        self.dash = Dashboard(self)
        self.dash.pack(fill="both", expand=True)
        self.dash.refresh_current()
        if gone or gone_games:
            self.set_status(f"{len(gone)} emulator(s) and {len(gone_games)} game(s) were no longer on disk, "
                            "so their tiles were updated.")
        if self.cfg.settings.data.get("check_updates_on_start", True):
            self.after(400, self.startup_checks)
        if self.cfg.settings.data.get("check_app_update", True):
            self.after(1500, lambda: self.dash.check_app_update(quiet=True))
        # Coming back to AFK Echo (e.g. after copying games in Explorer) rescans what's on disk.
        self.bind("<FocusIn>", self._on_focus)

    def _bring_to_front(self):
        """Make sure AFK Echo opens in front, never minimized behind the start-up console."""
        try:
            if self.state() == "iconic":
                zoom = OS == "windows" and self.cfg.settings.data.get("start_maximized", True)
                self.state("zoomed" if zoom else "normal")
            self.lift()
            self.focus_force()
        except tk.TclError:
            pass

    def _set_icon(self):
        """AFK Echo's own icon in the title bar and taskbar."""
        assets = os.path.join(APP_DIR, "assets")
        try:
            if OS == "windows" and os.path.exists(os.path.join(assets, "afkecho.ico")):
                self.iconbitmap(default=os.path.join(assets, "afkecho.ico"))
            png = os.path.join(assets, "afkecho-256.png")
            if os.path.exists(png):
                self._icon_img = tk.PhotoImage(file=png)
                self.iconphoto(True, self._icon_img)
        except tk.TclError:
            pass

    # ------------------------------------------------------------- threading
    def run_bg(self, fn, done=None, fail=None):
        """Run fn() on a worker thread; done(result) or fail(error) then run on the UI thread."""
        def worker():
            try:
                self.q.put(("done", done, fn()))
            except Exception as e:  # report every failure in the UI
                traceback.print_exc()
                self.q.put(("fail", fail, e))
        threading.Thread(target=worker, daemon=True).start()

    def ui(self, fn, *args):
        """Schedule fn(*args) on the UI thread from a worker thread."""
        self.q.put(("call", fn, args))

    def _poll(self):
        while _GRAVEYARD:
            interp, name = _GRAVEYARD.pop()
            try:
                interp.call("image", "delete", name)
            except Exception:
                pass
        got = False
        try:
            while True:
                kind, cb, payload = self.q.get_nowait()
                got = True
                try:
                    if kind == "call":
                        cb(*payload)
                    elif kind == "done" and cb:
                        cb(payload)
                    elif kind == "fail":
                        (cb or self._default_fail)(payload)
                except Exception:
                    traceback.print_exc()
        except queue.Empty:
            pass
        # Check often while results are arriving (covers appear sooner), less often when idle.
        self.after(16 if got else 50, self._poll)

    # ------------------------------------------------------------- messages
    def _message(self, title, text, buttons=None):
        """A pop-up over the current screen (falls back to a plain dialog before the screen exists)."""
        dash = getattr(self, "dash", None)
        if dash is None:
            messagebox.showinfo(APP_NAME, text)
            return
        dash.show_overlay(title, text, buttons or [("OK", dash.close_overlay)])

    def _default_fail(self, e):
        self.set_status(f"Error: {e}")
        self._message("Something went wrong", str(e))

    def set_status(self, text):
        if getattr(self, "dash", None) is not None:
            self.dash.set_status(text)

    def log(self, msg):
        self.ui(self.set_status, msg)

    def quit_app(self):
        self.destroy()

    def _on_focus(self, e):
        if e.widget is not self or time.time() - self._last_focus_scan < 3:
            return
        self._last_focus_scan = time.time()
        if self.dash.winfo_ismapped():
            self.dash.recheck_disk()

    def _refresh_emulator_tiles(self):
        d = self.dash
        if d.overlay is None and d.stack and d.stack[-1][0] in ("menu", "emulators", "catalog", "games"):
            d.refresh_current()

    # ------------------------------------------------------------- emulators
    def _emulator_for(self, cid, installed_only=True):
        c = catalog.CONSOLE_BY_ID[cid]
        pref = self.cfg.settings.data.get("preferred_emulator", {}).get(cid)
        if pref not in c["emulators"]:
            pref = None
        if not installed_only:
            return pref or (c["emulators"][0] if c["emulators"] else None)
        for e in ([pref] if pref else []) + c["emulators"]:
            if e in self.cfg.installed.data or installer.detect_manual_install(self.cfg, e):
                return e
        return None

    def manual_install(self, eid, page):
        """For emulators without a direct download: a step-by-step guide with the official page and the folder."""
        dash = getattr(self, "dash", None)
        if dash is not None:
            dash.manual_guide(eid, page)
            return
        folder = installer.install_dir(self.cfg, eid)
        os.makedirs(folder, exist_ok=True)
        webbrowser.open(page)
        open_path(folder)

    def install_emulator(self, eid, then=None):
        """Download and install one emulator, showing progress in the status bar (used by updates)."""
        if eid in self.busy:
            return
        self.busy.add(eid)
        name = catalog.EMULATORS[eid]["name"]

        def progress(done, total):
            mb = f"{done / 1048576:.1f} / {total / 1048576:.1f} MB" if total else f"{done / 1048576:.1f} MB"
            self.ui(self.set_status, f"Downloading {name}  {mb}")

        def work():
            rel = self.updates.get(eid) or catalog.latest_release(eid)
            return installer.install(self.cfg, eid, rel, progress=progress, log=self.log)

        def done(rec):
            self.busy.discard(eid)
            self.updates.pop(eid, None)
            self.set_status(f"{name} {rec['version']} installed.")
            self._refresh_emulator_tiles()
            if then:
                then()

        def fail(e):
            self.busy.discard(eid)
            self._refresh_emulator_tiles()
            if isinstance(e, catalog.NoDownload):
                self._message(name, str(e), [
                    ("Open download page", lambda: (self.dash.close_overlay(), self.manual_install(eid, e.page))),
                    ("Close", self.dash.close_overlay)])
            else:
                self._default_fail(e)
            if then:
                then()
        self.run_bg(work, done, fail)

    def launch_emulator(self, eid, rom=None):
        try:
            proc = installer.launch(self.cfg, eid, rom=rom, console=self.current, log=self.log)
            self.set_status(f"Launched {os.path.basename(rom) if rom else catalog.EMULATORS[eid]['name']}.")
            return proc
        except installer.ExeNotFound as e:
            # Last resort: let the user point at the program once; AFK Echo remembers it.
            name = catalog.EMULATORS[eid]["name"]
            if not messagebox.askyesno(APP_NAME, f"{e}\n\nShow AFK Echo which file starts {name}?"):
                return
            types = [("Programs", "*.exe"), ("All files", "*.*")] if OS == "windows" else [("All files", "*")]
            exe = filedialog.askopenfilename(title=f"Pick the program that starts {name}",
                                             initialdir=e.folder if os.path.isdir(e.folder) else self.cfg.emulators_dir,
                                             filetypes=types)
            if exe:
                exe = os.path.normpath(exe)
                rec = self.cfg.installed.data.setdefault(eid, dict(version="manual", version_key="manual"))
                rec.update(exe=exe, path=rec.get("path") or os.path.dirname(exe))
                self.cfg.installed.save()
                return self.launch_emulator(eid, rom)
        except Exception as e:
            self._default_fail(e)

    # --------------------------------------------------------------- updates
    def check_emulator_updates(self, prompt=False, auto=False):
        ids = [e for e in self.cfg.installed.data if e in catalog.EMULATORS]
        if not ids:
            if prompt:
                self.set_status("No emulators installed yet, so there is nothing to update.")
            return
        self.set_status(f"Checking {len(ids)} installed emulator(s) for updates...")

        def work():
            found, errors = {}, []
            for eid in ids:
                try:
                    rel, has = installer.check_update(self.cfg, eid)
                    if has:
                        found[eid] = rel
                except catalog.NoDownload:
                    pass
                except Exception as e:
                    errors.append(f"{catalog.EMULATORS[eid]['name']}: {e}")
            return found, errors

        def done(res):
            found, errors = res
            self.updates = found
            self._refresh_emulator_tiles()
            if found:
                self.set_status(f"{len(found)} emulator update(s) available.")
                if auto:
                    self.update_all()
                    return
                names = "\n".join(f"  • {catalog.EMULATORS[e]['name']}: "
                                  f"{self.cfg.installed.data[e].get('version')} → {r.version}"
                                  for e, r in found.items())
                d = self.dash
                self._message("Emulator updates", f"Updates are available:\n\n{names}",
                              [("Update now", lambda: (d.close_overlay(), self.update_all())),
                               ("Not now", d.close_overlay)])
            else:
                msg = "All emulators are up to date."
                if errors:
                    msg += f" ({len(errors)} could not be checked: {errors[0]})"
                self.set_status(msg)
        self.run_bg(work, done)

    def update_all(self):
        pending = [e for e in self.updates if e not in self.busy]

        def step(i=0):
            if i < len(pending):
                self.install_emulator(pending[i], then=lambda: step(i + 1))
            else:
                self.set_status("All updates installed.")
        if pending:
            step()

    def startup_checks(self):
        self.check_emulator_updates(auto=self.cfg.settings.data.get("auto_update", False))
        # Refresh homebrew catalogs that are already cached, and see if any
        # downloaded games have newer versions.
        if not self.cfg.settings.data.get("check_game_updates", True):
            return
        plats = {p for c in catalog.CONSOLES for p in c.get("hh", [])}

        def work():
            for p in plats:
                if self.hh.load(p).get("complete"):
                    try:
                        self.hh.refresh(p)
                    except net.NetError:
                        pass
            return games.check_all_downloaded(self.cfg, self.hh, log=None)

        def done(updated):
            if updated:
                self.set_status(f"Game updates available: {', '.join(updated[:5])}"
                                f"{'...' if len(updated) > 5 else ''}")
        self.run_bg(work, done, lambda e: None)


def make_windows_shortcut(home):
    """A shortcut named "AFK Echo" with the AFK Echo logo, next to "Start AFK Echo (Windows).bat" (a .bat file
    can't have its own icon). Made once, and again if the folder moves or the shortcut is deleted."""
    bat = os.path.join(home, "Start AFK Echo (Windows).bat")
    ico = os.path.join(APP_DIR, "assets", "afkecho.ico")
    lnk = os.path.join(home, "AFK Echo.lnk")
    mark = os.path.join(APP_DIR, ".shortcut")
    if not (os.path.exists(bat) and os.path.exists(ico)):
        return
    try:
        with open(mark, encoding="utf-8") as f:
            if f.read() == lnk and os.path.exists(lnk):
                return
    except OSError:
        pass
    q = lambda p: "'" + p.replace("'", "''") + "'"      # noqa: E731  (PowerShell quoting)
    ps = (f"$s = (New-Object -ComObject WScript.Shell).CreateShortcut({q(lnk)}); "
          f"$s.TargetPath = {q(bat)}; $s.WorkingDirectory = {q(home)}; $s.IconLocation = {q(ico + ',0')}; "
          f"$s.WindowStyle = 7; $s.Description = 'Start AFK Echo'; $s.Save()")
    try:
        import subprocess
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], timeout=30,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), capture_output=True)
        if os.path.exists(lnk):
            with open(mark, "w", encoding="utf-8") as f:
                f.write(lnk)
            for name in ("EmuHub.lnk", "Stickbay.lnk"):     # shortcuts from the program's earlier names
                old = os.path.join(home, name)
                if os.path.exists(old):
                    os.remove(old)
    except Exception:
        pass


def main():
    if sys.version_info < (3, 9):
        print("AFK Echo needs Python 3.9 or newer.")
        sys.exit(1)
    home = os.environ.get("AFKECHO_HOME") or os.environ.get("STICKBAY_HOME") or os.environ.get("EMUHUB_HOME") or DEFAULT_HOME
    os.makedirs(home, exist_ok=True)
    data = data_dir_for(home)
    # pythonw (double-click on Windows) has no console: send output to a log file.
    if sys.stderr is None or sys.stdout is None:
        log = open(os.path.join(data, "afkecho.log"), "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log
    if OS == "windows":
        try:   # so the taskbar shows AFK Echo's icon instead of Python's
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("AFKEcho.Launcher")
        except Exception:
            pass
        threading.Thread(target=make_windows_shortcut, args=(home,), daemon=True).start()
    try:
        app = App()
    except Exception:
        err = traceback.format_exc()
        with open(os.path.join(data, "afkecho-error.log"), "w", encoding="utf-8") as f:
            f.write(err)
        try:
            r = tk.Tk()
            r.withdraw()
            messagebox.showerror(APP_NAME, f"AFK Echo could not start:\n\n{err[-1500:]}")
        except Exception:
            print(err)
        sys.exit(1)
    app.mainloop()

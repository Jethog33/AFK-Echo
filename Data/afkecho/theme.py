"""Colours, fonts and interface sounds shared by every screen."""
import threading

import tkinter as tk

from .config import OS


BG = "#070a14"
BG2 = "#0d1326"
GLASS = "#0a0f22"   # matches the background behind floating tiles
TILE = "#151b30"
TILE_HI = "#22305a"
LINE = "#2a3354"
TEXT = "#ffffff"
MUTED = "#8f97b3"
ACCENT = "#3d7bff"
GOOD = "#41d17a"
WARN = "#ffbe45"
GOLD = "#f2c14e"
UI = "Segoe UI" if OS == "windows" else ("Helvetica Neue" if OS == "mac" else "DejaVu Sans")
UI_LIGHT = "Segoe UI Light" if OS == "windows" else UI

# Options that widgets read while drawing; the dashboard updates them from the settings.
OPTS = {"hover": True, "badges": True, "sound_select": False, "accent": ACCENT}


def play_sound(kind):
    """Short interface sounds. Windows gets distinct tones; elsewhere the system bell."""
    try:
        if OS == "windows":
            import winsound
            tones = {"select": [(880, 25)], "done": [(660, 90), (990, 140)], "error": [(300, 220)]}
            threading.Thread(target=lambda: [winsound.Beep(f, d) for f, d in tones.get(kind, [])],
                             daemon=True).start()
        else:
            tk._default_root and tk._default_root.bell()
    except Exception:
        pass

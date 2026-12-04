"""Every setting AFK Echo has, with its default, its category and how it is shown.

Each entry: (key, label, help, kind, options). kind is one of
  bool, choice (options = list of values), path, secret, action (key = action name), system (emulator per system).
"""

from .i18n import LANGUAGES

DEFAULTS = {
    # Display
    "language": "English", "language_chosen": False,
    "fullscreen": False, "start_maximized": True, "ui_scale": "100%", "accent": "Blue", "show_clock": True,
    "clock_24h": False, "show_status": True, "show_crumbs": True, "blur_popups": True, "emu_tile_size": "Fit to screen",
    # Background and animation
    "bg_animate": True, "bg_theme": "Ocean", "bg_speed": "Normal", "bg_fps": "20", "bg_wave_height": "Normal",
    "bg_specks": True, "bg_speck_count": "28", "ripples": True, "ripple_strength": "Normal",
    # Folders
    "emulators_folder": "", "games_folder": "",
    # Updates
    "check_updates_on_start": True, "check_app_update": True, "skip_app_version": "", "auto_update": False, "check_game_updates": True, "github_token": "",
    # Downloads
    "download_timeout": "60 seconds", "image_workers": "12", "open_catalog_after_install": True,
    "download_art": True, "sgdb_key": "", "wiki_contact": "",
    # Controls
    "hover_focus": True, "esc_back": True, "scroll_rows": "1", "confirm_exit": False,
    # Controller
    "controller_enabled": True, "controller_player": "Any", "controller_layout": "Xbox (A opens)",
    "controller_repeat": "Normal", "controller_deadzone": "Medium",
    # Audio
    "sound_select": False, "sound_done": True, "sound_error": True,
    # Game library
    "favorites": [], "favorites_first": True, "games_sort": "Name", "show_badges": True,
    "catalog_filter": "All", "show_not_owned": True, "show_homebrew": True, "region": "Any",
    "cover_size": "Medium",
    # Trophies
    "ra_user": "", "ra_key": "", "trophy_sparkle": True,
    # Emulators
    "show_future": True, "installed_only": False, "minimize_on_launch": False, "sync_bios": True,
    # Your additions (lists of what you added; see custom.py)
    "custom_consoles": [], "custom_emulators": [], "custom_games": [],
}

ACCENTS = {"Blue": "#3d7bff", "Violet": "#8a5cff", "Teal": "#1fb5a8", "Orange": "#ff8a3d", "Pink": "#ff4f9a",
           "Green": "#36c46b"}

THEMES = {  # gradient top, gradient bottom, three wave layers (fill, line), speck colours
    "Ocean": ((16, 28, 70), (7, 10, 20), [("#0a1230", "#1b2f6e"), ("#0c173d", "#24408f"), ("#0f1d4b", "#2f56b8")],
              ["#3b5bbf", "#5a7be0", "#2d4796", "#8aa4ff"]),
    "Violet": ((34, 18, 66), (10, 7, 20), [("#170d33", "#3a2275"), ("#1d1042", "#4b2c98"), ("#241452", "#6040c0")],
               ["#7b5bd6", "#a487ff", "#5a3fb0", "#c8b5ff"]),
    "Emerald": ((10, 46, 44), (5, 14, 14), [("#08241f", "#145c4c"), ("#0a2e27", "#1b7a63"), ("#0c3a31", "#25a183")],
                ["#2fb08e", "#5fe0bd", "#1d8068", "#9ff5dc"]),
    "Crimson": ((62, 14, 26), (16, 6, 9), [("#2a0a12", "#6b1a2c"), ("#340c16", "#8a2238"), ("#40101c", "#b22e4a")],
                ["#d0475f", "#ff7a8f", "#a0304a", "#ffb0bd"]),
    "Graphite": ((34, 36, 42), (10, 11, 13), [("#16171b", "#3a3d46"), ("#1b1c21", "#4c505b"), ("#212329", "#646977")],
                 ["#6f7480", "#9aa0ad", "#4f535c", "#c9ced8"]),
}

SPEED = {"Slow": 0.5, "Normal": 1.0, "Fast": 1.7, "Very fast": 2.6}
WAVE_HEIGHT = {"Calm": 0.5, "Normal": 1.0, "Tall": 1.6}
RIPPLE = {"Gentle": 0.6, "Normal": 1.0, "Strong": 1.7}
SCALE = {"80%": 0.8, "90%": 0.9, "100%": 1.0, "110%": 1.1, "125%": 1.25, "150%": 1.5}
EMU_TILE = {"Small": (180, 210, 80), "Medium": (210, 236, 100), "Large": (250, 276, 130)}
COVER = {"Small": (140, 224, 156), "Medium": (168, 262, 190), "Large": (200, 306, 230)}
TIMEOUT = {"30 seconds": 30, "60 seconds": 60, "2 minutes": 120, "5 minutes": 300}

CATEGORIES = [
    ("Display", [
        ("language", "Language", "The language of menus, buttons and settings. Game titles stay as they are.",
         "choice", list(LANGUAGES)),
        ("fullscreen", "Full screen", "Fill the whole screen with no window border.", "bool", None),
        ("start_maximized", "Start maximized", "Open AFK Echo maximized (when not in full screen).", "bool", None),
        ("ui_scale", "Text size", "Make all text larger or smaller.", "choice", list(SCALE)),
        ("accent", "Accent color", "Color of selected buttons and highlights.", "choice", list(ACCENTS)),
        ("emu_tile_size", "Emulator tile size", "Fit to screen sizes the system tiles so every system fits "
         "without scrolling.", "choice", ["Fit to screen"] + list(EMU_TILE)),
        ("show_clock", "Show clock", "Show the time in the top right corner.", "bool", None),
        ("clock_24h", "24-hour clock", "Show the time as 18:30 instead of 6:30 PM.", "bool", None),
        ("show_status", "Show status messages", "Show what AFK Echo is doing next to the clock.", "bool", None),
        ("show_crumbs", "Show screen path", "Show where you are (Home › Emulators › ...) at the top.", "bool", None),
        ("blur_popups", "Blur behind pop-ups", "Blur the screen behind pop-ups. Turn off for a plain dark shade.",
         "bool", None),
    ]),
    ("Background", [
        ("bg_animate", "Animated background", "Let the waves move. Turn off to save power.", "bool", None),
        ("bg_theme", "Color theme", "Colors of the background waves.", "choice", list(THEMES)),
        ("bg_speed", "Animation speed", "How fast the waves move.", "choice", list(SPEED)),
        ("bg_fps", "Frame rate", "Frames per second. Lower uses less CPU.", "choice", ["10", "15", "20", "30"]),
        ("bg_wave_height", "Wave height", "How tall the waves are.", "choice", list(WAVE_HEIGHT)),
        ("bg_specks", "Floating lights", "Small specks of light drifting upward.", "bool", None),
        ("bg_speck_count", "Number of lights", "How many floating lights.", "choice", ["10", "20", "28", "40", "60"]),
        ("ripples", "Click ripples", "Clicking the background sends a ripple through the waves.", "bool", None),
        ("ripple_strength", "Ripple strength", "How big the ripples are.", "choice", list(RIPPLE)),
    ]),
    ("Folders", [
        ("emulators_folder", "Emulators folder", "Where emulators are installed. Empty = the Emulators folder "
         "next to AFK Echo.", "path", None),
        ("games_folder", "Games folder", "Where your games and BIOS files live. Empty = the Games folder next "
         "to AFK Echo.", "path", None),
        ("open_emulators", "Open the Emulators folder", "", "action", None),
        ("open_games", "Open the Games folder", "", "action", None),
        ("open_data", "Open AFK Echo's data folder", "Settings, logs and caches.", "action", None),
        ("transfer", "Transfer to another copy of AFK Echo", "Copies your emulators, games, BIOS files, "
         "saved pictures, favorites and settings into another AFK Echo folder, such as a newer version you "
         "unpacked. Shows the size first. Nothing here is moved or removed.", "action", None),
    ]),
    ("Updates", [
        ("check_app_update", "Check for a new AFK Echo at start", "Looks on GitHub for a newer version of AFK "
         "Echo itself and asks before updating. Your games, emulators and settings are kept.", "bool", None),
        ("app_update_now", "Check for a new AFK Echo now", "", "action", None),
        ("check_updates_on_start", "Check for emulator updates at start", "Looks for new versions of every "
         "installed emulator when AFK Echo opens.", "bool", None),
        ("auto_update", "Install emulator updates automatically", "Update without asking first.", "bool", None),
        ("check_game_updates", "Check for game updates at start", "Looks for new versions of downloaded "
         "homebrew.", "bool", None),
        ("github_token", "GitHub token", "Optional. Raises GitHub's limit of 60 update checks an hour.",
         "secret", None),
        ("check_now", "Check for updates now", "", "action", None),
    ]),
    ("Downloads", [
        ("download_timeout", "Connection timeout", "How long to wait for a slow server.", "choice", list(TIMEOUT)),
        ("image_workers", "Pictures downloaded at once", "More is faster on a good connection.", "choice",
         ["4", "8", "12", "16", "24"]),
        ("download_art", "Download box art and system pictures", "Turn off to save data; tiles show "
         "letters instead.", "bool", None),
        ("sgdb_site", "SteamGridDB covers (optional)", "Covers the free sources lack (many Xbox 360, PS4, DOS games). "
         "Get a free key: Open › sign in › Preferences › API, then paste it below.", "action", None),
        ("sgdb_key", "SteamGridDB API key", "Leave empty to use only the free sources.", "secret", None),
        ("wiki_contact", "Contact for Wikipedia", "A web page of yours (or an email). Wikipedia limits programs that "
         "don't give one, which stops many covers from downloading.", "text", None),
        ("open_catalog_after_install", "Offer the game list after an install", "After an emulator installs, "
         "ask to open its games.", "bool", None),
        ("clear_art", "Clear picture cache", "Deletes saved box art and system pictures. They download "
         "again when needed.", "action", None),
        ("clear_lists", "Clear game list cache", "Deletes saved game lists. They download again when needed.",
         "action", None),
        ("clear_temp", "Clear unfinished downloads", "Deletes leftover files from stopped downloads.",
         "action", None),
    ]),
    ("Controls", [
        ("hover_focus", "Select tiles by pointing", "Moving the mouse over a tile selects it.", "bool", None),
        ("esc_back", "Esc goes back", "Press Esc to go to the previous screen.", "bool", None),
        ("scroll_rows", "Rows per mouse-wheel step", "How far one wheel click scrolls.", "choice",
         ["1", "2", "3"]),
        ("confirm_exit", "Ask before closing", "Ask before AFK Echo closes from the Exit button.", "bool", None),
    ]),
    ("Controller", [
        ("controller_enabled", "Use a game controller", "D-pad or left stick: move. A: open. B: back. X: guide. "
         "Y: star a game. LB / RB: previous / next page. Start: main menu. Back / View: Settings.", "bool", None),
        ("controller_player", "Which controller", "Any controller, or only the one for this player number.",
         "choice", ["Any", "1", "2", "3", "4"]),
        ("controller_layout", "Button layout", "Swap A and B, for Nintendo-style controllers.", "choice",
         ["Xbox (A opens)", "Nintendo (B opens)"]),
        ("controller_repeat", "Repeat speed when holding a direction", "", "choice", ["Slow", "Normal", "Fast"]),
        ("controller_deadzone", "Stick dead zone", "How far the stick must move before it counts. Larger "
         "stops drifting sticks from moving on their own.", "choice", ["Small", "Medium", "Large"]),
        ("controller_check", "Check for a controller", "Shows whether AFK Echo can see your controller.",
         "action", None),
    ]),
    ("Audio", [
        ("sound_select", "Sound when selecting", "A short click when you open something.", "bool", None),
        ("sound_done", "Sound when a download finishes", "", "bool", None),
        ("sound_error", "Sound on errors", "", "bool", None),
    ]),
    ("Game library", [
        ("favorites_first", "Favorites at the top", "Starred games are listed first in Your games.", "bool", None),
        ("games_sort", "Sort Your games by", "", "choice", ["Name", "System", "Newest first"]),
        ("catalog_filter", "Default game filter", "Which games a system's catalog shows first.", "choice",
         ["All", "My games"]),
        ("show_not_owned", "Show games you don't own", "List every known game for a system, not just yours.",
         "bool", None),
        ("show_homebrew", "Show free homebrew", "List free homebrew games you can download.", "bool", None),
        ("region", "Region of listed games", "Only list games released in this region (yours always show).",
         "choice", ["Any", "USA", "Europe", "Japan", "World"]),
        ("cover_size", "Box art size", "", "choice", list(COVER)),
        ("show_badges", "Show PLAY / FREE labels", "", "bool", None),
        ("favorites_clear", "Clear all favorites", "", "action", None),
    ]),
    ("Trophies", [
        ("ra_site", "RetroAchievements account", "Trophies come from retroachievements.org (free). Make an "
         "account there, then copy your Web API key from its Settings page.", "action", None),
        ("ra_user", "RetroAchievements username", "", "text", None),
        ("ra_key", "Web API key", "On retroachievements.org: Settings › Keys › Web API Key.", "secret", None),
        ("ra_check", "Check sign-in", "Makes sure the username and key work.", "action", None),
        ("trophy_sparkle", "Sparkle on finished games", "Games with every trophy get a gold border. This makes "
         "it sparkle.", "bool", None),
    ]),
    ("Emulators", [
        ("show_future", "Show systems that aren't out yet", "Switch 2, PS5 and other future systems.", "bool",
         None),
        ("installed_only", "Only show installed systems", "Hide systems you haven't installed an emulator for.",
         "bool", None),
        ("minimize_on_launch", "Minimize AFK Echo when a game starts", "", "bool", None),
        ("sync_bios", "Copy BIOS files before starting", "Copies BIOS files from your Games folder to where "
         "the emulator looks for them.", "bool", None),
        ("download_all", "Download all emulators", "Installs every emulator AFK Echo can download by itself, "
         "or just the recommended one per system. Shows the total size first and skips ones you have.",
         "action", None),
        ("emulator_choices", "Emulator for each system", "", "systems", None),
    ]),
    ("Your additions", [
        ("add_console", "Add a console", "A system AFK Echo doesn't list yet, for example one that isn't out. "
         "It gets its own tile and Games folder.", "action", None),
        ("add_emulator", "Add an emulator", "A new emulator for any system. With a GitHub repo AFK Echo downloads "
         "it by itself; otherwise it opens the website and finds it once you unpack it.", "action", None),
        ("add_game", "Add a game", "A game that isn't in a system's list yet, such as an upcoming release.",
         "action", None),
        ("manage_additions", "See and remove your additions", "", "action", None),
    ]),
    ("About", [
        ("reset_all", "Reset all settings", "Puts every setting back to its default. Favorites are kept.",
         "action", None),
    ]),
]

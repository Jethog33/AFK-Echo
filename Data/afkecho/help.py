"""Text for the "i" buttons: what every button on each screen and pop-up does."""

COMMON = ("‹ Back (top left) or Esc: go to the previous screen.\n"
          "Controller: d-pad or left stick moves, A opens, B goes back, X shows this guide, Y stars a game, "
          "LB / RB flip pages, Start goes to the main menu (button layout in Settings > Controller).\n"
          "Clock and status (top right): the time and what AFK Echo is doing, like downloads or update checks.\n"
          "Click the moving waves to send a ripple through them.")

SCREENS = {
    "menu": ("Main menu", [
        ("Emulators", "Every system with its emulator. Download emulators and open each system's game list."),
        ("Play", "All the games you have, from every system, ready to start."),
        ("Settings", "Change how AFK Echo looks and works: language, display, background, folders, updates "
                     "and more."),
        ("Exit", "Close AFK Echo."),
        ("Moving around", "Use the mouse, the arrow keys and Enter, or a game controller (d-pad or stick to "
                          "move, A to open, B to go back)."),
    ]),
    "emulators": ("Emulators", [
        ("A system tile", "Shows the maker and year at the top, the system's picture, and its emulator. Click it: "
                          "if the emulator is installed you go to the game list; if not, a pop-up offers "
                          "to download it."),
        ("Website-only emulators", "Some emulators can only be downloaded from their own websites. For those, "
                                   "the pop-up's Open download page shows step-by-step setup: which file to "
                                   "download, the folder to unpack it into, and anything else it needs."),
        ("READY", "The emulator is installed."),
        ("UPDATE", "A newer version of the emulator is available. Click the tile, then Download, to update."),
        ("SOON", "The system has no working emulator yet."),
        ("TEST", "Only early research emulators exist for this system (PlayStation 5: Kyty, Switch 2: "
                 "Eglantine, Xbox: XCL, XSEmu and WinDurango). You can install and try them, but many games don't start yet."),
        ("Tile size", "The tiles size themselves so every system fits on the screen. Settings › Display › "
                      "Emulator tile size switches to fixed Small, Medium or Large tiles that scroll."),
        ("Scrolling", "With fixed tile sizes, turn the mouse wheel or use the arrow keys to see more systems."),
    ]),
    "catalog": ("Game list", [
        ("Open (next to the system's name)", "Starts this system's emulator on its own, without a game, for "
                                             "example to change its settings or install firmware. If the "
                                             "emulator isn't installed yet, the button says Install and offers "
                                             "to download it (or shows how to set it up)."),
        ("Search box", "Type part of a name and press Enter to find a game."),
        ("All / My games / Free homebrew", "Show every known game, only the ones in your Games folder, or only "
                                           "free homebrew you can download."),
        ("A game tile", "Click it for details: Play if you have it, Download for free homebrew, or Open Games "
                        "folder to add your own copy."),
        ("Gold corner (top right)", "Marks the game as a favorite; favorites are listed first on the Play screen. "
                                    "Point at a tile and click + FAVORITE (or press Y) to add one."),
        ("PLAY / FREE / NOT OWNED labels", "Shown as a colored corner on each tile; point at the tile to read it. "
                                           "Green PLAY: you have this game. FREE: free homebrew you can download. "
                                           "NOT OWNED: a commercial game you don't have yet. Put your own copy "
                                           "in the system's folder in Games and it changes to PLAY."),
        ("Gold border", "Every trophy in that game is earned. Its tile sparkles (turn that off in Settings › "
                        "Trophies)."),
        ("Previous / Next", "Flip pages. The mouse wheel flips pages too."),
    ]),
    "games": ("Play", [
        ("Search box", "Type part of a name or system and press Enter."),
        ("Mine", "Every game you have, from every system."),
        ("Favorites", "Only the games you starred."),
        ("All", "Every known game for every system, yours first. Search it by name or system. The first "
                "time, AFK Echo downloads the game lists it doesn't have yet, which can take a minute or two."),
        ("A game tile", "Click it for details and the Play button."),
        ("+ FAVORITE", "Point at a tile and click its top-right corner to make the game a favorite; "
                       "favorites get a gold corner and move to the top."),
        ("Gold border", "Every trophy in that game is earned. Its tile sparkles (turn that off in Settings › "
                        "Trophies)."),
        ("Adding games", "Put games (or their .zip, .7z or .rar files) in your Games folder; they appear here automatically. "
                         "Downloading an emulator makes a folder in Games for each system it plays."),
        ("Previous / Next", "Flip pages. The mouse wheel flips pages too."),
    ]),
    "settings": ("Settings", [
        ("Categories (left)", "Pick a group of settings to show on the right."),
        ("On / Off", "Click to switch a setting on or off."),
        ("‹ value ›", "Click the right side for the next choice, the left side for the previous one."),
        ("Change / Default", "Pick a different folder, or go back to the standard one."),
        ("Run / Reset / Open / Check", "Do that action now, like clearing a cache or checking a sign-in."),
        ("Language", "Settings › Display › Language picks the language of menus, buttons and settings: English, "
                     "Español, Français, Deutsch, Português, Italiano, 日本語, 中文 or 한국어. AFK Echo also asks "
                     "once, the first time it starts. Game titles and these guides stay in English."),
        ("SteamGridDB covers", "Settings › Downloads. Optional: with your own free SteamGridDB API key, games "
                               "that no free source has a cover for (many Xbox 360, PS4 and DOS games) get one. "
                               "Open makes the key page appear; paste the key in the box below it."),
        ("Saving", "Changes are saved and take effect right away."),
    ]),
}

BUTTONS = {
    "Download": "Downloads and installs it from the official source, with a progress bar.",
    "Open download page": "Opens the emulator's official website in your browser, so you can download it there.",
    "Open folder": "Opens the folder in Emulators that AFK Echo made for this emulator. Unpack the download into it.",
    "Check now": "Looks in the emulator's folder right away. If the program is there, it shows as installed.",
    "Back to the steps": "Shows the setup steps again.",
    "Games": "Shows this system's full game list, even before the emulator is installed.",
    "Other emulators": "Pick a different emulator for this system.",
    "Cancel": "Closes this pop-up without doing anything.",
    "Close": "Closes this pop-up.",
    "Run in background": "Hides this pop-up. The work carries on, and the status at the top shows progress.",
    "Open games": "Opens this system's game list.",
    "Play": "Starts the game in its emulator.",
    "Open Games folder": "Opens this system's own folder inside your Games folder, for example Games\\GameCube "
                         "(it is made when you download the system's emulator, or now if it isn't there yet). "
                         "Put your own copy of the game there, either the whole .zip / .7z / .rar file or just the "
                         "game file, and it shows up ready to play.",
    "Wikipedia": "Looks the game up on Wikipedia in your web browser.",
    "Homebrew page": "Opens the homebrew game's own page, with its author and details.",
    "Try again": "Starts the download again.",
    "Close AFK Echo": "Quits AFK Echo.",
    "Clear favorites": "Removes every favorite.",
    "Transfer": "Copies everything listed to the other copy of AFK Echo. Nothing here is removed.",
    "Replace newer too": "Also copies over files the other copy has a newer version of.",
    "Choose another folder": "Pick a different folder.",
    "Update now": "Downloads the new AFK Echo and puts it in place of this one. Games, emulators and settings stay.",
    "Release page": "Opens the release on GitHub, with everything that changed.",
    "Skip this version": "Don't ask about this version again. A later one will still be offered.",
    "Restart now": "Closes AFK Echo and starts the new version.",
    "Stop copying": "Stops after the current file. Files already copied stay.",
    "Reset": "Puts every setting back to its default.",
    "Got it": "Closes this guide.",
    "Find": "Lists legitimate places to get this game: official stores and used copies (or, for free "
            "homebrew, its own page).",
    "Back": "Goes back to the game's details.",
    "Download all": "Downloads every emulator in the list, one after another. Ones you have are skipped.",
    "Recommended only": "Downloads just the recommended emulator for each system (the one AFK Echo uses).",
    "Stop": "Stops after the emulator that's downloading now. Emulators already finished stay installed.",
    "Trophies": "Shows the game's trophies (achievements) from RetroAchievements and how many you've earned. "
                "A game with none there gets one trophy of its own, Completed the game, that you tick off.",
    "Refresh": "Asks RetroAchievements for your latest progress. AFK Echo also does this when a game starts "
               "and when you close it.",
    "RetroAchievements": "Opens this game's page on retroachievements.org in your web browser.",
    "Mark as completed": "Ticks off the Completed the game trophy. The game's tile turns gold.",
    "Mark as not completed": "Takes the Completed the game trophy back.",
    "Settings": "Opens Settings › Trophies, where you sign in to RetroAchievements.",
    "Nintendo eShop": "Searches Nintendo's official store for this game in your web browser.",
    "PlayStation Store": "Searches Sony's official store for this game in your web browser.",
    "Xbox Store": "Searches Microsoft's official store for this game in your web browser.",
    "Steam": "Searches Steam for a PC release or remaster of this game.",
    "GOG": "Searches GOG for a PC release of this game, without copy protection.",
    "eBay": "Searches eBay for used copies of the original game.",
    "PriceCharting": "Shows what used copies of this game usually sell for.",
    "itch.io": "Searches itch.io, where many homebrew authors share their games.",
}


def screen_text(name):
    title, rows = SCREENS.get(name, ("AFK Echo", []))
    lines = [f"{a}: {b}" for a, b in rows]
    return title, "\n\n".join(lines + [COMMON])


def popup_text(labels, emulator_names=()):
    lines = []
    for label in labels:
        if label in BUTTONS:
            lines.append(f"{label}: {BUTTONS[label]}")
        elif label in emulator_names:
            lines.append(f"{label}: use this emulator for this system (the first one is recommended).")
    lines.append("Esc, or clicking outside this box, closes it.")
    return "\n".join(lines)

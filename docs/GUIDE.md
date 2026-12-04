# AFK Echo user guide

Everything AFK Echo does, screen by screen. For a quick overview see the [README](../README.md).

AFK Echo puts all your game console emulators in one window. Pick a console, click **Download & install**, then **Launch** or **Play**.

## Start it

The AFK Echo folder holds just five things:

- **Start AFK Echo (Windows).bat:** double-click to start on Windows. If Python isn't installed, it offers to install it for you. If AFK Echo can't start, its window stays open and shows why.
- **AFK Echo (shortcut):** made the first time AFK Echo starts on Windows, next to the .bat file, with the AFK Echo logo as its icon. It runs the same start file, so you can double-click it, pin it to Start or the taskbar, or copy it to your desktop.
- **Start AFK Echo (Mac and Linux).sh:** run `sh "Start AFK Echo (Mac and Linux).sh"` in a terminal. You need Python 3.9+ with Tk. On Ubuntu that's `sudo apt install python3-tk`.
- **Games** and **Emulators:** your games and emulators (below).
- **Data:** the program itself, its settings, cache and logs. You don't need to open it.

If you got AFK Echo as a zip, right-click it and choose **Extract All...** first. You don't need to open any of the files in VS Code or another editor.

## Folders

- **Emulators** (the "Emulators" button): starts empty. Each emulator you install gets its own folder here. You can also extract an emulator you downloaded yourself into it, under any folder name, then click **Refresh**. **Launch** finds the emulator's program automatically, however deep it sits in the folder. If it can't, it asks you to pick the file once and remembers it.
- **Games** (the "Games Folder" button): starts empty. Make a folder per console for your games, like `Games\Nintendo 64` or `Games\PS2`; common names and short forms are recognized. Game files dropped loose into Games also work when the file type belongs to one console (like .n64 or .gba); for shared types like .iso, put them in a console folder. Put that console's BIOS/firmware files in a `BIOS` subfolder inside it (for example `Games\PS2\BIOS`), and AFK Echo copies them to DuckStation, PCSX2 and RetroArch cores when you launch.

Click **Refresh** after adding or removing emulators, games or BIOS files, and AFK Echo rescans everything.

When AFK Echo starts (and whenever you switch back to it), it checks that your emulators and games are still on disk and updates the tiles to match.

**Game folders:** when you download an emulator, AFK Echo makes a folder inside Games for each system it plays (for example Games\PlayStation 2), so you have a ready place to put your games. Folders you already have are left alone.

**Emulators from their own websites:** some emulators (Project64, WinUAE and others) can't be downloaded automatically. Pressing Open download page shows step-by-step setup: which file to download, the exact folder in Emulators to unpack it into, anything extra it needs (such as Java, or system files dumped from your own console), and a Check now button. AFK Echo never links to BIOS, key or firmware downloads.

**Game lists:** every system's catalog lists all its known games, including download-only releases (eShop, PSN, Xbox Live Arcade) for Wii U, 3DS, PSP, PS3 and Xbox 360. Bally Astrocade comes from MAME's software list, and PlayStation 4 and N-Gage from Wikipedia's game lists. Each game is labeled PLAY (you have it), FREE (free homebrew AFK Echo can download) or NOT OWNED (a commercial game you don't have a copy of). The label is a small colored corner on the tile (green PLAY, gray NOT OWNED); point at the tile and the corner slides out to show the word. Favorites work the same way: a gold corner at the top right, and pointing at any tile shows + FAVORITE there to click. AFK Echo never checks download or ROM sites.

**More covers (optional):** some systems have no free cover source by game ID (Xbox 360, PS4, DOS and many Xbox games), so their covers come from Wikipedia, the Steam store (for games also sold on PC) and the Microsoft Store (for games also sold for Xbox or PC), which is slower. A game with no box art anywhere shows a gameplay screenshot from its Wikipedia article instead. A few small or Japan-only games have neither, and their tiles stay blank rather than showing a made-up picture. For more and faster covers, make a free account on steamgriddb.com, open Preferences › API, generate an API key, and paste it in Settings › Downloads › SteamGridDB API key. Games without a cover are then looked up again.

**Zipped games:** you can drop a game's .zip, .7z or .rar straight into the Games folder (or a console folder inside it). AFK Echo reads .zip itself; for .7z and .rar it uses 7-Zip if it's installed, otherwise the tar tool built into Windows 10 and 11. PlayStation 3 games also work as an unpacked game folder (the folder holding PS3_GAME) in Games\PlayStation 3. If you have both the folder and its archive, the game is listed once and plays from the folder. AFK Echo looks inside to work out the system, lists it as yours, and unpacks it automatically the first time you press Play (it keeps the last 8 unpacked games in "Data/unpacked"). Arcade and Neo Geo zips stay zipped, because that's how those emulators read them.

## The dashboard

AFK Echo opens on a full-screen console-style dashboard:

- **Main menu** (where AFK Echo opens): big Emulators, Play, Settings and Exit icons.
- **Emulators:** a tile for every system, with its maker and year above its picture. Systems with only early test emulators (Switch 2, PS5, Xbox One / Series) are marked TEST. Click a system without an emulator to download it with a progress bar. Click one that's installed to open its game catalog.
- **Start an emulator on its own:** on a system's game list, the button next to its name opens the emulator without a game (handy for its settings or firmware). If it isn't installed yet, the button offers to install it.
- **Game catalog:** every game for that system, with box art. Games you own say **PLAY**. Free homebrew says **FREE** and downloads with a progress bar. Turn the mouse wheel to flip between pages of games. Covers load several at a time and the next pages load ahead, so flipping is instant. Commercial games you don't own show info and an **Open Games folder** button that opens that system's folder so you can put your own copy in; AFK Echo never downloads those.
- **Play:** a search bar and three views. **Mine** shows every game you have, across all systems. **Favorites** shows the ones you marked as favorites. **All** shows every known game for every system (almost 100,000), with yours first; the first time, AFK Echo downloads the game lists it doesn't have yet, which takes about a minute. Click the star in a game's top right corner to make it a favorite; favorites are listed first.
- **Settings:** language, display, background, folders, updates, downloads, controls, audio, game library and emulator options (including which emulator each system uses). Changes take effect right away. **Folders › Transfer to another copy of AFK Echo** copies your emulators, games, BIOS files, saved pictures, favorites and settings into another AFK Echo folder, such as a newer version you unpacked. It shows the size and free space first, keeps files the other copy has newer versions of unless you choose otherwise, and never moves or removes anything here.

Every screen after the main menu has a **Back** button (top left) that returns to the previous screen, and Esc does the same. There are no panels behind the menus, so the slow, flowing wave background shows on every screen. It pauses when the window is minimised. Click the background and the waves ripple. Pop-ups appear over the current screen with it blurred behind them.

Use the mouse, or the arrow keys, Enter and Esc.

**Language:** the first time AFK Echo starts it asks which language to use (English is selected). Change it any time in Settings > Display > Language. Menus, buttons, settings and pop-ups come in English, Español, Français, Deutsch, Português, Italiano, 日本語, 中文 and 한국어. Game titles, the longer setting descriptions and the "i" guides stay in English.

**Release years:** a game's pop-up shows the year it came out. Most years come from the libretro game database. When a game has no year there, AFK Echo looks it up on Wikipedia and Wikidata the first time you open the pop-up, adds it a moment later, and remembers it. RetroAchievements release dates are used too once you're signed in.

**Trophies:** every game's pop-up has a Trophies button. AFK Echo gets the game's achievements, and which ones you've earned, from [RetroAchievements](https://retroachievements.org) (free). Make an account there, then put your username and Web API key (retroachievements.org > Settings > Keys) in Settings > Trophies, and press Check. Trophies are earned while you play in an emulator signed in to RetroAchievements, for example RetroArch (Settings > Achievements), DuckStation, PCSX2, PPSSPP or Dolphin. A game with no achievements there gets one trophy of its own, "Completed the game", that you tick off yourself. AFK Echo checks your progress when a game starts and again when you close it. When every trophy in a game is earned, its tile gets a gold, sparkling border.

**Game controller:** plug in a controller and move around with it: d-pad or left stick to move, A to open, B to go back, X for the guide, Y to star a game, LB / RB to flip pages, Start for the main menu, and Back / View for Settings. On Windows, Xbox controllers work directly, and PlayStation and other controllers work through Steam or DS4Windows. Linux uses the system's joystick support. Settings > Controller turns it on or off, picks the controller and button layout (Xbox or Nintendo), and has a Check button.

System pictures come from RetroArch's open assets. Box art comes from the libretro-thumbnails project. When it has no picture, AFK Echo looks the game up by its ID in free cover sets: GameTDB (GameCube, Wii, Wii U, DS, 3DS, Switch, PS3), xlenore's PS1 and PS2 covers, and the HexFlow covers for PS Vita, PSP and PS1. As a last resort it uses the picture on the game's Wikipedia page, asking Wikipedia slowly so it doesn't refuse, and for PS3, PS4, PS5, Xbox 360, Switch, Wii U and Vita games also sold on PC, the cover art from the Steam store, then the Microsoft Store's box art. If none of these has a cover, it uses a gameplay screenshot from the game's Wikipedia article.

**Your additions:** Settings › Your additions lets you add a console AFK Echo doesn't list yet (for example one that isn't out), an emulator for any system (AFK Echo downloads it by itself when you give its GitHub repo, otherwise it opens the website and finds the program once you unpack it into the folder it opens), and games that aren't in a system's list yet. "See and remove your additions" lists them, each with a Remove button. They're saved in Data/settings.json and kept when you reset settings.

## How it works

- **Download all emulators:** Settings > Emulators > Download all emulators installs every emulator AFK Echo can download by itself, or just the recommended one per system. It shows how many and the total size first, skips ones you have, shows progress, and can run in the background or stop after the current one.
- **Emulators:** each system lists its emulators. The first one is recommended, and Settings > Emulators picks which one each system uses.
  - **Standalone emulators** download from the project's official release page with one click.
  - **RetroArch cores** install RetroArch the first time, then fetch the core from the official libretro buildbot.
  - **Manual download** emulators are closed source or block automated downloads, so AFK Echo opens the official page and the install folder. Extract the download there and AFK Echo detects it.
- **AFK Echo updates:** on startup, AFK Echo also checks GitHub for a newer version of itself and asks before installing it. Updating replaces only the program files; Games, Emulators and your settings stay, and the old version is kept in `Data/_previous version (safe to delete)`. Turn it off in Settings › Updates.
- **Updates:** on startup, AFK Echo checks every installed emulator and core and offers to update them (or updates them by itself if you turn that on in Settings). Updates keep your settings and saves.
- **Game lists** come from the public libretro database (No-Intro / Redump). Games you own (files or .zip files in your Games folder) can be played. Free homebrew (the Homebrew Hub catalog for Game Boy, GBC, GBA and NES) can be downloaded and is checked for updates on startup.

## Code layout

The program is in the `Data/afkecho` folder:

- `gui.py` starts the window; `dashboard.py` has the screens (home, emulators, a system's games, your games, settings and pop-ups).
- `widgets.py` (tiles, grid, layout), `background.py` (waves and ripples), `artwork.py` (system art and covers on screen) and `theme.py` (colours, fonts, sounds) are what the screens are built from.
- `catalog.py` (systems and emulators), `games.py` (game lists and your files), `installer.py` (downloads, unpacking, launching), `covers.py` (where covers come from) and `net.py` (internet access) do the work behind them.
- `custom.py` merges in what you add under Settings › Your additions. `config.py`, `prefs.py` and `i18n.py` hold settings, the Settings screen and translations; `controller.py`, `trophies.py`, `years.py`, `manual.py`, `help.py` and `menuicons.py` each handle one feature.

## What it won't do

AFK Echo never downloads commercial games or BIOS/firmware files. They are copyrighted, so use backups of games and consoles you own. When an emulator needs a BIOS, its card says so.

## Tips

- **"GitHub rate limit reached":** GitHub allows 60 checks per hour without an account. Add a free GitHub token in Settings.
- **.7z downloads** are unpacked with `py7zr`, which the start script installs. If that isn't available, AFK Echo uses 7-Zip or Windows' built-in `tar`.
- **Mesen on Windows** needs the free .NET 8 Desktop Runtime.
- **If AFK Echo fails to start,** see `Data/afkecho-error.log`.

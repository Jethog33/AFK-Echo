"""Consoles, the recommended emulators for each, and how to find their latest release.

Every emulator is downloaded only from its own official release channel (the
project's GitHub releases, its own website, or the libretro buildbot for
RetroArch cores). Closed-source emulators or sites that block automated
downloads open their official page instead.
"""
import re
import urllib.parse

from . import net
from .config import ARCH, OS


def _c(id, name, maker, year, ext, emulators, hh=None, experimental=None, test=None):
    """test: the system has only early research emulators. Its tile says TEST and this text is shown."""
    return dict(id=id, name=name, maker=maker, year=year, ext=ext, emulators=emulators,
                hh=hh or [], experimental=experimental, test=test)


# ----------------------------------------------------------------------------
# Consoles, sorted by release year. "emulators" is ordered: the first entry is
# the default. "hh" = platform codes on Homebrew Hub (hh.gbdev.io), a catalog
# of freely distributable homebrew games.
# ----------------------------------------------------------------------------
_EXPERIMENTAL = ("No emulator can run commercial games for this console yet. Projects that exist are "
                 "strictly experimental, so AFK Echo has nothing to install here.")
CONSOLES = sorted([
    # --- Nintendo
    _c("nes", "NES / Famicom (and Famicom Disk System)", "Nintendo", 1983,
       [".nes", ".fds", ".unf", ".unif"], ["mesen2", "fceux", "nestopia"], hh=["NES"]),
    _c("snes", "Super Nintendo / Super Famicom", "Nintendo", 1990, [".sfc", ".smc", ".bs"],
       ["bsnes", "snes9x", "mesen2"]),
    _c("n64", "Nintendo 64", "Nintendo", 1996, [".z64", ".n64", ".v64"],
       ["mupen64plus_next", "rmg", "project64"]),
    _c("gc", "GameCube", "Nintendo", 2001, [".iso", ".gcm", ".rvz", ".gcz", ".ciso", ".dol"], ["dolphin"]),
    _c("wii", "Wii", "Nintendo", 2006, [".wbfs", ".rvz", ".iso", ".wad", ".wia"], ["dolphin"]),
    _c("wiiu", "Wii U", "Nintendo", 2012, [".wud", ".wux", ".wua", ".rpx"], ["cemu"]),
    _c("switch", "Nintendo Switch", "Nintendo", 2017, [".nsp", ".xci", ".nro"], ["ryujinx", "eden"]),
    _c("switch2", "Nintendo Switch 2", "Nintendo", 2025, [".xci", ".nsp", ".nro"], ["eglantine"],
       test="Test: Eglantine is a very early Switch 2 emulator. A few games run (its developers name Mario Kart "
            "World), many don't start yet, and new builds come out almost every day."),
    _c("gb", "Game Boy & Game Boy Color", "Nintendo", 1989, [".gb", ".gbc", ".sgb"],
       ["sameboy", "mgba", "bgb"], hh=["GB", "GBC"]),
    _c("gba", "Game Boy Advance", "Nintendo", 2001, [".gba"], ["mgba"], hh=["GBA"]),
    _c("vb", "Virtual Boy", "Nintendo", 1995, [".vb", ".vboy"], ["beetle_vb"]),
    _c("nds", "Nintendo DS / DSi", "Nintendo", 2004, [".nds", ".dsi"], ["melonds", "desmume"]),
    _c("3ds", "Nintendo 3DS", "Nintendo", 2011, [".3ds", ".cci", ".cxi", ".3dsx", ".cia"], ["azahar"]),
    _c("pokemini", "Pokémon Mini", "Nintendo", 2001, [".min"], ["pokemini"]),
    _c("gw", "Game & Watch", "Nintendo", 1980, [".zip", ".7z", ".mgw"], ["mame"]),
    # --- Sony
    _c("ps1", "PlayStation", "Sony", 1994, [".cue", ".chd", ".pbp", ".m3u", ".ecm", ".img", ".iso"],
       ["duckstation", "beetle_psx"]),
    _c("ps2", "PlayStation 2", "Sony", 2000, [".iso", ".chd", ".cso", ".gz", ".bin"], ["pcsx2"]),
    _c("ps3", "PlayStation 3", "Sony", 2006, [".iso", ".pkg", ".bin"], ["rpcs3"]),
    _c("ps4", "PlayStation 4", "Sony", 2013, [".bin", ".pkg"], ["shadps4"]),
    _c("psp", "PlayStation Portable (PSP)", "Sony", 2004, [".iso", ".cso", ".pbp", ".chd", ".elf"], ["ppsspp"]),
    _c("vita", "PlayStation Vita", "Sony", 2011, [".vpk"], ["vita3k"]),
    _c("ps5", "PlayStation 5", "Sony", 2020, [".bin"], ["kyty"],
       test="Test: Kyty is an early research emulator. It starts only a handful of PS5 games, usually with "
            "glitches, and most games won't run at all yet."),
    # --- Sega
    _c("sg1000", "SG-1000", "Sega", 1983, [".sg", ".bin"], ["genesis_plus_gx"]),
    _c("sms", "Master System", "Sega", 1985, [".sms", ".bin"], ["genesis_plus_gx", "emulicious"]),
    _c("genesis", "Genesis / Mega Drive", "Sega", 1988, [".md", ".gen", ".smd", ".bin"],
       ["genesis_plus_gx", "blastem"]),
    _c("segacd", "Sega CD & Sega 32X", "Sega", 1991, [".cue", ".chd", ".iso", ".32x", ".bin"],
       ["genesis_plus_gx", "picodrive", "ares"]),
    _c("saturn", "Sega Saturn", "Sega", 1994, [".cue", ".chd", ".ccd", ".mds", ".iso"],
       ["beetle_saturn", "ymir", "kronos"]),
    _c("dreamcast", "Sega Dreamcast", "Sega", 1998, [".gdi", ".cdi", ".chd", ".cue"], ["flycast", "redream"]),
    _c("gg", "Game Gear", "Sega", 1990, [".gg"], ["genesis_plus_gx", "emulicious"]),
    _c("pico", "Sega Pico", "Sega", 1993, [".md", ".bin"], ["picodrive"]),
    # --- Microsoft
    _c("xbox", "Original Xbox", "Microsoft", 2001, [".iso", ".xiso"], ["xemu"]),
    _c("x360", "Xbox 360", "Microsoft", 2005, [".iso", ".xex", ".zar", ".god"], ["xenia_canary", "xenia"]),
    _c("xboxone", "Xbox One / Xbox Series X|S", "Microsoft", 2013, ["microsoftgame.config"], ["xcl", "xsemu", "windurango"],
       test="Test: XCL is a very new compatibility layer for Xbox Series X|S games. Its developers list four "
            "games that play (Minecraft Preview, Unicorn Overlord, Fortnite and XDefiant); most others don't "
            "start yet. It needs a recent graphics card with mesh shaders and your own unpacked game files."),
    # --- Mobile and other
    _c("j2me", "J2ME (Java phone games)", "Mobile", 2002, [".jar", ".jad"], ["freej2me"]),
    _c("nex", "Nex Playground", "Nex", 2023, [], [],
       experimental="Nex Playground has no emulator yet. Its tile is here so it's ready when one appears."),
    # --- Atari
    _c("a2600", "Atari 2600", "Atari", 1977, [".a26", ".bin"], ["stella"]),
    _c("a5200", "Atari 5200", "Atari", 1982, [".a52", ".bin", ".car"], ["atari800", "altirra"]),
    _c("a7800", "Atari 7800", "Atari", 1986, [".a78", ".bin"], ["prosystem", "a7800"]),
    _c("jaguar", "Atari Jaguar & Jaguar CD", "Atari", 1993, [".j64", ".jag", ".cue", ".cdi", ".rom"], ["bigpemu"]),
    _c("lynx", "Atari Lynx", "Atari", 1989, [".lnx", ".o"], ["handy", "beetle_lynx"]),
    # --- NEC, SNK & Bandai
    _c("pce", "TurboGrafx-16 / PC Engine (CD, SuperGrafx)", "NEC", 1987,
       [".pce", ".sgx", ".cue", ".chd", ".ccd"], ["beetle_pce", "ares"]),
    _c("pcfx", "PC-FX", "NEC", 1994, [".cue", ".chd", ".ccd"], ["beetle_pcfx"]),
    _c("neogeo", "Neo Geo AES / MVS & Neo Geo CD", "SNK", 1990, [".zip", ".7z", ".chd", ".cue"],
       ["fbneo", "mame", "neocd"]),
    _c("ngp", "Neo Geo Pocket & Pocket Color", "SNK", 1998, [".ngp", ".ngc"], ["beetle_ngp", "ares"]),
    _c("wswan", "WonderSwan & WonderSwan Color", "Bandai", 1999, [".ws", ".wsc", ".pc2"],
       ["beetle_wswan", "ares"]),
    # --- Classic consoles
    _c("odyssey", "Magnavox Odyssey / Odyssey² (Videopac)", "Magnavox", 1978, [".bin", ".o2"], ["o2em"]),
    _c("channelf", "Fairchild Channel F", "Fairchild", 1976, [".bin", ".chf"], ["freechaf", "mame"]),
    _c("intv", "Mattel Intellivision", "Mattel", 1979, [".int", ".bin", ".rom"], ["freeintv", "jzintv"]),
    _c("coleco", "ColecoVision", "Coleco", 1982, [".col", ".rom", ".bin"], ["bluemsx", "colem", "gearcoleco"]),
    _c("vectrex", "GCE Vectrex", "GCE", 1982, [".vec", ".bin", ".gam"], ["vecx", "parajve"]),
    _c("astrocade", "Bally Astrocade", "Bally", 1977, [".bin", ".zip"], ["mame"]),
    _c("3do", "3DO Interactive Multiplayer", "3DO", 1993, [".iso", ".cue", ".chd"], ["opera"]),
    _c("cdi", "Philips CD-i", "Philips", 1991, [".chd", ".cue", ".iso", ".bin"], ["opencdi", "same_cdi", "mame"]),
    _c("gx4000", "Amstrad GX4000", "Amstrad", 1990, [".cpr", ".dsk", ".cdt"], ["caprice32", "mame"]),
    _c("cd32", "Commodore CDTV & Amiga CD32", "Commodore", 1991, [".cue", ".chd", ".iso", ".lha"],
       ["puae", "winuae"]),
    _c("handhelds", "Watara Supervision / Mega Duck / Gamate", "Various", 1992, [".sv", ".bin", ".zip"],
       ["mame", "sameduck"]),
    _c("ngage", "Nokia N-Gage", "Nokia", 2003, [".n-gage", ".ngage", ".sis", ".sisx"], ["eka2l1"]),
    # --- Arcade and computers
    _c("arcade", "Arcade Systems (CPS, Naomi, Model 2/3, Type X, LaserDisc...)", "Arcade", 1978,
       [".zip", ".7z", ".chd"], ["mame", "fbneo", "flycast", "supermodel", "teknoparrot"]),
    _c("c64", "Commodore 64 / VIC-20 / Amiga", "Commodore", 1982,
       [".d64", ".t64", ".prg", ".crt", ".tap", ".adf", ".ipf", ".hdf", ".lha"], ["vice", "winuae"]),
    _c("msx", "MSX / MSX2", "MSX", 1983, [".rom", ".mx1", ".mx2", ".dsk", ".cas"], ["openmsx", "bluemsx"]),
    _c("zx", "ZX Spectrum / Amstrad CPC / BBC Micro", "Home computers", 1982,
       [".tzx", ".tap", ".z80", ".sna", ".dsk", ".cdt", ".ssd", ".dsd", ".uef"], ["fuse", "caprice32", "beebem"]),
    _c("japanpc", "Sharp X68000 / NEC PC-88 & PC-98 / FM Towns", "Japanese computers", 1981,
       [".dim", ".xdf", ".hdm", ".d88", ".fdi", ".hdi", ".cue"], ["px68k", "np2kai", "tsugaru"]),
    _c("dos", "MS-DOS & Classic Windows", "PC", 1981, [".exe", ".com", ".bat", ".conf", ".iso", ".img"],
       ["dosbox_x", "scummvm", "86box"]),
], key=lambda c: (c["year"], c["name"]))
CONSOLE_BY_ID = {c["id"]: c for c in CONSOLES}

# Other names people use for console folders (Games/<name>).
FOLDER_ALIASES = {
    "nes": ["NES", "Famicom", "FDS"], "snes": ["SNES", "Super Nintendo", "Super Famicom", "SFC"],
    "n64": ["N64"], "gc": ["GameCube", "GC", "NGC", "Nintendo GameCube"], "wiiu": ["Wii U", "WiiU"],
    "switch": ["Switch", "NSW", "Nintendo Switch"],
    "switch2": ["Switch 2", "Switch2", "NS2", "NSW2"], "j2me": ["J2ME", "Java", "Java ME", "Mobile"],
    "nex": ["Nex", "NEX Playground", "Playground"], "gb": ["GB", "GBC", "Game Boy", "Game Boy Color", "Gameboy"],
    "gba": ["GBA", "Gameboy Advance"], "nds": ["NDS", "DS", "Nintendo DS"], "3ds": ["3DS"],
    "vb": ["VB"], "gw": ["Game and Watch", "G&W"],
    "ps1": ["PS1", "PSX", "PSOne", "PlayStation 1"], "ps2": ["PS2"], "ps3": ["PS3"], "ps4": ["PS4"],
    "psp": ["PSP"], "vita": ["Vita", "PS Vita", "PSV"], "genesis": ["Genesis", "Mega Drive", "MegaDrive", "MD"],
    "sms": ["SMS", "Master System"], "gg": ["GG", "Game Gear"], "segacd": ["Sega CD", "Mega CD", "32X", "Sega 32X"],
    "saturn": ["Saturn"], "dreamcast": ["Dreamcast", "DC"], "xbox": ["Xbox"], "x360": ["Xbox 360", "X360"],
    "a2600": ["2600", "Atari"], "a5200": ["5200"], "a7800": ["7800"], "jaguar": ["Jaguar"], "lynx": ["Lynx"],
    "pce": ["PC Engine", "PCE", "TurboGrafx", "TurboGrafx-16", "TG16"], "pcfx": ["PCFX"],
    "neogeo": ["Neo Geo", "NeoGeo", "Neo Geo CD"], "ngp": ["NGP", "NGPC", "Neo Geo Pocket"],
    "wswan": ["WonderSwan", "WS", "WSC"], "odyssey": ["Odyssey", "Odyssey2", "Videopac"],
    "channelf": ["Channel F"], "intv": ["Intellivision"], "coleco": ["ColecoVision", "Coleco"],
    "vectrex": ["Vectrex"], "astrocade": ["Astrocade"], "3do": ["3DO"], "cdi": ["CD-i", "CDi"],
    "gx4000": ["GX4000"], "cd32": ["CD32", "CDTV"], "handhelds": ["Supervision", "Mega Duck", "Gamate"],
    "ngage": ["N-Gage", "NGage"], "pokemini": ["Pokemon Mini"], "arcade": ["Arcade", "MAME", "FBNeo"],
    "c64": ["C64", "Commodore 64", "Amiga", "VIC-20"], "msx": ["MSX", "MSX2"],
    "zx": ["ZX Spectrum", "Spectrum", "Amstrad CPC", "CPC", "BBC Micro"],
    "japanpc": ["X68000", "PC-98", "PC98", "PC-88", "FM Towns"], "dos": ["DOS", "MS-DOS", "PC"],
}


def console_folder_keys(console_id):
    """Normalized folder names that mean this console."""
    c = CONSOLE_BY_ID[console_id]
    names = [c["name"], c["id"]] + FOLDER_ALIASES.get(console_id, [])
    base = c["name"].split(" (")[0]
    names += [p for p in re.split(r" / | & ", base)]
    from .config import folder_name
    names.append(folder_name(c["name"]))
    return {re.sub(r"[^a-z0-9]+", "", n.lower().replace("&", "and")) for n in names if n}


# Game lists come from the public libretro-database (No-Intro / Redump / libretro
# DAT files): titles and info only, never game files.
_NI, _RD, _DAT, _TOSEC = "metadat/no-intro", "metadat/redump", "dat", "metadat/tosec"
# Each part is (folder, list name) in the libretro database, with a third item "digital" for download-only
# releases (add-ons, updates and re-releases are left out). Systems the database doesn't cover use
# ("mame", software list) from MAME's own lists, or ("wiki", page) for a Wikipedia list of the system's games.
GAME_DATABASES = {
    "nes": [(_NI, "Nintendo - Nintendo Entertainment System"), (_NI, "Nintendo - Family Computer Disk System")],
    "snes": [(_NI, "Nintendo - Super Nintendo Entertainment System")],
    "n64": [(_NI, "Nintendo - Nintendo 64")],
    "gc": [(_RD, "Nintendo - GameCube")],
    "wii": [(_RD, "Nintendo - Wii")],
    "wiiu": [(_DAT, "Nintendo - Wii U"), (_NI, "Nintendo - Wii U (Digital)", "digital")],
    "switch": [(_DAT, "Nintendo - Nintendo Switch")],
    "gb": [(_NI, "Nintendo - Game Boy"), (_NI, "Nintendo - Game Boy Color")],
    "gba": [(_NI, "Nintendo - Game Boy Advance")],
    "vb": [(_NI, "Nintendo - Virtual Boy")],
    "nds": [(_NI, "Nintendo - Nintendo DS"), (_NI, "Nintendo - Nintendo DSi")],
    "3ds": [(_NI, "Nintendo - Nintendo 3DS"), (_NI, "Nintendo - Nintendo 3DS (Digital)", "digital")],
    "pokemini": [(_NI, "Nintendo - Pokemon Mini")],
    "gw": [(_DAT, "Handheld Electronic Game")],
    "ps1": [(_RD, "Sony - PlayStation")],
    "ps2": [(_RD, "Sony - PlayStation 2")],
    "ps3": [(_RD, "Sony - PlayStation 3"), (_NI, "Sony - PlayStation 3 (PSN)", "digital")],
    "switch2": [("wiki", "List of Nintendo Switch 2 games")],
    "xboxone": [("wiki", "List of Xbox Series X and Series S games"), ("wiki", "List of Xbox One games (A–L)"),
                ("wiki", "List of Xbox One games (M–Z)"), ("wiki", "List of Xbox One games")],
    "ps4": [("wiki", "List of PlayStation 4 games (A–L)"), ("wiki", "List of PlayStation 4 games (M–Z)")],
    "ps5": [("wiki", "List of PlayStation 5 games (A–L)"), ("wiki", "List of PlayStation 5 games (M–Z)"),
            ("wiki", "List of PlayStation 5 games")],
    "psp": [(_RD, "Sony - PlayStation Portable"), (_NI, "Sony - PlayStation Portable (PSN)", "digital")],
    "vita": [(_NI, "Sony - PlayStation Vita")],
    "sg1000": [(_NI, "Sega - SG-1000")],
    "sms": [(_NI, "Sega - Master System - Mark III")],
    "genesis": [(_NI, "Sega - Mega Drive - Genesis")],
    "segacd": [(_RD, "Sega - Mega-CD - Sega CD"), (_NI, "Sega - 32X")],
    "saturn": [(_RD, "Sega - Saturn")],
    "dreamcast": [(_RD, "Sega - Dreamcast")],
    "gg": [(_NI, "Sega - Game Gear")],
    "pico": [(_NI, "Sega - PICO")],
    "xbox": [(_RD, "Microsoft - Xbox")],
    "x360": [(_RD, "Microsoft - Xbox 360"), (_NI, "Microsoft - Xbox 360 (Digital)", "digital")],
    "a2600": [(_NI, "Atari - 2600")],
    "a5200": [(_NI, "Atari - 5200")],
    "a7800": [(_NI, "Atari - 7800")],
    "jaguar": [(_NI, "Atari - Jaguar"), (_RD, "Atari - Jaguar CD")],
    "lynx": [(_NI, "Atari - Lynx")],
    "pce": [(_NI, "NEC - PC Engine - TurboGrafx 16"), (_NI, "NEC - PC Engine SuperGrafx"),
            (_RD, "NEC - PC Engine CD - TurboGrafx-CD")],
    "pcfx": [(_RD, "NEC - PC-FX")],
    "neogeo": [(_DAT, "SNK - Neo Geo"), (_RD, "SNK - Neo Geo CD")],
    "ngp": [(_NI, "SNK - Neo Geo Pocket"), (_NI, "SNK - Neo Geo Pocket Color")],
    "wswan": [(_NI, "Bandai - WonderSwan"), (_NI, "Bandai - WonderSwan Color")],
    "odyssey": [(_NI, "Magnavox - Odyssey2")],
    "channelf": [(_NI, "Fairchild - Channel F")],
    "intv": [(_NI, "Mattel - Intellivision")],
    "coleco": [(_NI, "Coleco - ColecoVision")],
    "vectrex": [(_NI, "GCE - Vectrex")],
    "3do": [(_RD, "The 3DO Company - 3DO")],
    "astrocade": [("mame", "astrocde")],
    "ngage": [("wiki", "List of N-Gage games")],
    "cdi": [(_RD, "Philips - CD-i")],
    "j2me": [(_NI, "Mobile - J2ME")],
    "gx4000": [(_TOSEC, "Amstrad - GX4000")],
    "cd32": [(_RD, "Commodore - CD32"), (_RD, "Commodore - CDTV")],
    "handhelds": [(_NI, "Watara - Supervision")],
    "arcade": [("metadat/fbneo-split", "FBNeo - Arcade Games")],
    "c64": [(_NI, "Commodore - 64"), (_NI, "Commodore - VIC-20"), (_NI, "Commodore - Amiga")],
    "msx": [(_NI, "Microsoft - MSX"), (_NI, "Microsoft - MSX2")],
    "zx": [(_NI, "Sinclair - ZX Spectrum +3"), (_DAT, "Amstrad - CPC")],
    "japanpc": [(_TOSEC, "Sharp - X68000"), (_RD, "NEC - PC-98"), (_RD, "Fujitsu - FM Towns")],
    "dos": [(_DAT, "DOS")],
}

# Box-art library names for systems whose game list isn't from the libretro database.
THUMB_SYSTEM = {"astrocade": "Bally - Astrocade", "ngage": "Nokia - N-Gage", "ps4": "Sony - PlayStation 4"}


def art_systems(cid):
    """Names of the system in the box-art library (download-only lists share the main system's art)."""
    names = [p[1] for p in GAME_DATABASES.get(cid, []) if p[0] not in ("mame", "wiki") and len(p) == 2]
    if cid in THUMB_SYSTEM:
        names.append(THUMB_SYSTEM[cid])
    return names


# Order of the maker groups in the console list; consoles inside a group are
# sorted by release year.
MAKER_ORDER = ["Nintendo", "Sony", "Sega", "Microsoft", "Atari", "NEC", "SNK", "Bandai", "Magnavox",
               "Fairchild", "Mattel", "Coleco", "GCE", "Bally", "3DO", "Philips", "Amstrad", "Commodore",
               "Various", "Nokia", "Mobile", "Nex", "Arcade", "MSX", "Home computers", "Japanese computers", "PC"]


def makers_in_order():
    present = []
    for c in CONSOLES:
        if c["maker"] not in present:
            present.append(c["maker"])
    rank = {m: i for i, m in enumerate(MAKER_ORDER)}
    return sorted(present, key=lambda m: rank.get(m, len(MAKER_ORDER)))


# ----------------------------------------------------------------------------
# Emulators.
#   source: "github"  -> repo (str, or dict per OS), optional prefer/exclude regex
#           "scrape"  -> official download page + regex per OS (group 1 = version)
#           "retroarch" -> RetroArch itself, from the libretro buildbot
#           "core"    -> a libretro core run inside RetroArch (installs RetroArch too)
#           "page"    -> closed source or blocks automated downloads: opens the page
#   exe:     glob hints (lowercase, * wildcard) for the main executable, per OS
#   args:    how to pass a game: list where "{rom}" is replaced (and "{dir}" by the game's folder)
# ----------------------------------------------------------------------------
def _core(name, core, desc, site="https://www.retroarch.com/"):
    return dict(name=name, site=site, desc=desc + " Runs inside RetroArch; AFK Echo sets that up for you.",
                source="core", core=core)


def _page(name, page, desc, note=None, exe=None, site=None, **kw):
    d = dict(name=name, site=site or page, page=page, desc=desc, source="page", exe=exe or {},
             note=note or "This emulator has no automatic download (closed source or the site blocks it), "
                          "so AFK Echo opens the official page. Extract it into the folder AFK Echo opens "
                          "and it will be detected.")
    d.update(kw)
    return d


def _gh(name, repo, desc, site=None, exe=None, **kw):
    r = repo if isinstance(repo, str) else next(iter(repo.values()))
    d = dict(name=name, site=site or f"https://github.com/{r}", desc=desc, source="github", repo=repo,
             exe=exe or {})
    d.update(kw)
    return d


EMULATORS = {
    # ---------------- standalone, automatic downloads
    "mesen2": _gh("Mesen", "SourMesen/Mesen2",
                  "Highly accurate multi-system emulator: NES, SNES, Game Boy, GBA, PC Engine, Master System.",
                  site="https://www.mesen.ca/",
                  exe={"windows": ["mesen.exe"], "linux": ["mesen*"], "mac": ["mesen.app"]},
                  note="Needs the free .NET 8 Desktop Runtime on Windows."),
    "fceux": _gh("FCEUX", "TASEmulators/fceux", "Popular NES emulator with great debugging and TAS tools.",
                 site="https://fceux.com/", prefer=r"win64\.zip$", exclude=r"win32",
                 exe={"windows": ["fceux64.exe", "fceux.exe"]}),
    "bsnes": _gh("bsnes", {"windows": "bsnes-emu/bsnes"}, "Cycle-accurate Super Nintendo emulator.",
                 exe={"windows": ["bsnes.exe"], "linux": ["bsnes*"], "mac": ["bsnes.app"]}),
    "snes9x": _gh("Snes9x", "snes9xgit/snes9x", "Fast, lightweight Super Nintendo emulator.",
                  site="https://www.snes9x.com/", exclude=r"win32\.zip$|-win32-x86|libretro",
                  exe={"windows": ["snes9x-x64.exe", "snes9x.exe"], "mac": ["snes9x.app"]}),
    "rmg": _gh("RMG (Rosalie's Mupen GUI)", "Rosalie241/RMG", "Modern, easy Nintendo 64 emulator built on mupen64plus.",
               prefer=r"portable", exe={"windows": ["rmg.exe"], "linux": ["rmg*.appimage"]}),
    "ares": _gh("ares", "ares-emulator/ares",
                "Accuracy-focused multi-system emulator: Sega CD/32X, PC Engine, Neo Geo Pocket, WonderSwan and more.",
                site="https://ares-emu.net/", exclude=r"pdb|symbols|libretro",
                exe={"windows": ["ares.exe"], "mac": ["ares.app"]}),
    "dolphin": dict(name="Dolphin", site="https://dolphin-emu.org/",
                    desc="The GameCube and Wii emulator.",
                    source="scrape", page="https://dolphin-emu.org/download/",
                    patterns={
                        "windows": r"https://dl\.dolphin-emu\.org/releases/([^/\"']+)/dolphin-[^\"'/]*-x64\.7z",
                        "mac": r"https://dl\.dolphin-emu\.org/releases/([^/\"']+)/dolphin-[^\"'/]*-universal\.dmg",
                        "linux": r"https://dl\.dolphin-emu\.org/releases/([^/\"']+)/dolphin-[^\"'/]*-x64\.AppImage",
                    },
                    # Used if the page can't be read: the release listed on dolphin-emu.org/download.
                    fallback={
                        "windows": ("2609b", "https://dl.dolphin-emu.org/releases/2609b/dolphin-2609b-x64.7z"),
                        "mac": ("2609b", "https://dl.dolphin-emu.org/releases/2609b/dolphin-2609b-universal.dmg"),
                        "linux": ("2609b", "https://dl.dolphin-emu.org/releases/2609b/dolphin-2609b-x64.AppImage"),
                    },
                    exe={"windows": ["dolphin.exe"], "linux": ["dolphin*.appimage"], "mac": ["dolphin.app"]},
                    args=["-e", "{rom}"]),
    "cemu": _gh("Cemu", "cemu-project/Cemu", "Wii U emulator.", site="https://cemu.info/",
                exe={"windows": ["cemu.exe"], "linux": ["cemu*.appimage"], "mac": ["cemu.app"]},
                args=["-g", "{rom}"]),
    "sameboy": _gh("SameBoy", {"windows": "LIJI32/SameBoy", "mac": "LIJI32/SameBoy"}, "Extremely accurate Game Boy and Game Boy Color emulator.",
                   site="https://sameboy.github.io/", exclude=r"libretro|ios",
                   prefer={"windows": r"winsdl", "mac": r"cocoa"},
                   exe={"windows": ["sameboy.exe"], "mac": ["sameboy.app"], "linux": ["sameboy"]}),
    "mgba": _gh("mGBA", "mgba-emu/mgba", "Fast, accurate Game Boy, Game Boy Color and Game Boy Advance emulator.",
                site="https://mgba.io/", exclude=r"installer|ubuntu|debian|\.deb",
                exe={"windows": ["mgba.exe"], "linux": ["mgba*.appimage"], "mac": ["mgba.app"]}),
    "melonds": _gh("melonDS", "melonDS-emu/melonDS", "Nintendo DS emulator with local wifi and DSi support.",
                   site="https://melonds.kuribo64.net/",
                   exe={"windows": ["melonds.exe"], "linux": ["melonds*.appimage", "melonds"], "mac": ["melonds.app"]},
                   note="Some games need DS BIOS/firmware dumped from your own console."),
    "desmume": _gh("DeSmuME", "TASEmulators/desmume", "Long-standing Nintendo DS emulator.",
                   site="https://desmume.org/", exe={"windows": ["desmume*.exe"], "mac": ["desmume.app"]}),
    "azahar": _gh("Azahar", "azahar-emu/azahar", "Nintendo 3DS emulator (continuation of Citra).",
                  site="https://azahar-emu.org/", prefer=r"msvc|universal",
                  exclude=r"libretro|room|installer|android|unified-source",
                  exe={"windows": ["azahar.exe", "azahar-qt.exe"], "linux": ["azahar*.appimage"], "mac": ["azahar.app"]}),
    "duckstation": _gh("DuckStation", "stenzek/duckstation", "Fast, accurate PlayStation emulator.",
                       site="https://www.duckstation.org/", exclude=r"sse2|installer|symbols",
                       exe={"windows": ["duckstation-qt*.exe"], "linux": ["duckstation*.appimage"],
                            "mac": ["duckstation.app"]},
                       note="Needs a PS1 BIOS dumped from your own console."),
    "pcsx2": _gh("PCSX2", "PCSX2/pcsx2", "The PlayStation 2 emulator.", site="https://pcsx2.net/",
                 exclude=r"symbols|flatpak",
                 exe={"windows": ["pcsx2-qt.exe", "pcsx2*.exe"], "linux": ["pcsx2*.appimage"], "mac": ["pcsx2*.app"]},
                 note="Needs a PS2 BIOS dumped from your own console."),
    "rpcs3": _gh("RPCS3", {"windows": "RPCS3/rpcs3-binaries-win", "linux": "RPCS3/rpcs3-binaries-linux",
                           "mac": "RPCS3/rpcs3-binaries-mac"},
                 "PlayStation 3 emulator.", site="https://rpcs3.net/",
                 exe={"windows": ["rpcs3.exe"], "linux": ["rpcs3*.appimage"], "mac": ["rpcs3.app"]},
                 note="Install the PS3 system software from Sony's site via File > Install Firmware."),
    "kyty": _gh("Kyty", "InoriRus/Kyty",
                "Early research emulator for PS4 and PS5 (Test). Very few games start.",
                exe={"windows": ["fc_script.exe", "kyty*.exe"]},
                note="Kyty starts a game from its unpacked folder (the one with eboot.bin). It is a research "
                     "project: expect most games not to work."),
    "shadps4": _gh("shadPS4", "shadps4-emu/shadPS4",
                   "PlayStation 4 emulator in active development: many 2D and several 3D games are playable, "
                   "but compatibility is incomplete.", site="https://shadps4.net/", prefer=r"sdl",
                   exclude=r"ubuntu",
                   note="Start PS4 games from AFK Echo's game list: the emulator itself has no menu.",
                   exe={"windows": ["shadps4*.exe"], "linux": ["shadps4*.appimage", "shadps4"], "mac": ["shadps4.app"]},
                   args=["-g", "{rom}"]),
    "ppsspp": dict(name="PPSSPP", site="https://www.ppsspp.org/",
                   desc="The PSP emulator.", source="scrape", page="https://www.ppsspp.org/download/",
                   patterns={
                       "windows": r"/files/(\d+_\d+(?:_\d+)?)/ppsspp_win\.zip",
                       "mac": r"/files/(\d+_\d+(?:_\d+)?)/PPSSPP_macOS\.dmg",
                   },
                   base="https://www.ppsspp.org",
                   exe={"windows": ["ppssppwindows64.exe", "ppssppwindows.exe"], "linux": ["ppsspp*"],
                        "mac": ["ppsspp*.app"]}),
    "vita3k": _gh("Vita3K", "Vita3K/Vita3K",
                  "PS Vita emulator; supports a large part of the library but is still in active development.",
                  site="https://vita3k.org/", prefer=r"windows-latest|x86_64\.appimage|macos-latest",
                  exe={"windows": ["vita3k.exe"], "linux": ["vita3k*.appimage"], "mac": ["vita3k.app"]}, args=[]),
    "ymir": _gh("Ymir", "StrikerX3/Ymir", "New, accuracy-focused Sega Saturn emulator.", prefer=r"avx2",
                exe={"windows": ["ymir*.exe"], "linux": ["ymir*.appimage", "ymir*"], "mac": ["ymir*.app"]}),
    "flycast": _gh("Flycast", "flyinghead/flycast", "Sega Dreamcast, Naomi and Atomiswave emulator.",
                   exclude=r"libretro",
                   exe={"windows": ["flycast*.exe"], "linux": ["flycast*.appimage"], "mac": ["flycast.app"]}),
    "xemu": _gh("xemu", "xemu-project/xemu", "Original Xbox emulator.", site="https://xemu.app/",
                prefer=r"xemu-win-x86_64-release|x86_64\.appimage|macos-universal\.zip",
                exclude=r"dbg|pdb|unsigned",
                exe={"windows": ["xemu.exe"], "linux": ["xemu*.appimage"], "mac": ["xemu.app"]},
                args=["-dvd_path", "{rom}"],
                note="Needs Xbox BIOS/MCPX/HDD files from your own console."),
    "xenia_canary": _gh("Xenia Canary", "xenia-canary/xenia-canary-releases",
                        "Xbox 360 emulator, Canary builds (newest features, best compatibility).",
                        site="https://xenia.jp/", exe={"windows": ["xenia_canary.exe", "xenia*.exe"], "linux": ["xenia*"]}),
    "xenia": _gh("Xenia", {"windows": "xenia-project/release-builds-windows"}, "Xbox 360 emulator, main builds.",
                 site="https://xenia.jp/", exe={"windows": ["xenia.exe"]}),
    "stella": _gh("Stella", "stella-emu/stella", "Atari 2600 emulator.", site="https://stella-emu.github.io/",
                  exclude=r"src|\.deb", exe={"windows": ["stella.exe"], "mac": ["stella.app"]}),
    "mame": _gh("MAME", {"windows": "mamedev/mame"}, "Multi-arcade and multi-system emulator.",
                site="https://www.mamedev.org/",
                prefer=r"b_x64\.exe$", exclude=r"lx\.zip|\d+s\.exe$|arm64|src|source|symbols", sfx=True,
                exe={"windows": ["mame.exe"]}, args="mame",
                note="On Linux and macOS install MAME from your package manager."),
    "eka2l1": _gh("EKA2L1", "EKA2L1/EKA2L1", "Symbian OS / Nokia N-Gage emulator.",
                  exclude=r"android|apk",
                  exe={"windows": ["eka2l1*.exe"], "linux": ["eka2l1*.appimage", "eka2l1*"], "mac": ["eka2l1*.app"]}),
    "openmsx": _gh("openMSX", "openMSX/openMSX", "The MSX emulator that aims for perfection.",
                   site="https://openmsx.org/", exclude=r"msi|pdb", exe={"windows": ["openmsx.exe"], "mac": ["openmsx.app"]},
                   note="Real MSX system ROMs are optional; openMSX includes free C-BIOS ROMs."),
    "dosbox_x": _gh("DOSBox-X", "joncampbell123/dosbox-x", "DOS and classic Windows 3.x/9x emulator.",
                    site="https://dosbox-x.com/", prefer=r"vsbuild-win64|win64", exclude=r"arm|xp|win32|mingw-win32|sdl1",
                    exe={"windows": ["dosbox-x.exe"], "mac": ["dosbox-x.app"]}),
    "86box": _gh("86Box", "86Box/86Box", "Low-level emulator of classic IBM PCs for DOS and old Windows.",
                 site="https://86box.net/", exe={"windows": ["86box.exe"], "linux": ["86box*.appimage"], "mac": ["86box.app"]},
                 note="Needs the free 86Box ROM set from github.com/86Box/roms in the roms folder."),
    "retroarch": dict(name="RetroArch", site="https://www.retroarch.com/",
                      desc="All-in-one frontend that runs the libretro cores AFK Echo installs.",
                      source="retroarch",
                      exe={"windows": ["retroarch.exe"], "linux": ["retroarch*.appimage", "retroarch"],
                           "mac": ["retroarch*.app"]},
                      args="retroarch"),

    # ---------------- RetroArch cores
    "nestopia": _core("Nestopia", "nestopia_libretro", "Accurate NES / Famicom Disk System emulator."),
    "mupen64plus_next": _core("Mupen64Plus-Next", "mupen64plus_next_libretro",
                              "Fast, compatible Nintendo 64 emulator."),
    "beetle_vb": _core("Mednafen (Beetle VB)", "mednafen_vb_libretro", "Virtual Boy emulator."),
    "pokemini": _core("PokeMini", "pokemini_libretro", "Pokémon Mini emulator."),
    "beetle_psx": _core("Mednafen (Beetle PSX)", "mednafen_psx_hw_libretro",
                        "Very accurate PlayStation emulator. Needs a PS1 BIOS from your own console."),
    "genesis_plus_gx": _core("Genesis Plus GX", "genesis_plus_gx_libretro",
                             "Accurate Sega 8/16-bit emulator: SG-1000, Master System, Game Gear, Genesis, Sega CD."),
    "picodrive": _core("PicoDrive", "picodrive_libretro", "Fast Sega emulator covering Genesis, Sega CD, 32X and Pico."),
    "beetle_saturn": _core("Mednafen (Beetle Saturn)", "mednafen_saturn_libretro",
                           "Accurate Sega Saturn emulator. Needs a Saturn BIOS from your own console."),
    "kronos": _core("Kronos", "kronos_libretro", "Sega Saturn and ST-V emulator with hardware rendering."),
    "atari800": _core("Atari800", "atari800_libretro", "Atari 8-bit computer and 5200 emulator."),
    "prosystem": _core("ProSystem", "prosystem_libretro", "Atari 7800 emulator."),
    "handy": _core("Handy", "handy_libretro", "Atari Lynx emulator."),
    "beetle_lynx": _core("Mednafen (Beetle Lynx)", "mednafen_lynx_libretro", "Atari Lynx emulator."),
    "beetle_pce": _core("Mednafen (Beetle PCE)", "mednafen_pce_libretro",
                        "Accurate PC Engine, PC Engine CD and SuperGrafx emulator."),
    "beetle_pcfx": _core("Mednafen (Beetle PC-FX)", "mednafen_pcfx_libretro", "NEC PC-FX emulator."),
    "fbneo": _core("FinalBurn Neo", "fbneo_libretro", "Arcade emulator: Neo Geo, CPS-1/2/3 and many more."),
    "neocd": _core("NeoCD", "neocd_libretro", "Neo Geo CD emulator."),
    "beetle_ngp": _core("Mednafen (Beetle NeoPop)", "mednafen_ngp_libretro", "Neo Geo Pocket / Color emulator."),
    "beetle_wswan": _core("Mednafen (Beetle Cygne)", "mednafen_wswan_libretro", "WonderSwan / Color emulator."),
    "o2em": _core("O2EM", "o2em_libretro", "Magnavox Odyssey² / Videopac emulator."),
    "freechaf": _core("FreeChaF", "freechaf_libretro", "Fairchild Channel F emulator."),
    "freeintv": _core("FreeIntv", "freeintv_libretro", "Mattel Intellivision emulator."),
    "bluemsx": _core("blueMSX", "bluemsx_libretro", "MSX, MSX2 and ColecoVision emulator."),
    "gearcoleco": _core("Gearcoleco", "gearcoleco_libretro", "ColecoVision emulator."),
    "vecx": _core("VecX", "vecx_libretro", "GCE Vectrex emulator."),
    "opera": _core("Opera", "opera_libretro", "3DO Interactive Multiplayer emulator."),
    "opencdi": _gh("OpenCDi", {"windows": "sigsantilio/opencdi"},
                   "Standalone Philips CD-i emulator, including Digital Video Cartridge (MPEG) games.",
                   prefer=r"windows", exclude=r"libretro|android",
                   exe={"windows": ["opencdi*.exe"]},
                   note="Needs the CD-i BIOS (cdi220b.rom, and vmpega.rom for video games) from your own "
                        "player, in Games/Philips CD-i/BIOS."),
    "freej2me": _gh("FreeJ2ME-Plus", "TASEmulators/freej2me-plus",
                    "J2ME (Java phone) game emulator.", prefer=r"^freej2me\.jar$", exclude=r"-lr\.jar|libretro",
                    exe={"windows": ["freej2me.jar"], "linux": ["freej2me.jar"], "mac": ["freej2me.jar"]},
                    args=["{uri}"], note="Needs Java. If games don't start, install Java from java.com first."),
    "same_cdi": _core("SAME_CDI", "same_cdi_libretro", "Philips CD-i emulator based on MAME."),
    "caprice32": _core("Caprice32", "cap32_libretro", "Amstrad CPC and GX4000 emulator."),
    "puae": _core("PUAE", "puae_libretro", "Amiga, CDTV and CD32 emulator."),
    "sameduck": _core("SameDuck", "sameduck_libretro", "Mega Duck emulator."),
    "vice": _core("VICE", "vice_x64_libretro", "Commodore 64 emulator (the VICE x64 core)."),
    "fuse": _core("Fuse", "fuse_libretro", "ZX Spectrum emulator."),
    "px68k": _core("PX68k", "px68k_libretro", "Sharp X68000 emulator."),
    "np2kai": _core("Neko Project II", "np2kai_libretro", "NEC PC-98 emulator (Neko Project II kai)."),

    # ---------------- official page only
    "project64": _page("Project64", "https://www.pj64-emu.com/download/project64-latest",
                       "Classic Windows Nintendo 64 emulator.", site="https://www.pj64-emu.com/",
                       exe={"windows": ["project64.exe"]}),
    "ryujinx": dict(name="Ryujinx (Ryubing)", site="https://ryujinx.app/", page="https://ryujinx.app/download",
                    desc="Community-maintained continuation of the Ryujinx Switch emulator.", source="ryubing",
                    repo="Ryubing/Stable-Releases", prefer={"windows": r"win_x64\.zip$", "linux": r"x64\.appimage$|linux_x64\.tar\.gz$",
                            "mac": r"macos_universal"},
                    exclude=r"headless",
                    exe={"windows": ["ryujinx.exe"], "linux": ["ryujinx*"], "mac": ["ryujinx.app"]},
                    note="Needs the keys (prod.keys) and firmware from your own Switch."),
    "eglantine": _gh("Eglantine", "Eglantine-Community/Eglantine",
                     "Open-source Nintendo Switch 2 emulator built on Eden (Test). Very experimental.",
                     site="https://eglantine-emu.org/", prerelease=r"^daily-", exclude=r"-pgo",
                     exe={"windows": ["eglantine*.exe"], "linux": ["eglantine*.appimage"],
                          "mac": ["eglantine.app"]},
                     args=["-g", "{rom}"],
                     note="Needs the keys and firmware from your own Switch 2. Eglantine only publishes "
                          "test builds, so AFK Echo installs the newest daily build."),
    "xsemu": _page("XSEmu", "https://github.com/zortos293/XSEmu",
                   "Xbox Series X|S title runner built on XCL, with its own graphics translation (Test).",
                   exe={"windows": ["xcl.exe", "xsemu*.exe"]}, args=["run", "{dir}"],
                   note="XSEmu publishes no ready-made download: it is built from its source code with Rust "
                        "(see its README), which makes xcl.exe. Copy that into the folder AFK Echo opens. Only "
                        "download it from its GitHub page."),
    "windurango": _page("WinDurango", "https://github.com/WinDurango/WinDurango",
                        "Xbox One compatibility layer for Windows (Test). Sonic Mania, LIMBO and early Minecraft: "
                        "Xbox One Edition are playable.",
                        exe={"windows": ["*.dll"]}, uwp=True,
                        note="WinDurango is a set of files you copy into each game, which you then register "
                             "with Windows and start from the Start menu, so AFK Echo can't start these games "
                             "itself. Its README has the steps."),
    "xcl": _page("XCL", "https://github.com/xcl-dev/xcl",
                 "Open-source Xbox Series X|S compatibility layer for Windows (Test). Runs a game's own code "
                 "and replaces the console's system libraries, like Wine does.",
                 exe={"windows": ["xcl.exe"]}, args=["run", "{dir}"],
                 note="XCL publishes no ready-made download yet: it is built from its source code with Rust "
                      "(see Building in its README). Copy the built xcl.exe into the folder AFK Echo opens and it "
                      "will be detected. Games are your own unpacked game folders (the folder with "
                      "MicrosoftGame.config) in Games/Xbox One - Xbox Series X-S."),
    "eden": _page("Eden", "https://eden-emu.dev/", "Switch emulator forked from yuzu.",
                  exe={"windows": ["eden.exe"], "linux": ["eden*.appimage"]}),
    "bgb": _page("BGB", "https://bgb.bircd.org/", "Accurate Game Boy / Color emulator with a great debugger (freeware).",
                 exe={"windows": ["bgb64.exe", "bgb.exe"]}),
    "emulicious": _page("Emulicious", "https://emulicious.net/downloads/",
                        "Accurate Master System, Game Gear and Game Boy emulator (freeware, needs Java).",
                        exe={"windows": ["emulicious.exe"]}),
    "blastem": _page("BlastEm", "https://www.retrodev.com/blastem/", "Highly accurate Genesis / Mega Drive emulator.",
                     exe={"windows": ["blastem.exe"], "linux": ["blastem"]}),
    "redream": _page("Redream", "https://redream.io/download", "Easy-to-use Dreamcast emulator (freeware).",
                     exe={"windows": ["redream.exe"], "linux": ["redream"], "mac": ["redream.app"]}),
    "altirra": _page("Altirra", "https://www.virtualdub.org/altirra.html",
                     "Highly accurate Atari 8-bit and 5200 emulator for Windows.",
                     exe={"windows": ["altirra64.exe", "altirra.exe"]}),
    "a7800": _page("a7800", "https://7800.8bitdev.org/index.php/A7800_Emulator",
                   "Accurate Atari 7800 emulator based on MAME.", exe={"windows": ["a7800.exe"]}),
    "bigpemu": dict(name="BigPEmu", site="https://www.richwhitehouse.com/jaguar/",
                    desc="Atari Jaguar and Jaguar CD emulator with near-100% compatibility (freeware).",
                    source="scrape", page="https://www.richwhitehouse.com/jaguar/index.php?content=download",
                    patterns={
                        "windows": r"(?:https?://www\.richwhitehouse\.com/jaguar/)?builds/BigPEmu_v(\d+)\.zip",
                        "linux": r"(?:https?://www\.richwhitehouse\.com/jaguar/)?builds/BigPEmu_Linux64_v(\d+)\.tar\.gz",
                    },
                    version_dot=1,   # "1221" is version 1.221
                    fallback={
                        "windows": ("1221", "https://www.richwhitehouse.com/jaguar/builds/BigPEmu_v1221.zip"),
                        "linux": ("1221", "https://www.richwhitehouse.com/jaguar/builds/BigPEmu_Linux64_v1221.tar.gz"),
                    },
                    exe={"windows": ["bigpemu.exe"], "linux": ["bigpemu"]}),
    "jzintv": _page("jzIntv", "http://spatula-city.org/~im14u2c/intv/", "Mattel Intellivision emulator.",
                    exe={"windows": ["jzintv.exe"]},
                    note="Needs Intellivision system ROMs (EXEC/GROM) from your own hardware. AFK Echo opens the "
                         "official page; extract jzIntv into the folder AFK Echo opens."),
    "colem": _page("ColEm", "https://fms.komkon.org/ColEm/", "ColecoVision emulator.", exe={"windows": ["colem.exe"]}),
    "parajve": _page("ParaJVE", "http://www.vectrex.fr/ParaJVE/", "Vectrex emulator with overlays (Java).",
                     exe={"windows": ["parajve.exe"]}),
    "winuae": _page("WinUAE", "https://www.winuae.net/download/",
                    "The most complete Amiga emulator, including CDTV and CD32 (Windows).",
                    exe={"windows": ["winuae64.exe", "winuae.exe"]},
                    note="Needs Kickstart ROMs from your own Amiga (or a licensed Amiga Forever pack)."),
    "supermodel": _page("Supermodel", "https://www.supermodel3.com/Download.html", "Sega Model 3 arcade emulator.",
                        exe={"windows": ["supermodel.exe"]}),
    "teknoparrot": _page("TeknoParrot", "https://teknoparrot.com/en/Download",
                         "Runs PC-based arcade games (Taito Type X, Sega Lindbergh, etc.).",
                         exe={"windows": ["teknoparrotui.exe"]}),
    "beebem": _page("BeebEm", "https://www.mkw.me.uk/beebem/", "BBC Micro emulator.", exe={"windows": ["beebem.exe"]}),
    "tsugaru": _page("Tsugaru", "https://github.com/captainys/TOWNSEMU/releases", "Fujitsu FM Towns emulator.",
                     exe={"windows": ["tsugaru*.exe"]},
                     note="Needs FM Towns system ROMs from your own machine."),
    "scummvm": _page("ScummVM", "https://www.scummvm.org/downloads/",
                     "Runs classic point-and-click adventure games, many of them free to download.",
                     exe={"windows": ["scummvm.exe"], "mac": ["scummvm.app"]}),
}

ROLLING_TAGS = {"latest", "continuous", "nightly", "preview"}


class Release:
    def __init__(self, version, url, filename, version_key=None, page=None, size=0):
        self.size = size or 0             # download size in bytes, 0 if unknown
        self.version = version            # human readable
        self.url = url                    # direct download (None => page only)
        self.filename = filename
        self.version_key = version_key or version  # what we compare for updates
        self.page = page


class NoDownload(Exception):
    """No automatic download for this OS; .page holds the page to open instead."""

    def __init__(self, msg, page):
        super().__init__(msg)
        self.page = page


# ---------------------------------------------------------------------------
# Asset picking for GitHub releases
# ---------------------------------------------------------------------------
_OS_TOKENS = {
    "windows": re.compile(r"windows|win64|win32|(^|[^a-z])win([^a-z]|$)|msvc|mingw"),
    "linux": re.compile(r"linux|appimage|ubuntu"),
    "mac": re.compile(r"mac|osx|darwin|\.dmg$|apple"),
}
_BAD = re.compile(r"symbols|\.pdb|(^|[^a-z])dbg([^a-z]|$)|debug|source|\.sha\d*|\.sig$|\.asc$|\.zsync$|"
                  r"android|\.apk$|\.aab$|(^|[^a-z])ios([^a-z]|$)|tvos|\.deb$|\.rpm$|\.flatpak|"
                  r"dockerimage|\.txt$|\.json$|\.md5$|-src\.|_src\.")
_ARM = re.compile(r"arm64|aarch64|armhf|armv7|(^|[^a-z])arm([^a-z]|$)")
_EXT_SCORE = {
    "windows": [(".zip", 30), (".7z", 25), (".exe", 5), (".jar", 2)],
    "linux": [(".appimage", 40), (".tar.gz", 15), (".tar.xz", 15), (".zip", 12), (".7z", 10), (".jar", 2)],
    "mac": [(".zip", 30), (".dmg", 28), (".tar.xz", 20), (".tar.gz", 20), (".jar", 2)],
}


def score_asset(name, os_name=OS, arch=ARCH, prefer=None, exclude=None):
    n = name.lower()
    if isinstance(prefer, dict):
        prefer = prefer.get(os_name)
    if isinstance(exclude, dict):
        exclude = exclude.get(os_name)
    if _BAD.search(n):
        return None
    if exclude and re.search(exclude, n):
        return None
    matches = {o for o, rx in _OS_TOKENS.items() if rx.search(n)}
    if matches and os_name not in matches:
        return None
    is_arm = bool(_ARM.search(n))
    fat = "universal" in n or ("x86_64" in n and "arm64" in n)
    if is_arm and arch != "arm64" and not (os_name == "mac" and fat):
        return None
    ext_score = None
    for ext, s in _EXT_SCORE[os_name]:
        if n.endswith(ext):
            ext_score = s
            break
    if ext_score is None:
        return None
    score = ext_score + (20 if os_name in matches else 0)
    if re.search(r"x64|x86_64|amd64|win64|64", n):
        score += 5
    if arch == "arm64" and is_arm:
        score += 8
    if re.search(r"setup|installer", n):
        score -= 15
    if "universal" in n:
        score += 3
    if prefer and re.search(prefer, n):
        score += 50
    return score


def pick_asset(assets, os_name=OS, arch=ARCH, prefer=None, exclude=None):
    best, best_score = None, None
    for a in assets:
        s = score_asset(a["name"], os_name, arch, prefer, exclude)
        if s is not None and (best_score is None or s > best_score):
            best, best_score = a, s
    return best


def _github_release(emu):
    repo = emu["repo"]
    if isinstance(repo, dict):
        repo = repo.get(OS)
        if not repo:
            raise NoDownload(f"No {OS} build published.", emu["site"])
    page = f"https://github.com/{repo}/releases/latest"
    if emu.get("prerelease"):
        data, asset, page = _newest_test_release(emu, repo)
    else:
        data = net.get_json(f"https://api.github.com/repos/{repo}/releases/latest", max_age=1200)
        asset = pick_asset(data.get("assets", []), prefer=emu.get("prefer"), exclude=emu.get("exclude"))
    tag = data.get("tag_name") or data.get("name") or "?"
    if not asset:
        raise NoDownload(f"The latest release ({tag}) has no download for your system.", page)
    stamp = asset.get("updated_at") or data.get("published_at") or ""
    version = tag
    if tag.lower() in ROLLING_TAGS or tag.startswith("build-"):
        version = f"{tag} ({stamp[:10]})" if stamp else tag
    return Release(version, asset["browser_download_url"], asset["name"],
                   version_key=f"{tag}|{asset['name']}|{stamp}", page=page, size=asset.get("size") or 0)


def _newest_test_release(emu, repo):
    """For projects that only publish pre-releases (no "latest" release): the newest release whose tag
    matches emu["prerelease"] (a regex, e.g. daily builds) and has a download for this system, otherwise the
    newest release of any kind that has one."""
    page = f"https://github.com/{repo}/releases"
    rels = [r for r in net.get_json(f"https://api.github.com/repos/{repo}/releases?per_page=20", max_age=1200)
            if not r.get("draft")]
    wanted = re.compile(emu["prerelease"])
    for group in ([r for r in rels if wanted.search(r.get("tag_name") or "")], rels):
        for rel in group:
            asset = pick_asset(rel.get("assets", []), prefer=emu.get("prefer"), exclude=emu.get("exclude"))
            if asset:
                return rel, asset, page
    return (rels[0] if rels else {}), None, page


def _ryubing_release(emu):
    """Ryujinx (Ryubing): the official release list on its own GitLab (git.ryujinx.app), then the
    official download page, then its older GitHub homes. Each failure is written to afkecho.log."""
    import sys
    page = emu.get("page") or emu["site"]
    problems = []

    def pick(assets):
        assets = [a for a in assets if a.get("browser_download_url")]
        return pick_asset(assets, prefer=emu.get("prefer"), exclude=emu.get("exclude"))

    def gitlab_assets(rel):
        if isinstance(rel.get("assets"), list):                # Forgejo / Gitea style
            return rel["assets"]
        links = ((rel.get("assets") or {}).get("links")) or []
        return [dict(name=a.get("name") or (a.get("url") or "").rsplit("/", 1)[-1],
                     browser_download_url=a.get("direct_asset_url") or a.get("url")) for a in links]

    # The download page names the GitLab project it reads releases from (its number); ask that one first.
    html = ""
    try:
        html = net.get_text(page, timeout=30)
    except Exception as e:                           # noqa: BLE001
        problems.append(f"{page}: {e}")
    ids = list(dict.fromkeys(re.findall(r"api/v4/projects/(\d+)", html) + ["1"]))
    gl = "https://git.ryujinx.app/api/v4/projects/"
    urls = [gl + f"{i}/releases/permalink/latest" for i in ids] + \
           [gl + "ryubing%2Fryujinx/releases/permalink/latest", gl + f"{ids[0]}/releases?per_page=5",
            "https://git.ryujinx.app/api/v1/repos/ryubing/ryujinx/releases/latest",
            "https://git.ryujinx.app/api/v1/repos/Ryubing/Ryujinx/releases/latest"]
    for url in urls:
        try:
            data = net.get_json(url, max_age=1200)
            for rel in (data if isinstance(data, list) else [data]):
                if not isinstance(rel, dict) or rel.get("upcoming_release"):
                    continue
                asset = pick(gitlab_assets(rel))
                if asset:
                    tag = rel.get("tag_name") or rel.get("name") or "?"
                    return Release(tag, asset["browser_download_url"], asset["name"],
                                   version_key=f"{tag}|{asset['name']}", page=page)
            problems.append(f"{url}: no download for this system in the answer")
        except Exception as e:                       # noqa: BLE001 - logged, then the next source
            problems.append(f"{url}: {e}")
    # The official download page may link the files directly.
    try:
        if not html:
            raise net.NetError("page not loaded")
        links = set(re.findall(r'href="([^"]+\.(?:zip|tar\.gz|AppImage|dmg))"', html, re.I))
        assets = [dict(name=urllib.parse.unquote(u.rsplit("/", 1)[-1]), browser_download_url=urllib.parse.urljoin(page, u))
                  for u in links]
        asset = pick(assets)
        if asset:
            m = re.search(r"(\d+\.\d+\.\d+)", asset["name"])
            tag = m.group(1) if m else "latest"
            return Release(tag, asset["browser_download_url"], asset["name"], version_key=f"{tag}|{asset['name']}",
                           page=page)
        problems.append(f"{page}: no download link found on the page "
                        f"(page saved to cache/ryujinx-download.html, {len(html)} characters)")
        try:
            import os
            if net._cache:
                with open(os.path.join(net._cache.folder, "ryujinx-download.html"), "w",
                          encoding="utf-8") as f:
                    f.write(html)
        except Exception:                            # noqa: BLE001
            pass
    except Exception as e:                           # noqa: BLE001
        problems.append(f"{page}: {e}")
    for repo in ("Ryubing/Stable-Releases", "Ryubing/Ryujinx"):
        try:
            return _github_release(dict(emu, repo=repo, site=page))
        except Exception as e:                       # noqa: BLE001
            problems.append(f"github {repo}: {e}")
    print("Ryujinx download sources failed:\n  " + "\n  ".join(problems), file=sys.stderr)
    raise NoDownload("Couldn't reach Ryujinx's download servers right now.", page)


def _scrape_release(emu):
    pat = emu.get("patterns", {}).get(OS)
    if not pat:
        raise NoDownload(f"No automatic {OS} download; opening the official page.", emu["page"])
    fallback = emu.get("fallback", {}).get(OS)
    try:
        html = net.get_cached_page(emu["page"], max_age=1200)
        m = re.search(pat, html)
    except net.NetError:
        m = None
    if m:
        url = m.group(0)
        if url.startswith("/") and emu.get("base"):
            url = emu["base"] + url
        url = urllib.parse.urljoin(emu["page"], url)
        version = m.group(1).replace("_", ".")
    elif fallback:
        # The page couldn't be read (some sites block programs) - use the last known release.
        version, url = fallback
    else:
        raise NoDownload("Could not find the download link on the official page.", emu["page"])
    if emu.get("version_dot") and version.isdigit():
        version = version[:emu["version_dot"]] + "." + version[emu["version_dot"]:]
    return Release(version, url, url.rsplit("/", 1)[-1], page=emu["page"])


_RA_PATHS = {
    "windows": ("windows/x86_64/RetroArch.7z", "windows/x86_64/latest"),
    "linux": ("linux/x86_64/RetroArch.7z", "linux/x86_64/latest"),
}
RA_BUILDBOT = "https://buildbot.libretro.com"


def _retroarch_release(emu):
    if OS not in _RA_PATHS:
        raise NoDownload("Opening the RetroArch download page.", "https://www.retroarch.com/?page=platforms")
    html = net.get_cached_page(f"{RA_BUILDBOT}/stable/", max_age=1200)
    versions = set(re.findall(r"(\d+\.\d+\.\d+)/", html))
    if not versions:
        raise NoDownload("Could not read the RetroArch release list.", "https://www.retroarch.com/?page=platforms")
    v = max(versions, key=lambda s: tuple(int(x) for x in s.split(".")))
    url = f"{RA_BUILDBOT}/stable/{v}/{_RA_PATHS[OS][0]}"
    return Release(v, url, "RetroArch.7z", page="https://www.retroarch.com/?page=platforms")


def retroarch_core_url(core):
    if OS not in _RA_PATHS:
        return None
    ext = ".dll" if OS == "windows" else ".so"
    return f"{RA_BUILDBOT}/nightly/{_RA_PATHS[OS][1]}/{core}{ext}.zip"


def _core_release(emu):
    url = retroarch_core_url(emu["core"])
    if not url:
        raise NoDownload("RetroArch cores install automatically on Windows and Linux only. "
                         "Opening the RetroArch download page.", "https://www.retroarch.com/?page=platforms")
    stamp = net.last_modified(url) or "unknown"
    return Release(f"nightly {stamp[:16]}", url, url.rsplit("/", 1)[-1], version_key=stamp,
                   page="https://www.retroarch.com/", size=net.content_length(url))


def latest_release(emu_id):
    """Return a Release for this OS, or raise NoDownload / net.NetError."""
    emu = EMULATORS[emu_id]
    src = emu["source"]
    if src == "github":
        return _github_release(emu)
    if src == "scrape":
        return _scrape_release(emu)
    if src == "retroarch":
        return _retroarch_release(emu)
    if src == "core":
        return _core_release(emu)
    if src == "ryubing":
        return _ryubing_release(emu)
    raise NoDownload(emu.get("note") or "Opening the official download page.", emu.get("page") or emu["site"])


def consoles_for_emulator(emu_id):
    return [c for c in CONSOLES if emu_id in c["emulators"]]

<p align="center">
  <img src="Data/assets/afkecho-256.png" width="128" alt="AFK Echo logo">
</p>

<h1 align="center">AFK Echo</h1>

<p align="center">
  <b>All your console emulators in one window.</b><br>
  Install emulators with one click, see every game for every system with its cover art, and play from one place.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-1.0.0-4c8bf5" alt="Version 1.0.0">
  <img src="https://img.shields.io/badge/python-3.9%2B-3776ab" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-6e7781" alt="Windows, macOS, Linux">
  <img src="https://img.shields.io/badge/systems-63-2ea44f" alt="63 systems">
  <img src="https://img.shields.io/badge/license-MIT-yellow" alt="MIT license">
</p>

<p align="center">
  <a href="../../releases/latest"><b>Download</b></a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="docs/GUIDE.md">User guide</a> ·
  <a href="#supported-systems">Supported systems</a> ·
  <a href="#credits">Credits</a>
</p>

<p align="center">
  <img src="docs/screenshots/menu.png" width="70%" alt="AFK Echo main menu">
</p>

## Features

- **63 systems** from Atari to Switch 2, with one-click emulator download, setup and updates from official sources.
- **Every game for every system** with cover art, tagged PLAY, FREE or NOT OWNED, plus one searchable list of your games and favorites.
- **RetroAchievements trophies**, controller support and 9 languages.
- **Settings** to pick each system's emulator, add your own consoles, emulators and games, and transfer everything to a newer copy.
- **Legal by design:** never downloads commercial games, BIOS or firmware. Use backups of what you own.

<p align="center">
  <img src="docs/screenshots/emulators.png" width="49%" alt="Emulators screen">
  <img src="docs/screenshots/games.png" width="49%" alt="A system's games with covers">
</p>

## Quick start

1. Download **AFK-Echo.zip** from the [latest release](../../releases/latest) and extract it.
2. **Windows:** double-click **Start AFK Echo (Windows)**. It can install Python for you.
   **macOS / Linux:** run `sh "Start AFK Echo (Mac and Linux).sh"` (needs Python 3.9+ with Tk).
3. Open **Emulators**, pick a system and click **Download & install**.
4. Put your own game backups in that system's folder inside **Games**, then click **Play**.

The [user guide](docs/GUIDE.md) covers folders, covers, trophies, controllers, settings and troubleshooting.

## Supported systems

*Test* means only an early emulator exists: few games run yet.

| System | Emulators (first is the default) |
|---|---|
| Game & Watch | MAME |
| NES / Famicom (and Famicom Disk System) | Mesen, FCEUX, Nestopia (RetroArch core) |
| Game Boy & Game Boy Color | SameBoy, mGBA, BGB (official page) |
| Super Nintendo / Super Famicom | bsnes, Snes9x, Mesen |
| Virtual Boy | Mednafen (Beetle VB) (RetroArch core) |
| Nintendo 64 | Mupen64Plus-Next (RetroArch core), RMG (Rosalie's Mupen GUI), Project64 (official page) |
| Game Boy Advance | mGBA |
| GameCube | Dolphin |
| Pokémon Mini | PokeMini (RetroArch core) |
| Nintendo DS / DSi | melonDS, DeSmuME |
| Wii | Dolphin |
| Nintendo 3DS | Azahar |
| Wii U | Cemu |
| Nintendo Switch | Ryujinx (Ryubing), Eden (official page) |
| Nintendo Switch 2 | Eglantine · *Test* |
| PlayStation | DuckStation, Mednafen (Beetle PSX) (RetroArch core) |
| PlayStation 2 | PCSX2 |
| PlayStation Portable (PSP) | PPSSPP |
| PlayStation 3 | RPCS3 |
| PlayStation Vita | Vita3K |
| PlayStation 4 | shadPS4 |
| PlayStation 5 | Kyty · *Test* |
| SG-1000 | Genesis Plus GX (RetroArch core) |
| Master System | Genesis Plus GX (RetroArch core), Emulicious (official page) |
| Genesis / Mega Drive | Genesis Plus GX (RetroArch core), BlastEm (official page) |
| Game Gear | Genesis Plus GX (RetroArch core), Emulicious (official page) |
| Sega CD & Sega 32X | Genesis Plus GX (RetroArch core), PicoDrive (RetroArch core), ares |
| Sega Pico | PicoDrive (RetroArch core) |
| Sega Saturn | Mednafen (Beetle Saturn) (RetroArch core), Ymir, Kronos (RetroArch core) |
| Sega Dreamcast | Flycast, Redream (official page) |
| Original Xbox | xemu |
| Xbox 360 | Xenia Canary, Xenia |
| Xbox One / Xbox Series X/S | XCL (official page), XSEmu (official page), WinDurango (official page) · *Test* |
| Atari 2600 | Stella |
| Atari 5200 | Atari800 (RetroArch core), Altirra (official page) |
| Atari 7800 | ProSystem (RetroArch core), a7800 (official page) |
| Atari Lynx | Handy (RetroArch core), Mednafen (Beetle Lynx) (RetroArch core) |
| Atari Jaguar & Jaguar CD | BigPEmu |
| TurboGrafx-16 / PC Engine (CD, SuperGrafx) | Mednafen (Beetle PCE) (RetroArch core), ares |
| PC-FX | Mednafen (Beetle PC-FX) (RetroArch core) |
| Neo Geo AES / MVS & Neo Geo CD | FinalBurn Neo (RetroArch core), MAME, NeoCD (RetroArch core) |
| Neo Geo Pocket & Pocket Color | Mednafen (Beetle NeoPop) (RetroArch core), ares |
| WonderSwan & WonderSwan Color | Mednafen (Beetle Cygne) (RetroArch core), ares |
| Magnavox Odyssey / Odyssey² (Videopac) | O2EM (RetroArch core) |
| Fairchild Channel F | FreeChaF (RetroArch core), MAME |
| Mattel Intellivision | FreeIntv (RetroArch core), jzIntv (official page) |
| ColecoVision | blueMSX (RetroArch core), ColEm (official page), Gearcoleco (RetroArch core) |
| GCE Vectrex | VecX (RetroArch core), ParaJVE (official page) |
| Bally Astrocade | MAME |
| 3DO Interactive Multiplayer | Opera (RetroArch core) |
| Philips CD-i | OpenCDi, SAME_CDI (RetroArch core), MAME |
| Amstrad GX4000 | Caprice32 (RetroArch core), MAME |
| Commodore 64 / VIC-20 / Amiga | VICE (RetroArch core), WinUAE (official page) |
| Commodore CDTV & Amiga CD32 | PUAE (RetroArch core), WinUAE (official page) |
| Watara Supervision / Mega Duck / Gamate | MAME, SameDuck (RetroArch core) |
| Nokia N-Gage | EKA2L1 |
| J2ME (Java phone games) | FreeJ2ME-Plus |
| Nex Playground | No emulator yet |
| Arcade Systems (CPS, Naomi, Model 2/3, Type X, LaserDisc...) | MAME, FinalBurn Neo (RetroArch core), Flycast, Supermodel (official page), TeknoParrot (official page) |
| MSX / MSX2 | openMSX, blueMSX (RetroArch core) |
| ZX Spectrum / Amstrad CPC / BBC Micro | Fuse (RetroArch core), Caprice32 (RetroArch core), BeebEm (official page) |
| Sharp X68000 / NEC PC-88 & PC-98 / FM Towns | PX68k (RetroArch core), Neko Project II (RetroArch core), Tsugaru (official page) |
| MS-DOS & Classic Windows | DOSBox-X, ScummVM (official page), 86Box |

## Credits

AFK Echo is only a launcher: the emulators below, and the people who make them, do the real work. Thank you to all of them. AFK Echo isn't affiliated with any of these projects and only downloads their official releases (or opens their official page). Licenses are as of December 2026; check each project for its current terms.

<details>
<summary><b>Standalone emulators</b></summary>

| Emulator | Developers | License | Project |
|---|---|---|---|
| Mesen | Sour | GPL-3.0 | [GitHub](https://github.com/SourMesen/Mesen2) |
| FCEUX | FCEUX team | GPL-2.0 | [GitHub](https://github.com/TASEmulators/fceux) |
| bsnes | Near and contributors | GPL-3.0 | [GitHub](https://github.com/bsnes-emu/bsnes) |
| Snes9x | Snes9x team | Snes9x license (non-commercial) | [GitHub](https://github.com/snes9xgit/snes9x) |
| RMG (Rosalie's Mupen GUI) | Rosalie241, built on Mupen64Plus | GPL-3.0 | [GitHub](https://github.com/Rosalie241/RMG) |
| ares | ares team, founded by Near | ISC | [GitHub](https://github.com/ares-emulator/ares) |
| Project64 | Zilmar and Project64 team | GPL-2.0 | [Website](https://www.pj64-emu.com/) |
| Dolphin | Dolphin team | GPL-2.0+ | [Website](https://dolphin-emu.org/) |
| Cemu | Cemu team | MPL-2.0 | [GitHub](https://github.com/cemu-project/Cemu) |
| Ryujinx (Ryubing) | Ryubing team, continuing Ryujinx | MIT | [Website](https://ryujinx.app/) |
| Eden | Eden team | See project | [Website](https://eden-emu.dev/) |
| Eglantine | Eglantine community, started by Djihad Mahboubi, built on Eden, yuzu and Sudachi | GPL-3.0 | [Website](https://eglantine-emu.org/) · [GitHub](https://github.com/Eglantine-Community/Eglantine) |
| SameBoy | Lior Halphon | MIT (Expat) | [GitHub](https://github.com/LIJI32/SameBoy) |
| BGB | beware | Freeware | [Website](https://bgb.bircd.org/) |
| Emulicious | Calindro | Freeware | [Website](https://emulicious.net/) |
| mGBA | Vicki Pfau and contributors | MPL-2.0 | [GitHub](https://github.com/mgba-emu/mgba) |
| melonDS | Arisotura and melonDS team | GPL-3.0 | [GitHub](https://github.com/melonDS-emu/melonDS) |
| DeSmuME | DeSmuME team | GPL-2.0 | [GitHub](https://github.com/TASEmulators/desmume) |
| Azahar | Azahar team, continuing Citra | GPL-2.0 | [GitHub](https://github.com/azahar-emu/azahar) |
| DuckStation | Stenzek (Connor McLaughlin) | CC BY-NC-ND 4.0 | [GitHub](https://github.com/stenzek/duckstation) |
| PCSX2 | PCSX2 team | GPL-3.0 | [GitHub](https://github.com/PCSX2/pcsx2) |
| RPCS3 | RPCS3 team | GPL-2.0 | [Website](https://rpcs3.net/) |
| shadPS4 | shadPS4 team | GPL-2.0 | [GitHub](https://github.com/shadps4-emu/shadPS4) |
| Kyty | InoriRus | MIT | [GitHub](https://github.com/InoriRus/Kyty) |
| XCL | XCL developers (xcl-dev) | GPL-2.0 | [GitHub](https://github.com/xcl-dev/xcl) |
| OpenCDi | sigsantilio | MIT | [GitHub](https://github.com/sigsantilio/opencdi) |
| XSEmu | zortos293, built on XCL | GPL-2.0 | [GitHub](https://github.com/zortos293/XSEmu) |
| WinDurango | WinDurango team | LGPL-3.0 | [GitHub](https://github.com/WinDurango/WinDurango) |
| FreeJ2ME-Plus | TASEmulators, from FreeJ2ME by David Richardson | GPL-3.0 | [GitHub](https://github.com/TASEmulators/freej2me-plus) |
| PPSSPP | Henrik Rydgård and contributors | GPL-2.0+ | [Website](https://www.ppsspp.org/) |
| Vita3K | Vita3K team | GPL-2.0 | [GitHub](https://github.com/Vita3K/Vita3K) |
| BlastEm | Michael Pavone | GPL-3.0 | [Website](https://www.retrodev.com/blastem/) |
| Ymir | StrikerX3 | See project | [GitHub](https://github.com/StrikerX3/Ymir) |
| Flycast | flyinghead and contributors | GPL-2.0 | [GitHub](https://github.com/flyinghead/flycast) |
| Redream | Redream team | See project | [Website](https://redream.io/) |
| xemu | xemu team | GPL-2.0 | [GitHub](https://github.com/xemu-project/xemu) |
| Xenia and Xenia Canary | Xenia team and Canary contributors | BSD-3-Clause | [Website](https://xenia.jp/) |
| Stella | Stella team | GPL-2.0 | [GitHub](https://github.com/stella-emu/stella) |
| Altirra | Avery Lee | GPL-2.0 | [Website](https://www.virtualdub.org/altirra.html) |
| a7800 | a7800 developers | See project | [Website](https://7800.8bitdev.org/index.php/A7800_Emulator) |
| BigPEmu | Rich Whitehouse | Freeware | [Website](https://www.richwhitehouse.com/jaguar/) |
| jzIntv | Joe Zbiciak | GPL-2.0 | [Website](http://spatula-city.org/~im14u2c/intv/) |
| ColEm | Marat Fayzullin | See project | [Website](https://fms.komkon.org/ColEm/) |
| ParaJVE | Vectrex.fr | Freeware | [Website](http://www.vectrex.fr/ParaJVE/) |
| MAME | MAMEdev team | GPL-2.0+ | [Website](https://www.mamedev.org/) |
| Supermodel | Bart Trzynadlowski, Ian Curtis and contributors | GPL-3.0 | [Website](https://www.supermodel3.com/) |
| TeknoParrot | TeknoParrot team | See project | [Website](https://teknoparrot.com/) |
| EKA2L1 | EKA2L1 team | GPL-3.0 | [GitHub](https://github.com/EKA2L1/EKA2L1) |
| openMSX | openMSX team | GPL-2.0 | [GitHub](https://github.com/openMSX/openMSX) |
| WinUAE | Toni Wilen | GPL-2.0 | [Website](https://www.winuae.net/) |
| BeebEm | BeebEm developers | See project | [Website](https://www.mkw.me.uk/beebem/) |
| Tsugaru | CaptainYS | See project | [GitHub](https://github.com/captainys/TOWNSEMU) |
| DOSBox-X | Jonathan Campbell and DOSBox-X team | GPL-2.0 | [GitHub](https://github.com/joncampbell123/dosbox-x) |
| 86Box | 86Box team | GPL-2.0 | [GitHub](https://github.com/86Box/86Box) |
| ScummVM | ScummVM team | GPL-3.0 | [Website](https://www.scummvm.org/) |
| RetroArch | Libretro team | GPL-3.0 | [Website](https://www.retroarch.com/) |

</details>

<details>
<summary><b>RetroArch cores</b></summary>

These run inside RetroArch. Each core is a port of an emulator by the people listed here, maintained by the libretro community.

| Core | Original developers | License | Project |
|---|---|---|---|
| Nestopia | Martin Freij, R. Belmont, R. Danbrook and contributors | GPL-2.0 | [GitHub](https://github.com/libretro/nestopia) |
| Mupen64Plus-Next | Mupen64Plus team, libretro contributors | GPL-2.0 | [GitHub](https://github.com/libretro/mupen64plus-libretro-nx) |
| Beetle cores (VB, PSX, Saturn, Lynx, PCE, PC-FX, NeoPop, Cygne) | Mednafen team, libretro contributors | GPL-2.0 | [Mednafen](https://mednafen.github.io/) |
| PokeMini | JustBurn | GPL-3.0 | [GitHub](https://github.com/libretro/PokeMini) |
| Genesis Plus GX | Charles MacDonald, Eke-Eke | Non-commercial | [GitHub](https://github.com/ekeeke/Genesis-Plus-GX) |
| PicoDrive | notaz and contributors | Non-commercial | [GitHub](https://github.com/notaz/picodrive) |
| Kronos | FCare and Yabause contributors | GPL-2.0 | [GitHub](https://github.com/FCare/Kronos) |
| Atari800 | Atari800 team | GPL-2.0 | [Website](https://atari800.github.io/) |
| ProSystem | Greg Stanton | GPL-2.0 | [GitHub](https://github.com/libretro/prosystem-libretro) |
| Handy | K. Wilkins | zlib | [GitHub](https://github.com/libretro/libretro-handy) |
| FinalBurn Neo | FBNeo team | Non-commercial | [GitHub](https://github.com/finalburnneo/FBNeo) |
| NeoCD | Fabrice Martinez | See project | [GitHub](https://github.com/libretro/neocd_libretro) |
| O2EM | Daniel Boris and contributors | See project | [GitHub](https://github.com/libretro/libretro-o2em) |
| FreeChaF | David Richardson and contributors | GPL-3.0 | [GitHub](https://github.com/libretro/FreeChaF) |
| FreeIntv | David Richardson and contributors | GPL-3.0 | [GitHub](https://github.com/libretro/FreeIntv) |
| blueMSX | Daniel Vik and blueMSX team | See project | [GitHub](https://github.com/libretro/blueMSX-libretro) |
| Gearcoleco | Ignacio Sanchez | GPL-3.0 | [GitHub](https://github.com/drhelius/Gearcoleco) |
| VecX | Valavan Manohararajah | See project | [GitHub](https://github.com/libretro/libretro-vecx) |
| Opera | 4DO / FreeDO contributors, Trapexit | See project | [GitHub](https://github.com/libretro/opera-libretro) |
| SAME_CDI | MAMEdev team, libretro contributors | See project | [GitHub](https://github.com/libretro/same_cdi) |
| Caprice32 | Ulrich Doewich and contributors | GPL-2.0 | [GitHub](https://github.com/libretro/libretro-cap32) |
| PUAE | UAE / WinUAE authors, libretro contributors | GPL-2.0 | [GitHub](https://github.com/libretro/libretro-uae) |
| SameDuck | Lior Halphon | MIT (Expat) | [GitHub](https://github.com/LIJI32/SameDuck) |
| VICE | VICE team | GPL-2.0 | [Website](https://vice-emu.sourceforge.io/) |
| Fuse | Philip Kendall and Fuse team | GPL-2.0 | [Website](https://fuse-emulator.sourceforge.net/) |
| PX68k | hissorii, Kenjo and contributors | See project | [GitHub](https://github.com/libretro/px68k-libretro) |
| Neko Project II kai | Yui, AZO and contributors | See project | [GitHub](https://github.com/AZO234/NP2kai) |

</details>

### Other sources

Box art and game lists come from [libretro-thumbnails](https://github.com/libretro-thumbnails) and the [libretro database](https://github.com/libretro/libretro-database), [GameTDB](https://www.gametdb.com/), [xlenore's PS1 and PS2 covers](https://github.com/xlenore), [HexFlow covers](https://github.com/jimbob4000/hexflow-covers), [Wikipedia](https://www.wikipedia.org/), the Steam and Microsoft stores, and optionally [SteamGridDB](https://www.steamgriddb.com/). Trophies come from [RetroAchievements](https://retroachievements.org/), and free homebrew from [Homebrew Hub](https://hh.gbdev.io/). Cover art and game names belong to their publishers.

## License

AFK Echo is released under the [MIT License](LICENSE). Emulators, games, BIOS files and cover art belong to their own authors and are not part of AFK Echo.

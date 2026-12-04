"""Step-by-step setup guides for emulators that have to be downloaded from their own websites.

AFK Echo can't download these itself (closed source, or the site blocks automated downloads), so the
pop-up walks the user through it: which file to pick, where to unpack it, and anything else the
emulator needs. Files that must come from the user's own console are named but never linked."""

# Which file to pick on the official page (Windows) and anything extra the emulator needs.
SETUP = {
    "project64": dict(file="the latest Project64 for Windows. It is an installer (.exe)",
                      extra=["When the installer asks where to install, choose the folder from step 3."]),
    "ryujinx": dict(file="the Windows x64 .zip file",
                    extra=["Ryujinx needs the keys (prod.keys) and firmware from your own Switch. Dump them from "
                           "your console, then in Ryujinx use File > Open Ryujinx Folder for the keys and "
                           "Tools > Install Firmware for the firmware."]),
    "eden": dict(file="the Windows (amd64) download, a .zip or .7z file",
                 extra=["Eden needs the keys (prod.keys) and firmware from your own Switch. Dump them from your "
                        "console; Eden asks for them the first time it starts."]),
    "bgb": dict(file="the 64-bit version (bgb64), a .zip file"),
    "emulicious": dict(file="the Emulicious .zip file",
                       extra=["Emulicious runs on Java. If it doesn't start, install Java from java.com first."]),
    "blastem": dict(file="the Windows .zip file"),
    "redream": dict(file="the Windows .zip file (the free version is fine)"),
    "altirra": dict(file="the latest release .zip file (it holds Altirra64.exe)"),
    "a7800": dict(file="the Windows .zip file"),
    "jzintv": dict(file="the Windows build, a .zip file",
                   extra=["jzIntv needs the Intellivision system ROMs (exec.bin and grom.bin) dumped from your own "
                          "console. Put them in jzIntv's rom folder."]),
    "colem": dict(file="the Windows version, a .zip file",
                  extra=["If ColEm asks for the ColecoVision BIOS (coleco.rom), it has to come from your own console."]),
    "parajve": dict(file="the Windows .zip file",
                    extra=["ParaJVE runs on Java. If it doesn't start, install Java from java.com first."]),
    "winuae": dict(file="the 64-bit .zip file (or the installer, and choose the folder from step 3)",
                   extra=["WinUAE needs Kickstart ROMs from your own Amiga, or from a licensed Amiga Forever pack. "
                          "Pick them in WinUAE under ROM."]),
    "supermodel": dict(file="the Windows 64-bit .zip file"),
    "teknoparrot": dict(file="the TeknoParrot .zip file",
                        extra=["The first time it starts, TeknoParrot may ask to install some Microsoft runtimes. "
                               "Let it, then start it again."]),
    "beebem": dict(file="the Windows version (the .zip file, or the installer and choose the folder from step 3)"),
    "tsugaru": dict(file="the newest release's Windows .zip file",
                    extra=["Tsugaru needs the FM Towns system ROMs dumped from your own machine."]),
    "kyty": dict(file="the newest release's Windows .zip file",
                 extra=["Kyty is a research emulator: it starts only a few games, from their unpacked folder."]),
    "eglantine": dict(file="the newest daily build's eglantine-windows-x86_64.zip file",
                      extra=["Eglantine needs the keys and firmware from your own Switch 2. It is very "
                             "experimental: many games don't start yet."]),
    "xcl": dict(file="the source code (green Code button, Download ZIP). XCL has no ready-made program yet, so "
                     "follow Building in its README (it needs Rust and the Windows SDK) to make "
                     "target\\release\\xcl.exe",
                extra=["Copy xcl.exe from target\\release into the folder from step 3 instead of unpacking a "
                       "download.",
                       "Put each of your own unpacked games in its own folder (the one with MicrosoftGame.config) "
                       "inside Games\\Xbox One - Xbox Series X-S."]),
    "xsemu": dict(file="the source code (green Code button, Download ZIP). XSEmu has no ready-made program, so "
                       "follow its README (it needs Rust) to build target\\release\\xcl.exe",
                  extra=["Copy xcl.exe from target\\release into the folder from step 3. Only download XSEmu from "
                         "its GitHub page: other sites using its name aren't the project."]),
    "windurango": dict(file="the newest WinDurango files from the Actions tab on its GitHub page (a free GitHub "
                            "account is needed to download them)",
                       extra=["Unpack them into the folder from step 3 so AFK Echo knows you have them.",
                              "Then follow Installation in WinDurango's README for each game: copy the files "
                              "into the game's Mount folder, turn on Developer Mode, register the game, and "
                              "start it from the Start menu."]),
    "scummvm": dict(file="the Windows 64-bit .zip file (the portable version, not the installer)"),
}


def file_hint(eid, os_name):
    """What to download, in English, or None to use the general wording."""
    if os_name != "windows":
        return None
    return SETUP.get(eid, {}).get("file")


def extras(eid):
    return list(SETUP.get(eid, {}).get("extra", []))

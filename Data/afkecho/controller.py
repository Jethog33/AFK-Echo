"""Game controller input for moving around AFK Echo, with no extra packages.

Windows: XInput (Xbox controllers, and most others through Steam or DS4Windows).
Linux: the kernel joystick devices (/dev/input/js0 ...).
macOS: not supported (AFK Echo stays keyboard and mouse there).

poll() returns the set of buttons held right now, by name:
up down left right a b x y lb rb start back
"""
import ctypes
import os
import struct
import sys

BUTTONS = ("up", "down", "left", "right", "a", "b", "x", "y", "lb", "rb", "start", "back")
DEADZONES = {"Small": 0.25, "Medium": 0.45, "Large": 0.65}


class _XInputGamepad(ctypes.Structure):
    _fields_ = [("wButtons", ctypes.c_ushort), ("bLeftTrigger", ctypes.c_ubyte),
                ("bRightTrigger", ctypes.c_ubyte), ("sThumbLX", ctypes.c_short), ("sThumbLY", ctypes.c_short),
                ("sThumbRX", ctypes.c_short), ("sThumbRY", ctypes.c_short)]


class _XInputState(ctypes.Structure):
    _fields_ = [("dwPacketNumber", ctypes.c_uint), ("Gamepad", _XInputGamepad)]


_XBITS = {0x0001: "up", 0x0002: "down", 0x0004: "left", 0x0008: "right", 0x0010: "start", 0x0020: "back",
          0x0100: "lb", 0x0200: "rb", 0x1000: "a", 0x2000: "b", 0x4000: "x", 0x8000: "y"}


def _stick(x, y, dead):
    """Turn a stick position (-1..1) into directions."""
    out = set()
    if x <= -dead:
        out.add("left")
    elif x >= dead:
        out.add("right")
    if y <= -dead:
        out.add("down")
    elif y >= dead:
        out.add("up")
    return out


class _XInput:
    def __init__(self):
        self.dll = None
        for name in ("xinput1_4", "xinput1_3", "xinput9_1_0"):
            try:
                self.dll = getattr(ctypes, "windll").LoadLibrary(name)
                break
            except OSError:
                continue
        if self.dll is None:
            raise OSError("XInput is not available")
        self._skip = {}       # pad -> polls to wait before asking an empty slot again (it's slow)

    def poll(self, player, dead):
        pads = [player] if player is not None else [0, 1, 2, 3]
        held, found = set(), []
        for i in pads:
            if self._skip.get(i, 0) > 0:
                self._skip[i] -= 1
                continue
            st = _XInputState()
            if self.dll.XInputGetState(i, ctypes.byref(st)) != 0:
                self._skip[i] = 60          # nothing there: look again in about two seconds
                continue
            found.append(i + 1)
            g = st.Gamepad
            held |= {name for bit, name in _XBITS.items() if g.wButtons & bit}
            held |= _stick(g.sThumbLX / 32768, g.sThumbLY / 32768, dead)
            if g.bLeftTrigger > 120:
                held.add("lb")
            if g.bRightTrigger > 120:
                held.add("rb")
        return held, found


class _LinuxJoystick:
    _EVENT = struct.Struct("IhBB")
    # Common layout of Xbox-style pads with the Linux xpad driver.
    _BTN = {0: "a", 1: "b", 2: "x", 3: "y", 4: "lb", 5: "rb", 6: "back", 7: "start"}

    def __init__(self):
        self.fds = {}
        self.state = {}

    def _open(self):
        for n in range(4):
            if n in self.fds:
                continue
            path = f"/dev/input/js{n}"
            try:
                self.fds[n] = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
                self.state[n] = {"buttons": set(), "axes": {}}
            except OSError:
                pass

    def poll(self, player, dead):
        self._open()
        held, found = set(), []
        for n, fd in list(self.fds.items()):
            if player is not None and n != player:
                continue
            st = self.state[n]
            try:
                while True:
                    data = os.read(fd, self._EVENT.size * 32)
                    if not data:
                        break
                    for off in range(0, len(data) - self._EVENT.size + 1, self._EVENT.size):
                        _t, value, kind, num = self._EVENT.unpack_from(data, off)
                        kind &= ~0x80                     # ignore the "initial state" flag
                        if kind == 1 and num in self._BTN:
                            (st["buttons"].add if value else st["buttons"].discard)(self._BTN[num])
                        elif kind == 2:
                            st["axes"][num] = value / 32767
            except BlockingIOError:
                pass
            except OSError:                                # unplugged
                os.close(fd)
                self.fds.pop(n, None)
                continue
            found.append(n + 1)
            ax = st["axes"]
            held |= st["buttons"]
            held |= _stick(ax.get(0, 0), -ax.get(1, 0), dead)       # left stick (down is positive)
            held |= _stick(ax.get(6, 0), -ax.get(7, 0), 0.5)        # d-pad reported as axes
            if ax.get(2, -1) > 0.3:
                held.add("lb")
            if ax.get(5, -1) > 0.3:
                held.add("rb")
        return held, found


class Gamepad:
    """Reads whichever supported controllers are plugged in."""

    def __init__(self):
        self.backend = None
        self.error = ""
        try:
            if sys.platform.startswith("win"):
                self.backend = _XInput()
            elif sys.platform.startswith("linux"):
                self.backend = _LinuxJoystick()
            else:
                self.error = "Controllers aren't supported on this system yet."
        except Exception as e:  # missing driver DLL etc.
            self.error = str(e)
        self.connected = []

    @property
    def available(self):
        return self.backend is not None

    def poll(self, player=None, deadzone="Medium"):
        """player: None for any controller, or 1-4."""
        if self.backend is None:
            return set()
        try:
            held, self.connected = self.backend.poll(None if player is None else player - 1,
                                                     DEADZONES.get(deadzone, 0.45))
        except Exception:
            held, self.connected = set(), []
        return held

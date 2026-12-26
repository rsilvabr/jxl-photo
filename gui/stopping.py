"""Stop after the current photos, without a console.

At a prompt the scripts are stopped with Ctrl+C: the photos under way finish,
then the summary. The window's children have no console and so no Ctrl+C. The
window makes a named event instead; every script process it starts listens to
it and gives itself the same signal when it is set.
"""
import os
import threading

NAME = "JXLGUI_STOP"                                 # the event's name, in the children's environment


def _k():
    import ctypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    for f in (k.CreateEventW, k.OpenEventW):
        f.restype = ctypes.c_void_p
    k.CreateEventW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
    k.OpenEventW.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_wchar_p]
    k.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k.SetEvent.argtypes = k.CloseHandle.argtypes = [ctypes.c_void_p]
    return k


class Stop:
    """The window's side."""

    def __init__(self, again=False, name=""):
        """again: it can be pressed more than once (pressed())."""
        import secrets
        self.name, self.h, self.k = name or f"Local\\jxl-photo-stop-{secrets.token_hex(12)}", None, None
        if os.name == "nt":
            self.k = _k()
            self.h = self.k.CreateEventW(None, 0 if again else 1, 0, self.name)      # stays set: every child hears it

    def set(self):
        if self.h:
            self.k.SetEvent(self.h)

    def pressed(self, seconds):
        return bool(self.h) and self.k.WaitForSingleObject(self.h, int(seconds * 1000)) == 0

    def close(self):
        h, self.h = self.h, None
        if h:
            self.k.CloseHandle(h)


def press(name):
    """From another window: the button of a routine, by the name in its notes."""
    if os.name != "nt" or not str(name).startswith("Local\\jxl-photo-stop-"):
        return False
    k = _k()
    h = k.OpenEventW(0x0002, 0, name)                # EVENT_MODIFY_STATE
    if not h:
        return False
    k.SetEvent(h)
    k.CloseHandle(h)
    return True


def listen():
    """In a script's process: a thread that waits for the event."""
    name = os.environ.get(NAME)
    if not name or os.name != "nt":
        return
    k = _k()
    h = k.OpenEventW(0x00100000, 0, name)            # SYNCHRONIZE
    if not h:
        return

    def wait():
        import signal
        import sys
        import time
        if k.WaitForSingleObject(h, 0xFFFFFFFF) == 0:
            # Python that is still starting swallows the signal and goes on, and it comes only once: a Stop
            # in the first tenth of a second was lost. So it waits for the script itself, but not for ever.
            end = time.monotonic() + 5
            while not hasattr(sys.modules.get("__main__"), "__file__") and time.monotonic() < end:
                time.sleep(0.005)
            signal.raise_signal(signal.SIGINT)
    threading.Thread(target=wait, daemon=True, name="stop").start()

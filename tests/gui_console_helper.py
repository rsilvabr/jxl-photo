"""For test_gui_package.py: starts a command as Windows itself would, without handing
it any stream, and writes down what came of it.

    python gui_console_helper.py ANSWER.json CONSOLE PRESS WATCH -- COMMAND...

CONSOLE 1: this process has a console of its own (hidden), and what stands in it at
the end is in the answer. 0: there is none, as for a scheduled task; new windows on
the screen are counted, and named. PRESS: how often Ctrl+C is pressed once the folder WATCH
holds a file.
"""
import ctypes
import json
import os
import signal
import subprocess
import sys
import threading
import time
from ctypes import wintypes as w

k, u = ctypes.WinDLL("kernel32"), ctypes.WinDLL("user32")


class Screen(ctypes.Structure):
    _fields_ = [("size", w._COORD), ("at", w._COORD), ("colour", w.WORD), ("seen", w.SMALL_RECT), ("most", w._COORD)]


def screen():
    k.CreateFileW.restype = w.HANDLE
    h = w.HANDLE(k.CreateFileW("CONOUT$", 0xC0000000, 3, None, 3, 0, None))
    k.SetConsoleScreenBufferSize(h, w._COORD(200, 2000))

    def text():
        i, lines = Screen(), []
        k.GetConsoleScreenBufferInfo(h, ctypes.byref(i))
        for y in range(i.at.Y + 1):
            b, n = ctypes.create_unicode_buffer(201), w.DWORD()
            k.ReadConsoleOutputCharacterW(h, b, 200, w._COORD(0, y), ctypes.byref(n))
            lines.append(b.value.rstrip())
        return "\n".join(lines)
    return text


class Key(ctypes.Structure):
    _fields_ = [("kind", w.WORD), ("down", w.BOOL), ("times", w.WORD), ("key", w.WORD), ("scan", w.WORD), ("char", w.WCHAR), ("state", w.DWORD)]


def type_(lines):
    k.CreateFileW.restype = w.HANDLE
    h = w.HANDLE(k.CreateFileW("CONIN$", 0xC0000000, 3, None, 3, 0, None))
    keys = [Key(1, down, 1, 13 if c == "\r" else 0, 0, c, 0) for c in "".join(x + "\r" for x in lines) for down in (1, 0)]
    n = w.DWORD()
    for i in range(0, len(keys), 100):
        some = (Key * len(keys[i:i + 100]))(*keys[i:i + 100])
        k.WriteConsoleInputW(h, some, len(some), ctypes.byref(n))


told = {}                                            # {a window: [title, class, process]}: whose it was, for the test that does not expect it


def windows():
    found = set()

    @ctypes.WINFUNCTYPE(ctypes.c_bool, w.HWND, w.LPARAM)
    def each(h, _):
        name, title = ctypes.create_unicode_buffer(100), ctypes.create_unicode_buffer(500)
        u.GetClassNameW(h, name, 100)
        u.GetWindowTextW(h, title, 500)              # a new console is called after its program: others may be opened meanwhile
        if u.IsWindowVisible(h) and name.value in ("ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS") and "jxl" in title.value:
            found.add(h)
            pid = w.DWORD()
            u.GetWindowThreadProcessId(h, ctypes.byref(pid))
            told[h] = [title.value, name.value, pid.value]
        return True
    u.EnumWindows(each, 0)
    return found


def main():
    answer, there, press, watch = sys.argv[1], sys.argv[2] == "1", int(sys.argv[3]), sys.argv[4]
    cmd = sys.argv[6:]
    said = screen() if there else str
    k.SetConsoleCtrlHandler(None, 0)                 # "ignore Ctrl+C" may be inherited from who started the tests
    signal.signal(signal.SIGINT, lambda *a: None)    # and this process outlives the press
    before, new, over = windows(), set(), threading.Event()

    def look():
        while not over.wait(0.02):
            new.update(windows() - before)
    if not there:
        threading.Thread(target=look, daemon=True).start()
    if cmd[0] == "TYPED":                            # a prompt, and somebody at its keys
        p = subprocess.Popen(["cmd.exe", "/d", "/q"])
        type_(cmd[1:])
    else:
        p = subprocess.Popen(cmd[1] if cmd[0] == "SHELL" else cmd, shell=cmd[0] == "SHELL")
    end = time.time() + 120
    while press and time.time() < end and p.poll() is None and not (os.path.isdir(watch) and os.listdir(watch)):
        time.sleep(0.02)
    for _ in range(press):
        k.GenerateConsoleCtrlEvent(0, 0)
        time.sleep(0.5)
    while p.poll() is None and time.time() < end:    # (a wait without steps would not hear Ctrl+C)
        time.sleep(0.05)
    if p.poll() is None:
        p.kill()
    over.set()
    with open(answer, "w", encoding="utf-8") as f:
        json.dump({"code": p.wait() & 0xFFFFFFFF, "says": said(), "windows": len(new), "seen": [told[h] for h in new], "mine": p.pid}, f)


main()

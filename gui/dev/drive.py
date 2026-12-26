"""Drives the page through the DevTools protocol, with nothing but the
standard library: for checking gestures and taking pictures.

    with Session(["C:/photo.tif"], size=(1440, 900)) as s:       # a headless Edge
        s.wait("Compare.r?.full"); s.shot("a.png")
    with Program(["C:/.../jxl-photo.exe"], ["C:/photo.tif"]) as s:
        s.shot_window("b.png")                                   # the program's own window
"""
import base64
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from gui import engine  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402


class Socket:
    """The few lines of a WebSocket client that DevTools needs."""

    def __init__(self, url):
        host, path = url[5:].split("/", 1)
        h, p = host.split(":")
        self.s = socket.create_connection((h, int(p)))
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET /{path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\n"
                        f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
                        "Sec-WebSocket-Version: 13\r\n\r\n").encode())
        self.f = self.s.makefile("rb")
        while self.f.readline().strip():
            pass

    def send(self, text):
        b, mask = text.encode(), os.urandom(4)
        n = len(b)
        head = b"\x81" + (bytes([128 | n]) if n < 126 else
                          b"\xfe" + struct.pack(">H", n) if n < 65536 else
                          b"\xff" + struct.pack(">Q", n))
        full = (mask * (n // 4 + 1))[:n]
        body = (int.from_bytes(b, "big") ^ int.from_bytes(full, "big")).to_bytes(n, "big") if n else b""
        self.s.sendall(head + mask + body)

    def recv(self):
        out = b""
        while True:
            a, b = self.f.read(2)
            n = b & 127
            if n == 126:
                n = struct.unpack(">H", self.f.read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self.f.read(8))[0]
            out += self.f.read(n)
            if a & 128:
                return out.decode("utf-8", "replace")


class Page:
    """One page of a browser that listens on `port`."""
    log = ()

    def attach(self, port):
        for _ in range(400):
            try:
                page = [t for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json"))
                        if t["type"] == "page"]
                if page:
                    break
            except OSError:
                pass
            time.sleep(0.05)
        self.ws = Socket(page[0]["webSocketDebuggerUrl"])
        self.n, self.answers, self.log, self.cond = 0, {}, [], threading.Condition()
        threading.Thread(target=self._read, daemon=True).start()
        for d in ("Runtime", "Log", "Page"):
            self.cdp(d + ".enable")

    def _read(self):
        try:
            while True:
                m = json.loads(self.ws.recv())
                with self.cond:
                    if "id" in m:
                        self.answers[m["id"]] = m
                    elif m["method"] == "Runtime.exceptionThrown":
                        x = m["params"]["exceptionDetails"]
                        self.log.append((x.get("exception") or {}).get("description") or x["text"])
                    elif m["method"] == "Runtime.consoleAPICalled":
                        self.log.append(" ".join(str(a.get("value", a.get("description"))) for a in m["params"]["args"]))
                    elif m["method"] == "Log.entryAdded" and not m["params"]["entry"]["text"].startswith("Autofocus processing was blocked"):      # a dialog's button, where a key was pressed first
                        self.log.append(m["params"]["entry"]["text"] + " " + m["params"]["entry"].get("url", "")[:60])
                    self.cond.notify_all()
        except (ValueError, OSError):
            pass

    def cdp(self, method, **params):
        with self.cond:
            self.n += 1
            n = self.n
            self.ws.send(json.dumps({"id": n, "method": method, "params": params}))
            if not self.cond.wait_for(lambda: n in self.answers, 60):
                raise TimeoutError(method)
            r = self.answers.pop(n)
        if "error" in r:
            raise RuntimeError(r["error"])
        return r["result"]

    def js(self, text):
        r = self.cdp("Runtime.evaluate", expression=text, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description"))
        return r["result"].get("value")

    def wait(self, text, timeout=60):
        t = time.time()
        while time.time() - t < timeout:
            if self.js(f"!!({text})"):
                return time.time() - t
            time.sleep(0.03)
        raise TimeoutError(text + "\n" + "\n".join(self.log[-5:]))

    def resize(self, w, h, scale=1):
        self.cdp("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=scale, mobile=False)

    def mouse(self, kind, x, y, **k):
        self.cdp("Input.dispatchMouseEvent", type=kind, x=x, y=y, **k)

    def down(self, x, y):
        self.mouse("mouseMoved", x, y)
        self.mouse("mousePressed", x, y, button="left", clickCount=1, buttons=1)

    def up(self, x, y):
        self.mouse("mouseReleased", x, y, button="left", clickCount=1)

    def move(self, x, y, held=False):
        self.mouse("mouseMoved", x, y, **({"button": "left", "buttons": 1} if held else {}))

    def click(self, css):
        x, y = self.js(f"(()=>{{const e=document.querySelector({json.dumps(css)});e.scrollIntoView({{block:'nearest'}});const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]}})()")
        self.down(x, y)
        self.up(x, y)

    def wheel(self, x, y, dy):
        self.mouse("mouseWheel", x, y, deltaX=0, deltaY=dy)

    def key(self, key, up=True, down=True, code=0):
        p = {"key": key, "windowsVirtualKeyCode": code or (32 if key == " " else ord(key.upper()) if len(key) == 1 else 0)}
        if down:
            self.cdp("Input.dispatchKeyEvent", type="keyDown", text=key if len(key) == 1 else "", **p)
        if up:
            self.cdp("Input.dispatchKeyEvent", type="keyUp", **p)

    def shot(self, path):
        Path(path).write_bytes(base64.b64decode(self.cdp("Page.captureScreenshot", format="png")["data"]))


class Session(Page):
    def __init__(self, picked=(), size=(1440, 900), scale=1, data=None, env=None, pointer=None, root=ROOT):
        """root: another copy of these sources, to set the two beside each other."""
        self.size, self.scale = size, scale
        self.tmp = Path(tempfile.mkdtemp(prefix="jxlgui_drive_"))
        # Nobody is asked for news, and this computer's own choice of programs and its presets are left out of it.
        e = {**os.environ, "JXLGUI_DATA": str(data or self.tmp / "data"), "PYTHONUNBUFFERED": "1", "JXLPHOTO_NO_UPDATE_CHECK": "1",
             "JXLPHOTO_PROGRAMS": "", "JXLGUI_PRESETS": "beside", **(env or {})}
        e = {k: v for k, v in e.items() if v is not None}       # None in env: not there at all
        self.app = subprocess.Popen([sys.executable, str(Path(root) / "jxl_photo_gui.pyw"), "--no-window",
                                     *map(str, picked)], stdout=subprocess.PIPE, text=True, env=e)
        self.url = self.app.stdout.readline().strip()
        self.edge = engine.Child([EdgeShell.find_browser(), "--headless=new", "--remote-debugging-port=0",
                                  f"--user-data-dir={self.tmp / 'edge'}", "--no-first-run",
                                  "--disable-extensions", "--enable-unsafe-swiftshader", "--disable-sync", "--guest",
                                  "--disable-features=msImplicitSignin,msHubApps",      # (else Edge signs in with the account of Windows)
                                  f"--window-size={size[0]},{size[1]}", "about:blank"], env=dict(os.environ))
        port, said = self.tmp / "edge" / "DevToolsActivePort", ""
        for _ in range(400):
            try:
                said = port.read_text()
            except OSError:                       # not there yet, or being written this instant
                pass
            if said.count("\n"):
                break
            time.sleep(0.05)
        self.attach(said.split()[0])
        self.resize(*size, scale)
        self.cdp("Page.navigate", url=self.url)
        self.wait("document.documentElement?.dataset.ready")

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.edge.kill()
        try:
            self.app.wait(25)                 # it leaves by itself once the page is gone
            self.left_by_itself = True
        except subprocess.TimeoutExpired:
            self.left_by_itself = False
            self.app.kill()
        time.sleep(0.3)
        shutil.rmtree(self.tmp, ignore_errors=True)


def family(pid):
    """This process and all that it started, now."""
    import ctypes
    from ctypes import wintypes as w

    class Entry(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD), ("heap", ctypes.c_size_t), ("module", w.DWORD),
                    ("threads", w.DWORD), ("parent", w.DWORD), ("priority", w.LONG), ("flags", w.DWORD), ("exe", w.WCHAR * 260)]
    k = ctypes.WinDLL("kernel32")
    k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    snap, e, parent = ctypes.c_void_p(k.CreateToolhelp32Snapshot(2, 0)), Entry(size=ctypes.sizeof(Entry)), {}
    more = k.Process32FirstW(snap, ctypes.byref(e))
    while more:
        parent[e.pid] = e.parent
        more = k.Process32NextW(snap, ctypes.byref(e))
    k.CloseHandle(snap)
    out, last = {pid}, set()
    while out != last:
        last = set(out)
        out |= {p for p, q in parent.items() if q in last}
    return out


def is_title(text):
    """The window's title, at rest or at work, whatever its version is."""
    return bool(re.fullmatch(r"JXL Photo( \d\S*)?", text.rsplit(" - ", 1)[-1]))


class Program(Page):
    """The program in its own window, seen from outside: WebView2 opens the
    DevTools port when an environment variable asks for it."""

    def __init__(self, command, picked=(), data=None, env=None, port=9333, args="", debug=True):
        e = dict(os.environ, JXLGUI_DATA=str(data), **(env or {}))
        if debug:
            e["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = f"--remote-debugging-port={port} {args}"
        import ctypes
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))       # real pixels, for the pictures
        self.t0 = time.time()
        self.app = subprocess.Popen([*map(str, command), *map(str, picked)], env=e)
        self.pid = self.app.pid
        if debug:
            self.attach(port)
            self.wait("document.documentElement?.dataset.ready")
        self.t_ready = time.time() - self.t0

    @property
    def hwnd(self):
        """The visible window of this process, or of one it started: a venv's
        Python starts another one. Never by its title alone: other windows of
        the program may be open, the user's or another test run's."""
        import ctypes
        from ctypes import wintypes as w
        u, found, mine = ctypes.windll.user32, [], family(self.pid)

        @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
        def each(h, _):
            pid = w.DWORD()
            u.GetWindowThreadProcessId(h, ctypes.byref(pid))
            name, text = ctypes.create_unicode_buffer(99), ctypes.create_unicode_buffer(999)
            u.GetClassNameW(h, name, 99)
            u.GetWindowTextW(h, text, 999)
            if u.IsWindowVisible(h) and pid.value in mine and name.value.startswith("WindowsForms10.") and is_title(text.value):
                found.append(h)
            return True
        u.EnumWindows(each, 0)
        return found[0] if found else 0

    def rect(self):
        """The window's visible frame, in screen pixels."""
        import ctypes
        from ctypes import wintypes as w
        r = w.RECT()
        ctypes.windll.dwmapi.DwmGetWindowAttribute(w.HWND(self.hwnd), 9, ctypes.byref(r), 16)
        return r.left, r.top, r.right, r.bottom

    def shot_window(self, path):
        """The window with its title bar, also when something is in front of it."""
        import ctypes
        from ctypes import wintypes as w
        from PIL import Image
        u, g, h = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32"), self.hwnd
        for f in (u.GetWindowDC, g.CreateCompatibleDC, g.CreateCompatibleBitmap, g.SelectObject):
            f.restype = ctypes.c_void_p
        r = w.RECT()
        u.GetWindowRect(w.HWND(h), ctypes.byref(r))
        n, m = r.right - r.left, r.bottom - r.top
        dc = ctypes.c_void_p(u.GetWindowDC(w.HWND(h)))
        mem = ctypes.c_void_p(g.CreateCompatibleDC(dc))
        bmp = ctypes.c_void_p(g.CreateCompatibleBitmap(dc, n, m))
        g.SelectObject(mem, bmp)
        u.PrintWindow(w.HWND(h), mem, 2)                         # PW_RENDERFULLCONTENT
        head = struct.pack("<IiiHHIIiiII", 40, n, -m, 1, 32, 0, 0, 0, 0, 0, 0)
        data = ctypes.create_string_buffer(n * m * 4)
        g.GetDIBits(mem, bmp, 0, m, data, head, 0)
        g.DeleteObject(bmp)
        g.DeleteDC(mem)
        u.ReleaseDC(w.HWND(h), dc)
        x0, y0, x1, y1 = self.rect()
        Image.frombuffer("RGB", (n, m), data, "raw", "BGRX", 0, 1).crop(
            (x0 - r.left, y0 - r.top, x1 - r.left, y1 - r.top)).save(path)

    def close(self):
        """What the X of the title bar does."""
        import ctypes
        ctypes.windll.user32.PostMessageW(self.hwnd, 0x112, 0xF060, 0)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        if self.app.poll() is None:
            self.close()
            try:
                self.app.wait(30)
            except subprocess.TimeoutExpired:
                self.app.kill()

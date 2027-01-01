"""The window itself: everything that is Windows and not the page.

`Shell` is the whole contract between the program and whatever shows it.
`OwnWindow` is the program's window, with the page drawn by WebView2, a part
of Windows. `EdgeShell` opens the same page in an Edge (or another Chromium)
without tabs: from the sources without pywebview, or where WebView2 is
missing.

    start(url, dark)    get the page on the screen
    loop(alive)         on the main thread, until the window is gone
    pick_files(title, kind)  the system's file dialog    -> [paths], [] when cancelled
    pick_folder(title)  the system's folder dialog  -> path or ""
    dropped(names)      real paths of what was dropped on the page -> [paths]
    set_theme(dark)     the title bar goes with the page
    progress(state, x, says)  a run: "run", "paused" or "" (none), how far (0 to 1), what at;
                        the computer stays awake while there is one
    call()              something ended: the taskbar button blinks, if nobody is looking
    closed              threading.Event, set when the window is gone
    stop()              close the window from here
"""
import json
import os
import shutil
import subprocess
import threading
import time
import webbrowser

from . import paths

NAME = "JXL Photo"                                   # as people read it; files, folders and commands are jxl-photo (tests/test_gui_name.py)
APP_ID = "rsilvabr.jxl-photo.window"         # its own place on the taskbar
SIZE, LEAST = (1440, 900), (960, 620)        # at 100%
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# the page's own colours (web/app.css): the rail, its text, what is behind the photo
LOOK = {True: ("#141414", "#ababab", "#1b1b1b"), False: ("#e6e6e6", "#1a1a1a", "#f4f4f4")}


def title(*before):
    """What the title bar and the taskbar say: "44% - 55/120 - JXL Photo" and the version."""
    return " - ".join([*filter(None, before), f"{NAME} {paths.version()}".strip()])


class Shell:
    own = False                              # is this the program's own window?

    def __init__(self):
        self.closed = threading.Event()
        # The page itself asks before closing, unless the shell can do it.
        self.page_asks_on_close = True
        self.place = None                    # [x, y, w, h, maximized], to be remembered
        self.may_close = lambda: True        # asked when the user closes the window
        self.failed = ""                     # why no window could be made
        self._awake = None

    def start(self, url, dark=True):
        raise NotImplementedError

    def loop(self, alive):
        """alive() is asked once a second; the window is over when it says no."""
        while not self.closed.wait(1.0):
            if not alive():
                break

    def pick_files(self, title, kind="files"):
        return _dialog(kind, title)

    def pick_folder(self, title):
        r = _dialog("folder", title)
        return r[0] if r else ""

    def pick_save(self, title, start, name):
        """Where a file goes, by the system's dialog: a path, or ""."""
        r = _dialog("save", title, start, name)
        return r[0] if r else ""

    def dropped(self, names):
        return []

    def set_theme(self, dark):
        pass

    def progress(self, state, x=0.0, says=""):
        """Windows ties "stay awake" to a thread and forgets it when that ends."""
        if state == "run" and self._awake is None:
            over = self._awake = threading.Event()
            threading.Thread(target=_stay_awake, args=(over,), daemon=True).start()
        elif state != "run" and self._awake is not None:
            self._awake.set()
            self._awake = None

    def call(self):
        pass

    def stop(self):
        pass


def _stay_awake(over):
    try:
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)       # CONTINUOUS | SYSTEM_REQUIRED
    except (AttributeError, OSError):
        return
    over.wait()


def _dialog(kind, title, *more):
    """In a process of its own: it needs a thread that belongs to the system's
    windows, and a hung network drive must not hang the page."""
    r = subprocess.run(paths.child_command("dialogs") + [kind, title, *more], capture_output=True,
                       creationflags=NO_WINDOW, env=paths.child_env(), stdin=subprocess.DEVNULL)
    try:
        return json.loads(r.stdout.decode("utf-8") or "[]")
    except ValueError:
        return []


def match_dropped(names, found):
    """The paths that carry the dropped names; all of them or none, so a photo
    is never taken for another one with the same name."""
    by = {}
    for p in found:
        by.setdefault(os.path.basename(p.rstrip("\\/")).lower(), []).append(p)
    out = []
    for n in names:
        hit = by.get(n.lower(), [])
        if len(set(hit)) != 1:
            return []
        out.append(hit[0])
    return out


# --- the program's own window -------------------------------------------------------

def webview2_version() -> str:
    """The WebView2 of this computer, or "": asked of its own loader, which
    knows every way it can be installed."""
    try:
        import ctypes
        import importlib.util
        base = os.path.dirname(importlib.util.find_spec("webview").origin)
        dll = ctypes.WinDLL(os.path.join(base, "lib", "runtimes", "win-x64", "native",
                                         "WebView2Loader.dll"))
        out = ctypes.c_void_p()
        ctypes.windll.ole32.CoInitializeEx(None, 2)
        if dll.GetAvailableCoreWebView2BrowserVersionString(None, ctypes.byref(out)) or not out.value:
            return ""
        v = ctypes.wstring_at(out.value)
        ctypes.windll.ole32.CoTaskMemFree(out)
        return v
    except (ImportError, AttributeError, OSError):
        return ""


def choose():
    """The shell for this computer, and what to tell the user about it ("")."""
    import importlib.util
    if os.name != "nt" or not importlib.util.find_spec("webview"):
        return EdgeShell(), ""                              # the sources, as they are
    if not webview2_version():
        return EdgeShell(), "webview2"
    return OwnWindow(), ""


def fit_place(place, screens, size=None):
    """Where to put the window: [x, y, w, h] in real pixels. `place` is what was
    remembered and `screens` the working areas there are now, the main one
    first. A window whose title bar could not be reached goes to the middle of
    the main screen; one larger than its screen is made to fit."""
    def inside(p, s):
        """How much of the title bar can be grabbed on this screen."""
        wide = min(p[0] + p[2], s[0] + s[2]) - max(p[0], s[0])
        return wide if s[1] - 8 <= p[1] <= s[1] + s[3] - 60 else 0
    try:
        p = [int(v) for v in place[:4]]
        ok = len(p) == 4 and p[2] >= 200 and p[3] >= 150
    except (TypeError, ValueError):
        ok = False
    if ok:
        s = max(screens, key=lambda s: inside(p, s))
        if inside(p, s) >= 160:
            return [p[0], p[1], min(p[2], s[2] + 16), min(p[3], s[3] + 16)]
    s = screens[0]
    w, h = (p[2], p[3]) if ok else size or SIZE
    w, h = min(w, int(s[2] * .94)), min(h, int(s[3] * .94))
    return [s[0] + (s[2] - w) // 2, s[1] + (s[3] - h) // 2, w, h]


def _rgb(css):
    return tuple(int(css[i:i + 2], 16) for i in (1, 3, 5))


class OwnWindow(Shell):
    """A window of Windows (pywebview: WinForms and WebView2). The page still
    talks to the server with its token; the one message it can send here says
    "these files were dropped", because only the window learns their paths."""
    own = True

    def __init__(self):
        super().__init__()
        self.page_asks_on_close = False
        self.form = self.core = None
        self.leaving = False
        self._drops, self._drop_cond = [], threading.Condition()
        self._bar, self._run = None, ("", 0.0, "")
        self.dark, self.url, self.scale = True, "", 1.0

    @staticmethod
    def prepare():
        """The slow imports, which can be done while the server starts."""
        try:
            import webview.platforms.winforms  # noqa: F401
        except Exception:
            pass                             # said properly by loop()

    def start(self, url, dark=True):
        self.url, self.dark = url, dark

    def loop(self, alive):
        import ctypes
        import logging
        try:
            u = ctypes.windll.user32
            u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))        # sharp on every screen
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except (AttributeError, OSError):
            pass
        logging.getLogger("pywebview").setLevel(logging.CRITICAL)
        try:
            import webview
            from webview.platforms import winforms
            if winforms.renderer != "edgechromium":
                raise RuntimeError("WebView2")
            self._adapt(winforms)
            webview.create_window(title(), self.url, width=SIZE[0], height=SIZE[1], min_size=LEAST,
                                  background_color=LOOK[self.dark][2], text_select=True,
                                  zoomable=False)
            webview.start(private_mode=False, storage_path=str(paths.window_profile_dir()),
                          gui="edgechromium", debug=False)
        except Exception as e:
            self.failed = self.failed or f"{type(e).__name__}: {e}"
        self.closed.set()

    # pywebview makes the form and the control; what it does its own way and
    # this program does not want is replaced here, in one place. Its version is
    # pinned (package/requirements.txt), so these names are there.

    def _adapt(self, winforms):
        shell, origin = self, self.url.split("/?")[0] + "/"
        base = winforms.Chromium.EdgeChrome

        class Page(base):
            def on_webview_ready(self, sender, args):
                if not args.IsSuccess:
                    shell.failed = str(args.InitializationException.Message)
                    shell.leaving = True
                    shell.form.Close()
                    return
                super().on_webview_ready(sender, args)
                shell._ready(sender.CoreWebView2)

            def on_script_notify(self, _, args):
                try:
                    if str(args.Source).startswith(origin):
                        shell._message(args)
                except Exception:
                    pass

            def on_navigation_start(self, sender, args):
                if not str(args.Uri).startswith(origin):
                    args.Cancel = True                 # this window shows one page

            def on_navigation_completed(self, sender, args):
                pass                                   # nothing is put into the page

            def on_new_window_request(self, sender, args):
                args.Handled = True

        form = winforms.BrowserView.BrowserForm
        form.update_title_bar_theme = lambda f: shell._paint(f)
        winforms.Chromium.EdgeChrome = Page
        winforms.BrowserView.BrowserForm = lambda window, cache: shell._made(form(window, cache), winforms)

    def _made(self, form, winforms):
        from System.Drawing import Point, Size
        self.form, self.winforms = form, winforms
        W = winforms.WinForms
        self.scale = form._scale
        areas = [s.WorkingArea for s in sorted(W.Screen.AllScreens, key=lambda s: not s.Primary)]
        x, y, w, h = fit_place(self.place, [(a.X, a.Y, a.Width, a.Height) for a in areas],
                               [int(v * self.scale) for v in SIZE])
        # At 200% on a small screen the usual least size would not fit in it.
        form.MinimumSize = Size(*(min(int(v * self.scale), int(room * .9)) for v, room in
                                  zip(LEAST, (areas[0].Width, areas[0].Height))))
        form.StartPosition = W.FormStartPosition.Manual
        form.Location, form.Size = Point(x, y), Size(w, h)
        if self.place and self.place[4:] == [True]:
            form.WindowState = W.FormWindowState.Maximized
        form.FormClosing += self._closing
        self._icons(form.Handle.ToInt64())
        self._paint(form)
        return form

    def _icons(self, hwnd):
        """Each size from the file, not one of them stretched."""
        import ctypes
        u = ctypes.WinDLL("user32")
        u.LoadImageW.restype = ctypes.c_void_p
        u.LoadImageW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p] + [ctypes.c_uint] + [ctypes.c_int] * 2 + [ctypes.c_uint]
        u.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_void_p]
        for which, side in ((0, 16), (1, 32)):
            n = int(side * self.scale)
            h = u.LoadImageW(None, str(paths.ICON_ICO), 1, n, n, 0x10)
            if h:
                u.SendMessageW(hwnd, 0x80, which, h)

    def _paint(self, form):
        import ctypes
        from ctypes import wintypes
        from System.Drawing import Color
        bar, text, back = LOOK[self.dark]
        dwm = ctypes.windll.dwmapi.DwmSetWindowAttribute
        ref = lambda c: _rgb(c)[0] | _rgb(c)[1] << 8 | _rgb(c)[2] << 16
        for attr, v in ((20, int(self.dark)), (35, ref(bar)), (36, ref(text))):
            dwm(wintypes.HWND(form.Handle.ToInt64()), attr, ctypes.byref(ctypes.c_int(v)), 4)
        form.BackColor = Color.FromArgb(255, *_rgb(back))
        view = getattr(form, "webview", None)
        if view is not None:
            view.DefaultBackgroundColor = form.BackColor

    def _ready(self, core):
        from Microsoft.Web.WebView2.Core import CoreWebView2WebResourceContext
        self.core = core
        # Every tile of the photo would make a detour through here.
        core.RemoveWebResourceRequestedFilter("*", CoreWebView2WebResourceContext.All)
        page = self.form.browser
        core.WebResourceRequested -= page.on_web_resource_request
        core.WebResourceResponseReceived -= page.on_web_resource_response
        s = core.Settings
        for name in ("IsZoomControlEnabled", "IsPinchZoomEnabled", "IsBuiltInErrorPageEnabled",
                     "IsGeneralAutofillEnabled", "IsPasswordAutosaveEnabled", "IsStatusBarEnabled",
                     "AreBrowserAcceleratorKeysEnabled", "AreDevToolsEnabled",
                     "AreDefaultContextMenusEnabled", "AreHostObjectsAllowed"):
            setattr(s, name, False)
        core.ProcessFailed += self._page_died

    def _page_died(self, sender, args):
        """The part that draws crashed. What matters lives in this process, so
        the page is loaded again and shows where things are."""
        try:
            if "RenderProcess" in str(args.ProcessFailedKind):
                self.core.Reload()
        except Exception:
            pass

    # -- the user closes it

    def _closing(self, sender, args):
        try:
            f = self.form
            b = f.Bounds if str(f.WindowState) == "Normal" else f.RestoreBounds
            self.place = [b.X, b.Y, b.Width, b.Height, str(f.WindowState) == "Maximized"]
            # The X, Alt+F4, the taskbar; not Windows shutting down.
            if not self.leaving and str(args.CloseReason) != "WindowsShutDown" and not self.may_close():
                args.Cancel = True
        except Exception:
            pass

    def _ui(self, f):
        """f() on the window's own thread, soon."""
        from System import Action
        try:
            if self.form is not None and not self.closed.is_set():
                self.form.BeginInvoke(Action(f))
        except Exception:
            pass                             # the window went meanwhile

    def stop(self):
        self.leaving = True
        self._ui(lambda: self.form.Close())

    def set_theme(self, dark):
        self.dark = dark
        self._ui(lambda: self._paint(self.form))

    # -- the taskbar button shows how far a run is

    def progress(self, state, x=0.0, says=""):
        super().progress(state, x)
        now = (state, int(x * 100) / 100, says)
        if now != self._run:
            self._run = now
            self._ui(self._show_progress)

    def _show_progress(self):
        import ctypes
        from . import dialogs
        state, x, says = self._run
        self.form.Text = title(f"{x:.0%}", says) if state else title()
        try:
            if self._bar is None:
                bar = ctypes.c_void_p()
                dialogs.ole32.CoCreateInstance(
                    ctypes.byref(dialogs.GUID("56FDF344-FD6D-11D0-958A-006097C9A090")), None, 1,
                    ctypes.byref(dialogs.GUID("EA1AFB91-9E28-4B86-90E9-9E9F8A5EEFAF")), ctypes.byref(bar))
                dialogs.call(bar, 3)
                self._bar = bar
            hwnd = ctypes.c_void_p(self.form.Handle.ToInt64())
            dialogs.call(self._bar, 10, hwnd, {"run": 2, "paused": 8}.get(state, 0),
                         types=(ctypes.c_void_p, ctypes.c_int))
            if state:
                dialogs.call(self._bar, 9, hwnd, int(x * 1000), 1000,
                             types=(ctypes.c_void_p, ctypes.c_uint64, ctypes.c_uint64))
        except OSError:
            pass

    def call(self):
        self._ui(self._blink)

    def _blink(self):
        import ctypes
        from ctypes import wintypes

        class Info(ctypes.Structure):
            _fields_ = [("size", wintypes.UINT), ("hwnd", wintypes.HWND), ("flags", wintypes.DWORD),
                        ("count", wintypes.UINT), ("wait", wintypes.DWORD)]
        hwnd = self.form.Handle.ToInt64()
        u = ctypes.WinDLL("user32")
        u.GetForegroundWindow.restype = wintypes.HWND
        if u.GetForegroundWindow() != hwnd:          # TRAY | until it comes to the front
            u.FlashWindowEx(ctypes.byref(Info(ctypes.sizeof(Info), hwnd, 2 | 12, 3, 0)))

    # -- files

    def _pick(self, kind, title, *more):
        from . import dialogs
        got = []

        def ask():
            try:
                parent = self.form.Handle.ToInt64()
                got.extend(dialogs.save_as(title, *more, parent=parent) if kind == "save" else dialogs.choose(kind, title, parent=parent))
            except OSError:
                pass
        t = threading.Thread(target=ask, daemon=True)
        t.start()
        t.join()
        return got

    def pick_files(self, title, kind="files"):
        return self._pick(kind, title)

    def pick_folder(self, title):
        return (self._pick("folder", title) or [""])[0]

    def pick_save(self, title, start, name):
        return (self._pick("save", title, start, name) or [""])[0]

    def _message(self, args):
        if args.TryGetWebMessageAsString() != "dropped":
            return
        found = [str(f.Path) for f in args.AdditionalObjects or () if hasattr(f, "Path")]
        with self._drop_cond:
            self._drops = found
            self._drop_cond.notify_all()

    def dropped(self, names):
        """The page tells the server the names and the window the files; the two
        arrive in any order."""
        with self._drop_cond:
            self._drop_cond.wait_for(lambda: self._drops, 5)
            found, self._drops = self._drops, []
        return match_dropped(names, found)


# --- Edge without tabs -----------------------------------------------------------------

class EdgeShell(Shell):
    """Edge in application mode, with a profile of its own."""

    def __init__(self, extra_args=()):
        super().__init__()
        self.extra, self.child, self.profile, self._temp = list(extra_args), None, None, None

    @staticmethod
    def find_browser():
        for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"),
                     os.environ.get("LOCALAPPDATA")):
            for rel in (r"Microsoft\Edge\Application\msedge.exe",
                        r"Google\Chrome\Application\chrome.exe",
                        r"BraveSoftware\Brave-Browser\Application\brave.exe"):
                p = os.path.join(base or "", rel)
                if base and os.path.exists(p):
                    return p
        return shutil.which("msedge") or shutil.which("chrome") or ""

    def _own_profile(self):
        """The usual profile, or a passing one when another window has it."""
        d = paths.window_profile_dir().with_name("window-edge")
        d.mkdir(parents=True, exist_ok=True)
        self._lock = open(d / "jxl-photo.lock", "a+b")
        try:
            import msvcrt
            self._lock.seek(0)
            msvcrt.locking(self._lock.fileno(), msvcrt.LK_NBLCK, 1)
            return d
        except (ImportError, OSError):
            self._temp = d.with_name(f"window-{os.getpid()}")
            return self._temp

    def start(self, url, dark=True):
        from . import engine
        exe = self.find_browser()
        if not exe:
            webbrowser.open(url)
            return
        self.profile = self._own_profile()
        cmd = [exe, f"--app={url}", f"--user-data-dir={self.profile}",
               f"--window-size={SIZE[0]},{SIZE[1]}", "--no-first-run", "--no-default-browser-check",
               "--disable-background-mode", "--disable-extensions", "--disable-sync",
               "--disable-features=Translate,msEdgeSidebarV2,msImplicitSignin,msHubApps,"
               "OverscrollHistoryNavigation",
               "--disable-pinch"] + (["--force-dark-mode"] if dark else []) + self.extra
        self.child = engine.Child(cmd)
        threading.Thread(target=self._watch, daemon=True).start()

    def _watch(self):
        # The first process may only start another one and leave (Edge does so
        # after an update), so the window is there while any of them is.
        self.child.p.wait()
        while self.child.job.running():
            time.sleep(0.5)
        self.closed.set()

    def dropped(self, names):
        """A page never learns where a dropped file is. The Explorer window it
        was dragged from does: it is the item selected there."""
        if os.name != "nt" or not names:
            return []
        script = (
            "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
            "$s=New-Object -ComObject Shell.Application;"
            "$r=@();foreach($w in $s.Windows()){try{foreach($i in $w.Document.SelectedItems())"
            "{$r+=$i.Path}}catch{}};ConvertTo-Json -Compress @($r)")
        try:
            r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                               capture_output=True, creationflags=NO_WINDOW, timeout=15,
                               stdin=subprocess.DEVNULL)
            found = json.loads(r.stdout.decode("utf-8-sig") or "[]")
        except (OSError, ValueError, subprocess.TimeoutExpired):
            found = []
        return match_dropped(names, [f for f in found if isinstance(f, str)])

    def stop(self):
        if self.child:
            self.child.kill()
        if self._temp:
            shutil.rmtree(self._temp, ignore_errors=True)


class NoShell(Shell):
    """No window: for tests and for driving the page from outside."""

    def start(self, url, dark=True):
        print(url, flush=True)

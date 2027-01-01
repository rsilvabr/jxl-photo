"""Start to end: the server, the window, and the way out."""
import sys
import threading
import time

from . import parts, paths, shell


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    quiet = "--no-window" in argv                   # tests: print the address, open nothing
    picked = [a for a in argv if not a.startswith("--")]
    sh, trouble = (shell.NoShell(), "") if quiet else shell.choose()
    if sh.own:                                      # both take a while; side by side they take less
        threading.Thread(target=sh.prepare, daemon=True).start()
    from . import begun, jxl_places, server, work
    work.takes_temp = True                           # this program's own passing files go to that folder too
    app = server.App(sh, picked, "sync" if "--page=sync" in argv else "")      # (only behind the folder: a first word with "-" is the menu's)
    work.clean(app.work_places())                    # what a crash left
    threading.Thread(target=lambda: (begun.sweep(), app.tell_past(), jxl_places.tidy()), daemon=True).start()        # and in the folders of results: a drive may take its time to answer
    srv, url = server.serve(app)
    try:
        if trouble:
            tell(app, trouble)
        _show(app, sh, url)
        if sh.failed:                               # WebView2 is there and does not work
            log(sh.failed)
            if not app.ever:
                tell(app, "webview2_failed", sh.failed)
                sh = app.use_shell(shell.EdgeShell())
                _show(app, sh, url)
    except KeyboardInterrupt:
        pass
    finally:
        app.close()
        srv.shutdown()
        sh.stop()
        work.leave(over=True)
        work.clean(app.work_places())
    return 0


def _show(app, sh, url):
    opened = time.monotonic()

    def alive():
        # No page has listened for a while: the window is gone, whatever
        # happened to its process. A reload is back within a second.
        if app.ever:
            return bool(app.clients) or time.monotonic() - app.last_client < 10
        return time.monotonic() - opened < 120
    sh.start(url, app.settings["theme"] == "dark")
    sh.loop(alive)


def tell(app, key, detail=""):
    """Something to say before there is a page to say it in."""
    from .server import system_language
    words = parts.words()["win." + key]
    text = words.get(app.settings["lang"] or system_language()) or words["en"]
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text + (f"\n\n{detail}" if detail else ""),
                                         shell.title(), 0x40)
    except (AttributeError, OSError):
        print(text, file=sys.stderr)


def log(text):
    try:
        paths.logs_dir().mkdir(parents=True, exist_ok=True)
        with open(paths.logs_dir() / "window.log", "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")
    except OSError:
        pass

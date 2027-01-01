"""Where the program starts, from the sources and packed.

    jxl-photo.exe ["folder or photos"]        the window
    jxl-photo.exe "folder" --page=sync        the window, on Sync, for this folder
    jxl-photo.exe encode|--run-preset|... ARGS   a command of the menu (menu.py),
                                              as before there was a window
    jxl-photo.exe <scripts>\\<name>.py ARGS    one jxl-photo script
    jxl-photo.exe --child NAME ARGS           one of the window's helpers

A packed program has no python.exe to give to the scripts, so it starts
itself: the last two forms. From the sources they are not used.
"""
import os
import sys
from pathlib import Path


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    from . import console
    if argv:
        from . import menu
        if argv[0] == "--child" or (argv[0].lower().endswith(".py") and (os.environ.get("JXLGUI_CHILD") or not menu.asked(argv))):
            return child(argv)
        if menu.asked(argv):
            console.ready()
            return menu.main(argv)
    if os.name == "nt":
        console.let_go()
    from . import app
    return app.main(argv)


# --- as a child ------------------------------------------------------------------

def child(argv):
    """Nothing here may open a window: errors go to stderr, and end."""
    import runpy

    from . import console, paths, stopping, toolkit
    for s in (sys.stdin, sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    _no_console_windows()
    try:
        if argv[0] == "--child":
            from . import dialogs, first, masters_of, packed_of, pages, photos_of, presets, probe, quick, rows, share, sound, thumbs, where
            sys.argv = argv[1:]              # its own name first, as always
            if argv[1] in ("presets", "quick", "photos_of", "masters_of", "packed_of", "where", "rows") and not toolkit.may_run(Path(argv[2]) / toolkit.WIZARD):
                print("not the chosen jxl-photo folder", file=sys.stderr)
                return 2
            if argv[1] in ("probe", "pages", "share", "sound") and Path(argv[2]).resolve() != paths.SCRIPTS_DIR.resolve():
                print("not this program's scripts", file=sys.stderr)
                return 2
            if argv[1] == "share" and not (Path(argv[4]).name == argv[4] and toolkit.may_run(paths.SCRIPTS_DIR / argv[4])):
                print(f"not one of the jxl-photo scripts: {argv[4]}", file=sys.stderr)
                return 2
            {"probe": probe, "dialogs": dialogs, "presets": presets, "pages": pages, "first": first, "share": share, "quick": quick, "photos_of": photos_of, "masters_of": masters_of, "packed_of": packed_of, "thumbs": thumbs, "where": where, "rows": rows, "sound": sound}[argv[1]].main()
            return 0
        script = Path(argv[0]).resolve()
        # Only jxl-photo's own scripts, here or in the folder the user chose for
        # Today: this is not a Python for anybody's.
        if not toolkit.may_run(script):
            print(f"not one of the jxl-photo scripts: {argv[0]}", file=sys.stderr)
            return 2
        stopping.listen()
        sys.path.insert(0, str(script.parent))
        sys.argv = [str(script)] + argv[1:]
        runpy.run_path(str(script), run_name="__main__")
        return 0
    except SystemExit as e:
        if e.code is None or isinstance(e.code, int):
            return e.code or 0
        console.say(e.code)
        return 1
    except KeyboardInterrupt:                # asked to stop before it began
        return 130
    except BaseException:
        console.say_error()
        return 1


def _no_console_windows():
    """The window's children have no console anybody sees, so Windows would open
    one, in full view, for every cjxl a script starts. A flag on each start
    prevents it."""
    if os.name != "nt":
        return
    import subprocess
    start = subprocess.Popen.__init__
    own = subprocess.CREATE_NEW_CONSOLE | subprocess.DETACHED_PROCESS

    def quiet(self, *a, **k):
        # creationflags is the 14th argument; everybody names it
        flags = k.get("creationflags", 0)
        if len(a) < 14 and not flags & own:
            k["creationflags"] = flags | subprocess.CREATE_NO_WINDOW
        start(self, *a, **k)
    subprocess.Popen.__init__ = quiet

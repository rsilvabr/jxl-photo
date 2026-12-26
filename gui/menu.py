"""The commands of jxl-photo's menu and scripts, as jxl-photo.exe has answered them
since 2.15: scheduled tasks, .bat files and other programs call them. Both
programs of the package do, in the same way: the menu (jxl-photo-cui.exe), and the
window (jxl-photo.exe), which opens when it is given none of these.

    (nothing)                                 the menu (its own program only)
    --run-preset NAME ...                     the menu, with its own options
    encode|decode|recompress|transcode ARGS   one script directly
    setup ARGS                                which programs jxl-photo runs
    thumbnails [status|install|uninstall]     small pictures of JXLs in Explorer
    <scripts>\\NAME.py ARGS                    how the menu starts a script: it
                                              runs [sys.executable, script, ...]

The script runs in this same process: who called it knows its process number,
talks to it through pipes and ends exactly this one.
"""
import json
import os
import runpy
import sys
from pathlib import Path

from . import console, paths, thumbs, toolkit

SCRIPTS = {"encode": "jxl_tiff_encoder.py", "decode": "jxl_tiff_decoder.py", "recompress": "jxl_recompressor.py",
           "transcode": "jxl_jpeg_transcoder.py"}
WORDS = (*SCRIPTS, "setup", "thumbnails")
OURS = ("--child", "--no-window")                    # the window's own, not the menu's
CUI = f"{paths.MENU}.exe"
TIP = f"Tip: Explorer shows no thumbnails for JXL files on this PC. Run '{CUI} thumbnails install' to add them (no admin rights)."


def asked(argv):
    """Is this for the menu? Only the first word counts, and only as it stands:
    a photo dropped on the program comes with its whole path."""
    first = argv[0] if argv else ""
    return first.lower() in WORDS or (first.startswith("-") and first not in OURS) or _ours(first)


def _ours(first):
    """One of the scripts that lie in this program's own folder, or in the jxl-photo folder
    chosen in the window, whose menu the window opens. (The window's own children come this
    way too: program.py takes them first.)"""
    if not first.lower().endswith(".py"):
        return False
    f = Path(first).resolve()
    return toolkit.may_run(f)


def main(argv=None):
    """Its exit code. Nothing here opens a box: nobody may be there to close it."""
    argv = list(sys.argv[1:] if argv is None else argv)
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    try:
        return _run(argv)
    except SystemExit as e:
        if e.code is None or isinstance(e.code, int):
            return e.code or 0
        console.say(e.code)
        return 1
    except KeyboardInterrupt:
        return 130
    except BaseException:
        console.say_error()
        return 1


def set_up():
    """The program's own tools come first, and the logs go where they may be written."""
    os.environ["PATH"] = os.pathsep.join(paths.tool_dirs() + [os.environ.get("PATH", "")])
    if paths.TOOLS_DIR and (paths.TOOLS_DIR / "imagemagick").is_dir():
        os.environ.setdefault("MAGICK_HOME", str(paths.TOOLS_DIR / "imagemagick"))     # its settings are there
    if not os.environ.get("JXLPHOTO_LOG_DIR"):
        os.environ["JXLPHOTO_LOG_DIR"] = str(_own() / "Logs")
    os.environ.setdefault("JXLPHOTO_ASIDE_RECEIPTS", str(paths.aside_dir()))
    sys.path.insert(0, str(paths.SCRIPTS_DIR))


def _own():
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "jxl-photo"


def _run(argv):
    was, logs = os.environ.get("PATH", ""), os.environ.get("JXLPHOTO_LOG_DIR")
    set_up()
    if not paths.FROZEN:                             # from the sources by pythonw: its scripts need the Python with a console, or
        sys.executable = paths.python_exe()          # Windows opens a window for every tool they start
    first = argv[0].lower() if argv else ""
    if first == "thumbnails":
        # regsvr32 is a program too: with such a TMP it would hang.
        why = _long_temp() if argv[1:2] and argv[1].lower() in ("install", "uninstall") else None
        if why:
            print(f"ERROR: {why}")
            return 2
        return thumbnails(argv[1:])
    if not argv and _long_temp() is None:            # (else the menu says why at its start)
        try:
            offer()
        except Exception as e:                       # never keep the menu from starting
            print(f"(thumbnail check skipped: {e})")
    if first in SCRIPTS:
        script, argv = paths.SCRIPTS_DIR / SCRIPTS[first], argv[1:]
    elif first.endswith(".py"):
        if not _ours(argv[0]):                       # this is not a Python for anybody's
            sys.exit(f"jxl-photo: not one of the bundled scripts: {argv[0]}")
        script, argv = Path(argv[0]).resolve(), argv[1:]
        if script.parent != paths.SCRIPTS_DIR.resolve():      # the user's own: its scripts, and the tools as at a prompt
            sys.path[0] = str(script.parent)
            os.environ["PATH"] = os.pathsep.join([was] + paths.tool_dirs())
            if logs is None:
                os.environ.pop("JXLPHOTO_LOG_DIR", None)
    else:
        script = paths.SCRIPTS_DIR / toolkit.WIZARD
    sys.argv = [str(script), *argv]
    runpy.run_path(str(script), run_name="__main__")
    return 0


def _long_temp():
    """Why this process can start no program, by the scripts' own rule: a TMP of
    261 characters or more hangs each of them. None: it can, or nobody knows and
    the scripts look again."""
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("_jxl_photo_common_menu", str(paths.SCRIPTS_DIR / "jxl_photo_common.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m._long_temp_problem()
    except Exception:
        return None


# --- small pictures in Explorer (thumbs.py) -----------------------------------------------------

def thumbnails(args):
    do = args[0].lower() if args else "status"
    if do == "install":
        return _install()
    if do == "uninstall":
        return _uninstall()
    if do == "status":
        h = thumbs.handler()
        if h is None:
            print("Explorer has no thumbnail handler for JXL files.")
        elif h.lower() == thumbs.MINE.lower():
            print(f"Explorer uses jxl-thumb for JXL thumbnails ({thumbs.place()}).")
        elif h.lower() == thumbs.WINDOWS.lower():
            print("Explorer uses Windows' own image thumbnail handler for JXL files\n"
                  "(Microsoft's JPEG XL extension). 'thumbnails install' replaces it\n"
                  "with jxl-thumb for this Windows user; 'uninstall' brings it back.")
        else:
            print(f"Explorer uses another thumbnail handler for JXL files: {h}")
        return 0
    print(f"usage: {CUI} thumbnails [status|install|uninstall]")
    return 2


def _install():
    try:
        thumbs.install()
    except thumbs.Failed as e:
        print("jxl_thumb.dll is missing from this program's folder" if e.key == "thumbs.missing" else f"INSTALL FAILED: {e.detail}")
        return 1
    print(f"jxl-thumb installed in {thumbs.place()} (for this Windows user only).\n"
          "New thumbnails use it now. Thumbnails Windows already cached stay until\n"
          f"the cache is cleared: {paths.TOOLS_DIR / 'jxl-thumb' / 'clear_thumbnail_cache.cmd'}")
    return 0


def _uninstall():
    try:
        left = thumbs.remove()
    except thumbs.Failed as e:
        print(f"UNINSTALL FAILED: {e.detail}")
        return 1
    print(f"jxl-thumb is unregistered. Explorer still has the DLL open, so the folder\n{thumbs.place()} could not be deleted yet: "
          "delete it after signing out." if left else "jxl-thumb removed.")
    return 0


def _state_file():
    return _own() / "exe.json"                       # the same as before: a "no" stays a no


def _answered(key, value):
    d = paths.read_json(_state_file())
    d[key] = value
    try:
        _state_file().parent.mkdir(parents=True, exist_ok=True)
        _state_file().write_text(json.dumps(d), encoding="utf-8")
    except OSError:
        pass


def _ask(question):
    """The answer; None when there was none: asked again next time."""
    try:
        return input(question).strip().lower()
    except EOFError:
        return None


def offer():
    """Before the menu, once: jxl-thumb, when nothing makes small pictures of JXLs
    or only Windows itself does; and once for each version that comes along, the
    newer one. Another program that was put there on purpose is left alone."""
    if thumbs.bundled() is None:
        return
    h = (thumbs.handler() or "").lower()
    if h == thumbs.MINE.lower():
        return _offer_newer()
    if not h:
        os.environ.setdefault("JXLPHOTO_THUMBNAIL_TIP", TIP)      # what the menu's own tip says from now on
        said = ("Windows Explorer shows no thumbnails for JXL files on this PC.\n"
                "jxl-photo comes with jxl-thumb, which adds them (for this Windows user only,\n"
                f"no admin rights; '{CUI} thumbnails uninstall' removes it).")
    elif h == thumbs.WINDOWS.lower():
        said = ("Windows Explorer makes JXL thumbnails with Microsoft's JPEG XL extension:\n"
                "slow on large photos, and not colour-managed (ProPhoto and Adobe RGB\n"
                "photos look washed out). jxl-photo comes with jxl-thumb, which is much\n"
                "faster and converts the colours (for this Windows user only, no admin\n"
                f"rights; '{CUI} thumbnails uninstall' brings Windows' own back).")
    else:
        return
    if paths.read_json(_state_file()).get("thumbnail_offer_answered") or not sys.stdin.isatty():
        return
    print(said)
    a = _ask("Install it now? [y/N]: ")
    if a is None:
        return
    _answered("thumbnail_offer_answered", True)
    if a.startswith("y") and _install() == 0:
        os.environ.pop("JXLPHOTO_THUMBNAIL_TIP", None)
    print()


def _offer_newer():
    mine, new = thumbs.version(thumbs.place() / thumbs.FILE), thumbs.version(thumbs.bundled())
    if not mine or not new or mine >= new:
        return
    label = ".".join(map(str, new))
    if paths.read_json(_state_file()).get("thumbnail_update_answered") == label or not sys.stdin.isatty():
        return
    print(f"jxl-thumb {'.'.join(map(str, mine))} is installed; this package comes with {label}.\n"
          "It shows the thumbnail jxl-photo stores in lossless files in ~2 ms instead of\ndecoding the whole photo.")
    a = _ask("Update it now? [Y/n]: ")
    if a is None:
        return
    _answered("thumbnail_update_answered", label)
    if not a.startswith("n"):
        _install()
    print()

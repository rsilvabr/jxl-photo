"""Every place the window reads from or writes to, in one module.

From the sources the scripts are one folder up and the tools are on PATH. In
the packed program both are folders beside the .exe, and nothing on PATH is
needed. Nothing is ever written beside the program: it may be read-only.
"""
import functools
import json
import os
import re
import shutil
import sys
import threading
import time
from pathlib import Path

GUI_DIR = Path(__file__).resolve().parent
WEB_DIR = GUI_DIR / "web"
ICON_ICO = GUI_DIR / "icon.ico"
STRINGS_DIR = WEB_DIR / "strings"                    # the words of the page, put together in parts.py

FROZEN = bool(getattr(sys, "frozen", False))
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else GUI_DIR.parent

# What the two programs of the package are called. Only here: the build, its
# README.txt and every message take it from this line. The menu under the name it
# had up to 2.x would be "jxl-photo-window", "jxl-photo".
WINDOW, MENU = "jxl-photo", "jxl-photo-cui"

# Where jxl_tiff_encoder.py and the others are. The two variables are for
# trying things out from the sources; the packed program uses its own only.
SCRIPTS_DIR = APP_DIR / "scripts" if FROZEN else Path(os.environ.get("JXLGUI_SCRIPTS") or APP_DIR)

# libjxl, exiftool and imagemagick, each in a folder of its own.
TOOLS_DIR = APP_DIR / "tools" if FROZEN else \
    Path(os.environ["JXLGUI_TOOLS"]) if os.environ.get("JXLGUI_TOOLS") else None


def data_dir() -> Path:
    """Settings, logs, the window's own profile, and the passing files as long as
    the user names no other place for them (work.py)."""
    d = os.environ.get("JXLGUI_DATA")
    if d:
        return Path(d)
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "jxl-photo-gui"


def read_json(file) -> dict:
    """A small file of this program's own; {} when it is missing or broken."""
    try:
        d = json.loads(Path(file).read_text("utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def load_json(file) -> dict:
    """The same for whoever must not take "can't be read" for "there is none":
    a file that is there and can't be read, now or half a second later, is an
    OSError, a broken one a ValueError."""
    for n in range(10):
        try:
            d = json.loads(Path(file).read_text("utf-8"))
            return d if isinstance(d, dict) else {}
        except FileNotFoundError:
            return {}
        except OSError:
            if n == 9:
                raise
            time.sleep(0.05)


_write_lock = threading.Lock()


def update_json(file, change, broken=None) -> dict:
    """change(what is there) and the file written whole. Two windows may do it
    at the same moment, so it is read again under a lock of both. {}: nothing
    was written; what is there and can't be read is not written over.
    broken: for a file whose loss would cost something: what stands for one that is
    broken (a copy of it is kept). Nothing is written without the lock then, and it is
    on the disk before it takes the old one's place."""
    file = Path(file)
    with _write_lock:
        lock = None
        try:
            file.parent.mkdir(parents=True, exist_ok=True)
            try:
                import msvcrt
                lock = open(file.with_suffix(".lock"), "a+b")
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)        # waits up to 10 s
            except (ImportError, OSError):
                if broken:
                    raise
            try:
                d = load_json(file)
            except ValueError:
                if broken:
                    shutil.copyfile(file, file.with_suffix(".broken"))
                d = broken() if broken else {}
            d = change(d) or d
            new = file.with_suffix(f".{os.getpid()}.new")
            with open(new, "w", encoding="utf-8", newline="") as f:
                f.write(json.dumps(d, ensure_ascii=False))
                f.flush()
                if broken:
                    os.fsync(f.fileno())
            for n in range(20):                      # a virus scanner has it open this instant
                try:
                    os.replace(new, file)
                    break
                except PermissionError:
                    if n == 19:
                        raise
                    time.sleep(0.02)
            return d
        except (OSError, ImportError):
            return {}
        finally:
            if lock:
                lock.close()


def settings_file() -> Path:
    return data_dir() / "settings.json"


def cache_dir() -> Path:
    """This window's own folder for what it needs only for a moment (work.py)."""
    from . import work
    return work.folder()


def _alive(pid) -> bool:
    try:
        import ctypes
        k = ctypes.WinDLL("kernel32")
        k.OpenProcess.restype = ctypes.c_void_p
        h = k.OpenProcess(0x1000, False, pid)
        if not h:
            return False
        code = ctypes.c_uint32()
        k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
        k.CloseHandle(ctypes.c_void_p(h))
        return code.value == 259
    except (AttributeError, OSError):
        return True


def logs_dir() -> Path:
    return data_dir() / "Logs"


def window_profile_dir() -> Path:
    return data_dir() / "window"


def python_exe() -> str:
    """The console Python (pythonw has no standard output to talk through)."""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe" and exe.with_name("python.exe").exists():
        return str(exe.with_name("python.exe"))
    return str(exe)


def script_command(script: str) -> list:
    """The start of a command line that runs one of the jxl-photo scripts.
    Packed, the program starts itself (see program.py)."""
    return [python_exe(), str(SCRIPTS_DIR / script)]


def menu_command() -> list:
    """jxl-photo's menu, for a console of its own: that of the jxl-photo folder chosen in
    Settings, whose modes the page shows and whose presets Sync does; else the program's own."""
    from . import toolkit
    folder = toolkit.chosen()
    if folder:
        return [str(APP_DIR / f"{MENU}.exe") if FROZEN else python_exe(), str(Path(folder) / "jxl_photo.py")]
    return [str(APP_DIR / f"{MENU}.exe")] if FROZEN else [python_exe(), str(SCRIPTS_DIR / "jxl_photo.py")]


def child_command(helper: str) -> list:
    """The start of a command line that runs one of the window's own helpers."""
    if FROZEN:
        return [sys.executable, "--child", helper]
    return [python_exe(), str(GUI_DIR / f"{helper}.py")]


# --- the tools --------------------------------------------------------------------

def _ansi_safe(path) -> bool:
    """Does this path survive the old code page of Windows?"""
    try:
        str(path).encode("mbcs", "strict")
        return True
    except (UnicodeEncodeError, LookupError):
        return False


def _short_path(path) -> str:
    import ctypes
    buf = ctypes.create_unicode_buffer(32768)
    n = ctypes.windll.kernel32.GetShortPathNameW(str(path), buf, len(buf))
    return buf.value if 0 < n < len(buf) else ""


def _exiftool_dir(bundled: Path) -> Path:
    """ExifTool's starter finds its own files through the old code page, so in
    a folder named in Japanese it fails where the other tools work. The short
    name of the folder solves it on drives that have them; elsewhere a copy is
    made once in the first place with a plain name."""
    if not bundled.is_dir() or _ansi_safe(bundled):
        return bundled
    short = _short_path(bundled)
    if short and _ansi_safe(short):
        return Path(short)
    try:
        version = (bundled / "VERSION.txt").read_text("utf-8").strip()
    except OSError:
        version = "copy"
    for base in (data_dir(), Path(os.environ.get("ProgramData") or "C:/ProgramData") / "jxl-photo-gui"):
        if not _ansi_safe(base):                    # a user's folder named in Japanese
            try:
                base.mkdir(parents=True, exist_ok=True)
            except OSError:
                continue
            base = Path(_short_path(base) or base)
            if not _ansi_safe(base):
                continue
        target = base / f"exiftool-{version}"
        if (target / "exiftool.exe").is_file():
            return target
        tmp = base / f"exiftool-{version}.{os.getpid()}.tmp"
        try:
            shutil.copytree(bundled, tmp)
            os.replace(tmp, target)                 # whole, or not there
            return target
        except OSError:
            shutil.rmtree(tmp, ignore_errors=True)
            if (target / "exiftool.exe").is_file():     # another start was quicker
                return target
    return bundled


_dirs, _dirs_lock = None, threading.Lock()


def tool_dirs() -> list:
    global _dirs
    with _dirs_lock:
        if _dirs is None:
            all_ = [] if TOOLS_DIR is None else [
                TOOLS_DIR / "libjxl", _exiftool_dir(TOOLS_DIR / "exiftool"),
                TOOLS_DIR / "imagemagick", TOOLS_DIR]
            _dirs = [str(d) for d in all_ if d.is_dir()]
        return _dirs


def child_env() -> dict:
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join(tool_dirs() + [env.get("PATH", "")])
    if TOOLS_DIR and (TOOLS_DIR / "imagemagick").is_dir():
        env["MAGICK_HOME"] = str(TOOLS_DIR / "imagemagick")     # its settings are there
    # A child that is stopped halfway leaves its passing files: in the cache
    # they go with it.
    try:
        tmp = cache_dir() / "tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        env["TEMP"] = env["TMP"] = str(tmp)
    except OSError:
        pass
    env["JXLPHOTO_LOG_DIR"] = str(logs_dir())
    env["JXLPHOTO_ASIDE_RECEIPTS"] = str(aside_dir())       # which originals left the library, also where their dated folder was deleted by hand
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["JXLGUI_CHILD"] = "1"                               # who starts a script by its path: this window (program.py)
    return env


def version_of(file) -> str:
    """The version one of the jxl-photo scripts names; "" when it names none."""
    try:
        with open(file, "rb") as f:
            m = re.search(rb'^TOOLKIT_VERSION = "([^"\r\n]{1,40})"', f.read(1 << 16), re.M)
    except OSError:
        return ""
    return m.group(1).decode("ascii", "replace") if m else ""


@functools.lru_cache(maxsize=None)
def version() -> str:
    """This program's own version: that of the scripts it comes with. It is
    written there and nowhere else (package/build.py takes it from there too)."""
    return version_of(SCRIPTS_DIR / "jxl_photo_common.py")


# Where a jxl-photo keeps the originals it has set aside: this name, below it a
# folder for each day, and in one of the two its journal. In there they are no
# photos of the library any more. The scripts pass over it in the same way
# (jxl_photo_common.py: ASIDE_FOLDER, _AsideSieve; tests/test_gui_aside.py).
ASIDE, ASIDE_JOURNAL = "jxl-photo set aside", "jxlphoto_set_aside.jsonl"


def aside_dir() -> Path:
    """Where the page that frees space keeps its lists, and a copy of each journal (aside.py)."""
    return data_dir() / "aside"


def renamed_dir() -> Path:
    """Where the lists and answers of renamed.py lie while it is at work."""
    return data_dir() / "renamed"


def in_order_dir() -> Path:
    """One folder for each press of "Care of the archive": what was asked, and what became of each file (in_order.py)."""
    return data_dir() / "in_order"


def events_file() -> Path:
    """What event_name.py keeps: which two folders are not one event, and the press that is at work."""
    return data_dir() / "events.json"


# What tiff-workflow keeps or left unfinished: in there or named so, a TIFF is no photo, nor is
# the JXL that was made of it (jxl_photo_common.py: TIFF_WORKFLOW_KEEPS, _unfinished_by_tiff_workflow;
# tests/test_gui_tiff_workflow.py).
KEEPS = frozenset({"old_tiffs", "old_tiff", "old_padded"})
_UNFINISHED = re.compile(r"\.([0-9a-f]{8}_[0-9a-f]{12})\.(?:tiff?|jxl)$", re.I), re.compile(r"^([0-9a-f]{8}_[0-9a-f]{12})_.+\.(?:tiff?|jxl)$", re.I)


def of_tiff_workflow(name, rel="") -> bool:
    """name: of a TIFF or JXL; rel: its folder below the one that was given."""
    return not KEEPS.isdisjoint(rel.lower().split(os.sep)) or any(m and not m[1].replace("_", "").isdigit() for m in (_UNFINISHED[0].search(name), _UNFINISHED[1].match(name)))


def is_aside(folder) -> bool:
    """Is this such a folder? For a search on its way down, so only this folder
    and the one above it are asked. By the journal: a folder of somebody's with
    the same name is searched. One that can't be looked at counts as yes."""
    f = str(folder)
    if ASIDE not in map(str.lower, (os.path.basename(f), os.path.basename(os.path.dirname(f)))):
        return False
    try:
        os.stat(os.path.join(f, ASIDE_JOURNAL))
        return True
    except (FileNotFoundError, NotADirectoryError):
        return False
    except (OSError, ValueError):
        return True


def in_aside(folder) -> bool:
    """The same for the folder a search begins with: any of those around it."""
    f = os.path.abspath(str(folder))
    return ASIDE in f.lower() and any(map(is_aside, (f, *map(str, Path(f).parents))))


def example_steps() -> Path:
    """The steps file that comes with the program, for the user to copy."""
    return (APP_DIR if FROZEN else GUI_DIR / "package") / "example" / "today_steps.json"


def toolkit_env(logs, folder="") -> dict:
    """For a preset of the user's own jxl-photo folder: his environment, as at
    his prompt. The wizard notes down the tools it finds, so this program's own
    come after everything on his PATH: used only where he has none. For the
    scripts this program comes with (folder) its own come first, as in its menu."""
    env = child_env()
    if folder and os.path.normcase(os.path.realpath(folder)) == os.path.normcase(os.path.realpath(SCRIPTS_DIR)):
        return _plain(env, logs)
    mine = os.environ.get("PATH", "")
    env["PATH"] = os.pathsep.join([mine] + tool_dirs())
    if shutil.which("magick", path=mine):
        env.pop("MAGICK_HOME", None)
        if os.environ.get("MAGICK_HOME"):
            env["MAGICK_HOME"] = os.environ["MAGICK_HOME"]
    return _plain(env, logs)


def _plain(env, logs):
    env["JXLPHOTO_LOG_DIR"] = str(logs)
    env["COLUMNS"], env["NO_COLOR"] = "2000", "1"           # whole lines, nothing but text
    env.pop("FORCE_COLOR", None)
    if not FROZEN:                                          # how its processes learn to stop
        env["PYTHONPATH"] = os.pathsep.join(
            [str(GUI_DIR / "site")] + [p for p in [os.environ.get("PYTHONPATH")] if p])
    return env


def tool(name: str, masters=False):
    """The program that runs under this name: the copy chosen in jxl-photo, else
    the program's own, else the one on PATH. A chosen one that is gone is a
    Problem, never another copy (programs.py)."""
    from . import programs
    chosen = programs.path_of(name, masters)
    if chosen:
        return chosen
    found = shutil.which(name, path=os.pathsep.join(tool_dirs() + [os.environ.get("PATH", "")]))
    if not found and not FROZEN:                    # the measuring programs of the last build here
        found = shutil.which(name, path=str(APP_DIR / "dist" / "jxl-photo" / "tools" / "libjxl"))
    return found

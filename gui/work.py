"""Where the window puts what it needs only for a moment: the pieces and the
results Compare looks at, the lossless copy a smaller copy is made from.

By default that is `cache` in the program's own data folder. The user may name
another folder; in it the window makes one folder of its own (NAME), and in that
one a folder for each window that is open. Each holds a mark (MARK), locked as
long as its window lives. The rules, and tests/test_gui_work.py has one for
each line of the tables there:

- Nothing is written outside that folder, and nothing is removed that has not
  the exact name AND the mark. No link is ever followed.
- check() says why a folder cannot serve. settle() asks again before each piece
  of work, never in the middle of one: a folder that is gone, full or read-only
  gives way to the usual place, and the page says so.
- What a crash left has a mark nobody holds: the next start takes it away.
"""
import contextlib
import ctypes
import os
import re
import shutil
import threading
import time
import uuid
from pathlib import Path

from . import paths, toolkit
from .calls import Call, Place, Problem

NAME = "jxl-photo temporary files"
MARK = "made by jxl-photo.txt"
FIRST = "jxl-photo made this folder for files it needs only for a moment"
SAYS = FIRST + ".\nIt empties and removes it by itself. These are not your photos.\n"
OWN = re.compile(r"w\d{1,10}-[0-9a-f]{12}")          # a window's folder, the whole name
GB = 1 << 30
LONGEST = 100                                        # of a chosen folder: names of photos still have to fit behind it
ROOM_CHOSEN, ROOM_NOW = 2 * GB, GB // 2              # free at the least: to be chosen, and to go on being used
PHOTOS = (".tif", ".tiff", ".jxl", ".jpg", ".jpeg", ".jpe", ".jfif", ".png", ".heic", ".hif", ".avif", ".webp", ".psd", ".psb",
          ".dng", ".nef", ".nrw", ".cr2", ".cr3", ".arw", ".raf", ".orf", ".rw2", ".pef", ".fff", ".3fr", ".iiq")


class _Held:
    """This window's own folder in one place, with its mark locked."""

    def __init__(self, base):
        self.path = Path(base) / f"w{os.getpid()}-{uuid.uuid4().hex[:12]}"
        _again(lambda: os.makedirs(self.path))
        self.mark = open(self.path / MARK, "x+b")
        try:
            _lock(self.mark)
            self.mark.write(SAYS.encode())           # after the lock: a mark with words in it is held or left over
            self.mark.flush()
        except OSError:                              # full: what is begun goes again
            self.let_go()
            raise
        _not_indexed(self.path)

    def there(self):
        return (self.path / MARK).is_file()

    def close(self):
        try:
            self.mark.close()
        except OSError:                              # the disk went first
            pass

    def let_go(self):
        """Is it gone? Not while a program that was just stopped still has a file open."""
        self.close()
        _remove(self.path)
        _leave(self.path.parent)
        return not self.path.exists()


takes_temp = False                                   # app.py: this program's own passing files (tempfile) go there too
_over = False                                        # the program ends: nothing is made any more


def _again(f):
    """f(), and again when it fails: another window that ends in this instant
    may take the empty folder around the windows' own away."""
    for wait in (0.02, 0.05, 0.1, 0.2, 0.4, None):
        try:
            return f()
        except OSError as e:
            if wait is None or e.errno == 28:
                raise
            time.sleep(wait)


_lock_ = threading.RLock()
_users, _used_ = 0, threading.Condition()
_held = {}                                           # place -> _Held: the one in use, and those from before a change
_chosen, _for = "", None                             # the user's folder that is in use, "" for the usual place


def usual():
    return paths.data_dir() / "cache"


def _base():
    return Path(_chosen) / NAME if _chosen and _for == paths.data_dir() else usual()


def folder() -> Path:
    """This window's own folder, made when it is first asked for."""
    with _lock_:
        if _over:
            raise OSError("the program is closing")
        base = _base()
        h = _held.get(base)
        if h is None:
            try:
                h = _held[base] = _Held(base)
            except OSError:                          # not even there: whoever writes will say it
                return base / str(os.getpid())
        return h.path


def settle(chosen, known=(), stay=True):
    """Which place is used from now on. "" and nothing said, or why the chosen
    folder is not (a word of the page): the usual place then takes over.
    stay: not when it is full and the usual place has no more room."""
    global _chosen, _for
    why = check(chosen, known, now=True) if chosen else ""
    if stay and why == "work.full" and free(usual()) <= free(chosen):
        why = ""
    with _lock_:
        was = _base()
        _chosen, _for = "" if why else chosen, paths.data_dir()
        h = _held.get(was)
        if h and not h.there():                      # its disk is gone, or somebody cleaned up
            h.close()
            del _held[was]
        if _chosen:
            try:
                _held.get(_base()) or _held.setdefault(_base(), _Held(_base()))
            except OSError:
                _chosen, why = "", "work.readonly"
        if takes_temp:
            import tempfile
            tempfile.tempdir = paths.child_env()["TEMP"]
    return why


def there():
    """Is the folder in use still where it was? A stick, a disk, another hand."""
    with _lock_:
        h = _held.get(_base())
        return h is None or h.there()


@contextlib.contextmanager
def using():
    """Around work with passing files that nobody else waits for: "empty it
    now" waits until it has ended."""
    global _users
    with _used_:
        _users += 1
    try:
        yield
    finally:
        with _used_:
            _users -= 1
            _used_.notify_all()


def chosen_now():
    return _chosen if _for == paths.data_dir() else ""


# --- may this folder serve? ---------------------------------------------------------------

def check(folder, known=(), now=False):
    """"" or why not. known: folders of photos the window knows of. now: it was
    chosen before and is asked again; only what may have changed is looked at."""
    f = os.path.abspath(folder)
    if not os.path.isdir(f):
        return "work.gone"
    real = _real(f)
    kind = drive_type(f)
    if kind == 4 or real.startswith("\\\\"):
        return "work.network"
    if kind == 2:
        return "work.stick"
    if "%" in f:
        return "work.percent"
    if units(f) > LONGEST:
        return "work.long"
    if paths.FROZEN and (_within(real, _real(paths.APP_DIR)) or _within(f, str(paths.APP_DIR))):
        return "work.program"
    if any(_within(p, _real(k)) or _within(p, k) for k in known if k for p in (f, real)):
        return "work.photos"
    if not now:
        if any(_within(real, c) or _within(f, c) for c in cloud_folders()) or _cloud_mark(real):
            return "work.cloud"
        if _photos_around(f):
            return "work.photos"
    try:
        _try(f)
    except OSError as e:
        return "work.full" if e.errno == 28 else "work.readonly"
    if 0 < free(f) < (ROOM_NOW if now else ROOM_CHOSEN):
        return "work.full"
    return ""


def _try(f):
    """Write a few bytes there, in a folder of the window's own."""
    base = Path(f) / NAME
    had = base.is_dir()

    def write():
        base.mkdir(exist_ok=True)
        n = base / f"w{os.getpid()}-{uuid.uuid4().hex[:12]}.try"
        with open(n, "xb") as t:
            t.write(b"?" * 4096)
            t.flush()
        os.unlink(n)
    try:
        _again(write)
    finally:
        if not had:
            _leave(base)


def _photos_around(f):
    """Do photos lie directly in this folder, or in one it is inside?"""
    p = Path(f)
    for d in (p, *p.parents):
        if d.parent == d and d != p:                 # the drive itself: a stray picture there says nothing
            return False
        try:
            with os.scandir(d) as es:
                for n, e in enumerate(es):
                    if n > 5000:
                        break
                    if e.name.lower().endswith(PHOTOS) and e.is_file():
                        return True
        except OSError:
            pass
    return False


def units(p):
    return len(str(p).encode("utf-16-le", "surrogatepass")) // 2


def _real(p):
    try:
        r = os.path.realpath(p)
    except OSError:
        r = os.path.abspath(p)
    return r[4:] if r.startswith("\\\\?\\") and not r.startswith("\\\\?\\UNC") else r


def _within(p, folder):
    a, b = (os.path.normcase(os.path.abspath(x)).rstrip("\\/") + os.sep for x in (p, folder))
    return a.startswith(b)


def inside(p):
    """Is this a place of the window's own passing files, of any window?"""
    return any(_within(x, y) for x in (p, _real(p)) for y in {str(usual()), str(_base())})


def is_ours(d):
    """A folder with the exact name and the mark: a window's own, not photos."""
    if not OWN.fullmatch(os.path.basename(str(d))):
        return False
    try:
        with open(os.path.join(d, MARK), "rb") as f:
            return f.read(len(FIRST)) == FIRST.encode()
    except OSError:
        return False


# --- cleaning ---------------------------------------------------------------------------------

def _lock(f):
    import msvcrt
    f.seek(1 << 20)                                  # behind its end, so the words can be read meanwhile
    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    f.seek(0)


def _alive(d):
    """Is the window that made this folder still there? It holds the mark."""
    try:
        with open(os.path.join(d, MARK), "r+b") as f:
            _lock(f)
        return False
    except FileNotFoundError:
        return False
    except OSError:
        return True


def _is_link(p):
    return os.path.islink(p) or os.path.isjunction(p)


def _remove(d):
    """The whole folder; the mark goes last, so what is left stays ours. rmtree
    removes a link and never what it leads to."""
    empty(d)
    try:
        if set(os.listdir(d)) <= {MARK}:
            os.unlink(os.path.join(d, MARK))
            os.rmdir(d)
    except OSError:
        pass


def empty(d):
    try:
        names = [e for e in os.scandir(d) if e.name != MARK]
    except OSError:
        return
    for e in names:
        try:
            if e.is_junction():
                os.rmdir(e.path)
            elif e.is_dir(follow_symlinks=False):
                shutil.rmtree(e.path, ignore_errors=True)
            else:
                os.unlink(e.path)
        except OSError:
            pass


def _leave(base):
    """The folder around the windows' own, when the last of them is gone."""
    if Path(base).name == NAME:
        try:
            os.rmdir(base)                           # refused as long as anything is in it
        except OSError:
            pass


def _runs(base):
    """The windows' folders in this place, by name and mark."""
    try:
        if _is_link(base):
            return []
        with os.scandir(base) as es:
            return [Path(e.path) for e in es if e.is_dir(follow_symlinks=False) and not e.is_junction() and is_ours(e.path)]
    except OSError:
        return []


def clean(places=()):
    """Takes away what windows that are gone left behind: in the usual place, and
    in the folders the user chose."""
    for base in [usual(), *(Path(p) / NAME for p in places if p)]:
        for d in _runs(base):
            if not _alive(d):
                _remove(d)
        _leave(base)
    try:                                             # as this program made them until 2026-12-23: a process number
        old = [e for e in os.scandir(usual()) if e.name.isdigit() and e.is_dir(follow_symlinks=False) and not e.is_junction()]
    except OSError:
        return
    for e in old:
        if not paths._alive(int(e.name)):
            shutil.rmtree(e.path, ignore_errors=True)


def empty_now(places=()):
    """All of this window's, and what others left. The folders themselves stay:
    programs that are open have their TEMP there."""
    with _used_:
        _used_.wait_for(lambda: not _users, 30)      # held until all is empty: nobody begins meanwhile
        _empty_mine()
    clean(places)


def _empty_mine():
    with _lock_:
        for h in _held.values():
            for _ in range(20):                      # a program that was just stopped lets go of its file in a moment
                empty(h.path)
                try:
                    if len(os.listdir(h.path)) <= 1:
                        break
                except OSError:
                    break
                time.sleep(0.1)
            if h.there():
                (h.path / "tmp").mkdir(exist_ok=True)


def leave(over=False):
    """At the end of the program (over: nothing is made after this). What can't
    be removed keeps its mark: the next start does it."""
    global _over
    with _lock_:
        _over, left = over, list(_held.values())
        for _ in range(30):
            left = [h for h in left if not h.let_go()]
            if not left:
                break
            time.sleep(0.1)
        _held.clear()


# --- what the page shows --------------------------------------------------------------------------

def size(d):
    n, todo = 0, [str(d)]
    while todo:
        try:
            with os.scandir(todo.pop()) as es:
                for e in es:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            if not e.is_junction():
                                todo.append(e.path)
                        elif e.name != MARK:
                            n += e.stat(follow_symlinks=False).st_size
                    except OSError:
                        pass
        except OSError:
            pass
    return n


def used(places=()):
    """(bytes that "empty" would take away, bytes of other windows)."""
    mine = theirs = 0
    own = {os.path.normcase(h.path) for h in _held.values()}
    for base in {str(b): b for b in [usual(), *(Path(p) / NAME for p in places if p)]}.values():
        for d in _runs(base):
            if os.path.normcase(d) not in own and _alive(d):
                theirs += size(d)
            else:
                mine += size(d)
    return mine, theirs


def free(p):
    """Free bytes there; 0: not known. The folder need not exist yet."""
    p = Path(p)
    while not p.exists() and p.parent != p:
        p = p.parent
    try:
        return shutil.disk_usage(p).free
    except OSError:
        return 0


def drive(p):
    return os.path.splitdrive(os.path.abspath(p))[0].upper()


# --- disks ----------------------------------------------------------------------------------------

def away(places):
    """The first drive or share of these that does not answer now: pulled out, a card taken from its reader, the
    network lost; "" when all do. One that sleeps wakes up for it. "No right to look" is an answer too."""
    for d in dict.fromkeys(map(drive, places)):
        try:
            os.stat(d + "\\")
        except OSError as e:
            if getattr(e, "winerror", None) not in (5, 32, 33):      # (21, "not ready", is a PermissionError in Python)
                return d
    return ""

def drive_type(p):
    """2 a stick or card, 3 fixed, 4 network, 5 a disc, 6 in memory; 0 not known."""
    d = os.path.splitdrive(os.path.abspath(p))[0]
    if d.startswith("\\\\"):
        return 4
    try:
        return ctypes.windll.kernel32.GetDriveTypeW(d + "\\")
    except (AttributeError, OSError):
        return 0


def disk(p):
    """(which disks it lies on, does it turn?) as Windows says: a set of numbers,
    and True for a hard disk, False for an SSD, None when it does not say."""
    d = drive(p)
    if not re.fullmatch("[A-Z]:", d):
        return frozenset(), None
    k = ctypes.WinDLL("kernel32")
    k.CreateFileW.restype = ctypes.c_void_p
    h = k.CreateFileW("\\\\.\\" + d, 0, 3, None, 3, 0, None)      # no right to read or write is asked for
    if h in (None, ctypes.c_void_p(-1).value):
        return frozenset(), None
    try:
        got = ctypes.c_uint32()
        buf = (ctypes.c_uint32 * 256)()
        ok = k.DeviceIoControl(ctypes.c_void_p(h), 0x560000, None, 0, buf, ctypes.sizeof(buf), ctypes.byref(got), None)
        numbers = frozenset(buf[2 + 6 * i] for i in range(min(buf[0], 40))) if ok else frozenset()
        ask, said = (ctypes.c_uint32 * 3)(7, 0, 0), (ctypes.c_uint32 * 3)()       # does seeking cost time?
        ok = k.DeviceIoControl(ctypes.c_void_p(h), 0x2D1400, ask, 12, said, 12, ctypes.byref(got), None)
        return numbers, bool(said[2] & 255) if ok and got.value >= 9 else None
    finally:
        k.CloseHandle(ctypes.c_void_p(h))


def drives():
    """The fixed drives of this computer: ["C:", ...]."""
    try:
        bits = ctypes.windll.kernel32.GetLogicalDrives()
    except (AttributeError, OSError):
        return []
    return [f"{chr(65 + i)}:" for i in range(26) if bits >> i & 1 and drive_type(f"{chr(65 + i)}:\\") == 3]


def slow_beside(photos, disk=disk, drives=drives, free=free):
    """The passing files and the photos on one hard disk, and an SSD with room
    is there: {"drive", "better", "free"}. Else None, also when Windows does not
    say what kind of disk it is."""
    if not photos:
        return None
    here, turns = disk(str(_base()))
    if not turns or not here & disk(photos)[0]:
        return None
    best = max(((free(d + "\\"), d) for d in drives() if disk(d + "\\")[1] is False), default=(0, ""))
    return {"drive": drive(_base()), "better": best[1], "free": best[0]} if best[0] >= 20 * GB else None


# --- folders a cloud program copies to the internet ------------------------------------------------

def cloud_folders():
    out = [os.environ.get(k) for k in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial")]
    for base in ("APPDATA", "LOCALAPPDATA"):
        d = paths.read_json(Path(os.environ.get(base) or "") / "Dropbox" / "info.json") if os.environ.get(base) else {}
        out += [v.get("path") for v in d.values() if isinstance(v, dict)]
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\SyncRootManager") as k:
            for i in range(winreg.QueryInfoKey(k)[0]):
                try:
                    with winreg.OpenKey(k, winreg.EnumKey(k, i) + r"\UserSyncRoots") as u:
                        out += [winreg.EnumValue(u, n)[1] for n in range(winreg.QueryInfoKey(u)[1])]
                except OSError:
                    pass
    except (ImportError, OSError):
        pass
    return [p for p in out if isinstance(p, str) and os.path.isabs(p)]


def in_cloud(p, roots=None):
    """Does a cloud program keep this folder, as far as the window can tell? The
    scripts ask in more ways (jxl_photo_common.py: _in_cloud); both must say no."""
    real = _real(p)
    return any(_within(x, c) for x in (real, os.path.abspath(p)) for c in (cloud_folders() if roots is None else roots)) or _cloud_mark(real)


def _cloud_mark(p):
    """Google Drive is a drive of its own; other files wait in the cloud until they are read."""
    name = ctypes.create_unicode_buffer(261)
    try:
        ctypes.windll.kernel32.GetVolumeInformationW(drive(p) + "\\", name, 261, None, None, None, None, 0)
        at = ctypes.windll.kernel32.GetFileAttributesW(str(p)) & 0xFFFFFFFF
    except (AttributeError, OSError):
        return False
    return "google drive" in name.value.lower() or (at != 0xFFFFFFFF and bool(at & 0x440000))


def _not_indexed(p):
    """Windows Search has no business in there."""
    try:
        k = ctypes.windll.kernel32
        k.SetFileAttributesW(str(p), (k.GetFileAttributesW(str(p)) & 0xFFFF) | 0x2000)
    except (AttributeError, OSError):
        pass


# --- what the page asks of it (server.py) ------------------------------------------------------

def call_work(app, b):
    """Where passing files go: {do: "pick" | "usual" | "empty"}, or only what
    there is to say about it."""
    do = b.get("do")
    if do in ("pick", "usual", "empty"):
        if app.working:
            raise Problem("work.busy")
        if do == "empty":
            with app.work_lock:
                if app.working:
                    raise Problem("work.busy")
                app._empty()
        else:
            p = app.shell.pick_folder(str(b.get("title") or "")[:120]) if do == "pick" else ""
            if do == "pick" and not p:
                return {"cancelled": True}
            why = check(p, _photo_folders(app)) if p else ""
            if why:
                raise Problem(why, p)
            with app.work_lock:
                if app.working:                      # it began while the dialog was open
                    raise Problem("work.busy")
                old = app.settings["work"]
                if old and os.path.normcase(old) != os.path.normcase(p):
                    app.settings["works"] = [old, *(x for x in app.settings["works"] if x != old)][:8]
                app.settings["work"] = p
                app.save_settings()
                app._settle()
    return _said(app)


def _said(app):
    at = str(folder())
    mine, theirs = used(app.work_places())
    chosen = chosen_now()
    return {"chosen": app.settings["work"], "at": chosen or str(usual()), "usual": not chosen, "why": app.work_why,
            "used": mine, "theirs": theirs, "free": free(at), "drive": drive(at), "turns": disk(at)[1],
            "busy": app.working, "data": str(paths.data_dir()), "sync": _sync_places(app) if app.today.folder and not toolkit.is_own(app.today.folder) else None}


def _sync_places(app):
    """The two folders of the user's own jxl-photo, as his presets use them."""
    out = {}
    for k in ("staging", "temp"):
        by = {}
        for p in app.today.presets:
            by.setdefault(p.get(k) or "", []).append(p["name"])
        out[k] = [{"path": f, "presets": n, "there": bool(f) and os.path.isdir(f), "free": free(f) if f and os.path.isdir(f) else 0,
                   "drive": drive(f) if f else ""} for f, n in by.items()]
    return {**out, "reading": app.today.reading, "n": len(app.today.presets)}


def _photo_folders(app):
    """Folders of photos the window knows of: what Sync reads and writes,
    and what is open."""
    known = {r[k] for p in app.today.presets for r in p["rows"] for k in ("src", "dst") if r[k]}
    if app.col:
        known |= {os.path.dirname(i.path) for i in list(app.col.items)}
        if app.col.is_folder and os.path.dirname(app.col.root) != app.col.root:
            known.add(app.col.root)
    return known


CALLS = (Call("work", call_work),)                   # what changes the folder waits for the end of a run: "work.busy"
PLACES = (Place("work", lambda app, b: str(folder())),)

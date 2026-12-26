"""Is there a copy of these files in the user's backup? photo-backup's own list
(catalog.sqlite), which is only read, says where each copy should lie; the copy
itself says the rest: it is read whole, and compared with the file byte for byte.

Three answers, and "can't be told" is never shown as one of the others:

    yes      the list has this very file (same place, size and date), its copy lies
             on another disk, and was the same to the last byte just now
    no       the list was read, and has no such file, or an older one; or the copy is
             gone, damaged, or never was what the list says
    unknown  no backup was named, its drive is away, its list is busy, broken, or of
             another version; a copy can't be read; it lies on the same disk as the
             photos (that is no backup), or Windows does not say on which disk it lies

The place in the list may have another drive letter: photo-backup keeps the one a
library had when a file was copied, and the bytes prove more than a letter does.
"""
import ctypes
import os
import sqlite3
from pathlib import Path
from urllib.parse import quote

FOLDER, LIST = "_photo_backup", "catalog.sqlite"
VERSIONS = ("1", "2", "3")                           # of that list; the table asked here is the same in all of them
PIECE = 4 << 20                                      # read at once, of the file and of its copy


class Stopped(Exception):
    """Somebody pressed Stop while copies were read."""


def plain(p):
    """Without Windows' prefix for long paths."""
    s = str(p)
    return "\\\\" + s[8:] if s.startswith("\\\\?\\UNC\\") else s[4:] if s.startswith("\\\\?\\") else s


def norm(p):
    return os.path.normcase(os.path.normpath(plain(p)))


def long(p):
    s = os.path.abspath(plain(p))
    return "\\\\?\\UNC\\" + s[2:] if s.startswith("\\\\") else "\\\\?\\" + s


def home(folder):
    """The backup a folder is, or lies at the top of; "" when it is none."""
    f = os.path.normpath(folder) if folder else ""
    if os.path.basename(f).lower() == FOLDER:
        f = os.path.dirname(f)
    return f if f and os.path.isfile(os.path.join(f, FOLDER, LIST)) else ""


def problem(folder):
    """Why nothing can be told from this backup now: "" or a word of the page."""
    if not folder:
        return "none"
    try:
        os.stat(os.path.splitdrive(folder)[0] + "\\")
    except OSError:
        return "away"
    if not home(folder):
        return "gone"
    try:
        _open(folder).close()
    except (OSError, sqlite3.Error, ValueError):
        return "unread"
    return "" if disks(folder) else "which_disk"


def uri(f):
    """The address of a list for SQLite, only to be read. SQLite refuses the name of a
    server where the web has one, so a place on the network has four strokes: file:////NAS/share/..."""
    s = plain(f)
    return "file:" + ("//" if s.startswith("\\\\") else "///") + quote(s.replace("\\", "/"), safe="/:") + "?mode=ro"


def _open(folder):
    """Read only, and never past a write that was cut (SQLite then refuses: that is for photo-backup to mend)."""
    f = Path(folder) / FOLDER / LIST
    if (f.parent / (LIST + "-journal")).exists():
        raise ValueError("being written, or cut")
    c = sqlite3.connect(uri(os.path.abspath(f)), uri=True, timeout=2)
    try:
        v = c.execute("SELECT v FROM meta WHERE k='schema_version'").fetchone()
        if not v or str(v[0]) not in VERSIONS:
            raise ValueError("another version")
        return c
    except BaseException:
        c.close()
        raise


# --- on which disk ----------------------------------------------------------------------

VIRTUAL = (9, 14, 15, 16)                            # STORAGE_BUS_TYPE: a disk of the network (iSCSI), one that is a file on another one, one of a pool of disks: which disk it really is, nobody says


def disks(p):
    """The numbers of the disks a file or folder really lies on, wherever a junction, a mounted
    folder, a link or a `subst` letter leads. Empty when Windows does not say: a place on the network,
    a drive that a program plays, a disk that is a file itself."""
    k = ctypes.WinDLL("kernel32")
    k.CreateFileW.restype = ctypes.c_void_p

    def opened(name, how, do):
        h = k.CreateFileW(name, 0, 7, None, 3, how, None)      # no right to read or write is asked for
        if h in (None, ctypes.c_void_p(-1).value):
            return None
        try:
            return do(ctypes.c_void_p(h))
        finally:
            k.CloseHandle(ctypes.c_void_p(h))

    def volume(h):                                   # by the volume's own name, not by a letter
        buf = ctypes.create_unicode_buffer(33000)
        n = k.GetFinalPathNameByHandleW(h, buf, len(buf), 1)
        return buf.value[:buf.value.index("}") + 1] if 0 < n < len(buf) and buf.value.startswith("\\\\?\\Volume{") and "}" in buf.value else None

    def numbers(h):
        got, buf = ctypes.c_uint32(), (ctypes.c_uint32 * 256)()
        if not k.DeviceIoControl(h, 0x560000, None, 0, buf, ctypes.sizeof(buf), ctypes.byref(got), None) or not 0 < buf[0] <= 40:
            return frozenset()
        want, said = (ctypes.c_uint32 * 3)(0, 0, 0), (ctypes.c_uint32 * 256)()
        if not k.DeviceIoControl(h, 0x2D1400, want, 12, said, ctypes.sizeof(said), ctypes.byref(got), None) or got.value < 32 or said[7] in VIRTUAL:       # (STORAGE_DEVICE_DESCRIPTOR.BusType)
            return frozenset()
        return frozenset(buf[2 + 6 * i] for i in range(buf[0]))
    v = opened(long(p), 0x02000000, volume)
    return v and opened(v, 0, numbers) or frozenset()


def between(a, b):
    """Of two sets of disks: "" when they are surely others, else why a copy on one of them does not count."""
    return "which_disk" if not a or not b else "same_disk" if a & b else ""


class _Disks:
    """Asked once for each folder, in one piece of work."""

    def __init__(self):
        self.of = {}

    def __call__(self, f):
        if os.path.islink(long(f)):
            return disks(f)
        d = os.path.dirname(f)
        if d not in self.of:
            self.of[d] = disks(d)
        return self.of[d]


def apart(folder, files):
    """Why this backup does not count for any of these files, "" when it can for one. Quick: nothing is read."""
    on, there = _Disks(), disks(folder)
    why = {between(on(f), there) for f in files}
    return "" if "" in why or not why else "same_disk" if "same_disk" in why else "which_disk"


# --- the question itself -----------------------------------------------------------------------

def _place(p):
    """Without its letter."""
    return os.path.splitdrive(norm(p))[1]


def listed(folder, files):
    """{file: [(where its copy lies by the list, when it was copied)]}. files: [(path, size, mtime_ns)].
    The list is shut again before a copy is read: photo-backup may want to write. OSError, ValueError, sqlite3.Error."""
    want, out = {}, {f[0]: [] for f in files}
    for p, size, date in files:
        want.setdefault((_place(p), size, date), []).append(p)
    top = os.path.normcase(os.path.normpath(folder)).rstrip("\\") + "\\"
    c = _open(folder)
    try:
        # (no index holds the places: one way through the list, whatever its length)
        for end in {os.path.splitext(k[0])[1] for k in want}:
            for src, rel, size, date, at in c.execute("SELECT source_path, rel, size, mtime_ns, copied_at FROM files WHERE rel LIKE ? AND copied_at IS NOT NULL", ("%" + end,)):
                for p in want.get((_place(src), size, date), ()):
                    copy = os.path.normpath(os.path.join(folder, rel))
                    if os.path.normcase(copy).startswith(top):
                        out[p].append((copy, str(at)))
    finally:
        c.close()
    return out


def ask(folder, files, each=lambda done, of: None, stop=lambda: False):
    """({file: "yes", "no" or "unknown"}, why something could not be told or "", when the last of
    the copies was made: "2026-12-20T10:14:00" or "", {file: (its proven copy, the copy's date)}).
    files: [(path, size, mtime_ns)]. each(done, of): so many bytes of those on the list are done with. Raises Stopped."""
    every = {f[0]: "unknown" for f in files}
    why = problem(folder)
    if why:
        return every, why, "", {}
    try:
        rows = listed(folder, files)
    except (OSError, sqlite3.Error, ValueError, TypeError):
        return every, "unread", "", {}
    out, whys, last, held, on = {}, set(), "", {}, _Disks()
    of, all_ = sum(f[1] for f in files if rows[f[0]]), 0
    each(0, of)
    for p, size, date in files:
        said, done = "no", 0

        def read(n):
            nonlocal done, all_
            if stop():
                raise Stopped
            n = min(n, size - done)                  # (a second copy of it is no second file)
            done, all_ = done + n, all_ + n
            each(all_, of)
        for copy, at in rows[p]:
            try:
                if os.stat(long(copy)).st_size != size:
                    continue
                no = between(on(p), on(copy))
                when = None if no else _same(p, copy, size, date, read)
            except OSError as e:
                if away := problem(folder):          # not this copy is gone: the whole backup is
                    return every, away, "", {}
                if isinstance(e, FileNotFoundError):
                    continue
                no = "copy_unread"
            if no:
                said = "unknown"
                whys.add(no)
            elif when is not None:
                said, last, held[p] = "yes", max(last, at), (copy, when)
                break
        out[p] = said
        read(size - done if rows[p] else 0)
    left = [w for w in ("same_disk", "which_disk", "copy_unread") if w in whys] if "unknown" in out.values() else []
    return out, left[0] if left else "", last, held


def _same(f, copy, size, date, read):
    """The date of the copy when both are the same to the last byte, and the file is still the one that was
    asked about; None when not. Both are looked at once more after the last byte. OSError."""
    with open(long(f), "rb") as a, open(long(copy), "rb") as b:
        x, was = os.fstat(a.fileno()), os.fstat(b.fileno())
        if (x.st_size, x.st_mtime_ns) != (size, date) or was.st_size != size:
            return None
        while True:
            x, y = a.read(PIECE), b.read(PIECE)
            if x != y:
                return None
            if not x:
                break
            read(len(x))
    return was.st_mtime_ns if _dates(f, copy) == [(size, date), (size, was.st_mtime_ns)] else None


def _dates(*files):
    return [(s.st_size, s.st_mtime_ns) for s in (os.stat(long(f)) for f in files)]


def still(folder, files, held):
    """Those of the files whose proven copy still counts: size, date, place and disk of both are asked, nothing is read again."""
    out, on = set(), _Disks()
    for p, size, date in files if not problem(folder) else ():
        copy, when = held.get(p) or ("", 0)
        try:
            if copy and _dates(p, copy) == [(size, date), (size, when)] and not between(on(p), on(copy)):
                out.add(p)
        except OSError:
            pass
    return out

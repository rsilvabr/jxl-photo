"""Who else is running this jxl-photo folder now: the user's .bat, a prompt.

Two runs over one library lose no photo (the scripts see to that), but they
give false errors by the hundred, so the window does not start beside one. The
command lines of the programs that are running are read; none is touched.
"""
import ctypes
import ntpath
import os
import re

from . import menu, paths, toolkit

# Only what can run a script; an editor with the file open does not count. The
# programs of the package run those of their own folder: jxl-photo.exe (the window
# and, up to 2.x, the menu), jxl-photo-cui.exe, and the window's name before 3.0.
_PACKED = re.compile(r"(jxl-photo|jxl-photo-cui|jxl-photo-window)(\.exe)?", re.I)
_PYTHON = re.compile(r"(py|pyw|python[\w.]*)(\.exe)?|" + _PACKED.pattern, re.I)


def _looks(words):
    """Only the look at packed JPEGs (care.py), which writes nothing: another run with an answer does."""
    return {"--repair-jbrd", "--dry-run", "--answer"} <= set(words)


def _dlls():
    from ctypes import wintypes as w
    k, n, s = ctypes.WinDLL("kernel32"), ctypes.WinDLL("ntdll"), ctypes.WinDLL("shell32")
    k.OpenProcess.restype, k.OpenProcess.argtypes = w.HANDLE, [w.DWORD, w.BOOL, w.DWORD]
    k.CloseHandle.argtypes = k.LocalFree.argtypes = [ctypes.c_void_p]
    n.NtQueryInformationProcess.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.ULONG, ctypes.POINTER(w.ULONG)]
    s.CommandLineToArgvW.restype = ctypes.POINTER(w.LPWSTR)
    s.CommandLineToArgvW.argtypes = [w.LPCWSTR, ctypes.POINTER(ctypes.c_int)]
    return k, n, s, w


def commands():
    """[(process number, its words)] of every program that can be asked."""
    if os.name != "nt":
        return []
    k, n, s, w = _dlls()

    class Text(ctypes.Structure):
        _fields_ = [("length", w.USHORT), ("room", w.USHORT), ("at", ctypes.c_void_p)]
    size = 4096
    while True:
        pids, got = (w.DWORD * size)(), w.DWORD()
        ctypes.WinDLL("psapi").EnumProcesses(pids, ctypes.sizeof(pids), ctypes.byref(got))
        if got.value < ctypes.sizeof(pids):
            break
        size *= 4
    out, buf = [], ctypes.create_string_buffer(70000)
    for pid in pids[:got.value // 4]:
        h = k.OpenProcess(0x1000, False, pid) if pid else None      # QUERY_LIMITED_INFORMATION
        if not h:
            continue
        try:
            need = w.ULONG()
            if n.NtQueryInformationProcess(h, 60, buf, len(buf), ctypes.byref(need)):       # its command line
                continue
            t = Text.from_buffer(buf)
            line = ctypes.wstring_at(t.at, t.length // 2) if t.at and t.length else ""
        finally:
            k.CloseHandle(h)
        if line.strip():
            count = ctypes.c_int()
            a = s.CommandLineToArgvW(line, ctypes.byref(count))
            if a:
                out.append((pid, [a[i] for i in range(count.value)]))
                k.LocalFree(a)
    return out


def where(pid):
    """The folder a program works in; "" when that can't be told."""
    k, n, _, w = _dlls()
    k.ReadProcessMemory.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p]
    h = k.OpenProcess(0x0410, False, pid)            # QUERY_INFORMATION | VM_READ
    if not h or ctypes.sizeof(ctypes.c_void_p) != 8:
        return ""

    def read(at, size):
        b = ctypes.create_string_buffer(size)
        if not at or not k.ReadProcessMemory(h, at, b, size, None):
            raise OSError
        return b.raw
    try:
        info = (ctypes.c_size_t * 6)()               # ProcessBasicInformation; [1] is where its PEB lies
        if n.NtQueryInformationProcess(h, 0, info, ctypes.sizeof(info), None):
            return ""
        number = lambda b: int.from_bytes(b, "little")
        params = number(read(info[1] + 0x20, 8))     # its parameters, and in them its current folder
        text = read(params + 0x38, 16)
        return read(number(text[8:]), number(text[:2])).decode("utf-16-le")
    except (OSError, UnicodeDecodeError):
        return ""
    finally:
        k.CloseHandle(h)


def program_of(pid):
    """The whole path of a running program; "" when that can't be told."""
    k, _, _, w = _dlls()
    k.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
    h = k.OpenProcess(0x1000, False, pid)
    if not h:
        return ""
    try:
        buf, n = ctypes.create_unicode_buffer(32768), w.DWORD(32768)
        return buf.value if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
    finally:
        k.CloseHandle(h)


def _spelled_out(words, exe):
    """The commands of the packed program name no script ("jxl-photo.exe
    --run-preset SRGB", "jxl-photo.exe encode D:\\2024"): the one that runs, in
    the scripts folder beside the program. Where that can't be told, its bare name."""
    first = words[1].lower() if len(words) > 1 else ""
    script = menu.SCRIPTS.get(first) or (toolkit.WIZARD if first.startswith("-") and first not in menu.OURS else "")
    if not script or not _PACKED.fullmatch(ntpath.basename(words[0])):
        return words
    here = words[0] if ntpath.isabs(words[0]) else exe()
    return [words[0], ntpath.join(ntpath.dirname(here), "scripts", script) if here else script, *words[2 if first in menu.SCRIPTS else 1:]]


def what(words, folder, presets, programs, at=lambda: "", exe=lambda: ""):
    """What this command line does to the folder: a preset's or a script's
    name, "" for nothing. The wizard starts the scripts with their whole path.
    The .bat writes bare names: those belong to the folder the program works in
    (at). Where that can't be told, a preset or a program of the routine counts.
    exe: the whole path of the program, asked only where the line lacks it."""
    words = _spelled_out(words, exe)
    here = at() if words and _PYTHON.fullmatch(ntpath.basename(words[0])) and \
        any(ntpath.basename(a).lower().endswith(".py") and not ntpath.isabs(a) for a in words[1:]) else ""
    if here:
        words = words[:1] + [ntpath.join(here, a) if a.lower().endswith(".py") and not ntpath.isabs(a) else a for a in words[1:]]
    if not words or not _PYTHON.fullmatch(ntpath.basename(words[0])):
        return ""
    norm = lambda p: ntpath.normcase(ntpath.normpath(p))
    # Of this program's own scripts only runs of a preset count: Compare and
    # Convert of any window use the same ones for single photos.
    rest, own = words[1:], toolkit.is_own(folder)
    preset = next((rest[i + 1] for i, a in enumerate(rest[:-1]) if a == "--run-preset"), "") or \
        next((a.split("=", 1)[1] for a in rest if a.startswith("--run-preset=")), "")
    if rest[:1] == ["--child"] and rest[1:2] != ["first"]:
        return ""                                    # a window that reads the presets
    for a in rest:
        name, there = ntpath.basename(a).lower(), ntpath.dirname(norm(a))
        whole = ntpath.isabs(a) and there == norm(folder)
        if name == toolkit.WIZARD:
            if preset and (whole or (not ntpath.dirname(a) and preset in presets)):
                return preset                        # (without --run-preset it waits at its menu)
        elif name == "photo_origin_tag.py" and "--apply" in rest and (whole or norm(a) == norm("origin_tag/" + name) or
                                                                      there == norm(ntpath.join(folder, "origin_tag"))):
            return "TAG"
        elif name in toolkit.SCRIPTS and whole and "--serve" not in rest and not _looks(rest) and not own:
            return name
        elif name in [p.lower() for p in programs] and (whole or not ntpath.dirname(a)):
            return name
    return ""


def tag_running(folder):
    """Is photo-origin-tag writing into the TIFFs now? It holds one byte of its
    lock file as long as it does; reading that byte is refused then, and
    disturbs nobody. Asked are the one in this folder and the one that the user
    named in Settings (origin.py)."""
    named = paths.read_json(paths.settings_file()).get("origin")
    at = [os.environ.get("PHOTO_ORIGIN_TAG_LOG_DIR") or os.path.join(folder, "origin_tag", "Logs")]
    if isinstance(named, dict) and isinstance(named.get("path"), str):
        at.append(os.path.join(os.path.dirname(named["path"]), "Logs"))
    return any(map(_locked, at))


def _locked(d):
    try:
        with open(os.path.join(d, "photo_origin_tag.lock"), "rb", buffering=0) as f:
            f.seek(1 << 20)
            f.read(1)
    except FileNotFoundError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return False


def _parents():
    """{process number: that of who started it} of all programs."""
    from ctypes import wintypes as w

    class Entry(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD), ("heap", ctypes.c_size_t), ("module", w.DWORD),
                    ("threads", w.DWORD), ("parent", w.DWORD), ("priority", w.LONG), ("flags", w.DWORD), ("exe", w.WCHAR * 260)]
    k, out = ctypes.WinDLL("kernel32"), {}
    k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    snap, e = ctypes.c_void_p(k.CreateToolhelp32Snapshot(2, 0)), Entry(size=ctypes.sizeof(Entry))
    more = k.Process32FirstW(snap, ctypes.byref(e))
    while more:
        out[e.pid] = e.parent
        more = k.Process32NextW(snap, ctypes.byref(e))
    k.CloseHandle(snap)
    return out


_WINDOW = re.compile(r"jxl_photo_gui\.pyw", re.I)


def at_work():
    """[(process number, its words)]: each run of the scripts now that no
    window started for single photos. Those of a window note down what they make
    (begun.py); a preset it runs is somebody's run like any other."""
    all_, out = commands(), []
    by, up = dict(all_), None
    for pid, words in all_:
        if pid == os.getpid() or not words or not _PYTHON.fullmatch(ntpath.basename(words[0])):
            continue
        words = _spelled_out(words, lambda: program_of(pid))
        if not any(ntpath.basename(a).lower() in toolkit.SCRIPTS for a in words[1:]) or _looks(words):
            continue
        if "--serve" in words or "--child" in words or any(ntpath.basename(a).lower() == "share.py" for a in words):
            up = _parents() if up is None else up
            p, seen = up.get(pid), {pid}
            while p in up and p not in seen and p != os.getpid() and not _is_window(by.get(p)):
                seen.add(p)
                p = up[p]
            if p == os.getpid() or _is_window(by.get(p)):
                continue
        out.append((pid, words))
    return out


def _is_window(words):
    """Is this the window itself: from the sources, or packed and with no command of the menu's?"""
    if not words:
        return False
    first = words[1].lower() if len(words) > 1 else ""
    return any(_WINDOW.search(a) for a in words[1:3]) or bool(re.fullmatch(r"jxl-photo(-window)?(\.exe)?", ntpath.basename(words[0]), re.I)) and \
        first not in menu.SCRIPTS and not (first.startswith("-") and first not in menu.OURS) and ntpath.basename(first) not in toolkit.SCRIPTS


def scripts_around(folder, now=None):
    """Does somebody's own run of the scripts (a preset, the menu, a .bat, a prompt)
    work in this folder now, or beside it? The folders are the first words after the
    script; one that is given by its name alone lies where the program works. A run
    whose folders can't be told may be anywhere. The wizard itself writes no photo:
    the scripts it starts carry theirs."""
    real = lambda p: ntpath.normcase(os.path.realpath(p)).rstrip("\\")
    here = real(folder) + "\\"
    for pid, words in at_work() if now is None else now:
        words = _spelled_out(words, lambda: program_of(pid))
        n = next(i for i, a in enumerate(words) if i and ntpath.basename(a).lower() in toolkit.SCRIPTS)
        if ntpath.basename(words[n]).lower() == toolkit.WIZARD:
            continue
        if "--serve" in words:                       # another program's: its folders come through a pipe
            return True
        given = []
        for a in words[n + 1:]:
            if a.startswith("-"):
                break
            given.append(a)
        if not given:
            return True
        for a in given:
            if not ntpath.isabs(a):
                base = where(pid)
                if not base:
                    return True
                a = ntpath.join(base, a)
            up = ntpath.dirname(real(a))
            if re.search(r" --mode[ =][67]\b", " ".join(words)):      # these write anywhere in the export folder, however deep in it the input lies
                own = re.search(r"\0--export-marker[\0=]([^\0]+)", "\0".join(words))
                parts, marker = real(a).split("\\"), (own[1] if own else "_EXPORT").lower()
                if marker in parts:
                    up = "\\".join(parts[:parts.index(marker) + 1])
            if here.startswith(up.rstrip("\\") + "\\"):
                return True
    return False


def running(folder, presets=(), programs=(), mine=(), now=None):
    """The first other run of this folder: {"pid", "what"}, or None. mine: the
    process numbers of the caller's own run. now: commands() of a moment ago."""
    if tag_running(folder):
        return {"pid": 0, "what": "TAG"}
    for pid, words in commands() if now is None else now:
        if pid != os.getpid() and pid not in mine:
            w = what(words, folder, presets, programs, lambda: where(pid), lambda: program_of(pid))
            if w:
                return {"pid": pid, "what": w}
    return None

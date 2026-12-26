"""Small pictures of JXLs in Explorer: jxl-thumb, a file that comes with the
program (tools/jxl-thumb) and that Explorer loads. On and off for this Windows
user only, without an administrator and without a batch file.

- What Explorer loads is a copy in the user's own folder: this program's folder
  may be moved or deleted. It is registered by Windows' regsvr32, which calls
  what jxl_thumb.dll brings for that.
- Another program that was put there on purpose is left alone; what Windows has
  itself comes back when jxl-thumb goes.
- "Done" is said only when the registry shows it afterwards.

For the tests JXLGUI_THUMBS_ROOT names a key below HKEY_CURRENT_USER\\Software\\
jxl-photo test: everything is read and written there in place of the user's own
classes, and the copy goes to the window's data folder (JXLGUI_DATA). A value that
can't serve stops with an error; it never falls back to the real place.
"""
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

from . import paths
from .calls import Call, Problem

FILE = "jxl_thumb.dll"
MINE = "{EF830030-FBD6-4B62-BFD4-0DBD590D6135}"
WINDOWS = "{C7657C4A-9F68-40fa-A4DF-96BC08EB3551}"           # Windows' own, with Microsoft's JPEG XL extension
KIND = "{e357fccd-a995-4576-b01f-234630154e96}"              # "this makes small pictures"
WHERE = (rf".jxl\ShellEx\{KIND}", rf"SystemFileAssociations\.jxl\ShellEx\{KIND}")
ENV, TESTS = "JXLGUI_THUMBS_ROOT", "Software\\jxl-photo test\\"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class Failed(Problem):
    """why: a word of web/strings/programs.json; detail: Windows' own words."""


def _root():
    """"" for the user's own classes, else the key of a test."""
    r = os.environ.get(ENV)
    if r is None:
        return ""
    if not r.startswith(TESTS) or len(r) <= len(TESTS) or not os.environ.get("JXLGUI_DATA"):
        raise RuntimeError(f"{ENV} has to begin with {TESTS}, with JXLGUI_DATA beside it")
    return r.rstrip("\\") + "\\"


def place() -> Path:
    if _root():
        return paths.data_dir() / "jxl-thumb"
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "jxl-thumb"


def bundled():
    """The file that comes with this program; None when it brings none."""
    f = paths.TOOLS_DIR / "jxl-thumb" / FILE if paths.TOOLS_DIR else None
    return f if f and f.is_file() else None


def _value(hive, key):
    """What a key says; "" when it is not there. An OSError: Windows does not tell."""
    import winreg
    try:
        with winreg.OpenKey(hive, key) as k:
            return str(winreg.QueryValueEx(k, None)[0] or "").strip()
    except FileNotFoundError:
        return ""


def _class(sub):
    """The user's own entry first, then the computer's, as Windows does it."""
    import winreg
    return _value(winreg.HKEY_CURRENT_USER, _root() + "Software\\Classes\\" + sub) or \
        _value(winreg.HKEY_LOCAL_MACHINE, "Software\\Classes\\" + sub)


def handler():
    """Which program Explorer asks for the small picture of a JXL; None for none."""
    return next((v for v in map(_class, WHERE) if v), None)


def loaded():
    """The file Explorer loads for jxl-thumb, None when it is not registered or gone."""
    f = _class(rf"CLSID\{MINE}\InprocServer32")
    return Path(f) if f and os.path.isfile(f) else None


def state():
    """on, off, windows (its own makes them), other (another program does),
    unknown; older: what is there is older than what comes with the program."""
    try:
        h = handler()
        if h is None:
            return {"state": "off", "older": False}
        if h.lower() == MINE.lower():
            f = loaded()
            return {"state": "on" if f else "off", "older": bool(f and older(f))}
        return {"state": "windows" if h.lower() == WINDOWS.lower() else "other", "older": False}
    except OSError:
        return {"state": "unknown", "older": False}


def older(f):
    a, b = version(f), version(bundled()) if bundled() else None
    return bool(a and b and a < b)


def version(path):
    """(major, minor, patch) as the file's details name it, or None."""
    import ctypes
    from ctypes import wintypes
    v = ctypes.windll.version
    size = v.GetFileVersionInfoSizeW(str(path), None)
    buf, at, n = ctypes.create_string_buffer(size or 1), ctypes.c_void_p(), wintypes.UINT()
    if not size or not v.GetFileVersionInfoW(str(path), 0, size, buf) or \
            not v.VerQueryValueW(buf, "\\", ctypes.byref(at), ctypes.byref(n)):
        return None
    d = ctypes.cast(at, ctypes.POINTER(wintypes.DWORD * 13)).contents
    return d[2] >> 16, d[2] & 0xFFFF, d[3] >> 16


# --- on and off -----------------------------------------------------------------------------

def _register(dll, on):
    """regsvr32's answer. TMP is a short folder: with one of 261 characters or
    more every program hangs at its start."""
    if _root():                                      # a test: the same call into the file, with that key as the user's
        exe = [str(paths.APP_DIR / f"{paths.WINDOW}.exe"), "--child", "thumbs"] if paths.FROZEN else \
            [paths.python_exe(), "-c", "import sys; sys.path.insert(0, sys.argv.pop(1)); from gui import thumbs; thumbs.main()", str(paths.APP_DIR)]
        cmd = [*exe, "on" if on else "off", str(dll)]
    else:
        cmd = [str(Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32" / "regsvr32.exe"), "/s", *([] if on else ["/u"]), str(dll)]
    env = {**os.environ, "TEMP": str(dll.parent), "TMP": str(dll.parent)}
    return subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, timeout=60,
                          creationflags=NO_WINDOW).returncode


def _clear(folder):
    """What earlier copies left; one that Explorer still holds stays for the next time."""
    for f in folder.glob(FILE + ".*"):
        try:
            f.unlink()
        except OSError:
            pass


def install():
    """Turned on, or the older copy replaced."""
    dll = bundled()
    if dll is None:
        raise Failed("thumbs.missing")
    to = place() / FILE
    try:
        to.parent.mkdir(parents=True, exist_ok=True)
        _clear(to.parent)
        if not to.is_file() or to.read_bytes() != dll.read_bytes():
            mark = uuid.uuid4().hex             # (no time: the clock of Windows stands still for 16 ms)
            new = to.with_name(f"{FILE}.{mark}.new")
            shutil.copyfile(dll, new)
            # Explorer may hold the old one: it can't be written over, but renamed.
            if to.exists():
                os.replace(to, to.with_name(f"{FILE}.{mark}.old"))
            os.replace(new, to)
        code = _register(to, True)
    except (OSError, subprocess.SubprocessError) as e:
        raise Failed("thumbs.failed", str(e)[:200]) from None
    if code or state()["state"] != "on":
        raise Failed("thumbs.failed", f"regsvr32: {code}")


def remove():
    """Turned off. True: a file stays until Explorer lets go of it."""
    folder, mine = place(), (handler() or "").lower() == MINE.lower()
    dll = next((f for f in (folder / FILE, bundled()) if f and f.is_file()), None)
    try:
        code = _register(dll, False) if dll else 1
    except (OSError, subprocess.SubprocessError) as e:
        raise Failed("thumbs.failed", str(e)[:200]) from None
    if mine and (code or (handler() or "").lower() == MINE.lower()):
        raise Failed("thumbs.failed", f"regsvr32: {code}")
    f = folder / FILE
    try:
        f.unlink(missing_ok=True)
    except OSError:
        try:
            os.replace(f, f.with_name(f"{FILE}.{uuid.uuid4().hex}.old"))
        except OSError:
            pass
    _clear(folder)
    try:
        folder.rmdir()                               # only when nothing else is in it
    except OSError:
        pass
    return folder.exists() and any(folder.glob(FILE + "*"))


def main():
    """A test's child, `on|off FILE`: what regsvr32 does, but with the
    test's key in the place of HKEY_CURRENT_USER, for this process only."""
    import ctypes
    import winreg
    root, what, dll = _root(), sys.argv[1], Path(sys.argv[2])
    if not root or what not in ("on", "off") or dll.resolve() not in [f.resolve() for f in (place() / FILE, bundled()) if f]:
        sys.exit(2)
    api = ctypes.WinDLL("advapi32")
    user = ctypes.c_void_p(winreg.HKEY_CURRENT_USER)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, root.rstrip("\\")) as key:
        winreg.SetValueEx(key, "here", 0, winreg.REG_SZ, str(os.getpid()))
        if api.RegOverridePredefKey(user, ctypes.c_void_p(int(key))):
            sys.exit(3)
        buf, size = ctypes.create_unicode_buffer(64), ctypes.c_uint32(128)
        if api.RegGetValueW(user, None, "here", 2, None, buf, ctypes.byref(size)) or buf.value != str(os.getpid()):
            sys.exit(3)                              # not the test's key: nothing is called
        lib = ctypes.WinDLL(str(dll))
        code = (lib.DllRegisterServer if what == "on" else lib.DllUnregisterServer)()
        api.RegOverridePredefKey(user, None)
        winreg.DeleteValue(key, "here")
    sys.exit(1 if code else 0)


# --- what the page asks of it (server.py) -----------------------------------------------------

def view():
    """None as long as the program does not bring what makes them."""
    return state() if bundled() else None


def call_thumbs(app, b):
    do, now = b.get("do"), state()["state"]
    if do == "on":
        if now not in ("on", "off", "windows"):      # another program's, or nobody knows: not touched
            raise Problem("thumbs.changed", status=409)
        install()
    elif do == "off":
        if now != "on":
            raise Problem("thumbs.changed", status=409)
        remove()
    else:
        raise ValueError("do")
    return {"thumbs": view()}


# Not beside a run: jxl-photo looks at this switch when it decides which JXLs carry a small picture.
CALLS = (Call("thumbs", call_thumbs, beside=False),)

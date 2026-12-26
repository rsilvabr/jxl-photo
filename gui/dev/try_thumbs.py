"""Small pictures in Explorer, on and off with the real jxl_thumb.dll: by hand, for the
tests of the suite write no registry. Everything goes below a key of its own,
HKEY_CURRENT_USER\\Software\\jxl-photo test, which is gone at the end. The user's own
entries and the folder Explorer loads from are compared before and after.

    python gui\\dev\\try_thumbs.py FOLDER-OF-THE-PACKAGE SCRATCH

It asks the sources first, then the package: jxl-photo-cui.exe and jxl-photo.exe."""
import hashlib
import os
import subprocess
import sys
import uuid
import winreg
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
PACKAGE, SCRATCH = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
KEY = "Software\\jxl-photo test\\" + uuid.uuid4().hex
os.environ.update(JXLGUI_THUMBS_ROOT=KEY, JXLGUI_DATA=str(SCRATCH / "data"), JXLGUI_TOOLS=str(PACKAGE / "tools"))
from gui import thumbs                               # noqa: E402

HERE = SCRATCH / "data" / "jxl-thumb"


def tree(hive, key):
    try:
        k = winreg.OpenKey(hive, key)
    except FileNotFoundError:
        return None
    with k:
        subs, values, _ = winreg.QueryInfoKey(k)
        return {"": [winreg.EnumValue(k, i) for i in range(values)], **{n: tree(hive, key + "\\" + n) for n in [winreg.EnumKey(k, i) for i in range(subs)]}}


def real():
    d = Path(os.environ["LOCALAPPDATA"]) / "jxl-thumb"
    files = {f.name: (f.stat().st_mtime_ns, hashlib.sha256(f.read_bytes()).hexdigest()) for f in d.iterdir()} if d.is_dir() else None
    return files, [tree(winreg.HKEY_CURRENT_USER, "Software\\Classes\\" + s) for s in (".jxl", "SystemFileAssociations\\.jxl", "CLSID\\" + thumbs.MINE)], \
        tree(winreg.HKEY_LOCAL_MACHINE, "Software\\Classes\\.jxl")


def drop(key):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_ALL_ACCESS) as k:
        while winreg.QueryInfoKey(k)[0]:
            drop(key + "\\" + winreg.EnumKey(k, 0))
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)


def is_(what, says):
    print(("ok    " if what else "WRONG ") + says, flush=True)
    is_.bad += not what


def put(sub, value):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{KEY}\Software\Classes\{sub}") as k:
        winreg.SetValueEx(k, None, 0, winreg.REG_SZ, value)


def both_ways(name, on, off):
    without = thumbs.state()["state"]                # what the computer itself has, "off" or "windows"
    on()
    is_(thumbs.state() == {"state": "on", "older": False} and thumbs.loaded() == HERE / thumbs.FILE, f"{name}: on")
    is_((HERE / thumbs.FILE).read_bytes() == (PACKAGE / "tools" / "jxl-thumb" / thumbs.FILE).read_bytes(), f"{name}: the package's file")
    off()
    is_(thumbs.state()["state"] == without and not HERE.exists(), f"{name}: off, back to '{without}', and nothing left in the folder")


is_.bad, before = 0, real()
try:
    both_ways("sources", thumbs.install, thumbs.remove)

    held = []                                        # a process each: one process loads a path only once
    for n in (1, 2, 3):
        thumbs.install()
        held.append(subprocess.Popen([sys.executable, "-c", "import ctypes, sys; ctypes.WinDLL(sys.argv[1]); print(1, flush=True); sys.stdin.read()", str(HERE / thumbs.FILE)],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE))
        held[-1].stdout.readline()
        left = thumbs.remove()
        is_(left and thumbs.state()["state"] != "on" and len(list(HERE.iterdir())) == n, f"the file is loaded, as by Explorer ({n}): off all the same")
    for h in held:
        h.stdin.close()
        h.wait(30)
    put(r".jxl\OpenWithProgids", "somebody's")
    put(thumbs.WHERE[1], thumbs.WINDOWS)
    is_(thumbs.state()["state"] == "windows", "Windows' own is known")
    both_ways("over Windows' own", thumbs.install, thumbs.remove)
    is_(tree(winreg.HKEY_CURRENT_USER, KEY + r"\Software\Classes\.jxl\OpenWithProgids") is not None, "what others wrote beside it stays")

    for exe in ("jxl-photo-cui.exe", "jxl-photo.exe"):
        def ask(word):
            r = subprocess.run([str(PACKAGE / exe), "thumbnails", word], capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL, timeout=120)
            is_(r.returncode == 0, f"{exe} thumbnails {word}: exit {r.returncode}, {r.stdout.strip().splitlines()[0] if r.stdout.strip() else r.stderr!r}")
        both_ways(exe, lambda: ask("install") or ask("status"), lambda: ask("uninstall") or ask("status"))
finally:
    drop(KEY)
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, "Software\\jxl-photo test")
    except OSError:
        pass
is_(real() == before, "the user's own entries and folder are what they were")
sys.exit(1 if is_.bad else 0)

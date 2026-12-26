"""For the tests of the page that frees space: a drive of its own, whose top is a
folder of the test (`subst`), and small libraries on it, made by the real scripts.

Setting aside puts a folder at the top of the drive the photos are on. So nothing
here ever presses on a real one: `Drive` makes the letter and takes it away, and
`only_there` looks at every press before it starts.
"""
import contextlib
import ctypes
import json
import msvcrt
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gui import engine, toolkit  # noqa: E402
from test_gui_today import job, write_list  # noqa: E402
from test_v300_k3_set_aside import _jpg, _pixels, _tif  # noqa: E402,F401

LETTERS = "XYWVUTSRQ"
CHECK = engine.check_aside


@contextlib.contextmanager
def alone():
    """One process of the suite at a time gives a letter out or takes one back: two
    `subst` at one moment can both succeed, and then one letter has two tops."""
    with open(Path(tempfile.gettempdir()) / "jxlgui_test_letters.lock", "a+b") as f:
        while True:
            try:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                time.sleep(0.05)
        yield


class Drive:
    """A free letter whose top is this folder."""

    def __init__(self, folder):
        self.folder, self.name = Path(folder), ""
        self.folder.mkdir(parents=True, exist_ok=True)
        end = time.time() + 300                      # the other workers of the suite need letters too, and give them back
        while not self.name and time.time() < end:
            with alone():
                self.name = next((f"{x}:" for x in LETTERS if self._take(f"{x}:")), "")
            if not self.name:
                time.sleep(1)
        assert self.name, "no free letter (`subst` shows whose they are)"
        self.top = Path(self.name + "\\")

    def _take(self, name):
        if ctypes.windll.kernel32.GetLogicalDrives() >> (ord(name[0]) - 65) & 1 or subprocess.run(["subst", name, str(self.folder)], capture_output=True).returncode:
            return False
        assert os.path.samefile(name + "\\", self.folder), name
        return True

    def away(self):
        if self.name:
            with alone():
                subprocess.run(["subst", self.name, "/D"], capture_output=True)
            self.name = ""


@contextlib.contextmanager
def drive(folder):
    d = Drive(folder)
    try:
        yield d
    finally:
        d.away()


def only_there(monkeypatch, *drives):
    """No press starts unless every folder of its list lies at the top of one of these."""
    tops = [os.path.normcase(str(d.top)) for d in drives]

    def check(cmd):
        if "--set-aside" in cmd:
            for r in json.loads(Path(cmd[-1]).read_text("utf-8"))["runs"]:
                assert any(os.path.normcase(r["folder"]).startswith(t) for t in tops), r["folder"]
        if "--set-aside-back" in cmd or "--set-aside-delete" in cmd:
            assert any(os.path.normcase(cmd[3]).startswith(t) for t in tops), cmd[3]
        return CHECK(cmd)
    monkeypatch.setattr(engine, "check_aside", check)


def make_kit(folder):
    """A jxl-photo folder of its own, the scripts of this repository."""
    folder.mkdir(parents=True, exist_ok=True)
    for n in toolkit.SCRIPTS:
        shutil.copy2(ROOT / n, folder)
    return folder


def masters(path, d=0.05, **more):
    return job("tiff", "jxl", path, "jxl_tiff_encoder", last_distance=d, **{"last_overwrite_guard": True, **more})


def packs(path, **more):
    return job("jpeg", "jxl", path, "transcode_lossless", **{"last_overwrite_guard": True, **more})


def save(kit, presets):
    (kit / toolkit.CONFIG).write_text(json.dumps({"presets": presets}), "utf-8")


def env(tmp):
    e = dict(os.environ, JXLPHOTO_SETTINGS="", JXLPHOTO_LOG_DIR=str(tmp / "logs"), PYTHONUTF8="1", COLUMNS="2000", NO_COLOR="1")
    return e


def convert(kit, tmp, *names):
    """The presets, run by the wizard as at a prompt."""
    for n in names:
        r = subprocess.run([sys.executable, str(kit / "jxl_photo.py"), "--run-preset", n], env=env(tmp), stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
        assert r.returncode == 0, r.stdout[-3000:]


def rows_of(folders, sub="TIFF16", out="16B_JXL", way="tiff2jxl"):
    return [(f, "", 7, way, sub, out) for f in folders]


__all__ = ["Drive", "drive", "only_there", "make_kit", "masters", "packs", "save", "convert", "rows_of", "write_list", "_tif", "_jpg", "_pixels", "env"]

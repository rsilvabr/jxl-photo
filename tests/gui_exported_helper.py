"""For the tests of a yes to JPEGs that were exported again (gui/exported.py): a routine made in the
window by its own command, whose JPEGs are packed; "ready" is all of it as it was right after that.

The set-aside folder of that copy of the scripts has another name and lies in the test's own
folder, never at the top of a real drive.
"""
import hashlib
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

import test_v300_k3_new_export as x
from gui import folders, others, paths, server, shell, today, toolkit
from gui_event_helper import ASIDE, within
from test_gui_make import Home, until

STEP, PHOTOS, AGAIN = "Travel - JPEGs as JXL", 14, 12
sha = lambda f: hashlib.sha256(Path(f).read_bytes()).hexdigest()


def at(n):
    return f"Day {n % 2 + 1}/I_{n:02}"


class Made:
    """PHOTOS small JPEGs in two folders, packed by a routine of this window."""

    def __init__(self, tmp):
        self.tmp, self.own, self.lib = tmp, tmp / "program" / "scripts", tmp / "Fotos 写真 [x] 100%"
        self.src, self.out, self.aside = self.lib / "Travel", self.lib / STEP, self.lib / ASIDE
        with pytest.MonkeyPatch.context() as m:
            m.setattr(others, "commands", list)
            home = Home(tmp, m)
            try:
                within(self.own, self.lib)
                shutil.rmtree(self.src)
                for n in range(PHOTOS):
                    x._jpg(self.jpg(n), n + 1, days=5)
                assert home.choose(off=("masters",)) and home.press() is None and home.run()["word"] == "good"
                until(lambda: not home.app.events.on)
            finally:
                home.app.close()
        for f in self.out.rglob("*.jxl"):
            x._old(f, 3)
        self.ready = tmp / "ready"
        for d in (self.lib, tmp / "data"):
            shutil.copytree(d, self.ready / d.name)
        self.config = (self.own / toolkit.CONFIG).read_bytes()
        self.older = {n: self.jxl(n).read_bytes() for n in range(PHOTOS)}

    def reset(self):
        for d in (self.lib, self.tmp / "data"):
            shutil.rmtree(d, ignore_errors=True)
            shutil.copytree(self.ready / d.name, d, dirs_exist_ok=True)
        (self.own / toolkit.CONFIG).write_bytes(self.config)

    def reset_photos(self):
        shutil.rmtree(self.src)
        shutil.copytree(self.ready / self.lib.name / "Travel", self.src)

    def jpg(self, n):
        return self.src / f"{at(n)}.jpg"

    def jxl(self, n):
        return self.out / f"{at(n)}.jxl"

    def export(self, *some, tone=25, **more):
        """These photos exported again: the same moment and scene in other tones."""
        for n in some:
            x._jpg(self.jpg(n), n + 1, tone=tone, days=0, **more)

    def snap(self):
        """All that lies in the library, but for the lists of the runs."""
        return {str(f.relative_to(self.lib)): (f.read_bytes(), f.stat().st_mtime_ns) for f in self.lib.rglob("*") if f.is_file() and f.name != "jxlphoto_not_perfect.txt"}

    def apart(self):
        return sorted(self.aside.rglob("*.jxl")) if self.aside.exists() else []

    def whole(self):
        """After anything: each older JXL is there once, whole."""
        there = [sha(f) for f in [*self.out.rglob("*.jxl"), *self.apart()]]
        for n, b in self.older.items():
            assert there.count(hashlib.sha256(b).hexdigest()) == 1, (n, "an older JXL is lost or doubled")

    def gives(self, n):
        """Does the JXL in the library give the JPEG of now back?"""
        return x._rebuilt(self.jxl(n)) == self.jpg(n).read_bytes()

    def env(self):
        """Of a window or a script over it, in a process of its own."""
        return {"JXLGUI_SCRIPTS": str(self.own), "JXLGUI_PRESETS": "beside", "JXLGUI_DATA": str(self.tmp / "data")}


class Win:
    """The window's own server over it, without a page."""

    def __init__(self, made):
        self.made, self.app = made, server.App(shell.NoShell())
        until(lambda: self.app.today.presets and not self.app.today.reading)

    @property
    def t(self):
        return self.app.today

    def rest(self, seconds=300):
        still = [0]

        def rests():                                 # (between the press and the look behind it there is an instant with neither)
            a = self.app
            on = a.renamed.busy or a.today.busy or a.events.on or any(t and t.is_alive() for t in (a.renamed.thread, a.events.thread))
            still[0] = 0 if on else still[0] + 1
            return still[0] > 5
        until(rests, seconds)

    def look(self):
        self.app.call("look", {"names": [STEP]})
        self.rest()
        return self.t.public()["results"][STEP]

    def named(self):
        """The photos Sync names as exported again."""
        return sorted(os.path.basename(i["file"]) for i in self.t.public()["results"][STEP]["items"] if i.get("key") == "why.exported")

    def send(self, **b):
        self.app.call("renamed", {"do": "write", "of": "exported", "name": STEP, **b})

    def ask(self):
        """The button: what the comparison says."""
        self.send()
        self.rest()
        return self.app.renamed.public()["end"]

    def yes(self, q, wait=True):
        self.send(id=q["id"])
        if wait:
            self.rest()
            return self.app.renamed.public()["end"]

    def history(self):
        from gui import memory
        return [r for r in memory.runs() if r["kind"] == "run"]

    def close(self):
        self.app.close()


def wizard(made, *more):
    """The routine's preset, run as at a prompt, or at night."""
    env = dict(os.environ, JXLPHOTO_SETTINGS="", JXLPHOTO_LOG_DIR=str(made.tmp / "logs"), PYTHONUTF8="1", COLUMNS="2000", NO_COLOR="1")
    import sys
    return subprocess.run([sys.executable, str(made.own / "jxl_photo.py"), "--run-preset", STEP, *more], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)


def patched(monkeypatch, made):
    monkeypatch.setattr(others, "commands", list)
    monkeypatch.setattr(paths, "SCRIPTS_DIR", made.own)
    monkeypatch.setenv("JXLGUI_DATA", str(made.tmp / "data"))
    monkeypatch.setenv("JXLGUI_PRESETS", "beside")
    monkeypatch.delenv("JXLPHOTO_LOG_DIR", raising=False)
    folders._asked.clear()


__all__ = ["AGAIN", "ASIDE", "PHOTOS", "STEP", "Made", "Win", "at", "json", "patched", "sha", "time", "today", "until", "wizard", "x"]

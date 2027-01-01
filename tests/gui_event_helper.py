"""For the tests of an event that got another name, seen from the window (gui/event_name.py): a
jxl-photo folder of its own and a small library made by its scripts, masters, packed JPEGs and
copies in folders of their own.

The set-aside folder of that copy of the scripts has another name and lies in the test's own
folder, never at the top of a real drive.
"""
import json
import os
import shutil
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image

import gui_aside_helper as h
from _kept_bytecode import keep
from gui import server, shell, toolkit
from test_gui_today import until

OLD, NEW = "2025 Alps", "2025 Alps, 日本 [x] 5%"
ASIDE = "jxl-photo aside of a test"
STEPS = ("MASTERS", "PACKED", "COPIES")


def make_kit(folder, base):
    """The scripts of this repository; what they set aside goes into `base`."""
    return within(h.make_kit(folder), base)


def within(kit, base):
    f = kit / "jxl_photo_common.py"
    s, a, b = f.read_bytes().decode("utf-8"), 'ASIDE_FOLDER = "jxl-photo set aside"', "def _aside_base(folder) -> str:"
    assert s.count(a) == s.count(b) == 1
    s = s.replace(a, f'ASIDE_FOLDER = "{ASIDE}"').replace(b, f'def _aside_base(folder) -> str:\n    if _under(folder, {str(base)!r}):\n        return {str(base)!r}\n    return _real_aside_base(folder)\n\n\ndef _real_aside_base(folder) -> str:')
    f.write_bytes(s.encode("utf-8"))
    compiled(kit)
    return kit


def compiled(kit):
    """Each start of a script would compile it anew: 2 s."""
    for f in kit.glob("*.py"):
        keep(f)


def cut(kit, before, after=""):
    """The kit's wizard ends hard, as if its window were killed, right before this line of its own; "": it is whole again."""
    f = kit / "jxl_photo.py"
    s = (Path(server.__file__).parents[1] / "jxl_photo.py").read_text("utf-8")
    if before:
        assert s.count(before) == 1, before
        pad = before[:len(before) - len(before.lstrip())]
        s = s.replace(before, f"{pad}{after or 'os._exit(77)'}\n{before}")
    f.write_bytes(s.encode("utf-8"))
    compiled(kit)


def kept(origin, how, src, dst, **more):
    """A preset of one folder into one other, the subfolders kept."""
    return h.job(origin, "jxl", "", how, **{"last_output_mode": "2", "last_input_dir": str(src), "last_mode_config": {"output_dir": str(dst), "keep_folders": True}, "last_overwrite_guard": True, **more})


def presets(lib):
    return {"MASTERS": kept("tiff", "jxl_tiff_encoder", lib / "Travel", lib / "M", last_distance=0.05), "PACKED": kept("jpeg", "transcode_lossless", lib / "Travel", lib / "P"),
            "COPIES": kept("jxl", "jxl_recompress", lib / "M", lib / "C", last_distance=1.0)}


def tone(f, by=0.7):
    """The photo saved again: the same scene in other tones."""
    if f.suffix == ".tif":
        tifffile.imwrite(f, (tifffile.imread(f) * by).astype(np.uint16), photometric="rgb", metadata=None)
    else:
        Image.fromarray((np.asarray(Image.open(f)) * by).astype(np.uint8)).save(f, quality=93)
    return f


class Library:
    """Travel (the photos), M, P and C; "ready" is the same as it was right after the first run."""

    def __init__(self, home):
        self.home, self.lib = home, home / "lib"
        self.s, self.m, self.p, self.c = (self.lib / x for x in ("Travel", "M", "P", "C"))
        self.kit = make_kit(home / "kit", self.lib)
        for n, name in enumerate(("I_1", "I_2", "I_3", "I_4", "Day 1/D_1")):
            h._tif(self.s / OLD / f"{name}.tif", 10 + n)
        h._jpg(self.s / OLD / "phone.jpg", 30)
        h._tif(self.s / "2025 Coast" / "I_1.tif", 60)
        for d in (self.m, self.p, self.c):
            d.mkdir()
        self.presets()
        h.convert(self.kit, home, *STEPS)
        shutil.copytree(self.lib, home / "ready")

    def presets(self, **more):
        h.save(self.kit, {**presets(self.lib), **more})
        (self.kit / toolkit.STEPS).write_text(json.dumps({"schema": 1, "steps": [{"preset": n} for n in STEPS]}), "utf-8")

    def reset(self):
        for d in self.lib.iterdir():
            shutil.rmtree(d)
        for d in (self.home / "ready").iterdir():
            shutil.copytree(d, self.lib / d.name)
        self.presets()

    def rename(self, old=OLD, new=NEW):
        (self.s / new).parent.mkdir(parents=True, exist_ok=True)
        os.rename(self.s / old, self.s / new)
        return self.s / new

    def sync(self, *names):
        """How many JXLs a run of the presets makes, at a prompt."""
        at = lambda: {p: p.stat().st_mtime_ns for d in (self.m, self.p, self.c) for p in d.rglob("*.jxl")}
        was = at()
        h.convert(self.kit, self.home, *(names or STEPS))
        now = at()
        return sum(was.get(p) != t for p, t in now.items())

    def names(self, top):
        return sorted(str(f.relative_to(top)) for f in top.rglob("*.jxl"))

    @property
    def aside(self):
        return sorted(f.name for f in (self.lib / ASIDE).rglob("*.jxl"))


class Window:
    """The window's own server over that library, without a page."""

    def __init__(self, lib, data):
        self.lib, self.data = lib, data
        data.mkdir(exist_ok=True)
        if not (data / "settings.json").exists():
            (data / "settings.json").write_text(json.dumps({"toolkit": str(lib.kit)}), "utf-8")
        self.app = server.App(shell.NoShell())
        until(lambda: self.app.today.presets and not self.app.today.reading)

    @property
    def t(self):
        return self.app.today

    @property
    def e(self):
        return self.app.events

    def rest(self):
        a, still = self.app, [0]

        def rests():                                 # (between a look and the one behind it there is an instant with neither)
            on = a.renamed.busy or a.today.busy or a.today.quick.on or a.events.on or any(t and t.is_alive() for t in (a.renamed.thread, a.today.quick.thread, a.events.thread))
            still[0] = 0 if on else still[0] + 1
            return still[0] > 5
        until(rests, 300)

    def look(self, *names):
        """See what is new, quickly or whole; then what was found of events."""
        self.app.call("look", {"names": list(names)}) if names else self.app.call("quick", {})
        self.rest()
        return self.e.public()

    def offer(self, *names):
        x = self.look(*names)
        o, = x["offers"]
        return x["id"], o

    def press(self, id_, k):
        """The yes; then what became of it."""
        self.app.call("renamed", {"do": "write", "of": "event", "id": id_, "k": k})
        self.rest()
        return self.e.public()["did"]

    def runs(self):
        from gui import memory
        return [r for r in memory.runs() if r["kind"] == "event"]

    def close(self):
        self.app.close()


__all__ = ["ASIDE", "NEW", "OLD", "STEPS", "Library", "Path", "Window", "cut", "kept", "presets", "tone", "until", "within"]

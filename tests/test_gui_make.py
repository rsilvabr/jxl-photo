"""A routine made in the window (gui/make.py, gui/made.py), state by state: the
table of the plan. It is made by jxl-photo's own command and run by its own
wizard, on made photos, in a copy of the scripts that has its presets beside it:
nothing here ever writes into the home folder."""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from _kept_bytecode import copy_scripts, names_in  # noqa: E402
from gui import calls, convert, engine, folders, library, lines, made, make, memory, others, parts, paths, routine, server, shell, today, toolkit, whose  # noqa: E402
from test_gui_today import needs, until  # noqa: E402

pytestmark = [pytest.mark.skipif(os.name != "nt", reason="Windows"), needs]
MASTERS, PACK, PHONE = "Travel - JXL masters", "Travel - JPEGs as JXL", "Travel - Smaller copies"


def tif(f, seed=60, when=None, size=(120, 90)):
    y, x = np.mgrid[0:size[1], 0:size[0]]
    f.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(f, np.stack([x * 400, y * 600, (x + y) * seed], -1).astype(np.uint16), photometric="rgb", software="Capture One")
    if when:
        os.utime(f, (when, when))
    return f


def jpg(f, seed=1):
    from PIL import Image
    y, x = np.mgrid[0:90, 0:120]
    f.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.stack([x + seed, y, x + y], -1).astype(np.uint8)).save(f, quality=92)
    return f


def there(folder):
    """{file: (its bytes, its date)} below a folder."""
    return {str(f.relative_to(folder)): (f.read_bytes(), f.stat().st_mtime_ns) for f in sorted(Path(folder).rglob("*")) if f.is_file()}


def jxls(folder):
    return sorted(str(f.relative_to(folder)) for f in Path(folder).rglob("*.jxl"))


class Home:
    """The program's own scripts, a folder that grows, and the window."""

    def __init__(self, tmp, monkeypatch):
        self.own, self.lib = tmp / "program" / "scripts", tmp / "Fotos 写真 [x] 100%"
        self.own.mkdir(parents=True)
        copy_scripts(self.own)
        self.save({})
        monkeypatch.setattr(paths, "SCRIPTS_DIR", self.own)
        monkeypatch.setenv("JXLGUI_DATA", str(tmp / "data"))
        monkeypatch.setenv("JXLGUI_PRESETS", "beside")
        monkeypatch.delenv("JXLPHOTO_LOG_DIR", raising=False)
        folders._asked.clear()
        self.src = self.lib / "Travel"
        for f, s in (("a.tif", 60), ("Harbour\\b.tif", 90), ("Harbour\\c.tif", 120)):
            tif(self.src / f, s, time.time() - 5000)
        jpg(self.src / "Harbour" / "d.jpg")
        self.app, self.picks = server.App(shell.NoShell()), []
        self.app.shell.pick_folder = lambda title: str(self.picks.pop(0)) if self.picks else ""

    def save(self, d):
        (self.own / toolkit.CONFIG).write_text(json.dumps(d), "utf-8")

    @property
    def presets(self):
        return json.loads((self.own / toolkit.CONFIG).read_text("utf-8")).get("presets") or {}

    def ask(self, **b):
        return self.app.call("make", b)

    @property
    def draft(self):
        return self.app.make.public()["draft"]

    def ready(self):
        until(lambda: self.draft["count"]["scanned"] and all(p["s"] != "?" for p in self.draft["parts"]) and not self.draft.get("comparing"))
        return self.draft

    def choose(self, source=None, on=(), off=(), d=None):
        self.picks.append(source or self.src)
        self.ask(do="source")
        self.ready()
        for k in on:
            self.ask(do="set", part=k, on=True)
        for k in off:
            self.ask(do="set", part=k, on=False)
        if d is not None:
            self.ask(do="set", d=d)
        return self.ready()

    def press(self, look=True):
        """The button, and the look that follows it. What stood against it, or None."""
        a = self.ask(do="make", sign=self.ready()["sign"])
        if look:
            until(lambda: not self.app.today.busy, 600)
        return a["trouble"]

    def run(self, names=None):
        s = self.app.today.public()
        ps = [p for p in s["presets"] if p["name"] in (names or s["steps"])]
        self.app.call("routine", {"steps": {p["name"]: p["of"] for p in ps}, "switches": {p["name"]: p["switches"] for p in ps},
                                  "sure": {p["name"]: p["most"]["n"] for p in ps if p["most"]}})
        until(lambda: not self.app.today.busy, 600)
        return self.app.today.public()["routine"]

    def look(self):
        self.app.call("today", {})
        until(lambda: not self.app.today.reading)
        self.app.call("look", {"names": [p["name"] for p in self.app.today.presets]})
        until(lambda: not self.app.today.busy, 600)
        return self.totals()

    def totals(self):
        return {k: v["total"] and (v["total"]["todo"], v["total"]["over"], v["total"]["same"], v["total"]["err"]) for k, v in self.app.today.public()["results"].items()}


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(others, "commands", lambda: [])                                   # (other tests run beside this one)
    h = Home(tmp_path, monkeypatch)
    yield h
    h.app.close()


def by_hand(a):
    return {p["name"]: p for p in a.today.public()["presets"]}


# --- from nothing to a library that is up to date ------------------------------------------------------

def test_made_looked_at_run_and_run_again(home):
    a = home.app
    assert a.today.folder == "" and a.call("today", {})["presets"] == []                  # nobody has anything yet
    before = there(home.src)
    d = home.choose(on=["phone"])
    assert (d["count"]["tiff"], d["count"]["jpeg"], d["count"]["folders"]) == (3, 1, 2)
    assert [(p["k"], p["on"], p["name"], p["s"]) for p in d["parts"]] == [("masters", True, MASTERS, "new"), ("pack", True, PACK, "new"), ("phone", True, PHONE, "new")]
    assert not (home.lib / MASTERS).exists() and home.presets == {}                       # so far nothing was written
    assert home.press() is None
    s = a.today.public()
    assert s["own"] and s["steps"] == [MASTERS, PACK, PHONE] and list(home.presets) == [MASTERS, PACK, PHONE] and s["folders"] == []
    assert all(p["made"]["name"] == "Travel" and not p["why"] and p["counted"] and not p["fixed"] and not p["may"] and not p["here"] for p in s["presets"])
    assert home.totals() == {MASTERS: (3, 0, 0, 0), PACK: (1, 0, 0, 0), PHONE: (0, 0, 0, 0)} and jxls(home.lib) == []          # looked at, and nothing more
    assert memory.public()["open"] == [] and memory.public()["wait"] == []                # nothing to worry about: the copies wait for the masters
    r = home.run()
    assert r["word"] == "good" and not r["over"], r
    assert jxls(home.lib / MASTERS) == ["Harbour\\b.jxl", "Harbour\\c.jxl", "a.jxl"] == jxls(home.lib / PHONE) and jxls(home.lib / PACK) == ["Harbour\\d.jxl"]
    assert there(home.src) == before                                                      # the originals are only read
    made_, r = there(home.lib), home.run()
    assert r["word"] == "good" and home.totals() == {MASTERS: (0, 0, 3, 0), PACK: (0, 0, 1, 0), PHONE: (0, 0, 3, 0)} and there(home.lib) == made_
    # Its logs and all that is known of it lie in the window's data folder, and nothing in the program's.
    assert names_in(home.own) == {*toolkit.SCRIPTS, toolkit.CONFIG} and list((paths.logs_dir() / "jxl_photo").glob("*.log"))
    assert set(paths.read_json(today.counts_file())) == {"own"} and memory.runs()[-1]["from"] == "own"
    # The quick look reads such a list, too.
    a.call("quick", {})
    until(lambda: not a.today.quick.on)
    q = a.today.public()["quick"]
    assert not q["error"] and q["answer"]["says"] == "none" and [p["n"] for p in q["answer"]["presets"]] == [3, 1, 3], q
    # As exported again, and a new folder: one is replaced, one is new, the others stay.
    tif(home.src / "a.tif", 33)
    tif(home.src / "New" / "e.tif", 44)
    assert home.look()[MASTERS][:3] == (2, 1, 2)
    r = home.run()
    assert r["word"] == "good" and home.totals() == {MASTERS: (2, 1, 2, 0), PACK: (0, 0, 1, 0), PHONE: (2, 1, 2, 0)}, home.totals()
    assert jxls(home.lib / PHONE) == ["Harbour\\b.jxl", "Harbour\\c.jxl", "New\\e.jxl", "a.jxl"]


def test_the_page_hears_of_the_cards_before_the_form_ends(home):
    """The form came back empty: it heard "done" while the draft was still there, and of the cards only later."""
    a, heard = home.app, []
    home.choose()
    a.notify = a.today.notify = lambda ev: heard.append(ev)
    assert home.press() is None
    make_ = [(n, ev["doing"], bool(ev["draft"])) for n, ev in enumerate(heard) if ev["t"] == "make"]
    done = next(n for n, doing, _ in make_ if not doing)
    assert [x for x in make_ if not x[1] and x[2]] == []                                  # never without the spinner and with the draft
    cards = next(n for n, ev in enumerate(heard) if ev["t"] == "today" and ev["presets"])
    assert cards < done and all(ev["presets"] for ev in heard[cards:] if ev["t"] == "today")


def test_a_jpeg_that_is_exported_again_keeps_its_jxl(home):
    """The page says so: it is named as needing a look, and nothing is replaced."""
    home.choose(off=["masters"])
    assert home.press() is None and home.run()["word"] == "good"
    was = there(home.lib / PACK)
    jpg(home.src / "Harbour" / "d.jpg", 77)
    home.look()
    r = home.run()
    now = there(home.lib / PACK)
    assert r["word"] == "look" and {f: now[f] for f in was} == was, r                     # (beside it a note of the scripts names the photo)


def test_the_masters_are_checked_as_convert_does_and_nothing_can_delete(home):
    home.choose(on=["phone"], d=0.4)
    assert home.press(look=False) is None
    until(lambda: not home.app.today.busy, 600)
    ps = by_hand(home.app)
    m = ps["Travel - JXL copies"]                                                         # above 0.3 it is no master, and not called one
    assert "--verify-roundtrip" in m["flags"] and m["distance"] == 0.4 and [(r["mode"], r["src"], r["dst"]) for r in m["rows"]] == [(2, str(home.src), str(home.lib / "Travel - JXL copies"))]
    c = ps[PHONE]["rows"][0]
    assert (c["src"], c["size"], c["sharpen"], c["icc"], ps[PHONE]["distance"]) == (str(home.lib / "Travel - JXL copies"), "long:3072", "screen", "sRGB", 1.0)
    head = (paths.data_dir() / "lists" / "Travel - JXL copies.csv").read_text("utf-8-sig").splitlines()
    assert len(head) == 2 and head[0].endswith("KeepFolders") and head[1].endswith("yes")  # an older jxl-photo refuses it whole


# --- what is there already ---------------------------------------------------------------------------------

def test_other_presets_stay_and_a_name_that_is_taken_gets_a_number(home):
    mine = {"last_origin_format": "tiff", "last_dest_format": "jxl", "last_output_mode": "8", "last_input_dir": str(home.lib), "note": "写真"}
    home.save({"presets": {MASTERS: mine, "NIGHT": mine}})
    a = home.app
    a.call("today", {})
    until(lambda: a.today.presets and not a.today.reading)
    assert a.today.public()["own"] and by_hand(a)["NIGHT"]["made"] is None               # the menu's own presets, as they are
    home.choose(off=["pack"])
    assert home.press() is None
    assert list(home.presets) == [MASTERS, "NIGHT", MASTERS + " 2"] and home.presets["NIGHT"] == mine == home.presets[MASTERS]
    s = a.today.public()
    assert s["steps"] == [MASTERS + " 2"] and by_hand(a)["NIGHT"]["made"] is None and by_hand(a)[MASTERS + " 2"]["made"]


@pytest.mark.parametrize("text,why", [("{ not json", "unreadable"), ('{"presets": {}, "of_a_later_version": 1}', "newer"), ('{"presets": {"A": {"schema": 9}}}', "newer")])
def test_a_presets_file_that_is_broken_or_newer_is_left_as_it_is(home, text, why):
    f = home.own / toolkit.CONFIG
    f.write_text(text, "utf-8")
    home.choose()
    x = home.press(look=False)
    assert x["key"] == f"make.why.{why}" and x["file"] == str(f) and f.read_text("utf-8") == text
    assert not (home.lib / MASTERS).exists() and nothing_noted(home) and names_in(home.own) == {*toolkit.SCRIPTS, toolkit.CONFIG}


FULL = {                                             # what lies in the result folder: how the page calls it
    "nothing": ((), "new"), "an empty folder in it": (("x\\",), "new"), "Windows' own file": (("desktop.ini",), "new"),
    "somebody's photo": (("mine.jpg",), "taken"), "a photo deep in it": (("x\\y\\mine.tif",), "taken"), "a JXL of a photo's name": (("a.jxl",), "taken")}


@pytest.mark.parametrize("what", FULL)
def test_a_result_folder_with_somebodys_files_is_refused(home, what):
    files, says = FULL[what]
    out = home.lib / MASTERS
    out.mkdir()
    for f in files:
        (out / f).parent.mkdir(parents=True, exist_ok=True)
        (out / f).mkdir() if f.endswith("\\") else (out / f).write_bytes(b"mine")
    was = there(out)
    d = home.choose(off=["pack"])
    assert d["parts"][0]["s"] == says
    x = home.press()
    assert there(out) == was
    assert (x is None and list(home.presets) == [MASTERS]) if says == "new" else (x["key"] == "make.why.not_empty" and home.presets == {} and not made.file().exists()), x                # (before anything is noted)


def converted(home, task="masters", **more):
    """As with Convert: the folder opened, and all of it made."""
    a = home.app
    a.open_paths([str(home.src)])
    until(lambda: a.col.done)
    kinds = ["tiff", "jpeg"] if task == "masters" else ["jpeg"]
    q = {"task": task, "opts": {"e": 3, **more}, "kinds": kinds}
    until(lambda: not (p := a.call("plan", q))["reading"] and not p["sorting"])           # (what is there already may have to be read; the page's button waits for it, too)
    a.call("run", q)
    until(lambda: not a.run.busy, 300)
    until(lambda: any(r["kind"] == "convert" for r in memory.runs()))
    assert not a.run.failed, a.run.failed


def test_what_convert_has_filled_is_taken_over_and_stays_as_it_is(home):
    """The way in from the end of a conversion. The JPEGs it packed lie among the
    masters, and new ones go there, too (tests/test_gui_twice.py)."""
    converted(home)
    (home.lib / MASTERS / "jxlphoto_not_perfect.txt").write_text("the scripts' own list", "utf-8")
    a, was = home.app, there(home.lib / MASTERS)
    assert a.make.public()["offer"] == {"name": "Travel", "k": "masters"}
    d = a.call("make", {"do": "from_run"})["draft"]
    d = home.ready()
    assert d["source"] == str(home.src) and [(p["on"], p["name"], p["s"]) for p in d["parts"]] == [(True, MASTERS, "filled"), (True, MASTERS, "filled"), (False, PHONE, "new")] and d["parts"][0]["n"] == 4
    assert (home.lib / MASTERS / "Harbour" / "checksums.md5").exists()                   # (the scripts' own, beside a packed JPEG)
    assert home.press() is None
    assert home.totals()[MASTERS] == (0, 0, 3, 0) and there(home.lib / MASTERS) == was    # all of it counts as up to date
    assert home.run()["word"] == "good"
    assert there(home.lib / MASTERS) == was and not (home.lib / PACK).exists()
    assert a.make.public()["offer"] is None                                              # somebody looks after it now


def test_masters_of_another_distance_that_are_there_are_told_before_the_press(home):
    """They stay as they are. The number is said only when each of them proves it."""
    converted(home, d=0.05)
    a = home.app
    told = lambda: a.make.public()["draft"]["other_d"]
    home.choose(d=0.1)
    until(lambda: told() == {"n": 3, "d": 0.05})                                          # (the packed JPEG among them has no distance)
    home.ask(do="set", d=0.05)
    home.ready()
    time.sleep(1)
    assert told() is None
    f = home.lib / MASTERS / "a.jxl"
    b = bytearray(f.read_bytes())
    b[-40] ^= 255                                                                         # one whose picture is not the one its notes speak of
    f.write_bytes(b)
    home.ask(do="set", d=0)
    until(lambda: told() == {"n": 3, "d": None})
    time.sleep(1.5)
    assert told() == {"n": 3, "d": None}
    home.ask(do="set", part="masters", on=False)
    assert told() is None


@pytest.mark.parametrize("what", ["packed", "one file more", "somebody's JXL of that name", "history was cleared", "another folder's"])
def test_only_what_the_window_itself_has_made_is_taken_over(home, what):
    if what == "somebody's JXL of that name":                                             # Convert left it alone, but a run by date would replace it
        foreign(home, home.lib / MASTERS / "a.jxl")
    converted(home, "pack" if what == "packed" else "masters")
    a, k = home.app, 1 if what == "packed" else 0
    if what == "one file more":
        (home.lib / MASTERS / "Harbour" / "z.jxl").write_bytes(b"mine")
    if what in ("history was cleared", "another folder's"):
        memory.clear()
        a.run = None
    if what == "another folder's":
        memory.add({"kind": "convert", "task": "masters", "at": 1.0, "folder": str(home.lib / MASTERS), "from": str(home.lib / "Other"), "items": []})
    was = there(home.lib)
    d = home.choose(on=["pack"] if k else ["masters"], off=["masters"] if k else ["pack"])
    assert d["parts"][k]["s"] == ("filled" if k else "taken")
    x = home.press()
    if k:
        assert x is None and home.totals()[PACK] == (0, 0, 1, 0)
    else:
        assert x["key"] == "make.why.not_empty" and home.presets == {} and there(home.lib) == was


def foreign(home, f, packed=False):
    """A JXL of another program's, older than any photo here."""
    f.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([paths.tool("cjxl"), str(jpg(home.own.parent / "other.jpg")), str(f), "--quiet", *(["--lossless_jpeg=1"] if packed else ["-d", "1", "--lossless_jpeg=0"])], check=True)
    os.utime(f, (1e9, 1e9))
    return f.read_bytes()


@pytest.mark.parametrize("how", ["a file picked", "copies", "into the folder itself", "stopped before the first"])
def test_where_convert_offers_nothing(home, how):
    a = home.app
    a.open_paths([str(home.src / "a.tif")] if how == "a file picked" else [str(home.src)])
    until(lambda: a.col.done)
    if how == "into the folder itself":
        a.outs["masters"] = str(home.src / "out")
    a.call("run", {"task": "srgb" if how == "copies" else "masters", "opts": {"e": 3}, "kinds": ["tiff"]})
    until(lambda: not a.run.busy, 300)
    if how == "stopped before the first":
        a.run.outputs.clear()
    assert a.make.public()["offer"] is None
    with pytest.raises(server.Problem):
        a.call("make", {"do": "from_run"})


# --- where it is refused, with the reason, before anything is written -------------------------------------------

def came_back(home):
    """Three masters in the folder, two of their TIFFs back beside them, one new TIFF, a web copy of it."""
    for f in home.src.rglob("*.jpg"):
        f.unlink()
    run = lambda script, *w: subprocess.run(paths.script_command(script) + [str(x) for x in w], capture_output=True, env=paths.child_env(), check=True)
    run(engine.ENCODER, home.src, "--mode", 8, "--distance", 0, "--effort", 1)
    for f in home.src.rglob("*.tif"):
        f.unlink()
    run(engine.DECODER, home.src / "Harbour", "--mode", 3)
    tif(home.src / "new.tif", 33, time.time() - 5000)


def test_nothing_is_offered_after_a_run_that_left_something_out(home):
    came_back(home)
    home.app.open_paths([str(home.src)])
    until(lambda: home.app.col.done)
    home.app.about_known.wait(60)
    b = {"task": "masters", "kinds": ["tiff"], "opts": {"d": 0, "e": 1, "verify": False}}
    until(lambda: not home.app.call("plan", b)["reading"])             # (the TIFFs that came back are read first)
    p = home.app.call("plan", b)
    home.app.call("run", {**b, "seen": p["sign"]})
    until(lambda: not home.app.run.busy)
    r = home.app.run.public()
    assert (r["ok"], r["made"], r["whole"], r["keep"]) == (1, {"n": 2, "a": ["TIFF_16bits"], "beside": False}, True, True)
    assert home.app.make.public()["offer"] is None
    with pytest.raises(calls.Problem, match="err.gone"):
        home.ask(do="from_run")
    # Taken along by the user's own word: then the routine would do the same.
    until(lambda: not home.app.call("plan", {**b, "made": ["tiff"]})["reading"])
    p = home.app.call("plan", {**b, "made": ["tiff"]})
    home.app.call("run", {**b, "made": ["tiff"], "seen": p["sign"]})
    until(lambda: not home.app.run.busy)
    assert home.app.run.public()["made"] is None and home.app.make.public()["offer"]


@pytest.mark.parametrize("where,camera,keep", [("recovered_jpeg", False, False), ("recovered_jpeg", True, False), ("beside", False, False), ("beside", True, True)])
def test_the_end_speaks_of_a_routine_only_where_it_would_take_them(home, where, camera, keep):
    """Web copies: a routine reads no JPEGs where all are copies, and passes over the scripts' own folder."""
    if not camera:
        (home.src / "Harbour" / "d.jpg").unlink()
    a = home.app
    a.open_paths([str(home.src)])
    until(lambda: a.col.done)
    a.about_known.wait(60)

    def go(b):
        until(lambda: not a.call("plan", b)["reading"])
        a.call("run", {**b, "seen": a.call("plan", b)["sign"]})
        until(lambda: not a.run.busy)
        return a.run.public()
    go({"task": "srgb", "kinds": ["tiff"], "opts": {"format": "jpeg"}, "way": {"n": 3 if where == "recovered_jpeg" else 8}})
    a.open_paths([str(home.src)])
    until(lambda: a.col.done)
    r = go({"task": "masters", "kinds": ["tiff", "jpeg"], "opts": {"d": 0, "e": 1, "verify": False}})
    assert r["ok"] == 3 + camera and r["made"]["n"] == 3 and a.make.public()["offer"] is None
    assert r["keep"] is keep


def test_a_routine_made_all_the_same_says_what_it_takes(home):
    """In the page that makes it, in its look, and in the quick look; after the run it is no news any more."""
    came_back(home)
    d = home.choose()
    until(lambda: home.draft["ready"] and home.draft["made"])
    two = {"n": 2, "a": ["TIFF_16bits"], "beside": False}
    assert home.draft["made"] == two and home.draft["count"]["tiff"] == 3
    home.ask(do="set", part="masters", on=False)
    home.ask(do="set", part="pack", on=True)
    assert home.ready()["made"] is None                                # (TIFFs are none of that part's)
    home.ask(do="set", part="masters", on=True)
    home.ask(do="set", part="pack", on=False)
    assert home.press() is None
    p, = home.app.today.public()["presets"]
    assert p["too"] == two and home.totals()[p["name"]][0] == 3
    assert home.run()["word"] == "good"
    p, = home.app.today.public()["presets"]
    assert p["too"] is None
    home.look()
    assert home.app.today.public()["presets"][0]["too"] is None        # they have their JXLs now
    subprocess.run(paths.script_command(engine.DECODER) + [str(home.src / "a.jxl"), "--mode", "3"], capture_output=True, env=paths.child_env(), check=True)
    home.app.call("quick", {})
    until(lambda: not home.app.today.quick.on, 120)
    assert home.app.today.public()["presets"][0]["too"] == {"n": 1, "a": ["TIFF_16bits"], "beside": False}


def test_a_routine_knows_an_edited_tiff_from_one_that_came_back(home):
    """The page that makes it reads them first; the look finds the same."""
    from test_gui_results import edit
    came_back(home)
    back = sorted((home.src / "Harbour" / "TIFF_16bits").glob("*.tif"))
    edit(back[0])
    home.choose()
    until(lambda: home.draft["ready"] and home.draft["made"])
    one = {"n": 1, "a": ["TIFF_16bits"], "beside": False}
    assert home.draft["made"] == one and home.draft["count"]["tiff"] == 3 and home.app.make.draft.count("tiff") == 2 and home.draft["proving"] == 0
    home.ask(do="set", part="pack", on=False)
    assert home.press() is None
    assert home.app.today.public()["presets"][0]["too"] == one


def test_a_jpeg_that_may_be_a_copy_is_none_yet(home):
    """Until it is read, it switches nothing on that would have to be switched off again."""
    home.choose()
    d = home.app.make.draft
    until(lambda: d.col.done)
    tif(home.src / "Harbour" / "d.tif")
    d.col.items.append(library.Item("x", str(home.src / "Harbour" / "d.tif"), "Harbour", 1))
    assert d.count("jpeg") == 1 and d.count("tiff") == 4
    jpeg = next(i for i in d.col.items if i.kind == "jpeg")
    jpeg.says, d.col.done = None, False
    assert d.count("jpeg") == 0 and d.count("tiff") == 4 and not d.public()["ready"]


def test_web_copies_are_no_reason_to_pack_jpegs(home):
    for f in home.src.rglob("*.jpg"):
        f.unlink()
    home.app.open_paths([str(home.src)])
    until(lambda: home.app.col.done)
    home.app.about_known.wait(60)
    b = {"task": "srgb", "kinds": ["tiff"], "opts": {"format": "jpeg"}, "way": {"n": 3}}
    home.app.call("run", {**b, "seen": home.app.call("plan", b)["sign"]})
    until(lambda: not home.app.run.busy)
    d = home.choose()
    assert {x["k"]: x["on"] for x in d["parts"]} == {"masters": True, "pack": False, "phone": False} and d["count"]["jpeg"] == 3 and d["made"] is None


def refused(home, why, said=""):
    x = home.press()
    assert x and x["key"] == f"make.why.{why}" and said in x["what"], x
    assert home.presets == {} and nothing_noted(home) and not list(make.lists_dir().glob("*.csv")) and home.app.today.folder == "" and home.app.today.half == []
    assert not re.search(r":\s*$", parts.words()[x["key"]]["pt"].replace("{a}", x["what"])), x      # no sentence ends at a colon


def nothing_noted(home):
    return made.known(str(home.own)) == ({"steps": [], "made": {}, "past": [], "half": {}}, "")


def junction(link, to):
    if subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(to)], capture_output=True).returncode:
        pytest.skip("no junctions here")


@pytest.mark.parametrize("how", ["in the photos", "a junction in the photos leads there", "a junction there leads back"])
def test_one_of_the_folders_inside_the_other(home, how):
    """jxl-photo judges it itself; the window only has the words."""
    out = home.lib / "out"
    out.mkdir()
    place = home.src if how == "in the photos" else out
    if how == "a junction in the photos leads there":
        junction(home.src / "way", out)
    if how == "a junction there leads back":
        (out / MASTERS).mkdir()
        junction(out / MASTERS / "way", home.src)
    home.choose(off=["pack"])
    home.picks.append(place)
    home.ask(do="place")
    refused(home, "not_empty" if how == "a junction there leads back" else "inside")      # (through it there are files in there)
    assert not (place / MASTERS).exists() or how == "a junction there leads back"


def test_a_whole_drive_and_a_folder_that_went(home):
    d = make.Draft(home.app, os.path.splitdrive(str(home.lib))[0] + "\\", col=type("C", (), {"items": [], "scanned": True, "public": lambda s, with_items: {
        "scanned": True, "done": True, "capped": False, "unread": 0, "folders": 0, "aside": 0, "kept": 0, "kept_jxl": 0, "kinds": {}}})(), on={"masters": True}, place=str(home.lib))
    home.app.make.begin(d)
    refused(home, "drive_root")
    home.choose(off=["pack"])
    shutil.move(home.src, home.lib / "Elsewhere")
    refused(home, "missing", str(home.src))


def test_a_place_that_takes_no_files(home):
    locked = home.lib / "locked"
    locked.mkdir()
    if subprocess.run(["icacls", str(locked), "/deny", "*S-1-1-0:(OI)(CI)(WD,AD)"], capture_output=True).returncode:
        pytest.skip("no icacls")
    try:
        home.choose(off=["pack"])
        home.picks.append(locked)
        home.ask(do="place")
        refused(home, "read_only", "locked")
    finally:
        subprocess.run(["icacls", str(locked), "/remove:d", "*S-1-1-0"], capture_output=True)


def test_settings_that_delete_are_named(home, monkeypatch, tmp_path):
    f = tmp_path / "settings.json"
    f.write_text(json.dumps({"jxl_tiff_encoder": {"DELETE_SOURCE": True}}), "utf-8")
    monkeypatch.setenv("JXLPHOTO_SETTINGS", str(f))
    home.choose(off=["pack"])
    refused(home, "settings_delete", str(f))
    assert home.app.PLACES["make_file"].find(home.app, {}) == str(f)


def answering(home, monkeypatch, say):
    """jxl-photo's command, but for the calls say() answers itself."""
    real = make.Make._ask

    def ask(m, folder, do, words, was=""):
        x = say(do, words)
        if isinstance(x, make.Refusal):
            raise x
        return x or real(m, folder, do, words, was)
    monkeypatch.setattr(make.Make, "_ask", ask)


@pytest.mark.parametrize("why", ["no_answer", "again", "busy", "wizard", "failed", "something new"])
def test_what_fails_at_the_second_part_leaves_nothing_of_the_first(home, monkeypatch, why):
    answering(home, monkeypatch, lambda do, w: make.Refusal(why, w.get("output", "")) if do == "save" and w["task"] == "derive_jxl" else None)
    home.choose(on=["phone"])
    refused(home, "failed" if why == "something new" else why)
    assert sorted(p.name for p in home.lib.iterdir()) == ["Travel"]                      # and no folder


def test_an_answer_that_is_none(home, monkeypatch):
    monkeypatch.setattr(engine, "preset_json_cmd", lambda *a: [sys.executable, "-c", "print('no JSON')"])
    home.choose(off=["pack"])
    refused(home, "failed")


def test_every_reason_of_jxl_photo_has_its_sentence():
    text = (ROOT / "jxl_photo.py").read_text("utf-8").split("# === FOLDER LISTS FOR A PROGRAM")[0]       # (those of `list --json`: test_gui_lists.py)
    said = set(re.findall(r'_PresetRefused\(\s*"([a-z_]+)"', text)) | set(re.findall(r'said\.append\("([a-z_]+)"\)', text)) | set(re.findall(r'else "(read_only)"', text))
    words = parts.words()
    assert len(said) > 15 and said <= set(make.WHY), said - set(make.WHY)
    assert all(f"make.why.{w}" in words for w in make.WHY) and {k[9:] for k in words if k.startswith("make.why.")} == set(make.WHY)


def test_what_changed_since_the_page_showed_it(home):
    home.choose(off=["pack"])
    sign = home.ready()["sign"]
    (home.lib / MASTERS).mkdir()
    (home.lib / MASTERS / "mine.jpg").write_bytes(b"mine")
    x = home.ask(do="make", sign=sign)["trouble"]
    assert x["key"] == "make.why.other" and home.presets == {}
    assert home.ready()["parts"][0]["s"] == "taken"
    assert home.ask(do="make")["trouble"]["key"] == "make.why.other"                      # a press that shows nothing


def test_not_beside_a_run_nor_beside_another_window(home):
    home.choose(off=["pack"])
    lock = routine.Lock()
    assert lock.take()
    try:
        with pytest.raises(server.Problem) as e:
            home.press()
        assert e.value.key == "today.other_on" and home.app.make.doing == ""
    finally:
        lock.free()
    home.app.today.busy = True
    try:
        with pytest.raises(server.Problem) as e:
            home.press(look=False)
        assert e.value.key == "err.look_on" and home.presets == {}
    finally:
        home.app.today.busy = False
    assert home.press() is None


def test_more_than_the_window_lists(home):
    home.choose(off=["pack"])
    home.app.make.draft.col.limit = 2
    assert home.draft["count"]["capped"]
    assert home.press() is None and home.totals()[MASTERS][0] == 3                        # the look says the number


# --- cut in the middle, and what somebody else has changed ----------------------------------------------------------

def test_a_preset_of_the_menu_is_only_looked_at_until_the_user_says_so(home):
    home.choose(off=["pack"])
    assert home.press() is None
    a, was, mine = home.app, make.lists_dir() / f"{MASTERS}.csv", home.own.parent / "mine.csv"
    shutil.copy2(was, mine)
    night = json.loads(json.dumps(home.presets[MASTERS]).replace(json.dumps(str(was)), json.dumps(str(mine))))
    assert forget(home) is None
    home.save({"presets": {"NIGHT": night}})
    a.call("today", {})
    until(lambda: a.today.presets and not a.today.reading)
    s, p = a.today.public(), by_hand(a)["NIGHT"]
    assert s["steps"] == [] and p["made"] is None and p["may"] and not p["here"]
    home.look()
    with pytest.raises(server.Problem):
        a.call("routine", {"steps": {"NIGHT": p["of"]}})
    a.call("make", {"do": "allow", "name": "NIGHT"})
    until(lambda: a.today.public()["steps"] == ["NIGHT"])
    p = by_hand(a)["NIGHT"]
    assert p["here"] and not p["may"] and home.run()["word"] == "good" and len(jxls(home.lib / MASTERS)) == 3
    # The user's own preset keeps the rule of the scripts: nobody asks whose a JXL is.
    foreign(home, home.lib / MASTERS / "a.jxl")
    home.look()
    p = by_hand(a)["NIGHT"]
    assert p["theirs"] is None and p["swaps"]["n"] == 1 and home.run()["word"] == "good" and home.totals()["NIGHT"] == (1, 1, 2, 0)
    a.call("make", {"do": "disallow", "name": "NIGHT"})
    until(lambda: a.today.public()["steps"] == [])
    assert by_hand(a)["NIGHT"]["may"]


# --- a making that was cut: noted before anything is written, never run, and forgotten ------------------------------

CHILD = """
import os, sys, ctypes
sys.path[:0] = [{root!r}, {tests!r}]
from pathlib import Path
from gui import made, make, others, paths, server, shell
from test_gui_today import until
paths.SCRIPTS_DIR = Path({own!r})
others.commands = lambda: []
moment, n = {moment!r}, dict(ask=0, note=0)
def die():
    ctypes.windll.kernel32.TerminateProcess(ctypes.c_void_p(-1), 9)
def counted(what, do):
    def go(*a, **k):
        n[what] += 1
        if moment == ("before", what, n[what]): die()
        r = do(*a, **k)
        if moment == ("after", what, n[what]): die()
        return r
    return go
make.Make._ask, made.change = counted("ask", make.Make._ask), counted("note", made.change)
app = server.App(shell.NoShell())
app.shell.pick_folder = lambda title: {src!r}
app.call("make", dict(do="source"))
ready = lambda: (lambda d: d["count"]["scanned"] and all(p["s"] != "?" for p in d["parts"]) and not d.get("comparing"))(app.make.public()["draft"])
until(ready)
app.call("make", dict(do="make", sign=app.make.public()["draft"]["sign"]))
print("NOT KILLED", app.make.trouble, flush=True)
app.close()
"""


def killed(home, *moment):
    """Another window makes the routine and is ended at this moment; then a new one."""
    home.app.close()
    r = subprocess.run([sys.executable, "-c", CHILD.format(root=str(ROOT), tests=str(ROOT / "tests"), own=str(home.own), src=str(home.src), moment=moment)], capture_output=True, text=True, timeout=300)
    assert r.returncode == 9, r.stdout + r.stderr
    again(home)


def again(home):
    a = home.app = server.App(shell.NoShell())
    a.shell.pick_folder = lambda title: str(home.picks.pop(0)) if home.picks else ""
    a.call("today", {})
    until(lambda: not a.today.reading)
    return a


def forget_half(home):
    r = home.ask(do="forget_half", id=home.app.today.public()["half"][0]["id"])["trouble"]
    until(lambda: not home.app.today.reading)
    return r


# The parts are masters and packed JPEGs: two answers of jxl-photo, and the notes at the beginning, after the first, at the end.
MOMENTS = [("after", "note", 1), ("after", "ask", 1), ("after", "note", 2), ("after", "ask", 2), ("before", "note", 3)]


@pytest.mark.parametrize("then", ["forgotten", "made again"])
@pytest.mark.parametrize("moment", MOMENTS, ids=lambda m: " ".join(map(str, m)) if isinstance(m, tuple) else m)
def test_killed_while_it_is_made(home, moment, then):
    killed(home, *moment)
    a = home.app
    s, n = a.today.public(), {1: 0, 2: 1}.get(moment[2], 2) if moment[1] == "note" else moment[2]
    assert len(home.presets) == n and [(h["name"], h["source"]) for h in s["half"]] == [("Travel", str(home.src))]
    assert s["presets"] == [] and s["steps"] == [] and not s["notes_bad"]                  # no word of the menu's presets, and nothing runs
    with pytest.raises(server.Problem):
        a.call("make", {"do": "allow", "name": MASTERS})
    if then == "forgotten":
        assert forget_half(home) is None
        assert nothing_noted(home) and home.presets == {} and list(make.lists_dir().glob("*")) == [] and [f.name for f in home.lib.iterdir()] == ["Travel"] and a.today.public()["half"] == []
        return
    d = home.choose()
    assert [p["s"] for p in d["parts"]] == ["new"] * 3 and home.press() is None
    assert a.today.public()["half"] == [] and list(home.presets) == [MASTERS, PACK] == a.today.public()["steps"] and home.totals()[MASTERS] == (3, 0, 0, 0)
    assert len(list(make.lists_dir().glob("*.csv"))) == 2


@pytest.mark.parametrize("moment", [("before", "note", 1), ("after", "note", 3)], ids=["before the first note", "after the last"])
def test_killed_before_or_after_nothing_is_half(home, moment):
    killed(home, *moment)
    s = home.app.today.public()
    assert s["half"] == [] and s["steps"] == ([MASTERS, PACK] if moment[2] == 3 else []) and all(p["made"] for p in s["presets"]) and (moment[2] == 3 or nothing_noted(home))


def test_a_list_without_its_preset_goes_too(home):
    """jxl-photo writes the list first: ended between the two, only that is there."""
    killed(home, "after", "ask", 1)
    home.save({"presets": {}})
    again(home)
    assert len(list(make.lists_dir().glob("*.csv"))) == 1 and len(home.app.today.public()["half"]) == 1
    assert forget_half(home) is None and list(make.lists_dir().glob("*")) == [] and nothing_noted(home)


def test_what_is_somebodys_stays_when_a_half_is_forgotten(home):
    """Photos in its folders, a preset with another recipe, another list, a folder with a file."""
    converted(home)
    was = there(home.lib / MASTERS)
    killed(home, "after", "ask", 2)
    d = json.loads((home.own / toolkit.CONFIG).read_text("utf-8"))
    d["presets"][PACK]["last_effort"] = 2                                                 # changed in the menu
    home.save(d)
    (make.lists_dir() / "other.csv").write_text("Source,Destination\nE:\\a,E:\\b\n", "utf-8")
    again(home)
    assert list(by_hand(home.app)) == [PACK] and by_hand(home.app)[PACK]["made"] is None
    assert forget_half(home) is None
    assert there(home.lib / MASTERS) == was and list(home.presets) == [PACK] and sorted(f.name for f in make.lists_dir().glob("*")) == [f"{PACK}.csv", "other.csv"] and nothing_noted(home)


def test_a_half_beside_another_window_that_is_at_it(home):
    """While somebody makes it, it is no left-over, and nobody can forget it."""
    killed(home, "after", "ask", 1)
    home.app.close()
    lock = routine.Lock()
    assert lock.take()
    try:
        a = again(home)
        assert a.today.public()["half"] == [] and a.today.public()["presets"] == []
        with pytest.raises(server.Problem) as e:
            home.ask(do="forget_half", id="1")
        assert e.value.key == "today.other_on" and len(home.presets) == 1
    finally:
        lock.free()
    until(lambda: a.today.half, 30)                                                      # it was cut: the window sees it by itself
    b = server.App(shell.NoShell())
    try:
        until(lambda: b.today.half)
        assert forget_half(home) is None
        with pytest.raises(server.Problem) as e:
            b.call("make", {"do": "forget_half", "id": "1"})
        assert e.value.key == "err.gone"
        until(lambda: not b.today.half, 30)
    finally:
        b.close()


@pytest.mark.parametrize("full", ["at once", "after the first note", "until later"])
def test_a_full_disk(home, monkeypatch, full):
    """Noted first: when that fails nothing was written. When nothing can be taken back it stays noted."""
    home.choose()
    with monkeypatch.context() as m:
        real, n = made.change, []

        def change(*a):
            n.append(1)
            if full == "at once" or len(n) > 1:
                raise made.NotWritten("[Errno 28] No space left on device")
            return real(*a)
        m.setattr(made, "change", change)
        if full == "until later":
            answering(home, m, lambda do, w: make.Refusal("failed", said="No space left") if do == "forget" else None)
        x = home.press()
    assert x["key"] == ("make.why.half" if full != "at once" else "make.why.read_only") and (full != "at once" or x["what"] == str(made.file())), x
    assert len(home.presets) == (full == "until later") and home.app.today.public()["steps"] == []
    if full == "at once":
        assert not made.file().exists() and home.app.today.half == []
        return
    assert len(home.app.today.public()["half"]) == 1                                     # (its note could not go either)
    home.choose()
    assert home.press() is None and list(home.presets) == [MASTERS, PACK] and home.app.today.public()["half"] == []


def test_no_reason_ends_at_a_colon(home):
    for w in make.WHY:
        x = make._told(make.Refusal(w), str(home.own))
        for text in parts.words()[x["key"]].values():
            assert not re.search(r":\s*$", text.replace("{a}", x["what"])), (w, text)


def test_notes_of_the_first_shape_are_read(home):
    """Those of before had no word for a half; and as long as there is none it is not written."""
    home.choose(off=["pack"])
    assert home.press() is None
    d = json.loads(made.file().read_text("utf-8"))
    assert set(d["folders"]["own"]) == {"steps", "made", "past"} and set(d["folders"]["own"]["made"]["1"]["parts"][0]) == {"preset", "sum", "list", "task", "output"}
    assert again(home).today.public()["steps"] == [MASTERS] and forget(home) is None
    for bad in ({"half": []}, {"half": {"1": {}}}, {"half": {"1": {"name": "a", "source": "b", "at": 1, "new": [], "parts": [{}]}}}, {"more": {}}):
        d["folders"]["own"].update(bad)
        made.file().write_text(json.dumps(d), "utf-8")
        assert made.known(str(home.own))[1] and made.steps(str(home.own)) == []
        for k in bad:
            del d["folders"]["own"][k]


# --- whose JXL it is, before one is replaced ----------------------------------------------------------------------------

def swaps(home, *names):
    ps = by_hand(home.app)
    return [(n, ps[n]["theirs"] and ps[n]["theirs"]["names"], ps[n]["swaps"]["n"]) for n in names]


def states(r):
    return [s["result"] and s["result"]["state"] for s in r["steps"]]


@pytest.mark.parametrize("when", ["before the look", "after the look", "during the step before", "after the first run", "found by the quick look"])
def test_a_routine_replaces_no_jxl_of_somebody_elses(home, monkeypatch, when):
    """It is named, that step does not start nor what is made from it, and the others go on."""
    a, f = home.app, home.lib / MASTERS / "Harbour" / "b.jxl"
    home.choose(on=["phone"])
    assert home.press() is None
    if when == "after the first run":
        assert home.run()["word"] == "good"
        tif(home.src / "Harbour" / "b.tif", 33)                                           # exported again, and its JXL is another program's by now
    real = home.lib / PHONE / "a.jxl" if when == "during the step before" else f
    was = []
    if when == "during the step before":
        run = routine.Step.run
        monkeypatch.setattr(routine.Step, "run", lambda step: (run(step), step.name == MASTERS and not step.dry and was.append(foreign(home, real))) and None)
    else:
        was.append(foreign(home, real))
    if when in ("before the look", "after the first run"):
        home.look()
        assert swaps(home, MASTERS, PACK) == [(MASTERS, ["Harbour\\b.jxl"], 0), (PACK, None, 0)]
    if when == "found by the quick look":
        a.call("quick", {})
        until(lambda: not a.today.quick.on)
        assert swaps(home, MASTERS) == [(MASTERS, ["Harbour\\b.jxl"], 0)]
    others_ = {k: v for k, v in there(home.lib / MASTERS).items() if k != "Harbour\\b.jxl"}
    r = home.run()
    assert real.read_bytes() == was[0] and r["word"] == "theirs" and not r["over"], r
    if when == "during the step before":
        assert states(r) == ["ok", "ok", "theirs"] and swaps(home, PHONE) == [(PHONE, ["a.jxl"], 0)] and len(jxls(home.lib / MASTERS)) == 3 and jxls(home.lib / PHONE) == ["a.jxl"]
        assert a.PLACES["theirs"].find(a, {"name": PHONE}) == str(real)
        return
    assert states(r) == ["theirs", "ok", "held"] and r["steps"][2]["result"]["after"] == MASTERS and swaps(home, MASTERS) == [(MASTERS, ["Harbour\\b.jxl"], 0)]
    assert jxls(home.lib / PACK) == ["Harbour\\d.jxl"] and {k: v for k, v in there(home.lib / MASTERS).items() if k != "Harbour\\b.jxl"} == others_
    # Until the next look it stays so, also when the file has gone: the question said it.
    f.rename(f.with_name("mine.jxl"))
    assert states(home.run()) == ["theirs", "ok", "held"]
    home.look()
    assert swaps(home, MASTERS) == [(MASTERS, None, 0)] and home.run()["word"] == "good"
    assert f.with_name("mine.jxl").read_bytes() == was[0] and len(jxls(home.lib / PHONE)) >= 3


def test_one_that_can_not_be_told_counts_as_somebodys(home, monkeypatch):
    home.choose(off=["pack"])
    assert home.press() is None and home.run()["word"] == "good"
    tif(home.src / "a.tif", 33)
    home.look()
    assert swaps(home, MASTERS) == [(MASTERS, None, 1)]                                   # ours, exported again: it is replaced as said
    with monkeypatch.context() as m:
        m.setattr(engine.probe, "ask", lambda **q: (_ for _ in ()).throw(RuntimeError("the probe ended")))
        whose._proven.clear()
        r = home.run()
        assert states(r) == ["theirs"] and r["steps"][0]["result"]["theirs"] == {"n": 0, "names": [], "unread": str(home.lib / MASTERS)}
    home.look()
    r = home.run()
    assert r["word"] == "good" and home.totals()[MASTERS] == (1, 1, 2, 0)


def test_one_that_another_program_holds_is_not_called_somebodys(home):
    """A virus scanner, OneDrive, a viewer: our own JXL can't be read during one look. Nobody is told to move it, and the next look asks again."""
    import ctypes
    home.choose(off=["pack"])
    assert home.press() is None and home.run()["word"] == "good"
    f = home.lib / MASTERS / "a.jxl"
    tif(home.src / "a.tif", 34)
    k = ctypes.WinDLL("kernel32")
    k.CreateFileW.restype = ctypes.c_void_p
    h = ctypes.c_void_p(k.CreateFileW(str(f), 0x80000000, 0, None, 3, 0, None))
    try:
        home.look()
        x = by_hand(home.app)[MASTERS]["theirs"]
        assert x == {"n": 0, "names": [], "unread": str(home.lib / MASTERS)}
        g = home.lib / MASTERS / "Harbour" / "b.jxl"                                      # beside one that is somebody's: that one is named, and it alone
        kept = g.read_bytes()
        foreign(home, g)
        home.look()
        assert by_hand(home.app)[MASTERS]["theirs"] == {"n": 1, "names": ["Harbour\\b.jxl"], "unread": ""}
        g.write_bytes(b"no picture at all")
        os.utime(g, (1e9, 1e9))
        home.look()
        assert by_hand(home.app)[MASTERS]["theirs"]["names"] == ["Harbour\\b.jxl"]           # what is no JXL is somebody's, not "not now"
        g.write_bytes(kept)
    finally:
        k.CloseHandle(h)
    home.look()
    assert by_hand(home.app)[MASTERS]["theirs"] is None
    assert home.run()["word"] == "good"


def test_the_page_must_have_said_which_do_not_start(home):
    home.choose(off=["pack"])
    assert home.press() is None
    foreign(home, home.lib / MASTERS / "a.jxl")
    home.look()
    p = by_hand(home.app)[MASTERS]
    with pytest.raises(server.Problem) as e:
        home.app.call("routine", {"steps": {MASTERS: p["of"]}, "held": []})
    assert e.value.key == "today.held_other"
    home.app.call("routine", {"steps": {MASTERS: p["of"]}, "held": [MASTERS]})
    until(lambda: not home.app.today.busy)
    assert home.app.today.public()["routine"]["word"] == "theirs"


@pytest.mark.parametrize("x", ["yes", {"n": 1}, {"n": 1, "files": [], "unread": ""}, {"n": "1", "files": ["a"], "unread": ""}, [1]])
def test_a_kept_answer_that_is_broken_still_stands_in_the_way(x):
    assert whose.is_theirs(x)["unread"] and whose.is_theirs(None) is None and whose.shown(None, whose.is_theirs(x))["n"] == 0


def test_which_are_older_than_a_photo_of_their_name(tmp_path):
    """By the names the scripts give: folders kept, pages of a scan, any case; also behind a junction."""
    src, out = tmp_path / "src", tmp_path / "out"
    old = lambda f, t: (f.parent.mkdir(parents=True, exist_ok=True), f.write_bytes(b"x"), os.utime(f, (t, t)))
    for f, t in (("a.tif", 9), ("b.tiff", 9), ("same.tif", 5), ("In\\C.TIF", 9), ("scan.tif", 9), ("d.jpg", 9), ("new.tif", 9), ("Way\\w.tif", 9), ("x.y.tif", 9)):
        old(src / f, t)
    for f, t in (("A.JXL", 5), ("b.jxl", 9), ("same.jxl", 5), ("In\\c.jxl", 5), ("scan_page2_thumbnail.jxl", 5), ("d.jxl", 5), ("lone.jxl", 5), ("In\\a.jxl", 5), ("x.y.jxl", 5)):
        old(out / f, t)
    old(tmp_path / "mine" / "w.jxl", 5)
    junction(out / "Way", tmp_path / "mine")
    got = whose.older(str(src), str(out), whose.TIFFS)
    assert sorted((os.path.relpath(f, out), [os.path.relpath(p, src) for p in ps]) for f, ps in got) == [
        ("A.JXL", ["a.tif"]), ("In\\c.jxl", ["In\\C.TIF"]), ("Way\\w.jxl", ["Way\\w.tif"]), ("scan_page2_thumbnail.jxl", ["scan.tif"]), ("x.y.jxl", ["x.y.tif"])]
    assert whose.older(str(src), str(tmp_path / "none"), whose.TIFFS) == []


# --- made again when photos have gone from the source -------------------------------------------------------------------

@pytest.mark.parametrize("gone", ["a photo", "an event", "a JPEG"])
def test_forgotten_and_made_again_after_photos_were_deleted(home, gone):
    home.choose(on=["phone"])
    assert home.press() is None and home.run()["word"] == "good"
    assert forget(home) is None
    if gone == "an event":
        shutil.rmtree(home.src / "Harbour")
        jpg(home.src / "e.jpg")
    else:
        (home.src / "Harbour" / ("b.tif" if gone == "a photo" else "d.jpg")).unlink()
    was = there(home.lib)
    assert [p["s"] for p in home.choose(on=["masters", "pack", "phone"])["parts"]] == ["filled"] * 3
    assert home.press() is None and there(home.lib) == was


@pytest.mark.parametrize("what", ["the mark of another folder", "no mark", "another JPEG"])
def test_with_no_photo_of_its_name_the_mark_must_name_this_source(home, what):
    home.choose()
    assert home.press() is None and home.run()["word"] == "good" and forget(home) is None
    a, k = home.lib / MASTERS / "a.jxl", 0
    if what == "the mark of another folder":                                              # b's JXL as a's, and a's photo has gone
        shutil.copy2(home.lib / MASTERS / "Harbour" / "b.jxl", a)
        (home.src / "a.tif").unlink()
    elif what == "no mark":
        foreign(home, a)
        (home.src / "a.tif").unlink()
    else:
        k = 1
        foreign(home, home.lib / PACK / "Harbour" / "d.jxl", packed=True)
        (home.src / "Harbour" / "d.jpg").unlink()
    d = home.choose(on=["masters", "pack"])
    assert (d["parts"][k]["s"], d["parts"][k].get("a")) == ("taken", ["a.jxl", "d.jxl"][k]) and d["parts"][1 - k]["s"] == "filled"


def test_a_photo_that_a_rule_gives_no_copy_takes_the_tick_away(home, monkeypatch):
    """The scripts may leave a photo alone and count it as skipped: then its copy is missing."""
    home.choose(off=["pack"], on=["phone"])
    assert home.press() is None
    real = routine.Step._outcome

    def outcome(step, code):
        r = real(step, code)
        if step.name == PHONE:
            r["items"].append({"row": 1, "class": "policy", "file": str(home.lib / MASTERS / "a.jxl"), "why": "another lossy re-encode"})
        return r
    monkeypatch.setattr(routine.Step, "_outcome", outcome)
    r = home.run()
    x = r["steps"][1]["result"]
    assert r["word"] == "left" and x["say"] == "left" and x["noted"] == ["a.jxl"] and x["rule"] == 1 and r["steps"][0]["result"]["say"] == "good" and r["covers"] == ["Travel"]


def test_pressed_before_any_look(home, monkeypatch):
    home.choose(off=["pack"])
    with monkeypatch.context() as m:
        m.setattr(today.Today, "start", lambda t, names: None)
        assert home.press() is None
    r = home.run()
    assert r["over"]["key"] == "over.never" and jxls(home.lib) == []


@pytest.mark.parametrize("packed", [True, False])
def test_a_jxl_of_somebody_elses_that_came_later(home, packed):
    """One that holds a JPEG stays, and its photo needs a look. One without any
    mark counts by its date for the scripts, as in each of their modes: so the step
    does not start, and the page names it before the run."""
    home.choose(off=["pack"])
    assert home.press() is None
    f = home.lib / MASTERS / "a.jxl"
    was = foreign(home, f, packed)
    todo, over = home.look()[MASTERS][:2]
    if packed:
        r = home.run()
        assert over == 0 and f.read_bytes() == was and r["word"] == "look" and r["steps"][0]["result"]["total"]["err"] == 1, r
        assert jxls(home.lib / MASTERS) == ["Harbour\\b.jxl", "Harbour\\c.jxl", "a.jxl"]
    else:
        p = by_hand(home.app)[MASTERS]
        assert (todo, over) == (3, 1) and p["swaps"]["n"] == 0 and p["most"] is None and p["theirs"] == {"n": 1, "names": ["a.jxl"], "unread": ""} and f.read_bytes() == was


def test_an_event_gets_another_name(home):
    home.choose(off=["pack"])
    assert home.press() is None and home.run()["word"] == "good"
    (home.src / "Harbour").rename(home.src / "Old harbour")
    assert home.look()[MASTERS][0] == 2 and home.run()["word"] == "good"
    assert jxls(home.lib / MASTERS) == ["Harbour\\b.jxl", "Harbour\\c.jxl", "Old harbour\\b.jxl", "Old harbour\\c.jxl", "a.jxl"]


def forget(home, name=MASTERS):
    a = home.app
    r = a.call("make", {"do": "forget", "id": by_hand(a)[name]["made"]["id"]})
    until(lambda: not a.today.reading)
    return r["trouble"]


def test_forgotten_and_made_again(home):
    """The photos stay, the lists go, and nothing that was known of it begins with the next one."""
    a = home.app
    home.choose(on=["phone"])
    assert home.press() is None and home.run()["word"] == "good"
    a.call("lines", {"set": [{"name": PHONE, "keys": None, "on": False}]})
    was = there(home.lib)
    assert forget(home) is None
    assert there(home.lib) == was and home.presets == {} and not list(make.lists_dir().glob("*")) and a.today.public()["folder"] == ""
    assert MASTERS not in json.dumps([paths.read_json(today.counts_file()), paths.read_json(today.results_file())]) and PHONE not in (paths.data_dir() / "lines.json").read_text("utf-8")
    d = home.choose(on=["phone"], d=0)                                                    # another recipe, the same folders
    assert [p["s"] for p in d["parts"]] == ["filled"] * 3
    assert home.press() is None
    assert not any(p["off"] or p["all_off"] for p in a.today.public()["presets"]) and home.totals()[MASTERS] == (0, 0, 3, 0) and there(home.lib) == was


def test_what_somebody_changed_in_the_menu_is_theirs(home):
    a = home.app
    home.choose()
    assert home.press() is None
    d = json.loads((home.own / toolkit.CONFIG).read_text("utf-8"))
    d["presets"][PACK]["last_effort"] = 2
    home.save(d)
    a.call("today", {})
    until(lambda: not a.today.reading and by_hand(a)[PACK]["made"] is None)
    assert by_hand(a)[MASTERS]["made"] and by_hand(a)[PACK]["here"] and by_hand(a)[PACK]["again"]         # it has to be looked at anew
    x = forget(home)
    assert x["key"] == "make.left" and x["what"] == PACK and list(home.presets) == [PACK] and home.presets[PACK]["last_effort"] == 2
    assert (paths.data_dir() / "lists" / f"{PACK}.csv").exists() and a.today.public()["steps"] == [] and by_hand(a)[PACK]["may"]


def test_forgetting_that_fails_in_the_middle_can_be_done_again(home, monkeypatch):
    home.choose()
    assert home.press() is None
    with monkeypatch.context() as m:
        answering(home, m, lambda do, w: make.Refusal("busy") if do == "forget" and w["name"] == MASTERS else None)
        assert forget(home)["key"] == "make.why.busy"
    assert list(home.presets) == [MASTERS] and home.app.today.public()["steps"] == [MASTERS] and by_hand(home.app)[MASTERS]["made"]
    assert forget(home) is None and home.presets == {}


def test_the_whole_folder_got_another_name(home):
    home.choose(off=["pack"])
    assert home.press() is None and home.run()["word"] == "good"
    home.src.rename(home.lib / "Journey")
    was = there(home.lib / MASTERS)
    r = home.run()
    assert r["over"]["key"] == "over.gone" and there(home.lib / MASTERS) == was
    assert forget(home) is None
    home.src = home.lib / "Journey"
    home.choose(off=["pack"])
    assert home.press() is None and home.run()["word"] == "good" and len(jxls(home.lib / "Journey - JXL masters")) == 3 and there(home.lib / MASTERS) == was


@pytest.mark.parametrize("text", ["{ not json", '{"schema": 2, "folders": {}}', '{"schema": 1, "folders": {"own": {"steps": [{"preset": "--overwrite"}], "made": {}, "past": []}}}', "[]"])
def test_notes_that_can_not_be_read_let_nothing_run(home, text):
    a = home.app
    home.choose(off=["pack"])
    assert home.press() is None
    made.file().write_text(text, "utf-8")
    a.call("today", {})
    until(lambda: not a.today.reading)
    s = a.today.public()
    assert s["notes_bad"] and s["steps"] == [] and by_hand(a)[MASTERS]["may"] and made.file().read_text("utf-8") == text
    a.call("make", {"do": "allow", "name": MASTERS})                                      # the user's press: the old file is kept beside the new one
    until(lambda: not a.today.reading and a.today.public()["steps"] == [MASTERS])
    assert not a.today.public()["notes_bad"] and [f.read_text("utf-8") for f in paths.data_dir().glob("routines_*_old.json")] == [text]


def test_notes_that_are_held_by_another_program_are_not_put_aside(home, monkeypatch):
    home.choose(off=["pack"])
    assert home.press() is None
    was = made.file().read_text("utf-8")
    monkeypatch.setattr(made.paths, "load_json", lambda f: (_ for _ in ()).throw(PermissionError(13, "held")))
    monkeypatch.setattr(Path, "read_bytes", lambda f: (_ for _ in ()).throw(PermissionError(13, "held")))
    with pytest.raises(made.NotWritten):
        made.change(home.app.today.folder, lambda e: e["steps"].clear())
    monkeypatch.undo()
    assert open(made_file(home), encoding="utf-8").read() == was


def test_notes_are_of_one_folder(home, tmp_path):
    made.change(str(home.own), lambda e: e["steps"].append({"preset": "A"}))
    assert [s["preset"] for s in made.steps(str(home.own))] == ["A"] and made.steps(str(tmp_path / "kit")) == [] == made.steps("")
    with pytest.raises(ValueError):                                                       # and none of a form nobody could read again
        made.change(str(home.own), lambda e: e["steps"].append({"preset": "--overwrite"}))
    assert [s["preset"] for s in made.steps(str(home.own))] == ["A"]


def made_file(home):
    return home.own.parents[1] / "data" / "routines.json"


# --- whose scripts, whose presets, whose steps -------------------------------------------------------------------------

def test_where_the_presets_are_looked_for(tmp_path, monkeypatch):
    """Beside the scripts, else in the user's own folder; one function for all."""
    monkeypatch.setattr(toolkit.Path, "home", lambda: tmp_path / "nobody")
    kit = tmp_path / "kit"
    kit.mkdir()
    home = Path(os.environ.get("USERPROFILE") or tmp_path / "nobody") / toolkit.CONFIG
    monkeypatch.delenv(toolkit.ONLY, raising=False)
    assert Path(toolkit.presets_file(str(kit))) == home
    monkeypatch.setenv(toolkit.ONLY, "beside")
    assert Path(toolkit.presets_file(str(kit))) == kit / toolkit.CONFIG
    monkeypatch.delenv(toolkit.ONLY)
    (kit / toolkit.CONFIG).write_text("{}", "utf-8")
    assert Path(toolkit.presets_file(str(kit))) == kit / toolkit.CONFIG
    named = {f.name for f in (ROOT / "gui").glob("*.py") if "jxl_tools_config" in f.read_text("utf-8") or "toolkit.CONFIG" in f.read_text("utf-8")}
    assert named == {"toolkit.py", "news.py", "make.py", "lists.py"}                                  # news: whether the menu's switch for updates is off; make, lists: the guard of the tests


def test_when_the_programs_own_scripts_are_taken(home):
    assert toolkit.in_use() == ""                                                         # a file without a preset says nothing
    home.save({"presets": {"A": {}}})
    assert toolkit.in_use() == str(home.own) and toolkit.is_own(home.own) and toolkit.known_as(str(home.own)) == "own"
    (home.own / toolkit.CONFIG).write_text("{", "utf-8")                                  # that must be said
    assert toolkit.in_use() == str(home.own)
    a = home.app.call("today", {})
    assert a["problem"] == "tk.config" and a["file"] == str(home.own / toolkit.CONFIG)
    (home.own / toolkit.CONFIG).unlink()
    assert toolkit.in_use() == "" and home.app.call("today", {})["folder"] == ""
    home.save({"presets": {"A": {}}})                                                     # saved in the menu while the window is open: it comes by itself
    until(lambda: home.app.today.folder == str(home.own) and home.app.today.presets, 30)


def test_the_next_version_in_another_folder_knows_all_of_it(home, monkeypatch, tmp_path):
    home.choose(off=["pack"])
    assert home.press() is None
    new = tmp_path / "program 3.1" / "scripts"
    shutil.copytree(home.own, new)
    home.app.close()
    monkeypatch.setattr(paths, "SCRIPTS_DIR", new)
    b = server.App(shell.NoShell())
    try:
        until(lambda: b.today.presets and not b.today.reading)
        s = b.today.public()
        assert s["folder"] == str(new) and s["steps"] == [MASTERS] and s["presets"][0]["made"] and s["presets"][0]["counted"] and s["results"][MASTERS]["total"]["todo"] == 3
    finally:
        b.close()


def test_only_runs_of_a_preset_stand_against_the_programs_own_scripts(home):
    """Compare and Convert of another window use the same scripts."""
    py, own = sys.executable, str(home.own)
    what = lambda *w, folder=own: others.what([py, *w], folder, ["MINE"], [])
    enc = os.path.join(own, "jxl_recompressor.py")
    assert what(enc, "a.jxl", "out") == "" and what(os.path.join(own, "jxl_photo.py"), "--run-preset", "MINE") == "MINE"
    assert what("E:\\kit\\jxl_recompressor.py", "a.jxl", folder="E:\\kit") == "jxl_recompressor.py"


def test_the_programs_own_tools_come_first_for_its_own_scripts(home, monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "_dirs", [str(tmp_path / "tools")])
    first = lambda folder: paths.toolkit_env(tmp_path, folder)["PATH"].split(os.pathsep)[0] == str(tmp_path / "tools")
    assert first(str(home.own)) and not first(str(tmp_path)) and not first("")


def test_the_users_own_folder_and_steps_come_first(tmp_path):
    """The window's steps never stop or move the user's."""
    ps = [{"name": n, "after": a} for n, a in (("A", []), ("B", ["W"]), ("C", ["B"]), ("W", ["V"]), ("V", []), ("Z", ["C"]))]
    his, own = [{"preset": n, "first": None} for n in ("A", "B", "C")], [{"preset": n, "first": None} for n in ("Z", "W", "gone", "V", "A")]
    names = lambda steps: [s["preset"] for s in steps]
    got, bad = today.fitting(str(tmp_path), his, ps, own)
    assert not bad and names(got) == ["A", "V", "W", "B", "C", "Z"]
    assert names(today.fitting(str(tmp_path), [], ps, own)[0]) == ["V", "W", "A", "Z"] or names(today.fitting(str(tmp_path), [], ps, own)[0])[:2] == ["A", "V"]
    assert today.fitting(str(tmp_path), [{"preset": "gone", "first": None}], ps, own)[1]["key"] == "steps.no_preset"


def test_no_menu_preset_is_offered_beside_a_steps_file(home):
    a = home.app
    home.choose(off=["pack"])
    assert home.press() is None
    d = json.loads((home.own / toolkit.CONFIG).read_text("utf-8"))
    d["presets"]["NIGHT"] = json.loads(json.dumps(d["presets"][MASTERS]))
    home.save(d)
    a.call("today", {})
    until(lambda: not a.today.reading and "NIGHT" in by_hand(a))
    assert by_hand(a)["NIGHT"]["may"] and by_hand(a)["NIGHT"]["made"] is None
    steps = home.own / toolkit.STEPS
    steps.write_text(json.dumps({"schema": 1, "steps": [{"preset": "NIGHT"}]}), "utf-8")
    a.call("today", {})
    until(lambda: not a.today.reading and a.today.public()["steps"] == ["NIGHT", MASTERS])
    del d["presets"]["NIGHT"]
    d["presets"]["DAY"] = d["presets"][MASTERS]
    home.save(d)
    steps.write_text(json.dumps({"schema": 1, "steps": [{"preset": MASTERS}]}), "utf-8")
    a.call("today", {})
    until(lambda: not a.today.reading and "DAY" in by_hand(a))
    assert not by_hand(a)["DAY"]["may"]
    with pytest.raises(server.Problem):
        a.call("make", {"do": "allow", "name": "DAY"})
    assert json.loads(steps.read_text("utf-8")) == {"schema": 1, "steps": [{"preset": MASTERS}]}          # never written


def test_an_older_jxl_photo_in_the_users_folder(home, monkeypatch, tmp_path):
    monkeypatch.setattr(folders, "can", lambda folder, word: False)
    kit = tmp_path / "kit"
    shutil.copytree(home.own, kit)
    (kit / toolkit.CONFIG).write_text(json.dumps({"presets": {"A": {}}}), "utf-8")
    home.picks.append(kit)
    home.app.call("toolkit", {})
    until(lambda: not home.app.today.reading)
    home.choose(off=["pack"])
    x = home.press()
    assert x["key"] == "make.why.old" and x["what"] == str(kit) and json.loads((kit / toolkit.CONFIG).read_text("utf-8")) == {"presets": {"A": {}}}


# --- the one command, and the words -----------------------------------------------------------------------------------------

def test_the_command_has_two_words_and_no_other(home):
    c = engine.preset_json_cmd(str(home.own), "save")
    assert c[1:] == [str(home.own / "jxl_photo.py"), "preset", "--json", "--do", "save"] and engine.preset_json_cmd(str(home.own), "forget", "a" * 64)[-2:] == ["--was", "a" * 64]
    for bad in (("folders",), ("delete",), ("save", "a" * 64), ("forget",), ("forget", "x"), ("--overwrite",)):
        with pytest.raises(engine.Refused):
            engine.preset_json_cmd(str(home.own), *bad)
    text = (ROOT / "gui" / "make.py").read_text("utf-8")
    assert not [f for f in engine.FORBIDDEN if f in text]


@pytest.mark.parametrize("name,want", [("Travel", "Travel - JXL masters"), ("x" * 60, "x" * 26 + " - JXL masters"), ("--Travel", "Travel - JXL masters"), ("写真 100% [x]", "写真 100% [x] - JXL masters"), ("a" * 25 + " bc", "a" * 25 + " - JXL masters")])
def test_its_name_is_that_of_the_folder(home, name, want):
    d = home.choose()
    x = home.app.make.draft
    x.source = str(home.lib / name)
    assert x.preset("masters") == want and len(want) <= 40 and d["name"] == "Travel"


@pytest.mark.parametrize("tiffs,jpegs,clicks,want", [
    (3, 1, [], "MP."), (3, 0, [], "M.."), (0, 2, [], ".P."), (0, 0, [], "..."), (3, 1, ["+phone"], "MPC"), (0, 2, ["+phone"], ".PC"), (0, 0, ["+phone"], "M.C"),
    (3, 1, ["-pack", "-masters", "+phone"], "M.C"), (3, 1, ["+phone", "-masters"], ".PC"), (3, 0, ["+phone", "-masters"], "..."), (3, 1, ["+phone", "-phone"], "MP.")])
def test_the_ticks_and_what_goes_along(home, tiffs, jpegs, clicks, want):
    """Copies need something to be made from, and are never made from both."""
    d = make.Draft.__new__(make.Draft)
    items = [library.Item(str(n), f"E:\\{n}.{e}", "", 1) for n, e in enumerate(["tif"] * tiffs + ["jpg"] * jpegs)]
    d.on, d.col = {}, type("C", (), {"items": items, "picked": [], "made_in": {}, "sent": {}, "results": None, "turn": 0, "done": True})()
    for c in clicks:
        d.set(c[1:], c[0] == "+")
    assert "".join(x if d.parts[k] else "." for k, x in zip(make.PARTS, "MPC")) == want
    assert d.before() == ("masters" if "M" in want else "pack")


def test_a_conversion_leads_to_free_up_space_only_where_that_can_take_its_originals(home, monkeypatch):
    """(aside.py: after) Not before Sync looks after the folder, not for copies, not when the JXLs went elsewhere, and
    only the folders of that conversion."""
    frees = lambda: home.app.make.public()["frees"]
    converted(home)
    assert frees() is None and home.app.make.public()["offer"]                          # nobody looks after it yet
    home.ask(do="from_run")
    home.ready()
    assert home.press() is None
    f = frees()
    offers = {o["name"]: o for o in home.app.aside.offers()}
    assert f["name"] in offers and f["src"] == [str(home.src)] and offers[f["name"]]["kind"] == "tiff"
    tif(home.src / "Harbour" / "new.tif", 30)
    converted(home)                                                                      # by hand, into the same place
    assert frees() == f
    row = home.app.aside.offers
    home.app.aside.offers = lambda: [{**o, "rows": [{**r, "why": "cloud"} for r in o["rows"]]} for o in row()]
    assert frees() is None
    home.app.aside.offers = lambda: [{**o, "rows": [{**r, "off": True} for r in o["rows"]]} for o in row()]
    assert frees() is None
    home.app.aside.offers = row
    other = home.lib / "Elsewhere"
    with monkeypatch.context() as m:
        m.setattr(convert, "default_out", lambda col, task: str(other))
        converted(home)
    assert len(jxls(other)) >= 4 and frees() is None                                     # the scripts would not find these
    for d in (0.5, 0.1):
        tif(home.src / f"later{d}.tif", 40)
        converted(home, d=d)
        assert (frees() is None) == (d == 0.5)                                           # a copy proves no original
    before = there(home.lib)
    assert home.app.aside.public()["look"] is None and there(home.lib) == before         # nothing was pressed for anybody

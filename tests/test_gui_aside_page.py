"""Freeing space (gui/aside.py): originals set aside and put back, state by state.

    WHICH FOLDERS
    masters up to 0.1, packed JPEGs without loss, a routine made here     offered, one ticked by the page
    copies, a distance above 0.1, a preset that deletes or moves          not there
    a preset the scripts refuse a look for (the overwrite guard off)      the folder is refused, in their own words
    a folder in a cloud folder; one whose drive is away; one that is off  named; the first two never asked for, the last only by its own box
    BEFORE A START
    a conversion, Sync, another window, the .bat, a quick look            refused, nothing begins
    an old jxl-photo folder                                               the page says which version it needs
    THE LOOK      each row of the scripts' own table (test_v300_k3_set_aside.py): offered, or why it stays; a folder refused
                  as a whole; one that is not there; one nobody answered for: never "nothing in it"
    THE PRESS     the same table: what went, what stayed and why, counted on the disk and not taken from the look
                  stopped; stopped now; the window killed; the disk full; another run at it; the drive pulled out
    A LOOK BELONGS TO WHAT IT LOOKED AT      another tick, list, preset, recipe or disk since: it is gone from the page, and its press refused
    THE NUMBER    good once, only with the count that was shown, only the last one; no path, no name, no option
    WHERE A PHOTO IS     by the lines this very press wrote, never by a name; in another dated folder: said so, with its place;
                  "found nowhere" only after all of them were asked
    THE FOLDERS   never made, empty again: not spoken of; without a journal, two put together: what can't go back is said; here, away (also another disk under its letter), gone, under another letter, empty, made by somebody else
    BACK          all; a new export at the old place; changed in the folder; stopped; killed
    THE DOOR      four shapes, one caller, and nothing of it from any other page

Every press goes to a drive of the test's own (gui_aside_helper.py), and after each
one every photo is looked for by its content: whole, in one of the two places.
"""
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")
pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows")

import gui_aside_helper as h  # noqa: E402
import test_v300_k3_set_aside as k3  # noqa: E402
from gui import aside, convert, engine, memory, others, parts, paths, routine, server, shell, toolkit, work  # noqa: E402
from test_gui_today import needs, until  # noqa: E402

PHOTOS = (".tif", ".tiff", ".jpg", ".jpeg")


def sums(folder, *exts):
    return {str(f.relative_to(folder)): hashlib.sha256(f.read_bytes()).hexdigest() for f in Path(folder).rglob("*") if f.is_file() and (not exts or f.suffix.lower() in exts)}


# --- one drive, one jxl-photo and one converted library for all of these tests ----------------------------

@pytest.fixture(scope="module")
def place(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("aside")
    with h.drive(tmp / "top") as d:
        kit, lib = h.make_kit(tmp / "kit"), d.top / "Fotos 写真"
        for y in ("2024", "2025"):
            for i in range(3):
                h._tif(lib / y / "Kyoto [x]" / "_EXPORT" / "TIFF16" / f"p{y}{i}.tif", int(y) % 100 + i)
        for i in range(3):
            h._jpg(lib / "j" / f"j{i}.jpg", i)
        (lib / "copies").mkdir()
        h.write_list(kit / "m1.csv", h.rows_of([lib / "2024" / "Kyoto [x]", lib / "2025" / "Kyoto [x]"]))
        presets = {"MASTERS": h.masters(kit / "m1.csv"), "JPEG": h.packs("", last_output_mode="3", last_input_dir=str(lib / "j"))}
        h.save(kit, presets)
        if not all(map(paths.tool, ("cjxl", "djxl", "exiftool"))):
            pytest.skip("needs the tools")
        h.convert(kit, tmp, "MASTERS", "JPEG")
        shutil.copytree(lib, tmp / "ready")
        yield types.SimpleNamespace(tmp=tmp, drive=d, top=tmp / "top", kit=kit, lib=lib, ready=tmp / "ready", presets=presets)


def ticks(look):
    """What is ticked on the page, as a press sends it: what was looked at."""
    return [{k: x[k] for k in ("name", "sum", "rows")} for x in look["of"]]


class Lab:
    """A window over that library, as new."""

    def __init__(self, place, data, monkeypatch):
        self.p, self.data, self.kit, self.lib, self.top = place, data, place.kit, place.lib, place.top
        self.before = {**sums(self.lib, *PHOTOS)}
        self.jxl = sums(self.lib, ".jxl")
        self.app = self.window()

    def window(self):
        self.data.mkdir(exist_ok=True)
        (self.data / "settings.json").write_text(json.dumps({"toolkit": str(self.kit)}), "utf-8")
        a = server.App(shell.NoShell())
        until(lambda: a.today.presets and not a.today.reading)
        assert not a.today.error, a.today.error
        return a

    @property
    def a(self):
        return self.app.aside

    def ask(self, app=None, **b):
        return (app or self.app).call("aside", {"do": "state", **b})

    def over(self, app=None):
        until(lambda: not (app or self.app).aside.busy and not (app or self.app).aside.looking, 300)

    def offers(self):
        s = self.ask()
        self.over()
        return {o["name"]: o for o in s["offers"]}

    def look(self, wait=True, **rows):
        """rows: {preset: the numbers of its folders}; none: all there are."""
        o = self.offers()
        rows = rows or {n: list(range(len(x["rows"]))) for n, x in o.items()}
        self.ask(do="look", of=[{"name": n, "sum": o[n]["sum"], "rows": r} for n, r in rows.items()])
        if wait:
            self.over()
            return self.a.public()["look"]

    def press(self, look, wait=True):
        assert all(f.upper().startswith(self.p.drive.name) for f in look["folders"])
        self.ask(do="set", look=look["id"], n=look["n"], of=ticks(look))
        if wait:
            self.over()
            return self.a.public()["end"]

    def back(self, ids=None):
        self.ask(do="back", folders=ids or [f["id"] for f in self.a.folders if f["state"] == "here"])
        self.over()
        return self.a.public()["end"]

    def whole(self, gone=()):
        """Every photo that was there is there, in one of the two places, by its
        content; no JXL is another or new. The names of those that are set aside."""
        top, out = self.top / paths.ASIDE, set()
        rel = os.path.relpath(self.lib, self.p.drive.top)
        held = {}
        for d in top.iterdir() if top.exists() else ():
            for n, s in (sums(d, *PHOTOS) if d.is_dir() else {}).items():
                assert n not in held, n
                held[n] = s
        home = sums(self.lib, *PHOTOS)
        for n, s in self.before.items():
            there, away = home.get(n) == s, held.get(os.path.join(rel, n)) == s
            assert there != away or n in gone, (n, there, away)
            if away:
                out.add(os.path.basename(n))
        assert sums(self.lib, ".jxl") == self.jxl
        return out


@pytest.fixture
def lab(place, tmp_path, monkeypatch):
    for d in (place.lib, place.top / paths.ASIDE):
        for f in d.rglob("*") if d.exists() else ():
            if f.is_file():
                os.chmod(f, 0o666)
        shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(place.ready, place.lib)
    h.save(place.kit, place.presets)
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("JXLPHOTO_LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setattr(others, "commands", lambda: [])
    h.only_there(monkeypatch, place.drive)
    x = Lab(place, tmp_path / "data", monkeypatch)
    yield x
    x.app.close()


# --- which folders ------------------------------------------------------------------------------------

@needs
def test_only_what_keeps_an_original_is_offered(lab):
    p, m = lab.p.presets, lab.kit / "m1.csv"
    h.save(lab.kit, {**p, "COPY": h.masters(m, 0.5), "TENTH": h.masters(m, 0.1), "WHOLE": h.masters(m, 0.0),
                     "DELETES": h.masters(m, last_advanced_options={"delete_source": True}), "MOVES": h.masters(m, last_advanced_options={"move_originals": True}),
                     "LOSSY": h.packs("", last_output_mode="3", last_input_dir=str(lab.lib / "j"), last_conversion_type="force_convert"), "OPEN": h.masters(m, last_overwrite_guard=False),
                     "SRGB": h.job("jxl", "jxl", m, "jxl_recompress", last_distance=0.05)})
    lab.app.today.read()
    o = lab.offers()
    assert set(o) == {"MASTERS", "JPEG", "TENTH", "WHOLE", "OPEN"}
    assert [r["src"] for r in o["MASTERS"]["rows"]] == [str(lab.lib / y / "Kyoto [x]") for y in ("2024", "2025")]
    x = lab.look(OPEN=[0])                           # the overwrite guard is off in it: the look is made with the guard on
    assert x["n"] == 3 and not x["refused"]


@needs
def test_a_preset_with_the_overwrite_guard_off_from_the_look_to_the_end(lab):
    """Such are the owner's own masters. Looked at, set aside, put back; and one that the guard would have
    kept, a JXL that is another photo's, stays."""
    h.save(lab.kit, {"OPEN": h.masters(lab.kit / "m1.csv", last_overwrite_guard=False)})
    lab.app.today.read()
    d = lab.lib / "2024" / "Kyoto [x]" / "_EXPORT"
    shutil.copy2(d / "16B_JXL" / "p20241.jxl", d / "16B_JXL" / "p20240.jxl")
    lab.jxl = sums(lab.lib, ".jxl")
    x = lab.look(OPEN=[0, 1])
    assert (x["n"], x["stay"], x["refused"]) == (5, 1, []) and [os.path.basename(p["src"]) for p in lab.a.look.stay] == ["p20240.tif"]
    e = lab.press(x)
    assert (e["n"], e["stay"], e["head"]) == (5, 0, "set") and len(lab.whole()) == 5 and "p20240.tif" not in lab.whole()
    assert lab.back()["n"] == 5 and not lab.whole()


@needs
def test_what_the_scripts_refuse_says_so_in_their_words(lab, monkeypatch):
    """An older jxl-photo refuses that preset; whatever the word is, the folder says it."""
    real, said = engine.Child, "\u2717 Entry REJECTED by jxl_tiff_encoder.py: --no-overwrite-guard cannot stand beside --set-aside-look. This entry never started"

    def child(cmd, **k):
        c = real(cmd, **k)
        if "--set-aside-look" in cmd:
            c.p.stdout = [*c.p.stdout, said + "\n"]
        return c
    monkeypatch.setattr(engine, "Child", child)
    real_read = aside.read_look
    monkeypatch.setattr(aside, "read_look", lambda f: {**real_read(f), "runs": [{**r, "refused": {"why": "failed", "words": ""}} for r in real_read(f)["runs"]]})
    x = lab.look(MASTERS=[0])
    assert x["n"] == 0 and [r["why"] for r in x["refused"]] == ["rejected"] and "--no-overwrite-guard" in x["refused"][0]["words"]


def test_the_scripts_own_word_for_a_refusal():
    s = "\u2717 Entry REJECTED by jxl_tiff_encoder.py: --x cannot stand beside --set-aside-look. This entry never started"
    assert aside._REJECTED.search(s)[1].startswith("--x cannot stand beside")


@needs
def test_a_cloud_folder_and_a_drive_that_is_away_are_never_asked_for(lab, monkeypatch):
    monkeypatch.setattr(work, "cloud_folders", lambda: [str(lab.lib / "2024")])
    started = []
    real = engine.aside_cmd
    monkeypatch.setattr(engine, "aside_cmd", lambda *a, **k: started.append((a, k)) or real(*a, **k))
    assert [r["why"] for r in lab.offers()["MASTERS"]["rows"]] == ["cloud", ""]
    x = lab.look(MASTERS=[0, 1])
    assert [(r["src"], r["why"]) for r in x["refused"]] == [(str(lab.lib / "2024" / "Kyoto [x]"), "cloud")] and x["n"] == 3
    assert json.loads(Path(started[0][1]["rows"]).read_text("utf-8"))["run"] == [2]
    started.clear()
    x = lab.look(MASTERS=[0])
    assert not started and x["n"] == 0 and [r["why"] for r in x["refused"]] == ["cloud"]
    monkeypatch.setattr(work, "cloud_folders", lambda: [])
    free = next(x for x in "ABQPONMLKJ" if not os.path.exists(x + ":\\"))
    h.write_list(lab.kit / "away.csv", h.rows_of([f"{free}:\\Fotos", lab.lib / "2025" / "Kyoto [x]"]))
    h.save(lab.kit, {"MASTERS": h.masters(lab.kit / "away.csv")})
    lab.app.today.read()
    assert [r["why"] for r in lab.offers()["MASTERS"]["rows"]] == ["away", ""]
    x = lab.look(MASTERS=[0, 1])
    assert [r["why"] for r in x["refused"]] == ["away"] and x["n"] == 3


@needs
def test_the_toolkit_asks_for_the_cloud_too(lab, monkeypatch):
    """The window's own look at it missed: then the scripts refuse the folder, and the page says so."""
    monkeypatch.setenv("OneDrive", str(lab.lib / "2024"))
    monkeypatch.setattr(work, "cloud_folders", lambda: [])
    x = lab.look(MASTERS=[0, 1])
    assert [(r["why"]) for r in x["refused"]] == ["cloud"] and x["n"] == 3 and all("2025" in p["src"] for p in lab.a.look.go)


@needs
def test_a_folder_that_is_off_is_offered_and_marked(lab):
    t = lab.app.today
    unit = list(t.units(t.by_name("MASTERS"))[1])
    t.switch([("MASTERS", [unit[0]], False)])
    assert [r["off"] for r in lab.offers()["MASTERS"]["rows"]] == [True, False]


@pytest.mark.parametrize("version,words,why", [("9.9", "", "aside.old"), ("3.0.0-beta1", '"--set-aside-look" "--set-aside" "--set-aside-back"', "aside.old"),
                                               ("3.0.0", '"--set-aside-look" "--set-aside" "--set-aside-back" "--set-aside-delete"', ""), (None, "", "tk.not_one")])
def test_which_jxl_photo_can(tmp_path, version, words, why):
    for n in toolkit.SCRIPTS:
        (tmp_path / n).write_text((f'TOOLKIT_VERSION = "{version}"\n' if version else "") + "# " + words + "\n", "utf-8")
    assert toolkit.sets_aside(str(tmp_path)) == why


# --- before anything starts --------------------------------------------------------------------------------

@needs
def test_nothing_begins_beside_another_run(lab, monkeypatch, tmp_path):
    x, a = lab.look(), lab.app
    of = [{"name": "MASTERS", "sum": lab.offers()["MASTERS"]["sum"], "rows": [0]}]

    def refused(key):
        for b in ({"do": "look", "of": of}, {"do": "set", "look": x["id"], "n": x["n"], "of": ticks(x)}):
            with pytest.raises(server.Problem) as e:
                lab.ask(**b)
            assert e.value.key == key and not lab.a.busy and lab.a.look.id == x["id"]
    a.run = types.SimpleNamespace(busy=True)
    refused("err.run_on")
    a.run = None
    a.today.busy = True
    refused("err.look_on")
    a.today.busy = False
    a.today.quick.on = True
    refused("err.look_on")
    a.today.quick.on = False
    lock = routine.Lock()                            # another window
    assert lock.take()
    refused("aside.other_on")
    lock.free()
    monkeypatch.setattr(others, "running", lambda *a, **k: {"pid": 1, "what": "MASTERS"})
    refused("aside.others")
    monkeypatch.setattr(others, "running", lambda *a, **k: {"pid": 0, "what": "TAG"})
    refused("aside.tag")
    monkeypatch.setattr(others, "running", lambda *a, **k: None)
    assert routine.Lock().take(), "it was let go again"
    assert not lab.whole()


@needs
def test_the_page_leaves_the_bar_of_a_conversion_alone(lab):
    """It may be opened while photos are converted: then it tells how things are, and no more."""
    said = []
    lab.app.shell.progress = lambda *a: said.append(a)
    lab.app.compare.paused = True
    lab.app.run = types.SimpleNamespace(busy=True)
    lab.offers()
    lab.app.run = None
    assert not said and lab.app.compare.paused
    lab.look(MASTERS=[0])
    assert "run" in [x[0] for x in said] and said[-1][0] == "" and not lab.app.compare.paused


@needs
def test_nothing_else_begins_beside_it(lab):
    lab.look(wait=False)
    a = lab.app
    assert a.working
    for name, b in (("look", {"names": ["MASTERS"]}), ("routine", {"steps": {}}), ("run", {}), ("quick", {}), ("aside", {"do": "look", "of": []}), ("aside", {"do": "set"}), ("aside", {"do": "back", "folders": [1]}), ("toolkit", {"do": "forget"})):
        with pytest.raises(server.Problem) as e:
            a.call(name, b)
        assert e.value.key == "aside.on", name
    a.today._look_around()                           # this window's own lock is nobody else's
    assert not a.today.other
    lab.ask(do="stop")
    lab.over()


# --- the number of a look ---------------------------------------------------------------------------------------

@needs
def test_a_look_is_pressed_once_with_the_count_that_was_shown(lab, monkeypatch):
    old = lab.look()
    x = lab.look()
    assert x["n"] == 9 and x["id"] != old["id"] and x["kinds"] == {"tiff": 6, "jpeg": 3}
    said = []
    real = engine.Child
    monkeypatch.setattr(engine, "Child", lambda cmd, **k: (said.append(cmd) if "--set-aside" in cmd else None, real(cmd, **k))[1])
    bad = [(old["id"], 9), (x["id"], 8), (x["id"], 0), (x["id"], None), (x["id"], "9"), (x["id"], True), (str(x["id"]), 9), (None, 9), (1, 9), (float(x["id"]), 9),
           (str(paths.aside_dir() / f"look-{x['id']}-0.json"), 9), ([x["id"]], 9)]
    for look, n in bad:
        with pytest.raises(server.Problem, match="aside.old_look"):
            lab.ask(do="set", look=look, n=n, of=ticks(x))
    assert not said and lab.a.look.id == x["id"] and not lab.a.busy


@needs
def test_a_number_is_worth_nothing_after_its_press(lab):
    x = lab.look(MASTERS=[0])
    assert lab.press(x)["n"] == 3
    with pytest.raises(server.Problem, match="aside.old_look"):
        lab.ask(do="set", look=x["id"], n=x["n"], of=ticks(x))
    assert len(lab.whole()) == 3


@needs
def test_a_list_somebody_wrote_into_is_not_pressed(lab):
    x = lab.look(MASTERS=[0])
    f = paths.aside_dir() / f"look-{x['id']}-0.json"
    f.write_text(f.read_text("utf-8") + " ", "utf-8")
    with pytest.raises(server.Problem, match="aside.old_look"):
        lab.ask(do="set", look=x["id"], n=x["n"], of=ticks(x))
    assert not lab.whole() and lab.a.look is None


@needs
def test_another_jxl_photo_was_chosen_after_the_look(lab, monkeypatch):
    x = lab.look(MASTERS=[0])
    lab.a.look.kit = str(lab.kit) + " 2"             # (the look is of another folder than the one in use)
    with pytest.raises(server.Problem, match="aside.old_look"):
        lab.ask(do="set", look=x["id"], n=x["n"], of=ticks(x))


@needs
def test_what_the_page_may_send_for_a_look(lab):
    o = lab.offers()["MASTERS"]
    for of in (None, [], [{"name": "MASTERS", "sum": o["sum"], "rows": []}], [{"name": "MASTERS", "sum": o["sum"], "rows": [2]}], [{"name": "MASTERS", "sum": o["sum"], "rows": [-1]}],
               [{"name": "MASTERS", "sum": o["sum"], "rows": [0, 0]}], [{"name": "MASTERS", "sum": o["sum"], "rows": [str(lab.lib)]}], [{"name": "MASTERS", "sum": o["sum"], "rows": [True]}],
               [{"name": "MASTERS", "sum": o["sum"], "rows": [0]}] * 2):
        with pytest.raises((ValueError, KeyError)):
            lab.ask(do="look", of=of)
    for x in ({"name": "MASTERS", "sum": "other", "rows": [0]}, {"name": str(lab.lib), "sum": o["sum"], "rows": [0]}, {"name": "--set-aside", "sum": o["sum"], "rows": [0]}):
        with pytest.raises(server.Problem, match="aside.changed"):
            lab.ask(do="look", of=[x])
    for b in ({"do": "back", "folders": []}, {"do": "back", "folders": [str(lab.lib)]}, {"do": "back", "folders": [99]}, {"do": "back", "folders": [1, 1]}, {"do": "names", "which": 5}, {"do": "names", "which": "go"}, {"do": "forget", "folder": 7}):
        with pytest.raises(server.Problem):
            lab.ask(**b)
    for b in ({"do": "delete"}, {"do": "back", "folders": str(lab.lib)}, {"do": "names", "which": str(lab.lib)}):
        with pytest.raises(ValueError):
            lab.ask(**b)
    assert not lab.a.busy and not lab.whole()


# --- a look belongs to exactly what it looked at (the check of 25 December: B1, B2, S2) -------------------------------------

def rows(lab, *years, sub="TIFF16", out="16B_JXL"):
    return h.rows_of([lab.lib / y / "Kyoto [x]" for y in years], sub, out)


@needs
@pytest.mark.parametrize("how", ["the list", "the list, read by Sync too", "the preset", "the distance", "gone"])
def test_what_it_stands_on_has_changed(lab, how):
    """Folder 1 is looked at; then folder 1 is another one."""
    x = lab.look(MASTERS=[0])
    p, m = dict(lab.p.presets), lab.kit / "m1.csv"
    keep = m.read_bytes()
    try:
        if how.startswith("the list"):
            h.write_list(m, rows(lab, "2025", "2024"))
        elif how == "the preset":
            h.write_list(lab.kit / "m9.csv", rows(lab, "2025"))
            h.save(lab.kit, {**p, "MASTERS": h.masters(lab.kit / "m9.csv")})
        elif how == "the distance":
            h.save(lab.kit, {**p, "MASTERS": h.masters(m, 0.1)})
        else:
            h.save(lab.kit, {k: v for k, v in p.items() if k != "MASTERS"})
        if how.endswith("too"):
            lab.app.today.read()
            lab.offers()
            s = lab.a.public()
            assert s["look"] is None and s["dropped"], "gone from the page, and it says so"
        with pytest.raises(server.Problem, match="aside.old_look"):
            lab.ask(do="set", look=x["id"], n=x["n"], of=ticks(x))
        assert lab.a.look is None and not lab.whole()
    finally:
        m.write_bytes(keep)


@needs
def test_another_tick_and_the_look_is_gone(lab):
    x = lab.look(MASTERS=[0])
    y = [dict(ticks(x)[0], rows=[1])]
    for of in (y, [], None, ticks(x) + [dict(ticks(x)[0], name="JPEG")], [dict(ticks(x)[0], sum="other")]):
        with pytest.raises(server.Problem, match="aside.old_look"):
            lab.ask(do="set", look=x["id"], n=x["n"], of=of)
    lab.ask(do="look_no")
    assert lab.a.public()["look"] is None
    with pytest.raises(server.Problem, match="aside.old_look"):
        lab.ask(do="set", look=x["id"], n=x["n"], of=ticks(x))
    assert not lab.whole()


@needs
def test_the_page_speaks_from_the_look(lab):
    x = lab.look(MASTERS=[1])
    assert [(o["name"], o["rows"], o["folders"]) for o in x["of"]] == [("MASTERS", [1], [str(lab.lib / "2025" / "Kyoto [x]")])]


@needs
def test_a_preset_of_one_folder_saved_with_another_one(lab, monkeypatch):
    """It has no list that the wizard could compare: only its answer says which folder it looked at."""
    one = lambda f: h.masters("", last_output_mode="7", last_input_dir=str(f), last_mode_config={"export_subfolder": "TIFF16", "export_jxl_folder": "16B_JXL"})
    a, b = (lab.lib / y / "Kyoto [x]" for y in ("2024", "2025"))
    h.save(lab.kit, {"MASTERS": one(a)})
    lab.app.today.read()
    o = lab.offers()["MASTERS"]
    assert [r["src"] for r in o["rows"]] == [str(a)]
    h.save(lab.kit, {"MASTERS": one(b)})
    with pytest.raises(server.Problem, match="aside.changed"):       # the lists are read again before each look
        lab.ask(do="look", of=[{"name": "MASTERS", "sum": o["sum"], "rows": [0]}])
    assert [r["src"] for r in lab.a.public()["offers"][0]["rows"]] == [str(b)]
    # Saved in the instant between that and the wizard's own reading.
    h.save(lab.kit, {"MASTERS": one(a)})
    o, real = lab.offers(), engine.aside_cmd
    lab.app.today.read()
    o = lab.offers()
    monkeypatch.setattr(engine, "aside_cmd", lambda *x, **k: (h.save(lab.kit, {"MASTERS": one(b)}), real(*x, **k))[1])
    lab.ask(do="look", of=[{"name": "MASTERS", "sum": o["MASTERS"]["sum"], "rows": [0]}])
    lab.over()
    assert lab.a.look is None and lab.a.public()["end"]["why"] == "changed" and not lab.whole()


@needs
def test_another_recipe_for_the_same_folders_is_looked_at_as_it_is(lab):
    """A program is newer, or a drive was plugged in: the folders ticked are the same, so nobody is asked to tick them again."""
    o = lab.offers()["MASTERS"]
    f = lab.kit / "jxl_photo_common.py"
    whole = f.read_bytes()
    try:
        f.write_bytes(whole + b"\n# newer\n")
        lab.ask(do="look", of=[{"name": "MASTERS", "sum": o["sum"], "rows": [0]}])
        lab.over()
        x = lab.a.public()["look"]
        assert x["n"] == 3 and x["of"][0]["sum"] != o["sum"] and x["of"][0]["sum"] == lab.a.public()["offers"][0]["sum"]
        f.write_bytes(whole + b"\n# newer still\n")         # but a press is for what was looked at, to the letter
        with pytest.raises(server.Problem, match="aside.old_look"):
            lab.ask(do="set", look=x["id"], n=x["n"], of=ticks(x))
        with pytest.raises(server.Problem, match="aside.changed"):
            lab.ask(do="look", of=[{"name": "MASTERS", "sum": "never shown", "rows": [0]}])
    finally:
        f.write_bytes(whole)


def test_which_answer_fits():
    rows_ = [{"src": "X:\\a"}, {"src": "X:\\b"}]
    run = lambda row, at, *photos: {"runs": [{"row": row, "input": at, "photos": [{"source": p} for p in photos]}]}
    assert aside.fits(run(1, "x:\\A", "X:\\a\\p.tif"), rows_, [1]) and aside.fits(run(None, "X:\\b\\p.tif", "X:\\b\\p.tif"), [{"src": "X:\\b\\p.tif"}], [1])
    for bad in (run(2, "X:\\b"), run(1, "X:\\b"), run(2, "X:\\a"), run(1, "X:\\a", "X:\\ab\\p.tif"), run(1, "X:\\a", "X:\\b\\p.tif"), run(1, "X:\\a\\deeper")):
        assert not aside.fits(bad, rows_, [1]), bad


@needs
def test_the_lists_are_read_when_the_page_opens(lab):
    lab.offers()
    m = lab.kit / "m1.csv"
    keep = m.read_bytes()
    try:
        h.write_list(m, rows(lab, "2025"))
        lab.app.today.around["disks"] = {k: "" for k in lab.app.today.around["disks"]}      # it was away when they were read
        assert [r["why"] for r in lab.offers()["MASTERS"]["rows"]] == ["", ""], "a drive that is there is not away"
        lab.ask(do="open")
        until(lambda: len(lab.offers()["MASTERS"]["rows"]) == 1)
        assert lab.look(MASTERS=[0])["n"] == 3
    finally:
        m.write_bytes(keep)


@needs
def test_a_preset_that_cannot_be_used_is_named_with_its_reason(lab):
    p, m = lab.p.presets, lab.kit / "m1.csv"
    (lab.kit / "empty.csv").write_text("Source,Destination,Mode,Direction\n", "utf-8")
    h.save(lab.kit, {**p, "NO_LIST": h.masters(lab.kit / "none.csv"), "EMPTY": h.masters(lab.kit / "empty.csv"), "DELETES": h.masters(m, last_advanced_options={"delete_source": True}), "-DASH": h.masters(m),
                     "COPY": h.masters(m, 0.5), "SRGB": h.job("jxl", "jxl", m, "jxl_recompress", last_distance=0.05)})
    lab.app.today.read()
    assert set(lab.offers()) == {"MASTERS", "JPEG"}
    assert {x["name"]: x["why"] for x in lab.a.public()["others"]} == {"NO_LIST": "today.why.list_gone", "EMPTY": "today.why.empty", "DELETES": "today.why.deletes", "-DASH": "today.why.name"}


# --- where a photo is (B3, B4, S1, S5) ------------------------------------------------------------------------------------------

@pytest.fixture
def seconds(lab):
    """Dated folders of a second, not of a minute: two presses never share one unless they are to."""
    c = lab.kit / "jxl_photo_common.py"
    whole = c.read_text("utf-8")
    now = 'datetime.now().strftime("%Y-%m-%d %H-%M"))\n\n\ndef _aside_finish'
    assert whole.count(now) == 1
    c.write_text(whole.replace(now, now.replace("%H-%M", "%H-%M-%S")), "utf-8")
    lab.app.today.read()
    yield lab
    c.write_text(whole, "utf-8")


@needs
def test_found_in_another_dated_folder_it_is_said_so(seconds):
    """Two windows have looked; the first one presses, then the second one its own look."""
    lab, two = seconds, seconds.window()
    try:
        x = lab.look(MASTERS=[0])
        time.sleep(1.1)
        two.call("aside", {"do": "state"})
        lab.over(two)
        o = next(o for o in two.aside.offered if o["name"] == "MASTERS")
        two.call("aside", {"do": "look", "of": [{"name": "MASTERS", "sum": o["sum"], "rows": [0, 1]}]})
        lab.over(two)
        y = two.aside.public()["look"]
        assert (x["n"], y["n"]) == (3, 6) and x["folders"] != y["folders"]
        assert lab.press(x)["n"] == 3
        two.call("aside", {"do": "set", "look": y["id"], "n": 6, "of": ticks(y)})
        lab.over(two)
        e = two.aside.public()["end"]
        assert (e["n"], e["elsewhere"], e["missing"], e["stay"], e["places"]) == (3, 3, 0, 0, x["folders"]) and len(lab.whole()) == 6
        assert not memory.public()["wait"] and memory.public()["runs"][0]["elsewhere"] == 3
    finally:
        two.close()


@needs
def test_two_presets_over_one_folder_and_the_first_lets_none_go(seconds):
    """The second one's press puts them into its own folder: they went, and no number is greater than all of them."""
    lab = seconds
    h.write_list(lab.kit / "b.csv", rows(lab, "2024", out="JXL_B"))
    h.save(lab.kit, {**lab.p.presets, "B": h.masters(lab.kit / "b.csv", 0.1)})
    h.convert(lab.kit, lab.data, "B")
    lab.jxl = sums(lab.lib, ".jxl")
    lab.app.today.read()
    real, seen, tell = engine.aside_cmd, [], lab.a.tell
    engine.aside_cmd = lambda *a, **k: (time.sleep(1.1), real(*a, **k))[1]
    try:
        x = lab.look(MASTERS=[0], B=[0])
        assert x["n"] == 3 and len({r["folder"] for l in lab.a.look.lists for r in l["list"]["runs"]}) == 2
        first = {"MASTERS": "16B_JXL", "B": "JXL_B"}[x["of"][0]["name"]]
        k3._flip(next(lab.lib.rglob(first + "/p20241.jxl")), 400)
        lab.jxl = sums(lab.lib, ".jxl")
        lab.a.tell = lambda always=True: (lab.a.job and seen.append((lab.a.job.went, lab.a.job.kept)), tell(always))[1]
        e = lab.press(x)
    finally:
        engine.aside_cmd = real
        lab.a.tell = tell
    assert (e["n"], e["stay"], e["elsewhere"], e["missing"]) == (3, 0, 0, 0) and len(lab.whole()) == 3
    assert max(a + b for a, b in seen) == 3 and max(b for _, b in seen) == 0
    assert sorted(f["n"] for f in lab.a.folders if f["state"] == "here") == [1, 2] and lab.back()["n"] == 3


@needs
def test_an_older_photo_of_that_name_in_the_folder_is_no_proof(lab):
    """The clock set back, or the hour that comes twice in autumn: the dated folder is there, with that name in it."""
    c = lab.kit / "jxl_photo_common.py"
    whole = c.read_text("utf-8")
    c.write_text(whole.replace('datetime.now().strftime("%Y-%m-%d %H-%M"))\n\n\ndef _aside_finish', '"2026-10-25 02-30")\n\n\ndef _aside_finish'), "utf-8")
    lab.app.today.read()
    try:
        assert lab.press(lab.look(MASTERS=[0]))["n"] == 3
        f = h._tif(lab.lib / "2024" / "Kyoto [x]" / "_EXPORT" / "TIFF16" / "p20240.tif", 50, days=0)
        (f.parent.parent / "16B_JXL" / "p20240.jxl").unlink()       # (else the new one is refused: that JXL is the older photo's)
        h.convert(lab.kit, lab.data, "MASTERS")
        x = lab.look(MASTERS=[0])
        assert x["n"] == 1 and x["folders"] == lab.a.look.go[0]["folder"].split("|")
        e = lab.press(x)
        assert (e["n"], e["stay"], e["why_stay"]) == (0, 1, [["place_taken", 1]]) and f.exists()
        r = memory.public()["runs"][0]
        assert (r["n"], r["stay"]) == (0, 1)
    finally:
        c.write_text(whole, "utf-8")


@needs
def test_a_folder_that_never_was_is_not_spoken_of(lab):
    lab.press(lab.look(), wait=False)
    lab.ask(do="stop")
    lab.over()
    if not (lab.top / paths.ASIDE).exists():
        assert not lab.a.public()["folders"]
    x = lab.look(MASTERS=[0])
    h._tif(lab.lib / "2024" / "Kyoto [x]" / "_EXPORT" / "TIFF16" / "p20240.tiff", 77)       # after the look: now two photos for one JXL
    e = lab.press(x)
    assert (e["n"], e["stay"], e["why_not"]) == (0, len(ticks(x)) and x["n"], "two") and all(f["state"] == "here" for f in lab.a.public()["folders"])


@needs
def test_an_empty_folder_that_was_tidied_away_is_no_loss(lab):
    lab.press(lab.look(MASTERS=[0]))
    lab.back()
    shutil.rmtree(lab.top / paths.ASIDE)
    lab.ask()
    lab.over()
    assert not lab.a.public()["folders"] and not lab.whole()
    lab.press(lab.look(MASTERS=[0]))
    lab.app.today.read()
    f = next(f for f in lab.a.folders if f["state"] == "here")
    os.rename(f["path"], f["path"] + " x")           # one with photos in it is another thing
    lab.a._look_around()                             # renamed: it is the same folder
    g, = (x for x in lab.a.folders if x["id"] == f["id"])
    assert (g["state"], g["path"], g["n"]) == ("here", f["path"] + " x", 3) and [x["state"] for x in lab.a.public()["folders"]] == ["here"]
    os.rename(g["path"], lab.top / "elsewhere")
    lab.a._look_around()
    assert [x["state"] for x in lab.a.folders if x["id"] == f["id"]] == ["gone"]
    os.rename(lab.top / "elsewhere", f["path"])


# --- whole rounds -----------------------------------------------------------------------------------------------

@needs
def test_there_and_back(lab):
    x = lab.look()
    assert (x["n"], x["stay"], x["refused"]) == (9, 0, []) and {w["proof"]: w["n"] for w in x["ways"]} == {"same_picture": 6, "same_file": 3}
    assert not lab.whole() and not (lab.top / paths.ASIDE).exists(), "a look moves nothing, and makes no folder"
    if time.localtime().tm_sec > 5:                  # (each script names its folder by the minute: one press may make two)
        time.sleep(61 - time.localtime().tm_sec)
    e = lab.press(x)
    assert (e["n"], e["stay"], e["missing"], e["unknown"], e["why_not"], e["stopped"]) == (9, 0, 0, 0, "", False) and e["size"] == x["size"]
    assert len(lab.whole()) == 9 and lab.a.look is None
    f, = lab.a.folders
    assert (f["state"], f["n"], f["size"], f["kinds"], f["cut"]) == ("here", 9, x["size"], {"tiff": 6, "jpeg": 3}, None) and f["path"] == x["folders"][0]
    assert (paths.aside_dir() / f"receipt-{f['id']}.jsonl").read_bytes() == (Path(f["path"]) / paths.ASIDE_JOURNAL).read_bytes()
    y = lab.look()                                   # nothing of them is there any more
    assert (y["n"], y["stay"]) == (0, 0)
    e = lab.back()
    assert (e["n"], e["stay"], e["missing"], e["unknown"]) == (9, 0, 0, 0) and not lab.whole()
    assert [f["state"] for f in lab.a.folders] == ["empty"] and not lab.a.public()["folders"]
    runs = memory.public()["runs"]
    assert [(r["kind"], r["do"], r["n"]) for r in runs] == [("aside", "back", 9), ("aside", "set", 9)] and not memory.public()["wait"]


@needs
def test_what_changed_between_look_and_press_is_counted_as_it_went(lab):
    """The count of the look is a promise of the most, never the result."""
    x, d = lab.look(MASTERS=[0]), lab.lib / "2024" / "Kyoto [x]" / "_EXPORT"
    h._tif(d / "TIFF16" / "p20240.tif", 99, days=0)
    (d / "16B_JXL" / "p20241.jxl").unlink()
    lab.before, lab.jxl = sums(lab.lib, *PHOTOS), sums(lab.lib, ".jxl")
    h._tif(d / "TIFF16" / "new.tif", 98)
    e = lab.press(x)
    assert x["n"] == 3 and e["n"] == 1 and e["stay"] == 2 and e["of"] == 3
    assert lab.whole() == {"p20242.tif"}
    assert {p["name"]: p["why"] for p in lab.ask(do="names", which="end")["photos"]} == {"p20240.tif": "changed_since", "p20241.tif": "not_converted"}
    r = memory.public()["runs"][0]
    assert (r["n"], r["stay"]) == (1, 2) and {i["key"] for i in memory.items(r["id"])} == {"aside.why.changed_since", "aside.why.not_converted"}


@needs
def test_open_in_another_program_and_the_way_to_the_photos(lab):
    x = lab.look(MASTERS=[1])
    with open(lab.lib / "2025" / "Kyoto [x]" / "_EXPORT" / "TIFF16" / "p20251.tif", "rb"):
        e = lab.press(x)
    assert (e["n"], e["why_stay"]) == (2, [["open_elsewhere", 1]]) and len(lab.whole()) == 2
    lab.ask(do="photos", which="end")
    until(lambda: lab.app.col.scanned)
    assert [i.name for i in lab.app.col.items] == ["p20251.tif"]
    with pytest.raises(server.Problem):
        lab.ask(do="photos", which="stay")


@needs
def test_only_what_may_go_is_on_the_list_of_a_press(lab):
    """The rest the scripts would name one by one as "not offered", and end with 1."""
    h._tif(lab.lib / "2024" / "Kyoto [x]" / "_EXPORT" / "TIFF16" / "later.tif", 60)
    lab.before = sums(lab.lib, *PHOTOS)
    x = lab.look(MASTERS=[0, 1])
    assert (x["n"], x["stay"], x["why"]) == (6, 1, [["not_converted", 1]])
    e = lab.press(x)
    d = json.loads((paths.aside_dir() / f"press-{x['id']}-0.json").read_text("utf-8"))
    assert sorted(len(r["photos"]) for r in d["runs"]) == [3, 3] and not any(p["why"] for r in d["runs"] for p in r["photos"])
    assert (e["n"], e["stay"]) == (6, 0) and "later.tif" not in lab.whole()


@needs
def test_a_photo_in_two_presets_is_one(lab):
    h.save(lab.kit, {**lab.p.presets, "AGAIN": h.masters(lab.kit / "m1.csv", 0.1)})
    lab.app.today.read()
    x = lab.look(MASTERS=[0], AGAIN=[0])
    assert x["n"] == 3
    e = lab.press(x)
    assert (e["n"], e["stay"], e["already"], e["of"]) == (3, 0, 0, 3) and len(lab.whole()) == 3


@needs
def test_two_photos_for_one_name_and_a_folder_that_is_gone(lab):
    h._tif(lab.lib / "2024" / "Kyoto [x]" / "_EXPORT" / "TIFF16" / "p20240.tiff", 50)
    shutil.rmtree(lab.lib / "2025")
    x = lab.look(MASTERS=[0, 1])
    assert x["n"] == 0 and {os.path.basename(os.path.dirname(r["src"])): (r["why"], r["n"] > 1) for r in x["refused"]} == {"2024": ("two_for_one", True), "2025": ("away", False)}
    assert next(r["names"] for r in x["refused"] if r["n"]) == ["p20240.tif", "p20240.tiff"], "the two, and not the whole folder"
    with pytest.raises(server.Problem):
        lab.ask(do="set", look=x["id"], n=0)


@needs
def test_a_folder_nobody_answered_for_is_not_an_empty_one(lab, monkeypatch):
    real = aside.read_look

    def less(f):
        d = real(f)
        d["runs"] = d["runs"][:1]
        return d
    monkeypatch.setattr(aside, "read_look", less)
    x = lab.look(MASTERS=[0, 1])
    assert [(r["why"], "2025" in r["src"]) for r in x["refused"]] == [("failed", True)]


@needs
def test_a_look_without_an_answer(lab, monkeypatch):
    monkeypatch.setattr(aside, "read_look", lambda f: (_ for _ in ()).throw(aside.Bad("x")))
    assert lab.look(MASTERS=[0]) is None and lab.a.public()["end"]["why"] == "look" and lab.a.public()["end"]["log"]


# --- the scripts' own table, through the window ------------------------------------------------------------------------

@pytest.fixture(scope="module")
def table(tmp_path_factory):
    """Every row of the plan's state table: one library, one look, one press."""
    if not all(map(paths.tool, ("cjxl", "djxl", "exiftool"))):
        pytest.skip("needs the tools")
    mp, tmp = pytest.MonkeyPatch(), tmp_path_factory.mktemp("table")
    with h.drive(tmp / "top") as d:
        home, lib = tmp / "home", d.top / "lib"
        home.mkdir()
        t, j = k3._build_tiffs(lib)
        for name, seed in (("lossless", 61), ("forged_lossless", k3.ROW_SEED["forged_lossless"]), ("above", 62), ("no_record_lossless", 63)):
            k3._tif(t / f"{name}.tif", seed)
        for dist, names in (("0", ("lossless", "forged_lossless", "no_record_lossless")), ("0.5", ("above",))):
            hidden = t.parent / "hidden"
            t.rename(hidden)
            for n in names:
                t.mkdir(exist_ok=True)
                shutil.move(str(hidden / f"{n}.tif"), t / f"{n}.tif")
            k3._run(home, k3.ENC, lib, *k3.MODE, "--distance", dist, "--scan-distance", "same", "--sync")
            for f in list(t.iterdir()):
                shutil.move(str(f), hidden / f.name)
            t.rmdir()
            hidden.rename(t)
        k3._run(home, k3.ENC, lib, *k3.SYNC)
        k3._forge(t, j, lambda x: k3._run(home, k3.ENC, lib, *k3.MODE, "--distance", x, "--scan-distance", "same", "--sync"))
        k3._change_before(t, j)
        kit = h.make_kit(tmp / "kit")
        h.write_list(kit / "m.csv", h.rows_of([lib]))
        h.save(kit, {"MASTERS": h.masters(kit / "m.csv")})
        mp.setenv("JXLGUI_DATA", str(tmp / "data"))
        mp.setenv("JXLPHOTO_LOG_DIR", str(tmp / "logs"))
        mp.setattr(others, "commands", lambda: [])
        h.only_there(mp, d)
        lab = Lab(types.SimpleNamespace(kit=kit, lib=lib, top=tmp / "top", drive=d), tmp / "data", mp)
        try:
            look = lab.look()
            offered = {os.path.basename(p["src"])[:-4]: p["why"] for p in lab.a.look.photos.values()}
            k3._change_after(t, j)
            lab.before, lab.jxl = sums(lib, *PHOTOS), sums(lib, ".jxl")
            held = [open(t / "tiff_open.tif", "rb"), open(j / "jxl_open.jxl", "r+b")]
            try:
                end = lab.press(look)
            finally:
                for f in held:
                    f.close()
            r = types.SimpleNamespace(look=look, offered=offered, end=end, went=lab.whole(), stayed={os.path.basename(p["src"])[:-4]: p["why"] for p in lab.a.stayed})
        finally:
            for f in lib.rglob("*.tif"):
                os.chmod(f, 0o666)
            lab.app.close()
            mp.undo()
    return r                                         # (and the drive is gone: nothing of it stands beside the other tests)


@pytest.mark.parametrize("name", k3.ROWS)
def test_every_row(table, name):
    look, press = k3.ROWS[name]
    assert table.offered.get(name) == look
    assert (f"{name}.tif" in table.went) == (press == "")
    if look == "" and press:                         # it was offered, and stayed: with its reason
        assert table.stayed[name] == press
    else:
        assert name not in table.stayed


def test_the_numbers_of_the_table(table):
    assert table.look["n"] == sum(a == "" for a, _ in k3.ROWS.values()) and table.look["stay"] == sum(bool(a) for a, _ in k3.ROWS.values())
    assert table.end["n"] == len(table.went) == sum(b == "" for _, b in k3.ROWS.values()) and table.end["n"] + table.end["stay"] == table.look["n"] > table.end["n"]
    assert dict(map(tuple, table.end["why_stay"])) == {w: list(table.stayed.values()).count(w) for w in table.stayed.values()}


def test_every_reason_has_its_words():
    """Whatever the scripts may answer, the page says it in words of its own."""
    sys.path.insert(0, str(ROOT))
    import jxl_photo_common as c
    words = parts.words()
    assert (aside.KIND, aside.FORMAT, aside.ORIGINALS) == (c.ASIDE_LIST_KIND, c.ASIDE_FORMAT, c.ASIDE_ORIGINALS)
    missing = {k for k in {*c.ASIDE_WHY, "place", "inside_run", "failed", "away", "not_reached", "not_back", "nowhere"} if f"aside.why.{k}" not in words}
    assert not missing
    named = set(re.findall(r"""["'](aside\.[a-z0-9_.]+)["']""", "".join(f.read_text("utf-8") for f in [ROOT / "gui" / "aside.py", ROOT / "gui" / "toolkit.py", *(ROOT / "gui" / "web").glob("*.js")])))
    assert named and not {n for n in named if not n.endswith((".", "_", ".py", ".js", ".json")) and n not in words}


# --- stopped, killed, full, pulled out --------------------------------------------------------------------------------------

@needs
def test_stop_finishes_what_is_in_hand(lab, monkeypatch):
    x = lab.look()
    lab.press(x, wait=False)
    until(lambda: lab.a.job is None or lab.a.job.child, 60)
    lab.ask(do="stop")
    lab.over()
    e = lab.a.public()["end"]
    went = lab.whole()
    assert e["stopped"] and e["n"] == len(went) < 9 and e["n"] + e["stay"] == 9 and not e["missing"] and not e["unknown"]
    assert {w for w, _ in e["why_stay"]} <= {"stopped", "not_reached"}
    r = memory.public()["runs"][0]
    assert r["stopped"] and r["n"] == e["n"]
    if went:                                         # and the rest of it another time
        assert lab.press(lab.look())["n"] == 9 - len(went) and len(lab.whole()) == 9


def slow(monkeypatch, lab, lines):
    """Waits until the journal has so many lines, then does it."""
    def now():
        f = next(iter((lab.top / paths.ASIDE).glob("*/" + paths.ASIDE_JOURNAL)), None)
        try:
            return f.read_bytes().count(b'"' + lines[0].encode() + b'"') >= lines[1] if f else False
        except OSError:
            return False
    until(lambda: now() or not lab.a.busy, 120)


@needs
@pytest.mark.parametrize("line,n", [("start", 1), ("going", 1), ("done", 1), ("going", 3)])
def test_stop_now_loses_nothing(lab, monkeypatch, line, n):
    lab.press(lab.look(), wait=False)
    slow(monkeypatch, lab, (line, n))
    lab.ask(do="stop_now")
    lab.over()
    e, went = lab.a.public()["end"], lab.whole()
    assert e["n"] == len(went) and e["n"] + e["stay"] == 9 and not e["missing"]
    assert lab.press(lab.look())["n"] == 9 - len(went) and len(lab.whole()) == 9 if len(went) < 9 else True


@needs
def test_a_full_disk_and_another_run(lab, monkeypatch):
    """The scripts end with 2: what is said is their reason, and the numbers of the disk."""
    x = lab.look(MASTERS=[0])
    real = engine.Child
    says = ["11:00:00 | ERROR | Setting originals aside could not start or go on: [Errno 28] No space left on device. Nothing was moved."]
    monkeypatch.setattr(engine, "Child", lambda cmd, **k: real([sys.executable, "-c", f"import sys; print({says[0]!r}); sys.exit(2)"], **k) if "--set-aside" in cmd else real(cmd, **k))
    e = lab.press(x)
    assert (e["why_not"], e["n"], e["stay"], e["why_stay"]) == ("full", 0, 3, [["not_reached", 3]]) and "No space left" in e["said"]
    says[0] = "11:00:00 | ERROR | Setting originals aside could not start or go on: another run is setting originals aside, putting them back or deleting them, in X. Nothing was moved."
    assert lab.press(lab.look(MASTERS=[0]))["why_not"] == "busy"
    says[0] = "11:00:00 | ERROR | whatever"
    assert lab.press(lab.look(MASTERS=[0]))["why_not"] == "error"
    assert not lab.whole() and memory.public()["runs"][0]["why_not"] == "error"


@needs
def test_the_drive_is_pulled_out_in_the_middle(lab, monkeypatch):
    """Nobody can say where a photo is: that is what is said, and never "gone"."""
    x = lab.look(MASTERS=[0])
    monkeypatch.setattr(lab.a, "_there", lambda *a: False)
    e = lab.press(x)
    assert (e["n"], e["stay"], e["missing"], e["unknown"]) == (0, 0, 0, 3) and [f["state"] for f in lab.a.folders] == ["away"]
    monkeypatch.undo()
    lab.a._look_around()
    assert [f["state"] for f in lab.a.folders] == ["here"] and len(lab.whole()) == 3
    # The same folder once more, empty since: a press whose drive goes leaves it as "away", not as an empty one.
    lab.back()
    x = lab.look(MASTERS=[0])
    f = next(iter(json.loads(aside.notes_file().read_text("utf-8"))["folders"].values()))
    assert f["n"] == 0
    lab.a.look.lists[0]["list"]["runs"][0]["folder"] = f["path"]
    for p in lab.a.look.go:
        p["folder"] = f["path"]
    monkeypatch.setattr(lab.a, "_there", lambda *a: False)
    assert lab.press(dict(x, folders=[f["path"]]))["unknown"] == 3 and [f["state"] for f in lab.a.folders] == ["away"]


@needs
def test_one_that_lies_in_neither_place_is_named(lab, monkeypatch):
    x = lab.look(MASTERS=[0])
    real = aside.outcome

    def taken(do, photos, *a, **k):
        os.unlink(os.path.join(photos[0]["folder"], photos[0]["rel"]))
        return real(do, photos, *a, **k)
    monkeypatch.setattr(aside, "outcome", taken)
    e = lab.press(x)
    assert (e["n"], e["missing"]) == (2, 1)
    w, = memory.public()["wait"]
    assert w["key"] == "aside.why.nowhere" and w["do"] == "look"


CUT = r'''
import json, os, sys, time
sys.path[:0] = [%(tests)r, %(root)r]
from gui import server, shell, others, aside
others.commands = lambda: []
a = server.App(shell.NoShell())
while a.today.reading or not a.today.presets: time.sleep(.02)
s = a.call("aside", {"do": "state"})
while a.aside.looking: time.sleep(.02)
if %(do)r == "set":
    a.call("aside", {"do": "look", "of": [{"name": o["name"], "sum": o["sum"], "rows": list(range(len(o["rows"])))} for o in s["offers"]]})
    while a.aside.busy: time.sleep(.02)
    x = a.aside.look.public()
    assert all(f.upper().startswith(%(drive)r) for f in x["folders"])
    a.call("aside", {"do": "set", "look": x["id"], "n": x["n"], "of": [{k: y[k] for k in ("name", "sum", "rows")} for y in x["of"]]})
else:
    a.call("aside", {"do": "back", "folders": [f["id"] for f in a.aside.folders if f["state"] == "here"]})
print("begun", flush=True)
while a.aside.busy: time.sleep(.005)
print("over", flush=True)
time.sleep(60)
'''


def killed(lab, do, line, n):
    """A window of its own does it, and is ended from outside in the middle."""
    p = subprocess.Popen([sys.executable, "-c", CUT % {"tests": str(ROOT / "tests"), "root": str(ROOT), "do": do, "drive": lab.p.drive.name}], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        assert p.stdout.readline().strip() == "begun", p.stdout.read()
        end = time.time() + 120
        while time.time() < end:
            f = next(iter((lab.top / paths.ASIDE).glob("*/" + paths.ASIDE_JOURNAL)), None)
            try:
                if f and f.read_bytes().count(b'{"at": "' + line.encode() + b'"') >= n:
                    break
            except OSError:
                pass
    finally:
        p.kill()                                     # its job object ends the script with it
        p.wait()
    time.sleep(0.3)


@needs
@pytest.mark.parametrize("line,n", [("start", 1), ("going", 1), ("done", 1), ("going", 2), ("done", 4), ("end", 1), ("going", 7)])
def test_a_window_killed_in_a_press_is_told_by_the_next(lab, line, n):
    lab.app.close()
    killed(lab, "set", line, n)
    went = lab.whole()                               # by content, before anybody mended anything
    lab.app = lab.window()
    if memory.public()["runs"]:                      # it had come to its end before it was killed, and has written that down
        assert memory.public()["runs"][0]["n"] == 9 == len(went) and not lab.a.public()["open"]
        return
    assert lab.a.public()["open"], "the page asks by itself"
    lab.ask()
    lab.over()
    cut = next(f["cut"] for f in lab.a.public()["folders"] if f["cut"])
    assert (cut["do"], cut["of"], cut["n"], cut["missing"], cut["unknown"]) == ("set", 9, len(went), 0, 0) and cut["stay"] == 9 - len(went)
    assert [r["cut"] for r in memory.public()["runs"]] == [True] and not lab.a.public()["open"]
    f = next(f for f in lab.a.folders if f["cut"])
    lab.ask(do="seen", folder=f["id"])
    assert not any(f["cut"] for f in lab.a.folders)
    if len(went) < 9:
        assert lab.press(lab.look())["n"] == 9 - len(went)
    assert len(lab.whole()) == 9 and lab.back()["n"] == 9 and not lab.whole()


@needs
@pytest.mark.parametrize("n", [1, 4, 8])
def test_a_window_killed_on_the_way_back(lab, n):
    assert lab.press(lab.look())["n"] == 9
    lab.app.close()
    killed(lab, "back", "back", n)
    there = lab.whole()
    lab.app = lab.window()
    lab.ask()
    lab.over()
    cut = next((f["cut"] for f in lab.a.public()["folders"] if f["cut"]), None)
    if cut is None:                                  # it had come to its end before it was killed, and has written that down
        r = memory.public()["runs"][0]
        assert (r["do"], r["n"], r["cut"], there) == ("back", 9, None, set())
        return
    assert (cut["do"], cut["of"], cut["n"], cut["stay"], cut["missing"]) == ("back", 9, 9 - len(there), len(there), 0)
    if there:
        assert lab.back()["n"] == len(there)
    assert not lab.whole()


@needs
def test_a_window_killed_in_a_look_leaves_nothing(lab):
    lab.look(wait=False)
    until(lambda: lab.a.job is None or lab.a.job.child)
    lab.a.job.child.kill()
    lab.over()
    assert lab.a.look is None and lab.a.public()["end"]["why"] == "look" and not lab.whole() and not lab.a.folders


@needs
def test_closing_the_window_finishes_the_photo_in_hand(lab):
    lab.press(lab.look(), wait=False)
    lab.app.clients.append(types.SimpleNamespace(put=lambda ev: None))
    assert lab.app.may_close() is False              # the page asks
    lab.app.clients.clear()
    lab.app.close()
    assert not lab.a.busy and routine.Lock().take()
    e = lab.a.end
    assert e["n"] == len(lab.whole()) and e["n"] + e["stay"] == 9


@needs
def test_without_notes_nothing_leaves(lab, monkeypatch):
    x = lab.look()
    monkeypatch.setattr(paths, "update_json", lambda *a: {})
    with pytest.raises(server.Problem, match="today.no_notes"):
        lab.ask(do="set", look=x["id"], n=x["n"], of=ticks(x))
    assert not lab.a.busy and not lab.whole() and not (lab.top / paths.ASIDE).exists() and routine.Lock().take()


# --- the folders that are known ---------------------------------------------------------------------------------------------------

@needs
def test_away_gone_and_another_disk_are_three_things(lab):
    lab.press(lab.look(MASTERS=[0]))
    f, = lab.a.folders
    saved = json.loads(aside.notes_file().read_text("utf-8"))

    def now(**x):
        d = json.loads(json.dumps(saved))
        d["folders"][str(f["id"])].update(x)
        aside.notes_file().write_text(json.dumps(d), "utf-8")
        lab.a._look_around()
        return next(y["state"] for y in lab.a.folders if y["id"] == f["id"])
    free = next(x for x in "ABQPONMLKJ" if not os.path.exists(x + ":\\"))
    lab.a.offered = None                             # (else the folder is found again where it is)
    assert now(path=free + f["path"][1:]) == "away"
    assert now(volume=1) == "away"                   # the letter is another disk's now
    assert now() == "here"
    with pytest.raises(server.Problem, match="aside.no_folder"):
        lab.ask(do="forget", folder=f["id"])         # only one that is gone leaves the list
    os.rename(f["path"], f["path"] + " moved")
    assert now() == "gone"
    with pytest.raises(server.Problem, match="aside.not_here"):
        lab.ask(do="back", folders=[f["id"]])
    lab.ask(do="forget", folder=f["id"])
    assert not lab.a.folders
    os.rename(f["path"] + " moved", f["path"])


@needs
def test_the_same_drive_under_another_letter(lab, tmp_path, monkeypatch):
    lab.press(lab.look(MASTERS=[0]))
    f, = lab.a.folders
    old = lab.p.drive.name
    other = h.Drive(lab.top)                         # the same top, one more letter
    try:
        h.only_there(monkeypatch, lab.p.drive, other)
        with h.alone():
            subprocess.run(["subst", old, "/D"], capture_output=True)
        lab.a.offered = [{"rows": [{"src": str(other.top / "Fotos 写真"), "why": ""}]}]
        lab.a._look_around()
        g, = lab.a.folders
        assert g["id"] == f["id"] and g["state"] == "here" and g["path"] == other.name + f["path"][2:]
        assert lab.back([g["id"]])["n"] == 3
    finally:
        with h.alone():
            taken = subprocess.run(["subst", old, str(lab.top)], capture_output=True).returncode
        assert not taken or os.path.samefile(old + "\\", lab.top), "another worker has the letter now"
        other.away()
    assert not lab.whole()


@needs
def test_folders_a_jxl_photo_made_elsewhere_and_older_jxls(lab, tmp_path):
    """Of originals: known. Of older JXLs, which must be kept: not offered here."""
    out = tmp_path / "l.json"
    r = subprocess.run([sys.executable, str(lab.kit / "jxl_photo.py"), "--run-preset", "MASTERS", "--set-aside-look", str(out)], env=h.env(tmp_path), capture_output=True, stdin=subprocess.DEVNULL)
    assert r.returncode == 0 and all(x["folder"].startswith(lab.p.drive.name) for x in json.loads(out.read_text("utf-8"))["runs"])
    r = subprocess.run([sys.executable, str(lab.kit / "jxl_tiff_encoder.py"), "--set-aside", str(out)], env=h.env(tmp_path), capture_output=True, stdin=subprocess.DEVNULL)
    assert r.returncode == 0
    old = lab.top / paths.ASIDE / "2026-01-01 10-00 older JXLs, keep"
    (old / "x").mkdir(parents=True)
    (old / "x" / "a.jxl").write_bytes(b"x")
    (old / paths.ASIDE_JOURNAL).write_text('{"at": "start", "holds": "older_jxls"}\n', "utf-8")
    (lab.top / paths.ASIDE / "mine").mkdir()
    lab.offers()
    lab.over()
    f, = lab.a.folders
    assert (f["state"], f["n"]) == ("here", 6) and len(lab.whole()) == 6
    assert lab.back()["n"] == 6 and not lab.whole()


# --- the way back --------------------------------------------------------------------------------------------------------------------

@needs
def test_a_new_export_at_the_old_place_and_one_changed_in_the_folder(lab):
    lab.press(lab.look(MASTERS=[0]))
    f, = lab.a.folders
    d = Path(f["path"]) / os.path.relpath(lab.lib, lab.p.drive.top) / "2024" / "Kyoto [x]" / "_EXPORT" / "TIFF16"
    new = h._tif(lab.lib / "2024" / "Kyoto [x]" / "_EXPORT" / "TIFF16" / "p20240.tif", 77)
    mine = new.read_bytes()
    h._tif(d / "p20241.tif", 78)
    e = lab.back()
    assert (e["n"], e["stay"], e["why_stay"], e["changed_n"], e["changed"]) == (2, 1, [["place_taken", 1]], 1, ["p20241.tif"])
    assert new.read_bytes() == mine and (d / "p20240.tif").exists()
    assert [(f["state"], f["n"]) for f in lab.a.folders] == [("here", 1)]


@needs
def test_two_folders_put_together_and_one_without_its_list(seconds):
    lab = seconds
    lab.press(lab.look(MASTERS=[0]))
    time.sleep(1.1)
    lab.press(lab.look(MASTERS=[1]))
    a, b = sorted(d for d in (lab.top / paths.ASIDE).iterdir() if d.is_dir())
    for f in [f for f in b.rglob("*") if f.is_file() and f.name != paths.ASIDE_JOURNAL]:      # Explorer: dragged onto the other one, "skip" for the journal
        t = a / f.relative_to(b)
        t.parent.mkdir(parents=True, exist_ok=True)
        f.rename(t)
    shutil.rmtree(b)
    lab.ask()
    lab.over()
    assert [(f["n"], f["lost"]) for f in lab.a.folders if f["state"] == "here"] == [(6, 3)]
    e = lab.back()
    assert (e["n"], e["stay"], e["why_stay"]) == (3, 3, [["no_home", 3]]) and len(lab.whole()) == 3
    os.unlink(a / paths.ASIDE_JOURNAL)
    lab.ask()
    lab.over()
    f = next(f for f in lab.a.public()["folders"] if f["path"].endswith(a.name))
    assert (f["state"], f["n"], f["lost"], f["opens"]) == ("no_list", 3, 3, None)
    with pytest.raises(server.Problem, match="aside.not_here"):
        lab.ask(do="back", folders=[f["id"]])


def _taken_away(f):
    try:
        f.unlink()
    except PermissionError:
        return False
    return True


@needs
def test_the_number_of_a_folder_is_never_given_twice(seconds, monkeypatch):
    """History goes by it: after the notes were lost an old line must not mean another folder."""
    lab = seconds
    lab.press(lab.look(MASTERS=[0]))
    old = memory.public()["runs"][0]
    assert [f for _, f in old["where"]] == [f["path"] for f in lab.a.folders]
    for broken in ("", '{"folders": {"1": {"pa', "[1, 2]", '{"folders": 5}', '{"folders": {"1": 5, "x": {}, "3": {"path": "rel"}}, "next": "seven"}'):
        aside.notes_file().write_text(broken, "utf-8")
        lab.a.folders = []
        lab.ask()
        lab.over()
        f, = lab.a.folders
        assert f["state"] == "here" and f["id"] not in (1, 2, 3, *old["ids"]), broken
    until(lambda: _taken_away(aside.notes_file()))   # (somebody may have it open this instant, a virus scanner too)
    monkeypatch.setattr(lab.a, "_found", lambda: [])
    time.sleep(1.1)
    lab.press(lab.look(MASTERS=[1]))
    assert not set(old["ids"]) & {f["id"] for f in lab.a.folders}


@needs
def test_after_the_way_back_sync_has_nothing_to_make(lab):
    lab.press(lab.look())
    lab.back()
    h.convert(lab.kit, lab.data, "MASTERS", "JPEG")
    assert sums(lab.lib, ".jxl") == lab.jxl and not lab.whole()


# --- the door --------------------------------------------------------------------------------------------------------------------------

def test_one_place_asks_for_it():
    text = {f.name: f.read_text("utf-8") for f in (ROOT / "gui").glob("*.py")}
    calls = [n for n, t in text.items() for x in ast.walk(ast.parse(t)) if isinstance(x, ast.Call) and "aside_cmd" in (getattr(x.func, "attr", ""), getattr(x.func, "id", ""))]
    assert set(calls) == {"aside.py"} and calls
    assert [n for n, t in text.items() if re.search(r"check_aside\(", t)] == ["engine.py"]
    assert [n for n, t in text.items() if '"--set-aside' in t] == ["engine.py", "toolkit.py"]


@pytest.mark.parametrize("word", ["--set-aside", "--set-aside-look", "--set-aside-back", "--set-aside-delete", "--set-aside=x"])
def test_every_other_page_is_shut(word):
    with pytest.raises(engine.Refused):
        engine.check([paths.python_exe(), "jxl_tiff_encoder.py", word, "x"])
    with pytest.raises(engine.Refused):
        engine.check_preset([paths.python_exe(), "jxl_photo.py", "--run-preset", "X", word])


@pytest.fixture
def door(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    k = h.make_kit(tmp_path / "kit")
    paths.aside_dir().mkdir(parents=True)
    f = paths.aside_dir() / "press-12-0.json"
    f.write_text("{}", "utf-8")
    day = tmp_path / "top" / paths.ASIDE / "2026-01-01 10-00"
    day.mkdir(parents=True)
    (day / paths.ASIDE_JOURNAL).write_text("{}\n", "utf-8")
    return types.SimpleNamespace(kit=str(k), list=str(f), day=str(day), tmp=tmp_path)


def test_the_shapes_that_pass(door):
    py, out = paths.python_exe(), str(paths.aside_dir() / "look-12-0.json")
    assert engine.aside_cmd(door.kit, "look", out, preset="MASTERS") == [py, os.path.join(door.kit, "jxl_photo.py"), "--run-preset", "MASTERS", "--set-aside-look", out]
    for s in (engine.ENCODER, engine.TRANSCODER):
        assert engine.aside_cmd(door.kit, "set", door.list, script=s) == [py, os.path.join(door.kit, s), "--set-aside", door.list]
        assert engine.aside_cmd(door.kit, "back", door.day, script=s) == [py, os.path.join(door.kit, s), "--set-aside-back", door.day]


def test_nothing_else_does(door):
    py, enc = paths.python_exe(), os.path.join(door.kit, engine.ENCODER)
    wiz, out = os.path.join(door.kit, "jxl_photo.py"), str(paths.aside_dir() / "look-12-0.json")
    elsewhere = door.tmp / "press-12-0.json"
    elsewhere.write_text("{}", "utf-8")
    sub = paths.aside_dir() / "x"
    sub.mkdir()
    (sub / "press-12-0.json").write_text("{}", "utf-8")
    bad = [[py, enc, "--set-aside", str(elsewhere)], [py, enc, "--set-aside", str(sub / "press-12-0.json")], [py, enc, "--set-aside", str(paths.aside_dir() / "press-13-0.json")], [py, enc, "--set-aside", out],
           [py, enc, "--set-aside", door.list, "--delete-source"], [py, enc, "--set-aside"], [py, enc, "--set-aside", door.day], [py, enc, "--set-aside-back", door.list],
           [py, enc, "--set-aside-back", os.path.dirname(door.day)], [py, enc, "--set-aside-back", door.day + "\\."], [py, enc, "--set-aside-back", str(door.tmp)], [py, enc, "--set-aside-back", door.day, "--overwrite"],
           [py, enc, "--set-aside-delete", door.day], [py, enc, "--delete-source", door.list], [py, enc, "--sync", door.list], [py, os.path.join(door.kit, "jxl_tiff_decoder.py"), "--set-aside", door.list],
           [py, os.path.join(door.kit, "jxl_recompressor.py"), "--set-aside-back", door.day], ["cmd", enc, "--set-aside", door.list], [py, str(door.tmp / engine.ENCODER), "--set-aside", door.list],
           [py, wiz, "--run-preset", "M"], [py, wiz, "--run-preset", "--overwrite", "--set-aside-look", out], [py, wiz, "--run-preset", "M", "--overwrite", "--set-aside-look", out], [py, wiz, "--run-preset", "M", "--rows", out, "--set-aside-look", out],
           [py, wiz, "--run-preset", "M", "--set-aside-look", str(elsewhere)], [py, wiz, "--run-preset", "M", "--set-aside-look", door.list], [py, wiz, "--set-aside", door.list], [py, wiz, "--run-preset", "", "--set-aside-look", out], [], [py]]
    for c in bad:
        with pytest.raises(engine.Refused):
            engine.check_aside(c)
    for a in (("delete", door.day), ("--set-aside", door.list), ("", door.list)):
        with pytest.raises(engine.Refused):
            engine.aside_cmd(door.kit, *a, script=engine.ENCODER)
    (Path(door.kit) / "jxl_photo_common.py").write_text('TOOLKIT_VERSION = "9"\n', "utf-8")
    with pytest.raises(engine.Refused):
        engine.check_aside([py, enc, "--set-aside", door.list])


@needs
def test_what_really_starts(lab, monkeypatch, tmp_path):
    """A spy at the one place where programs start: the page's own runs have the
    three shapes, and a look, a run of Sync and a conversion have no word of it."""
    real, seen = subprocess.Popen, []

    class Spy(real):
        def __init__(self, cmd, *a, **k):
            seen.append(cmd if isinstance(cmd, list) else [cmd])
            super().__init__(cmd, *a, **k)
    monkeypatch.setattr(engine.subprocess, "Popen", Spy)
    word = re.compile(r"--(set-aside|delete)")
    lab.press(lab.look())
    lab.back()
    mine = [c[2:] for c in seen if any(word.match(str(a)) for a in c)]
    assert list(dict.fromkeys((m[0], len(m)) for m in mine)) == [("--run-preset", 6), ("--run-preset", 4), ("--set-aside", 2), ("--set-aside-back", 2)]
    assert not any(str(a).startswith("--delete") for c in seen for a in c)
    seen.clear()
    a = lab.app
    until(lambda: not a.today.reading)
    a.call("look", {"names": ["MASTERS", "JPEG"]})
    until(lambda: not a.today.busy, 300)
    col = a.open_paths([str(lab.lib / "2024")])
    until(lambda: a.col.scanned and a.col.public()["done"])
    a.call("run", {"task": "masters", "kinds": ["tiff"], "opts": {"d": 0.1, "e": 1}})
    until(lambda: a.run and not a.run.busy, 300)
    assert any("jxl_tiff_encoder.py" in str(x) for c in seen for x in c)
    assert col and seen and not any(word.match(str(x)) for c in seen for x in c)


def test_no_search_and_no_delete_of_its_own():
    """The window's side moves and deletes no photo itself."""
    t = ast.parse((ROOT / "gui" / "aside.py").read_text("utf-8"))
    names = [x.attr for x in ast.walk(t) if isinstance(x, ast.Attribute)]
    assert not {"rename", "renames", "rmtree", "move", "remove", "rmdir"} & {n for n in names if n != "remove"} - {"remove"}
    gone = [ast.unparse(x) for x in ast.walk(t) if isinstance(x, ast.Call) and getattr(x.func, "attr", "") in ("unlink", "replace") and "os" in ast.unparse(x.func)]
    assert sorted(gone) == ["os.replace(new, file)", "os.unlink(paths.aside_dir() / n)"]

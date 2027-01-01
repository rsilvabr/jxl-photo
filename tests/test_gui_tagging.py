"""photo-origin-tag as a step of Sync (gui/tagging.py, masters_of.py, origin.py): the
state table, a test per row, with a copy of the real program and the real scripts on
a small made library. It writes into originals, so every test that lets it write
compares the pixels and every tag of every TIFF with what was there before."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import absent, engine, jxl_places, memory, origin, others, parts, paths, routine, server, tagging  # noqa: E402
from test_gui_lines import lib  # noqa: E402,F401
from test_gui_routine import app, jxls, kit, look, play, real, says, until  # noqa: E402,F401
from test_gui_order import FOUR, by_folder, four, move, places_as  # noqa: E402,F401
from test_gui_switches import press as start, switch  # noqa: E402
from test_gui_today import EXE, needs  # noqa: E402

THEIR = Path(os.environ.get("JXLGUI_ORIGIN_TAG") or ROOT.parent / "photo-origin-tag" / origin.NAME)
pytestmark = [pytest.mark.skipif(os.name != "nt", reason="Windows")]
with_it = pytest.mark.skipif(not THEIR.is_file(), reason="photo-origin-tag is not beside this repository")
TWO = ("MASTERS", "SRGB")


# --- what is decided without a file ------------------------------------------------------------------------------

@pytest.mark.parametrize("act,s,plain,again", [
    ("write", "none", "write", "write"), ("write", "again", "write", "write"), ("write", "there", "there", "redo"), ("write", "unknown", "unknown", "unknown"),
    ("write", "lone", "there", "there"), ("write", None, "unknown", "unknown"), ("write", "else", "unknown", "unknown"), ("review", "none", "undecided", "undecided"), ("refuse", "none", "alone", "alone"),
    ("skip", "again", "alone", "alone"), ("error", "none", "failed", "failed"), ("", "none", "alone", "alone")])
def test_what_a_row_means(act, s, plain, again):
    row = {"path": "D:\\a.TIF", "action": act, "s": s}
    assert (tagging.slot(row, False), tagging.slot(row, True)) == (plain, again)


@pytest.mark.parametrize("act,code,s,want", [
    ("write", "", "none", "write"), ("write", "", "there", "there"), ("write", "", "again", "there"), ("write", "", "lone", "there"), ("write", "", "unknown", "unknown"), ("write", "", None, "unknown"), ("write", "", "else", "unknown"),
    ("refuse", "archived", "none", "there"), ("refuse", "archive_unclear", "none", "unknown"), ("refuse", "comment", "none", "alone"), ("review", "no_original", "none", "undecided"), ("error", "unreadable", "none", "failed")])
@pytest.mark.parametrize("name", ["D:\\a.jpg", "D:\\a.JPEG"])
def test_what_a_row_of_a_jpeg_means(name, act, code, s, want):
    """The option reaches no JPEG: a packed one stays, whatever is asked."""
    row = {"path": name, "action": act, "code": code, "s": s}
    assert tagging.slot(row, False) == tagging.slot(row, True) == want
    assert tagging.free(row, s, True) is (s == "none")


def doc(code, *acts, **more):
    return {"program": tagging.NAME, "format": 1, "apply": True, "exit": code, "items": [{"path": f"D:\\{n}.tif", "action": a, "code": "x" * (a == "error"), "reason": ""} for n, a in enumerate(acts)], **more}


@pytest.mark.parametrize("code,d,whole", [
    (0, doc(0, "written", "ok"), True), (1, doc(1, "written", "error"), True),
    (0, doc(0, "written"), False), (0, doc(0, "written", "error"), False), (1, doc(1, "written", "written"), False),      # says nothing of the second; an exit code that does not fit
    (0, doc(1, "written", "ok"), False), (1, doc(1, "error", "write"), False), (2, doc(2), False), (3, doc(3, "written", "write"), False), (4, doc(4, "write", "write"), False),
    (None, doc(0, "written", "ok"), False), (0, None, False), (0, doc(0, "written", "ok", apply=False), False), (0, doc(0, "written", "ok", program="x"), False)])
def test_only_a_whole_answer_goes_on(code, d, whole):
    became, ok = tagging.judge(code, d, {"d:\\0.tif": {}, "d:\\1.tif": {}})
    assert ok is whole and set(became) == {"d:\\0.tif", "d:\\1.tif"}


def test_the_folders_it_is_given():
    assert tagging.outermost(["D:\\2024\\x", "D:\\2024", "d:\\2024\\", "D:\\2024b"]) == ["D:\\2024", "D:\\2024b"]
    some = [f"D:\\{n:04}\\{'x' * 90}" for n in range(500)]
    got = tagging.batches(some)
    assert len(got) > 1 and [r for b in got for r in b] == some and all(sum(len(r) + 3 for r in b) <= tagging.LONG for b in got)


def test_the_only_words_it_is_started_with(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path))
    d = paths.logs_dir() / "runs" / "x"
    d.mkdir(parents=True)
    (d / "plan.json").write_text("{}")
    (tmp_path / "plan.json").write_text("{}")
    a, look_ = origin.write_words(d), origin.look_words(d, ["D:\\2024"])
    for w in (["--version"], a, origin.write_words(d, True), look_, origin.look_words(d, ["D:\\2024", "E:\\"], True)):
        assert origin.words(w), w
    swap = lambda w, i, x: [*w[:i], x, *w[i + 1:]]
    for w in ([], ["--apply"], ["--apply", "D:\\2024"], [*a, "D:\\2024"], [*a, "--overrides", "x.csv"], swap(a, 2, str(tmp_path / "plan.json")), swap(a, 2, "plan.json"), swap(a, 2, str(d / "none.json")),
              swap(a, 4, str(d / "plan.json")), [*a, "--max-rewrites"], look_[:4], [*look_, "--apply"], [*look_, "--workers", "9"], swap(look_, 1, str(tmp_path / "l.json")), swap(look_, 3, "D:\\r.csv"),
              [*look_[:4], "2024"], ["--json", *look_[1:4], "--apply", "D:\\x"], ["--version", "--apply"], [origin.TRIO, *look_]):
        assert not origin.words(w), w


# --- a library with originals beside its exports ---------------------------------------------------------------------

def exports(kit):
    return sorted(f for f in kit.lib.rglob("*.tif") if "_EXPORT" in f.parts)


def et(*args):
    """ExifTool, its words through a file: the folders have Japanese names and brackets."""
    return subprocess.run([paths.tool("exiftool"), "-charset", "filename=utf8", "-@", "-"], input="\n".join(map(str, args)).encode("utf-8"), capture_output=True, check=True).stdout


def every_tag(f):
    out = et("-j", "-G1:4", "-a", "-u", "-b", "--File:all", "--System:all", "--ExifTool:all", "--Composite:all", f)
    return json.loads(out)[0]


MOVES = re.compile(r"IFD\d+:(Copy\d+:)?(Strip|Tile)Offsets|IFD0:(ExifOffset|GPSInfo|XMP|IPTC-NAA)|ExifIFD:InteropOffset|XMP-x:XMPToolkit|SourceFile")
OURS = ("IFD0:XPComment", "XMP-dc:Relation")


def inside(f):
    """(a sum of the pixels of every page, every tag but the two and what says where things lie)."""
    with tifffile.TiffFile(f) as t:
        px = hashlib.sha256(b"".join(p.asarray().tobytes() for p in t.pages)).hexdigest()
    return px, {k: v for k, v in every_tag(f).items() if not MOVES.fullmatch(k) and not k.startswith(OURS)}


def said(f):
    """What is written in it: the comment."""
    return every_tag(f).get("IFD0:XPComment", "")


def only_ours(monkeypatch):
    """Only the scripts that this test itself has started are at work. One that doesn't say its folders may be
    anywhere, and Sync rightly stops for it: so did the tests here, whenever another suite on this computer
    set originals aside in that moment (`--set-aside FILE`)."""
    was = others.at_work

    def ours(pid, up):
        seen = set()
        while pid in up and pid not in seen and pid != os.getpid():
            seen.add(pid)
            pid = up[pid]
        return pid == os.getpid()

    def at_work():
        now = was()
        up = others._parents() if now else {}
        return [x for x in now if ours(x[0], up)]
    monkeypatch.setattr(others, "at_work", at_work)


@pytest.fixture
def mine(real, kit, tmp_path, monkeypatch):          # noqa: F811
    """MASTERS and the copies of them; a.tif of a RAW, b.tif of a JPEG, c.tif (2025) of
    a RAW; the program allowed."""
    from PIL import Image
    (kit.folder / "today_steps.json").write_text(json.dumps({"schema": 1, "steps": [{"preset": n} for n in TWO]}), "utf-8")
    e = kit.lib / "2024" / "Kyoto [final]"
    (e / "a.nef").write_bytes(b"raw a")
    Image.new("RGB", (40, 30), (9, 90, 200)).save(e / "b.jpg")
    (kit.lib / "2025" / "Kyoto [final]" / "c.nef").write_bytes(b"raw c")
    for f in exports(kit):                           # what Capture One leaves in an export, and tags that must stay
        et("-q", "-overwrite_original", "-Make=Nikon", "-Model=Z8", "-ExifIFD:ISO=200", "-XMP-dc:Subject=京都", "-XMP-dc:Subject=x", "-IPTC:Keywords=k", "-GPSLatitude=35", "-XMP-xmp:Rating=3", f)
    there = tmp_path / "Meus programas 写真"
    there.mkdir()
    shutil.copy(THEIR, there / origin.NAME)
    monkeypatch.setattr(real.shell, "pick_files", lambda t, kind: [str(there / origin.NAME)], raising=False)
    only_ours(monkeypatch)
    monkeypatch.setattr(absent.Absent, "_of", lambda s, top: ({}, False))         # (what lies at the top of this computer's drive is no part of a test; test_gui_tagging_places.py)
    assert real.call("origin", {"do": "pick"})["ready"]
    real.today.read()
    real.today.settle()
    real.program = there / origin.NAME
    real.was = {f: inside(f) for f in exports(kit)}
    return real


def tag(a):
    return a.today.public()["tag"]


def offer(a, names):
    """What the question of a run of these steps has to say (tag.js: offer); None: nothing."""
    s = tag(a)
    return s and s["offers"].get("\n".join(n for n in s["steps"] if n in names))


def press(a, names=TWO, yes=True, wait=True):
    """As the page does it: with the word it was given, when the user said yes."""
    s = a.today.public()
    ps = {p["name"]: p for p in s["presets"] if p["name"] in names}
    a.call("routine", {"steps": {n: p["of"] for n, p in ps.items()}, "switches": {n: p["switches"] for n, p in ps.items()}, "sure": {}, "order": s["order"]["mark"], **({"tag": offer(a, names)["mark"]} if yes and offer(a, names) else {})})
    if wait:
        until(lambda: not a.today.busy or a.today.routine.asks, 600)
    return a.today.public()["routine"]


def same_but_for_the_mark(a, kit):                   # noqa: F811
    for f, was in a.was.items():
        assert inside(f) == was, f
    assert not [f for f in kit.lib.rglob("*") if ".tmp" in f.name]


def numbers(a):
    return {k: v for k, v in tag(a)["by"]["MASTERS"]["n"].items() if v}


# --- the way it is meant ------------------------------------------------------------------------------------------------

@needs
@with_it
def test_looked_at_then_written_then_the_masters(mine, kit):                                # noqa: F811
    was = {f: f.read_bytes() for f in exports(kit)}
    look(mine, TWO)
    t = tag(mine)
    assert numbers(mine) == {"write": 3} and t["by"]["MASTERS"]["kinds"] == {"raw": 2, "jpeg": 1} and t["mark"]
    assert {f: f.read_bytes() for f in exports(kit)} == was                                 # a look writes nothing
    r = press(mine)
    assert r["word"] == "good" and says(r) == ["good", "good"] and (r["tag"]["done"], r["tag"]["failed"]) == (3, 0), r
    assert [said(f) for f in exports(kit)] == ["Source: RAW", "Source: JPEG, no color profile", "Source: RAW"]
    assert every_tag(exports(kit)[1])["XMP-dc:Relation"] == "jxlphoto-origin:jpeg"
    same_but_for_the_mark(mine, kit)
    made = jxls(kit)
    assert len(made) == 6 and all(b"Source: " in et("-XPComment", kit.lib / k) for k in made)     # the masters were made after it
    h = memory.public()
    assert next(x for x in h["runs"] if x["task"] == tagging.NAME)["tag"]["done"] == 3 and not h["wait"] and not h["open"]
    # and once more: nothing is written, nothing is made
    was = {f: f.read_bytes() for f in exports(kit)}
    look(mine, TWO)
    assert numbers(mine) == {} and tag(mine)["by"]["MASTERS"]["ok"] == 3 and tag(mine)["mark"] == ""
    r = press(mine)
    assert r["word"] == "good" and r["tag"] is None and jxls(kit) == made and {f: f.read_bytes() for f in exports(kit)} == was


@needs
@with_it
def test_what_has_a_master_stays_and_what_was_edited_is_made_again(mine, kit):               # noqa: F811
    """A run without the mark first, so there are three masters. Then: a new export, one
    that was edited before the look, one after it, and one that only got a new date."""
    look(mine, TWO)
    r = press(mine, yes=False)
    assert r["word"] == "good" and r["tag"] is None and not any(map(said, exports(kit)))    # without a yes it is no part of the run
    a, b, c = exports(kit)
    made = jxls(kit)
    look(mine, TWO)
    assert numbers(mine) == {"there": 3} and tag(mine)["mark"] == ""
    d = a.with_name("new.tif")
    shutil.copy2(a, d)
    (kit.lib / "2024" / "Kyoto [final]" / "new.nef").write_bytes(b"raw")
    edit = lambda f, v: (tifffile.imwrite(f, tifffile.imread(f) + v, photometric="rgb", software="Capture One"), os.utime(f, None))
    edit(b, 7)
    os.utime(c, (time.time() + 5,) * 2)                                                       # the same bytes under a new date: the scripts keep its master
    look(mine, TWO)
    assert numbers(mine) == {"there": 2, "write": 2}, tag(mine)                              # new.tif and b.tif; a and c have theirs
    edit(a, 9)                                                                                # after the look, and it is not in the plan
    was = {f: f.read_bytes() for f in (a, c)}
    mine.was = {f: inside(f) for f in exports(kit)}
    r = press(mine)
    assert r["word"] == "good" and r["tag"]["done"] == 2 and {f: f.read_bytes() for f in (a, c)} == was, r
    same_but_for_the_mark(mine, kit)
    now = jxls(kit)
    name = lambda some: sorted({Path(k).stem for k in some})
    assert name(k for k in now if made.get(k) != now[k]) == ["a", "b", "new"], "c was not made again, and what was edited was"
    assert r["steps"][0]["result"]["total"]["todo"] == 3 and said(b) and said(d) and not said(a) and not said(c)


@needs
@with_it
def test_also_those_with_a_master_when_asked(mine, kit):                                     # noqa: F811
    look(mine, TWO)
    press(mine, yes=False)
    made = jxls(kit)
    look(mine, TWO)
    old = tag(mine)["mark"]
    mine.call("origin", {"do": "options", "again": True})
    assert numbers(mine) == {"redo": 3} and tag(mine)["mark"] != old
    r = press(mine)
    assert r["word"] == "good" and r["tag"]["done"] == 3 and r["steps"][0]["result"]["total"]["over"] == 3, r
    now = jxls(kit)
    assert set(now) == set(made) and all(now[k] != made[k] for k in made)
    same_but_for_the_mark(mine, kit)


# --- state by state, with stand-ins for the wizard and for the program --------------------------------------------------------
#
# FAKE does with every TIFF below an _EXPORT what say.json tells it, by the TIFF's name, and writes down what it was asked.

FAKE = r'''
VERSION = "0.9.0"
import json, os, sys, time
a = sys.argv[1:]
if a == ["--version"]:
    print("photo-origin-tag " + VERSION); sys.exit(0)
here = os.path.dirname(os.path.abspath(__file__))
s = json.load(open(os.path.join(here, "say.json"), encoding="utf-8"))
up, of = "--apply" in a, lambda n: a[a.index(n) + 1]
with open(os.path.join(here, "asked.txt"), "a", encoding="utf-8") as f:
    f.write(json.dumps(a) + "\n")
now = lambda p: str(os.path.getsize(p))
def row(p):
    act = s.get("acts", {}).get(os.path.basename(p), "write")
    return {"path": p, "action": act.split(":")[0], "code": act.partition(":")[2], "origin": "raw", "reason": "why " + act, "rewrite": False, "comment": "Source: RAW", "relation_add": None, "relation_remove": [], "seen": now(p), "beside": ""}
code, items = 0, []
if up:
    try:
        for n, r in enumerate(json.load(open(of("--plan"), encoding="utf-8"))["items"]):
            r = dict(r)
            if s.get("cut") == n:
                raise KeyboardInterrupt
            if now(r["path"]) != r["seen"]:
                r.update(action="error", code="changed")
            elif "fail" in s and os.path.basename(r["path"]) in s["fail"]:
                r.update(action="error", code=s.get("why", "open_elsewhere"))
            else:
                print(f"  writing: {n}/9  0:01 elapsed, ~0:01 left", flush=True)
                open(os.path.join(here, "writing.txt"), "a").write("x")
                time.sleep(s.get("wait", 0))
                with open(r["path"], "ab") as f:
                    f.write(b"#")
                r["action"] = "written"
            items.append(r)
        code = 1 if any(i["action"] == "error" for i in items) else 0
    except KeyboardInterrupt:
        code = 3
        seen = [i["path"] for i in items]
        items += [r for r in json.load(open(of("--plan"), encoding="utf-8"))["items"] if r["path"] not in seen]
else:
    for root in a[a.index("--report") + 2:]:
        if not root.startswith("--"):
            items += [row(os.path.join(d, f)) for d, _, fs in os.walk(root) if "_EXPORT" in d for f in sorted(fs) if f.endswith((".tif", ".jpg"))]
code = s.get("exit", {}).get("apply" if up else "look", code)
if not s.get("mute"):
    d = {"program": "photo-origin-tag", "version": VERSION, "format": 1, "apply": up, "exit": code, "error": s.get("error", ""), "can_write": s.get("can", True), "cannot_write_why": "no tifffile", "leftovers": [], "items": items}
    open(of("--json"), "w", encoding="utf-8").write(json.dumps(d))
sys.exit(code)
'''


class Their:
    """The stand-in for the program, and the library it is let loose on."""

    def __init__(self, a, play, tmp):
        self.app, self.play, self.home = a, play, tmp / "tagger"
        self.home.mkdir()
        self.file = self.home / origin.NAME
        self.file.write_text(FAKE, "utf-8")
        self.bad = {}
        self.states = {}                             # of a TIFF, by its name: none, again, there, unknown; "gone": not found any more
        self.say()

    def say(self, **k):
        (self.home / "say.json").write_text(json.dumps(k), "utf-8")

    def tiffs(self):
        return {f.name: f.read_bytes() for f in self.play.lib.rglob("*.tif")}

    def written(self):
        return sorted(n for n, b in self.tiffs().items() if b.endswith(b"#"))

    def asked(self, up=True):
        f = self.home / "asked.txt"
        return [a for ln in (f.read_text("utf-8").splitlines() if f.exists() else ()) for a in [json.loads(ln)] if ("--apply" in a) is up and a != ["--version"]]

    @property
    def writing(self):
        f = self.home / "writing.txt"
        return f.stat().st_size if f.exists() else 0


@pytest.fixture
def their(four, play, tmp_path, monkeypatch):        # noqa: F811
    """MASTERS, SRGB, JPEG and OTHER over three years, two TIFFs in each. (The four are
    called TIFF presets by the stand-in, but for these.)"""
    read = type(four.today).read

    def kinds(t, folder=None):
        read(t, folder)
        for p in t.presets:
            p["origin"] = {"MASTERS": "tiff", "SRGB": "jxl", "OTHER": "png"}.get(p["name"], "tiff" if p["name"] in play.also else "jpeg")
    play.also = ()
    monkeypatch.setattr(type(four.today), "read", kinds)
    four.today.read()
    for y in ("2024", "2025", "2026"):
        d = play.lib / y / "x" / "_EXPORT" / "T"
        d.mkdir(parents=True)
        for n in "ab":
            (d / f"{n}{y}.tif").write_bytes(b"a tiff")
    x = Their(four, play, tmp_path)

    def states(tag_, r):
        out = {}
        for name in tag_.steps():
            for n, row in enumerate(four.today.by_name(name)["rows"], 1):
                for f in Path(row["src"]).rglob("*.tif" if four.today.by_name(name)["origin"] == "tiff" else "*.jpg"):
                    if x.states.get(f.name) != "gone":
                        out.setdefault(tagging.norm(f), {"s": x.states.get(f.name, "none"), "by": [], "paths": [str(f)]})["by"].append([name, n, x.states.get(f.name, "none")])
        return tag_._blind(tagging.States(out, dict(x.bad)))
    monkeypatch.setattr(tagging.Tag, "states", states)
    monkeypatch.setattr(absent.Absent, "_of", lambda s, top: ({}, False))
    monkeypatch.setattr(four.shell, "pick_files", lambda t, kind: [str(x.file)], raising=False)
    four.call("origin", {"do": "pick"})
    look(four, FOUR)
    play.begin()
    return x


ALL6 = [f"{n}{y}.tif" for n in "ab" for y in ("2024", "2025", "2026")]


def of4(their, yes=True, names=FOUR, wait=True):
    return press(their.app, names, yes, wait)


def test_who_has_not_named_it_meets_nothing_of_it(four, play):                               # noqa: F811
    assert four.today.public()["tag"] is None and not tagging.file().exists()
    assert start(four)["word"] == "good" and four.today.public()["routine"]["tag"] is None
    with pytest.raises(server.Problem) as e:                                                 # a word nobody gave out
        four.call("routine", {"steps": {p["name"]: p["of"] for p in four.today.public()["presets"]}, "tag": "x"})
    assert e.value.key == "today.tag_other" and not four.today.busy


def test_before_the_masters_and_only_with_a_yes(their, play):                               # noqa: F811
    t = tag(their.app)
    assert t["by"]["MASTERS"]["n"]["write"] == 6 and their.written() == [] and len(their.asked(False)) == 1
    r = of4(their, yes=False)
    assert r["word"] == "good" and their.written() == [] and their.asked() == [] and play.started == list(FOUR)
    look(their.app, FOUR)
    play.begin()
    r = of4(their)
    assert r["word"] == "good" and their.written() == sorted(ALL6) and len(their.asked()) == 1 and play.started == list(FOUR) and r["tag"]["done"] == 6


def test_after_a_run_it_must_be_looked_at_again(their):
    of4(their)
    t = tag(their.app)
    assert t["by"]["MASTERS"]["why"] == "old" and t["mark"] == ""
    assert of4(their)["tag"] is None and len(their.asked()) == 1


@pytest.mark.parametrize("how,why", [("gone", "tag.gone"), ("changed", "tag.changed"), ("old", "tag.old")])
def test_a_program_that_is_not_the_one_allowed(their, play, how, why):                      # noqa: F811
    mark = tag(their.app)["mark"]
    their.file.unlink() if how == "gone" else their.file.write_text(FAKE + "# more" if how == "changed" else FAKE.replace("0.9.0", "0.8.0"), "utf-8")
    t = tag(their.app)
    assert t["why"] == why and t["mark"] == "" and t["by"] == {}
    with pytest.raises(server.Problem):
        their.app.call("routine", {"steps": {p["name"]: p["of"] for p in their.app.today.public()["presets"]}, "tag": mark})
    assert of4(their)["word"] == "good" and their.written() == [] and play.started == list(FOUR)      # the run goes without it


def test_changed_between_the_press_and_its_turn(their, play):                               # noqa: F811
    move(their.app, "JPEG", "MASTERS", "SRGB", "OTHER")
    play.play(**{n: {"rows": [["ok", 0, 0, 5, 0, 0]] * 3, "src": play.lists, **({"wait": 2} if n == "JPEG" else {})} for n in FOUR})
    of4(their, wait=False)
    until(lambda: play.listening)
    their.file.write_text(FAKE + "# more", "utf-8")
    until(lambda: not their.app.today.busy)
    r = their.app.today.public()["routine"]
    assert r["over"]["key"] == "over.tag_gone" and play.started == ["JPEG"] and their.written() == [] and r["word"] == "over"


def test_an_option_changed_after_the_look(their):
    mark = tag(their.app)["mark"]
    their.app.call("origin", {"do": "options", "trio": True})
    t = tag(their.app)
    assert t["trio"] and t["by"]["MASTERS"]["why"] == "other" and t["mark"] == "" != mark
    look(their.app, ("MASTERS",))
    assert origin.TRIO in their.asked(False)[-1] and tag(their.app)["mark"]
    of4(their)
    assert their.asked()[-1][-1] == origin.TRIO and their.written() == sorted(ALL6)
    kept = their.app._load_settings()["origin"]
    assert kept["trio"] is True and "again" not in kept


@pytest.mark.parametrize("bad", [{"again": 1}, {"trio": "yes"}])
def test_an_option_is_yes_or_no(their, bad):
    their.app.call("origin", {"do": "options", **bad})
    assert not tag(their.app)["again"] and not tag(their.app)["trio"]


def test_what_is_there_or_cannot_be_told_is_left_alone(their):
    their.states = {"a2024.tif": "there", "b2024.tif": "unknown", "a2025.tif": "again"}
    their.say(acts={"b2025.tif": "review:no_original", "a2026.tif": "refuse:comment"})
    look(their.app, FOUR)
    t = tag(their.app)
    assert numbers(their.app) == {"write": 2, "there": 1, "unknown": 1, "undecided": 1, "alone": 1}
    assert [i["name"] for i in t["undecided"]] == ["b2025.tif"] and t["alone"][0]["code"] == "comment"
    of4(their)
    assert their.written() == ["a2025.tif", "b2026.tif"]


def test_a_master_that_came_after_the_look(their):
    """The scripts ran elsewhere meanwhile: a mark now would make those masters again."""
    their.states = {"a2024.tif": "there", "b2025.tif": "gone", "a2026.tif": "unknown"}
    r = of4(their)
    assert their.written() == ["a2025.tif", "b2024.tif", "b2026.tif"] and (r["tag"]["done"], r["tag"]["late"]) == (3, 3) and r["word"] == "good"


def test_a_tiff_that_came_after_the_look_is_named(their, play):                                 # noqa: F811
    d = play.lib / "2025" / "x" / "_EXPORT" / "T"
    their.say(acts={"b2024.tif": "ok"})
    look(their.app, FOUR)
    (d / "new.tif").write_bytes(b"a tiff")
    (d / "made.tif").write_bytes(b"a tiff")
    their.states["made.tif"] = "there"
    by_folder(their.app)
    r = of4(their)
    assert r["tag"]["new"] == 1 and r["tag"]["done"] == 5 and "new.tif" not in their.written() and r["word"] == "good"


def test_nothing_left_of_it_starts_no_program(their):
    their.states = dict.fromkeys(ALL6, "there")
    r = of4(their)
    assert their.asked() == [] and their.written() == [] and r["word"] == "good" and r["tag"]["late"] == 6


def test_a_jpeg_and_a_tiff_that_nothing_reads(their, play):                                  # noqa: F811
    """web.jpg: in JPG_only, and in no list (his program leaves out those that have a TIFF)."""
    (play.lib / "2024" / "x" / "_EXPORT" / "T" / "web.jpg").write_bytes(b"a jpeg")
    their.states.update({"a2024.tif": "gone", "web.jpg": "gone"})
    look(their.app, FOUR)
    x = tag(their.app)["by"]["MASTERS"]
    assert (tag(their.app)["loose"], x["other"], x["n"]["write"]) == (1, 1, 5)
    of4(their)
    assert "a2024.tif" not in their.written() and len(their.written()) == 5 and not any("web.jpg" in p for a in their.asked() for p in [Path(a[2]).read_text("utf-8")])


def jpegs(their, *names):
    for n in names:
        (their.play.lib / n[1:5] / "x" / "_EXPORT" / "T" / n).write_bytes(b"a jpeg")


def marked(their):
    return sorted(f.name for f in their.play.lib.rglob("*.jpg") if f.read_bytes().endswith(b"#"))


J3 = ("j2024.jpg", "j2025.jpg", "j2026.jpg")


def test_jpegs_before_they_are_packed(their, play, monkeypatch):                              # noqa: F811
    jpegs(their, *J3)
    look(their.app, FOUR)
    t = tag(their.app)
    assert t["steps"] == ["MASTERS", "JPEG"] and [t["by"][n]["n"]["write"] for n in t["steps"]] == [6, 3] and t["by"]["JPEG"]["file"] == "jpeg" and t["loose"] == 0
    done = []
    monkeypatch.setattr(routine.Step, "run", lambda s, run=routine.Step.run: (done.append((s.name, len(their.written()), len(marked(their)))), run(s))[1])
    r = of4(their)
    assert done[:3] == [("MASTERS", 6, 0), ("SRGB", 6, 0), ("JPEG", 6, 3)] and r["word"] == "good" and (r["tag"]["done"], r["tag"]["jpegs"]) == (9, 3)      # each kind right before the step that reads it
    assert next(x for x in memory.public()["runs"] if x["task"] == tagging.NAME)["tag"]["jpegs"] == 3


def test_jpegs_folder_by_folder_and_in_a_moved_order(their, play, monkeypatch):               # noqa: F811
    jpegs(their, *J3)
    look(their.app, FOUR)
    move(their.app, "JPEG", "MASTERS", "SRGB", "OTHER")
    by_folder(their.app)
    places_as(their.app, "2025", "2024", "2026")
    done = []
    monkeypatch.setattr(routine.Step, "run", lambda s, run=routine.Step.run: (done.append((s.name, len(their.written()), marked(their))), run(s))[1])
    assert of4(their)["tag"]["done"] == 9
    assert [x for x in done if x[0] in ("JPEG", "MASTERS")] == [("JPEG", 0, ["j2025.jpg"]), ("MASTERS", 2, ["j2025.jpg"]), ("JPEG", 2, ["j2024.jpg", "j2025.jpg"]), ("MASTERS", 4, ["j2024.jpg", "j2025.jpg"]),
                                                                ("JPEG", 4, list(J3)), ("MASTERS", 6, list(J3))]


@pytest.mark.parametrize("again", [False, True])
def test_a_jpeg_that_has_its_jxl_is_never_written(their, play, again):                        # noqa: F811
    """At the look, and when the JXL came after it; also with the option on."""
    their.app.call("origin", {"do": "options", "again": again})
    jpegs(their, *J3, "k2024.jpg", "l2024.jpg")
    their.states.update({"j2024.jpg": "there", "j2025.jpg": "again", "k2024.jpg": "unknown"})
    look(their.app, FOUR)
    assert {k: v for k, v in tag(their.app)["by"]["JPEG"]["n"].items() if v} == {"write": 2, "there": 2, "unknown": 1}
    their.states["j2026.jpg"] = "again"
    r = of4(their)
    assert marked(their) == ["l2024.jpg"] and r["tag"]["late"] == 1 and r["word"] == "good"


def test_only_the_jpegs(their, play):                                                          # noqa: F811
    jpegs(their, *J3)
    look(their.app, FOUR)
    r = of4(their, names=("JPEG",))
    assert marked(their) == list(J3) and their.written() == [] and r["tag"]["n"] == 3
    t = tag(their.app)                                                                          # the look at MASTERS still holds
    assert t["by"]["MASTERS"]["n"]["write"] == 6 and t["by"]["JPEG"]["n"]["write"] == 0 and t["mark"]
    of4(their)
    assert their.written() == sorted(ALL6) and len(their.asked()) == 2


def test_his_program_writes_the_list_anew(their, play, monkeypatch):                            # noqa: F811
    """The list has another line for the same JPEG at the press (a photo beside it has its TIFF now),
    one is read that no look has shown there, and one is read no more."""
    jpegs(their, *J3, "k2024.jpg", "l2024.jpg")
    their.states["k2024.jpg"] = "gone"
    look(their.app, FOUR)
    assert tag(their.app)["by"]["JPEG"]["n"]["write"] == 4 and tag(their.app)["loose"] == 1
    d = play.lib / "2024" / "x" / "_EXPORT" / "T"
    read, now = type(their.app.today).read, []

    def anew(t, folder=None):
        read(t, folder)
        if now:
            p = t.by_name("JPEG")
            one = lambda f: {**p["rows"][0], "src": str(f), "dst": str(d / "out"), "mode": 2}
            p["rows"] = [one(d / "j2024.jpg"), one(d / "k2024.jpg"), *p["rows"][1:]]
            p["whole"] = [[r["src"], r["dst"], r["mode"], {}] for r in p["rows"]]

    def states(tag_, r):
        out = {}
        for name in tag_.steps():
            for n, row in enumerate(their.app.today.by_name(name)["rows"], 1):
                src, end = Path(row["src"]), "*.jpg" if name == "JPEG" else "*.tif"
                for f in [src] if src.is_file() else src.rglob(end):
                    out.setdefault(tagging.norm(f), {"s": "none", "by": [], "paths": [str(f)]})["by"].append([name, n, "none"])
        return tagging.States(out, {})
    monkeypatch.setattr(tagging.Tag, "states", states)
    monkeypatch.setattr(type(their.app.today), "read", anew)
    # (what is asked right before the step is what counts, so only that is done here)
    job = tagging.Job(their.app.today.tag.program(), their.app.today.tag.rows(["JPEG"]))
    now.append(1)
    their.app.today.read()

    class R:
        folder, stopping, at, crew, tag_docs, tagged, asks = their.app.today.folder, False, time.time(), None, {}, None, None
        tag, _dirty, _tell, _world, note_now = job, routine.threading.Event(), staticmethod(lambda *a: None), staticmethod(lambda: None), staticmethod(lambda: None)
    s = {"name": "JPEG", "state": ""}
    assert their.app.today.tag.write(R, s, their.app.today.by_name("JPEG"), None) == (True, None)
    assert marked(their) == list(J3) and [Path(k).name for k in job.new] == ["k2024.jpg"] and "l2024.jpg" not in marked(their)


def test_his_program_found_no_jpeg(their, play):                                                # noqa: F811
    from test_gui_routine import FIRST, allow
    play.steps([{"preset": "MASTERS"}, {"preset": "JPEG", "first": FIRST}])
    their.app.today.read()
    allow(their.app)
    their.app.call("origin", {"do": "options", "trio": True})                                  # what was looked at before counts no more
    assert tag(their.app)["by"]["JPEG"]["why"] == "other"
    play.play(first=10, MASTERS={"rows": [["ok", 0, 0, 5, 0, 0]] * 3, "src": play.lists})
    look(their.app, ("MASTERS", "JPEG"))
    assert tag(their.app)["by"]["JPEG"]["why"] == "" and tag(their.app)["mark"]


def test_a_list_that_was_just_written_is_asked_anew(their, play, monkeypatch):                  # noqa: F811
    """In the look too: what the scripts said before his program wrote the list of JPEG says nothing of it."""
    from test_gui_routine import FIRST, allow
    play.steps([{"preset": "MASTERS"}, {"preset": "JPEG", "first": FIRST}])
    their.app.today.read()
    allow(their.app)
    jpegs(their, *J3)
    asked, states = [], tagging.Tag.states
    monkeypatch.setattr(tagging.Tag, "states", lambda t, r: (asked.append(r.steps[r.i]["name"]), states(t, r))[1])
    look(their.app, ("MASTERS", "JPEG"))
    assert asked == ["MASTERS", "JPEG"] and tag(their.app)["by"]["JPEG"]["n"]["write"] == 3


def test_a_step_that_is_off_is_not_waited_for(their, play):                                     # noqa: F811
    their.app.call("lines", {"set": [{"name": "JPEG", "keys": None, "on": False}]})
    assert tag(their.app)["steps"] == ["MASTERS"]


def test_no_folder_export(their, play):                                                      # noqa: F811
    for y in ("2024", "2025", "2026"):
        (play.lib / y / "x" / "_EXPORT").rename(play.lib / y / "x" / "OUT")
    look(their.app, FOUR)
    x = tag(their.app)["by"]["MASTERS"]
    assert x["all"] == 0 and tag(their.app)["mark"] == "" and not any(x["n"].values())


# --- its answers

@pytest.mark.parametrize("k", [{"exit": {"apply": 2}, "error": "another photo-origin-tag --apply is running"}, {"exit": {"apply": 3}}, {"exit": {"apply": 4}}, {"mute": True}, {"cut": 1}, {"exit": {"apply": 0}, "fail": ["a2024.tif"]}])
def test_whatever_is_not_its_own_end_stops_before_the_masters(their, play, k):               # noqa: F811
    their.say(**k)
    r = of4(their)
    assert r["over"]["key"] == "over.tag_ended" and r["over"]["step"] == "MASTERS" and play.started == [] and r["word"] == "over" and not r["asks"], r
    if "error" in k:
        assert "another" in r["over"]["what"]
    last = lambda: next(x for x in memory.public()["runs"] if x["task"] == "MASTERS")
    until(lambda: last()["state"] == "not_run", 10)                                           # (written down right after the end)
    assert last()["over"]["key"] == "over.tag_ended"


def test_the_window_dies_while_it_writes(their, play, tmp_path):                                 # noqa: F811
    """What the next window finds in the notes of one that is gone, and in History."""
    their.say(wait=1.0)
    of4(their, wait=False)
    until(lambda: their.writing >= 1)
    r = their.app.today.routine
    left = r.notes("running")
    their.app.call("routine", {"do": "stop_now"})
    until(lambda: not their.app.today.busy, 30)
    routine.write_notes(left)
    from test_gui_lines import again
    b = again(play)
    try:
        until(lambda: b.today.cut)
        assert b.today.public()["cut"]["name"] == tagging.NAME
        assert next(x for x in memory.public()["runs"] if x["state"] == "cut")["task"] == tagging.NAME
    finally:
        b.close()


@pytest.mark.parametrize("answer", ["go", "stop"])
def test_some_could_not_be_written(their, play, answer):                                      # noqa: F811
    their.say(fail=["a2025.tif"])
    r = of4(their)
    assert r["asks"]["n"] == 1 and r["asks"]["items"][0]["code"] == "open_elsewhere" and play.started == [] and r["phase"] == "asks" and their.app.today.busy
    their.app.call("routine", {"do": "tag_go" if answer == "go" else "stop"})
    until(lambda: not their.app.today.busy)
    r = their.app.today.public()["routine"]
    assert play.started == (list(FOUR) if answer == "go" else []) and r["word"] == ("look" if answer == "go" else "stopped") and r["tag"]["failed"] == 1 and not r["asks"]
    wait = memory.public()["wait"]
    assert [w["name"] for w in wait] == ["a2025.tif"] and wait[0]["key"] == "tag.c.open_elsewhere"
    their.say()                                                                              # and later it can be written: solved
    look(their.app, FOUR)
    of4(their)
    assert "a2025.tif" in their.written() and not memory.public()["wait"]


def test_a_tiff_that_changed_after_the_look_is_never_written(their, play):                    # noqa: F811
    f = next(play.lib.rglob("a2024.tif"))
    f.write_bytes(b"edited meanwhile")
    r = of4(their)
    assert [i["code"] for i in r["asks"]["items"]] == ["changed"] and f.read_bytes() == b"edited meanwhile"
    their.app.call("routine", {"do": "tag_go"})
    until(lambda: not their.app.today.busy)
    assert play.started == list(FOUR) and their.written() == sorted(set(ALL6) - {"a2024.tif"})


@pytest.mark.parametrize("k,why", [({"exit": {"look": 2}, "error": "not found: x"}, "not found: x"), ({"can": False}, "no tifffile"), ({"mute": True}, "")])
def test_a_look_that_came_to_nothing(their, play, k, why):                                    # noqa: F811
    their.say(**k)
    look(their.app, FOUR)
    x = tag(their.app)["by"]["MASTERS"]
    assert x["why"] == "failed" and why in x["say"] and x["say"] and tag(their.app)["mark"] == "" and play.started == [f"{n} dry" for n in FOUR]
    assert of4(their)["word"] == "good" and their.asked() == []


# --- in which order

def test_folder_by_folder(their, play, monkeypatch):                                          # noqa: F811
    by_folder(their.app)
    places_as(their.app, "2025", "2024", "2026")
    done = []
    monkeypatch.setattr(routine.Step, "run", lambda s, run=routine.Step.run: (done.append((s.name, their.written())), run(s))[1])
    r = of4(their)
    assert r["word"] == "good" and r["tag"]["done"] == 6 and len(their.asked()) == 3
    at = [w for n, w in done if n == "MASTERS"]
    assert [sorted({x[1:5] for x in w}) for w in at] == [["2025"], ["2024", "2025"], ["2024", "2025", "2026"]]      # each folder right before its masters
    assert len([x for x in memory.public()["runs"] if x["task"] == tagging.NAME]) == 1


def test_in_a_moved_order(their, play, monkeypatch):                                          # noqa: F811
    move(their.app, "JPEG", "MASTERS", "SRGB", "OTHER")
    done = []
    monkeypatch.setattr(routine.Step, "run", lambda s, run=routine.Step.run: (done.append((s.name, len(their.written()))), run(s))[1])
    assert of4(their)["word"] == "good" and done == [("JPEG", 0), ("MASTERS", 6), ("SRGB", 6), ("OTHER", 6)]


def test_two_steps_that_read_tiffs(their, play, monkeypatch):                                  # noqa: F811
    play.also = ("JPEG",)
    their.app.today.read()
    look(their.app, FOUR)
    t = tag(their.app)
    assert t["steps"] == ["MASTERS", "JPEG"] and t["by"]["MASTERS"]["n"]["write"] == t["by"]["JPEG"]["n"]["write"] == offer(their.app, FOUR)["tiffs"] == 6      # each step alone, and both together
    r = of4(their)
    assert r["tag"]["done"] == 6 and len(their.asked()) == 1 and len(their.asked(False)) == 2     # each TIFF once, before the first that reads it


@pytest.mark.parametrize("names", [("MASTERS",), ("JPEG",), ("MASTERS", "JPEG"), ("SRGB", "JPEG"), FOUR])
def test_the_question_says_exactly_what_is_written(their, play, names):                        # noqa: F811
    """MASTERS reads all six TIFFs; JPEG reads TIFFs here too, four of the same ones."""
    play.also = ("JPEG",)
    play.src["JPEG"] = play.lists[1:]
    play.play(**{n: {"rows": [["ok", 0, 0, 5, 0, 0]] * len(play.src[n]), "src": play.src[n]} for n in FOUR})
    their.app.today.read()
    look(their.app, FOUR)
    says = offer(their.app, names)
    assert says["tiffs"] == (6 if "MASTERS" in names else 4) and says["n"]["write"] == says["tiffs"] and sum(says["kinds"].values()) == says["tiffs"]
    r = of4(their, names=names)
    assert len(their.written()) == r["tag"]["n"] == r["tag"]["done"] == says["tiffs"]


def test_a_word_for_other_steps_is_refused(their, play):                                        # noqa: F811
    play.also = ("JPEG",)
    play.src["JPEG"] = play.lists[1:]
    their.app.today.read()
    look(their.app, FOUR)
    s = their.app.today.public()
    with pytest.raises(server.Problem) as e:
        their.app.call("routine", {"steps": {p["name"]: p["of"] for p in s["presets"] if p["name"] == "JPEG"}, "tag": offer(their.app, FOUR)["mark"]})
    assert e.value.key == "today.tag_other" and their.written() == []


def test_the_users_program_is_not_asked_twice(their, play):                                     # noqa: F811
    """Its second start would find nothing new, and the marks were written for the list of the first."""
    from test_gui_routine import FIRST, allow
    (play.folder / "list_them.py").write_text("import os, sys\nf = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'asked')\nn = os.path.getsize(f) if os.path.exists(f) else 0\nopen(f, 'a').write('x')\n"
                                              "print('new', n)\nsys.exit(0 if n in (0, 1) else 10)\n", "utf-8")
    play.steps([{"preset": "MASTERS", "first": FIRST}, {"preset": "SRGB"}])
    their.app.today.read()
    allow(their.app)
    look(their.app, ("MASTERS", "SRGB"))
    play.begin()
    r = of4(their, names=("MASTERS", "SRGB"))
    assert play.started == ["MASTERS", "SRGB"] and r["tag"]["done"] == 6 and (play.folder / "asked").stat().st_size == 2, r


def test_who_cannot_be_asked_is_named(their):
    """A step keeps all the files of its kind from being written, a preset that is none does not."""
    their.bad = {"OLD": ["tiff", "away", "Q:"], "OTHER": ["jpeg", "list", "x.csv"]}
    look(their.app, FOUR)
    t = tag(their.app)
    assert t["bad"] == [["OLD", "away", "Q:", False, "tiff"], ["OTHER", "list", "x.csv", True, "jpeg"]] and t["by"]["MASTERS"]["n"]["write"] == 6 and t["mark"]
    their.bad["OTHER"][0] = "tiff"                                                            # a step that reads TIFFs; and so it is at the press, too
    r = of4(their)
    assert r["tag"]["late"] == 6 and their.written() == []
    look(their.app, FOUR)
    t = tag(their.app)
    assert t["mark"] == "" and t["by"]["MASTERS"]["n"]["unknown"] == 6
    their.bad["OTHER"][1] = "jxls"                                                            # of some of its files only: the scripts say which
    look(their.app, FOUR)
    assert tag(their.app)["by"]["MASTERS"]["n"]["write"] == 6
    their.bad, their.states = {"OTHER": ["tiff", "away", "Q:"]}, {"a2024.tif": "there"}        # the drive with its photos is away: the same; and what has its JXL has it all the same
    their.app.call("origin", {"do": "options", "again": True})
    look(their.app, FOUR)
    t = tag(their.app)
    assert t["mark"] == "" and numbers(their.app) == {"there": 1, "unknown": 5} and t["bad"] == [["OTHER", "away", "Q:", True, "tiff"]]


def test_only_the_steps_that_run(their, play):                                                 # noqa: F811
    assert of4(their, names=("SRGB",))["word"] == "good" and their.asked() == []
    assert tag(their.app)["mark"]                                                              # still good
    assert of4(their, names=("MASTERS",))["word"] == "good" and len(their.written()) == 6


def test_a_folder_that_is_off(their, play):                                                    # noqa: F811
    old = tag(their.app)["mark"]
    switch(their.app, "MASTERS", "2025")
    assert numbers(their.app) == {"write": 4} and tag(their.app)["mark"] not in ("", old)
    of4(their)
    assert their.written() == sorted(n for n in ALL6 if "2025" not in n)


def test_a_yes_to_something_else(their, play):                                                 # noqa: F811
    s = their.app.today.public()
    b = {"steps": {p["name"]: p["of"] for p in s["presets"]}, "tag": s["tag"]["mark"]}
    their.states["a2024.tif"] = "there"
    look(their.app, FOUR)                                                                      # another window looked again
    play.begin()
    with pytest.raises(server.Problem) as e:
        their.app.call("routine", b)
    assert e.value.key == "today.tag_other" and not their.app.today.busy and play.started == [] and their.asked() == []
    with pytest.raises((ValueError, server.Problem)):
        their.app.call("routine", {**b, "tag": 1})


# --- stopped, killed, and somebody else

@pytest.mark.parametrize("how", ["stop", "stop_now"])
def test_stopped_while_it_writes(their, play, how):                                            # noqa: F811
    their.say(wait=1.0)
    of4(their, wait=False)
    until(lambda: their.writing >= 2)
    c = their.app.today.routine.child
    for do in ("stop", "stop_now")[:1 + (how == "stop_now")]:
        their.app.call("routine", {"do": do})
    until(lambda: not their.app.today.busy, 30)
    r = their.app.today.public()["routine"]
    assert r["word"] == "stopped" and play.started == [] and 1 <= len(their.written()) < 6 and c.job.running() == 0, r
    n = len(their.written())
    assert how == "stop_now" or r["tag"]["done"] == n
    their.say()
    look(their.app, FOUR)
    r = of4(their)
    assert len(their.written()) == 6 and r["word"] == "good"


def test_a_look_is_simply_ended(their, play):                                                  # noqa: F811
    was = tagging.file().read_bytes()
    monkey = FAKE.replace("code, items = 0, []", "time.sleep(20)\ncode, items = 0, []")
    their.file.write_text(monkey, "utf-8")
    their.app.call("origin", {"do": "allow", "sha": their.app.call("origin", {})["sha"]})
    their.app.call("look", {"names": list(FOUR)})
    until(lambda: their.app.today.routine and their.app.today.routine.phase == "tag" and their.app.today.routine.child)
    their.app.call("look", {"do": "stop"})
    until(lambda: not their.app.today.busy, 15)
    assert tagging.file().read_bytes() == was


def test_the_users_own_run_of_it(their, play, tmp_path):                                       # noqa: F811
    """Its lock lies beside the file that was named, not only in the jxl-photo folder."""
    import msvcrt
    d = their.home / "Logs"
    d.mkdir()
    with open(d / "photo_origin_tag.lock", "w+b") as f:
        f.seek(1 << 20)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        r = of4(their)
        assert r["over"]["key"] == "over.tag" and play.started == [] and their.asked() == []
    assert not others.tag_running(their.app.today.folder)


@pytest.mark.parametrize("text", ["{ half", "[]", '{"schema": 2, "folders": {}}', None])
def test_a_kept_look_that_nobody_can_read_is_none(their, text):
    f = tagging.file()
    if text is None:
        d = json.loads(f.read_text("utf-8"))
        for here in d["folders"].values():
            here["MASTERS"]["items"] = [{"path": 3}]
        text = json.dumps(d)
    f.write_text(text, "utf-8")
    t = tag(their.app)
    assert t["by"]["MASTERS"]["why"] == "never" and t["mark"] == ""
    look(their.app, FOUR)
    assert tag(their.app)["mark"]


def test_what_was_kept_is_known_to_the_next_window(their, play):                                # noqa: F811
    from test_gui_lines import again
    mark = tag(their.app)["mark"]
    b = again(play)
    try:
        assert tag(b)["mark"] == mark
    finally:
        b.close()


def test_all_words_are_there():
    words, text = parts.words(), "".join((ROOT / "gui" / f).read_text("utf-8") for f in ("tagging.py", "origin.py", "routine.py", "web/tag.js", "web/programs.js"))
    want = {k for k in re.findall(r"[\"'`]((?:tag|over)\.[a-z_.]+)[\"'`]", text) if k[-1] not in "._"} | {f"tag.c.{c}" for c in tagging.CODES} | {f"tag.why.{w}" for w in ("never", "old", "other", "failed")} | {f"tag.bad.{k}" for k in ("list", "away", "jxls", "plan")} | {f"tag.past.{k}" for k in ("away", "away_by", "other", "other_by", "unread", "unread_by", "gone", "gone_by", "less", "less_by", "work", "lost", "broken")} | \
        {f"tag.n.{k}" for k in ("there", "unknown", "ok", "rewrites", "jpeg", "other", "leftovers", "undecided", "alone", "failed", "folders")} | {"today.tag_other"}
    assert not [k for k in want if not {"en", "pt"} <= set(words.get(k, ()))]
    # Every sentence of the question that says so ends with it, so that the page can leave it away.
    for lang in ("en", "pt"):
        end = words["tag.only_read"][lang]
        assert all(w[lang].endswith(end) for k, w in words.items() if k.startswith(("go.replaces", "today.replaces", "mk.all_new", "mk.some_filled")) and not (".by" in k or "_by" in k) and end[:-1] in w[lang])
    assert all(w["en"].endswith("only read.") for k, w in words.items() if re.fullmatch(r"go\.replaces(_n|_none|_least|_never)?(\.one)?", k))


@with_it
def test_the_codes_are_those_of_the_program():
    text = (THEIR.parent / "README.md").read_text("utf-8")
    at = text.index("- `code`: the reason in one fixed word")
    named = set(re.findall(r"`([a-z_0-9]+)`", text[at:text.index("- `comment`, `relation_add`", at)])) - {"code", "review", "refuse", "skip", "error", "write"}
    assert named - set(tagging.CODES) == {"folder"}                                              # which has a list of its own


# --- the real program, killed at any moment ------------------------------------------------------------------------------------

@needs
@with_it
def test_killed_at_any_moment_each_tiff_is_whole(mine, kit, tmp_path):                          # noqa: F811
    """As the window starts it, and ended from outside after a while that grows. After
    each: every TIFF is the old one or the new one, at most one passing file lies beside
    them, and the next write clears it."""
    import numpy as np
    d = kit.lib / "2024" / "Kyoto [final]"
    noise = np.random.default_rng(1).integers(0, 65535, (1500, 2000, 3), np.uint16)
    for i in range(5):
        tifffile.imwrite(d / "_EXPORT" / "TIFF16" / f"n{i}.tif", np.roll(noise, i), photometric="rgb", software="Capture One")
        (d / f"n{i}.nef").write_bytes(b"raw")
    all_, prog = exports(kit), mine.today.tag.program()
    was, old = {f: inside(f) for f in all_}, {f: hashlib.sha256(f.read_bytes()).hexdigest() for f in all_}
    look(mine, ("MASTERS",))
    rows = mine.today.tag.offer()["rows"]
    assert len(rows) == 8
    from gui import stopping
    ended = left_ = 0
    passing = lambda: {f for f in kit.lib.rglob("*") if ".tmp" in f.name}
    for n in range(14):
        there = passing()
        w = routine.new_folder(routine.runs_dir(), "origin")
        (w / "plan.json").write_text(json.dumps({**mine.today.tag._header(rows), "items": [{k: v for k, v in x.items() if k not in ("s", "lines")} for x in rows.values()]}), "utf-8")
        soft = stopping.Stop()
        c = engine.Child(origin.command(prog, origin.write_words(w)), env={**origin.env(), stopping.NAME: soft.name}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        marked = lambda: sum(hashlib.sha256(f.read_bytes()).hexdigest() != old[f] for f in all_)
        until(lambda: c.p.poll() is not None or passing() - there, 120)                           # it writes a TIFF now, or is through
        time.sleep(0.12 * n)
        soft.set() if n % 3 == 2 else c.kill()                                                  # every third time as "Stop" does
        c.p.wait(120)
        ended += c.p.returncode == 3 or not (w / "done.json").exists()
        soft.close()
        until(lambda: c.job.running() == 0, 30)
        c.done()
        tmp = passing()
        assert len(tmp) <= (n % 3 != 2) and (n % 3 != 2 or c.p.returncode in (0, 3)), (n, tmp)       # after "Stop" none
        left_ += len(tmp)
        for f in all_:
            now = hashlib.sha256(f.read_bytes()).hexdigest()
            assert now == old[f] or inside(f) == was[f] and said(f).startswith("Source: "), (n, f)
        if marked() == len(all_):
            break
    assert ended >= 3 and left_ >= 1, (ended, left_)
    look(mine, ("MASTERS",))
    r = press(mine, ("MASTERS",))
    assert r["word"] == "good" and all(map(said, all_)) and not passing(), r
    assert {f: inside(f) for f in all_} == was


@needs
@with_it
def test_folder_by_folder_with_the_real_ones(mine, kit):                                         # noqa: F811
    by_folder(mine)
    places_as(mine, "2025", "2024")
    look(mine, TWO)
    r = press(mine)
    assert r["word"] == "good" and r["tour"] and r["tag"]["done"] == 3 and len(jxls(kit)) == 6 and all(map(said, exports(kit))), r
    same_but_for_the_mark(mine, kit)
    made = jxls(kit)
    look(mine, TWO)
    r = press(mine)                                                                              # the marks of the second folder did not spoil the first
    assert r["word"] == "good" and jxls(kit) == made and not any(s["result"]["total"]["todo"] for s in r["steps"])


@needs
@with_it
@pytest.mark.skipif(not EXE.exists(), reason="not built")
def test_in_the_built_program(mine, kit):                                                       # noqa: F811
    """There it runs with the program's own Python: a look, then the write."""
    o, d = mine.today.tag.program(), routine.new_folder(routine.runs_dir(), "origin")
    run = lambda words: subprocess.run([str(EXE), "--child", "first", "--origin", o["path"], o["sha"], *words], env=origin.env(), stdin=subprocess.DEVNULL, capture_output=True, timeout=300)
    assert run(origin.look_words(d, [kit.lib])).returncode == 0
    doc = json.loads((d / "look.json").read_text("utf-8"))
    assert doc["can_write"] and [i["action"] for i in doc["items"]] == ["write"] * 3
    (d / "plan.json").write_text(json.dumps(doc), "utf-8")
    assert run(["--apply", str(kit.lib)]).returncode == 2 and not any(map(said, exports(kit)))
    assert run(origin.write_words(d)).returncode == 0 and all(map(said, exports(kit)))
    same_but_for_the_mark(mine, kit)


# --- JPEGs with the real scripts: marked, then packed --------------------------------------------------------------------------

def outside_exif(f):
    """Every byte of a JPEG but its Exif segment: the picture, XMP, ICC, MPF, and all that lies behind the picture."""
    b, out, i = f.read_bytes(), bytearray(b"\xff\xd8"), 2
    assert b[:2] == b"\xff\xd8"
    while b[i + 1] != 0xDA:
        n = 2 + int.from_bytes(b[i + 2:i + 4], "big")
        if not (b[i + 1] == 0xE1 and b[i + 4:i + 10] == b"Exif\0\0"):
            out += b[i:i + n]
        i += n
    return hashlib.sha256(bytes(out) + b[i:]).hexdigest()


# What a JPEG without any Exif gets with its first tag, for the format asks for these (README of the program).
FOUR_NEW = {"IFD0:XResolution", "IFD0:YResolution", "IFD0:ResolutionUnit", "IFD0:YCbCrPositioning"}


def of_jpeg(f, bare=False):
    """(those bytes, every tag but the mark and the places of things in the file). bare: it had no Exif before."""
    some = {k: v for k, v in every_tag(f).items() if not k.startswith("IFD0:XPComment") and k != "SourceFile" and k.split(":")[-1] not in ("ThumbnailOffset", "MPImageStart")}
    if bare:
        assert {k for k in some if k.startswith(("IFD0:", "ExifIFD:"))} <= FOUR_NEW, some
        some = {k.replace("JFIF:Copy1:", "JFIF:"): v for k, v in some.items() if k not in FOUR_NEW}      # (ExifTool counts the JFIF's own as the second ones now)
    return outside_exif(f), some


def jpegs_as_before(a):
    return {f: of_jpeg(f, f.name == "bare.jpg") for f in a.jpegs} == a.old


def back(jxl, tmp):
    """The JPEG that this JXL gives back, by djxl and not by the scripts."""
    a, b = tmp / "one.jxl", tmp / "one.jpg"
    shutil.copy(jxl, a)
    b.unlink(missing_ok=True)
    subprocess.run([paths.tool("djxl"), str(a), str(b)], check=True, capture_output=True)
    return b.read_bytes()


def packed_right(f, tmp):
    """Its JXL gives back exactly the JPEG there is, and the line of the scripts is that JPEG's."""
    out = next(p for p in f.parents if p.name == "JPG_only").parent / "JXL_jpeg"
    jxl = out / (f.stem + ".jxl")
    sums_ = {ln.split(None, 1)[1].strip().lstrip("*").lower(): ln.split(None, 1)[0].lower() for ln in (out / "checksums.md5").read_text("utf-8", "replace").splitlines() if len(ln.split(None, 1)) == 2}
    return back(jxl, tmp) == f.read_bytes() and hashlib.md5(f.read_bytes()).hexdigest() in {v for k, v in sums_.items() if k.startswith(f.name.lower()) or k.startswith(f.stem.lower())}


JSTEPS = ("MASTERS", "JPEG")


@pytest.fixture
def packs(mine, kit):                                # noqa: F811
    """The steps MASTERS and JPEG, whose list his program writes, a line for each photo, all into one
    folder. Five JPEGs with what phones and cameras leave in them: an orientation, an ICC profile,
    XMP, a second picture (MPF) and bytes behind the end; one of them in a folder below, one bare."""
    from PIL import Image, ImageCms
    base = kit.lib / "2024" / "Kyoto [final]"
    d = base / "_EXPORT" / "JPG_only"
    steps = json.loads((kit.folder / "today_steps.json").read_text("utf-8"))
    steps["steps"] = [{"preset": "MASTERS"}, {"preset": "JPEG", "first": {"program": "pick.py", "word": "jpeg", "nothing": 10}}]
    (kit.folder / "today_steps.json").write_text(json.dumps(steps), "utf-8")
    pick = (kit.folder / "pick.py").read_text("utf-8")
    old = "[(os.path.join(e, src, f), os.path.join(e, out), 2, (\"jpeg2jxl\", \"jxl2jxl\")[word == \"mobile\"]) for f in sorted(os.listdir(os.path.join(e, src))) if f.endswith((\".jpg\", \".jxl\"))]"
    assert old in pick
    (kit.folder / "pick.py").write_text(pick.replace(old, "[(os.path.join(p, f), os.path.join(e, out), 2, \"jpeg2jxl\") for p, _, fs in sorted(os.walk(os.path.join(e, src))) for f in sorted(fs) if f.endswith(\".jpg\")]"), "utf-8")
    (d / "AdobeRGB 写真").mkdir()
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    im = Image.open(d / "j1.jpg")
    im.save(d / "j1.jpg", quality=93, icc_profile=icc)
    im.save(d / "AdobeRGB 写真" / "j3.jpg", quality=90, icc_profile=icc)
    im.save(d / "j2.jpg", format="MPO", save_all=True, append_images=[im.resize((40, 30))], quality=92)
    im.save(d / "bare.jpg", quality=88)
    for f in (d / "j0.jpg", d / "j1.jpg", d / "j2.jpg", d / "AdobeRGB 写真" / "j3.jpg"):
        et("-q", "-overwrite_original", "-m", "-Make=Phone", "-Model=京都", "-Orientation#=6", "-ExifIFD:ISO=200", "-GPSLatitude=35", "-XMP-dc:Subject=京都", "-XMP-xmp:Rating=3", "-IPTC:Keywords=k", f)
    for f in (d / "j1.jpg", d / "j2.jpg"):
        with open(f, "ab") as t:
            t.write(b"\0\0SEFH a phone's own end" * 40 + b"SEFT")
    for n in ("j0.raf", "j1.nef", "j3.raf", "bare.raf"):
        (base / n).write_bytes(b"raw")
    im.save(base / "j2.jpg", icc_profile=icc)                                                    # that one was made from a JPEG
    subprocess.run([sys.executable, str(kit.folder / "pick.py"), "jpeg"], check=True, capture_output=True)
    mine.today.read()
    from test_gui_routine import allow
    allow(mine)
    mine.jpegs = sorted(d.rglob("*.jpg"))
    mine.old = {f: of_jpeg(f, f.name == "bare.jpg") for f in mine.jpegs}
    assert len(mine.jpegs) == 5
    return mine


@needs
@with_it
def test_jpegs_marked_then_packed_and_once_more(packs, kit, tmp_path):                          # noqa: F811
    was = {f: f.read_bytes() for f in packs.jpegs}
    look(packs, JSTEPS)
    t = tag(packs)
    assert (t["by"]["MASTERS"]["n"]["write"], t["by"]["JPEG"]["n"]["write"], t["loose"]) == (3, 5, 0) and {f: f.read_bytes() for f in packs.jpegs} == was, t
    r = press(packs, JSTEPS)
    assert r["word"] == "good" and (r["tag"]["done"], r["tag"]["jpegs"]) == (8, 5) and [s["result"]["total"]["todo"] for s in r["steps"]] == [3, 5], r
    assert [said(f) for f in packs.jpegs] == ["Source: RAW"] * 4 + ["Source: JPEG, sRGB built-in"] or {said(f).split(",")[0] for f in packs.jpegs} == {"Source: RAW", "Source: JPEG"}
    assert jpegs_as_before(packs) and all(packed_right(f, tmp_path) for f in packs.jpegs)
    same_but_for_the_mark(packs, kit)
    # Twice in a row: nothing is written, nothing is made, nothing stands there as an error. Also with the option on.
    made, now = jxls(kit), {f: f.read_bytes() for f in packs.jpegs}
    packs.call("origin", {"do": "options", "again": True})
    look(packs, JSTEPS)
    assert tag(packs)["mark"] == "" and tag(packs)["by"]["JPEG"]["ok"] == 5
    r = press(packs, JSTEPS)
    assert r["word"] == "good" and r["tag"] is None and [s["result"]["total"]["todo"] for s in r["steps"]] == [0, 0] and not memory.public()["wait"], r
    assert jxls(kit) == made and {f: f.read_bytes() for f in packs.jpegs} == now and all(packed_right(f, tmp_path) for f in packs.jpegs)


@needs
@with_it
def test_a_packed_jpeg_is_never_marked(packs, kit, tmp_path):                                    # noqa: F811
    """Packed without the mark first: flat in JXL_jpeg, also the one of the folder below, where the
    program itself does not look for it. Then one is exported again: it is refused as ever, and not marked."""
    look(packs, JSTEPS)
    assert press(packs, JSTEPS, yes=False)["word"] == "good"
    packs.call("origin", {"do": "options", "again": True})
    look(packs, JSTEPS)
    t = tag(packs)
    assert t["by"]["JPEG"]["n"]["there"] == 5 and t["by"]["JPEG"]["n"]["write"] == t["by"]["JPEG"]["n"]["redo"] == 0 and t["by"]["MASTERS"]["n"]["redo"] == 3, t
    alone = {Path(x["path"]).name: x["action"] for x in packs.today.tag.looks()["JPEG"]["items"]}
    assert alone == {"bare.jpg": "refuse", "j0.jpg": "refuse", "j1.jpg": "refuse", "j2.jpg": "refuse", "j3.jpg": "write" if packs.today.tag.program()["version"] == "0.9.0" else "refuse"}      # by itself 0.9.0 would mark the one of the folder below
    f, now = packs.jpegs[0], {f: f.read_bytes() for f in packs.jpegs}
    r = press(packs, JSTEPS)
    assert r["word"] == "good" and (r["tag"]["done"], r["tag"]["jpegs"]) == (3, 0) and {f: f.read_bytes() for f in packs.jpegs} == now and all(packed_right(f, tmp_path) for f in packs.jpegs)
    os.utime(f, (time.time() + 5,) * 2)
    look(packs, JSTEPS)
    assert tag(packs)["by"]["JPEG"]["n"]["there"] == 5


@needs
@with_it
@pytest.mark.parametrize("how", ["between", "packing"])
def test_killed_between_marking_and_packing(packs, kit, tmp_path, monkeypatch, how):             # noqa: F811
    from PIL import Image
    import numpy as np
    noise = Image.fromarray(np.random.default_rng(1).integers(0, 255, (2400, 3600, 3), np.uint8))
    for f in packs.jpegs:                                                                      # large ones: they take a while
        noise.save(f, quality=95)
        et("-q", "-overwrite_original", "-Orientation#=6", "-XMP-dc:Subject=京都", f)
    packs.old = {f: of_jpeg(f) for f in packs.jpegs}
    look(packs, JSTEPS)
    run, made = routine.Step.run, lambda: [f for f in kit.lib.rglob("*") if f.parent.name == "JXL_jpeg" and ".jxl" in f.name]

    def cut(s):
        if s.name != "JPEG" or s.dry:
            return run(s)
        if how == "between":
            s.stop(now=True)                                                                   # the marks are written, and not one JPEG is packed
            packs.today.routine.stop(now=True)
        else:
            import threading

            def end():
                until(lambda: made() or s.state == "done", 200)
                packs.today.routine.stop(now=True)
            threading.Thread(target=end, daemon=True).start()
        return run(s)
    monkeypatch.setattr(routine.Step, "run", cut)
    r = press(packs, JSTEPS)
    assert r["word"] == "stopped" and r["tag"]["jpegs"] == 5 and all(map(said, packs.jpegs)) and len([f for f in made() if f.suffix == ".jxl"]) < 5 and bool(made()) == (how == "packing"), (made(), r)
    monkeypatch.setattr(routine.Step, "run", run)
    now = {f: f.read_bytes() for f in packs.jpegs}
    look(packs, JSTEPS)
    assert tag(packs)["mark"] == ""
    r = press(packs, JSTEPS)
    assert r["word"] == "good" and {f: f.read_bytes() for f in packs.jpegs} == now and all(packed_right(f, tmp_path) for f in packs.jpegs), r
    assert {f: of_jpeg(f) for f in packs.jpegs} == packs.old


# --- where the masters are, and by which way the TIFFs are named: with the real scripts --------------------------------------

def drive(letter, folder=None):
    """subst; taken away again in PowerShell, whatever happens."""
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", f"subst {letter}: '{folder}'" if folder else f"subst {letter}: /D"], check=True, capture_output=True)


class Two:
    """Masters that are up to date and carry no mark, of one step; then a second preset for the same TIFFs."""

    def __init__(self, a, kit, tmp):
        self.app, self.kit, self.tmp = a, kit, tmp

    def lay(self, masters, second=None, steps=("MASTERS", "SECOND"), **k):
        from test_gui_today import job, write_list
        for n, rows in (("MASTERS", masters), ("SECOND", second)):
            if rows:
                write_list(self.kit.folder / f"{n}.csv", [(s, d, m, "tiff2jxl", x, y) for s, d, m, x, y in rows])
                self.kit.presets[n] = job("tiff", "jxl", self.kit.folder / f"{n}.csv", "jxl_tiff_encoder", last_distance=0.1 if n == "MASTERS" else 1.0, **(k if n == "MASTERS" else {}))
        self.kit.presets = {n: p for n, p in self.kit.presets.items() if n in ("MASTERS", "SECOND")}
        self.kit.save()
        self.to(*steps)

    def to(self, *steps):
        (self.kit.folder / "today_steps.json").write_text(json.dumps({"schema": 1, "steps": [{"preset": n} for n in steps if n in self.kit.presets]}), "utf-8")
        self.app.today.read()
        self.app.today.settle()

    def made(self):
        look(self.app, ("MASTERS",))
        assert press(self.app, ("MASTERS",), yes=False)["word"] in ("good", "some")

    def nothing_for(self, *names):
        """No word is offered for these steps, and a press writes nothing. What the look said."""
        look(self.app, names)
        t = tag(self.app)
        assert not (offer(self.app, names) or {}).get("mark"), t
        was = {f: f.read_bytes() for f in exports(self.kit)}
        press(self.app, names)
        assert {f: f.read_bytes() for f in exports(self.kit)} == was
        return t


@pytest.fixture
def two(mine, kit, tmp_path):                        # noqa: F811
    return Two(mine, kit, tmp_path)


Y = ("2024", "2025")


@needs
@with_it
@pytest.mark.parametrize("how", ["list gone", "refused", "no step"])
def test_masters_of_a_preset_that_does_not_run(two, kit, how):                                   # noqa: F811
    two.lay([(kit.lib / y, "", 7, "TIFF16", "16B_JXL") for y in Y], [(kit.lib / y, "", 7, "TIFF16", "SECOND_JXL") for y in Y])
    two.made()
    f = kit.folder / "MASTERS.csv"
    if how == "list gone":
        f.rename(kit.folder / "MASTERS.bak")
    elif how == "refused":
        kit.presets["MASTERS"]["last_expert_flags"] = "--delete-source"
        kit.save()
    two.to(*(("SECOND",) if how == "no step" else ("MASTERS", "SECOND")))
    t = two.nothing_for("SECOND")
    assert t["by"]["SECOND"]["n"]["there"] == 3 and t["bad"] == ([["MASTERS", "list", "MASTERS.csv", True, "tiff"]] if how == "list gone" else []), t


@needs
@with_it
def test_the_drive_of_the_masters_is_away_or_another_one(two, kit, tmp_path):                    # noqa: F811
    disk, other = tmp_path / "disk", tmp_path / "other"
    disk.mkdir(), other.mkdir()
    letter = next(c for c in "RQPONM" if not os.path.exists(c + ":\\"))
    drive(letter, disk)
    try:
        two.lay([(kit.lib / y, f"{letter}:\\masters\\{y}", 2, "", "") for y in Y], [(kit.lib / y, "", 7, "TIFF16", "SECOND_JXL") for y in Y])
        two.made()
        old = {f: f.stat().st_mtime_ns for f in disk.rglob("*.jxl")}
        assert len(old) == 3
        drive(letter)
        assert two.nothing_for("SECOND")["by"]["SECOND"]["n"]["unknown"] == 3
        drive(letter, other)                         # the same letter, and an empty disk
        for f in kit.lib.rglob("SECOND_JXL/*.jxl"):  # (else these alone would keep the TIFFs)
            f.unlink()
        two.app.today.lines.pop("SECOND"), two.app.today.results.pop("SECOND")
        assert two.nothing_for("SECOND")["by"]["SECOND"]["n"]["unknown"] == 3
        drive(letter)
        drive(letter, disk)
        look(two.app, ("MASTERS",))
        press(two.app, ("MASTERS",), yes=False)
        assert {f: f.stat().st_mtime_ns for f in disk.rglob("*.jxl")} == old
    finally:
        if os.path.exists(letter + ":\\"):
            drive(letter)


@needs
def test_a_folder_of_jxls_that_cannot_be_reached(kit, tmp_path):                                  # noqa: F811
    """Asked of the scripts alone, so that nothing the window knows of these JXLs can help."""
    import _winapi

    from test_gui_today import write_list
    letter = next(c for c in "RQPONM" if not os.path.exists(c + ":\\"))
    (tmp_path / "gone").mkdir()
    _winapi.CreateJunction(str(tmp_path / "gone"), str(tmp_path / "leads nowhere"))
    (tmp_path / "gone").rmdir()

    def asked(src, dst):
        write_list(kit.folder / "m1.csv", [(src, dst, 2, "tiff2jxl", "", "")])
        out = subprocess.run([sys.executable, str(ROOT / "gui" / "masters_of.py"), str(kit.folder)], capture_output=True, env=paths.toolkit_env(paths.logs_dir(), str(kit.folder)))
        d = json.loads(out.stdout.decode("utf-8").splitlines()[-1])
        return sorted({x["s"] for x in d["files"].values()}), d["bad"]
    here = kit.lib / "2024"
    assert asked(here, tmp_path / "not made yet" / "deep") == (["none"], {})
    assert asked(here, f"{letter}:\\masters") == (["unknown"], {"MASTERS": ["tiff", "jxls", f"{letter}:"]})
    assert asked(here, tmp_path / "leads nowhere" / "x") == (["unknown"], {"MASTERS": ["tiff", "jxls", str(tmp_path / "leads nowhere" / "x")]})
    assert asked(f"{letter}:\\2024", tmp_path / "out") == ([], {"MASTERS": ["tiff", "away", f"{letter}:"]})
    assert asked(kit.lib / "2030", tmp_path / "out") == ([], {})                                  # a folder that is not there yet, on a drive that is


@needs
@with_it
@pytest.mark.parametrize("how", ["letters, one file", "letters", "junction", "share", "link"])
def test_the_same_tiff_by_another_way(two, kit, tmp_path, how):                                  # noqa: F811
    here, one = kit.lib / "2024", exports(kit)[0]
    src = {"letters, one file": str(one).upper(), "letters": str(here).upper(), "junction": str(tmp_path / "way"), "share": "\\\\localhost\\" + str(here).replace(":", "$", 1), "link": str(tmp_path / "links")}[how]
    if how == "junction":
        import _winapi
        _winapi.CreateJunction(str(here), src)
    elif how == "share" and not os.path.isdir(src):
        pytest.skip("no share here")
    elif how == "link":
        d = Path(src) / "x" / "_EXPORT" / "TIFF16"
        d.mkdir(parents=True)
        try:
            for f in exports(kit)[:2]:
                os.symlink(f, d / f.name)
        except OSError:
            pytest.skip("this account makes no links")
    row = (src, tmp_path / "out", 2, "", "") if how.endswith("one file") else (src, "", 7, "TIFF16", "SECOND_JXL")
    two.lay([(here, "", 7, "TIFF16", "16B_JXL")], [row])
    two.made()
    for names in (("SECOND",), ("MASTERS", "SECOND")):
        two.nothing_for(*names)
    # And nothing was made yet by either: one TIFF, one row, written once.
    for f in jxls(kit):
        (kit.lib / f).unlink()
    if how != "link":
        for f in list((tmp_path / "out").rglob("*.jxl")):
            f.unlink()
        two.app.today.lines.clear(), two.app.today.results.clear()
        if how.endswith("one file"):                 # (that folder is noted as having got one: what was taken out of it is "can't tell")
            jxl_places.file().write_text(json.dumps({"schema": 1, "lost": 0, "places": []}), "utf-8")
        look(two.app, ("MASTERS", "SECOND"))
        assert offer(two.app, ("MASTERS", "SECOND"))["tiffs"] == 2, tag(two.app)
        r = press(two.app, ("MASTERS", "SECOND"))
        assert r["tag"]["done"] == 2 and all(map(said, exports(kit)[:2])), r

"""photo-origin-tag in Sync, and what Convert has made (gui/converted.py): its usual way is a new
folder beside the photos, outside any place a mode leads to. A file whose JXL lies there is not
written. With the real scripts and real conversions; the entries of History that no window
writes any more, or that were cut, are laid by hand. The file that keeps these places, and
every state of one: test_gui_tagging_places.py."""
import json
import os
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

from gui import begun, convert, jxl_places, library, memory, paths, ways  # noqa: E402
from test_gui_lines import lib  # noqa: E402,F401
from test_gui_routine import app, jxls, kit, look, real, until  # noqa: E402,F401
from test_gui_tagging import back, drive, exports, mine, offer, press, said, tag, with_it  # noqa: E402,F401
from test_gui_tagging_disk import Asks, Packed, asks, packed, two  # noqa: E402,F401
from test_gui_today import needs  # noqa: E402

pytestmark = [pytest.mark.skipif(os.name != "nt", reason="Windows")]


def places(change=None):
    """What is kept of the folders of JXLs; change(each source of each of them)."""
    d = json.loads(jxl_places.file().read_text("utf-8"))
    if change:
        for s in (s for p in d["places"] for s in p["of"]):
            change(s)
        jxl_places.file().write_text(json.dumps(d), "utf-8")
    return d["places"]


# --- the folder in the new folder: the same as Convert's own ----------------------------------------------------------------

@pytest.mark.parametrize("what", ["a folder", "two folders", "a folder and a photo", "photos", "photos, one folder given", "a photo inside an opened folder", "a drive"])
def test_a_photo_is_shown_where_convert_shows_it(tmp_path, what):
    """What History keeps of the opening is enough to say of each photo where Convert put it."""
    from PIL import Image
    for f in ("A/x/1.jpg", "A/2.jpg", "B/y/z/3.jpg", "4.jpg", "C/A/5.jpg"):
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (8, 8)).save(tmp_path / f)
    at = lambda *some: [str(tmp_path / f) for f in some]
    letter, given = None, ""
    picked = {"a folder": at("A"), "two folders": at("B", "C/A"), "a folder and a photo": at("C", "4.jpg"), "photos": at("A/x/1.jpg", "4.jpg"), "photos, one folder given": at("A/x/1.jpg", "4.jpg", "B/y/z/3.jpg"),
              "a photo inside an opened folder": at("A", "A/x/1.jpg")}.get(what)
    if what.endswith("given"):
        given = str(tmp_path)
    if what == "a drive":
        letter = next(c for c in "RQPONM" if not os.path.exists(c + ":\\"))
        drive(letter, tmp_path)
        picked = [letter + ":\\"]
    try:
        col = library.Collection(picked, lambda c: None, root=given)
        until(lambda: col.scanned)
        pick, got = ways.Pick(col.picked, col._given), {}
        for i in col.items:
            got.setdefault(i.path, set()).add(i.rel)
        assert got
        for path, rels in got.items():
            assert set(pick.of_folder(os.path.dirname(path))) | {r for k, r in pick.singles().items() if k == os.path.normcase(path)} == rels, path
        assert what != "two folders" or {r for rels in got.values() for r in rels} == {"B\\y\\z", "A"}
        assert not ways.Pick([str(tmp_path / "A")]).of_folder(str(tmp_path / "AB"))
        col.stop()
    finally:
        if letter:
            drive(letter)


# --- conversions as they are ----------------------------------------------------------------------------------------------------

def converts(a, picked, task="pack", kinds=("jpeg",), way=None, out=None, **opts):
    """Convert, as the page does it."""
    a.open_paths([str(p) for p in picked])
    until(lambda: a.col.done, 120)
    a.about_known.wait(60)
    if out:
        (a.flats if way else a.outs)[task] = str(out)
    q = {"task": task, "kinds": list(kinds), "opts": {"e": 1, **({"d": 1.0} if task == "masters" else {}), **opts}, "way": way}
    p = a.call("plan", q)
    until(lambda: not (p.update(a.call("plan", q)) or p["reading"]), 120)
    assert p["todo"], p
    a.call("run", {**q, "seen": p["sign"]})
    until(lambda: not a.run.busy, 300)
    assert not a.run.failed, a.run.failed
    until(lambda: any(r["kind"] == "convert" for r in memory.runs()), 20)
    return a.run.plan.out


@needs
@with_it
@pytest.mark.parametrize("how", ["new folder", "a folder that was chosen", "all into one folder", "single photos", "as masters"])
def test_a_jpeg_that_convert_has_packed(packed, kit, tmp_path, how):                             # noqa: F811
    top, out = packed.e.parent, tmp_path / "far away"
    a = converts(packed.app, packed.jpegs if how == "single photos" else [top], **{"a folder that was chosen": {"out": out}, "single photos": {"out": out}, "all into one folder": {"way": {"n": 2, "sub": ""}, "out": out}, "as masters": {"task": "masters", "kinds": ("tiff", "jpeg")}}.get(how, {}))
    assert str(packed.e) not in a
    packed.made = {f: next(j for j in Path(a).rglob("*.jxl") if j.stem == f.stem) for f in packed.jpegs}
    was = {f: f.read_bytes() for f in packed.jpegs}
    os.rename(a, tmp_path / "moved")                                                                  # to the backup disk, say: these JXLs would no longer give the JPEG back that is here
    t, _ = packed.look_and_press()
    assert t["mark"] == "" and t["by"]["JPEG"]["n"]["unknown"] == 3 and [(x[2], x[3]) for x in t["past"]] == [("", "gone")], t
    assert {f: f.read_bytes() for f in packed.jpegs} == was
    os.rename(tmp_path / "moved", a)
    packed.app.call("origin", {"do": "options", "again": True})
    t, _ = packed.look_and_press()
    assert t["mark"] == "" and t["by"]["JPEG"]["n"]["there"] == 3 and t["past"] == [] and t["bad"] == [], t
    assert {f: f.read_bytes() for f in packed.jpegs} == was and packed.still_of_them()


@needs
@with_it
def test_a_tiff_that_convert_has_made_a_master_of(two, kit):                                      # noqa: F811
    """One stays, one was edited since, and one came later."""
    two.lay([(kit.lib / y, "", 7, "TIFF16", "16B_JXL") for y in ("2024", "2025")])
    a, b, c = exports(kit)
    converts(two.app, [kit.lib / "2024"], "masters", ("tiff",))
    tifffile.imwrite(b, tifffile.imread(b) + 7, photometric="rgb", software="Capture One")
    os.utime(b, (time.time() + 9,) * 2)
    two.app.call("origin", {"do": "options", "again": True})
    look(two.app, ("MASTERS",))
    assert {k: v for k, v in tag(two.app)["by"]["MASTERS"]["n"].items() if v} == {"there": 1, "write": 2}
    r = press(two.app, ("MASTERS",))
    assert r["tag"]["done"] == 2 and [bool(said(f)) for f in (a, b, c)] == [False, True, True]


@needs
@with_it
def test_the_disk_of_a_conversion_is_away(packed, kit, tmp_path):                                 # noqa: F811
    letter = next(c for c in "RQPONM" if not os.path.exists(c + ":\\"))
    (tmp_path / "disk").mkdir()
    drive(letter, tmp_path / "disk")
    try:
        converts(packed.app, [packed.e.parent], out=letter + ":\\packed")
        packed.made = {f: next(j for j in (tmp_path / "disk").rglob("*.jxl") if j.stem == f.stem) for f in packed.jpegs}
        drive(letter)
        places(lambda s: s.update(until=s["until"] - 3600))                                       # an hour ago; and since then a photo came
        for f in packed.jpegs:                                                                    # (they were made just now)
            os.utime(f, (time.time() - 7200,) * 2)
        new = packed.e / "JPG_only" / "new.jpg"
        shutil.copy(packed.jpegs[0], new)
        os.utime(new)
        (packed.e.parent / "new.raf").write_bytes(b"raw")
        t, _ = packed.look_and_press()
        assert t["by"]["JPEG"]["n"]["unknown"] == 3 and [p[0] for p in t["past"]] == [letter + ":"] and t["by"]["JPEG"]["n"]["write"] == 1, t
        assert said(new) and packed.still_of_them()
    finally:
        if os.path.exists(letter + ":\\"):
            drive(letter)


@needs
@with_it
def test_a_conversion_that_was_cut(packed, kit, tmp_path):                                         # noqa: F811
    """Its window died: first there is only its note, then the entry the next window makes of it."""
    a = converts(packed.app, [packed.e.parent])
    packed.made = {f: next(j for j in Path(a).rglob("*.jxl") if j.stem == f.stem) for f in packed.jpegs}
    p, gone = packed.app.run.plan, "1-1-gone"
    memory.clear()
    look(packed.app, ("JPEG",))
    assert tag(packed.app)["mark"] == "" and tag(packed.app)["by"]["JPEG"]["n"]["there"] == 3       # (that lets go of its entry, and not of the place)
    n = begun.Note({**memory.begun(p, time.time() - 60), "put": gone}, dict)
    n.begin(a, ["p1.jxl"])
    n.over.set()
    n.f.close()
    places(lambda s: s.update(until=None, busy={gone: time.time() - 60}))                           # as the window that died has left it
    os.rename(packed.made[packed.jpegs[0]], tmp_path / "not made yet.jxl")
    look(packed.app, ("JPEG",))
    assert {k: v for k, v in tag(packed.app)["by"]["JPEG"]["n"].items() if v} == {"there": 2, "unknown": 1}      # not made yet, or taken out since: nobody saw the end
    os.rename(tmp_path / "not made yet.jxl", packed.made[packed.jpegs[0]])
    begun.sweep()
    r = next(r for r in memory.runs() if r["kind"] == "convert")
    assert r["cut"] and r["asked"]["picked"] == [str(packed.e.parent)] and r["asked"]["picked_n"] == 1
    assert [(s["busy"], bool(s["until"])) for p in places() for s in p["of"]] == [({}, True)]
    t, _ = packed.look_and_press()
    assert t["mark"] == "" and packed.still_of_them()


# --- entries laid by hand, asked of the scripts alone ----------------------------------------------------------------------------

def entry(folder, source, task="pack", **k):
    return {"kind": "convert", "task": task, "opts": {}, "at": time.time() - 3600, "end": time.time() - 3500, "spent": 60, "from": str(source), "folder": str(folder), "total": 1, "ok": 1, "items": [], "logs": [], **k}


def opened(*picked, kinds=("jpeg", "tiff"), **k):
    return {"asked": {"picked": [str(p) for p in picked], "picked_n": len(picked), "kinds": list(kinds), "given": "", **k}}


J = "2024/Kyoto/_EXPORT/JPG_only"


@pytest.fixture
def three(asks, tmp_path):                           # noqa: F811
    """Three JPEGs of one name in three events; out: where a conversion went, with that name in it."""
    asks.preset("JPEG", asks.lib, asks.lib / "never" / "NEW", mode=2, to="", kind="jpeg")
    for y in ("Kyoto", "Osaka", "Nara"):
        asks.file(f"2024/{y}/_EXPORT/JPG_only/a.jpg", 7200, y.encode())
    asks.out = tmp_path / "out"
    return asks


def says(a):
    return {k.split(os.sep)[1].capitalize(): v for k, v in a.says().items()}


def lay(a, rel, line=None):
    f = a.out / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(b"\0\0\0\x0cJXL \r\n\x87\n\0\0\0\x08jbrd")
    if line is not None:
        import hashlib
        (f.parent / "checksums.md5").write_text(f"{hashlib.md5(line).hexdigest()}  {f.name}\n", "utf-8")
    return f


@needs
def test_which_photo_a_known_conversion_was_of(three):
    memory.add(entry(three.out, three.lib / "2024", **opened(three.lib / "2024")))
    assert set(says(three).values()) == {"unknown"} and [x[3] for x in three.past] == ["gone"]      # all three were opened, and their JXLs are not there (any more)
    lay(three, "Osaka/_EXPORT/JPG_only/a.jxl")
    assert says(three) == {"Kyoto": "unknown", "Osaka": "lone", "Nara": "unknown"} and [x[3] for x in three.past] == ["less"]
    memory.clear()                                                                                  # what History has let go is known all the same
    assert says(three) == {"Kyoto": "unknown", "Osaka": "lone", "Nara": "unknown"}
    jxl_places.file().unlink()                                                                      # and whoever deletes that file begins anew
    assert set(says(three).values()) == {"none"}
    memory.add(entry(three.out, three.lib / "2024", **opened(three.lib / "2024", kinds=("tiff",)), task="masters"))
    assert set(says(three).values()) == {"none"}                                                    # it took no JPEGs
    memory.add(entry(three.out, three.lib / "2024", "srgb", **opened(three.lib / "2024")))
    assert set(says(three).values()) == {"none"}                                                    # a copy, and no master


@needs
@pytest.mark.parametrize("old", ["no list of what was opened", "more photos than History keeps", "a mode with another name for its folder"])
def test_an_entry_that_cannot_tell_is_asked_by_the_bytes(three, old):
    more = {"no list of what was opened": {}, "more photos than History keeps": {"asked": {"picked": [str(three.lib / "x.jpg")], "picked_n": 3000, "kinds": ["jpeg"], "given": ""}}}.get(old, {"way": {"n": 3, "sub": ""}, **opened(three.lib)})
    at = "a.jxl" if "mode" in old else "deep/er/a.jxl"
    memory.add(entry(three.out, three.lib, **more))
    f = lay(three, at, b"Nara")
    other = "none" if "mode" in old else "unknown"                                                  # (of a mode's folders the entry names a few, and none of them is these photos')
    assert says(three) == {"Kyoto": other, "Osaka": other, "Nara": "lone"}
    (f.parent / "checksums.md5").unlink()                                                           # it says nothing: it may be of any of them
    assert set(says(three).values()) == {"lone"}


@needs
def test_a_tiff_is_asked_by_the_sum_in_its_jxl(asks, tmp_path):                                      # noqa: F811
    asks.preset("MASTERS", asks.lib, mode=6)
    a, b = asks.tiff("2024/Kyoto/_EXPORT/T_TIFF/a.tif"), asks.tiff("2024/Osaka much longer/_EXPORT/T_TIFF/a.tif")
    out = tmp_path / "out"
    subprocess.run([sys.executable, str(asks.kit.folder / "jxl_tiff_encoder.py"), str(a.parent), str(out), "--mode", "2", "--effort", "1"], check=True, capture_output=True, env=paths.toolkit_env(paths.logs_dir(), str(asks.kit.folder)))
    assert (out / "a.jxl").exists() and a.read_bytes() != b.read_bytes()
    memory.add(entry(out, asks.lib, "masters"))
    assert {k.split(os.sep)[1]: v for k, v in asks.says().items()} == {"kyoto": "lone", "osaka much longer": "none"}


@needs
@pytest.mark.parametrize("bad", [{"folder": "relative"}, {"asked": 3}, {"asked": {"picked": "x"}}, {"way": 5}, {"way": {"n": "x"}}, {"from": None}, {"asked": {"picked": [], "picked_n": 0}}, {"end": "x"}, {"folders": ["rel"], "way": {"n": 3}}])
def test_an_odd_entry_ends_nothing(three, bad):
    d = {"runs": [dict(entry(three.out, three.lib), id="odd", **bad)], "seen": []}
    memory.file().parent.mkdir(parents=True, exist_ok=True)
    memory.file().write_text(json.dumps(d), "utf-8")
    assert set(says(three).values()) <= {"none", "unknown"}                                          # (where it says enough: that folder is not there)


@needs
def test_a_folder_that_is_away_and_whom_it_concerns(three, tmp_path):
    letter = next(c for c in "RQPONM" if not os.path.exists(c + ":\\"))
    memory.add(entry(letter + ":\\out", three.lib / "2024" / "Osaka", **opened(three.lib / "2024" / "Osaka")))
    memory.add(entry(letter + ":\\old", three.lib / "2024" / "Nara"))                                   # of an earlier version: known by where it came from
    assert says(three) == {"Kyoto": "none", "Osaka": "unknown", "Nara": "unknown"}                       # (a copied library: new here, and with the old dates)
    for f in three.lib.rglob("*.jpg"):
        os.utime(f)
    assert says(three) == {"Kyoto": "none", "Osaka": "none", "Nara": "none"}                             # they came after its end
    places(lambda s: s.update(until=time.time() + 60))
    assert says(three) == {"Kyoto": "none", "Osaka": "unknown", "Nara": "unknown"}
    places(lambda s: s.update(until=None))                                                               # nobody noted it: can't tell
    assert says(three) == {"Kyoto": "none", "Osaka": "unknown", "Nara": "unknown"}
    d = json.loads(jxl_places.file().read_text("utf-8"))
    for p in d["places"]:
        p["folder"] = str(tmp_path / "gone" / "for good")                                                # no number was noted, but it is the drive of the photos
    jxl_places.file().write_text(json.dumps(d), "utf-8")
    assert says(three) == {"Kyoto": "none", "Osaka": "unknown", "Nara": "unknown"} and {x[3] for x in three.past} == {"gone"}

"""What is there already (gui/convert.py, gui/begun.py): all the pages of a TIFF or
not all, one name for two photos, a folder that can't be looked into, and what a
run that was killed leaves behind.

A TIFF of several pages whose main JXL is there:
  the other pages                 what happens
  all there                       skipped
  one missing                     only that one is made, the others keep every byte
  a small page missing            the same (the encoder by itself leaves it out)
  missing on purpose              skipped
  missing, the JXL is older       not sent to the script; named, with the page
  missing, the JXL is another's   the same
  can't be read                   never "there": sent, asked again, named
  not counted yet                 nothing is said, nothing starts
"""
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

import _script_host  # noqa: E402
from gui import begun, convert, engine, library, memory, others, paths, server, shell  # noqa: E402
from test_gui_tiff import back, encode, needs, photo, sums, until  # noqa: E402


@pytest.fixture(autouse=True)
def always_four(monkeypatch):
    """How many side by side goes by the memory that is free; the page sends it along, these calls do not."""
    monkeypatch.setattr(convert, "lanes_default", lambda: 4)


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    a = server.App(shell.NoShell())
    yield a
    a.close()


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(others, "at_work", lambda: [])                # (whatever else runs on this computer)
    return tmp_path / "data" / "begun"


def scan(path, second=True, small=False, seed=3):
    """A film scan: the photo, a small page of it, an infrared page."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tifffile.TiffWriter(path) as t:
        t.write(photo(seed), photometric="rgb", software="SilverFast 8")
        if small:
            t.write(photo(seed + 50, (30, 40, 3)), photometric="rgb", subfiletype=1)
        if second:
            t.write(photo(seed + 90, (300, 400)), photometric="minisblack")


def planned(app, q, seconds=90):
    """The plan as the page has it: it asks again as long as something is still being compared (on a busy computer the first answer comes before that)."""
    end = time.time() + seconds
    while (p := app.call("plan", q))["comparing"] or p["checking"] or p["proving"]:
        assert time.time() < end
        time.sleep(0.1)
    return p


def go(app, folder, **opts):
    """(the plan, the run or None) of masters of this folder."""
    app.open_paths([str(folder)])
    until(lambda: app.col.done)
    app.about_known.wait(60)
    q = {"task": "masters", "kinds": ["tiff"], "opts": {"d": 0, "e": 1, "verify": False, **opts}}
    plan = planned(app, q)
    if not plan["todo"]:
        return plan, None
    app.call("run", {**q, "seen": plan["sign"]})
    app.run.wait(120)
    return plan, app.run.public()


def state(folder):
    return {f.name: (f.read_bytes(), f.stat().st_mtime_ns) for f in Path(folder).iterdir()}


# --- the pages of a TIFF ------------------------------------------------------------------------

@needs
@pytest.mark.parametrize("second,small,gone", [
    (True, False, ["scan_page1.jxl"]), (False, True, ["scan_page1_thumbnail.jxl"]), (True, True, ["scan_page2.jxl"]),
    (True, True, ["scan_page1_thumbnail.jxl"]), (True, True, ["scan_page2.jxl", "scan_page1_thumbnail.jxl"]), (True, True, ["scan.jxl"])])
def test_only_the_page_that_is_missing_is_made(app, tmp_path, second, small, gone):
    d = tmp_path / "p"
    scan(d / "scan.tif", second, small)
    scan(d / "other.tif", False, False, seed=8)
    out = encode(app, d)
    whole = state(out)
    assert len(whole) == 2 + second + small
    for n in gone:
        (out / n).unlink()
    plan, r = go(app, d)
    assert (plan["todo"], plan["finish"], plan["exists_n"], plan["notfor_n"]) == (1, 1, 1, 0), plan
    assert (r["ok"], r["completed"], r["failed_n"], r["skipped_n"]) == (1, 1, 0, 0), r
    now = state(out)
    assert set(now) == set(whole)
    assert {n: x for n, x in now.items() if n not in gone} == {n: x for n, x in whole.items() if n not in gone}
    g = [x for x in engine.probe.ask(op="groups", files=[str(f) for f in out.glob("*.jxl")])["groups"] if x["name"] == "scan.tif"]
    assert len(g) == 1 and g[0]["state"] == "" and len(g[0]["files"]) == 1 + second + small       # one scan again, and a whole one
    _, r = back(app, out)
    assert r["ok"] == 2 and not r["notes"]
    with tifffile.TiffFile(d / "scan.tif") as a, tifffile.TiffFile(Path(r["folder"]) / "scan.tif") as b:
        assert [x.asarray().tolist() for x in a.pages] == [x.asarray().tolist() for x in b.pages]
    plan, _ = go(app, d)
    assert plan["todo"] == 0 and plan["exists_n"] == 2


@needs
def test_what_was_left_out_on_purpose_is_not_missing(app, tmp_path):
    d, out = tmp_path / "p", tmp_path / "p - JXL masters"
    scan(d / "scan.tif", True, True)
    scan(d / "one.tif", False, True)
    out.mkdir()
    r = subprocess.run(paths.script_command(engine.ENCODER) + [str(d), str(out), "--mode", "0", "--distance", "0", "--effort", "1", "--thumbnail-mode", "exclude"],
                       capture_output=True, env=paths.child_env())
    assert r.returncode == 0 and sorted(f.name for f in out.glob("*.jxl")) == ["one.jxl", "scan.jxl", "scan_page2.jxl"]
    plan, _ = go(app, d)
    assert (plan["todo"], plan["exists_n"], plan["notfor_n"]) == (0, 2, 0), plan
    (out / "scan_page2.jxl").unlink()                                 # and of these a page is lost: it comes back, and the small one stays out
    plan, r = go(app, d)
    assert (plan["finish"], r["completed"]) == (1, 1) and sorted(f.name for f in out.glob("*.jxl")) == ["one.jxl", "scan.jxl", "scan_page2.jxl"]


@needs
def test_beside_a_jxl_of_another_day_or_photo_no_page_is_laid(app, tmp_path):
    """The script would replace the first by its date, and lay a page beside the
    second that nothing would ever join."""
    d = tmp_path / "p"
    for n in ("old", "other", "stranger"):
        scan(d / f"{n}.tif", seed=len(n))
    out = encode(app, d)
    for n in ("old", "other"):
        (out / f"{n}_page1.jxl").unlink()
    os.replace(out / "stranger_page1.jxl", out / "kept.jxl")
    (out / "stranger.jxl").unlink()                                   # only a page is there, and it is of another TIFF
    os.replace(out / "kept.jxl", out / "stranger_page1.jxl")
    e = tmp_path / "elsewhere"
    scan(e / "other.tif", seed=30)
    scan(e / "stranger.tif", seed=31)
    there = encode(app, e)
    (out / "other.jxl").write_bytes((there / "other.jxl").read_bytes())
    (out / "stranger_page1.jxl").write_bytes((there / "stranger_page1.jxl").read_bytes())
    later = (out / "old.jxl").stat().st_mtime + 60
    os.utime(d / "old.tif", (later, later))
    was = state(out)
    plan, r = go(app, d)
    assert (plan["todo"], plan["exists_n"]) == (0, 0) and r is None
    assert {x["name"]: (x["why"], x["a"]) for x in plan["notfor"]} == {
        "old.tif": ("why.page_old", "2"), "other.tif": ("why.page_other", "2"), "stranger.tif": ("why.page_other", "1")}
    assert state(out) == was
    # And when it was still in order at the look: asked again right before the photo.
    p = convert.plan_of(app, {"task": "masters", "kinds": ["tiff"], "opts": {"d": 0, "e": 1}})
    for it in p.items:
        p.notfor.clear()
        p.todo.append((it, str(out), it.name[:-4] + ".jxl"))
    r = convert.Run(p, lambda ev: None)
    r.wait(60)
    assert {(f["name"], f["key"], f["a"]) for f in r.failed} == {("old.tif", "why.page_old", "2"), ("other.tif", "why.page_other", "2"), ("stranger.tif", "why.page_other", "1")}
    assert state(out) == was and not list(begun.place().glob("*.json"))
    items = memory.of_convert(r)["items"]
    assert {(i["key"], i["a"]) for i in items} == {("why.page_old", "2"), ("why.page_other", "2"), ("why.page_other", "1")}


def test_pages_that_cannot_be_read_are_never_there(data, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "a.jxl").write_bytes(b"somebody's")
    (tmp_path / "a.tif").write_bytes(b"II*\0 not much of a TIFF")
    it = library.Item("1", str(tmp_path / "a.tif"), "", 1)
    it.pages = []
    p = convert.Plan([it], "masters", {}, str(out))
    assert [i for i, _, _ in p.todo] == [it] and not p.exists
    r = convert.Run(p, lambda ev: None)
    r.wait(60)
    assert [f["key"] for f in r.failed] == ["why.pages_unread"] and not r.skipped
    assert (out / "a.jxl").read_bytes() == b"somebody's" and not r.logs         # no script was started


def test_before_the_pages_are_counted_nothing_is_said(data, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "a.jxl").write_bytes(b"x")
    items = [library.Item(str(n), str(tmp_path / f"{n}.tif"), "", 1) for n in "ab"]
    p = convert.Plan(items, "masters", {}, str(out), more=True)
    assert p.public()["reading"] and not (p.todo or p.exists or p.notfor)
    (out / "a.jxl").unlink()                                          # nothing of them is there: then nobody has to wait
    assert len(convert.Plan(items, "masters", {}, str(out), more=True).todo) == 2


def test_a_page_and_a_photo_of_its_name(data, tmp_path):
    a, b = (library.Item(n, str(tmp_path / f"{n}.tif"), "", 1) for n in ("scan", "scan_page1"))
    a.pages, b.pages = ["scan.jxl", "scan_page1.jxl"], ["scan_page1.jxl"]
    p = convert.Plan([a, b], "masters", {}, str(tmp_path / "out"))
    assert [i for i, _, _ in p.todo] == [a] and p.clash == [(b, "scan.tif")]


@needs
def test_saved_again_while_it_waits(app, tmp_path):
    """A scan without one of its pages waits in the queue, and is saved again meanwhile: the
    script would replace what is there by its date."""
    d = tmp_path / "p"
    scan(d / "scan.tif")
    out = encode(app, d)
    (out / "scan_page1.jxl").unlink()
    was = state(out)
    p = convert.plan_of(app, {"task": "masters", "kinds": ["tiff"], "opts": {"d": 0, "e": 1, "verify": False}})
    assert list(p.finish.values()) == [["scan_page1.jxl"]]

    def go_now(change):
        change()
        r = convert.Run(p, lambda ev: None)
        r.wait(60)
        return [(f["key"], f["class"] if "class" in f else "") for f in r.failed], len(r.ok)
    assert go_now(lambda: scan(d / "scan.tif", seed=77)) == ([("fail.saved_again", "environment")], 0) and state(out) == was
    it = p.todo[0][0]
    it.size, it.date = convert.stamp(it.path)                          # and even if that were not seen: the question about the pages is asked anew
    assert go_now(lambda: None)[1] == 0 and state(out) == was
    scan(d / "scan.tif")
    app.open_paths([str(d)])
    until(lambda: app.col.done)
    (out / "scan.jxl").unlink()
    p = convert.plan_of(app, {"task": "masters", "kinds": ["tiff"], "opts": {"d": 0, "e": 1, "verify": False}})
    r = convert.Run(p, lambda ev: None)
    r.wait(60)
    (out / "scan_page1.jxl").unlink()
    p = convert.plan_of(app, {"task": "masters", "kinds": ["tiff"], "opts": {"d": 0, "e": 1, "verify": False}})
    assert p.finish
    assert go_now(lambda: (out / "scan.jxl").write_bytes(b"another one by now")) == ([("why.place_changed", "environment")], 0)
    assert (out / "scan.jxl").read_bytes() == b"another one by now"


# --- whose the JXL is that has the name ------------------------------------------------------------------------

def jpg(path, seed=1):
    from PIL import Image
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((photo(seed, (120, 160, 3)) >> 8).astype(np.uint8)).save(path, quality=92)


def all_kinds(app, folder, **opts):
    app.open_paths([str(folder)])
    until(lambda: app.col.done)
    app.about_known.wait(60)
    q = {"task": "masters", "kinds": ["tiff", "jpeg", "png"], "opts": {"d": 0, "e": 1, "verify": True, **opts}}
    plan = planned(app, q)
    if plan["todo"]:
        app.call("run", {**q, "seen": plan["sign"]})
        app.run.wait(120)
    return plan, app.run and app.run.public()


@needs
def test_a_tiff_is_never_passed_over_for_the_jxl_of_its_jpeg(app, tmp_path):
    """The JPEGs came first, the TIFFs of the same names later."""
    d = tmp_path / "p"
    jpg(d / "a.jpg"), jpg(d / "b.jpg", 2)
    all_kinds(app, d)
    out = d.parent / "p - JXL masters"
    was = state(out)
    for n in "ab":
        tifffile.imwrite(d / f"{n}.tif", photo(5), photometric="rgb", software="Capture One")
    tifffile.imwrite(d / "c.tif", photo(6), photometric="rgb", software="Capture One")
    plan, r = all_kinds(app, d)
    assert {(x["name"], x["why"]) for x in plan["notfor"]} == {("a.tif", "why.there_jpeg"), ("b.tif", "why.there_jpeg")}
    assert [x["name"] for x in plan["exists"]] == ["a.jpg", "b.jpg"] and plan["clash_n"] == 0 and plan["todo"] == 1      # the JPEGs are there, and that is said too
    assert {n: x for n, x in state(out).items() if n != "c.jxl"} == was
    until(lambda: len(memory.runs()) == 2)
    assert {w["name"]: (w["key"], w["do"]) for w in memory.public()["wait"]} == {"a.tif": ("why.there_jpeg", "look"), "b.tif": ("why.there_jpeg", "look")}
    plan, _ = go(app, d)                                               # the TIFFs alone: the same words
    assert plan["exists_n"] == 1 and {x["why"] for x in plan["notfor"]} == {"why.there_jpeg"}


@needs
def test_the_other_way_round_and_strangers(app, tmp_path):
    d, out = tmp_path / "p", tmp_path / "p - JXL masters"
    for n in "ab":
        d.mkdir(exist_ok=True)
        tifffile.imwrite(d / f"{n}.tif", photo(5), photometric="rgb", software="Capture One")
    go(app, d)
    (d / "a.tif").rename(tmp_path / "a.tif")
    jpg(d / "a.jpg")
    plan, _ = all_kinds(app, d)
    assert [(x["name"], x["why"]) for x in plan["notfor"]] == [("a.jpg", "why.there_tiff")] and [x["name"] for x in plan["exists"]] == ["b.tif"] and plan["todo"] == 0
    # The photos lie somewhere else now: their JXLs name another place, so nobody can say that they are of these.
    d.rename(tmp_path / "q")
    app.outs.clear()
    app.open_paths([str(tmp_path / "q")])
    until(lambda: app.col.done)
    app.outs["masters"] = str(out)
    p = convert.plan_of(app, {"task": "masters", "kinds": ["tiff"], "opts": {}})
    assert [w for _, w in p.notfor] == ["why.there_other"] and not p.exists and not p.todo
    for data, why in ((b"", "why.there_damaged"), (b"no JXL at all", "why.there_damaged")):
        (out / "b.jxl").write_bytes(data)
        assert [w for _, w in convert.plan_of(app, {"task": "masters", "kinds": ["tiff"], "opts": {}}).notfor] == [why]


@needs
def test_a_jpeg_that_was_cut_before_its_proof_gets_it(app, tmp_path):
    """Between its JXL and the line in checksums.md5 the window was killed."""
    d = tmp_path / "p"
    jpg(d / "a.jpg"), jpg(d / "b.jpg", 2), jpg(d / "c.jpg", 3)
    q = lambda **o: {"task": "pack", "kinds": ["jpeg"], "opts": {"e": 1, "verify": True, **o}}

    def once(**o):
        app.open_paths([str(d)])
        until(lambda: app.col.done)
        app.about_known.wait(60)
        p = planned(app, q(**o))
        if p["todo"]:
            app.call("run", {**q(**o), "seen": p["sign"]})
            app.run.wait(60)
        return p, app.run.public()
    once()
    out = d.parent / "p - JPEGs as JXL"
    sums = out / "checksums.md5"
    whole = sums.read_text("utf-8").splitlines()
    assert len(whole) == 6
    sums.write_text("\n".join(x for x in whole if " b.jxl" not in x) + "\n", "utf-8")
    was = {n: x for n, x in state(out).items() if n.endswith(".jxl")}
    assert once(verify=False)[0]["exists_n"] == 3                      # who wants no check is not asked
    p, r = once()
    assert (p["todo"], p["prove"], p["exists_n"]) == (1, 1, 2) and (r["ok"], r["proven"], r["completed"], r["failed_n"]) == (1, 1, 1, 0)
    assert sorted(sums.read_text("utf-8").split("\n")) == sorted([*whole, ""]) and {n: x for n, x in state(out).items() if n.endswith(".jxl")} == was
    assert once()[0]["exists_n"] == 3
    sums.write_text("", "utf-8")
    jpg(d / "b.jpg", 9)                                                # another JPEG by now: then it is not its JXL
    p, r = once()
    assert p["prove"] == 3 and r["ok"] == 2 and [(f["name"], f["key"]) for f in r["failed"]] == [("b.jpg", "why.there_jpeg_other")]
    assert " b.jxl" not in sums.read_text("utf-8")


def test_history_names_what_nobody_made(data, tmp_path):
    items = [library.Item(f"{d}/{n}", str(tmp_path / d / n), "", 1) for d, n in (("a", "x.png"), ("b", "x.png"), ("a", "y.png"))]
    p = convert.Plan(items, "masters", {}, str(tmp_path / "out"))
    p.notfor.append((library.Item("z", str(tmp_path / "z.png"), "", 1), "why.no_look"))
    r = convert.Run(p, lambda ev: None)
    r.wait(60)
    got = {(i["name"], i["key"]) for i in memory.of_convert(r)["items"]}
    assert {("x.png", "why.same_name"), ("z.png", "why.no_look")} <= got and len([1 for i in memory.of_convert(r)["items"] if i["key"] == "why.same_name"]) == 2


def test_one_folder_under_two_names_is_one_place(data, tmp_path):
    (tmp_path / "out").mkdir()
    subprocess.run(["cmd", "/c", "mklink", "/J", str(tmp_path / "out" / "a"), str(tmp_path / "out")], check=True, capture_output=True)
    items = [library.Item("1", str(tmp_path / "p" / "x.png"), "", 1), library.Item("2", str(tmp_path / "q" / "x.png"), "a", 1)]
    try:
        p = convert.Plan(items, "masters", {}, str(tmp_path / "out"))
        assert not p.todo and len(p.clash) == 2
    finally:
        os.rmdir(tmp_path / "out" / "a")


# --- the drive has another letter now ------------------------------------------------------------------------------
# The mark is the sum of the whole path, its letter included.

def path_id(path):
    return hashlib.sha256(os.path.normcase(str(path)).encode("utf-8", "surrogatepass")).hexdigest()[:16]


def other(path, letter="q"):
    """The same path on another drive."""
    return letter + str(path)[1:]


def marked(jxls, photo, was, more=()):
    """These JXLs, as if they had been made when the photo lay at `was`: their mark and the number of their set."""
    for f in jxls:
        old = json.loads(subprocess.run([paths.tool("exiftool"), "-j", "-XMP-dc:Relation", str(f)], capture_output=True, check=True).stdout)[0]["Relation"]
        new = ["jxlphoto-src:" + path_id(was) if x.startswith("jxlphoto-src:") else "jxlphoto-mpg:" + path_id(was + "|set") if x.startswith("jxlphoto-mpg:") else x for x in old]
        assert "jxlphoto-src:" + path_id(photo) in old and new != old
        subprocess.run([paths.tool("exiftool"), "-q", "-overwrite_original", *(f"-XMP-dc:Relation={x}" for x in [*new, *more]), str(f)], capture_output=True, check=True)


@needs
def test_whose_it_is_when_the_letter_is_another(app, tmp_path):
    d = tmp_path / "p"
    scan(d / "a.tif", False)
    f, t = encode(app, d) / "a.jxl", str(d / "a.tif")
    ask = lambda *photos: [x for x, _ in engine.probe.ask(op="there", files=[[str(f), str(p)] for p in photos])["there"]]
    tail = t[2:]
    assert ask(t, t.upper()) == ["mine"] * 2
    assert ask(other(t), other(t, "C"), other(t, "z")) == ["sum"] * 3      # (the photo on another drive than its JXL: its bytes have to be asked)
    (d / "a.tif").rename(d / "gone")
    assert ask(other(t)) == ["sum"]                                    # also when nothing lies at the old place any more
    (d / "gone").rename(d / "a.tif")
    assert ask(other(tmp_path / "x" / "a.tif"), other(d / "b.tif"), "\\\\nas\\photos" + tail, "\\\\?\\Q:" + tail, "\\\\?\\UNC\\nas\\q" + tail) == ["other"] * 5
    strict = lambda p: engine.probe.ask(op="whose", files=[[str(f), [p]]])["whose"][0]
    # A routine decides about replacing by it: as the scripts, on any letter (they refuse one of another letter themselves).
    assert strict(t) == strict(other(t)) == "mine" != strict(other(d / "b.tif"))
    marked([f], t, "\\\\nas\\photos" + tail)
    assert ask(t, other(t)) == ["other"] * 2
    copy = f.with_name("copy.jxl")
    copy.write_bytes(f.read_bytes())
    f.unlink()
    f = encode(app, d) / "a.jxl"
    marked([f], t, other(t), ["jxlphoto-derived:recompressed"])
    assert ask(t) == ["other"]                                         # a copy made of the master stays one


FREE = next(c for c in "qxwvutsrp" if not os.path.exists(c + ":\\"))


@needs
def test_when_the_bytes_have_to_be_asked(app, tmp_path):
    """Nothing is read when photos and JXLs lie on one drive and nothing lies at the place the mark names. Else the bytes decide."""
    d, away = tmp_path / "p", tmp_path / "away"
    scan(d / "a.tif", False)
    f, t = encode(app, d) / "a.jxl", str(d / "a.tif")
    marked([f], t, other(t, FREE))
    ask = lambda: engine.probe.ask(op="there", files=[[str(f), t]])["there"][0][0]
    same = lambda: engine.probe.ask(op="same", jxl=str(f), photo=t)["same"]
    assert ask() == "mine" and same()
    away.mkdir()
    subprocess.run(["subst", FREE + ":", str(away)], check=True)       # a drive of that letter, and nothing at that place
    try:
        assert ask() == "mine"
        there = Path(FREE + os.path.normcase(t)[1:])
        there.parent.mkdir(parents=True)
        there.write_bytes(b"another photo")                            # now there is: both could be meant
        assert ask() == "sum" and same()
        plan, _ = go(app, d)
        assert plan["exists_n"] == 1 and not plan["notfor"] and not plan["reading"]
        old = os.stat(t).st_mtime
        scan(d / "a.tif", False, seed=41)
        os.utime(t, (old - 60, old - 60))
        assert ask() == "sum" and not same()
        was = state(f.parent)
        plan, _ = go(app, d)
        assert plan["exists_n"] == plan["todo"] == 0 and [x["why"] for x in plan["notfor"]] == ["why.there_other"] and state(f.parent) == was
        # Pages too: named at the look, before anything is begun.
        scan(d / "s.tif", seed=9)
        encode(app, d)
        marked(f.parent.glob("s*.jxl"), d / "s.tif", other(d / "s.tif", FREE))
        Path(FREE + os.path.normcase(str(d / "s.tif"))[1:]).write_bytes(b"another photo")
        (f.parent / "s_page1.jxl").unlink()
        assert go(app, d)[0]["finish"] == 1 and (f.parent / "s_page1.jxl").exists()
        (f.parent / "s_page1.jxl").unlink()
        old = (d / "s.tif").stat().st_mtime
        scan(d / "s.tif", seed=10)
        os.utime(d / "s.tif", (old - 60, old - 60))
        assert {(x["name"], x["why"]) for x in go(app, d)[0]["notfor"]} == {("a.tif", "why.there_other"), ("s.tif", "why.page_other")}
    finally:
        subprocess.run(["subst", FREE + ":", "/d"], check=True)


@needs
def test_many_photos_are_compared_behind_the_page(app, tmp_path, monkeypatch):
    """The page says how many are left, nothing begins meanwhile, and it hears when they are through."""
    d = tmp_path / "p"
    for n in "abc":
        scan(d / f"{n}.tif", False, seed=ord(n))
    out = encode(app, d)
    for n in "abc":
        marked([out / f"{n}.jxl"], d / f"{n}.tif", other(d / f"{n}.tif", FREE))
    (tmp_path / "other").mkdir()
    gate, real, heard = threading.Event(), engine.Probe.ask, []

    def ask(self, **q):
        if q["op"] == "same":
            gate.wait(30)
        r = real(self, **q)
        return {"there": [["sum" if x == "mine" else x, y] for x, y in r["there"]]} if q["op"] == "there" else r
    monkeypatch.setattr(engine.Probe, "ask", ask)
    monkeypatch.setattr(app, "notify", lambda ev: heard.append(ev["t"]))
    app.open_paths([str(d)])
    until(lambda: app.col.done)
    look = lambda: app.call("plan", {"task": "masters", "kinds": ["tiff"], "opts": {"d": 0, "e": 1}})
    p = look()
    assert (p["reading"], p["comparing"], p["todo"], p["exists_n"]) == (True, 3, 0, 0)
    gate.set()
    until(lambda: "compared" in heard)
    p = look()
    assert (p["reading"], p["comparing"], p["exists_n"]) == (False, 0, 3) and app.sums.probe is None
    app.open_paths([str(tmp_path / "other")])
    assert not app.sums.want


@pytest.fixture
def slow(app, tmp_path, monkeypatch):
    """Three photos whose bytes have to be compared, each as long as the test wants (`gate`), or until its process is ended."""
    import types
    d = tmp_path / "p"
    for n in "abc":
        scan(d / f"{n}.tif", False, seed=ord(n))
    encode(app, d)
    (tmp_path / "other").mkdir()
    s = types.SimpleNamespace(d=d, gate=threading.Event(), begun=[], heard=[], real=engine.Probe.ask, answer=None)

    def ask(self, **q):
        if q["op"] == "same":
            s.begun.append((self, os.path.basename(q["photo"])))
            until(lambda: s.gate.is_set() or self.ended, 30)
            if self.ended:
                raise RuntimeError("the probe ended")
            if s.answer:
                return s.answer(self, q)
        r = s.real(self, **q)
        return {"there": [["sum" if x == "mine" else x, y] for x, y in r["there"]]} if q["op"] == "there" else r
    monkeypatch.setattr(engine.Probe, "ask", ask)
    monkeypatch.setattr(app, "notify", lambda ev: s.heard.append(ev["t"]))

    def opened(p=d):
        app.open_paths([str(p)])
        until(lambda: app.col.done)
    s.opened = opened
    s.look = lambda task="masters", **k: app.call("plan", {"task": task, "kinds": ["tiff"], "opts": {"d": 0, "e": 1} if task == "masters" else {}, **k})
    s.quiet = lambda: app.sums.probe is None and not app.sums.want and not any(t.name == "same bytes" for t in threading.enumerate())
    s.opened()
    yield s
    s.gate.set()
    app.sums.rest()


@needs
def test_leaving_in_the_middle_is_no_answer(app, tmp_path, slow):
    assert slow.look()["comparing"] == 3 and len(slow.begun) == 1
    slow.opened(tmp_path / "other")
    until(slow.quiet, 5)
    assert not [k for k in convert._asked if k[0] == "sum" and str(slow.d) in str(k)] and not app.sums.dumb
    slow.gate.set()
    slow.opened()
    until(lambda: not slow.look()["comparing"])
    p = slow.look()
    assert (p["exists_n"], p["notfor"], p["todo"]) == (3, [], 0)


@needs
def test_the_reading_ends_with_the_work_it_was_for(app, slow):
    assert slow.look()["comparing"] == 3
    assert slow.look()["comparing"] == 3 and len(slow.begun) == 1      # (asked again for the same: it goes on)
    assert slow.look("srgb")["comparing"] == 0                         # another card
    until(slow.quiet, 5)
    assert slow.look()["comparing"] == 3
    q = {"task": "srgb", "kinds": ["tiff"], "opts": {"format": "jpeg"}}
    app.call("run", q)                                                 # a run, of whatever
    until(slow.quiet, 5)
    until(lambda: not app.run.busy)
    assert len(app.run.ok) == 3 and slow.quiet()
    # A proposal is nobody's work: it reads nothing, and takes nothing from the page's.
    assert convert.plan_of(app, {"task": "masters", "kinds": ["tiff"], "opts": {"d": 0, "e": 1}}).comparing == 3 and slow.quiet()
    # The answers there were are kept.
    slow.gate.set()
    until(lambda: not slow.look()["comparing"])
    n = len(slow.begun)
    assert slow.look("srgb") and slow.look()["exists_n"] == 3 and len(slow.begun) == n


@needs
def test_a_late_plan_takes_nothing_from_the_one_on_the_page(app, slow):
    old = app.sums.work()
    assert slow.look()["comparing"] == 3
    want = dict(app.sums.want)
    assert len(want) == 3 and app.sums.of([("x", None, "y", None)], old) == [None] and app.sums.want == want
    app.sums.done(old, 0), app.sums.done(old, 2)
    assert app.sums.want == want and app.sums.probe and "compared" not in slow.heard      # (it hears it of the other one; told now, page and program would chase each other)
    assert slow.look("srgb")["comparing"] == 0 and "compared" not in slow.heard
    app.sums.done(old, 2)                                              # nobody reads any more, and a page that shows this one waits for ever
    assert slow.heard.count("compared") == 1
    late, new = app.sums.work(), app.sums.work()
    app.sums.done(late, 2)
    assert slow.heard.count("compared") == 1                           # the last one is still on its way
    app.sums.done(new, 0)
    assert slow.heard.count("compared") == 2
    assert slow.look("srgb") and slow.heard.count("compared") == 2


@needs
def test_no_answer_at_all_ends_too(app, slow):
    """The process died by itself, or the photo can't be read: not taken for its photo's, and said so; the next time the folder is opened it is asked again."""
    slow.answer, kept = lambda self, q: (_ for _ in ()).throw(RuntimeError("gone")), dict(convert._asked)
    slow.gate.set()
    until(lambda: not slow.look()["comparing"])
    n, p = len(slow.begun), slow.look()
    assert (p["exists_n"], p["todo"], {x["why"] for x in p["notfor"]}) == (0, 0, {"why.there_other"}) and slow.look()["comparing"] == 0 and len(slow.begun) == n
    assert not [k for k in convert._asked if k[0] == "sum" and k not in kept]
    slow.answer = None
    slow.opened()
    until(lambda: not slow.look()["comparing"])
    assert slow.look()["exists_n"] == 3


@needs
def test_a_library_whose_drive_has_another_letter_is_there(app, tmp_path):
    d = tmp_path / "p"
    scan(d / "one.tif", False), scan(d / "two.tif", True, True), scan(d / "away.tif", False), scan(d / "old.tif")
    out = encode(app, d)
    for n in ("one", "two", "old"):
        marked(out.glob(f"{n}*.jxl"), d / f"{n}.tif", other(d / f"{n}.tif"))
    marked([out / "away.jxl"], d / "away.tif", other(tmp_path / "elsewhere" / "away.tif"))
    (out / "old_page1.jxl").unlink()
    later = (out / "old.jxl").stat().st_mtime + 60
    os.utime(d / "old.tif", (later, later))
    was = state(out)
    plan, _ = go(app, d)
    assert [x["name"] for x in plan["exists"]] == ["one.tif", "two.tif"] and plan["todo"] == 0
    assert {(x["name"], x["why"]) for x in plan["notfor"]} == {("away.tif", "why.there_other"), ("old.tif", "why.page_old")} and state(out) == was


@needs
@pytest.mark.parametrize("small,gone", [(False, "scan_page1.jxl"), (True, "scan_page2.jxl"), (True, "scan_page1_thumbnail.jxl"), (True, "scan.jxl")])
def test_a_page_is_added_to_a_set_of_another_letter(app, tmp_path, small, gone):
    """One scan again, not two halves of one."""
    d = tmp_path / "p"
    scan(d / "scan.tif", True, small)
    out = encode(app, d)
    marked(out.glob("*.jxl"), d / "scan.tif", other(d / "scan.tif"))
    whole = state(out)
    (out / gone).unlink()
    plan, r = go(app, d)
    assert (plan["finish"], r["completed"], r["failed_n"]) == (1, 1, 0), r
    now = state(out)
    assert set(now) == set(whole) and all(now[n] == whole[n] for n in now if n != gone)
    g = engine.probe.ask(op="groups", files=[str(f) for f in out.glob("*.jxl")])["groups"]
    assert len(g) == 1 and g[0]["state"] == "" and len(g[0]["files"]) == len(whole)
    _, r = back(app, out)
    with tifffile.TiffFile(d / "scan.tif") as a, tifffile.TiffFile(Path(r["folder"]) / "scan.tif") as b:
        assert r["ok"] == 1 and [x.asarray().tolist() for x in a.pages] == [x.asarray().tolist() for x in b.pages]
    assert go(app, d)[0]["exists_n"] == 1


@needs
def test_no_page_beside_another_photo_of_the_same_path(app, tmp_path):
    """Two cards, two drives: the same path, and not the same photo. Its bytes are asked right before it is begun."""
    d = tmp_path / "p"
    scan(d / "scan.tif")
    out = encode(app, d)
    marked(out.glob("*.jxl"), d / "scan.tif", other(d / "scan.tif"))
    (out / "scan_page1.jxl").unlink()
    was, old = state(out), (d / "scan.tif").stat().st_mtime
    scan(d / "scan.tif", seed=40)
    os.utime(d / "scan.tif", (old - 60, old - 60))
    plan, r = go(app, d)
    assert plan["finish"] == 1 and [(f["key"], f["a"]) for f in r["failed"]] == [("why.page_other", "2")] and state(out) == was


def many_moved(tmp_path, n, monkeypatch):
    """A plan of masters of n photos that lie in another folder now than when they were made."""
    out = tmp_path / "out"
    out.mkdir(exist_ok=True)
    items = []
    for k in range(n):
        (out / f"p{k:04}.jxl").write_bytes(b"x")
        items.append(library.Item(str(k), str(tmp_path / f"p{k:04}.png"), "", 1))
    monkeypatch.setattr(convert, "ask_there", lambda pairs: [["other", False] for _ in pairs])
    bad = library.Item("bad", str(tmp_path / "bad.png"), "", 1)
    bad.ok = False
    return convert.Plan([*items, bad], "masters", {}, str(out))


def test_many_photos_that_were_moved_are_one_line(data, tmp_path, monkeypatch):
    p = many_moved(tmp_path, 900, monkeypatch)
    q = p.public()
    assert (q["moved_n"], len(q["moved"]), q["notfor_n"], [x["name"] for x in q["notfor"]]) == (900, 500, 1, ["bad.png"])
    r = convert.Run(p, lambda ev: None)
    r.wait(60)
    end = r.public()
    assert (end["moved_n"], len(end["moved"]), end["notfor_n"], [x["name"] for x in end["unfit"]]) == (900, 500, 1, ["bad.png"])
    h = memory.of_convert(r)
    line = [i for i in h["items"] if i["key"] == "why.there_other_many"]
    assert len(h["items"]) == 2 and h["failed"] == 901 and len(line) == 1 and line[0]["name"] == "p0000.png, p0001.png, p0002.png" and line[0]["a"] == line[0]["n"] == 900
    assert len(line[0]["names"]) == 500 and memory._shown(line[0])["names"] == line[0]["names"]
    memory.clear()
    memory.add(h)
    assert (len(memory.public()["wait"]), memory.public()["wait_n"]) == (2, 901)


def test_a_few_are_named_one_by_one(data, tmp_path, monkeypatch):
    p = many_moved(tmp_path, 3, monkeypatch)
    q = p.public()
    assert (q["moved_n"], q["notfor_n"]) == (0, 4) and {x["why"] for x in q["notfor"]} == {"why.kind", "why.there_other"}


# --- one name for several photos -----------------------------------------------------------------

KINDS = {"tif": ("x.tif", ""), "jxl": ("x.jxl", "pixels"), "png": ("x.png", ""), "packed": ("x.jxl", "jpeg"), "dim": ("x.jxl", ""), "jpg": ("x.jpg", "")}


@pytest.mark.parametrize("task,there,wins", [
    ("masters", "jpg tif", "tif"), ("masters", "jpg png", "png"), ("masters", "png jpg tif", "tif"),
    ("srgb", "jpg tif", "tif"), ("phone", "jpg png jxl", "jxl"), ("srgb", "jpg packed png", "png"), ("srgb", "jpg packed", "packed"),
    ("phone", "jxl tif", "tif"), ("srgb", "dim png", "png")])
def test_the_one_that_holds_most_is_made(data, tmp_path, task, there, wins):
    items = []
    for k in there.split():
        it = library.Item(k, str(tmp_path / KINDS[k][0]), "", 1)
        it.treat, it.pages = KINDS[k][1], ["x.jxl"] if k == "tif" else None
        items.append(it)
    p = convert.Plan(items, task, {}, str(tmp_path / "out"))
    assert [i.id for i, _, _ in p.todo] == [wins]
    assert {i.id: w for i, w in p.clash} == {k: KINDS[wins][0] for k in there.split() if k != wins}


def test_two_photos_of_different_folders_are_both_named(data, tmp_path):
    """Made, the first would pass for the second at the next look."""
    items = [library.Item(f"{d}/{n}", str(tmp_path / d / n), "", 1) for d, n in (("a", "x.tif"), ("a", "x.jpg"), ("b", "x.tif"), ("b", "y.tif"))]
    p = convert.Plan(items, "masters", {}, str(tmp_path / "out"))
    assert [i.id for i, _, _ in p.todo] == ["b/y.tif"]
    assert {i.id: w for i, w in p.clash} == {"a/x.tif": "x.jpg", "a/x.jpg": "x.tif", "b/x.tif": os.path.join("a", "x.tif")}


# --- a folder that can't be looked into ----------------------------------------------------------

def bar(folder, on):
    """Nobody may list what is in it."""
    subprocess.run(["icacls", str(folder), *(["/deny", "*S-1-1-0:(RD)"] if on else ["/remove:d", "*S-1-1-0"])], check=True, capture_output=True)


@pytest.mark.parametrize("task,name", [("masters", "a.tif"), ("srgb", "a.tif"), ("jpeg", "a.jxl"), ("tiff", "a.jxl")])
def test_what_cannot_be_seen_is_not_empty(data, tmp_path, task, name):
    out = tmp_path / "out"
    out.mkdir()
    (out / "a.jxl").write_bytes(b"mine")
    (tmp_path / "in").mkdir()
    (tmp_path / "in" / name).write_bytes(b"x")
    it = library.Item("1", str(tmp_path / "in" / name), "", 1)
    it.treat, it.pages = "jpeg" if task == "jpeg" else "", ["a.jxl"]
    tiffs = {"1": {"files": [it.path], "name": "a.tif", "state": "", "copy": False, "jpeg": False, "main": "1"}} if task == "tiff" else None
    bar(out, True)
    try:
        p = convert.Plan([it], task, {}, str(out), tiffs)
        assert not p.todo and not p.exists and p.notfor == [(it, "why.no_look")]
    finally:
        bar(out, False)


def test_right_before_a_photo_the_three_answers_count_too(data, tmp_path, monkeypatch):
    (tmp_path / "a.png").write_bytes(b"x")
    p = convert.Plan([library.Item("1", str(tmp_path / "a.png"), "", 1)], "masters", {}, str(tmp_path / "out"))
    monkeypatch.setattr(convert, "there", lambda f: None)
    monkeypatch.setattr(engine, "Serve", lambda *a, **k: pytest.fail("a script was started"))
    r = convert.Run(p, lambda ev: None)
    r.wait(30)
    assert [f["key"] for f in r.failed] == ["why.no_look"]


# --- what a run that was killed leaves -----------------------------------------------------------

hexed = lambda: uuid.uuid4().hex


def dead(folder, names, at=None, more=b"", last=0.0):
    """The note of a run that is gone. last: how long ago its last sign of life was; None: it left none."""
    begun.place().mkdir(parents=True, exist_ok=True)
    f = begun.place() / f"w1-{hexed()[:12]}.json"
    f.write_bytes(json.dumps({"n": 1, "at": time.time() - 2 if at is None else at, "folder": str(folder), "names": names}).encode() + b"\n" + more
                  + (b"" if last is None else json.dumps({"alive": time.time(), "t": time.time() - last}).encode() + b"\n"))
    return f


def aged(f, seconds):
    """All of its dates that long ago, also the one of its making."""
    import ctypes
    k = ctypes.WinDLL("kernel32")
    k.CreateFileW.restype = ctypes.c_void_p
    h = ctypes.c_void_p(k.CreateFileW(str(f), 0x100, 7, None, 3, 0x02000000, None))
    t = ctypes.c_ulonglong(int((time.time() - seconds + 11644473600) * 10 ** 7))
    assert k.SetFileTime(h, ctypes.byref(t), ctypes.byref(t), ctypes.byref(t))
    k.CloseHandle(h)


@pytest.mark.parametrize("left", ["{}_a.jxl.tmp", "{}_a.tmp", "{}_a.jxl.tmp_exiftool_tmp", "{}_a_page1.jxl.tmp", "{}_checksums.md5.tmp"])
def test_what_it_was_making_goes(data, tmp_path, left):
    note = dead(tmp_path, ["a.jxl", "a_page1.jxl", "checksums.md5"])
    f = tmp_path / left.format(hexed())
    f.write_bytes(b"half")
    assert begun.sweep() == 1 and not f.exists() and not note.exists()


def test_what_is_not_its_own_stays(data, tmp_path):
    outside = tmp_path / "photo.jxl"
    outside.write_bytes(b"a photo")
    old = tmp_path / f"{hexed()}_a.jxl.tmp"
    old.write_bytes(b"from before")
    time.sleep(0.05)
    at = time.time()
    time.sleep(0.05)
    note = dead(tmp_path, ["a.jxl"], at)
    keep = [old, outside]
    for n in (f"{hexed()}_x.jxl.tmp", "a.jxl.tmp", "a.jxl", f"{hexed()[:31]}_a.jxl.tmp", f"{hexed()}_a.jxl"):
        keep.append(tmp_path / n)
        keep[-1].write_bytes(b"x")
    try:
        os.symlink(outside, tmp_path / f"{hexed()}_a.jxl.tmp")
        keep.append(max(tmp_path.glob("*_a.jxl.tmp"), key=lambda f: f.is_symlink()))
    except OSError:
        pass                                                          # (Windows lets not everybody make one)
    begun.sweep()
    assert all(os.path.lexists(f) for f in keep) and not note.exists()


def boxed(kind=b"jxlc", cut=0):
    """The bytes of a small JXL in its container; cut: so many of its last ones are missing. kind jbrd: a packed JPEG."""
    box = lambda t, body: (len(body) + 8).to_bytes(4, "big") + t + body
    b = box(b"JXL ", b"\r\n\x87\n") + box(b"ftyp", b"jxl \0\0\0\0jxl ") + (box(b"jbrd", b"j" * 40) if kind == b"jbrd" else b"") + box(b"jxlc", b"\xff\x0a" + b"p" * 400)
    return b[:len(b) - cut]


@pytest.mark.parametrize("name", ["{}_a.jxl.tmp", "{}_a.tmp"])
def test_a_jxl_that_was_cut_goes_and_a_whole_one_waits_for_its_own(data, tmp_path, name):
    """As in the scripts, a whole JXL under such a name alone may be the photo. It goes when the photo's JXL is there."""
    note, cut, whole = dead(tmp_path, ["a.jxl"]), tmp_path / name.format(hexed()), tmp_path / name.format(hexed())
    cut.write_bytes(boxed(cut=100)), whole.write_bytes(boxed())
    assert begun.sweep() == 1 and not cut.exists() and whole.exists() and note.exists()
    (tmp_path / "a.jxl").write_bytes(boxed(b"jbrd"))
    assert begun.sweep() == 0 and whole.exists() and note.exists()                      # another kind of file: that one is not it
    (tmp_path / "a.jxl").write_bytes(boxed())
    assert begun.sweep() == 1 and not whole.exists() and (tmp_path / "a.jxl").read_bytes() == boxed() and not note.exists()


def test_a_whole_jxl_beside_one_that_is_cut_stays(data, tmp_path):
    note, whole = dead(tmp_path, ["a.jxl"]), tmp_path / f"{hexed()}_a.jxl.tmp"
    whole.write_bytes(boxed()), (tmp_path / "a.jxl").write_bytes(boxed(cut=50))
    assert begun.sweep() == 0 and whole.exists() and note.exists()


def test_a_second_window_at_work_keeps_its_files(data, tmp_path):
    note, mine = dead(tmp_path, ["a.jxl", "b.jxl"]), begun.Note()
    n = mine.begin(tmp_path, ["a.jxl"])
    a, b = tmp_path / f"{hexed()}_a.jxl.tmp", tmp_path / f"{hexed()}_b.jxl.tmp"
    a.write_bytes(b"at work"), b.write_bytes(b"left")
    assert begun.sweep() == 1 and a.exists() and not b.exists() and note.exists()        # its note waits for the next time
    mine.done(n)
    mine.close()
    assert begun.sweep() == 1 and not a.exists() and not list(begun.place().glob("*.json"))


def test_a_run_of_the_scripts_themselves_keeps_its_files(data, tmp_path, monkeypatch):
    note, f = dead(tmp_path / "x", ["a.jxl"]), tmp_path / "x" / f"{hexed()}_a.jxl.tmp"
    f.parent.mkdir()
    f.write_bytes(b"at work")
    monkeypatch.setattr(others, "at_work", lambda: [(4, ["py.exe", "D:\\jxl\\jxl_tiff_encoder.py", str(tmp_path / "in"), "--mode", "5"])])
    assert begun.sweep() == 0 and f.exists() and note.exists()
    monkeypatch.setattr(others, "at_work", lambda: [])
    assert begun.sweep() == 1


def test_what_is_begun_after_the_question_stays(data, tmp_path, monkeypatch):
    """Nobody was at work when it was asked; a .bat that starts in that instant writes its own."""
    note, f = dead(tmp_path, ["a.jxl"]), tmp_path / f"{hexed()}_a.jxl.tmp"

    def nobody():
        time.sleep(0.05)
        f.write_bytes(b"at work")
        return []
    monkeypatch.setattr(others, "at_work", nobody)
    assert begun.sweep() == 0 and f.exists() and note.exists()


ENC = "D:\\j\\jxl_tiff_encoder.py"


@pytest.mark.parametrize("words,at,yes", [
    (["py.exe", ENC, "E:\\Trip\\TIFF"], "", True),                                          # its results may lie beside
    (["py.exe", ENC, "E:\\Trip"], "", True), (["py.exe", ENC, "E:\\Trip\\JXL\\deep"], "", True),
    (["python3.12.exe", ENC, "E:\\Other\\TIFF"], "", False), (["python3.12.exe", ENC, "E:\\Other\\TIFF", "E:\\Trip\\JXL", "--mode", "2"], "", True),
    (["py.exe", ENC, "TIFF16", "--mode", "6"], "E:\\Trip", True), (["py.exe", ENC, "TIFF16", "--mode", "6"], "E:\\Other", False), (["py.exe", ENC, "TIFF16"], "", True),
    (["py.exe", "D:\\j\\jxl_photo.py", "--run-preset", "X"], "", False), (["py.exe", ENC, "--serve", "--mode", "0"], "", True), (["py.exe", ENC], "", True)])
def test_who_works_around_a_folder(monkeypatch, words, at, yes):
    monkeypatch.setattr(others, "where", lambda pid: at)
    assert others.scripts_around("E:\\Trip\\JXL", [(4, words)]) is yes


@pytest.mark.parametrize("out,given,more,yes", [
    ("E:\\Trip\\_EXPORT\\16B_JXL\\Day1", "E:\\Trip\\_EXPORT\\TIFF16\\Day1", ["--mode", "6"], True), ("E:\\Trip\\_EXPORT\\16B_JXL\\Day1", "E:\\Trip\\_EXPORT\\TIFF16\\Day1", ["--mode=7"], True),
    ("E:\\Trip\\_EXPORT\\16B_JXL\\Day1", "E:\\Trip\\_EXPORT\\TIFF16\\Day1", ["--mode", "5"], False), ("E:\\Trip\\Out\\16B_JXL", "E:\\Trip\\Out\\A\\B", ["--mode", "6", "--export-marker", "Out"], True),
    ("E:\\Trip\\JXL", "E:\\Trip\\_EXPORT\\TIFF16\\Day1", ["--mode", "6"], False), ("E:\\Trip\\JXL", "E:\\Other\\Day1", ["--mode", "6"], False)])      # (a run anywhere else on the drive postpones nothing)
def test_the_modes_of_the_export_folder_write_in_all_of_it(out, given, more, yes):
    assert others.scripts_around(out, [(4, ["py.exe", ENC, given, *more])]) is yes


W, P = ["python.exe", "D:\\gui\\jxl_photo_gui.pyw"], ["C:\\p\\jxl-photo.exe"]


@pytest.mark.parametrize("all_,up,runs", [
    ({5: W, 6: ["python.exe", ENC, "--serve"]}, {6: 5, 5: 1}, 0), ({5: P, 6: [*P, "--child", "share", "D:\\j", "4", "jxl_recompressor.py", "a.jxl"]}, {6: 5}, 0),
    ({5: P, 6: [*P, "D:\\j\\jxl_tiff_encoder.py", "--serve"]}, {6: 5}, 0), ({5: ["python.exe", "D:\\pb\\photo_backup.py"], 6: ["python.exe", ENC, "--serve"]}, {6: 5}, 1),
    ({6: ["python.exe", ENC, "--serve"]}, {6: 77}, 1), ({5: W, 6: ["python.exe", ENC, "E:\\Trip"]}, {6: 5}, 1),                    # (a preset that the window runs)
    ({5: ["C:\\p\\jxl-photo-cui.exe"], 6: ["C:\\p\\jxl-photo-cui.exe", ENC, "E:\\Trip"]}, {6: 5}, 1), ({5: [*P, "encode", "E:\\Trip"]}, {}, 1),
    ({5: ["notepad.exe", ENC, "E:\\Trip"], 6: ["python.exe", "D:\\other.py"], 7: []}, {}, 0)])
def test_whose_run_is_it(monkeypatch, all_, up, runs):
    monkeypatch.setattr(others, "commands", lambda: list(all_.items()))
    monkeypatch.setattr(others, "_parents", lambda: up)
    assert len(others.at_work()) == runs


def test_a_drive_that_is_not_there_keeps_its_note(data, tmp_path, monkeypatch):
    gone = next(f"{c}:" for c in "ZYXWVU" if not os.path.exists(f"{c}:\\"))
    away, lost = dead(gone + "\\Photos", ["a.jxl"]), dead(tmp_path / "removed", ["a.jxl"])
    begun.sweep()
    assert away.exists() and not lost.exists()


def test_a_line_that_was_cut_and_one_that_was_struck_out(data, tmp_path):
    a, b = tmp_path / f"{hexed()}_a.jxl.tmp", tmp_path / f"{hexed()}_b.jxl.tmp"
    a.write_bytes(b"x"), b.write_bytes(b"x")
    dead(tmp_path, ["a.jxl"], more=b'{"done": 1}\n{"n": 2, "at": 0, "folder": ' + json.dumps(str(tmp_path)).encode() + b', "names": ["b.j')
    assert begun.sweep() == 0 and a.exists() and b.exists() and not list(begun.place().glob("*.json"))


def test_the_note_of_many_photos_stays_short(data, tmp_path, monkeypatch):
    monkeypatch.setattr(begun, "LONG", 2000)
    n = begun.Note()
    first = n.begin(tmp_path, ["first.jxl"])
    for i in range(60):
        n.done(n.begin(tmp_path, [f"{i}.jxl"]))
        assert n.path.stat().st_size < 3000
    with begun._gate(1) as mine:
        gone, alive = begun._notes()
        assert mine and not gone and [x["names"][0] for x in alive] == ["first.jxl"]
    n.done(first)
    n.close()
    assert not n.path.exists()


def test_a_script_that_broke_off_leaves_its_note(data, tmp_path, monkeypatch):
    (tmp_path / "a.png").write_bytes(b"x")
    out = tmp_path / "out"

    class Broken:
        alive, script = True, "x"
        child = type("C", (), {"p": type("P", (), {"pid": 1})})

        def job(self, src, folder):
            Path(folder, f"{hexed()}_a.jxl.tmp").write_bytes(b"half")
            raise RuntimeError("it ended")
        close = log = lambda self: ""
    monkeypatch.setattr(engine, "Serve", lambda *a, **k: Broken())
    run = lambda: convert.Run(convert.Plan([library.Item("1", str(tmp_path / "a.png"), "", 1)], "masters", {}, str(out)), lambda ev: None)
    r = run()
    r.wait(30)
    assert len(r.failed) == 1 and len(list(out.iterdir())) == 1 and len(list(begun.place().glob("*.json"))) == 1
    monkeypatch.setattr(convert.Run, "_make", lambda *a: None)        # the next run there takes it away before it begins
    r = run()
    r.wait(30)
    assert not list(out.iterdir()) and not list(begun.place().glob("*.json"))


@needs
def test_killed_in_the_middle_and_run_again(data, tmp_path):
    """As by a power cut: the whole family of processes ends while files are
    being written. The next run finishes all, and nothing is left over."""
    d, out = tmp_path / "in", tmp_path / "out"
    d.mkdir()
    for n in range(4):
        with tifffile.TiffWriter(d / f"s{n}.tif") as t:
            t.write(photo(n, (1500, 2000, 3)), photometric="rgb", software="SilverFast 8")
            t.write(photo(n + 9, (1500, 2000)), photometric="minisblack")
    code = f"""
import sys
sys.path.insert(0, {str(ROOT)!r})
from gui import convert, library
from pathlib import Path
items = [library.Item(f.stem, str(f), "", f.stat().st_size, f.stat().st_mtime_ns) for f in sorted(Path({str(d)!r}).iterdir())]
for i in items: i.pages = [f"{{i.id}}.jxl", f"{{i.id}}_page1.jxl"]
r = convert.Run(convert.Plan(items, "masters", {{"d": 0, "e": 7, "verify": False, "lanes": 2}}, {str(out)!r}), lambda ev: None)
r.wait()
"""
    for _ in range(3):
        p = subprocess.Popen([sys.executable, "-c", code], env=dict(os.environ))
        end = time.time() + 60
        while not list(out.glob("*.tmp")) and p.poll() is None and time.time() < end:
            time.sleep(0.01)
        _script_host.end_tree(p)
        p.wait(30)
    items = [library.Item(f.stem, str(f), "", f.stat().st_size, f.stat().st_mtime_ns) for f in sorted(d.iterdir())]
    for i in items:
        i.pages = [f"{i.id}.jxl", f"{i.id}_page1.jxl"]
    r = convert.Run(convert.Plan(items, "masters", {"d": 0, "e": 1, "verify": False}, str(out)), lambda ev: None)
    r.wait(120)
    assert not r.failed, r.failed
    assert sorted(f.name for f in out.iterdir()) == sorted(x for n in range(4) for x in (f"s{n}.jxl", f"s{n}_page1.jxl"))
    assert not list(begun.place().glob("*.json"))


# The rule that carries it: not later than the last sign of life of the run that is gone.

@pytest.mark.parametrize("last,age,goes", [
    (0, 0, True),                                                      # made while it lived
    (30, 0, False),                                                    # it was gone for half a minute by then: another run's, whatever that is
    (30, 60, True), (30, 29, True), (30, 20, False),
    (None, 60, False), (None, 3000, False), (None, 4000, True),       # no sign: the scripts' own hour
    (30, 0.0001, False), (5000, 4000, True)])                          # (left behind its last sign, and an hour old)
def test_by_the_last_sign_of_life(data, tmp_path, last, age, goes):
    note, f = dead(tmp_path, ["a.jxl"], at=time.time() - 9000, last=last), tmp_path / f"{hexed()}_a.jxl.tmp"
    f.write_bytes(b"x")
    if age:
        aged(f, age)
    assert begun.sweep() == int(goes) and f.exists() is not goes and note.exists() is not goes


def test_the_last_sign_is_the_last_line(data, tmp_path):
    """The clock was set back an hour in the middle of the run: its first signs lie ahead of us."""
    note = dead(tmp_path, ["a.jxl"], at=time.time() - 60, last=30,
                more=b"".join(json.dumps({"alive": 1, "t": time.time() + 3600 + n}).encode() + b"\n" for n in range(3)))
    assert abs(begun._open_in(note)[0]["last"] - (time.time() - 30)) < 5
    f = tmp_path / f"{hexed()}_a.jxl.tmp"
    f.write_bytes(b"another run's, begun after it was gone")
    assert begun.sweep() == 0 and f.exists()
    note.unlink()
    dead(tmp_path, ["a.jxl"], at=time.time() - 60, last=-3600)         # and set back after it: that sign is worth nothing
    assert begun.sweep() == 0 and f.exists()


def test_one_that_is_open_somewhere_stays(data, tmp_path):
    note, f = dead(tmp_path, ["a.jxl"]), tmp_path / f"{hexed()}_a.jxl.tmp"
    with open(f, "wb") as t:
        t.write(b"at work")
        t.flush()
        assert begun.sweep() == 0 and f.exists() and note.exists()
    import ctypes                                                      # and by a program that would let it be deleted under its hands
    k = ctypes.WinDLL("kernel32")
    k.CreateFileW.restype = ctypes.c_void_p
    h = ctypes.c_void_p(k.CreateFileW(str(f), 0x80000000, 7, None, 3, 0, None))
    assert h.value != ctypes.c_void_p(-1).value
    try:
        assert begun.sweep() == 0 and f.exists() and note.exists()
    finally:
        k.CloseHandle(h)
    assert begun.sweep() == 1 and not note.exists()


def test_the_sign_of_life_is_written_while_something_is_made(data, tmp_path, monkeypatch):
    monkeypatch.setattr(begun, "BEAT", 0.05)
    n = begun.Note()
    k = n.begin(tmp_path, ["a.jxl"])
    first = begun._open_in(n.path)[0]["last"]
    until(lambda: begun._open_in(n.path)[0]["last"] > first + 0.2, 10)
    n.done(k)
    time.sleep(0.2)
    assert n.path.stat().st_size == 0                                  # nothing is being made: nothing to tell
    n.begin(tmp_path, ["b.jxl"])
    n.close()
    assert time.time() - begun._open_in(n.path)[0]["last"] < 5         # a script broke off: up to here


def test_one_folder_under_two_names(data, tmp_path):
    (tmp_path / "out").mkdir()
    subprocess.run(["cmd", "/c", "mklink", "/J", str(tmp_path / "link"), str(tmp_path / "out")], check=True, capture_output=True)
    mine = begun.Note()
    n = mine.begin(tmp_path / "link", ["a.jxl"])
    f = tmp_path / "out" / f"{hexed()}_a.jxl.tmp"
    f.write_bytes(b"another window's")
    note = dead(tmp_path / "out", ["a.jxl"])
    try:
        assert begun.sweep() == 0 and f.exists() and note.exists()
        assert others.scripts_around(str(tmp_path / "link"), [(4, ["py.exe", ENC, str(tmp_path / "out" / "x")])])
    finally:
        mine.done(n)
        mine.close()
        os.rmdir(tmp_path / "link")


def test_a_note_that_was_tampered_with_stops_no_other(data, tmp_path):
    dead("E:\\x\0y", ["a.jxl"]), dead(tmp_path, ["a.jxl"], more=b'[1, 2]\n"x"\n{"done": [1]}\n')
    f = tmp_path / f"{hexed()}_a.jxl.tmp"
    f.write_bytes(b"x")
    assert begun.sweep() == 1 and not f.exists() and not list(begun.place().glob("*.json"))


@needs
def test_a_bat_that_writes_into_the_same_folders_is_left_in_peace(tmp_path, monkeypatch):
    """The modes put the window's results where the presets put theirs. A window was killed
    there; now a .bat makes the same files, and other windows open meanwhile. Nobody sees
    the .bat here: the time alone has to do."""
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(others, "at_work", lambda: [])
    d = tmp_path / "Trip" / "a"
    d.mkdir(parents=True)
    for n in range(3):
        tifffile.imwrite(d / f"p{n}.tif", photo(n, (1600, 2200, 3)), photometric="rgb", software="Capture One")
    out = d / "JXL_16bits"
    out.mkdir()
    old, names = out / f"{hexed()}_p1.jxl.tmp", [f"p{n}.jxl" for n in range(3)]
    old.write_bytes(b"left by the window")
    aged(old, 10)
    p = subprocess.Popen(paths.script_command(engine.ENCODER) + [str(tmp_path / "Trip"), "--mode", "3", "--distance", "0", "--effort", "7", "--workers", "2"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=paths.child_env())
    seen, swept, end = 0, 0, time.time() + 120
    try:
        while p.poll() is None and time.time() < end:
            if not list(begun.place().glob("*.json")):
                dead(out, names, at=time.time() - 60, last=5)          # of a window that was killed five seconds ago
            seen += bool([f for f in out.glob("*.tmp") if f != old])
            swept += begun.sweep()
    finally:
        p.poll() is None and p.kill()
    assert p.wait(30) == 0 and seen > 1 and swept == 1 and not old.exists()
    assert {f.name for f in out.iterdir()} == set(names)

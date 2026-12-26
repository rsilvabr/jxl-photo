"""A file of its name is there already: does it hold the photo as it is now? (gui/convert.py: Plan._held)

A name proves nothing. Somebody exports a photo again over itself; a card is copied into the same folder twice, and the
camera counted from 1 again. Then "has a file of that name there already" reads as "done", and whoever empties the folder
has lost his newest photos. So these are counted apart, with their names, in the plan, in the result and in History:

| the photo, and what has its name there                                          | said                       |
|---|---|
| nothing happened since                                                          | is there                   |
| taken at another moment (EXIF), whatever its date: another photo                | holds another photo        |
| saved again after that file was made, whatever the work (TIFF, copies, a scan)  | older                      |
| a TIFF or a JPEG with a new date and the same bytes (touched, a camera on       |                            |
| another time, a copy that kept no dates), as its master or its JXL knows them   | is there                   |
| ... more than SUSPECT of those would have to be read; or a copy, which knows    |                            |
| nothing of the bytes                                                            | older: "may hold"          |
| a JPEG with the JXL it was packed into: the sum in checksums.md5 decides:       |                            |
| ... the same bytes, only the date is new                                        | is there                   |
| ... other bytes, with a new date; with an old one                               | older; holds another       |
| ... too much would have to be read (CHEAP): only those with a new date          | as above                   |
| ... no line about it, not to be checked                                         | by date and moment         |
| a JXL, and the TIFF or the JPEG it was made from lies there: that is older      | is there                   |
| a JXL that is newer than the TIFF that came out of it                           | older                      |
| a JPEG there that is not the one in the JXL                                     | holds another              |
| nothing tells it: an old date, no moment, and more than CHEAP                    | is there (README)          |
| ... but an original of that name was set aside, or deleted for good, since: a   |                            |
| TIFF, and other bytes than those its master was made from                       | holds another              |
"""
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import convert, engine, memory, paths, server, shell  # noqa: E402
from test_gui_results import by_script, needs, tif  # noqa: E402

pytestmark = needs
OLD = time.time() - 9000


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("JXLPHOTO_SETTINGS", "")
    a = server.App(shell.NoShell())
    yield a
    a.close()


def until(f, seconds=90):
    end = time.time() + seconds
    while not f():
        assert time.time() < end
        time.sleep(0.01)


def dated(f, when=OLD, moment=""):
    if moment:
        subprocess.run([paths.tool("exiftool"), "-q", "-overwrite_original", f"-DateTimeOriginal={moment}", str(f)], check=True, capture_output=True)
    os.utime(f, (when, when))


def jpg(f, seed=1, moment="", when=OLD):
    from PIL import Image
    f.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.random.default_rng(seed).integers(0, 255, (48, 64, 3), np.uint8)).save(f, quality=90)
    dated(f, when, moment)


def photo(f, seed=1, moment="", when=OLD):
    tif(f, seed)
    dated(f, when, moment)


def look(app, folder, task, kinds, opts=None, way=None):
    app.open_paths([str(folder)])
    until(lambda: app.col.done)
    app.about_known.wait(60)
    q = {"task": task, "kinds": kinds, "opts": opts or {}, "way": way, "made": kinds}
    end = time.time() + 60
    while (p := app.call("plan", q))["reading"]:
        assert time.time() < end
        time.sleep(0.02)
    return p, q


def go(app, *a, **k):
    p, q = look(app, *a, **k)
    app.call("run", {**q, "seen": p["sign"]})
    until(lambda: not app.run.busy)
    assert not app.run.failed, app.run.failed
    return app.run.public()


def said(p):
    """(to do, there, older, another)"""
    assert p["older_n"] + p["differs_n"] == len(p["old"])
    return p["todo"], p["exists_n"], sorted(x["name"] for x in p["old"] if x["why"] == "why.older"), sorted(x["name"] for x in p["old"] if x["why"] == "why.differs")


WORK = {"masters": ("masters", ["tiff"], {"d": 0, "e": 1, "verify": False}), "sRGB JPEGs": ("srgb", ["tiff"], {"format": "jpeg"}), "sRGB JXLs": ("srgb", ["tiff"], {"format": "jxl", "e": 1}),
        "small ones": ("phone", ["tiff"], {"format": "jpeg", "long": 320}), "lighter": ("light", ["tiff"], {"e": 1})}


@pytest.mark.parametrize("way", [None, {"n": 3}])
@pytest.mark.parametrize("work", WORK)
def test_a_photo_that_was_saved_again(app, tmp_path, work, way):
    d = tmp_path / "Trip"
    for n, x in enumerate("abc"):
        photo(d / f"{x}.tif", n, f"2024:05:0{n + 1} 10:00:00")
    task, kinds, opts = WORK[work]
    r = go(app, d, task, kinds, opts, way)
    assert r["ok"] == 3 and said(look(app, d, task, kinds, opts, way)[0]) == (0, 3, [], [])
    made = {f: f.read_bytes() for f in tmp_path.rglob("*") if f.suffix in (".jxl", ".jpg")}
    photo(d / "a.tif", 7, "2024:05:01 10:00:00", time.time() + 5)      # exported again
    photo(d / "b.tif", 8, "2024:06:09 10:00:00", OLD - 50)             # another card, an old date
    assert said(look(app, d, task, kinds, opts, way)[0]) == (0, 1, ["a.tif"], ["b.tif"])
    photo(d / "new.tif", 9)
    r = go(app, d, task, kinds, opts, way)
    assert (r["ok"], r["exists_n"], r["older_n"], r["differs_n"], [x["name"] for x in r["old"]]) == (1, 1, 1, 1, ["a.tif", "b.tif"])
    assert r["there"] == ("JPEG" if opts.get("format") == "jpeg" else "JXL")
    assert all(f.read_bytes() == b for f, b in made.items())           # nothing is replaced
    until(lambda: len(memory.runs()) == 2)
    past = memory.public()
    assert past["runs"][0]["failed"] == 2 and {(w["name"], w["key"]) for w in past["wait"]} == {("a.tif", "why.older"), ("b.tif", "why.differs")}


@pytest.mark.parametrize("left", [False, True])
def test_a_new_scan_under_the_name_of_an_original_that_left(app, tmp_path, left):
    """It has no moment, and came with an older date from another computer: "there already" would be said of a photo that is in no JXL."""
    d, task = tmp_path / "Rolo [1] 旅", ("masters", ["tiff"], {"d": 0, "e": 1, "verify": False}, {"n": 3})
    for n, x in enumerate(("0001", "0002")):
        photo(d / f"{x}.tif", n)
    assert go(app, d, *task)["ok"] == 2
    if left:                                         # (as the scripts write it: jxl_photo_common.py, _aside_rename)
        st, j = os.stat(tmp_path), tmp_path / paths.ASIDE / "2026-12-20 10-00" / paths.ASIDE_JOURNAL
        lines = [{"at": "start", "format": 1, "holds": "originals", "base": str(tmp_path), "volume": st.st_dev, "base_id": st.st_ino, "folder": j.parent.name}]
        for f in sorted(d.glob("*.tif")):
            jxl = next(tmp_path.rglob(f.stem + ".jxl")).stat()
            lines += [{"at": "going", "source": os.path.relpath(f, tmp_path), "size": f.stat().st_size, "mtime_ns": f.stat().st_mtime_ns, "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
                       "outputs": [{"path": "x", "size": jxl.st_size, "mtime_ns": jxl.st_mtime_ns}]}, {"at": "done", "source": os.path.relpath(f, tmp_path)}]
        j.parent.mkdir(parents=True)
        j.write_text("".join(json.dumps(x) + "\n" for x in lines), "utf-8")
    photo(d / "0001.tif", 7, when=OLD - 50)
    dated(d / "0002.tif", OLD - 50)                  # the same bytes, touched
    assert said(look(app, d, *task)[0]) == ((0, 1, [], ["0001.tif"]) if left else (0, 2, [], []))


def test_what_a_run_says_of_itself(app, tmp_path, monkeypatch):
    """The running count names only what will need a look, and History how many were made at a time, not how many were wished for."""
    monkeypatch.setattr(convert, "lanes_that_fit", lambda plan, n: 1)
    for n in range(3):
        photo(tmp_path / "Trip" / f"{n}.tif", n)
    go(app, tmp_path / "Trip", "masters", ["tiff"], {"d": 0, "e": 1, "verify": False, "lanes": 3})
    until(lambda: len(memory.runs()) == 1)
    assert (app.run.asked, app.run.n, memory.runs()[0]["opts"]["lanes"]) == (3, 1, 1)
    assert app.run.public()["need"] == 0
    app.run.notes += [{"id": "a", "class": "metadata_left_out"}, {"id": "b", "class": "policy"}, {"id": "c", "class": "not_verified"}, {"id": "c", "class": "safety_gate"}]
    assert app.run.public()["need"] == 1


def test_two_windows_and_one_file_of_settings(app, tmp_path):
    """Each wrote all of it as it knew it: the backup's folder chosen in one was gone after the other changed its language."""
    other = server.App(shell.NoShell())
    try:
        app.settings["backup"] = str(tmp_path)
        app.save_settings()
        other.call("settings", {"lang": "pt"})
        app.call("settings", {"theme": "light"})
        kept = json.loads(paths.settings_file().read_text("utf-8"))
        assert (kept["backup"], kept["lang"], kept["theme"]) == (str(tmp_path), "pt", "light")
        paths.settings_file().write_text("{", "utf-8")                          # somebody broke it: written whole again
        app.call("settings", {"theme": "dark"})
        kept = json.loads(paths.settings_file().read_text("utf-8"))
        assert (kept["backup"], kept["theme"]) == (str(tmp_path), "dark") and kept.keys() == app.settings.keys()
    finally:
        other.close()


def test_whose_folder_the_new_files_go_to(app):
    """"What you make here is a separate set, in a new folder" was said of the very folder a routine fills."""
    rows = lambda *dst: [{"src": "E:\\Fotos\\Rolo", "dst": d, "mode": 2 if d else 7} for d in dst]
    app.today.presets = [{"name": "MASTERS", "rows": rows("E:\\Fotos\\Rolo - JXL masters")}, {"name": "LIST", "rows": rows("")}, {"name": "OTHER", "rows": rows("E:\\Fotos\\other")}]
    to = lambda folder, *names: app.today.writes(names or ("MASTERS", "LIST"), folder)
    assert to("e:\\fotos\\rolo - JXL masters\\") and to("E:\\Fotos") and not to("E:\\Fotos\\Rolo - JXL") and not to("E:\\Fotos\\other") and not to("")
    assert not to("E:\\Fotos\\Rolo - JXL masters", "LIST")
    js = (ROOT / "gui" / "web" / "convert.js").read_text("utf-8")
    assert 't(p.way || p.into ? "says.owned_way" : "says.owned"' in js


@pytest.mark.parametrize("name", ["a.tif", "b.jpg"])
def test_photos_that_are_away_for_a_while_are_not_damaged(app, tmp_path, name):
    """Set aside by this very window, moved, their drive unplugged: before their small pictures were made. Then they are back."""
    d, away = tmp_path / "Praia [x] 写真", tmp_path / "away"
    (photo if name == "a.tif" else jpg)(d / name)
    jpg(d / "bad.jpg", 3)
    (d / "bad.jpg").write_bytes((d / "bad.jpg").read_bytes()[:400])              # its header is whole
    app.open_paths([str(d)])
    until(lambda: app.col.done)
    good, bad = (next(i for i in app.col.items if i.name == n) for n in (name, "bad.jpg"))
    d.rename(away)
    assert good.thumb() == b"" and not good.unread
    with pytest.raises(server.Problem) as e:
        app.call("open", {"id": good.id})
    assert e.value.key == "err.gone"
    away.rename(d)
    assert good.thumb() and not good.unread and bad.thumb() == b"" and bad.unread
    p, _ = look(app, d, "masters" if name == "a.tif" else "pack", ["tiff", "jpeg"], {"e": 1})
    assert good.id and [x["name"] for x in p["notfor"]] == ["bad.jpg"] and p["todo"] == 1
    (d / name).write_bytes((d / name).read_bytes()[:300])                        # and what is damaged is still called so
    with pytest.raises(server.Problem) as e:
        app.call("open", {"id": next(i for i in app.col.items if i.name == name).id})
    assert e.value.key != "err.gone"


def test_a_scan_of_several_pages(app, tmp_path):
    from test_gui_pages import scan
    d = tmp_path / "Trip"
    scan(d / "s.tif"), dated(d / "s.tif")
    w = WORK["masters"]
    go(app, d, *w)
    assert said(look(app, d, *w)[0]) == (0, 1, [], [])
    os.utime(d / "s.tif")                                              # only its date is new
    assert said(look(app, d, *w)[0]) == (0, 1, [], [])


def test_a_new_date_alone_is_no_new_version(app, tmp_path, monkeypatch):
    """The scripts go by the bytes, so Sync says "up to date" of them: Convert must not go on calling them older."""
    d, w = tmp_path / "Trip", WORK["masters"]
    for n, x in enumerate("abc"):
        photo(d / f"{x}.tif", n, f"2024:05:0{n + 1} 10:00:00")
    go(app, d, *w)
    ahead = time.time() + 9 * 3600                                     # a camera on another time
    for x in "ab":
        os.utime(d / f"{x}.tif", (ahead, ahead))
    photo(d / "c.tif", 9, "2024:05:03 10:00:00", ahead)                # and this one was really exported again
    assert said(look(app, d, *w)[0]) == (0, 2, ["c.tif"], [])
    convert._asked.clear()
    monkeypatch.setattr(convert, "SUSPECT", 0)                         # too much to read: the date has the word, and the page says "may"
    assert said(look(app, d, *w)[0]) == (0, 0, ["a.tif", "b.tif", "c.tif"], [])


@pytest.mark.parametrize("cheap", [True, False])
@pytest.mark.parametrize("task", ["pack", "masters"])
def test_packed_jpegs(app, tmp_path, monkeypatch, task, cheap):
    d, w = tmp_path / "Card", (task, ["jpeg"], {"e": 1, "verify": True})
    for n in range(5):
        jpg(d / f"DSC_{n}.JPG", n, f"2024:05:0{n + 1} 10:00:00")
    jpg(d / "DSC_5.JPG", 5)
    assert go(app, d, *w)["proven"] == 6
    monkeypatch.setattr(convert, "CHEAP", 1 << 30 if cheap else 0)
    os.utime(d / "DSC_0.JPG")                                          # only its date is new
    jpg(d / "DSC_1.JPG", 21, "2025:01:01 10:00:00", time.time() + 5)   # another photo of that number
    jpg(d / "DSC_2.JPG", 22, "2025:01:02 10:00:00", OLD - 50)          # the same with an old date
    jpg(d / "DSC_3.JPG", 23, "2024:05:04 10:00:00", OLD - 50)          # edited, the date set back
    jpg(d / "DSC_4.JPG", 24, "2024:05:05 10:00:00", time.time() + 5)   # edited
    jpg(d / "DSC_5.JPG", 25, "", OLD - 50)                             # that one says nothing at all
    assert said(look(app, d, *w)[0]) == ((0, 1, ["DSC_4.JPG"], ["DSC_1.JPG", "DSC_2.JPG", "DSC_3.JPG", "DSC_5.JPG"]) if cheap else (0, 3, ["DSC_4.JPG"], ["DSC_1.JPG", "DSC_2.JPG"]))
    if cheap:                                                          # no line about any of them, and nobody wants the check
        (Path(app.col.root).parent / f"Card - {convert.FOLDERS[task]}" / "checksums.md5").unlink()
        convert._asked.clear()
        assert said(look(app, d, task, ["jpeg"], {"e": 1, "verify": False})[0]) == (0, 2, ["DSC_0.JPG", "DSC_4.JPG"], ["DSC_1.JPG", "DSC_2.JPG"])


def test_what_comes_back(app, tmp_path):
    """The TIFF and the JPEG a JXL was made from are older than it: that is as it should be."""
    d = tmp_path / "Trip"
    for n, x in enumerate("abc"):
        photo(d / f"{x}.tif", n, f"2024:05:0{n + 1} 10:00:00")
    by_script(engine.ENCODER, d, tmp_path / "m", "--mode", 0, "--distance", 0, "--effort", 1)
    m = tmp_path / "m"
    go(app, m, "tiff", ["jxl"])
    out = tmp_path / "m - TIFFs"
    assert said(look(app, m, "tiff", ["jxl"])[0]) == (0, 3, [], [])
    os.utime(m / "a.jxl", (time.time() + 9, time.time() + 9))          # made anew since
    photo(out / "b.tif", 30, "2020:01:01 10:00:00", time.time() + 20)
    p = look(app, m, "tiff", ["jxl"])[0]
    assert said(p) == (0, 1, ["a.jxl"], ["b.jxl"]) and p["there"] == "TIFF"
    app.outs["tiff"] = str(d)                                          # where the first ones lie
    monkey = look(app, m, "tiff", ["jxl"])
    app.outs["tiff"] = str(d)
    q = monkey[1]
    until(lambda: not app.call("plan", q)["reading"])
    assert said(app.call("plan", q)) == (0, 3, [], [])


def test_jpegs_that_come_back(app, tmp_path):
    d = tmp_path / "Card"
    for n in range(3):
        jpg(d / f"{n}.jpg", n, f"2024:05:0{n + 1} 10:00:00")
    by_script(engine.TRANSCODER, d, "--mode", 8, "--force-transcode", "--effort", 1)
    p, q = look(app, d, "jpeg", ["jxl"], way={"n": 8})
    assert said(p) == (0, 3, [], [])                                   # the very JPEGs, older than their JXLs
    jpg(d / "1.jpg", 40, "2024:05:02 10:00:00")
    p, q = look(app, d, "jpeg", ["jxl"], way={"n": 8})
    assert said(p) == (0, 2, [], ["1.jxl"]) and p["there"] == "JPEG"


def test_many_are_one_line_in_history_and_never_silent(app, tmp_path):
    d, w = tmp_path / "Trip", WORK["masters"]
    for n in range(5):
        photo(d / f"{n}.tif", n)
    go(app, d, *w)
    for n in range(5):
        photo(d / f"{n}.tif", 50 + n, "", time.time() + 5)
    photo(d / "new.tif", 9)
    go(app, d, *w)
    until(lambda: len(memory.runs()) == 2)
    x, = memory.public()["wait"]
    assert (x["key"], x["a"], x["n_all"], len(x["names"])) == ("why.older_many", 5, 5, 5) and memory.public()["runs"][0]["failed"] == 5


def test_it_is_seen_behind_the_page(app, tmp_path, monkeypatch):
    """Meanwhile the page says so, and nothing begins."""
    import threading
    d, w = tmp_path / "Trip", WORK["masters"]
    photo(d / "a.tif", 1, "2024:05:01 10:00:00")
    go(app, d, *w)
    gate, real = threading.Event(), engine.Probe.ask

    def ask(self, **q):
        if q["op"] == "others":
            gate.wait(30)
        return real(self, **q)
    monkeypatch.setattr(engine.Probe, "ask", ask)
    photo(d / "a.tif", 2, "2024:07:01 10:00:00", OLD - 9)
    photo(d / "b.tif", 3)
    app.open_paths([str(d)])
    until(lambda: app.col.done)
    q = {"task": w[0], "kinds": w[1], "opts": w[2]}
    p = app.call("plan", q)
    assert (p["reading"], p["checking"], p["todo"], p["exists_n"], p["old"]) == (True, 1, 0, 0, [])
    with pytest.raises(convert.Problem, match="err.nothing"):
        app.call("run", {**q, "seen": p["sign"]})
    gate.set()
    until(lambda: not app.call("plan", q)["reading"])
    assert said(app.call("plan", q)) == (1, 0, [], ["a.tif"])


def test_the_sums_are_read_as_they_stand(tmp_path):
    """The last line about a name counts; and a name that begins with a space is found."""
    (tmp_path / "a.jxl").write_bytes(b"x"), (tmp_path / "a.jpg").write_bytes(b"photo")
    import hashlib
    good = hashlib.md5(b"photo").hexdigest()
    ask = lambda n="a.jxl": engine.probe.ask(op="packed", jpeg=str(tmp_path / "a.jpg"), jxl=str(tmp_path / n))["same"]
    assert ask() == "none"
    for text, want in ((f"{good}  a.jxl\n", True), (f"{good}  a.jxl\n{'0' * 32}  a.jxl\n", False), (f"{'0' * 32}  a.jxl\n{good} *a.jxl\n", True), (f"# {good}  a.jxl\n", "none"), (f"{good}   a.jxl\n", True)):
        (tmp_path / "checksums.md5").write_text(text, "utf-8")
        assert ask() is want or ask() == want == "none", text
    assert ask(" a.jxl") is True


@pytest.mark.parametrize("way", [None, {"n": 2}])
@pytest.mark.parametrize("killed", [False, True])
def test_the_next_day_the_folder_is_proposed_again(app, tmp_path, way, killed):
    """Chosen with "Change the folder". Else the rest of the photos would go beside the others."""
    from gui import begun
    d, far = tmp_path / "Trip", tmp_path / "other drive"
    far.mkdir()
    for n in range(3):
        photo(d / f"{n}.tif", n)
    ask = lambda a, **k: a.call("ways", {"task": "masters", "kinds": ["tiff"], "opts": WORK["masters"][2], "hint": True, **k})["hint"]
    app.shell.pick_folder = lambda title: str(far)
    look(app, d, *WORK["masters"])
    assert ask(app) is None                                            # nothing was ever chosen
    q = {"task": "masters", "kinds": ["tiff"], "opts": WORK["masters"][2], "way": way}
    app.call("out", {"task": "masters", **({"way": 2} if way else {})})
    if killed:                                                         # its program was ended in the middle
        p = convert.plan_of(app, q)
        n = begun.Note(memory.begun(p, time.time()), lambda: {"ok": 1})
        n.begin(far, ["0.jxl"])
        n.over.set(), n.f.close()
        begun.sweep()
    else:
        app.call("run", {**q, "seen": app.call("plan", q)["sign"]})
        until(lambda: not app.run.busy and memory.runs())
    b = server.App(shell.NoShell())
    try:
        look(b, d, *WORK["masters"])
        h = ask(b)
        assert (h["k"], h["out"], h["n"]) == ("folder", str(far), 2 if way else None)
        assert b.call("out", {"task": "masters", "last": True}) == {"out": str(far), "n": h["n"]} and (ask(b) or {}).get("k") != "folder"
        until(lambda: not b.call("plan", q)["reading"])
        p = b.call("plan", q)
        assert p["out"] == str(far) and p["exists_n"] == (0 if killed else 3)
        look(b, tmp_path / "Trip", *WORK["sRGB JPEGs"])
        assert ask(b, task="srgb") is None                             # another kind of work
        photo(tmp_path / "Second" / "x.tif", 5)
        look(b, tmp_path / "Second", *WORK["masters"])
        assert ask(b) is None                                          # other photos
        far.rename(tmp_path / "gone")
        look(b, d, *WORK["masters"])
        assert (ask(b) or {}).get("k") != "folder"
        with pytest.raises(convert.Problem, match="err.gone"):
            b.call("out", {"task": "masters", "last": True})
    finally:
        b.close()


def test_no_size_is_said_of_half_the_photos(app, tmp_path):
    d, heard = tmp_path / "Trip", []
    photo(d / "a.tif")
    look(app, d, *WORK["masters"])
    app.notify = lambda ev: heard.append(ev) if ev["t"] == "estimate" else None
    for done in (False, True):
        app.col.done = done
        app.call("estimate", {"d": 0.1, "e": 1, "kinds": ["tiff"], "copies": False})
        until(lambda: heard)
        assert bool(heard.pop()["r"]) is done


def test_a_share_keeps_its_strokes():
    from gui import library, ways
    i = library.Item("1", r"\\127.0.0.1\E$\T\Photos\a.tif", "", 1)
    p = convert.Plan([i], "masters", {}, r"\\127.0.0.1\E$\T\Out", source=r"\\127.0.0.1\E$\T\Photos")
    p.todo, p.way = [(i, r"\\127.0.0.1\E$\T\Photos\JXL", "a.jxl")], {"n": 3, "sub": ""}
    p.opened = True
    names = [x["name"] for x in ways.tree(p, [r"\\127.0.0.1\E$\T\Elsewhere"])]
    assert names[0].startswith("\\\\127.0.0.1\\E$\\T\\Photos"), names

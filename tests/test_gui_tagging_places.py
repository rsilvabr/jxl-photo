"""photo-origin-tag in Sync, and where JXLs of originals were put (gui/jxl_places.py, converted.py,
absent.py): the file that remembers it, whoever put them there, and what is said of a photo in every
state of such a place. A file is marked only when no JXL is known that was made from it as it is now. A place
that has got JXLs of these photos and has them no more is "can't tell", never "none". Only a line that was in a
list and is not known to have run ("lines before") has got none: gone, or empty, it says nothing.

    the place is known from: a conversion; a line of Sync whose list names another folder now; what History,
    counts.json and lines.json knew before there was this file (HOW). All go one way: the same answers.

    state of the place (STATES)               TIFF       JPEG       the card names
    there                                     its JXL    its JXL    -
    there, exported again since               marked     marked     -            (the JXL says other bytes)
    there, a new date only                    its JXL    its JXL    -            (the same bytes)
    there, newer photo, JXL says nothing      marked     its JXL    -            (TIFF: by the dates, as the scripts do)
    gone from its own disk                    can't tell can't tell the folder   (moved to the backup disk, renamed, deleted)
    there, and this photo's JXL is not in it  can't tell can't tell the folder   (taken out, or never made)
    its disk is away                          can't tell can't tell the disk
    another disk has its letter               can't tell can't tell the disk
    another disk, and the folder is there     can't tell can't tell the disk     (backup disks that take turns)
    can't be read                             can't tell can't tell the folder
    a conversion is at it                     can't tell can't tell that
    it was at it, and its window died         can't tell can't tell the folder   (nobody knows how far it came)
    its disk is away, the photo is newer      marked     marked     -

"its JXL": left alone, whatever the options say. The file itself: broken, held by another program, not
there yet, written by two windows at once, cut in the middle, and how it grows.

And the other two ways in which a mark could be wrong: a conversion that begins while originals are marked,
and an export of which an original was set aside (absent.py)."""
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

import gui_aside_helper as aside_helper  # noqa: E402
from gui import absent, converted, jxl_places, masters_of, memory, others, paths, routine, server, shell, switches, tagging, today  # noqa: E402
from test_gui_lines import lib  # noqa: E402,F401
from test_gui_order import FOUR, four  # noqa: E402,F401
from test_gui_routine import app, jxls, kit, look, play, real, until  # noqa: E402,F401
from test_gui_tagging import back, exports, mine, numbers, of4, only_ours, press, said, tag, their, two, with_it  # noqa: E402,F401
from test_gui_tagging_disk import Asks, asks, packed  # noqa: E402,F401
from test_gui_tagging_history import converts, entry, opened, places  # noqa: E402,F401
from test_gui_today import needs  # noqa: E402

pytestmark = [pytest.mark.skipif(os.name != "nt", reason="Windows")]
EXPORT = "2024/Kyoto/_EXPORT"
NOBODY = next(c for c in "ONQ" if not os.path.exists(c + ":\\"))           # a letter that is not here, and that the tests with a drive of their own take last


# --- the table, asked of the scripts alone ------------------------------------------------------------------------------------

HOW = ("a conversion", "a line of Sync", "History before", "counts before", "lines before")
STATES = {                                           # (of the TIFF, of the JPEG, what the card names)
    "there": ("lone", "lone", None), "exported again": ("none", "none", None), "new date only": ("lone", "lone", None), "says nothing": ("none", "lone", None), "gone": ("unknown", "unknown", "gone"), "not in it": ("unknown", "unknown", "less"),
    "away": ("unknown", "unknown", "away"), "other disk": ("unknown", "unknown", "other"), "other disk, folder there": ("unknown", "unknown", "other"), "unread": ("unknown", "unknown", "unread"),
    "at work": ("unknown", "unknown", "work"), "died at work": ("unknown", "unknown", "less"), "away, newer photo": ("none", "none", None)}


class Place(Asks):
    """A TIFF and a JPEG, and the folder `out` that got their JXLs, by one of HOW. The JXLs are made of what says whose they are, and no more."""

    def lay(self, how, out):
        self.preset("MASTERS", self.lib, mode=6)
        self.preset("PACK", self.lib, self.lib / "never", mode=2, to="", kind="jpeg")
        self.t, self.j = self.tiff(f"{EXPORT}/T/t.tif", 7200), self.file(f"{EXPORT}/J/j.jpg", 7200)
        self.out, self.how = Path(out), how
        src, key = self.lib / "2024", lambda dst: f"{jxl_places.norm(str(self.lib / '2024'))}|{jxl_places.norm(str(dst))}|2|_export||"
        self.at = self.out if how != "a conversion" and how != "History before" else self.out / f"{EXPORT[5:]}"
        run = [entry(self.out, src, t, **opened(src)) for t in ("masters",)]
        if how == "a conversion":
            jxl_places.end(jxl_places.begin(jxl_places.of_run(run[0])), run[0]["end"])
        elif how == "a line of Sync":
            p = [{"name": n, "origin": o, "dest": "jxl", "rows": [{"src": str(src), "dst": str(self.out), "mode": 2}]} for n, o in (("MASTERS", "tiff"), ("PACK", "jpeg"))]
            for x in p:
                jxl_places.end(jxl_places.begin(jxl_places.of_preset(x, 0)), run[0]["end"])
        else:
            paths.data_dir().mkdir(parents=True, exist_ok=True)
            who, x = os.path.normcase(str(self.kit.folder)), {"s": "made", "at": run[0]["end"], "ran": True, "todo": 1, "over": 0, "same": 0}
            for f, d in {"History before": (memory.file(), {"runs": [dict(run[0], id="1")]}), "counts before": (today.counts_file(), {who: {"lines": {n: {key(self.out): x} for n in ("MASTERS", "PACK")}}}),
                         "lines before": (switches.file(), {"schema": 2, "folders": {who: {n: {"all": False, "off": {}, "known": [key(self.out)]} for n in ("MASTERS", "PACK")}}})}.items():
                if f == how:
                    d[0].write_text(json.dumps(d[1]), "utf-8")
            assert jxl_places.start()

    def jxl(self, photo, age=3600, sums=True):
        """Beside it, or in the folder that is right for this way."""
        d = self.at / photo.parent.name if self.how in ("a conversion", "History before") else self.at
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"{photo.stem}.jxl"
        if photo.suffix == ".jpg":
            f.write_bytes(b"\0\0\0\x0cJXL \r\n\x87\n\0\0\0\x08jbrd")
            if sums:
                (d / "checksums.md5").write_text(f"{hashlib.md5(photo.read_bytes()).hexdigest()}  {f.name}\n", "utf-8")
        else:
            f.write_bytes(b"\0\0\0\x0cJXL \r\n\x87\n")
        os.utime(f, (time.time() - age,) * 2)
        return f

    def both(self):
        got = self.says()
        return next(v for k, v in got.items() if k.endswith("t.tif")), next(v for k, v in got.items() if k.endswith("j.jpg"))


@pytest.fixture
def place(kit, tmp_path, monkeypatch):               # noqa: F811
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    return Place(kit, tmp_path)


def noted(change):
    """change(each place) in the file."""
    d = json.loads(jxl_places.file().read_text("utf-8"))
    for p in d["places"]:
        change(p)
    jxl_places.file().write_text(json.dumps(d), "utf-8")


@needs
@pytest.mark.parametrize("state", STATES)
@pytest.mark.parametrize("how", HOW)
def test_every_state_of_a_place(place, tmp_path, how, state):
    out = tmp_path / "far" / "jxls"
    out.mkdir(parents=True)
    place.lay(how, out)
    if state in ("there", "exported again", "new date only", "says nothing"):
        t, j = place.jxl(place.t), place.jxl(place.j, sums=state != "says nothing")
        if state == "new date only":                 # (the sum of a TIFF is a tag that the encoder writes)
            t.unlink()
            subprocess.run([sys.executable, str(place.kit.folder / "jxl_tiff_encoder.py"), str(place.t), str(t.parent), "--mode", "2", "--effort", "1"], check=True, capture_output=True, env=paths.toolkit_env(paths.logs_dir(), str(place.kit.folder)))
            os.utime(t, (time.time() - 3600,) * 2)
        if state == "exported again":
            place.t.write_bytes(place.t.read_bytes() + b"more"), place.j.write_bytes(b"another export")
        if state != "there":
            for f in (place.t, place.j):
                os.utime(f, (time.time() - 60,) * 2)
    elif state == "gone":
        out.rmdir()
    elif state == "not in it":
        (out / "another.jxl").write_bytes(b"x")
    elif state.startswith("away"):
        noted(lambda p: p.update(folder=f"{NOBODY}:\\jxls", real=f"{NOBODY.lower()}:\\jxls", disk=1234))
        if state.endswith("newer photo"):
            places(lambda s: s.update(until=time.time() - 9000))
    elif state.startswith("other disk"):
        noted(lambda p: p.update(disk=p["disk"] + 1))
        if not state.endswith("there"):
            out.rmdir()
    elif state == "unread":                          # a folder in it that leads to a disk that is away
        import _winapi
        (tmp_path / "disk").mkdir()
        inner = place.at / "T" if how in ("a conversion", "History before") else out / "Kyoto"
        inner.parent.mkdir(parents=True, exist_ok=True)
        if how in ("a conversion", "History before"):
            _winapi.CreateJunction(str(tmp_path / "disk"), str(inner)), _winapi.CreateJunction(str(tmp_path / "disk"), str(place.at / "J"))
        else:
            _winapi.CreateJunction(str(tmp_path / "disk"), str(inner))
        (tmp_path / "disk").rmdir()
    elif state.endswith("at work"):
        run = jxl_places.new_run() if state == "at work" else "1-1-gone"
        places(lambda s: s.update(until=None, busy={run: time.time()}))
    want = STATES[state] if how != "lines before" or state not in ("gone", "not in it") else ("none", "none", None)
    got = place.both()
    named = {why for *_, why in place.past}
    assert (*got, next(iter(named), None)) == want and len(named) <= 1, place.past
    if want[2] in ("away", "other"):
        assert {w.lower() for w, *_ in place.past} == {f"{NOBODY}:".lower() if want[2] == "away" else str(out)[:2].lower()}
        assert {by for _, _, by, _ in place.past} == ({""} if how in ("a conversion", "History before") else {"MASTERS", "PACK"})


@needs
@pytest.mark.parametrize("many", [False, True])
def test_single_photos_that_were_opened(place, tmp_path, many):
    """Only those that were opened are held back; of more than a few nobody knows the names any more, and their folder is."""
    place.lay("a conversion", tmp_path / "nothing")
    jxl_places.file().unlink()
    some = [place.j, *([place.j.with_name(f"{n}.jpg") for n in range(jxl_places.NAMES)] if many else [])]
    other = place.file(f"{EXPORT}/J/other.jpg", 7200)
    memory.add(entry(f"{NOBODY}:\\out", place.lib / "2024", **opened(*some)))
    says = lambda: {Path(k).stem: v for k, v in place.says().items() if k.endswith(".jpg")}
    assert says() == {"j": "unknown", "other": "unknown" if many else "none"}
    noted(lambda p: p.update(folder=str(tmp_path / "out"), real=jxl_places.norm(str(tmp_path / "out")), disk=jxl_places.disk_of(str(tmp_path))[0]))
    (tmp_path / "out").mkdir()                       # its disk is there, and a JXL of another photo of that name lies in it
    (tmp_path / "out" / "other.jxl").write_bytes(b"\0\0\0\x0cJXL \r\n\x87\n\0\0\0\x08jbrd")
    (tmp_path / "out" / "checksums.md5").write_text(f"{hashlib.md5(b'another').hexdigest()}  other.jxl\n", "utf-8")
    assert says() == {"j": "unknown", "other": "unknown" if many else "none"}
    (tmp_path / "out" / "checksums.md5").write_text(f"{hashlib.md5(other.read_bytes()).hexdigest()}  other.jxl\n", "utf-8")
    assert says() == {"j": "unknown", "other": "lone"}       # known by its sum, whoever was opened


HAND = {                                             # what a person does: (of the TIFF, of the JPEG, what the card names)
    "the folder of JXLs renamed": ("unknown", "unknown", "gone"), "the folder of JXLs moved": ("unknown", "unknown", "gone"), "a folder in it renamed": ("unknown", "lone", "less"), "two JXLs taken out": ("unknown", "unknown", "less"),
    "a JXL renamed": ("unknown", "unknown", "less"), "the event renamed": ("unknown", "lone", "less"), "the event moved": ("unknown", "lone", "less"), "all that was converted renamed": ("lone", "lone", None),
    "the event moved out of it": ("unknown", "lone", "less"), "renamed, and another one converted in its place": ("unknown", "lone", "less"),
    "that moved below another folder": ("lone", "lone", None), "that renamed, and the folder of JXLs moved": ("unknown", "unknown", "gone"), "that copied elsewhere": ("lone", "lone", None), "that copied elsewhere, by another name": ("unknown", "lone", "less")}


@needs
@pytest.mark.parametrize("what", HAND)
def test_what_a_person_does_with_the_folders(place, tmp_path, what):
    """JXLs were put there. Wherever they or their photos are now: never "none"."""
    import shutil
    out, a = place.lib / "2024 - JXL masters", place.lib / "2024"
    place.lay("a conversion", out)
    j = [place.jxl(place.t), place.jxl(place.j)]
    assert place.both() == ("lone", "lone") and place.past == []
    go = lambda f, to: (to.parent.mkdir(parents=True, exist_ok=True), shutil.move(f, to))
    if what.endswith("folder of JXLs renamed"):
        go(out, place.lib / "JXL backup")
    elif what.endswith("folder of JXLs moved"):
        go(out, tmp_path / "backup disk" / out.name)
    elif what == "a folder in it renamed":
        go(out / "Kyoto", out / "Kyoto, the last day")
    elif what == "two JXLs taken out":
        [go(f, tmp_path / "best" / f.name) for f in j]
    elif what == "a JXL renamed":
        [go(f, f.with_stem(f.stem + " best")) for f in j]
    elif what == "the event moved out of it":
        go(a / "Kyoto", place.lib / "Best of" / "Kyoto")
    elif what.startswith("renamed, and another"):
        go(a / "Kyoto", a / "Kyoto then")
        place.file(f"{EXPORT}/J/new.jpg"), jxl_places.end(jxl_places.begin(jxl_places.of_run(entry(out, a, "masters", **opened(a)))), time.time() - 3000)
    elif what.startswith("the event"):
        go(a / "Kyoto", a / "Kyoto, the last day" if what.endswith("renamed") else a / "Japan" / "Kyoto")
    if what.startswith(("all that", "that renamed")):
        go(a, place.lib / "photos of 2024")
    elif what == "that moved below another folder":
        go(a, place.lib / "photos" / "2024")
    elif what.startswith("that copied"):             # onto another disk: new numbers, and one of the two dates is new
        shutil.copytree(a, place.lib / "library" / ("2024" if what.endswith("elsewhere") else "of that year")), shutil.rmtree(a)
    want = HAND[what]
    if what.startswith("that renamed, and"):
        place.file("2024/Osaka/_EXPORT/J/new.jpg")   # a new folder with the old name: the photos of the one from then are known by its number
        jxl_places.add(jxl_places.of_run(entry(out, a, "masters", **opened(a))))
        assert len({s["id"] for p in places() for s in p["of"]}) == 2
    assert (*place.both(), next((x[3] for x in place.past), None)) == want and len(place.past) <= 1, place.past


@needs
def test_an_event_that_was_renamed_holds_no_other_back(place, tmp_path):
    """Each event has a folder _EXPORT\\J: one that is not at its place any more says nothing of all the others."""
    place.lay("a conversion", tmp_path / "nothing")
    jxl_places.file().unlink()
    e = place.lib / "2024" / "Osaka"
    place.file("2024/Osaka/_EXPORT/J/o.jpg", 7200)
    jxl_places.add([x for k in ("J", "T") for x in jxl_places.of_line(["jpeg", "tiff"], "PACK", str(e / "_EXPORT" / k), str(tmp_path / "far" / k), 2, 1, time.time() - 3600)])
    os.rename(e, e.with_name("Osaka, the last day"))
    assert place.both() == ("none", "none")
    got = place.says()
    assert next(v for k, v in got.items() if k.endswith("o.jpg")) == "unknown" and {x[3] for x in place.past} == {"gone"}      # by the number of its folder


@needs
def test_a_jpeg_is_known_by_its_sum_however_new_its_dates_are(place, tmp_path):
    """A library that was copied without its dates, and a JXL that was taken out: checksums.md5 has the sum still."""
    out = tmp_path / "far"
    place.lay("a conversion", out)
    place.jxl(place.t)
    f = place.jxl(place.j)
    places(lambda s: s.update(until=time.time() - 9000))
    os.utime(place.j), os.utime(place.t)
    f.unlink()
    assert place.both()[1] == "unknown" and place.past[0][3] == "less"
    place.j.write_bytes(b"another export")           # that one it has never seen
    assert place.both()[1] == "none"


@needs
def test_the_disk_has_another_letter(kit, tmp_path, monkeypatch):                                  # noqa: F811
    """Photos and JXLs on a disk that was N: and is B: now, and the lists were changed to B:. (JXLGUI_LETTERS: the
    drives that a test may ask. One test, and no two at once: there is one B:.)"""
    from test_gui_tagging import drive
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    assert set(jxl_places.letters()) <= {"B:", "E:", "Q:"}
    was, now = next(c for c in "NMP" if not os.path.exists(c + ":\\")), "B"
    (tmp_path / "disk").mkdir()
    try:
        drive(was, tmp_path / "disk")
        x = Place(kit, tmp_path)
        x.lib = Path(was + ":\\")
        x.lay("a conversion", was + ":\\2024 - JXL masters")
        x.jxl(x.t), x.jxl(x.j)
        assert x.both() == ("lone", "lone")
        drive(was)
        drive(now, tmp_path / "disk")
        x.lib = Path(now + ":\\")
        x.preset("MASTERS", x.lib, mode=6), x.preset("PACK", x.lib, x.lib / "never", mode=2, to="", kind="jpeg")
        assert x.both() == ("lone", "lone") and x.past == []
        os.rename(tmp_path / "disk" / "2024 - JXL masters", tmp_path / "disk" / "backup")
        assert x.both() == ("unknown", "unknown")
    finally:
        for c in (was, now):
            if os.path.exists(c + ":\\"):
                drive(c)


@needs
def test_a_master_beside_its_tiff_is_there_whatever_else_may_be_away(place):
    """And the option must not reach it: the one that is away would no longer be of it."""
    place.lay("a conversion", f"{NOBODY}:\\backup")
    place.preset("MASTERS", place.lib, mode=6, to="M")
    place.file(f"{EXPORT}/M/t.jxl", 3600)
    assert place.both() == ("there", "unknown") and [v for k, v in place.doubt.items() if k.endswith("t.tif")] == [True]
    x = tagging.States({"t.tif": {"s": "there", "by": [["MASTERS", 1, "there"]], "paths": ["t.tif"], "doubt": True}, "u.tif": {"s": "there", "by": [["MASTERS", 1, "there"]], "paths": ["u.tif"], "doubt": False}}, {})

    class Steps:
        def keys_of(self, p): return ["k"]
        def off_keys(self, p): return set()
        def by_name(self, n): return {"name": n}
    t = tagging.Tag(Steps())
    t.steps = lambda: ["MASTERS"]
    got = {k: v["s"] for k, v in t._kept_by(x).files.items()}
    assert got == {"t.tif": "lone", "u.tif": "there"} and tagging.slot({"path": "t.tif", "action": "write", "s": "lone"}, True) == "there" and not tagging.free({"path": "t.tif"}, "lone", True)


@pytest.mark.parametrize("error", [PermissionError(13, "locked"), OSError(22, "not ready"), OSError(5, "I/O")])
def test_a_drive_that_answers_with_an_error_is_not_empty(monkeypatch, error):
    """A locked disk, one that is not ready: its letter is there, and that is all."""
    was = os.stat

    def stat(p, *a, **k):
        if str(p).upper().startswith(f"{NOBODY}:"):
            raise error
        return was(p, *a, **k)
    masters_of._reached.clear()
    monkeypatch.setattr(os, "stat", stat)
    try:
        assert masters_of.reached(f"{NOBODY}:\\masters\\2024") is False and masters_of.reached(str(ROOT / "none" / "deep")) is True
        assert jxl_places.disk_of(f"{NOBODY}:\\masters")[0] is None and jxl_places.disk_of(str(ROOT / "none" / "deep"))[0] == was(ROOT).st_dev & 0xFFFFFFFF
    finally:
        masters_of._reached.clear()


# --- the file -------------------------------------------------------------------------------------------------------------------

def test_the_places_are_read_before_any_folder(monkeypatch):
    """A JXL that lands between the look into its folder and the reading of the file, by a run that ends in
    between, would be seen by neither."""
    text = (ROOT / "gui" / "masters_of.py").read_text("utf-8").split("def run(folder):")[1]
    assert text.index("converted.known()") < min(text.index(x) for x in ("quick.TREE", "presets._preset", "place(f)", "w._place"))


@needs
@pytest.mark.parametrize("how", ["broken", "another shape", "held"])
def test_a_file_that_cannot_be_read_is_no_empty_one(place, tmp_path, how):
    (tmp_path / "out").mkdir()
    place.lay("a conversion", tmp_path / "out")
    f, held = jxl_places.file(), None
    good = f.read_text("utf-8")
    if how == "held":
        held = subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", f"$f = [IO.File]::Open('{f}', 'Open', 'Read', 'None'); 'held'; [Console]::In.ReadLine() | Out-Null; $f.Close()"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        assert held.stdout.readline().strip() == "held"
    else:
        f.write_text(good[:-20] if how == "broken" else json.dumps({"schema": 1, "places": 3}), "utf-8")
    try:
        assert place.both() == ("unknown", "unknown") and place.past == [["", 0, "", "lost"]]
        if held:
            assert jxl_places.begin(jxl_places.of_line(["tiff"], "X", str(tmp_path), str(tmp_path / "o"), 2, 0)) is None      # nothing is written over it, and whoever began it is told
    finally:
        if held:
            held.communicate("\n")
    if held:
        assert f.read_text("utf-8") == good and place.both() == ("unknown", "unknown") and [x[3] for x in place.past] == ["less"]      # it can be read again: that folder is there, and empty
        return
    assert jxl_places.start()                        # the next window: it begins anew, and says from when on it knows
    d = json.loads(f.read_text("utf-8"))
    assert time.time() - d["lost"] < 60 and f.with_suffix(".broken").exists()
    assert place.both() == ("unknown", "unknown") and [x[3] for x in place.past] == ["lost"] and place.past[0][1] == d["lost"]
    d["lost"] = time.time() - 9000                   # what came later than that is known in full
    f.write_text(json.dumps(d), "utf-8")
    assert place.both() == ("none", "none")


def test_the_first_one_takes_over_what_was_known(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    paths.data_dir().mkdir()
    a, at = str(tmp_path / "2024"), time.time() - 500
    k = lambda src, dst, mode: f"{jxl_places.norm(src)}|{jxl_places.norm(dst) if dst else ''}|{mode}|_export|a|b"
    b = [str(tmp_path / f"out {n}") for n in range(9)]
    memory.file().write_text(json.dumps({"runs": [dict(entry(b[0], a, "masters", **opened(a)), id="1"), dict(entry(b[1], a, "srgb", **opened(a)), id="2"), {**entry("", ""), "id": "3", "kind": "run", "task": "OLD", "lines": [k(a, b[2], 2), k(a, "", 7)]}]}), "utf-8")
    today.counts_file().write_text(json.dumps({"x:\\kit": {"counts": {"M": {"lines": {k(a, b[3], 0): "sum"}}}, "lines": {"M": {k(a, b[4], 2): {"s": "none", "at": at, "same": 5, "todo": 0, "over": 0}, k(a, b[5], 2): {"s": "todo", "at": at, "same": 0, "over": 0, "todo": 7, "ran": False}}}, "off": 3}}), "utf-8")
    switches.file().write_text(json.dumps({"schema": 2, "folders": {"own": {"M": {"known": [k(a, b[6], 2), "d:\\an event"], "off": {k(a, b[7], 2): {}}}}}}), "utf-8")
    assert jxl_places.start()
    d = jxl_places.read()
    assert sorted(p["folder"][-1] for p in d["places"]) == ["0", "2", "3", "4", "6", "7"] and d["lost"] == 0, "not a copy, not a mode that finds its own place, not a line where nothing was made yet"
    assert {s["until"] for p in d["places"] for s in p["of"] if p["folder"].endswith("4")} == {at}
    was = jxl_places.file().read_bytes()
    memory.clear()
    assert jxl_places.start() and jxl_places.file().read_bytes() == was
    jxl_places.file().unlink()
    memory.file().write_text("{", "utf-8")           # one of them is broken: what stood in it is lost
    assert jxl_places.start() and jxl_places.read()["lost"]


@needs
def test_neither_two_hundred_entries_nor_clearing_history_take_it(place, tmp_path):
    (tmp_path / "out").mkdir()
    place.lay("a conversion", tmp_path / "out")
    jxl_places.file().unlink()
    place.jxl(place.t), place.jxl(place.j)
    memory.add(entry(tmp_path / "out", place.lib / "2024", "masters", **opened(place.lib / "2024")))
    for n in range(memory.RUNS):
        memory.add({"kind": "look", "task": "MASTERS", "at": time.time(), "spent": 1, "from": "x", "folder": "", "state": "ok", "say": "good", "total": None, "logs": [], "left_out": [], "said": [], "items": []})
    assert not [r for r in memory.runs() if r["kind"] == "convert"] and place.both() == ("lone", "lone")
    memory.clear()
    assert not memory.runs() and place.both() == ("lone", "lone")


def test_an_earlier_version_goes_on_beside_this_file(tmp_path, monkeypatch):
    """Its conversions stand only in its History and in its notes: each look takes them over."""
    from gui import begun
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    a, folders = tmp_path / "2024", lambda: {os.path.basename(p["folder"]): [(s["until"], len(s["busy"])) for s in p["of"]] for p in jxl_places.read()["places"]}
    memory.add(entry(tmp_path / "mine", a, **opened(a), put=""))
    was = jxl_places.file().read_bytes()
    assert jxl_places.start() and jxl_places.file().read_bytes() == was
    old = dict(entry(tmp_path / "old", a, "masters", **opened(a)), id="x")
    memory.file().write_text(json.dumps({"runs": [*memory.runs(), old]}), "utf-8")
    note = begun.Note({k: v for k, v in entry(tmp_path / "at work", a, **opened(a)).items() if k != "end"}, dict)
    note.begin(tmp_path / "at work", ["a.jxl"])
    try:
        assert jxl_places.start() and folders() == {"mine": folders()["mine"], "old": [(old["end"], 0)], "at work": [(None, 1)]}
        was = jxl_places.file().read_bytes()
        assert jxl_places.start() and jxl_places.file().read_bytes() == was, "only once"
    finally:
        note.close()
    over = dict(entry(tmp_path / "at work", a, **opened(a)), id="y")                                # its window writes it down at its end, and lives on
    memory.file().write_text(json.dumps({"runs": [*memory.runs(), over]}), "utf-8")
    assert jxl_places.start() and folders()["at work"] == [(over["end"], 0)] and json.loads(jxl_places.file().read_text("utf-8"))["older"] == ["x", "y"]


def test_places_and_not_photos(tmp_path, monkeypatch):
    """The same folder again is the same entry; single photos are a few names, and many of them none."""
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    out, a = str(tmp_path / "out"), tmp_path / "2024"
    of = lambda: [s for p in jxl_places.read()["places"] for s in p["of"]]
    for n in range(20):
        run = jxl_places.begin(jxl_places.of_run(entry(out, a, **opened(a))))
        assert [list(s["busy"]) for s in of()] == [[run]] and jxl_places.end(run, 1000 + n) and not jxl_places.end(run)
    assert [(s["how"], s["until"], s["busy"]) for s in of()] == [("tree", 1019, {})]
    for n in range(jxl_places.NAMES):
        jxl_places.add(jxl_places.of_run(entry(out, a, **opened(a / "x" / f"{n}.jpg"))))
    assert len(of()) == 2 and len(of()[1]["names"]) == jxl_places.NAMES
    jxl_places.add(jxl_places.of_run(entry(out, a, **opened(a / "x" / "one more.jpg"))))
    assert of()[1]["names"] == "some" and len(jxl_places.read()["places"]) == 1
    jxl_places.add(jxl_places.of_run(entry(out, a, **opened(a / "x" / "and one.jpg"))))
    assert of()[1]["names"] == "some"


def test_only_what_was_made_anew_leaves(tmp_path, monkeypatch):
    """Of many places those that are gone, and whose photos a later run has made anew and noted where. Never one
    that is only gone, or away, or on another disk, or whose photos no later run has taken as a whole."""
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(jxl_places, "GONE", 5)
    line = lambda src, dst, at: jxl_places.of_line(["tiff"], "M", str(tmp_path / src), dst if ":" in dst else str(tmp_path / dst), 2, at, at)
    (tmp_path / "there").mkdir()
    jxl_places.add([*line("a", "old", 1), *line("a", "newer", 2), *line("a", "newest", 3), *line("b", "gone for good", 1), *line("c", f"{NOBODY}:\\away", 1), *line("c", "c again", 2), *line("d", "another disk", 1), *line("d", "d again", 2),
                    *line("e", "there", 1), *line("e", "e again", 2), *line("f", "whole", 1), *line("f/one.tif", "one of it", 2), *line("g", "at work", 1), *line("g", "g again", 2)])
    noted(lambda p: (p.update(disk=p["disk"] + 1) if p["folder"].endswith("another disk") else None, p["of"][0].update(busy={jxl_places.new_run(): 1}) if p["folder"].endswith("at work") else None))
    names = lambda: {os.path.basename(p["folder"]) for p in jxl_places.read()["places"]}
    was = names()
    jxl_places.tidy()
    assert was - names() == {"old", "newer"}
    monkeypatch.setattr(jxl_places, "GONE", 500)


def test_an_entry_of_which_nothing_came_goes_with_its_run(tmp_path, monkeypatch):
    """That the program knows by itself: it looks when its run is over. Not one from before, and not where it can't look."""
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    line = lambda dst: jxl_places.of_line(["tiff"], "M", str(tmp_path / "2024"), dst, 2, time.time())
    names = lambda: sorted(os.path.basename(p["folder"]) for p in jxl_places.read()["places"])
    some = [str(tmp_path / n) for n in ("never made", "empty", "one deep in it")] + [f"{NOBODY}:\\away"]
    (tmp_path / "empty" / "x").mkdir(parents=True), (tmp_path / "one deep in it" / "x").mkdir(parents=True)
    (tmp_path / "one deep in it" / "x" / "A.JXL").write_bytes(b"x")
    run = jxl_places.begin([x for f in some for x in line(f)])
    assert len(names()) == 4 and jxl_places.end(run, look=True) and names() == ["away", "one deep in it"]
    os.rename(tmp_path / "one deep in it", tmp_path / "moved")          # another run into it puts nothing there: what was put before is not forgotten
    was = [s["until"] for p in jxl_places.read()["places"] for s in p["of"]]
    assert jxl_places.end(jxl_places.begin(line(some[2])), look=True) and names() == ["away", "one deep in it"]
    assert [s["until"] for p in jxl_places.read()["places"] for s in p["of"]] == was
    memory.add({**entry(tmp_path / "nothing", tmp_path / "2024", **opened(tmp_path / "2024")), "ok": 0, "skipped": 0})
    assert names() == ["away", "one deep in it"]


def test_a_conversion_of_an_earlier_version_is_over(tmp_path):
    """It noted no end, only when it began and how long it took: photos exported since are new ones."""
    r = {"kind": "convert", "task": "pack", "at": 1000.0, "from": str(tmp_path / "x"), "folder": str(tmp_path / "x - JXL")}
    end = lambda **k: [s["until"] for _, s in jxl_places.of_run({**r, **k})]
    assert end(spent=60.0) == [1060.0] and end(spent=None) == [1000.0] and end(spent=60.0, end=1200.0) == [1200.0]
    assert end() == [None]                           # one that is about to begin, or at work: nobody knows its end


@pytest.mark.parametrize("r,none", [({"ok": 0}, True), ({"ok": 0, "skipped": 4}, False), ({"ok": 0, "cut": True}, False), ({"ok": 3}, False), ({}, False)])
def test_a_conversion_that_put_nothing_there(r, none):
    """What was there already is there: only one that made nothing and found nothing says nothing."""
    assert jxl_places.made_nothing(r) == none


@pytest.mark.parametrize("n", [3, 4])
def test_many_folders_that_are_gone_are_not_the_one_that_holds_them(n):
    from gui import converted
    past = object.__new__(converted.Past)
    past.away = {(f"Q:\\Photos\\test {i}", "", "gone"): float(i) for i in range(n)}
    said = past.said()
    assert said == ([["Q:\\Photos", 3.0, "", "many"]] if n > 3 else [[f"Q:\\Photos\\test {i}", float(i), "", "gone"] for i in range(n)])
    past.away = {(f"Q:\\Photos\\test {i}", "", "less"): float(i) for i in range(n)}
    assert {x[3] for x in past.said()} == {"less"}


def test_what_is_joined_and_what_is_not(tmp_path, monkeypatch):
    """All of a folder and one photo of it: all of it. The end is that of the last run, whoever wrote it down."""
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    out, a = str(tmp_path / "out"), tmp_path / "2024"
    of = lambda: [s for p in jxl_places.read()["places"] for s in p["of"]]
    source = lambda names, until: [(out, jxl_places._source(str(a), "dir", ["jpeg"], names=names, since=1, until=until))]
    jxl_places.add(source(None, 100))
    jxl_places.add(source(["x"], 200))
    assert [(s["names"], s["until"]) for s in of()] == [(None, 200)]
    jxl_places.add(source(None, 150))
    assert [(s["names"], s["until"]) for s in of()] == [(None, 200)]
    jxl_places.file().unlink()
    jxl_places.add(source(["x"], 100)), jxl_places.add(source(None, 90))
    assert [(s["names"], s["until"], s["since"]) for s in of()] == [(None, 100, 1)]
    old = {**entry(out, a, **opened(a)), "at": 10.0}                    # two of an earlier version, one after the other
    for n, end in (("1", 300.0), ("2", 900.0)):
        memory.file().write_text(json.dumps({"runs": [{**old, "id": n, "end": end}]}), "utf-8")
        assert jxl_places.start()
    assert [s["until"] for s in of() if s["how"] == "tree"] == [900.0]


def test_which_window_is_still_there(monkeypatch):
    """By its number and the time it began. One that can't be asked is there; a number that another process has now is not it."""
    me = jxl_places.new_run()
    pid, born = me.split("-")[:2]
    assert jxl_places.alive(me) and not jxl_places.alive(f"{pid}-{int(born) - 1}-x") and jxl_places.alive(f"{pid}-0-x") and not jxl_places.alive("1-1-x") and not jxl_places.alive("odd")
    monkeypatch.setattr(jxl_places, "_born", lambda pid: None)
    assert jxl_places.alive("1-1-x")


WRITES = r"""
import sys, time
sys.path.insert(0, {root!r})
from gui import jxl_places as j
print("on", flush=True)
for n in range({n}):
    run = j.begin(j.of_line(["tiff"], "P", {src!r}, {out!r} + sys.argv[1] + "-" + str(n), 2, 0))
    assert run and j.end(run), n
"""


def writer(tmp_path, who, n):
    f = tmp_path / "writes.py"
    f.write_text(WRITES.format(root=str(ROOT), src=str(tmp_path / "2024"), out=str(tmp_path / "out "), n=n), "utf-8")
    return subprocess.Popen([sys.executable, str(f), who], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def test_two_windows_write_at_once(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    some = [writer(tmp_path, who, 25) for who in "ab"]
    for p in some:
        assert not p.communicate(timeout=300)[1] and p.returncode == 0
    d = jxl_places.read()
    assert sorted(os.path.basename(p["folder"]) for p in d["places"]) == sorted(f"out {w}-{n}" for w in "ab" for n in range(25)) and not any(s["busy"] for p in d["places"] for s in p["of"])


def test_a_window_that_is_ended_while_it_writes(tmp_path, monkeypatch):
    """At any moment the old file is there or the new one, and nobody waits for the dead."""
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    n = 0
    for wait in (0.0, 0.01, 0.03, 0.05, 0.08, 0.13):
        p = writer(tmp_path, f"w{wait}", 100000)
        assert p.stdout.readline().strip() == "on"
        until(lambda k=n: jxl_places.file().exists() and len(jxl_places.read()["places"]) > k)
        time.sleep(wait)
        p.kill()
        p.communicate()
        d = jxl_places.read()                        # (raises when it is not whole)
        assert len(d["places"]) > n and d["lost"] == 0
        n = len(d["places"])
    assert jxl_places.add(jxl_places.of_line(["tiff"], "P", str(tmp_path), str(tmp_path / "last"), 2, 0, 1))
    d = jxl_places.read()
    assert len(d["places"]) == n + 1 and all(s["until"] is not None and not s["busy"] for p in d["places"] for s in p["of"])      # their ends are known now: before this instant


def test_it_is_on_the_disk_or_nothing_changed(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    line = lambda n: jxl_places.of_line(["tiff"], "P", str(tmp_path), str(tmp_path / f"o{n}"), 2, 0)
    assert jxl_places.begin(line(1))
    was = jxl_places.file().read_bytes()

    def no(*a):
        raise PermissionError("held")
    monkeypatch.setattr(os, "replace", no)
    assert jxl_places.begin(line(2)) is None and jxl_places.file().read_bytes() == was
    monkeypatch.undo()
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    import msvcrt
    monkeypatch.setattr(msvcrt, "locking", no)       # nobody writes without the lock
    assert jxl_places.begin(line(2)) is None and jxl_places.file().read_bytes() == was


# --- in the window: a list that names another folder, and a conversion in another window --------------------------------------------

@needs
@with_it
@pytest.mark.parametrize("kind", ["tiff", "tiff, made at a prompt", "jpeg"])
def test_a_list_that_names_another_folder_now(packed, two, kit, tmp_path, kind):                 # noqa: F811
    if kind == "jpeg":
        packed.steps = ["PACK"]
        packed.pack(tmp_path / "disk" / "backup 1")
        fs, name, move = packed.jpegs, "PACK", lambda: packed.list("PACK", packed.e / "JPG_only", tmp_path / "disk" / "backup 2")
    else:
        lay = lambda n: two.lay([(kit.lib / y, tmp_path / f"backup {n}" / y, 2, "", "") for y in ("2024", "2025")], steps=("MASTERS",))
        lay(1)
        if kind == "tiff":
            two.made()
        else:                                        # the window only looks, and sees them there
            subprocess.run([sys.executable, str(kit.folder / "jxl_photo.py"), "--run-preset", "MASTERS"], stdin=subprocess.DEVNULL, check=True, capture_output=True, env=paths.toolkit_env(paths.logs_dir(), str(kit.folder)))
            look(two.app, ("MASTERS",))
        assert len(list(tmp_path.rglob("backup 1/**/*.jxl"))) == 3
        fs, name, move = exports(kit), "MASTERS", lambda: lay(2)
    was = {f: f.read_bytes() for f in fs}
    move()
    two.app.call("origin", {"do": "options", "again": True})
    look(two.app, (name,))
    t = tag(two.app)
    assert t["mark"] == "" and {k: v for k, v in t["by"][name]["n"].items() if v} == {"there": len(fs)} and t["past"] == [] and t["bad"] == [], t
    press(two.app, (name,))                          # and its JXLs are made in the new folder, too
    assert {f: f.read_bytes() for f in fs} == was and (kind != "jpeg" or packed.still_of_them())


@needs
@with_it
@pytest.mark.parametrize("who", ["Sync", "a prompt"])
def test_a_photo_that_came_after_the_last_run_gets_its_mark(packed, kit, tmp_path, who):          # noqa: F811
    """The line has a folder of its own, and three JXLs in it from yesterday. A look that sees them must not
    say of the new photo, between the question and the writing, that its JXL was taken away."""
    from PIL import Image
    packed.steps, out = ["PACK"], tmp_path / "disk" / "packed"
    packed.pack(out)
    ago = time.time() - 86400
    for f in [*out.rglob("*.jxl"), *packed.jpegs]:
        os.utime(f, (ago - 60 * f.suffix.lower().startswith(".jp"),) * 2)
    if who == "Sync":
        places(lambda s: s.update(until=ago, since=ago))
    else:
        jxl_places.file().unlink()
    new = packed.e / "JPG_only" / "new.jpg"
    Image.new("RGB", (64, 48), (3, 4, 5)).save(new)
    (packed.e.parent / "new.raf").write_bytes(b"raw")
    for _ in range(2):
        look(packed.app, ("PACK",))
        t = tag(packed.app)
        assert {k: v for k, v in t["by"]["PACK"]["n"].items() if v} == {"write": 1, "there": 3} and t["past"] == [], t
    assert places(), "the look has noted where it saw them"
    r = press(packed.app, ("PACK",))
    assert (r["tag"]["done"], r["tag"]["late"]) == (1, 0) and said(new) and packed.still_of_them()


@needs
@with_it
@pytest.mark.parametrize("it", ["looks", "presses"])
def test_a_conversion_at_work_in_another_window(packed, kit, tmp_path, it):                       # noqa: F811
    look(packed.app, ("JPEG",))
    assert tag(packed.app)["by"]["JPEG"]["n"]["write"] == 3
    b = server.App(shell.NoShell())
    try:
        from gui import convert
        begins = convert.Run.more_lanes
        convert.Run.more_lanes = lambda r: None      # it has begun, and has not come to its first photo
        try:
            b.open_paths([str(packed.e.parent)])
            until(lambda: b.col.done, 120)
            q = {"task": "pack", "kinds": ["jpeg"], "opts": {"e": 1}, "way": None}
            p = b.call("plan", q)
            until(lambda: not (p.update(b.call("plan", q)) or p["reading"]), 120)
            b.call("run", {**q, "seen": p["sign"]})
        finally:
            convert.Run.more_lanes = begins
        was = {f: f.read_bytes() for f in packed.jpegs}
        if it == "presses":                          # the look was before it: it is asked once more
            r = press(packed.app, ("JPEG",))
            assert (r["tag"]["done"], r["tag"]["late"]) == (0, 3) and {f: f.read_bytes() for f in packed.jpegs} == was
        else:
            look(packed.app, ("JPEG",))
            t = tag(packed.app)
            assert t["mark"] == "" and t["by"]["JPEG"]["n"]["unknown"] == 3 and [(x[0], x[2], x[3]) for x in t["past"]] == [("", "", "work")]
        with b.run.cond:
            b.run.more_lanes()
        until(lambda: not b.run.busy, 120)
        assert len(b.run.ok) == 4 and not b.run.failed      # (and the camera's own)
        packed.made = {f: next(j for j in Path(b.run.plan.out).rglob("*.jxl") if j.stem == f.stem) for f in packed.jpegs}
        t, _ = packed.look_and_press()
        assert t["mark"] == "" and t["by"]["JPEG"]["n"]["there"] == 3 and packed.still_of_them()
    finally:
        b.close()


# --- and the other way round: no conversion begins while originals are marked ---------------------------------------------------------

def test_no_conversion_begins_while_another_window_marks(their):
    """It says so in its notes before it asks which files have a JXL."""
    from gui.calls import Problem
    b, told, was = server.App(shell.NoShell()), [], tagging.Tag.states
    try:
        def states(t, r):
            told.append((r.dry, routine.read_notes().get("tagging"), refused()))
            return was(t, r)

        def refused():
            try:
                b.call("run", {})
            except Problem as e:
                return e.key
            except Exception as e:
                return type(e).__name__
        assert refused() != "err.tag_on"
        tagging.Tag.states = states
        look(their.app, FOUR)                        # (a look writes nothing)
        assert of4(their)["tag"]["done"] == 6
        assert [x for x in told if x[0]] and not [x for x in told if x[0] and x[2] == "err.tag_on"]
        assert [x for x in told if not x[0]][0][1:] == (True, "err.tag_on") and refused() != "err.tag_on"
        n = routine.read_notes()
        routine.write_notes({**n, "state": "running", "tagging": True, "dry": False})      # a window that died there holds nobody back
        assert refused() != "err.tag_on"
        lock = routine.Lock()
        assert lock.take()
        try:
            assert refused() == "err.tag_on"
            routine.notes_file().write_text("{", "utf-8")                                  # nobody can say what the one that holds the lock is at
            assert refused() == "err.tag_on"
        finally:
            lock.free()
    finally:
        tagging.Tag.states = was
        b.close()


def test_the_program_of_a_bat_holds_a_conversion_back(their, monkeypatch):
    monkeypatch.setattr(others, "tag_running", lambda folder: True)
    assert tagging.at_it(their.app.today.folder)


@needs
def test_a_conversion_that_is_refused_at_the_last_moment_leaves_nothing(real, kit, monkeypatch):  # noqa: F811
    from gui.calls import Problem
    asked = []

    def at_it(folder):
        asked.append([s["busy"] for p in jxl_places.read()["places"] for s in p["of"] if s["busy"]])
        return len(asked) == 2
    monkeypatch.setattr(tagging, "at_it", at_it)
    before = {str(f) for f in kit.lib.rglob("*")}
    with pytest.raises(Problem) as e:
        converts(real, [kit.lib / "2024"], "masters", ("tiff",))
    assert e.value.key == "err.tag_on" and not asked[0] and len(asked[1]) == 1, "its place was there before it asked"
    assert {str(f) for f in kit.lib.rglob("*")} == before and not any(s["busy"] for p in jxl_places.read()["places"] for s in p["of"]) and not (real.run and real.run.busy)


@pytest.mark.parametrize("words,stops", [(["--mode", "2"], True), (["--serve"], False), (None, False)])
def test_the_scripts_at_work_for_somebody_else(their, monkeypatch, words, stops):
    """A .bat of another jxl-photo folder in these photos: what it makes is not there yet."""
    src = str(their.play.lib / "2024")
    monkeypatch.setattr(others, "at_work", lambda: [(7, ["python", "C:\\x\\jxl_tiff_encoder.py", src, *words])] if words else [(7, ["python", "C:\\x\\jxl_tiff_encoder.py", str(their.play.lib.parent / "elsewhere" / "deep"), "--mode", "2"])])
    r = of4(their)
    assert (r["over"] or {}).get("key") == ("over.others" if stops else None) and len(their.written()) == (0 if stops else 6)


def test_the_scripts_of_another_suite_are_nobody_here(tmp_path, monkeypatch):
    """One that doesn't say its folders, started by somebody else, and then the same as a child of this test."""
    script, on = tmp_path / "suite" / "jxl_tiff_encoder.py", tmp_path / "on.txt"
    script.parent.mkdir()
    script.write_text("import os, sys, time\nfor _ in range(600):\n    os.path.exists(sys.argv[2]) and time.sleep(0.1)\n", "utf-8")
    on.write_text("")
    words, all_ = [sys.executable, str(script), "--set-aside", str(on)], others.at_work
    now = lambda at_work: [x for x in at_work() if str(on) in x[1]]
    try:
        subprocess.run([sys.executable, "-c", "import subprocess, sys; subprocess.Popen(sys.argv[1:])", *words], check=True)      # who started it is gone: a stranger's
        until(lambda: now(all_))
        assert others.scripts_around(str(tmp_path / "L"), now(all_)), "Sync would stop for it"
        only_ours(monkeypatch)
        assert not now(others.at_work) and now(all_)
        child = subprocess.Popen(words)
        until(lambda: [pid for pid, _ in now(others.at_work)] == [child.pid])
    finally:
        on.unlink()
    child.wait(60)
    until(lambda: not now(all_))


def test_a_disk_that_went_away_is_the_reason(their, monkeypatch):
    """The program says what it finds: that the originals are others. They are gone, with the disk."""
    their.say(fail=["a2024.tif", "b2024.tif"], why="originals_changed")
    gone = [str(f) for f in their.play.lib.rglob("a2024.tif")]
    was, wrote = tagging._stamp, lambda: their.writing or their.asked()
    isdir = os.path.isdir
    monkeypatch.setattr(tagging, "_stamp", lambda f: None if str(f) in gone and wrote() else was(f))
    monkeypatch.setattr(os.path, "isdir", lambda d: isdir(d) and not (wrote() and str(d).endswith(":\\")))
    r = of4(their)
    assert {i["name"]: i["code"] for i in r["asks"]["items"]} == {"a2024.tif": "away", "b2024.tif": "originals_changed"}
    their.app.call("routine", {"do": "tag_go"})
    until(lambda: not their.app.today.busy)


# --- an original that was set aside, or deleted for good ---------------------------------------------------------------------------------

def test_exports_of_what_was_set_aside(tmp_path, monkeypatch):
    """By the journal of the dated folder, by the files in it, and by the window's copy of the journal."""
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    d = aside_helper.Drive(tmp_path / "top")
    try:
        base = d.top / "2026" / "Nara"
        (base / "_EXPORT" / "TIFF16").mkdir(parents=True)
        day = d.top / paths.ASIDE / "2026-01-02 1010"
        day.mkdir(parents=True)
        start = {"at": "start", "holds": "originals", "base": str(d.top), "volume": os.stat(d.top).st_dev, "when": "2026-01-02T10:10:00"}
        rel = lambda n: f"2026\\Nara\\{n}"

        def journal(*lines, where=day / paths.ASIDE_JOURNAL):
            where.parent.mkdir(parents=True, exist_ok=True)
            where.write_text("".join(json.dumps(x) + "\n" for x in [start, *lines]), "utf-8")
        says = lambda *names: [absent.Absent().why(str(base / "_EXPORT" / "TIFF16" / n)) for n in names]
        journal(*({"at": a, "source": rel(n)} for n, l in {"P1.jpg": ("going", "done"), "P2.jpg": ("going", "done", "back"), "P3.tif": ("going", "done", "deleting", "deleted"), "P4.jpg": ("going",), "写真.jpg": ("going", "done")}.items() for a in l))
        (base / "P4.jpg").write_bytes(b"it never went")
        assert says("P1.tif", "P1_2.tif", "P10.tif", "p1.TIF", "P2.tif", "P3.tif", "P4.tif", "写真_b.tif", "P5.tif") == ["set_aside", "set_aside", "", "set_aside", "", "set_aside", "", "set_aside", ""]
        assert absent.Absent().why(str(d.top / "2026" / "Osaka" / "_EXPORT" / "TIFF16" / "P1.tif")) == "" and absent.Absent().why(str(base / "P1.tif")) == ""       # another event; no export
        (base / "P1.raf").write_bytes(b"raw")
        assert says("P1.tif") == ["set_aside"]       # what is left beside it is not the whole truth
        os.rename(base, base.with_name("Nara 奈良"))  # the event has another name now: its photos are known by theirs
        assert [absent.Absent().why(str(d.top / "2026" / "Nara 奈良" / "_EXPORT" / "TIFF16" / n)) for n in ("P1.tif", "P1_2.tif", "P10.tif", "P2.tif")] == ["set_aside", "set_aside", "", ""]
        os.rename(base.with_name("Nara 奈良"), base)
        (day / paths.ASIDE_JOURNAL).unlink()         # no journal: the files that lie there
        (day / "2026" / "Nara").mkdir(parents=True)
        (day / "2026" / "Nara" / "P5.jpg").write_bytes(b"x")
        (day / "2026" / "Nara" / "P6.jxl").write_bytes(b"an older JXL")
        assert says("P1.tif", "P5.tif", "P6.tif") == ["", "set_aside", ""]
        import shutil
        shutil.rmtree(d.top / paths.ASIDE)           # somebody deleted it by hand: the window has its copy
        journal({"at": "going", "source": rel("P1.jpg")}, {"at": "done", "source": rel("P1.jpg")}, where=paths.aside_dir() / "receipt-1.jsonl")
        assert says("P1.tif", "P5.tif") == ["set_aside", ""]
        start.update(base="B:\\")                    # its letter was another one then
        journal({"at": "deleted", "source": rel("P5.jpg")}, where=paths.aside_dir() / "receipt-1.jsonl")
        assert says("P1.tif", "P5.tif") == ["", "set_aside"]
        (paths.aside_dir() / "receipt-1.jsonl").unlink()
        journal()
        assert says("P1.tif") == [""]
        with open(day / paths.ASIDE_JOURNAL, "r+b"):
            monkeypatch.setattr("gui.aside.lines_of", lambda f: (_ for _ in ()).throw(PermissionError("held")))
            assert says("P1.tif") == ["aside_unread"]
    finally:
        d.away()


def test_an_export_without_its_original_gets_no_mark(their, monkeypatch):
    monkeypatch.setattr(absent.Absent, "_of", lambda s, top: ({}, False))
    monkeypatch.setattr(absent.Absent, "why", lambda s, f: {"a2024.tif": "set_aside", "b2024.tif": "aside_unread"}.get(os.path.basename(f), ""))
    look(their.app, FOUR)
    t = tag(their.app)
    assert numbers(their.app) == {"write": 4, "undecided": 2} and {i["name"]: i["code"] for i in t["undecided"]} == {"a2024.tif": "set_aside", "b2024.tif": "aside_unread"}
    of4(their)
    assert len(their.written()) == 4 and "a2024.tif" not in their.written()

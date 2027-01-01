"""3.0.0: a new scan under a name that "Free up space" made free.

A scanner counts from 0001 again. The first 0001.tif was set aside, or deleted for
good, so 0001.jxl is the only copy of it -- and a sync deletes nothing, so nobody
asked before it wrote over it (B1 of the whole review of 26 December).

The rule: where an original left and did not come back, a file that names no capture
time goes on only where it is PROVEN to be what the JXL of its name was made from, by its bytes
or its picture, whatever the dates say. Anything else, also the same photo made brighter:
both stay, named, exit 1. Likeness is no proof: scans that show the same film edge or white
border are alike whatever they show. Which places
those are is told by the journals (`_aside_left`); one that is there and cannot be read
means "ask for every one", never "nothing left".

Every library lies on a drive letter of its own (`subst`), whose top is a folder of the
test: nothing here comes near a real "jxl-photo set aside".
"""
import hashlib
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("tifffile")
if os.name != "nt":
    pytest.skip("needs subst", allow_module_level=True)

import tifffile  # noqa: E402

from _r130_helpers import (A, B, FAST, HOSTILE, OLD, dry_then_real, holds, load, needs_tools,  # noqa: E402
                           pixels, refused_photos, run, scene, set_date, summary, write_jpeg,
                           write_png, write_tiff)
from gui_aside_helper import Drive  # noqa: E402

ENC, DEC, TRA = "jxl_tiff_encoder", "jxl_tiff_decoder", "jxl_jpeg_transcoder"
ASIDE, JOURNAL = "jxl-photo set aside", "jxlphoto_set_aside.jsonl"
HERE = ("--mode", "8", "--multipage-mode", "split_all", "--distance", "0.05", *FAST)
PACK = ("--mode", "8", "--force-transcode", "--effort", "1", "--workers", "2")
com = load("jxl_photo_common")
SURE = com._aside_went_below


@pytest.fixture
def disk(tmp_path):
    d = Drive(tmp_path / "top")
    yield d
    d.away()


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def jxls(d):
    return {f.name: sha(f) for f in Path(d).rglob("*.jxl")}


def pages(path, *seeds, date=OLD):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tifffile.TiffWriter(str(path)) as t:
        for s in seeds:
            t.write(pixels(scene(s) if isinstance(s, int) else s), photometric="rgb", metadata=None)
    set_date(path, date)


FLAT = np.full((160, 240, 3), .5)
BRIGHT = scene(1) ** 1.2


def edged(a):
    """The scan of a frame with the film's edge, in its holder: that alone makes any
    two of them "the same scene" by their likeness."""
    x = np.full((280, 360, 3), .98)
    x[12:-12, 12:-12] = .08
    x[26:-26, 26:-26] = .9
    x[36:-36, 36:-36] = a
    return x


EDGED = [edged(scene(n, 208, 288)) for n in (1, 2)]
ROLL = "2024:01:01 00:00:05"            # no camera wrote it: midnight and its frame's seconds
LONG = "とても長い名前 [scan] 100%off %d " * 3 + "x"
# name: (the scan that was archived, the one that comes to its place, its date, what a
# sync does where the first one left, what it does where it did not). A page list is a
# scan of several pages; a pair is (photo, its capture time), with False a roll's time.
ROWS = {
    "0001": (1, 2, 60, "refused", "replaced"),
    "0002": (1, 2, OLD - 9, "refused", "kept"),                 # from another computer
    "0003": (1, BRIGHT, 60, "refused", "replaced"),
    "0004": (1, BRIGHT, OLD - 9, "refused", "kept"),
    "0005": ((1, A), (2, B), 60, "refused", "refused"),         # as ever: two times
    "0006": (1, (2, A), 60, "refused", "replaced"),
    "0007": ([1, 2], [1, 3], 60, "refused", "replaced"),
    "0008": ([1, 2], [1, scene(2) ** 1.2], 60, "refused", "replaced"),
    "0009": (FLAT, FLAT * .9, 60, "refused", "replaced"),       # nothing to tell them by
    "0010": ((1, A), (BRIGHT, A), 60, "replaced", "replaced"),
    "0011": (EDGED[0], EDGED[1], 60, "refused", "replaced"),    # two photos in one frame
    "0012": (EDGED[0], EDGED[1], OLD - 9, "refused", "kept"),
    "0013": ((EDGED[0], A), (EDGED[1], B), 60, "refused", "refused"),   # the edge alone is alike (3.0.0-beta2)
    "0014": ((1, ROLL, False), (2, ROLL, False), 60, "refused", "replaced"),            # two rolls of one day (M1)
    "0015": ((1, ROLL, False), (2, ROLL, False), OLD - 9, "refused", "kept"),
    "0016": ((1, ROLL, False), (1, "2024:01:02 00:00:05", False), 60, "replaced", "replaced"),   # its date corrected
    LONG: (1, 2, 60, "refused", "replaced"),
}


def put(d, new, only=None):
    for name, row in ROWS.items():
        if only and name not in only:
            continue
        what, f = row[new], d / f"{name}.tif"
        date = row[2] if new else OLD
        if isinstance(what, list):
            pages(f, *what, date=date)
        else:
            what, taken, *shot = what if isinstance(what, tuple) else (what, None)
            write_tiff(f, what, taken=taken, date=date, shot=shot != [False])


def library(tmp, disk, only=None):
    d = disk.top / HOSTILE / "Scans"
    put(d, 0, only)
    rc, out = run(tmp, ENC, d, *HERE)
    assert rc == 0, out[-3000:]
    return d


def aside(tmp, script, d, *args):
    """All of it is set aside; the dated folder."""
    assert str(d).upper().startswith(("X:", "Y:", "W:", "V:", "U:", "T:", "S:", "R:", "Q:"))
    look = tmp / "look.json"
    rc, out = run(tmp, script, d, *args, "--sync", "--set-aside-look", look)
    assert rc == 0, out[-3000:]
    runs = json.loads(look.read_text("utf-8"))["runs"]
    assert not [p for r in runs for p in r["photos"] if p["why"]], runs
    rc, out = run(tmp, script, "--set-aside", look)
    assert rc == 0, out[-3000:]
    return Path(runs[0]["folder"])


def erase(tmp, script, folder):
    look = tmp / "erase.json"
    run(tmp, script, "--set-aside-delete", folder, "--set-aside-look", look)
    d = json.loads(look.read_text("utf-8"))
    n = sum(not p["why"] for p in d["photos"])
    rc, out = run(tmp, script, "--set-aside-delete", folder, "--only", look, "--photos", n)
    assert n and not [f for f in folder.rglob("*") if f.suffix in (".tif", ".jpg")], out[-3000:]


def damage(folder):
    """What it says of 0001 is not whole any more."""
    f = folder / JOURNAL
    lines = f.read_bytes().split(b"\n")
    f.write_bytes(b"\n".join(b"\0" * 40 if b"0001" in x else x for x in lines))


def went(tmp, disk, d, how, script=ENC, args=HERE):
    """The originals leave (or do not); the environment of the next run."""
    if how == "never":
        return {}
    folder = aside(tmp, script, d, *args)
    if how in ("deleted", "damaged", "receipt", "by hand"):
        erase(tmp, script, folder)
    if how == "back":
        rc, out = run(tmp, script, "--set-aside-back", folder)
        assert rc == 0, out[-3000:]
    if how == "damaged":
        damage(folder)
    if how == "receipt":                        # somebody deletes the folder in Explorer
        (tmp / "kept").mkdir()
        shutil.copyfile(folder / JOURNAL, tmp / "kept" / "receipt-7.jsonl")
        shutil.rmtree(folder.parent)
        return {"JXLPHOTO_ASIDE_RECEIPTS": str(tmp / "kept")}
    if how == "by hand":                        # the same, and the next run is one at the prompt: nothing tells it
        shutil.rmtree(folder.parent)
    return {}


def outcome(before, after, out):
    refused = {Path(f).stem for f in refused_photos(out)}
    got = {}
    for name in ROWS:
        mine = [n for n in before if n == f"{name}.jxl" or n.startswith(f"{name}_page")]
        assert mine, (name, sorted(before))
        same = {before[n] == after[n] for n in mine}
        assert len(same) == 1, f"{name}: one page of it was replaced, the other not"
        got[name] = "refused" if name in refused else "kept" if same == {True} else "replaced"
        assert name not in refused or same == {True}, name
    return got


# ------------------------------------------------------------------- the table

@needs_tools
@pytest.mark.parametrize("how", ["deleted", "set aside", "receipt", "damaged", "by hand", "back", "never"])
def test_a_new_scan_comes_to_a_name_that_was_made_free(tmp_path, disk, monkeypatch, how):
    d = library(tmp_path, disk)
    for k, v in went(tmp_path, disk, d, how).items():
        monkeypatch.setenv(k, v)
    before = jxls(d)
    put(d, 1)
    came = {f.name: sha(f) for f in d.glob("*.tif")}
    rc, out = dry_then_real(tmp_path, ENC, d, *HERE, "--sync")
    free = how in ("by hand", "back", "never")          # ("by hand": a gap that is known, and in the documents)
    want = {n: r[4 if free else 3] for n, r in ROWS.items()}
    assert outcome(before, jxls(d), out) == want, out[-6000:]
    assert rc == 1                                      # 0005 at least, in every row
    assert {f.name: sha(f) for f in d.glob("*.tif")} == came
    if free:
        assert "set aside" not in out
        return
    said = {Path(e["file"]).stem: e["reason"] for e in summary(out)["not_perfect"]}
    assert "neither names a capture time" in said["0001"]
    assert "Give the TIFF another name, move that JXL to another folder, or choose another output folder." in said["0001"]
    if how == "damaged":
        # (0002 held the same bytes, and its line is whole: by these it is known all the same.)
        assert "the only copy of its photo" in said["0001"] and out.count("cannot be told whole") == 1
    else:
        assert "the only copy of its photo" in said["0001"] and "cannot be told whole" not in out
    # Nothing is settled by asking again; the photos that may go on have gone.
    was = jxls(d)
    rc, out = run(tmp_path, ENC, d, *HERE, "--sync", "--summary-json")
    assert rc == 1 and jxls(d) == was, out[-3000:]
    assert {Path(f).stem for f in refused_photos(out)} == {n for n, w in want.items() if w == "refused"}


@needs_tools
@pytest.mark.parametrize("how", ["deleted", "never"])
def test_with_overwrite_the_same(tmp_path, disk, how):
    few = ("0001", "0002", "0003", "0004")
    d = library(tmp_path, disk, few)
    went(tmp_path, disk, d, how)
    before = jxls(d)
    put(d, 1, few)
    rc, out = dry_then_real(tmp_path, ENC, d, *HERE, "--overwrite")
    after = jxls(d)
    kept = {n[:-4] for n in before if before[n] == after[n]}
    assert kept == (set(few) if how == "deleted" else set()), out[-3000:]
    assert rc == (how == "deleted")
    if how == "deleted":                                # a person's word still counts, by name
        rc, out = run(tmp_path, ENC, d, *HERE, "--overwrite", "--undated-other-scene", "replace")
        assert rc == 0 and "TO BE WRITTEN OVER" in out
        assert holds(d / "0001.jxl") == holds(d / "0002.jxl") == 2


@needs_tools
def test_another_name_or_a_moved_jxl_is_the_way_out(tmp_path, disk):
    """As the refusal says it. The JXL made then is of the new scan, by its own
    record: no picture is read again for a photo that is up to date."""
    d = library(tmp_path, disk, ("0001", "0002"))
    went(tmp_path, disk, d, "deleted")
    put(d, 1, ("0001", "0002"))
    (d / "0001.tif").rename(d / "0101.tif")
    (d / "elsewhere").mkdir()
    (d / "0002.jxl").rename(d / "elsewhere" / "0002.jxl")
    rc, out = run(tmp_path, ENC, d, *HERE, "--sync", "--summary-json")
    assert rc == 0, out[-3000:]
    assert holds(d / "0001.jxl") == holds(d / "elsewhere" / "0002.jxl") == 1
    assert holds(d / "0101.jxl") == holds(d / "0002.jxl") == 2
    rc, out = run(tmp_path, ENC, d, *HERE, "--sync", "--summary-json")
    assert rc == 0 and "comparing the pictures" not in out and not refused_photos(out)


@needs_tools
def test_the_very_file_moved_home_by_hand_is_no_new_scan(tmp_path, disk):
    d = library(tmp_path, disk, ("0001", "0003"))
    folder = aside(tmp_path, ENC, d, *HERE)
    for f in folder.rglob("*.tif"):
        f.rename(d / f.name)
    rc, out = run(tmp_path, ENC, d, *HERE, "--sync", "--summary-json")
    assert rc == 0 and "comparing the pictures" not in out and not refused_photos(out)


@needs_tools
def test_free_up_space_does_not_offer_the_new_scan(tmp_path, disk):
    """An older date and an old JXL of its name: "up to date", by the dates."""
    d = library(tmp_path, disk, ("0002", "0004"))
    went(tmp_path, disk, d, "deleted")
    put(d, 1, ("0002", "0004"))
    look = tmp_path / "again.json"
    run(tmp_path, ENC, d, *HERE, "--sync", "--set-aside-look", look)
    why = {Path(p["source"]).stem: p["why"] for p in json.loads(look.read_text("utf-8"))["runs"][0]["photos"]}
    assert why["0002"] == why["0004"] == "other_photo"


# ------------------------------------------------------------ the sibling scripts

@needs_tools
@pytest.mark.parametrize("how", ["deleted", "set aside", "damaged", "never"])
def test_a_jpeg_under_a_free_name(tmp_path, disk, how):
    """Its archive was never written over (the checksum guard), but one with an
    older date was "up to date": in no JXL, and nobody said so. Named since 3.0.0-beta2 also
    where no original ever left ("never"): one file of a folder without a capture time is
    compared with what was packed."""
    d = disk.top / HOSTILE / "Lab"
    for n in ("0001", "0002", "0003", "0004"):
        write_jpeg(d / f"{n}.jpg", 1)
    assert run(tmp_path, TRA, d, *PACK)[0] == 0
    went(tmp_path, disk, d, how, TRA, PACK)
    before, same = jxls(d), (d / "0003.jpg")
    write_jpeg(d / "0001.jpg", 2, date=60)
    write_jpeg(d / "0002.jpg", 2, date=OLD - 9)
    write_jpeg(same, 1, date=OLD - 9)                   # the same bytes
    write_jpeg(d / "0004.jpg", BRIGHT, date=OLD - 9)    # the same photo, another export: in no JXL
    rc, out = run(tmp_path, TRA, d, *PACK, "--sync", "--summary-json")
    assert rc == 1 and jxls(d) == before, out[-3000:]   # 0001: refused in every state
    named = {Path(e["file"]).name for e in summary(out)["not_perfect"]}
    assert {"0002.jpg", "0004.jpg"} <= named and "0003.jpg" not in named, out[-3000:]


@needs_tools
def test_a_photo_converted_by_its_pixels(tmp_path, disk):
    """No original of these leaves by "Free up space" (its JXL is no exact copy);
    where a journal names the place all the same, the rule holds."""
    d = disk.top / HOSTILE / "Lossy"
    args = ("--mode", "8", "--force-convert", "--distance", "0.1", "--effort", "1", "--workers", "2")
    for n in ("0001", "0002", "0003"):
        write_jpeg(d / f"{n}.jpg", 1)
    write_png(d / "0004.png", 1)
    assert run(tmp_path, TRA, d, *args)[0] == 0
    journal(disk.top, [d / f for f in ("0001.jpg", "0002.jpg", "0003.jpg")], sha256=sha(d / "0001.jpg"))
    journal(disk.top, [d / "0004.png"], name="2026-12-21 10-00")
    write_jpeg(d / "0001.jpg", 2, date=60)
    write_jpeg(d / "0002.jpg", 2, date=OLD - 9)
    write_jpeg(d / "0003.jpg", BRIGHT, date=60)
    write_png(d / "0004.png", 2, date=60)
    rc, out = dry_then_real(tmp_path, TRA, d, *args, "--sync")
    assert rc == 1 and {Path(f).name for f in refused_photos(out)} == {"0001.jpg", "0002.jpg", "0003.jpg", "0004.png"}, out[-3000:]
    assert [holds(d / f"000{n}.jxl") for n in (1, 2, 3, 4)] == [1, 1, 1, 1]


@needs_tools
@pytest.mark.parametrize("gone", [True, False])
def test_the_way_back_does_not_write_over_the_new_scan(tmp_path, disk, gone):
    """The new scan is in no JXL (it was refused). A decode into that folder with
    --overwrite took it for an older TIFF of the JXL."""
    d = library(tmp_path, disk, ("0001", "0003"))
    if gone:
        went(tmp_path, disk, d, "deleted")
    put(d, 1, ("0001", "0003"))
    came = sha(d / "0001.tif")
    rc, out = run(tmp_path, DEC, d, "--mode", "8", "--overwrite", "--workers", "2", "--summary-json")
    if gone:
        assert rc == 1 and sha(d / "0001.tif") == came, out[-3000:]
        assert [Path(f).name for f in refused_photos(out)] == ["0001.jxl", "0003.jxl"]
    else:
        assert sha(d / "0001.tif") != came and holds(d / "0003.tif") == 1


@needs_tools
@pytest.mark.parametrize("ending", ["jpg", "png"])
def test_nor_does_the_way_back_to_a_jpeg(tmp_path, disk, ending):
    d = library(tmp_path, disk, ("0001", "0003"))
    went(tmp_path, disk, d, "deleted")
    write = {"jpg": write_jpeg, "png": write_png}[ending]
    write(d / f"0001.{ending}", 2)
    write(d / f"0003.{ending}", BRIGHT)
    journal(disk.top, [d / f"0001.{ending}", d / f"0003.{ending}"], name="2026-01-01 10-00")
    came = sha(d / f"0001.{ending}")
    rc, out = run(tmp_path, TRA, d, "--mode", "8", "--from-jxl", "--format", ending, "--overwrite", "--effort", "1", "--summary-json")
    assert sha(d / f"0001.{ending}") == came and rc == 1, out[-3000:]


# ------------------------------------------------------- which places, by the journals

class Log:
    def __init__(self):
        self.said = []

    def __getattr__(self, _name):
        return self.said.append


class G:
    def __init__(self):
        self.logger, self._g = Log(), {}


def journal(base, files, at=("going", "done", "deleted"), name="2026-12-20 10-00", start=None, where=None, **more):
    """A dated folder's journal as the scripts write it."""
    base = Path(base)
    st = os.stat(base)
    f = Path(where) if where else base / ASIDE / name / JOURNAL
    f.parent.mkdir(parents=True, exist_ok=True)
    first = {"at": "start", "format": 1, "holds": "originals", "base": str(base), "volume": st.st_dev,
             "base_id": st.st_ino, "folder": name, "when": "2026-12-20T10:00:00", **(start or {})}
    lines = [first] + [{"at": a, "source": os.path.relpath(p, base), **({
        "size": 5, "mtime_ns": 7, "sha256": "ab" * 32, **more} if a in ("going", "deleting") else {})} for p in files for a in at]
    f.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), "utf-8")
    return f


def asked(paths, skip=False, sums=()):
    """What `_aside_left` says of these files, and what the log says of it."""
    g = G()
    ask = com._aside_left(g, [str(p) for p in paths])
    says = com._JxlSays(None, (), None, None, tuple(sums))
    return [ask(p, skip, says) for p in paths], g.logger.said


@pytest.fixture
def base(tmp_path, monkeypatch):
    monkeypatch.delenv("JXLPHOTO_ASIDE_RECEIPTS", raising=False)
    # The folders above the test's own are a real drive's: whoever runs this may
    # have set photos aside there.
    top = os.path.normcase(str(tmp_path))
    monkeypatch.setattr(com, "_aside_went_below", lambda up, r: SURE(up, r) if (
        os.path.normcase(os.path.realpath(up)).startswith(top)) else ({}, []))
    b = tmp_path / "base"
    (b / "Rolo [1] 旅 100%off" / "Scans").mkdir(parents=True)
    return b


def scan(base, name="0001.tif"):
    f = base / "Rolo [1] 旅 100%off" / "Scans" / name
    f.write_bytes(b"new one")
    return f


@pytest.mark.parametrize("at, left", [
    (("going", "done"), "left"), (("going", "done", "deleting", "deleted"), "left"),
    (("going",), "left"),                                       # killed right after the rename
    (("going", "kept"), ""),                                    # Windows refused the rename
    (("going", "done", "kept"), "left"),                        # an older list pressed again
    (("going", "done", "deleting", "delete_kept"), "left"),
    (("going", "done", "back"), ""), (("going", "done", "back", "going", "done"), "left"), ((), "")])
def test_by_the_lines_of_the_journal(base, at, left):
    f = scan(base)
    journal(base, [f], at)
    assert asked([f, scan(base, "0002.tif")]) == ([left, ""], [])


def test_pressed_again_after_it_went(base):
    """"kept: it is no longer there" is no word of a photo that came back."""
    f = scan(base)
    j = journal(base, [f], ("going",))
    with j.open("a", encoding="utf-8") as t:
        t.write(json.dumps({"at": "kept", "why": "gone", "source": os.path.relpath(f, base)}) + "\n")
    assert asked([f])[0] == ["left"]


def test_two_folders_and_the_way_back_of_one(base):
    f = scan(base)
    journal(base, [f], ("going", "done", "back"), name="2026-12-01 09-00")
    assert asked([f])[0] == [""]
    journal(base, [f], ("going", "done"), name="2026-12-02 09-00")
    assert asked([f])[0] == ["left"]


def test_the_name_in_other_letters_and_the_other_ending(base):
    f = scan(base)
    journal(base, [f.with_name("SCAN_a.TIFF"), f.with_name("b.JPEG"), f.with_name("c.png")])
    ask = [scan(base, n) for n in ("scan_A.tif", "B.jpg", "c.png", "c.tif", "b.tif")]
    assert asked(ask)[0] == ["left", "left", "left", "", ""]
    assert asked([Path(str(ask[0]).upper())])[0] == ["left"]
    assert asked(["\\\\?\\" + str(ask[0])])[0] == ["left"]


def test_a_skip_is_not_asked_of_the_same_file_or_of_a_jxl_made_since(base):
    f = scan(base)
    st = f.stat()
    mine = hashlib.sha256(bytes.fromhex("ab" * 32)).hexdigest()[:16]
    journal(base, [f])
    assert asked([f], skip=True, sums=[mine])[0] == ["left"]
    assert asked([f], skip=True, sums=["0" * 16])[0] == [""]            # made of other bytes
    assert asked([f], skip=True)[0] == ["left"]                         # it does not say of which
    assert asked([f], sums=["0" * 16])[0] == ["left"]                   # to be written over
    journal(base, [f], size=st.st_size, mtime_ns=st.st_mtime_ns)
    assert asked([f], skip=True, sums=[mine])[0] == [""]
    assert asked([f], sums=[mine])[0] == ["left"]


def _nul(j):
    j.write_bytes(j.read_bytes() + b"\0" * 64 + b"\n")


def _cut(j):
    j.write_bytes(j.read_bytes()[:-9])


@pytest.mark.parametrize("harm", [
    _nul, _cut, lambda j: j.write_bytes(b""), lambda j: j.write_bytes(b"[1]\n" + j.read_bytes()),
    lambda j: j.write_bytes(b"\n".join(j.read_bytes().split(b"\n")[1:])),
    lambda j: j.write_text(j.read_text("utf-8").replace('"format": 1', '"format": 2'), "utf-8"),
    lambda j: j.write_text(j.read_text("utf-8").replace('"source": "', '"source": "..\\\\'), "utf-8"),
    lambda j: (j.unlink(), j.mkdir()),                                  # nobody can open it
    lambda j: (j.unlink(), (j.parent / "x.tif").write_bytes(b"1"))],
    ids=["zeros", "cut", "empty", "no line of ours", "no start", "a later version", "a strange path",
         "not readable", "gone, the photos are there"])
def test_what_cannot_be_read_is_not_nothing(base, harm):
    f, other = scan(base), scan(base, "0002.tif")
    harm(journal(base, [f.with_name("0009.tif")]))
    (base.parent / "beside").mkdir()
    out = base.parent / "beside" / "0001.tif"
    out.write_bytes(b"1")
    said, log = asked([f, other, out])
    assert said == ["unread", "unread", ""], log
    assert len(log) == 1 and "2026-12-20 10-00" in log[0]


def test_a_folder_of_somebody_and_an_empty_one_say_nothing(base):
    f = scan(base)
    (base / ASIDE / "2026-12-20 10-00").mkdir(parents=True)
    (base / ASIDE / "notes").mkdir()
    (base / ASIDE / "notes" / "a.txt").write_text("x")
    assert asked([f]) == ([""], [])


def test_the_folder_was_deleted_by_hand_and_a_copy_of_its_journal_was_kept(base, monkeypatch):
    f, kept = scan(base), base.parent / "kept"
    monkeypatch.setenv("JXLPHOTO_ASIDE_RECEIPTS", str(kept))
    assert asked([f]) == ([""], [])                                     # no such folder yet
    journal(base, [f], where=kept / "receipt-1.jsonl")
    assert asked([f]) == (["left"], [])
    # The journal itself has the later word while it is there.
    journal(base, [f], ("going", "done", "back"))
    assert asked([f]) == ([""], [])
    shutil.rmtree(base / ASIDE)
    # Another disk, another folder of this one: not of here.
    st = os.stat(base)
    for start in ({"volume": st.st_dev ^ 5, "base": "K:\\"}, {"base": "K:\\x", "base_id": 3}):
        journal(base, [f], where=kept / "receipt-1.jsonl", start=start)
        assert asked([f]) == ([""], [])
    # The same folder under another letter.
    journal(base, [f], where=kept / "receipt-1.jsonl", start={"base": "K:\\"})
    assert asked([f]) == (["left"], [])


@pytest.mark.parametrize("start_too", [False, True])
def test_a_copy_that_cannot_be_read(base, monkeypatch, start_too):
    f, kept = scan(base), base.parent / "kept"
    monkeypatch.setenv("JXLPHOTO_ASIDE_RECEIPTS", str(kept))
    j = journal(base, [f.with_name("0009.tif")], where=kept / "receipt-1.jsonl")
    lines = j.read_bytes().split(b"\n")
    lines[0 if start_too else 1] = b"\0" * 20
    j.write_bytes(b"\n".join(lines))
    assert asked([f])[0] == ["unread"]
    journal(base, [f.with_name("0009.tif")])                            # its folder is there, whole
    assert asked([f])[0] == (["unread"] if start_too else [""])


def test_how_a_journal_with_a_cut_line_ends(base, monkeypatch):
    """The advice of the line in the log, followed step by step: nothing else ends it."""
    f, kept = scan(base), base.parent / "kept"
    monkeypatch.setenv("JXLPHOTO_ASIDE_RECEIPTS", str(kept))
    j = journal(base, [f.with_name("0009.tif"), f.with_name("0008.tif")])
    j.write_bytes(j.read_bytes().replace(b"0008.tif", b"0008.\n", 1))
    copy = kept / "receipt-1.jsonl"
    kept.mkdir()
    shutil.copyfile(j, copy)
    for gone in (j.parent, copy):
        answer, said = asked([f])
        assert answer == ["unread"] and len(said) == 1 and "It ends when" in said[0]
        assert f"move {gone} to another place or delete it" in said[0], said
        shutil.rmtree(gone) if gone.is_dir() else gone.unlink()
    assert asked([f]) == ([""], [])
    j = journal(base, [f.with_name("0009.tif")], start={"format": 9})      # a later version reads it
    assert asked([f])[0] == ["unread"] and "It ends when" not in asked([f])[1][0]


def test_the_letter_of_that_day_and_the_folder_itself(base, tmp_path):
    """Set aside by a `subst` letter, run by the real path; and the other way."""
    d = Drive(base)
    try:
        f = scan(base)
        by_letter = d.top / f.relative_to(base)
        journal(d.top, [by_letter])
        assert (base / ASIDE).is_dir()
        assert asked([f, by_letter])[0] == ["left", "left"]
        shutil.rmtree(base / ASIDE)
        up = base.parent
        journal(up, [f])                                                # above what the letter shows
        assert asked([f, by_letter])[0] == ["left", "left"]
        shutil.rmtree(up / ASIDE)
    finally:
        d.away()


def test_by_a_junction(base):
    f = scan(base)
    link = base / "link"
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(f.parent)], check=True, capture_output=True)
    journal(base, [link / f.name])
    assert asked([f, link / f.name])[0] == ["left", "left"]
    journal(base, [f])
    assert asked([f, link / f.name])[0] == ["left", "left"]
    os.rmdir(link)


def test_a_path_past_the_limit(base):
    deep = base
    while len(str(deep)) < 300:
        deep = deep / "とても長いフォルダ名 [x] 100%"
    long = "\\\\?\\" + str(deep)
    os.makedirs(long)
    with open(long + "\\0001.tif", "wb") as t:
        t.write(b"1")
    journal(base, [deep / "0001.tif"])
    assert asked([str(deep / "0001.tif"), long + "\\0001.tif"])[0] == ["left", "left"]
    shutil.rmtree("\\\\?\\" + str(base))


def test_a_library_without_such_a_folder_is_asked_nothing(base, monkeypatch):
    """9,000 names, and then a journal of 5,000 lines: no photo is opened, and it
    is a matter of a moment."""
    here = scan(base).parent
    names = [str(here / f"DSC_{n:05}.tif") for n in range(9000)]
    opened = []
    real = open
    monkeypatch.setattr("builtins.open", lambda p, *a, **k: (opened.append(str(p)), real(p, *a, **k))[1])
    t = time.perf_counter()
    assert set(asked(names)[0]) == {""} and not opened
    free = time.perf_counter() - t
    monkeypatch.undo()
    journal(base, names[:2500], ("going", "done"))
    t = time.perf_counter()
    said = asked(names)[0]
    print(f"9,000 names: {free:.3f} s without a folder, {time.perf_counter() - t:.3f} s with 5,000 lines")
    assert said.count("left") == 2500 and free < 5

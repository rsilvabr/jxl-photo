"""3.0.0-dev5: deleting for good, later and on a person's word, the originals
that lie in one dated folder of 'jxl-photo set aside' (--set-aside-delete).

The first and only place where the toolkit deletes what a person set aside. The
rule every test holds (`Rule`): a photo is whole in the folder, or it is gone,
the journal says so, and the JXL that was proven against it lies in the library
byte for byte as it was; nothing else on the disk has changed.

The two tables (`ROWS`, `JROWS`) are the state table: one library, converted,
looked at and pressed by the real scripts; then what can happen to a photo or to
its JXL before the second look, and between that look and the delete. The third
(`FOLDERS`) is what can be said of a whole folder.
"""
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import time
import types
from pathlib import Path

import pytest

import test_v300_k3_set_aside as S
from test_v300_k3_set_aside import (ASIDE, DEC, ENC, JOURNAL, REC, REPO, SYNC, TRA, _env,
                                    _flip, _folder, _jpg, _journal, _look, _main,
                                    _marks, _old, _pixels, _run, _set_marks, _tif, com, enc,
                                    windows)

assert com and enc                      # fixtures
pytestmark = S.pytestmark
WORD = "--set-aside-delete"
J_ARGS = ["--mode", "3", "--force-transcode", "--effort", "1", "--workers", "2", "--sync"]


def _all(home):
    return {str(f.relative_to(home)): f.read_bytes() for f in Path(home).rglob("*")
            if f.is_file() and not {"_tmp", "_logs", "master"} & set(f.relative_to(home).parts)
            and f.suffix != ".json" and f.name != "jxlphoto_set_aside.lock"}


class Rule:
    """The state before a delete, and what must be true whatever became of it."""

    def __init__(self, home, folder):
        self.home, self.folder, self.before = Path(home), Path(folder), _all(home)

    def check(self, deleted=None):
        now, there = _all(self.home), str(self.folder.relative_to(self.home))
        journal = os.path.join(there, JOURNAL)
        gone = set(self.before) - set(now)
        assert not set(now) - set(self.before)
        for f in set(now) - {journal}:
            assert now[f] == self.before[f], f"{f} was changed"
        says = {}
        for e in _lines(self.folder):
            if e["at"] in ("deleting", "deleted"):
                says.setdefault(os.path.join(there, e["source"]), e)
        for f in gone:
            assert f.startswith(there + os.sep), f"{f} is gone, and it lay in the library"
            e = says[f]
            assert hashlib.sha256(self.before[f]).hexdigest() == e["sha256"]
            assert e["outputs"]
            for o in e["outputs"]:
                jxl = self.home / o["path"]
                assert hashlib.sha256(jxl.read_bytes()).hexdigest() == o["sha256"], jxl
        assert now[journal].startswith(self.before[journal])
        names = {os.path.basename(f) for f in gone}
        if deleted is not None:
            assert names == set(deleted)
        return names


def _lines(folder):
    out = []
    for b in (Path(folder) / JOURNAL).read_bytes().split(b"\n"):
        try:
            e = json.loads(b)
        except ValueError:
            continue
        if isinstance(e, dict):
            out.append(e)
    return out


def _ask(home, script, folder, code=0, name="delete.json"):
    """The look at a dated folder."""
    out = Path(home) / name
    r = _run(home, script, WORD, folder, "--set-aside-look", out, code=code)
    d = json.loads(out.read_text("utf-8")) if out.exists() else None
    return out, d, r.stdout


def _may(d):
    return sum(not p["why"] for p in d["photos"])


def _whys(d):
    return {os.path.basename(p["file"]): p["why"] for p in d["photos"]}


def _press(home, script, folder, out, n=None, code=0):
    n = _may(json.loads(Path(out).read_text("utf-8"))) if n is None else n
    return _run(home, script, WORD, folder, "--only", out, "--photos", n, code=code).stdout


def _stays(folder):
    return {os.path.basename(e["source"]): e["why"] for e in _lines(folder)
            if e["at"] == "delete_kept"}


# --- the state table: TIFFs -----------------------------------------------------------
# name: (why at the look, "" = may be deleted; the answer at the press, "" = it is
#        deleted, None = nobody asked for it)
ROWS = {
    "lossless": ("", ""),
    "lossy": ("", ""),
    "two_pages": ("", ""),
    "scan_page2": ("", ""),                     # a TIFF whose own name looks like a page's
    "thumbnail_kept": ("", ""),
    "alpha": ("", ""),
    "new_date_only": ("", ""),
    "newer_than_its_jxl": ("", ""),             # by its date alone
    "no_record_lossless": ("", ""),             # its pixels are its proof
    "new_export_waits": ("", ""),               # beside its old place, not converted yet
    "jxl_gone": ("jxl_gone", None),
    "jxl_gone_after": ("", "jxl_gone"),
    "page_gone": ("jxl_gone", None),
    "page_unnamed": ("jxl_gone", None),         # nor does the journal speak of its JXL
    "jxl_of_another": ("jxl_other", None),
    "jxl_from_newer_export": ("jxl_other", None),
    "jxl_from_newer_after": ("", "jxl_other"),
    "jxl_smaller_now": ("above_limit", None),   # made again at distance 0.5
    "jxl_damaged": ("", "not_proven"),
    "jxl_touched_after": ("", "jxl_changed"),
    "jxl_other_picture": ("", "not_proven"),    # says it was made from this TIFF
    "jxl_rated": ("data_differs", None),          # one star, given in the library
    "jxl_rated_after": ("", "data_differs"),      # its size and date put back in the list
    "jxl_rated_one_bit": ("jxl_damaged", None),     # a star, and one bit of its picture
    "jxl_rated_other_picture": ("jxl_damaged", None),   # saved over by an image program
    "rated_no_record_lossless": ("data_differs", None),
    "jxl_lost_its_date": ("data_differs", None),        # only its TIFF still has it
    "jxl_no_record": ("no_record", None),
    "jxl_no_marks": ("no_marks", None),
    "jxl_in_aside": ("jxl_in_aside", None),
    "edited": ("changed_in_folder", None),
    "edited_same_size": ("changed_in_folder", None),
    "edited_old_date": ("", "not_proven"),
    "edited_after": ("", "changed_in_folder"),
    "touched_after": ("", "changed_since_look"),
    "moved_away_after": ("", "gone"),
    "read_only": ("read_only", None),
    "line_cut": ("no_line", None),
    "lines_gone": ("unknown_file", None),
}
if os.name == "nt":
    ROWS.update(second_name=("second_name", None), open=("", "open_elsewhere"),
                jxl_open=("", "jxl_open_elsewhere"))
STRANGERS = ("notes.txt", "stranger.tif", "stranger.jpg", "lossy.tif.xmp")


def _journal_edit(folder, change):
    p = Path(folder) / JOURNAL
    lines = [change(json.loads(x)) for x in p.read_text("utf-8").splitlines()]
    p.write_text("".join((x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)) + "\n"
                         for x in lines if x is not None), "utf-8")


def _named(e, name):
    return os.path.basename(str(e.get("source"))) == f"{name}.tif"


@pytest.fixture(scope="module")
def table(tmp_path_factory):
    home = tmp_path_factory.mktemp("good, 旅")
    lib = home / "lib"
    t = lib / "2024 京 [x]" / "a%b" / "_EXPORT" / "TIFF16"
    j = t.parent / "16B_JXL"
    base = [*S.MODE, "--thumbnail-mode", "include", "--scan-distance", "same", "--sync"]
    for i, n in enumerate(("lossless", "no_record_lossless", "rated_no_record_lossless")):
        _tif(t / f"{n}.tif", 60 + i)
    _run(home, ENC, lib, *base, "--distance", "0")
    for i, n in enumerate(ROWS):
        if not (t / f"{n}.tif").exists():
            _tif(t / f"{n}.tif", i, pages=2 if n in (
                "two_pages", "page_gone", "page_unnamed", "scan_page2") else 1)
    px = _pixels(71)
    import numpy as np
    a = np.dstack([px, np.full(px.shape[:2], 65535, px.dtype)])
    a[:20, :20, 3] = 0
    _tif(t / "alpha.tif", 0, pixels=a, extrasamples=["unassalpha"])
    with S.tifffile.TiffWriter(t / "thumbnail_kept.tif") as w:
        w.write(_pixels(72), photometric="rgb", metadata=None)
        w.write(_pixels(72)[::4, ::4], photometric="rgb", metadata=None, subfiletype=1)
    _old(t / "thumbnail_kept.tif")
    whole = {n: (t / f"{n}.tif").read_bytes() for n in ROWS}
    lossy = [lib, *base, "--distance", "0.05"]
    _run(home, ENC, *lossy)
    assert (j / "thumbnail_kept_page1_thumbnail.jxl").exists()
    out, d = _look(home, ENC, *lossy)
    _run(home, ENC, "--set-aside", out)
    folder = _folder(d)
    held = folder / t.relative_to(home)
    assert {f.stem for f in held.glob("*.tif")} == set(ROWS)
    started = _journal(folder)[0]
    assert (started["holds"], started["folder"]) == ("originals", folder.name)

    # What happened before the look.
    def again(name, distance="0.05", seed=None):
        """A TIFF of this name at the old place, converted over the JXL."""
        if seed is None:
            (t / f"{name}.tif").write_bytes(whole[name])
        else:
            _tif(t / f"{name}.tif", seed, days=0)
        _run(home, ENC, lib, *[a for a in base if a != "--sync"], "--distance", distance,
             "--overwrite", "--undated-other-scene", "replace")
        (t / f"{name}.tif").unlink()
    (j / "jxl_gone.jxl").unlink()
    (j / "page_gone_page1.jxl").unlink()
    (j / "page_unnamed_page1.jxl").unlink()
    shutil.copy2(j / "lossy.jxl", j / "jxl_of_another.jxl")
    again("jxl_from_newer_export", seed=200)
    again("jxl_smaller_now", distance="0.5")
    true = [m for m in _marks(j / "jxl_other_picture.jxl") if not m.startswith("jxlphoto-codesum")]
    again("jxl_other_picture", seed=201)
    _set_marks(j / "jxl_other_picture.jxl", true + [
        m for m in _marks(j / "jxl_other_picture.jxl") if m.startswith("jxlphoto-codesum")])
    f = "jxl_rated_other_picture"
    true = [m for m in _marks(j / f"{f}.jxl")]
    again(f, seed=205)
    _set_marks(j / f"{f}.jxl", true)
    S._exif_write("-EXIF:all=", j / "jxl_lost_its_date.jxl")
    for n in ("jxl_rated_one_bit", f, "rated_no_record_lossless"):
        S._exif_write("-XMP-xmp:Rating=5", j / f"{n}.jxl")
    _flip(j / "jxl_rated_one_bit.jxl", os.path.getsize(j / "jxl_rated_one_bit.jxl") - 400)
    for n in ("jxl_no_record", "no_record_lossless", "rated_no_record_lossless"):
        _set_marks(j / f"{n}.jxl", [m for m in _marks(j / f"{n}.jxl")
                                    if not m.startswith("jxlphoto-codesum")])
    _set_marks(j / "jxl_no_marks.jxl", [])
    S._exif_write("-XMP-xmp:Rating=5", j / "jxl_rated.jxl")
    (held / "edited.tif").write_bytes(whole["edited"] + b"more")
    _flip(held / "edited_same_size.tif", 2000)
    _old(held / "edited_same_size.tif", 2)
    _flip(held / "edited_old_date.tif", 2000)
    _old(held / "new_date_only.tif", 1)
    _old(held / "newer_than_its_jxl.tif", -1)
    os.chmod(held / "read_only.tif", stat.S_IREAD)
    if os.name == "nt":
        os.link(held / "second_name.tif", home / "a second name.keep")
    other = home / ASIDE / "2020-01-01 10-00"
    other.mkdir()
    shutil.move(str(j / "jxl_in_aside.jxl"), other / "jxl_in_aside.jxl")

    def change(e):
        if _named(e, "lines_gone") or _named(e, "line_cut") and e["at"] == "done":
            return None
        if _named(e, "line_cut"):
            del e["sha256"]
        if _named(e, "page_unnamed") and e["at"] == "going":
            e["outputs"] = [o for o in e["outputs"] if "_page1" not in o["path"]]
            assert len(e["outputs"]) == 1
        if _named(e, "jxl_in_aside") and e["at"] == "going":
            e["outputs"][0]["path"] = str((other / "jxl_in_aside.jxl").relative_to(home))
        return e
    _journal_edit(folder, change)
    for i, n in enumerate(STRANGERS):
        (held / n).write_bytes(b"somebody's own %d" % i)
    (held / "was empty before").mkdir()
    names = _all(home)
    out, look, said = _ask(home, ENC, folder)
    assert _all(home) == names                      # a look changes nothing

    # What happened between the look and the word.
    (j / "jxl_gone_after.jxl").unlink()
    again("jxl_from_newer_after", seed=203)
    _flip(j / "jxl_damaged.jxl", os.path.getsize(j / "jxl_damaged.jxl") - 400)
    S._exif_write("-XMP-xmp:Rating=5", j / "jxl_rated_after.jxl")
    rated = os.stat(j / "jxl_rated_after.jxl")
    d = json.loads(out.read_text("utf-8"))
    next(p for p in d["photos"] if p["file"].endswith("jxl_rated_after.tif"))["outputs"][0].update(
        size=rated.st_size, mtime_ns=rated.st_mtime_ns)
    out.write_text(json.dumps(d), "utf-8")
    st = os.stat(j / "jxl_touched_after.jxl")
    os.utime(j / "jxl_touched_after.jxl", ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))
    _tif(t / "new_export_waits.tif", 202, days=0)
    (held / "edited_after.tif").write_bytes(whole["edited_after"] + b"more")
    _old(held / "touched_after.tif", 9)
    shutil.move(str(held / "moved_away_after.tif"), home / "moved_away_after.tif")
    _tif(held / "came after.tif", 204)
    rule, opened = Rule(home, folder), []
    if os.name == "nt":
        opened = [open(held / "open.tif", "rb"), open(j / "jxl_open.jxl", "r+b")]
    try:
        printed = _press(home, ENC, folder, out, code=1)
    finally:
        for f in opened:
            f.close()
    yield types.SimpleNamespace(home=home, folder=folder, held=held, look=look, said=said,
                                printed=printed, went=rule.check(), stays=_stays(folder), t=t,
                                j=j, rule=rule)


@pytest.mark.parametrize("name", ROWS)
def test_every_row_of_the_table(table, name):
    look, press = ROWS[name]
    photo = next(p for p in table.look["photos"] if os.path.basename(p["file"]) == f"{name}.tif")
    assert photo["why"] == look, photo
    assert bool(photo["words"]) == bool(look)
    assert table.stays.get(f"{name}.tif", "" if press == "" else None) == press, (
        table.printed[-6000:])
    assert (f"{name}.tif" in table.went) == (press == "")


def test_a_rated_jxl_is_said_in_true_words(table):
    said = [p["words"] for p in table.look["photos"] if p["file"].endswith("jxl_rated.tif")] + [
        e["words"] for e in _lines(table.folder) if e["at"] == "delete_kept"
        and e["source"].endswith("jxl_rated_after.tif")]
    assert len(said) == 2
    for words in said:
        assert "was not found equal to the original's" in words
        assert "the original stays" in words and "Rating" in words


def test_another_picture_is_never_called_a_rating(table):
    said = {os.path.basename(p["file"]): p["words"] for p in table.look["photos"]}
    for n in ("jxl_rated_one_bit", "jxl_rated_other_picture"):
        assert "its picture was changed" in said[f"{n}.tif"]
        assert "does not match its integrity record" in said[f"{n}.tif"]
        assert "a rating" not in said[f"{n}.tif"]
    assert "lost" in said["jxl_lost_its_date.tif"]


def test_no_document_lets_a_person_delete_on_this_word():
    for f in ("docs/behavior_and_limitations.md", "docs/guide_delete_safely.md"):
        for line in (REPO / f).read_text("utf-8").splitlines():
            if "rating" in line and "TIFF" in line:
                assert "by hand" not in line, line


def test_what_is_no_photo_of_the_journal_stays_and_is_named(table):
    why = _whys(table.look)
    for n in STRANGERS:
        assert why[n] == "unknown_file" and (table.held / n).exists()
    assert (table.held / "came after.tif").exists()
    assert set(table.went) == {f"{n}.tif" for n, (_l, p) in ROWS.items() if p == ""}


def test_the_look_says_for_good_before_anything(table):
    assert "FOR GOOD: the Recycle Bin is never used" in table.said
    assert table.look["recycle_bin"] is False and table.look["refused"] is None


def test_the_last_line_counts_what_happened(table):
    end = _lines(table.folder)[-1]
    n, asked = len(table.went), sum(look == "" for look, _p in ROWS.values())
    assert (end["at"], end["deleted"], end["kept"]) == ("delete_end", n, asked - n)
    assert f"Deleted for good: {n} original(s)" in table.printed
    assert f"| {asked - n} stayed" in table.printed


def test_an_empty_folder_of_somebody_stays(table):
    assert (table.held / "was empty before").is_dir()


def test_the_next_look_tells_the_truth(table):
    _out, d, _said = _ask(table.home, ENC, table.folder, name="next.json")
    there = {f.name for f in table.folder.rglob("*") if f.is_file() and f.name != JOURNAL}
    assert set(_whys(d)) == there and not there & table.went
    assert d["deleted"] == len(table.went)


# --- JPEGs ------------------------------------------------------------------------------

JROWS = {
    "same": ("", ""),
    "no_line": ("", ""),                        # its line of checksums.md5 is gone
    "new_date_only": ("", ""),
    "jxl_gone": ("jxl_gone", None),
    "jxl_of_another": ("jxl_other", None),
    "jxl_damaged": ("", "not_proven"),
    "jxl_lossy_now": ("not_lossless", None),
    "exported_again": ("jxl_other", None),      # --new-export replace since
    "edited_old_date": ("", "not_proven"),
    "edited": ("changed_in_folder", None),
}


@pytest.fixture(scope="module")
def jtable(tmp_path_factory):
    home = tmp_path_factory.mktemp("goodj")
    d = home / "lib" / "旅 [x]"
    for i, n in enumerate(JROWS):
        _jpg(d / f"{n}.jpg", i, moment="2024:05:01 10:00:00" if n == "exported_again" else None)
    _run(home, TRA, d, *J_ARGS)
    out, look = _look(home, TRA, d, *J_ARGS)
    _run(home, TRA, "--set-aside", out)
    folder, j = _folder(look), d / "converted_jxl"
    held = folder / "lib" / d.name
    assert len(list(held.glob("*.jpg"))) == len(JROWS)
    (j / "jxl_gone.jxl").unlink()
    shutil.copy2(j / "same.jxl", j / "jxl_of_another.jxl")
    _flip(j / "jxl_damaged.jxl", os.path.getsize(j / "jxl_damaged.jxl") - 300)
    subprocess.run(["cjxl", str(held / "same.jpg"), str(j / "jxl_lossy_now.jxl"), "-d", "1",
                    "-j", "0", "-e", "1"], check=True, capture_output=True)
    ex = S.Image.open(held / "exported_again.jpg")
    ex.save(d / "exported_again.jpg", quality=80, exif=ex.info["exif"])
    ex.close()
    _run(home, TRA, d, *J_ARGS, "--new-export", "replace")
    db = j / "checksums.md5"
    db.write_text("".join(x for x in db.read_text("utf-8").splitlines(True)
                          if "no_line" not in x), "utf-8")
    _old(held / "new_date_only.jpg", 1)
    _flip(held / "edited_old_date.jpg", 900)
    (held / "edited.jpg").write_bytes((held / "edited.jpg").read_bytes() + b"x")
    rule = Rule(home, folder)
    out, look, _said = _ask(home, TRA, folder)
    printed = _press(home, TRA, folder, out, code=1)
    yield types.SimpleNamespace(home=home, look=look, went=rule.check(), stays=_stays(folder),
                                printed=printed)


@pytest.mark.parametrize("name", JROWS)
def test_every_row_of_the_jpeg_table(jtable, name):
    look, press = JROWS[name]
    assert _whys(jtable.look)[f"{name}.jpg"] == look
    assert jtable.stays.get(f"{name}.jpg", "" if press == "" else None) == press, (
        jtable.printed[-5000:])
    assert (f"{name}.jpg" in jtable.went) == (press == "")


# --- a small folder, new for each test -----------------------------------------------------

@pytest.fixture(scope="module")
def pressed(tmp_path_factory):
    """Four JPEGs and two TIFFs in ONE dated folder, two presses of a minute."""
    home = tmp_path_factory.mktemp("small")
    lib = home / "lib"
    for i in range(4):
        _jpg(lib / "a" / f"p{i}.jpg", i + 1)
    _run(home, TRA, lib, *J_ARGS)
    for i in range(2):
        _tif(lib / "b" / "_EXPORT" / "TIFF16" / f"t{i}.tif", i + 1)
    _run(home, ENC, lib, *SYNC)
    out, d = _look(home, TRA, lib, *J_ARGS)
    _run(home, TRA, "--set-aside", out)
    out, d2 = _look(home, ENC, lib, *SYNC)
    folder = _folder(d)
    d2["runs"][0]["folder"] = str(folder)
    out.write_text(json.dumps(d2), "utf-8")
    _run(home, ENC, "--set-aside", out)
    shutil.copytree(lib, home / "master" / "lib")
    shutil.copytree(home / ASIDE, home / "master" / ASIDE)
    return types.SimpleNamespace(home=home, lib=lib, folder=folder, j=folder / JOURNAL,
                                 a=folder / "lib" / "a", b=folder / "lib" / "b")


@pytest.fixture
def x(pressed, monkeypatch):
    for d in ("lib", ASIDE, "elsewhere"):
        shutil.rmtree(pressed.home / d, ignore_errors=True)
    for d in ("lib", ASIDE):
        shutil.copytree(pressed.home / "master" / d, pressed.home / d)
    for f in pressed.home.glob("*.json"):
        f.unlink()
    for k, v in _env(pressed.home).items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("OneDrive", raising=False)
    return pressed


JPEGS, TIFFS = {f"p{i}.jpg" for i in range(4)}, {"t0.tif", "t1.tif"}


@pytest.fixture
def tra():
    import jxl_jpeg_transcoder
    return jxl_jpeg_transcoder


def one_worker(monkeypatch, com):
    kind, line = com._ASIDE_ERASE_AS[TRA]
    monkeypatch.setitem(com._ASIDE_ERASE_AS, TRA, (kind, [*line, "--workers", "1"]))


def test_each_script_deletes_its_own_kind_and_the_folders_it_emptied(x):
    rule = Rule(x.home, x.folder)
    out, d, _s = _ask(x.home, TRA, x.folder)
    assert {n for n, w in _whys(d).items() if w == "other_script"} == TIFFS
    _press(x.home, TRA, x.folder, out, n=4)
    rule.check(JPEGS)
    assert not x.a.exists() and x.b.exists()
    out, d, _s = _ask(x.home, ENC, x.folder)
    assert d["deleted"] == 4
    _press(x.home, ENC, x.folder, out, n=2)
    rule.check(JPEGS | TIFFS)
    assert [f.name for f in x.folder.iterdir()] == [JOURNAL]        # the receipt
    _o, d, _s = _ask(x.home, ENC, x.folder)
    assert (d["photos"], d["deleted"]) == ([], 6)


def test_only_the_photos_of_the_list_go(x):
    rule = Rule(x.home, x.folder)
    out, d, _s = _ask(x.home, TRA, x.folder)
    d["photos"] = [p for p in d["photos"] if p["file"].endswith(("p1.jpg", "p3.jpg"))]
    d["photos"][1]["why"] = "not in the backup"
    out.write_text(json.dumps(d), "utf-8")
    said = _press(x.home, TRA, x.folder, out, n=1)
    rule.check({"p1.jpg"})
    assert "5 more file(s) lie there, nobody asked for them" in said


@pytest.mark.parametrize("typed", ["3", "5", "0", "-4", "4.0", "yes", "٤", ""])
def test_another_number_than_the_look_showed_deletes_nothing(x, typed):
    rule = Rule(x.home, x.folder)
    out, _d, _s = _ask(x.home, TRA, x.folder)
    _run(x.home, TRA, WORD, x.folder, "--only", out, "--photos", typed, code=2)
    rule.check(set())


@pytest.mark.parametrize("line", [
    [], ["--only", "LIST"], ["--photos", "4"], ["--set-aside-look", "OUT", "--photos", "4"],
    ["--only", "LIST", "--photos", "4", "--delete-source"],
    ["--only", "LIST", "--photos", "4", "--photos", "4"], ["--only", "LIST", "--photos", "4", "x"],
    ["--only=LIST", "--photos"], ["--set-aside-look"], ["--only", "LIST", "--sync"]])
def test_no_other_shape_of_the_command(x, line):
    """Without a look and a number typed by a person nothing is deleted, and no
    word typed beside them can change what is asked."""
    rule = Rule(x.home, x.folder)
    out, _d, _s = _ask(x.home, TRA, x.folder)
    line = [w.replace("LIST", str(out)).replace("OUT", str(x.home / "o.json")) for w in line]
    for script in (TRA, ENC):
        _run(x.home, script, WORD, x.folder, *line, code=2)
    _run(x.home, TRA, "--set-aside", out, WORD, x.folder, code=2)
    _run(x.home, TRA, WORD, code=2)
    rule.check(set())


def test_equals_signs_work_too(x):
    out, _d, _s = _ask(x.home, TRA, x.folder)
    _run(x.home, TRA, f"{WORD}={x.folder}", f"--only={out}", "--photos=4")
    assert not x.a.exists()


def _set(**kw):
    return lambda d: d.update(kw)


def _photo(**kw):
    return lambda d: d["photos"][0].update(kw)


LISTS = {
    "no JSON": lambda d: "{",
    "a first look": _set(kind="jxl-photo set aside look"),
    "a later version's": _set(format=2),
    "a refused folder's": _set(refused={"why": "x", "words": "y"}),
    "the other script's": _set(script=ENC),
    "another folder's": lambda d: d.update(folder=d["folder"] + "x"),
    "no photos": _set(photos=[]),
    "photos of another shape": _set(photos={"a": 1}),
    "a photo twice": lambda d: d["photos"].append(dict(d["photos"][0])),
    "twice in capitals": lambda d: d["photos"].append(
        dict(d["photos"][0], file=d["photos"][0]["file"].upper())),
    "a path that leads out": _photo(file="..\\..\\lib\\a\\p0.jpg"),
    "a whole path": _photo(file="C:\\p0.jpg"),
    "a size that is none": _photo(size="12"),
    "no outputs": _photo(outputs=None),
}


@pytest.mark.parametrize("what", LISTS)
def test_a_list_that_is_not_whole_deletes_nothing(x, what):
    rule = Rule(x.home, x.folder)
    out, d, _s = _ask(x.home, TRA, x.folder)
    text = LISTS[what](d)
    out.write_text(text if isinstance(text, str) else json.dumps(d), "utf-8")
    n = sum(1 for p in d["photos"] if isinstance(p, dict) and not p.get("why")) if isinstance(
        d["photos"], list) else 1
    said = _press(x.home, TRA, x.folder, out, n=max(n, 1), code=2)
    assert "Nothing was deleted" in said
    rule.check(set())


def test_a_list_that_says_a_photo_may_go_is_only_a_list(x):
    """Every "why" taken out by hand: the script asks everything again."""
    (x.a / "stranger.jpg").write_bytes((x.a / "p0.jpg").read_bytes())
    (x.lib / "a" / "converted_jxl" / "p2.jxl").unlink()
    rule = Rule(x.home, x.folder)
    out, d, _s = _ask(x.home, TRA, x.folder)
    for p in d["photos"]:
        p["why"] = ""
    d["photos"].append(dict(d["photos"][0], file="lib\\a\\not there.jpg"))
    out.write_text(json.dumps(d), "utf-8")
    _press(x.home, TRA, x.folder, out, code=1)
    rule.check(JPEGS - {"p2.jpg"})
    s = _stays(x.folder)
    assert (s["stranger.jpg"], s["p2.jpg"], s["t0.tif"], s["not there.jpg"]) == (
        "unknown_file", "jxl_gone", "other_script", "gone")


# --- a whole folder -------------------------------------------------------------------------

def _raw(old, new, count=-1):
    def change(x):
        b = x.j.read_bytes()
        assert old in b
        x.j.write_bytes(b.replace(old, new, count))
    return change


def _cut(line, keep):
    def change(x):
        b = x.j.read_bytes().split(b"\n")
        b[line] = b[line][:keep]
        x.j.write_bytes(b"\n".join(b))
    return change


def _add(text):
    return lambda x: x.j.write_bytes(x.j.read_bytes() + text)


def _another_start(**kw):
    def change(x):
        e = dict(_journal(x.folder)[0], **kw)
        _add(json.dumps({k: v for k, v in e.items() if v is not None}).encode() + b"\n")(x)
    return change


def _nested(x):
    d = x.folder / "2020-01-01 10-00"
    d.mkdir()
    shutil.copy2(x.j, d / JOURNAL)


FOLDERS = {
    # what is so with the folder: (change, the code of the refusal, None = not refused)
    "as it was": (lambda x: None, None),
    "no journal": (lambda x: x.j.unlink(), "no_journal"),
    "an empty journal": (lambda x: x.j.write_bytes(b""), "no_start"),
    "older JXLs": (_raw(b'"holds": "originals"', b'"holds": "older_jxls"'), "not_originals"),
    "one of its starts older JXLs": (_raw(b'"holds": "originals"', b'"holds": "older_jxls"', 1),
                                     "not_originals"),
    "the word missing": (_raw(b'"holds": "originals", ', b""), "not_originals"),
    "the word missing once": (_raw(b'"holds": "originals", ', b"", 1), "not_originals"),
    "another word": (_raw(b'"originals"', b'"Originals"'), "not_originals"),
    "a list of words": (_raw(b'"originals"', b'["originals"]'), "not_originals"),
    "no start line": (lambda x: _journal_edit(x.folder, lambda e: e if e["at"] != "start"
                                              else None), "no_start"),
    "a start line cut": (_cut(0, 60), "journal_damaged"),
    "a line cut at its first word": (_cut(3, 8), "journal_damaged"),
    "a line of zeros": (_add(bytes(300)), "journal_damaged"),
    "UTF-16": (lambda x: x.j.write_text(x.j.read_text("utf-8"), "utf-16"), "journal_damaged"),
    "a start line behind half a line": (
        _add(b'{"at": "going", "sou{"at": "start", "holds": "older_jxls"}\n'), "journal_damaged"),
    "a line that is no object": (_add(b"[1]\n"), "newer"),
    "a word of a later version": (_add(b'{"at": "moved_on"}\n'), "newer"),
    "a later format": (_raw(b'"format": 1', b'"format": 2'), "newer"),
    "a later version": (_another_start(version="3.1.0"), "newer"),
    "no version": (_another_start(version=None), "newer"),
    "a folder of another disk merged in": (_another_start(volume=12345), "moved"),
    "a folder of another place merged in": (
        _another_start(base="C:\\elsewhere", base_id=1), "moved"),
    "another dated folder merged in": (_another_start(folder="2020-01-01 10-00"), "merged"),
    "a hole in it": (lambda x: x.j.write_bytes(x.j.read_bytes().replace(
        b'"proof"', b'"pro\0\0', 1)), "journal_damaged"),
    "a JXL in it": (lambda x: (x.folder / "older.jxl").write_bytes(b"x"), "merged"),
    "a JXL deep in it, in capitals": (lambda x: (x.a / "P0.JXL").write_bytes(b"x"), "merged"),
    "a JXL alone in a folder of its own": (
        lambda x: ((x.folder / "Q").mkdir(), (x.folder / "Q" / "p.Jxl").write_bytes(b"x")),
        "merged"),
    "a second journal beside it": (
        lambda x: shutil.copy2(x.j, x.folder / "jxlphoto_set_aside (2).jsonl"), "merged"),
    "a dated folder in it": (_nested, "merged"),
    "half a line of a photo": (_add(b'{"at": "going", "source": "lib\\\\a\\\\p9.j'), None),
    "half a line of a delete": (_add(b'{"at": "delete_beg'), None),
    "with a BOM": (lambda x: x.j.write_bytes(b"\xef\xbb\xbf" + x.j.read_bytes()), None),
}


@pytest.mark.parametrize("what", FOLDERS)
def test_a_folder_is_refused_as_a_whole(x, what):
    out, d, _s = _ask(x.home, TRA, x.folder)            # before it happened
    change, why = FOLDERS[what]
    change(x)
    before = _all(x.home)
    out2, d, said = _ask(x.home, TRA, x.folder, name="again.json", code=2 if why else 0)
    assert (d["refused"] or {}).get("why") == why, d["refused"]
    assert len(d["photos"]) >= 6, d["photos"]
    assert "jxl" not in what.lower() or not why or "JXL" in d["refused"]["words"]
    assert (why is None) == bool(_may(d))
    assert _all(x.home) == before
    if why:
        assert "Nothing was deleted" in said
        _press(x.home, TRA, x.folder, out, code=2)
        assert _all(x.home) == before
    else:
        rule = Rule(x.home, x.folder)
        _press(x.home, TRA, x.folder, out)
        rule.check(JPEGS)


def _renamed(x):
    x.folder.rename(x.folder.with_name("mine"))
    return x.folder.with_name("mine")


def _moved(x):
    to = x.home / "elsewhere" / ASIDE / x.folder.name
    to.parent.mkdir(parents=True)
    x.folder.rename(to)
    return to


@pytest.mark.parametrize("which, why", [
    (lambda x: x.folder.parent, "place"), (lambda x: x.home / "nowhere", "place"),
    (lambda x: x.lib, "no_journal"), (_moved, "moved"), (_renamed, None)])
def test_one_dated_folder_where_it_was_made(x, which, why):
    folder = which(x)
    before = _all(x.home)
    _o, d, _s = _ask(x.home, TRA, folder, code=2 if why else 0)
    assert (d["refused"] or {}).get("why") == why
    assert _all(x.home) == before


@windows
def test_a_link_to_a_dated_folder_is_refused(x):
    link = x.folder.with_name("link")
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(x.folder)], check=True,
                   capture_output=True)
    try:
        _o, d, _s = _ask(x.home, TRA, link, code=2)
        assert d["refused"]["why"] == "link"
    finally:
        os.rmdir(link)


def test_a_folder_a_cloud_program_keeps_is_refused(x, tra, com, monkeypatch):
    before = _all(x.home)
    monkeypatch.setattr(com, "_cloud_folders", lambda: [str(x.home / ASIDE)])
    out = x.home / "cloud.json"
    _main(tra, WORD, x.folder, "--set-aside-look", out, code=2)
    assert json.loads(out.read_text("utf-8"))["refused"]["why"] == "cloud"
    assert _all(x.home) == before


def test_the_answer_of_a_look_lands_on_no_file(x):
    note = x.home / "notes.json"
    note.write_text("[1]", "utf-8")
    first = x.home / "first.json"
    first.write_text(json.dumps({"kind": "jxl-photo set aside look"}), "utf-8")
    before = _all(x.home)
    for out in (note, first, x.a / "p0.jpg", x.folder / "o.json", x.home / "no" / "o.json"):
        _run(x.home, TRA, WORD, x.folder, "--set-aside-look", out, code=2)
    assert _all(x.home) == before and note.read_text("utf-8") == "[1]" and first.exists()
    assert not (x.folder / "o.json").exists()


# --- the step itself ---------------------------------------------------------------------------

@pytest.mark.parametrize("script, names", [(TRA, JPEGS), (ENC, TIFFS)])
def test_line_first_all_held_then_the_delete(x, com, monkeypatch, script, names):
    """At the delete the line is on the disk, and nobody can change or replace
    the photo or its JXL."""
    mod = __import__(script[:-3])
    out, _d, _s = _ask(x.home, script, x.folder)
    rule, seen, refused, real = Rule(x.home, x.folder), [], [], com._HeldFile.delete

    def delete(self):
        last = [e for e in _journal(x.folder) if str(e.get("source")).endswith(
            os.path.basename(self.path))][-1]
        seen.append(last["at"])
        if os.name == "nt":
            (x.home / "_tmp" / "other").write_bytes(b"x")
            for f in (self.path, x.home / last["outputs"][0]["path"]):
                for act in (lambda f=f: open(f, "r+b"), lambda f=f: os.unlink(f),
                            lambda f=f: os.replace(x.home / "_tmp" / "other", f)):
                    with pytest.raises(PermissionError):
                        act()
                    refused.append(f)
        return real(self)
    monkeypatch.setattr(com._HeldFile, "delete", delete)
    one_worker(monkeypatch, com)            # its own file `other` is for one at a time
    _main(mod, WORD, x.folder, "--only", out, "--photos", len(names))
    assert seen == ["deleting"] * len(names)
    assert os.name != "nt" or len(refused) == 6 * len(names)
    rule.check(names)


@windows
def test_the_jxl_is_held_until_the_name_is_gone(x, com, tra, monkeypatch):
    """The photo's handle closes first: its name goes then."""
    out, _d, _s = _ask(x.home, TRA, x.folder)
    order, real = [], com._HeldFile.close

    def close(self):
        if not self._f.closed and "lib" in self.path:
            order.append(Path(self.path).suffix)
        real(self)
    monkeypatch.setattr(com._HeldFile, "close", close)
    go, marks = com._aside_erase, []

    def erase(g, source, finals):
        n = len(order)
        go(g, source, finals)
        marks.append(order[n:])
    monkeypatch.setattr(com, "_aside_erase", erase)
    one_worker(monkeypatch, com)
    _main(tra, WORD, x.folder, "--only", out, "--photos", 4)
    assert len(marks) == 4 and all(m[0] == ".jpg" and ".jxl" in m[1:] for m in marks), marks


@pytest.mark.parametrize("script, name", [(TRA, "p2.jpg"), (ENC, "t1.tif")])
@pytest.mark.parametrize("which", ["photo", "jxl"])
def test_changed_after_the_proof_it_stays(x, com, monkeypatch, script, name, which):
    """Same size, same date, between the gate and the hold."""
    mod = __import__(script[:-3])
    out, d, _s = _ask(x.home, script, x.folder)
    jxl = next(p for p in d["photos"] if p["file"].endswith(name))["outputs"][0]["path"]
    real, changed = com._aside_erase, []

    def erase(g, source, finals):
        if source.name == name:
            f = source if which == "photo" else Path(jxl)
            _flip(f, os.path.getsize(f) - 700)
            changed.append((source, source.read_bytes()))
        return real(g, source, finals)
    monkeypatch.setattr(com, "_aside_erase", erase)
    _main(mod, WORD, x.folder, "--only", out, "--photos", _may(d), code=1)
    assert changed[0][0].read_bytes() == changed[0][1]
    assert _stays(x.folder) == {name: "changed_since_look" if which == "photo" else "jxl_changed"}


@pytest.mark.parametrize("script, name", [(TRA, "p2.jpg"), (ENC, "t1.tif")])
def test_the_journals_word_alone_is_no_proof(x, script, name):
    """Everything the journal says fits, sizes, dates and the photo's SHA-256:
    the JXL no longer gives the photo back."""
    out, d, _s = _ask(x.home, script, x.folder)
    p = next(p for p in d["photos"] if p["file"].endswith(name))
    _flip(p["outputs"][0]["path"], p["outputs"][0]["size"] - 300)
    out, d, _s = _ask(x.home, script, x.folder)
    rule = Rule(x.home, x.folder)
    _press(x.home, script, x.folder, out, code=1)
    rule.check((JPEGS if script == TRA else TIFFS) - {name})
    assert _stays(x.folder) == {name: "not_proven"}


@pytest.mark.parametrize("script, name", [(TRA, "p2.jpg"), (ENC, "t1.tif")])
def test_another_sha_in_the_journal_keeps_the_photo(x, script, name):
    """The JXL proves the photo, the journal names other bytes: something here
    is not what was set aside."""
    def change(e):
        if str(e.get("source")).endswith(name) and "sha256" in e:
            e["sha256"] = "0" * 64
        return e
    _journal_edit(x.folder, change)
    rule = Rule(x.home, x.folder)
    out, d, _s = _ask(x.home, script, x.folder)
    if not _whys(d)[name]:
        _press(x.home, script, x.folder, out, code=1)
        assert _stays(x.folder) == {name: "changed_in_folder"}
    assert name not in rule.check()


def test_without_its_line_nothing_is_deleted(x, tra, com, monkeypatch):
    """A full disk, made up: the second photo's line fails."""
    out, _d, _s = _ask(x.home, TRA, x.folder)
    rule, real, n = Rule(x.home, x.folder), com._AsideJournal.write, []

    def write(self, at, **f):
        if at == "deleting":
            n.append(at)
            if len(n) == 2:
                class Full:
                    def write(self, *_a):
                        raise OSError(28, "No space left on device")

                    def close(self):
                        pass
                self._f.close()
                self._f = Full()
        return real(self, at, **f)
    monkeypatch.setattr(com._AsideJournal, "write", write)
    one_worker(monkeypatch, com)
    _main(tra, WORD, x.folder, "--only", out, "--photos", 4, code=2)
    assert len(rule.check()) == 1


def test_a_journal_that_cannot_be_written_stops_it_before_the_first(x):
    out, _d, _s = _ask(x.home, TRA, x.folder)
    os.chmod(x.j, stat.S_IREAD)
    try:
        said = _press(x.home, TRA, x.folder, out, code=2)
        assert "Nothing was deleted" in said and {f.name for f in x.a.iterdir()} == JPEGS
    finally:
        os.chmod(x.j, stat.S_IREAD | stat.S_IWRITE)


def test_without_the_program_that_proves_nothing_is_deleted(x, tra, monkeypatch):
    out, _d, _s = _ask(x.home, TRA, x.folder)
    rule = Rule(x.home, x.folder)
    monkeypatch.setattr(tra, "_tool_at_least", lambda *_a: False)
    _main(tra, WORD, x.folder, "--only", out, "--photos", 4, code=2)
    rule.check(set())
    assert not tra._ASIDE and sys.argv[0] != tra.__file__


def test_windows_refuses_the_delete(x, tra, com, monkeypatch):
    out, _d, _s = _ask(x.home, TRA, x.folder)
    rule, real = Rule(x.home, x.folder), com._HeldFile.delete

    def delete(self):
        if "p1" in os.path.basename(self.path):
            raise PermissionError(13, "no")
        real(self)
    monkeypatch.setattr(com._HeldFile, "delete", delete)
    _main(tra, WORD, x.folder, "--only", out, "--photos", 4, code=1)
    rule.check(JPEGS - {"p1.jpg"})
    assert _stays(x.folder) == {"p1.jpg": "delete_refused"}
    _o, d, _s = _ask(x.home, TRA, x.folder, name="n.json")
    assert (_whys(d)["p1.jpg"], d["deleted"]) == ("", 3)
    # A photo that is lost later was not deleted by us: the way back says so.
    lost = x.a / "p1.jpg"
    lost.unlink()
    assert _ask(x.home, TRA, x.folder, name="n.json")[1]["deleted"] == 3
    said = _run(x.home, TRA, "--set-aside-back", x.folder, code=1).stdout
    assert said.count("NOT FOUND") == 1 and "p1.jpg" in said


def test_a_stop_finishes_the_one_in_hand(x, tra, com, monkeypatch):
    out, _d, _s = _ask(x.home, TRA, x.folder)
    rule, real = Rule(x.home, x.folder), com._aside_erase

    def erase(g, source, finals):
        real(g, source, finals)
        g._ctrl_c_seen = True
    monkeypatch.setattr(com, "_aside_erase", erase)
    one_worker(monkeypatch, com)
    _main(tra, WORD, x.folder, "--only", out, "--photos", 4, code=130)
    assert len(rule.check()) == 1
    assert sorted(_stays(x.folder).values()) == ["stopped"] * 3
    assert _journal(x.folder)[-1]["stopped"] is True


def test_no_other_delete_is_reached(x, tra, enc, monkeypatch):
    """Every way Python has to delete or replace: none gets a photo or a JXL,
    and a gate that is asked without the word of this run lets nothing go."""
    gone = []
    for mod, names in ((os, ("unlink", "remove", "replace", "rename")),
                       (shutil, ("move", "rmtree"))):
        for n in names:
            real = getattr(mod, n)

            def spy(p, *a, _real=real, **k):
                gone.append(str(p))
                return _real(p, *a, **k)
            monkeypatch.setattr(mod, n, spy)
    monkeypatch.setattr(Path, "unlink", lambda self, missing_ok=False: gone.append(str(self)))
    for mod, n in ((tra, 4), (enc, 2)):
        out = x.home / f"{n}.json"
        _main(mod, WORD, x.folder, "--set-aside-look", out)
        _main(mod, WORD, x.folder, "--only", out, "--photos", n)
        assert mod._LET_GO["how"] != "erase" and not mod._ASIDE and mod.DELETE_SOURCE is False
    assert not [p for p in gone if (str(x.lib).lower() in p.lower() or ASIDE in p)
                and not p.endswith("jxlphoto_set_aside.lock")], gone
    assert not x.a.exists() and not x.b.exists()


# --- beside others -------------------------------------------------------------------------------

def test_one_at_a_time_and_never_beside_a_way_back(x, com):
    out, _d, _s = _ask(x.home, TRA, x.folder)
    rule = Rule(x.home, x.folder)
    with com._aside_locked(x.folder.parent):
        said = _press(x.home, TRA, x.folder, out, code=2)
        assert "another run is setting originals aside, putting them back or deleting them" in said
        rule.check(set())
    _press(x.home, TRA, x.folder, out)
    rule.check(JPEGS)


@pytest.mark.parametrize("beside", ["delete", "back", "sync"])
def test_two_at_once(x, beside):
    """Each photo is deleted once, or back at home, or still there."""
    out, _d, _s = _ask(x.home, TRA, x.folder)
    want = {f.name: f.read_bytes() for f in x.a.iterdir()}
    jxls = {f.name: f.read_bytes() for f in (x.lib / "a" / "converted_jxl").glob("*.jxl")}
    lines = [[WORD, x.folder, "--only", out, "--photos", 4],
             {"delete": [WORD, x.folder, "--only", out, "--photos", 4],
              "back": ["--set-aside-back", x.folder],
              "sync": [x.lib, *J_ARGS]}[beside]]
    ps = [subprocess.Popen([sys.executable, str(REPO / TRA), *map(str, a)], env=_env(x.home),
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT) for a in lines]
    said = [p.communicate(timeout=120)[0].decode("utf-8", "replace") for p in ps]
    for name, data in want.items():
        places = [p for p in (x.a / name, x.lib / "a" / name) if p.exists()]
        assert len(places) <= 1 and all(p.read_bytes() == data for p in places), said
        if not places:
            assert [e["at"] for e in _lines(x.folder) if str(e.get("source")).endswith(name)
                    and e["at"].startswith("delet")] == ["deleting", "deleted"], said
    assert {f.name: f.read_bytes() for f in (x.lib / "a" / "converted_jxl").glob("*.jxl")} == jxls
    if beside == "delete":
        assert not x.a.exists() and sorted(p.returncode for p in ps) in ([0, 0], [0, 2]), said


def test_the_same_list_twice(x):
    out, _d, _s = _ask(x.home, TRA, x.folder)
    _press(x.home, TRA, x.folder, out)
    said = _press(x.home, TRA, x.folder, out)
    assert said.count("DELETED BEFORE") == 4 and "4 were deleted before" in said


@pytest.mark.parametrize("killed", [False, True])
def test_the_way_back_after_a_part_was_deleted(x, killed):
    """After a kill between the delete and its second line nobody can tell:
    each such photo is named, and never called deleted, lost or at home."""
    out, d, _s = _ask(x.home, TRA, x.folder)
    d["photos"] = [p for p in d["photos"] if p["file"].endswith(("p0.jpg", "p1.jpg"))]
    out.write_text(json.dumps(d), "utf-8")
    _press(x.home, TRA, x.folder, out)
    if killed:
        _journal_edit(x.folder, lambda e: None if e["at"] in ("deleted", "delete_end") else e)
        _o, d, said = _ask(x.home, TRA, x.folder, name="k.json")
        assert (d["deleted"], d["untold"], said.count("COULD NOT BE TOLD")) == (0, 2, 2)
        said = _press(x.home, TRA, x.folder, out, n=2, code=1)
        assert "DELETED BEFORE" not in said and "2 could not be told" in said
        assert _ask(x.home, TRA, x.folder, name="k.json")[1]["untold"] == 2
    said = _run(x.home, TRA, "--set-aside-back", x.folder, code=int(killed)).stdout
    assert said.count("COULD NOT BE TOLD") == 2 * killed
    assert "NOT FOUND" not in said
    assert {f.name for f in (x.lib / "a").glob("*.jpg")} == {"p2.jpg", "p3.jpg"}


def _begun(x, name="p1.jpg"):
    """Killed between the line "deleting" and the delete."""
    line = next(e for e in _lines(x.folder) if e["at"] == "going" and e["source"].endswith(name))
    _add(json.dumps({"at": "delete_begin"}).encode() + b"\n"
         + json.dumps(dict(line, at="deleting")).encode() + b"\n")(x)
    return x.a / name


@pytest.mark.parametrize("where, untold", [
    ("lies there", 0), ("home by hand", 0), ("home, another date", 0), ("another dated folder", 0),
    ("another export at home", 1), ("same size at home", 1), ("nowhere", 1), ("elsewhere", 1)])
def test_a_delete_that_was_begun_is_told_by_the_disk(x, where, untold):
    """Never "deleted before" of a photo that lies whole at home."""
    out, d, _s = _ask(x.home, TRA, x.folder)
    d["photos"] = [p for p in d["photos"] if p["file"].endswith("p1.jpg")]
    out.write_text(json.dumps(d), "utf-8")
    photo, home = _begun(x), x.lib / "a" / "p1.jpg"
    data = photo.read_bytes()
    if where != "lies there":
        photo.unlink()
    if where.startswith("home"):
        home.write_bytes(data)
    elif where == "another export at home":
        _jpg(home, 77)
    elif where == "same size at home":
        home.write_bytes(data[:-9] + b"x" * 9)
    elif where in ("another dated folder", "elsewhere"):
        to = (x.folder.with_name("2020-01-01 10-00") if where[0] == "a" else x.home / "elsewhere"
              ) / "lib" / "a" / "p1.jpg"
        to.parent.mkdir(parents=True)
        to.write_bytes(data)
    before = _all(x.home)
    _o, d, said = _ask(x.home, TRA, x.folder, name="l.json")
    assert (d["deleted"], d["untold"]) == (0, untold) and "were deleted for good" not in said
    assert _all(x.home) == before
    if where == "lies there":
        assert _may(d) == 4
        return
    said = _press(x.home, TRA, x.folder, out, n=1, code=1)
    assert "DELETED BEFORE" not in said and ("COULD NOT BE TOLD" in said) == bool(untold)
    said = _run(x.home, TRA, "--set-aside-back", x.folder, code=None).stdout
    assert said.count("COULD NOT BE TOLD") == untold
    if where.startswith("home"):
        assert "NOT FOUND" not in said and home.read_bytes() == data


@windows
def test_a_folder_that_cannot_be_looked_into(x):
    """Its photos lie there: never "no longer there", nor deleted."""
    out, _d, _s = _ask(x.home, TRA, x.folder)
    _begun(x)
    who = os.environ["USERNAME"]
    subprocess.run(["icacls", str(x.a), "/deny", f"{who}:(RD)"], check=True, capture_output=True)
    try:
        _o, d, said = _ask(x.home, TRA, x.folder, name="l.json")
        assert d["not_looked_into"] == [str(x.a)] and (d["deleted"], d["untold"]) == (0, 0)
        assert "COULD NOT BE TOLD" not in said
        said = _press(x.home, TRA, x.folder, out, code=1)
        assert said.count("STAYS (its folder cannot be looked into)") == 4
    finally:
        subprocess.run(["icacls", str(x.a), "/remove:d", who], check=True, capture_output=True)
    assert set(_stays(x.folder).values()) == {"unreadable"} and len(list(x.a.iterdir())) == 4


def test_a_first_line_half_written_does_not_block_the_way_back(x):
    """A full disk at the very first line, then the same list pressed again."""
    b = x.j.read_bytes()
    x.j.write_bytes(b[:70] + b"\n" + b)
    _o, d, _s = _ask(x.home, TRA, x.folder, code=2)
    assert d["refused"]["why"] == "journal_damaged"
    _run(x.home, TRA, "--set-aside-back", x.folder)
    assert {f.name for f in (x.lib / "a").glob("*.jpg")} == JPEGS


def test_a_library_renamed_before_it_was_set_aside(tmp_path):
    """Kept going with --provenance content: its JXLs name another place, and
    their bytes prove the photos all the same."""
    home, lib = tmp_path / "h", tmp_path / "h" / "Photos"
    for i in range(2):
        _tif(home / "lib" / "_EXPORT" / "TIFF16" / f"t{i}.tif", i + 1)
    _run(home, ENC, home / "lib", *SYNC)
    (home / "lib").rename(lib)
    out, d = _look(home, ENC, lib, *SYNC, "--provenance", "content")
    _run(home, ENC, "--set-aside", out)
    folder = _folder(d)
    rule = Rule(home, folder)
    out, d, _s = _ask(home, ENC, folder)
    assert _may(d) == 2, _whys(d)
    _press(home, ENC, folder, out)
    rule.check(TIFFS)


def test_the_next_sync_leaves_the_jxls_alone(x):
    out, _d, _s = _ask(x.home, TRA, x.folder)
    _press(x.home, TRA, x.folder, out)
    before = _all(x.lib)
    _run(x.home, TRA, x.lib, *J_ARGS, code=None)
    _run(x.home, ENC, x.lib, *SYNC, code=None)
    assert {k: v for k, v in _all(x.lib).items() if k in before} == before


@pytest.mark.own_process
@pytest.mark.parametrize("n", [1, 2, 3])
def test_killed_in_the_middle(x, n):
    """The real thing, killed at its n-th line (every step: the round's report)."""
    out, _d, _s = _ask(x.home, TRA, x.folder)
    rule = Rule(x.home, x.folder)
    p = subprocess.Popen([sys.executable, str(REPO / TRA), WORD, str(x.folder), "--only", str(out),
                          "--photos", "4"], env=_env(x.home), stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    end = time.monotonic() + 60
    while p.poll() is None and time.monotonic() < end:
        with open(x.j, "rb") as f:
            if f.read().count(b'"deleting"') >= n:
                break
    p.kill()
    p.wait()
    went = rule.check()
    out, d, _s = _ask(x.home, TRA, x.folder, name="after.json")
    assert d["deleted"] + d["untold"] == len(went) and _may(d) == 4 - len(went)
    if _may(d):                         # none left: the killed run had come to the last one
        _press(x.home, TRA, x.folder, out)
        assert not x.a.exists()
    rule.check(JPEGS)


# --- nothing does it by itself --------------------------------------------------------------------

def test_the_word_is_hidden_and_no_job_holds_it(x):
    import jxl_photo
    for script in (ENC, TRA, DEC, REC, "jxl_photo.py"):
        r = subprocess.run([sys.executable, str(REPO / script), "--help"], capture_output=True,
                           text=True, encoding="utf-8", env=dict(os.environ, PYTHONUTF8="1"))
        assert "set-aside" not in r.stdout
    assert "never part of a job" in jxl_photo._expert_flags_problem("tiff", "jxl", f"{WORD} x")
    out, _d, _s = _ask(x.home, TRA, x.folder)
    before = _all(x.home)
    for script in (DEC, REC, "jxl_photo.py"):
        _run(x.home, script, WORD, x.folder, "--only", out, "--photos", 4, code=2)
    assert _all(x.home) == before


def test_one_caller_lets_originals_be_erased():
    """The word "erase" is chosen in one place, by the command alone."""
    import re
    text = {f: (REPO / f).read_text("utf-8") for f in
            (ENC, TRA, DEC, REC, "jxl_photo.py", "jxl_photo_common.py")}
    assert sum(len(re.findall(r'prove, "erase"\)', t)) for t in text.values()) == 1
    assert sum(len(re.findall(r'_LET_GO\["how"\] = "erase"', t)) for t in text.values()) == 0
    assert "set-aside-delete" not in text["jxl_photo.py"].replace("--set-aside-delete z", "")

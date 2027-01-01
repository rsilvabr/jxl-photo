"""An event got another name: the copies note the new place, as their masters do (3.0.0-beta2).

A sync makes a copy again only where the copy and its master name one place (the recompressor's
overwrite guard). A press that wrote into the masters alone left each copy of the event refused
for good, once its photo was edited. The library is that of test_b2_renamed_give.py; its copies
are whole ones here, not resized, for those alone say what they were made from.
"""
import json
import os
import shutil
import stat
import subprocess
import sys

import pytest
import tifffile

import test_b2_renamed_give as give
from test_b2_renamed_give import NEW, OLD, STEPS, again, common, enc, lib, tra, wp  # noqa: F401 (lib: the fixture)

pytestmark = give.pytestmark
PLAIN = ("jxl_recompressor.py", ["--distance", "1", "--no-preflight", "--on-scan", "convert"])


@pytest.fixture(scope="module", autouse=True)
def _whole_copies():
    had, STEPS["copies"] = STEPS["copies"], PLAIN
    yield
    STEPS["copies"] = had


made = give.made


def says(f):
    x = common._jxl_says(f)
    return x.srcs, x.sums


def names(f, photo):
    return common._record_names_kind(says(f)[0], photo)


def boxes(f):
    """Every box of a JXL but its XMP."""
    return [(t, bytes(p)) for t, p in common._exif_boxes_of(f)], common._codesum_token(f)


def history(f):
    d, = json.loads(enc._run_exiftool_argfile(["-j", "-G1", "-a", "-struct", "-XMP:all", "-EXIF:all", "-ICC_Profile:all", str(f)]).stdout)
    rel = d.pop("XMP-dc:Relation")
    d.pop("SourceFile")
    return d, [x for x in rel if not x.startswith(("jxlphoto-src:", "jxlphoto-was:"))]


def all_right(x, new=NEW):
    """Every master and its copy name the photo at its new place."""
    for m in (x.m / new).rglob("*.jxl"):
        c = x.c / m.relative_to(x.m)
        photo = x.s / m.relative_to(x.m).with_suffix(".tif")
        photo = photo if photo.exists() else photo.with_name(photo.name.replace("_page1", ""))
        assert names(m, photo) and says(c)[0] == says(m)[0], c
    return True


def dates(x):
    return {str(f.relative_to(x.lib)): f.stat().st_mtime_ns for d in (x.m, x.c) for f in d.rglob("*.jxl")}


def test_an_edit_after_the_press_makes_its_master_and_its_copy_and_no_other(lib):
    new, had = lib.rename(), lib.pictures()
    before = {f.relative_to(lib.c / OLD): (boxes(f), history(f), f.stat().st_mtime_ns) for f in (lib.c / OLD).rglob("*.jxl")}
    r, said = lib.press()
    assert r["done"] and r["notes"] == {"mended": 14} and r["not_told"] == 0 and not r["unfinished"]
    turns = [(x["n"], x["of"]) for x in said if x["at"] == "notes"]
    assert turns == sorted(turns) and turns[-1] == (14, 14) and all_right(lib)
    # Only that one value: the picture, the EXIF, the History and the date are as they were.
    assert before == {f.relative_to(lib.c / NEW): (boxes(f), history(f), f.stat().st_mtime_ns) for f in (lib.c / NEW).rglob("*.jxl")}
    assert lib.pictures() == had and not list(lib.lib.rglob("*.tmp"))
    assert lib.sync() == {"m": 0, "p": 0, "c": 0}
    now = lib.snap()
    assert lib.give()["changed"] is False and lib.snap() == now         # pressed again: nothing is written
    again(new / "I_1.tif")
    was = dates(lib)
    assert lib.sync() == {"m": 1, "p": 0, "c": 1}
    after = dates(lib)
    assert {k for k in after if after[k] != was.get(k)} == {f"{d}\\{NEW}\\I_1.jxl" for d in "MC"} and lib.not_right() == [] and all_right(lib)


def test_a_photo_that_was_edited_before_the_press(lib):
    """Both JXLs of it are older ones and leave; they are made anew, and the later edit goes the same way."""
    new = lib.rename()
    again(new / "I_1.tif")
    r, _ = lib.press()
    assert r["aside"]["jxls"] == 2 and r["notes"] == {"mended": 12}
    assert lib.sync() == {"m": 1, "p": 0, "c": 1} and all_right(lib)
    again(new / "I_1.tif", 0.5)
    assert lib.sync() == {"m": 1, "p": 0, "c": 1} and lib.not_right() == []


def test_a_copy_that_waits_for_its_turn_is_still_made_after_it(lib):
    """The master was made again before the folder got its name, the copy not yet: both name one place, and go on doing so."""
    again(lib.s / OLD / "I_1.tif")
    lib.run(give.ENC, str(lib.s), str(lib.m), *give.KEPT, *STEPS["masters"][1])
    m, c = lib.m / OLD / "I_1.jxl", lib.c / OLD / "I_1.jxl"
    assert says(m)[0] == says(c)[0] and says(m)[1] != says(c)[1]
    lib.rename()
    r, _ = lib.press()
    assert r["notes"] == {"mended": 14} and r["not_told"] == 0
    assert lib.sync() == {"m": 0, "p": 0, "c": 1} and all_right(lib) and lib.not_right() == []


def _marked(f, *lines):
    st = f.stat()
    r = enc._run_exiftool_argfile(["-overwrite_original", *lines, str(f)])
    assert r.returncode == 0, r.stderr
    enc.reorder_jxl_boxes(f)
    os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns))


@pytest.mark.parametrize("how, said", [("another photo's", 1), ("two places", 1), ("says nothing", 0), ("not ours", 0), ("a packed JPEG", 0), ("no master", 0)])
def test_what_is_no_proven_copy_stays_as_it_is(lib, how, said):
    c = lib.c / OLD / "I_1.jxl"
    (src,), (sum_,) = says(c)
    if how == "another photo's":
        _marked(c, f"-XMP-dc:Relation-=jxlphoto-src:{src}", f"-XMP-dc:Relation-=jxlphoto-srcsum:{sum_}", "-XMP-dc:Relation+=jxlphoto-src:" + "a" * 16, "-XMP-dc:Relation+=jxlphoto-srcsum:" + "b" * 16)
    elif how == "two places":
        _marked(c, "-XMP-dc:Relation+=jxlphoto-src:" + "a" * 16)
    elif how == "says nothing":
        _marked(c, f"-XMP-dc:Relation-=jxlphoto-src:{src}", f"-XMP-dc:Relation-=jxlphoto-srcsum:{sum_}")
    elif how == "not ours":
        _marked(c, "-XMP:all=")
    elif how == "a packed JPEG":
        shutil.copy2(lib.p / OLD / "phone.jxl", c)
    else:
        (lib.m / OLD / "I_1.jxl").unlink()
        (lib.s / OLD / "I_1.tif").unlink()
    had = c.read_bytes()
    lib.rename()
    r, _ = lib.press()
    assert r["done"] and (lib.c / NEW / "I_1.jxl").read_bytes() == had
    assert r["not_told"] == said and r["not_told_photos"] == [str(lib.c / NEW / "I_1.jxl")][:said]
    assert "failed" not in r["notes"]           # (the way on that is said of these is one for masters)


def test_two_steps_of_copies_and_one_that_is_off(lib):
    small = lib.lib / "Small"
    shutil.copytree(lib.c, small)
    off = lib.lib / "Off"
    shutil.copytree(lib.c, off)
    had = {f.name: f.read_bytes() for f in (off / OLD).glob("*.jxl")}
    steps = [*lib.steps, {"id": "c2", "kind": "copies", "source": str(lib.m), "output": str(small)}, {"id": "c3", "kind": "copies", "source": str(lib.m), "output": str(off), "on": False}]
    lib.rename()
    r = wp._Renamed({"steps": steps, "others": []}).give(str(lib.s / OLD), str(lib.s / NEW))
    assert r["notes"] == {"mended": 21} and all_right(lib)
    for f in (small / NEW).rglob("*.jxl"):
        assert says(f)[0] == says(lib.m / f.relative_to(small))[0]
    assert {f.name: f.read_bytes() for f in (off / OLD).glob("*.jxl")} == had


@pytest.mark.parametrize("how", ["open", "read only", "saved meanwhile"])
def test_a_copy_that_cannot_be_written_is_said_and_done_at_the_next_press(lib, how, monkeypatch):
    lib.rename()
    f = lib.c / NEW / "I_2.jxl"
    was = lib.c / OLD / "I_2.jxl"
    had, held = was.read_bytes(), None
    real = enc._rewrite_master_relation

    def rewrite(j, *a):
        nonlocal held
        if j == f and how == "open":
            held = open(f, "rb")
        elif j == f and how == "saved meanwhile":
            flush = enc._flush_to_disk
            monkeypatch.setattr(enc, "_flush_to_disk", lambda t: (os.utime(f), flush(t))[1])
        return real(j, *a)
    monkeypatch.setattr(enc, "_rewrite_master_relation", rewrite)
    if how == "read only":
        os.chmod(was, stat.S_IREAD)
    try:
        r = lib.give()
    finally:
        if held:
            held.close()
    assert r["notes"] == {"mended": 13} and r["not_told_photos"] == [str(f)] and not r["unfinished"] and f.read_bytes() == had
    assert not list(lib.lib.rglob("*.tmp"))
    os.chmod(f, stat.S_IWRITE)
    monkeypatch.undo()
    monkeypatch.setattr(common, "_aside_base", lambda f: str(lib.lib))
    r = lib.give()                                  # (the masters have their note already: the bytes prove it)
    assert r["notes"] == {"mended": 1} and r["not_told"] == 0 and all_right(lib)


# Ended hard before, in the middle of and after the notes; and by Stop.
CUT = """
import os, signal, sys
sys.path[:0] = [{repo!r}, {tests!r}]
import jxl_photo as w, jxl_tiff_encoder as enc, jxl_photo_common as c
real_base = c._aside_base
c._aside_base = lambda f: {base!r} if c._under(f, {base!r}) else real_base(f)
n, at, how = [0], {at}, {how!r}
def end():
    if how == "stop":
        signal.raise_signal(signal.SIGINT)
    else:
        os._exit(77)
real, flush, heard = enc._rewrite_master_relation, enc._flush_to_disk, w._Renamed._heard
def rewrite(*a):
    n[0] += 1
    if n[0] == at and how != "middle":
        end()
    return real(*a)
def middle(t):
    if n[0] == at and how == "middle":
        end()
    return flush(t)
def masters(self, *a):
    if at == 99:
        end()
    return heard(self, *a)
enc._rewrite_master_relation, enc._flush_to_disk, w._Renamed._heard = rewrite, middle, masters
sys.exit(w._renamed_main(["--json", "--do", "give"]))
"""


def _cut(lib, at, how):
    f = lib.home / "cut.py"
    f.write_text(CUT.format(repo=str(give.REPO), tests=str(give.REPO / "tests"), base=str(lib.lib), at=at, how=how), "utf-8")
    r = subprocess.run([sys.executable, str(f)], input=json.dumps({"schema": 1, **lib.ask(old=str(lib.s / OLD), new=str(lib.s / NEW))}).encode() + b"\n", capture_output=True,
                       env=dict(os.environ, JXLPHOTO_SETTINGS="", JXLPHOTO_ASIDE_RECEIPTS="", JXLPHOTO_LOG_DIR=str(lib.home / "logs"), PYTHONUTF8="1", TEMP=str(lib.home / "tmp"), TMP=str(lib.home / "tmp")), timeout=300)
    if how != "stop":
        assert r.returncode == 77, r.stderr.decode("utf-8", "replace")[-2000:]
        return None
    return json.loads(r.stdout.splitlines()[-1])


@pytest.mark.parametrize("at, how", [(1, "kill"), (4, "kill"), (4, "middle"), (99, "kill"), (1, "stop"), (4, "stop"), (7, "stop")])
@pytest.mark.parametrize("edited", [False, True])
def test_cut_in_the_notes_then_an_edit_and_pressed_again(lib, at, how, edited):
    new, had = lib.rename(), lib.pictures()
    r = _cut(lib, at, how)
    assert r is None or r["unfinished"] == "stopped" and r["changed"], r
    assert had <= lib.pictures()
    x, = lib.look()["unfinished"]                   # the next look offers to finish it
    assert x["new"] == str(new)
    if edited:                                      # and somebody goes on working before that
        again(new / "I_1.tif")
        lib.sync(code=None)
        r = lib.give()
        assert r["aside"]["jxls"] == 2 and r["not_told"] == 0, r
    else:
        r = wp._Renamed(lib.ask()).give(x["old"], x["new"])
        assert r["not_told"] == 0 and not r["unfinished"], r
        assert lib.sync() == {"m": 0, "p": 0, "c": 0}
    lib.sync()
    assert all_right(lib) and lib.not_right() == [] and had <= lib.pictures() and lib.look()["unfinished"] == []
    again(new / "I_3.tif")
    assert lib.sync() == {"m": 1, "p": 0, "c": 1} and lib.not_right() == []


def test_the_copies_are_not_written_where_the_photo_is_another(lib):
    """Finished without the old name, one photo saved in between: its master gets no note, and its copy none either."""
    new = lib.rename()
    _cut(lib, 1, "kill")
    again(new / "I_1.tif")
    m, c = lib.m / NEW / "I_1.jxl", lib.c / NEW / "I_1.jxl"
    had = m.read_bytes(), c.read_bytes()
    r = wp._Renamed(lib.ask()).give("", str(new))
    assert r["notes"] == {"mended": 12, "other_bytes": 1} and (m.read_bytes(), c.read_bytes()) == had


@pytest.mark.parametrize("words", [("--thumbnail-mode", "include"), ("--multipage-mode", "split_all")])
@pytest.mark.parametrize("small_first", [False, True])
def test_a_small_page_that_only_the_job_keeps_gets_its_note(lib, words, small_first):
    """The press runs the encoder with its own settings, and these leave out Capture One's: its master kept the old place,
    and the whole photo was refused after its next edit."""
    def photo(at, seed):
        with tifffile.TiffWriter(at / "T_1.tif") as t:
            for step, kind in ((4, 1), (1, 0)) if small_first else ((1, 0), (4, 1)):
                t.write(give._pixels(seed)[::step, ::step], photometric="rgb", metadata=None, subfiletype=kind, software="Capture One 23 Windows")
    masters = lambda **k: lib.run(give.ENC, str(lib.s), str(lib.m), *give.KEPT, *STEPS["masters"][1], *words, **k)
    photo(lib.s / OLD, 77)
    masters()
    assert len(list((lib.m / OLD).glob("T_1*.jxl"))) == 2
    new = lib.rename()
    r, _ = lib.press()
    assert r["not_told"] == 0 and r["notes"]["mended"] == 16 and "failed" not in r["notes"], r     # (these two have no copy yet)
    assert all(names(f, new / "T_1.tif") for f in (lib.m / NEW).glob("T_1*.jxl"))
    photo(new, 78)
    masters()

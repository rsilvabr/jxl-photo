#!/usr/bin/env python3
"""3.0.0-dev7 (item 8 of round L1): JPEGs given back from their archives into the
folder where the originals still lie. Each original was replaced by its own bytes, as
a new file with today's date; the next sync of the archives saw a newer JPEG and made
the JXL again, and the two jobs took turns for ever. The JPEG that is there and is the
very one the JXL gives back stays as it is, and counts as up to date.

Real tools, a hostile folder. A JPEG that differs, and what a delete takes, is as before.
"""
import hashlib
import os
import time

import pytest

from _r128_helpers import HOSTILE, needs_tools, run, summary
from _r130_helpers import write_jpeg

pytestmark = needs_tools
SAME = "SKIP (up to date: the same JPEG is there, byte for byte)"
HOW = {"sync": ("--sync",), "overwrite": ("--overwrite",), "the guard off": ("--sync", "--no-overwrite-guard")}


def told(f):
    s = f.stat()
    return (hashlib.sha256(f.read_bytes()).hexdigest(), s.st_mtime_ns, s.st_ino, getattr(s, "st_birthtime_ns", 0))


class Lib:
    """Two JPEGs, one of them in a subfolder, and their archives in a mode's place."""

    def __init__(self, tmp, mode):
        self.tmp, self.mode, self.d = tmp, mode, tmp / HOSTILE
        self.jpegs = [write_jpeg(self.d / "a [1].jpg", 1), write_jpeg(self.d / ("x" if mode != 0 else ".") / "b.jpg", 2)]
        self.out = tmp / "archives 桜"
        self.place = [self.d, self.out, "--mode", 2, "--keep-folders"] if mode == 2 else [self.d, "--mode", mode]
        self.back_place = [self.out, self.d, "--mode", 2, "--keep-folders"] if mode == 2 else self.place
        self.pack()
        self.age()

    def go(self, place, *args, code=0):
        rc, out = run(self.tmp, "jxl_jpeg_transcoder", *place, "--force-transcode", "--workers", 2, *args, "--summary-json")
        assert rc == code, out[-3000:]
        return out, summary(out)

    def pack(self):
        return self.go(self.place, "--effort", 3, "--sync")

    def back(self, *args, code=0):
        return self.go(self.back_place, "--decode", *args, code=code)

    @property
    def jxls(self):
        return sorted((self.out if self.mode == 2 else self.d).rglob("*.jxl"))

    def age(self):
        for i, f in enumerate(self.jxls):
            os.utime(f, (time.time() - 3600 - i,) * 2)


def counts(s):
    return s["ok"], s["overwritten"], s["skipped"], s["errors"]


@pytest.mark.parametrize("how", list(HOW))
@pytest.mark.parametrize("mode", [0, 2, 8])
def test_the_originals_stay_and_the_two_jobs_rest(tmp_path, mode, how):
    lib = Lib(tmp_path, mode)
    before, archives = [told(f) for f in lib.jpegs], [told(f) for f in lib.jxls]
    there = sorted(map(str, tmp_path.rglob("*.j*")))
    _out, dry = lib.back(*HOW[how], "--dry-run")
    for _ in range(2):
        out, s = lib.back(*HOW[how])
        assert out.count(SAME) == 2 and counts(s) == counts(dry) == (0, 0, 2, 0), (dry, s)
        assert not s["failures"] and not s["not_perfect"]
        assert [told(f) for f in lib.jpegs] == before
        # the other job has nothing to do either
        _out, s = lib.pack()
        assert counts(s) == (0, 0, 2, 0) and [told(f) for f in lib.jxls] == archives
    assert sorted(map(str, tmp_path.rglob("*.j*"))) == there and not list(tmp_path.rglob("*.tmp"))


def test_by_the_automatic_kind_and_through_staging(tmp_path):
    lib = Lib(tmp_path, 8)
    before = [told(f) for f in lib.jpegs]
    staging = tmp_path / "staging"
    staging.mkdir()
    out, s = lib.back("--sync", "--staging", staging)
    assert out.count(SAME) == 2 and counts(s) == (0, 0, 2, 0) and not list(staging.rglob("*.jpg")), out[-3000:]
    dry = None
    for more in (["--dry-run"], []):
        rc, out = run(tmp_path, "jxl_jpeg_transcoder", lib.d, "--mode", 8, "--from-jxl", "--sync", "--summary-json", *more)
        s = summary(out)
        assert rc == 0 and out.count(SAME) == 2 and counts(s) == (dry or counts(s)) == (0, 0, 2, 0), out[-3000:]
        dry = counts(s)
    assert [told(f) for f in lib.jpegs] == before


@pytest.mark.parametrize("what", ["one byte more", "another photo", "empty"])
def test_a_jpeg_that_differs_is_as_before(tmp_path, what):
    """Refused, the other one skipped. (With --overwrite and the guard off it is replaced.)"""
    lib = Lib(tmp_path, 8)
    f = lib.jpegs[0]
    if what == "one byte more":
        f.write_bytes(f.read_bytes() + b"\0")
    elif what == "empty":
        f.write_bytes(b"")
    else:
        write_jpeg(f, 3)
    os.utime(f, (1.7e9, 1.7e9))
    mine = told(f)
    out, s = lib.back("--sync", code=1)
    assert counts(s) == (0, 0, 1, 1) and out.count(SAME) == 1 and told(f) == mine, out[-3000:]


@pytest.mark.parametrize("how", ["guard on", "guard off"])
def test_a_jpeg_of_the_same_size_that_differs_in_one_byte(tmp_path, how):
    """Refused with the guard on and off, as before: it may be the person's own edit."""
    lib = Lib(tmp_path, 8)
    f = lib.jpegs[0]
    raw = bytearray(f.read_bytes())
    raw[len(raw) // 2] ^= 1
    f.write_bytes(raw)
    os.utime(f, (1.7e9, 1.7e9))
    more = () if how == "guard on" else ("--no-overwrite-guard",)
    _out, dry = lib.back("--overwrite", *more, "--dry-run")
    out, s = lib.back("--overwrite", *more, code=1)
    assert counts(s) == counts(dry) == (0, 0, 1, 1), out[-3000:]
    assert f.read_bytes() == raw


def test_the_same_means_every_byte(tmp_path):
    import jxl_jpeg_transcoder as tra
    a, b = tmp_path / "a", tmp_path / "b"
    raw = os.urandom((2 << 20) + 5)
    a.write_bytes(raw)
    for other, same in ((raw, True), (raw[:-1] + bytes([raw[-1] ^ 1]), False), (raw[:-1], False), (b"", False)):
        b.write_bytes(other)
        assert tra._same_file_there(a, b) is tra._same_file_there(raw, b) is same
    assert not tra._same_file_there(raw, tmp_path / "none") and not tra._same_file_there(tmp_path / "none", a)
    a.write_bytes(b"")
    assert tra._same_file_there(a, a) is False


def test_none_there_is_made(tmp_path):
    lib = Lib(tmp_path, 8)
    raw = lib.jpegs[0].read_bytes()
    lib.jpegs[0].unlink()
    out, s = lib.back("--sync")
    assert counts(s) == (1, 0, 1, 0) and lib.jpegs[0].read_bytes() == raw and out.count(SAME) == 1


DELETE = ("--delete-source", "--delete-confirm-off")


@pytest.mark.parametrize("staged", [False, True])
@pytest.mark.parametrize("case,goes", [("proven", True), ("--no-verify", False), ("no line", False),
                                       ("another line", None)])
def test_what_a_delete_takes_is_what_it_took(tmp_path, case, goes, staged):
    """The JXL goes when its JPEG, compared now with what it gives back, is the one of
    its checksum line; else it stays. The JPEG stays in every case."""
    lib = Lib(tmp_path, 8)
    before, jxls = [told(f) for f in lib.jpegs], lib.jxls
    for db in lib.d.rglob("checksums.md5"):
        if case == "no line":
            db.unlink()
        elif case == "another line":
            db.write_text("".join("0" * 32 + x[32:] for x in db.read_text("utf-8").splitlines(True)), "utf-8")
    more = (("--no-verify",) if case == "--no-verify" else ()) + (("--staging", tmp_path / "st") if staged else ())
    if staged:
        (tmp_path / "st").mkdir()
    _out, dry = lib.back("--sync", *DELETE, *more, "--dry-run")
    out, s = lib.back("--sync", *DELETE, *more, code=1 if goes is None else 0)
    assert [f.exists() for f in jxls] == [not goes] * 2, out[-3000:]
    assert [told(f) for f in lib.jpegs] == before
    assert counts(s) == ((0, 0, 0, 2) if goes is None else (0, 0, 2, 0)), s
    if goes is None:
        assert dry["skipped"] == 0
    else:
        assert "Up to 2 source file(s) would be DELETED" in _out


def test_a_jpeg_changed_during_the_run_keeps_its_archive(tmp_path, monkeypatch):
    """Between the compare and the gate somebody saves the JPEG: the JXL stays."""
    import jxl_jpeg_transcoder as tra
    lib = Lib(tmp_path, 0)
    jpg, jxl = lib.jpegs[0], lib.d / "a [1].jxl"
    same = tra._same_file_there

    def then_saved(made, final):
        yes = same(made, final)
        write_jpeg(final, 3)
        return yes
    monkeypatch.setattr(tra, "_same_file_there", then_saved)
    monkeypatch.setattr(tra, "DELETE_SOURCE", True)
    monkeypatch.setattr(tra._common, "_let_source_go", lambda *a, **k: pytest.fail("a source went"), raising=False)
    tra.process_group_transcode([(jxl, jpg)], 1, True, True, 0, False, True, 7)
    assert jxl.exists()


# ---- the checksum lines answer first ------------------------------------------------

@pytest.fixture
def one(tmp_path, monkeypatch):
    """A JPEG and its archive, and what djxl is asked."""
    import jxl_jpeg_transcoder as tra
    x = Lib(tmp_path, 8)
    x.jpeg, x.jxl = x.jpegs[0], x.jpegs[0].with_suffix(".jxl")
    x.db, x.tra, x.asked = x.d / "checksums.md5", tra, []
    for name in ("_run_captured", "_run_to_memory"):
        real = getattr(tra, name)
        monkeypatch.setattr(tra, name, lambda cmd, *a, _real=real, **k: x.asked.append(cmd) or _real(cmd, *a, **k))

    def both(verify=True):
        """(how a run ends, was djxl asked), and the same of a dry run."""
        x.asked.clear()
        r = tra.decode_one_transcode(x.jxl, x.jpeg, x.jpeg, verify, True, True)
        run_ = r[1], bool(x.asked)
        x.asked.clear()
        dry = tra._dry_same_jpegs([(x.jxl, x.jpeg, True)], 1, verify)
        return run_, (dry == {x.jpeg}, bool(x.asked))
    x.both = both
    return x


def test_two_lines_need_no_djxl(one):
    mine = told(one.jpeg)
    assert one.both() == (("same", False), (True, False)) and told(one.jpeg) == mine
    assert one.both(verify=False) == (("same", True), (True, True))         # --no-verify: no line is read


def test_the_last_line_about_a_name_counts(one):
    good = one.db.read_text("utf-8")
    zero = "0" * 32
    one.db.write_text(f"{zero}  {one.jxl.name}\n{zero} *{one.jxl.name}.jxl-md5\n# x\n\n" + good, "utf-8")
    assert one.both() == (("same", False), (True, False))
    one.db.write_text(good + f"{zero}  {one.jxl.name}\n", "utf-8")
    assert one.both() == (("md5_fail", True), (False, True))


@pytest.mark.parametrize("what", ["no file", "no line of the JXL's own", "the JXL's own line is another's",
                                  "a file of md5sum", "not to be read"])
def test_what_is_unsure_is_decoded(one, what):
    lines = one.db.read_text("utf-8").splitlines()
    own = f"{one.jxl.name}.jxl-md5"
    if what == "no file":
        one.db.unlink()
    elif what == "not to be read":
        one.db.write_bytes(b"\xff\xfe\xfa" + one.db.read_bytes())
    elif what == "a file of md5sum":
        h = hashlib.md5(one.jxl.read_bytes()).hexdigest()
        one.db.write_text(f"{h}  {one.jxl.name}\n{h}  {own}\n", "utf-8")
    else:
        keep = [x for x in lines if not x.endswith(own)]
        one.db.write_text("\n".join(keep + (["1" * 32 + f"  {own}"] if "another" in what else [])) + "\n", "utf-8")
    assert one.both() == (("same", True), (True, True))


def test_a_damaged_archive_is_not_up_to_date(one):
    """Its line is its name's; its own bytes are not the ones that were filed."""
    raw = bytearray(one.jxl.read_bytes())
    raw[len(raw) // 2] ^= 0x55
    one.jxl.write_bytes(raw)
    (status, asked), dry = one.both()
    assert asked and dry[1] and status != "same" and not dry[0]


def test_a_jpeg_that_changed_is_asked_of_djxl(one):
    one.jpeg.write_bytes(one.jpeg.read_bytes() + b"\0")
    assert one.both()[1] == (False, True)


def test_a_run_that_deletes_rebuilds_the_jpeg(one, monkeypatch):
    monkeypatch.setattr(one.tra, "DELETE_SOURCE", True)
    r = one.tra.decode_one_transcode(one.jxl, one.jpeg, one.jpeg, True, True, True)
    assert r[1] == "same" and r[3] is True and one.asked


def test_the_lines_of_a_folder_are_read_once(one, monkeypatch):
    """And again when the file changed."""
    n, real = [], open
    monkeypatch.setattr("builtins.open", lambda f, *a, **k: n.append(f) or real(f, *a, **k)
                        if str(f).endswith(".md5") else real(f, *a, **k))
    one.tra._line_cache.clear()
    first = [one.tra._last_lines(one.d) for _ in range(5)][-1]
    assert len(n) == 1 and first[one.jxl.name]
    with real(one.db, "a", encoding="utf-8") as f:
        f.write("2" * 32 + f"  {one.jxl.name}\n")
    assert one.tra._last_lines(one.d)[one.jxl.name] == "2" * 32

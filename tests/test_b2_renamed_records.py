"""The records of a renamed or moved folder (3.0.0-beta2): --restamp-moved with
--answer and --only, the wizard's way to it for a program, and menu 5 with a folder of
results that keeps the subfolders.

Real codecs on small made TIFFs. What a run may change is judged by content: of every
JXL that was there the picture and the EXIF are byte for byte the same, its date is, and
only those the answer calls "mended" are other bytes.
"""
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

tifffile = pytest.importorskip("tifffile")

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO), str(REPO / "tests")]

import jxl_photo as wp  # noqa: E402
import jxl_photo_common as common  # noqa: E402
import jxl_tiff_encoder as enc  # noqa: E402
from test_v300_k3_set_aside import _preset, _run, _tif  # noqa: E402

ENC, WIZ = "jxl_tiff_encoder.py", "jxl_photo.py"
pytestmark = pytest.mark.skipif(any(shutil.which(t) is None for t in ("cjxl", "djxl", "exiftool")), reason="needs cjxl, djxl and exiftool")
KEPT = ["--mode", "2", "--keep-folders", "--effort", "1", "--distance", "0.05", "--explorer-thumbnail", "off", "--no-preflight"]
OLD, NEW = "2025 Alps", "2025 Alps, 日本 [x] 5%"


def told(file):
    """(the head, {name of the JXL: (state, reason)}, the end or None)"""
    head, *rest = [json.loads(x) for x in Path(file).read_text("utf-8").splitlines()]
    end = rest.pop() if rest and "over" in rest[-1] else None
    return head, {os.path.basename(d["jxl"]): (d["state"], d["reason"]) for d in rest}, end


def states(file):
    return {k: v[0] for k, v in told(file)[1].items()}


def boxes(f):
    """Its picture and its EXIF as stored; its XMP is what may change."""
    return [(t, hashlib.sha256(bytes(p)).hexdigest()) for t, p in _boxes(f) if t in (b"jxlc", b"jxlp", b"Exif", b"JXL ")]


def _boxes(f):
    data, at, out = Path(f).read_bytes(), 0, []
    while at + 8 <= len(data):
        size, kind, head = int.from_bytes(data[at:at + 4], "big"), data[at + 4:at + 8], 8
        if size == 1:
            size, head = int.from_bytes(data[at + 8:at + 16], "big"), 16
        size = size or len(data) - at
        out.append((kind, data[at + head:at + size]))
        at += size
    return out


def snap(root):
    return {str(f.relative_to(root)): (hashlib.sha256(f.read_bytes()).hexdigest(), f.stat().st_mtime_ns, boxes(f)) for f in sorted(Path(root).rglob("*.jxl"))}


def same_but(before, after, mended):
    """Nothing came, nothing went, and only these are other bytes: with the same picture, EXIF and date."""
    assert before.keys() == after.keys()
    for k, (sha, date, parts) in before.items():
        assert (after[k][1], after[k][2]) == (date, parts), k
        assert (after[k][0] != sha) == (os.path.basename(k) in mended), k


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    """An event converted under its old name, then renamed."""
    home = tmp_path_factory.mktemp("made")
    src = home / "lib" / OLD
    for n, name in enumerate(("a", "b", "day 1/c", "saved_again", "gone")):
        _tif(src / f"{name}.tif", 10 + n)
    _tif(src / "scan.tif", 40, pages=2)
    _run(home, ENC, home / "lib", home / "jxl", *KEPT)
    return home


@pytest.fixture
def lib(made, tmp_path):
    for d in ("lib", "jxl"):
        shutil.copytree(made / d, tmp_path / d)
    return tmp_path


def rename(home, inside=False):
    """The event gets its new name, and its folder of JXLs too (by hand, as here nobody does it yet)."""
    os.rename(home / "lib" / OLD, home / "lib" / NEW)
    os.rename(home / "jxl" / OLD, home / "jxl" / NEW)
    return home / "lib" / NEW, home / "jxl" / NEW


# --- the encoder's answer ---------------------------------------------------------

def test_what_became_of_each(lib):
    # The masters were made under the library of the fixture: every one of them names another folder.
    src, jxl = rename(lib)
    _tif(src / "saved_again.tif", 99)
    os.unlink(src / "gone.tif")
    _tif(src / "new.tif", 98)
    (jxl / "b.jxl").write_bytes((jxl / "b.jxl").read_bytes()[:200])
    before, out = snap(lib / "jxl"), lib / "a.jsonl"
    r = _run(lib, ENC, lib / "lib", lib / "jxl", *KEPT, "--restamp-moved", "--answer", out, code=None)
    head, said, end = told(out)
    assert (head["kind"], head["format"], head["dry"], head["jxls"]) == (enc.RESTAMP_KIND, 1, False, 6)
    assert {k: v[0] for k, v in said.items()} == {"a.jxl": "mended", "b.jxl": said["b.jxl"][0], "c.jxl": "mended", "saved_again.jxl": "other_bytes",
                                                  "scan_page1.jxl": "mended", "scan_page2.jxl": "mended", "new.jxl": "no_jxl"} or \
        {k.replace("scan.jxl", "scan_page1.jxl") for k in said} >= {"a.jxl", "c.jxl"}
    assert said["b.jxl"][0] in ("unread", "failed", "no_record")
    assert end == {"over": True, "exit": r.returncode}
    same_but(before, snap(lib / "jxl"), {k for k, v in said.items() if v[0] == "mended"})
    # A second time everything is as it should be, and nothing is written.
    before = snap(lib / "jxl")
    _run(lib, ENC, lib / "lib", lib / "jxl", *KEPT, "--restamp-moved", "--answer", out, code=None)
    assert "mended" not in states(out).values() and states(out)["a.jxl"] == "already"
    same_but(before, snap(lib / "jxl"), ())


def test_a_dry_run_says_it_and_writes_nothing(lib):
    rename(lib)
    before, out = snap(lib / "jxl"), lib / "a.jsonl"
    _run(lib, ENC, lib / "lib", lib / "jxl", *KEPT, "--restamp-moved", "--dry-run", "--answer", out)
    head, said, _ = told(out)
    assert head["dry"] is True and {v[0] for v in said.values()} == {"mended"} and len(said) == head["jxls"] == 7
    same_but(before, snap(lib / "jxl"), ())


def test_only_the_photos_of_the_list(lib):
    src, _ = rename(lib)
    want, out = lib / "want.json", lib / "a.jsonl"
    want.write_text(json.dumps([str(src / "a.tif").upper(), str(src / "scan.tif"), str(src / "not there.tif")]), "utf-8")
    before = snap(lib / "jxl")
    _run(lib, ENC, lib / "lib", lib / "jxl", *KEPT, "--restamp-moved", "--answer", out, "--only", want)
    said = states(out)
    assert len(said) == 3 and set(said.values()) == {"mended"} and "a.jxl" in said
    same_but(before, snap(lib / "jxl"), said)


def test_a_tiff_that_came_back_from_its_jxl(lib):
    """Its bytes are others, and it is not what the master was made from: said apart from "saved again"."""
    src, jxl = rename(lib)
    os.unlink(src / "a.tif")
    _run(lib, "jxl_tiff_decoder.py", jxl / "a.jxl", src, "--mode", "0")
    before, out = snap(lib / "jxl"), lib / "a.jsonl"
    _run(lib, ENC, lib / "lib", lib / "jxl", *KEPT, "--restamp-moved", "--answer", out, code=None)
    assert states(out)["a.jxl"] == "from_jxl"
    same_but(before, snap(lib / "jxl"), {k for k, v in states(out).items() if v == "mended"})


def test_a_master_that_cannot_be_written(lib):
    """Read-only, or open elsewhere: named, left as it is, and the others go on."""
    _, jxl = rename(lib)
    os.chmod(jxl / "a.jxl", stat.S_IREAD)
    before, out = snap(lib / "jxl"), lib / "a.jsonl"
    try:
        with open(jxl / "b.jxl", "rb"):              # (a mere reader: Windows refuses the replacement)
            _run(lib, ENC, lib / "lib", lib / "jxl", *KEPT, "--restamp-moved", "--answer", out, code=1)
    finally:
        os.chmod(jxl / "a.jxl", stat.S_IWRITE)
    said = told(out)[1]
    assert said["a.jxl"][0] == said["b.jxl"][0] == "failed" and said["a.jxl"][1]
    assert sum(v[0] == "mended" for v in said.values()) == 5 and not list(Path(lib).rglob("*.tmp"))
    same_but(before, snap(lib / "jxl"), {k for k, v in said.items() if v[0] == "mended"})


@pytest.mark.parametrize("words,why", [(["--answer", "a.jsonl"], "--answer only goes with --restamp-moved"), (["--only", "w.json"], "--only only goes with --restamp-moved"),
                                       (["--restamp-moved", "--answer", "a.txt"], "must end in .jsonl"), (["--restamp-moved", "--answer", "mine.jsonl"], "no earlier answer"),
                                       (["--restamp-moved", "--answer", "no such/a.jsonl"], "no such folder"), (["--restamp-moved", "--only", "nowhere.json"], "--only: "),
                                       (["--restamp-moved", "--only", "empty.json"], "no list of photos"), (["--restamp-moved", "--only", "short.json"], "no list of photos"),
                                       (["--restamp-moved", "--answer", "a.jsonl", "--delete-source"], "never runs with a delete"), (["--restamp-moved", "--answer", "a.jsonl", "--overwrite"], "cannot be")])
def test_what_does_not_go_together(lib, words, why):
    rename(lib)
    (lib / "mine.jsonl").write_text("mine", "utf-8")
    (lib / "empty.json").write_text("[]", "utf-8")
    (lib / "short.json").write_text('["a.tif"]', "utf-8")
    before = snap(lib / "jxl")
    r = _run(lib, ENC, lib / "lib", lib / "jxl", *KEPT, *[str(lib / w) if "." in w else w for w in words], code=2)
    assert why in " ".join(r.stderr.split()), r.stderr
    assert (lib / "mine.jsonl").read_text("utf-8") == "mine"
    same_but(before, snap(lib / "jxl"), ())


def test_the_answer_of_a_killed_run_is_no_obstacle(tmp_path):
    """Killed before its first line it leaves an empty file; the next run was refused then."""
    f = tmp_path / "a.jsonl"
    for text, why in (("", None), ('{"kind": "%s"}\n' % enc.RESTAMP_KIND, None), ('{"kind": "x"}\n', "no earlier"), ("\nmine", "no earlier"), ("[1]\n", "no earlier")):
        f.write_text(text, "utf-8")
        said = common._answer_file_problem(str(f), enc.RESTAMP_KIND)
        assert (said is None and not f.exists()) if why is None else why in said and f.read_text("utf-8") == text


def test_an_answer_that_cannot_be_written_ends_it(tmp_path):
    f = common._AnswerFile(tmp_path / "a.jsonl", tmp_path)
    f.f.close()
    with pytest.raises(common._AnswerLost):
        f.line(x=1)


def test_a_press_of_ctrl_c_waits_for_the_master_in_hand(lib, monkeypatch):
    """Its line is written too, and the next one does not begin."""
    import signal
    src, jxl = rename(lib)
    real, asked = enc._rewrite_master_relation, []

    def pressed(*a):
        asked.append(a[0])
        signal.raise_signal(signal.SIGINT)
        return real(*a)
    monkeypatch.setattr(enc, "_rewrite_master_relation", pressed)
    items = [(src / f"{n}.tif", jxl / f"{n}.jxl", 0, False) for n in ("a", "b")]
    with common._AnswerFile(lib / "a.jsonl", lib) as answer, pytest.raises(KeyboardInterrupt):
        enc._restamp_moved(items, False, answer)
    head, said, end = told(lib / "a.jsonl")
    assert len(asked) == 1 and said == {"a.jxl": ("mended", "")} and end is None and head["jxls"] == 2


def marks(f):
    return re.findall(rb"jxlphoto-(src|srcsum|was|codesum):([0-9a-f]+)", b"".join(p for t, p in _boxes(f) if t == b"xml "))


def exiftool(f, *words):
    """Under a plain name meanwhile: its command line has no Japanese."""
    plain = f.parent.parent / "plain.jxl"
    shutil.move(f, plain)
    try:
        subprocess.run(["exiftool", "-q", "-overwrite_original", "-P", *words, str(plain)], check=True)
    finally:
        shutil.move(plain, f)


def without(f, *kinds):
    """The same JXL, as an older version wrote it: without these notes."""
    exiftool(f, *(f"-XMP-dc:Relation-=jxlphoto-{k.decode()}:{v.decode()}" for k, v in marks(f) if k.decode() in kinds))
    assert not [k for k, _ in marks(f) if k.decode() in kinds]


def test_another_photos_jxl_that_takes_the_name_meanwhile(lib, monkeypatch):
    """The notes are read at the start. One of before 2.31.1 has no record of its picture that would tell."""
    src, jxl = rename(lib)
    other = lib / "other.jxl"
    shutil.copy2(jxl / "gone.jxl", other)
    without(other, "codesum")
    without(jxl / "b.jxl", "codesum")
    real = enc._rewrite_master_relation

    def swap(j, *a):
        if j.name == "a.jxl":
            shutil.copy2(other, jxl / "b.jxl")
        return real(j, *a)
    monkeypatch.setattr(enc, "_rewrite_master_relation", swap)
    items = [(src / f"{n}.tif", jxl / f"{n}.jxl", 0, False) for n in ("a", "b")]
    with common._AnswerFile(lib / "a.jsonl", lib) as answer:
        assert enc._restamp_moved(items, False, answer)[0] == 1
    said = told(lib / "a.jsonl")[1]
    assert said["a.jxl"] == ("mended", "") and said["b.jxl"][0] == "failed" and "another photo's" in said["b.jxl"][1]
    assert (jxl / "b.jxl").read_bytes() == other.read_bytes() and not list(lib.rglob("*.tmp"))


def test_one_that_names_two_files_is_left_alone(lib):
    src, jxl = rename(lib)
    exiftool(jxl / "a.jxl", f"-XMP-dc:Relation+=jxlphoto-src:{'1' * 16}")
    before = (jxl / "a.jxl").read_bytes()
    with common._AnswerFile(lib / "a.jsonl", lib) as answer:
        enc._restamp_moved([(src / "a.tif", jxl / "a.jxl", 0, False)], False, answer)
    assert told(lib / "a.jsonl")[1]["a.jxl"] == ("failed", "its record names more than one file — left untouched") and (jxl / "a.jxl").read_bytes() == before


def test_a_newer_master_that_lands_during_the_flush_stays(lib, monkeypatch):
    src, jxl = rename(lib)
    real, newer = enc._flush_to_disk, (jxl / "c.jxl" if (jxl / "c.jxl").exists() else jxl / "gone.jxl").read_bytes()

    def slow(p):
        (jxl / "a.jxl").write_bytes(newer)
        return real(p)
    monkeypatch.setattr(enc, "_flush_to_disk", slow)
    with common._AnswerFile(lib / "a.jsonl", lib) as answer:
        assert enc._restamp_moved([(src / "a.tif", jxl / "a.jxl", 0, False)], False, answer)[0] == 1
    assert (jxl / "a.jxl").read_bytes() == newer and told(lib / "a.jsonl")[1]["a.jxl"][0] == "failed" and not list(lib.rglob("*.tmp"))


def test_the_bytes_it_had_are_noted_and_go_nowhere_else(lib):
    """What was made from it until then names it by these. A copy, an export and a decode do not take the note along."""
    src, jxl = rename(lib)
    had = hashlib.sha256((jxl / "a.jxl").read_bytes()).hexdigest()
    old_id = hashlib.sha256(bytes.fromhex(had)).hexdigest()[:16]
    run = lambda: _run(lib, ENC, lib / "lib", lib / "jxl", *KEPT, "--restamp-moved")
    run()
    kinds = [k.decode() for k, _ in marks(jxl / "a.jxl")]
    assert sorted(kinds) == ["codesum", "src", "srcsum", "was"] and (b"was", had.encode()) in marks(jxl / "a.jxl")
    two = hashlib.sha256((jxl / "a.jxl").read_bytes()).hexdigest()
    assert enc._file_content_id(jxl / "a.jxl") != old_id and {old_id, enc._file_content_id(jxl / "a.jxl")} == common._ids_then_and_now(enc._G, [jxl / "a.jxl"])
    run()                                            # nothing to mend: nothing is noted
    assert hashlib.sha256((jxl / "a.jxl").read_bytes()).hexdigest() == two
    os.rename(src, src.with_name("third"))
    os.rename(jxl, jxl.with_name("third"))
    run()
    third = jxl.with_name("third") / "a.jxl"
    assert {v.decode() for k, v in marks(third) if k == b"was"} == {had, two} and len(common._ids_then_and_now(enc._G, [third])) == 3
    _run(lib, "jxl_tiff_decoder.py", third, lib / "back", "--mode", "2")
    _run(lib, "jxl_recompressor.py", third, lib / "small", "--mode", "2", "--distance", "1", "--effort", "1", "--resize-long", "40", "--no-preflight")
    _run(lib, "jxl_jpeg_transcoder.py", third, lib / "jpg", "--mode", "2", "--decode", "--force-convert", "--format", "jpeg")
    out = [f for d in ("back", "small", "jpg") for f in (lib / d).rglob("a.*")]
    assert len(out) == 3 and not [f for f in out if b"jxlphoto-was" in f.read_bytes()]


@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_the_day_it_was_made_and_its_marks_stay(lib, monkeypatch):
    """A master that gets a new note is the same file to whoever sorts by the day it was made. Its temp never has
    that old day: another run's sweep would take it for a leftover."""
    src, jxl = rename(lib)
    f, day = jxl / "a.jxl", 1_500_000_000
    ticks = (day + 11644473600) * 10**7
    common._set_windows_facts(f, ((ticks & 0xFFFFFFFF, ticks >> 32), 0x2))
    was, seen, swap = common._windows_facts(f), [], os.replace
    assert os.stat(f).st_birthtime == day and was[1] & 0x2

    def replace(a, b):
        if str(b) == str(f):
            seen.append(os.stat(a).st_birthtime)
        return swap(a, b)
    monkeypatch.setattr(os, "replace", replace)
    assert enc._restamp_moved([(src / "a.tif", f, 0, False)], False)[1]
    assert common._windows_facts(f) == was and len(seen) == 1 and seen[0] > day + 10**8


@pytest.mark.parametrize("how", [["--none"], ["--depth", "8"]], ids=" ".join)
def test_a_reduced_copy_never_takes_the_masters_place(lib, how):
    """Made while the event had its old name, put where the original lay, saved again by another program."""
    _run(lib, "jxl_tiff_decoder.py", lib / "jxl" / OLD / "a.jxl", lib / "lab", "--mode", "2", *how)
    src, jxl = rename(lib)
    _run(lib, ENC, lib / "lib", lib / "jxl", *KEPT, "--restamp-moved")
    small = lib / "lab" / "a.tif"
    if how != ["--none"]:                            # 16 bits again, and 256 levels for ever
        with tifffile.TiffFile(small) as t:
            x, xmp = t.pages[0].asarray(), t.pages[0].tags[700].value
        tifffile.imwrite(small, x.astype("uint16") * 257, photometric="rgb", metadata=None, extratags=[(700, 1, len(xmp), xmp, True)])
    shutil.copy2(small, src / "a.tif")
    os.utime(src / "a.tif")
    before = snap(lib / "jxl")
    r = _run(lib, ENC, lib / "lib", lib / "jxl", *KEPT, "--sync", code=1)
    assert snap(lib / "jxl") == before and "reduced decode" in r.stdout, r.stdout[-3000:]


@pytest.mark.parametrize("distance", ["0", "0.05"])
def test_the_whole_tiff_of_a_master_without_a_history_came_back(tmp_path, distance):
    """A master of before 2.15 says nothing but its bytes, and those it had are in the note."""
    src, jxl = tmp_path / "lib" / OLD, tmp_path / "jxl" / OLD
    _tif(src / "a.tif", 10)
    made = [*KEPT[:-4], distance, "--scan-distance", distance, *KEPT[-3:]]
    _run(tmp_path, ENC, tmp_path / "lib", tmp_path / "jxl", *made)
    date = (jxl / "a.jxl").stat().st_mtime_ns
    subprocess.run(["exiftool", "-q", "-overwrite_original", "-XMP-xmpMM:History=", str(jxl / "a.jxl")], check=True)
    os.utime(jxl / "a.jxl", ns=(date, date))
    _run(tmp_path, "jxl_tiff_decoder.py", jxl, tmp_path / "back", "--mode", "2")
    src, _ = rename(tmp_path)
    assert "1 rewritten" in _run(tmp_path, ENC, tmp_path / "lib", tmp_path / "jxl", *made, "--restamp-moved").stdout
    os.replace(tmp_path / "back" / "a.tif", src / "a.tif")
    os.utime(src / "a.tif")
    before = snap(tmp_path / "jxl")
    r = _run(tmp_path, ENC, tmp_path / "lib", tmp_path / "jxl", *KEPT, "--sync")
    assert snap(tmp_path / "jxl") == before and "decoded from this JXL and not changed" in r.stdout, r.stdout[-3000:]


def test_a_note_that_speaks_wrongly_opens_nothing(tmp_path):
    """2.31 and beta 1 take the note along into a TIFF, and into the JXL that is made of it: that one then
    names the bytes of a master it never was. An older decode of the master is no reason to write over it."""
    run = lambda script, *a, **k: _run(tmp_path, script, *a, "--mode", "2", **k)
    _tif(tmp_path / "in" / "a.tif", 10)
    _tif(tmp_path / "work" / "a.tif", 55)
    run(ENC, tmp_path / "in", tmp_path / "jxl", *KEPT[3:])
    run(ENC, tmp_path / "work", tmp_path / "jxl2", *KEPT[3:])
    master, work = tmp_path / "jxl" / "a.jxl", tmp_path / "jxl2" / "a.jxl"
    note = "jxlphoto-was:" + hashlib.sha256(master.read_bytes()).hexdigest()
    subprocess.run(["exiftool", "-q", "-overwrite_original", f"-XMP-dc:Relation+={note}", f"-XMP-dc:Relation+={common.ONLY_MARK}", str(work)], check=True)
    run("jxl_tiff_decoder.py", tmp_path / "jxl", tmp_path / "back")
    back = tmp_path / "work" / "a.tif"
    os.replace(tmp_path / "back" / "a.tif", back)
    os.utime(back)
    assert common._decoded_from(enc._G, back, [master]) and not common._decoded_from(enc._G, back, [work])
    before = snap(tmp_path / "jxl2")
    for more in (["--sync"], ["--overwrite", "--no-overwrite-guard"]):
        r = run(ENC, tmp_path / "work", tmp_path / "jxl2", *KEPT[3:], *more, code=None)
        assert snap(tmp_path / "jxl2") == before, r.stdout[-3000:]
    assert r.returncode == 1 and "NOT ARCHIVED" in r.stdout


@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_what_waits_in_the_cloud_is_not_read(lib):
    """A TIFF, and a JXL, of which only the name is here: named, and never opened."""
    from test_repair_answer import held
    src, jxl = rename(lib)
    waits = [src / "a.tif", src / "scan.tif", jxl / "b.jxl"]
    for f in waits:
        subprocess.run(["attrib", "+O", str(f)], check=True)
    before, out, free = snap(lib / "jxl"), lib / "a.jsonl", [held(f) for f in waits]
    try:
        r = _run(lib, ENC, lib / "lib", lib / "jxl", *KEPT, "--restamp-moved", "--answer", out)
    finally:
        for f in free:
            f()
    said = states(out)
    assert {k for k, v in said.items() if v == "cloud"} >= {"a.jxl", "b.jxl"} and sum(v == "cloud" for v in said.values()) == 3, said
    assert sum(v == "mended" for v in said.values()) == 3 and "2 TIFF(s) wait in the cloud" in r.stdout
    same_but(before, snap(lib / "jxl"), {k for k, v in said.items() if v == "mended"})


# --- through a preset -------------------------------------------------------------

def preset(home, src, out, **more):
    (home / ".jxl_tools_config.json").write_text(json.dumps({"presets": {"M": {
        **_preset(home), "last_input_dir": str(src), "last_output_mode": "2", "last_mode_config": {"output_dir": str(out), "keep_folders": True}, **more}}}), "utf-8")


def test_a_preset_mends_what_its_run_skips(lib):
    rename(lib)
    preset(lib, lib / "lib", lib / "jxl")
    before, out = snap(lib / "jxl"), lib / "a.jsonl"
    said = _run(lib, WIZ, "--run-preset", "M", "--restamp-moved", out).stdout
    assert "Dry run" not in said and "nothing was written" not in said and "nothing was converted" in said
    head, said, end = told(lib / "a.1.jsonl")
    assert not out.exists() and head["jxls"] == 7 and {v[0] for v in said.values()} == {"mended"} and end["exit"] == 0
    after = snap(lib / "jxl")
    same_but(before, after, said)
    # And the run it was made for finds nothing to do, and names no other folder any more.
    r = _run(lib, WIZ, "--run-preset", "M")
    assert snap(lib / "jxl") == after and common.SUMMARY_ELSEWHERE not in r.stdout


@pytest.mark.parametrize("more", [{"last_advanced_options": {"delete_source": True}}, {"last_expert_flags": "--delete-source"}, {"last_expert_flags": "--overwrite"}])
def test_a_preset_that_deletes_or_overwrites_mends_nothing(lib, more):
    rename(lib)
    preset(lib, lib / "lib", lib / "jxl", **more)
    before = snap(lib)
    r = _run(lib, WIZ, "--run-preset", "M", "--restamp-moved", lib / "a.jsonl", code=None)
    assert r.returncode and not (lib / "a.1.jsonl").exists()
    same_but(before, snap(lib), ())


@pytest.mark.parametrize("words", [["--restamp-moved", "a.jsonl"], ["--run-preset", "M", "--only", "a.json"], ["--run-preset", "M", "--restamp-moved", "a.txt"],
                                   *(["--run-preset", "M", "--restamp-moved", "a.jsonl", *x] for x in (["--overwrite"], ["--dry-run"], ["--set-aside-look", "a.json"]))])
def test_the_wizard_refuses_the_rest(lib, words):
    rename(lib)
    preset(lib, lib / "lib", lib / "jxl")
    before = snap(lib)
    _run(lib, WIZ, *[str(lib / w) if w.startswith("a.") else w for w in words], code=2)
    same_but(before, snap(lib), ())


# --- menu 5 ------------------------------------------------------------------------

@pytest.mark.parametrize("kept", [True, False])
def test_menu_5_asks_whether_the_subfolders_are_kept(lib, monkeypatch, capsys, kept):
    """Two photos of one name in two folders: without the word the encoder refuses all of it (exit 2)."""
    src, _ = rename(lib)
    _tif(src / "day 1" / "a.tif", 77)
    _run(lib, ENC, lib / "lib", lib / "jxl", *KEPT, "--sync")
    monkeypatch.setattr(wp.ConfigManager, "_get_config_path", lambda self: lib / "config.json")
    ui = wp.ScriptedUI({"restamp.folder": str(lib / "lib"), "restamp.mode": "2", "restamp.output": str(lib / "jxl"), "restamp.keep_folders": kept,
                        "restamp.dry_run": False})
    config = wp.ConfigManager()
    menu = wp.InteractiveMenu(config, wp.DependencyChecker(config))
    menu._ui = ui
    before = snap(lib / "jxl")
    menu.restamp_flow({"exiftool": True})
    out = " ".join(capsys.readouterr().out.split())
    assert "restamp.keep_folders" in ui.asked
    if kept:
        assert "Restamp: 7 rewritten" in out, out
    else:
        same_but(before, snap(lib / "jxl"), ())


def test_a_part_is_named_by_its_row():
    assert wp._restamp_part("X:\\a.b\\c.jsonl", 12) == "X:\\a.b\\c.12.jsonl"


def test_the_answer_is_for_a_program_only():
    r = subprocess.run([sys.executable, str(REPO / ENC), "--help"], capture_output=True, text=True, encoding="utf-8", env=dict(os.environ, PYTHONUTF8="1"))
    assert "--restamp-moved" in r.stdout and "--answer" not in r.stdout and "--only" not in r.stdout

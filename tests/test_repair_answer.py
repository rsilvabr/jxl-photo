#!/usr/bin/env python3
"""--repair-jbrd --dry-run --answer OUT: what the audit says of each file, for the
window (gui/care.py). The table of states stands above ANSWER_KIND in the transcoder.

Two things must hold whatever happens to a file: "does not come back" is said only of
what was asked twice, and never of a file that could not be read; and without --answer
the audit's numbers and exit code are what they were.
"""
import hashlib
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
np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")

import jxl_jpeg_transcoder as tr

pytestmark = pytest.mark.skipif(not all(shutil.which(t) for t in ("cjxl", "djxl", "exiftool")), reason="needs the tools")
SCRIPT = str(ROOT / "jxl_jpeg_transcoder.py")


def run(*a, **k):
    return subprocess.run([sys.executable, SCRIPT, *map(str, a)], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=300, check=False, **k)


def flip(f, at):
    d = bytearray(f.read_bytes())
    d[int(len(d) * at)] ^= 4
    f.write_bytes(d)


def jpeg(f, seed):
    y, x = np.mgrid[0:200, 0:300]
    noise = np.random.default_rng(seed).integers(0, 40, (200, 300, 3))
    Image.fromarray((np.stack([x * .7, y, (x + y) * .4], -1) + noise).clip(0, 255).astype(np.uint8)).save(f, quality=90)


@pytest.fixture(scope="module")
def packed(tmp_path_factory):
    """Eight packed JPEGs, the first one with XMP of its own."""
    top = tmp_path_factory.mktemp("packed")
    (top / "jpg").mkdir()
    for n in range(8):
        jpeg(top / "jpg" / f"p{n}.jpg", n)
    subprocess.run(["exiftool", "-q", "-overwrite_original", "-XMP-dc:Title=Alps", "-XMP-xmp:Rating=3", str(top / "jpg" / "p0.jpg")], check=True)
    r = run(top / "jpg", top / "jxl", "--mode", "2", "--force-transcode", "--effort", "1", "--workers", "4")
    assert r.returncode == 0, r.stdout + r.stderr
    return top


@pytest.fixture
def box(packed, tmp_path):
    shutil.copytree(packed / "jxl", tmp_path / "写真 [x] 100%")
    return tmp_path / "写真 [x] 100%"


def ask(folder, *more):
    """({name: its line}, the first line, the run)"""
    out = folder.parent / "answer.jsonl"
    r = run(folder, "--repair-jbrd", "--dry-run", "--summary-json", "--workers", "4", "--answer", out, *more)
    first, *lines, last = [json.loads(x) for x in out.read_text("utf-8").splitlines()]
    assert first["kind"] == tr.ANSWER_KIND and first["files"] == len(lines) and last == {"over": True, "exit": r.returncode}
    return {os.path.relpath(x["path"], folder): x for x in lines}, first, r


def no_line(folder, name):
    f = folder / "checksums.md5"
    f.write_text("".join(x for x in f.read_text("utf-8").splitlines(True) if name not in x), "utf-8")


def numbers(r):
    s = json.loads(next(x for x in r.stdout.splitlines() if x.startswith("##JXLSUM## "))[11:])
    return r.returncode, {k: v for k, v in s.items() if k not in ("log", "seconds", "elapsed")}


def test_each_way_a_file_can_be_damaged(box, packed):
    marks = ["-XMP-dc:Relation+=jxlphoto-src:0123456789abcdef", "-XMP-dc:Relation+=jxlphoto-srcsum:0123456789abcdef"]
    subprocess.run(["exiftool", "-q", "-overwrite_original", *marks, "p0.jxl"], check=True, cwd=box)
    flip(box / "p1.jxl", .5)                                              # one bit in the picture
    (box / "p2.jxl").write_bytes((box / "p2.jxl").read_bytes()[:-500])    # cut
    shutil.copy2(box / "p4.jxl", box / "p3.jxl")                          # another photo's file under this name
    no_line(box, "p5.jxl")
    (box / "p6.jxl").write_bytes(b"")                                     # nothing left, and its line says that a JPEG was in it
    (box / "sub").mkdir()
    (box / "sub" / "zeros.jxl").write_bytes(b"\0" * 5000)                 # nobody knows what this was
    subprocess.run(["cjxl", str(packed / "jpg" / "p7.jpg"), str(box / "sub" / "master.jxl"), "--lossless_jpeg=0", "-d", "1", "-e", "1"], check=True, capture_output=True)
    whole = (box / "sub" / "master.jxl").read_bytes()
    (box / "sub" / "master, cut.jxl").write_bytes(whole[:len(whole) // 2])
    before = {f: (f.read_bytes(), f.stat().st_mtime_ns) for f in box.rglob("*") if f.is_file()}
    a, _, r = ask(box)
    plain = run(box, "--repair-jbrd", "--dry-run", "--summary-json", "--workers", "4")
    assert numbers(r) == numbers(plain) and r.returncode == 1
    assert {f: (f.read_bytes(), f.stat().st_mtime_ns) for f in box.rglob("*") if f.is_file()} == before
    says = {k: (x["state"], x["reason"]) for k, x in a.items()}
    assert says.pop("p1.jxl") in (("broken", "no_marks"), ("another", "line"))        # a bit may still leave some JPEG
    assert says.pop("p0.jxl") in (("mendable", "marks"), ("same", ""), ("broken", "still_fails"))
    assert says == {"p2.jxl": ("broken", "no_marks"), "p3.jxl": ("another", "line"), "p4.jxl": ("same", ""), "p5.jxl": ("back", "no_line"),
                    "p6.jxl": ("broken", "no_jxl"), "p7.jxl": ("same", ""), "sub\\zeros.jxl": ("damaged", "no_jxl"), "sub\\master.jxl": ("none", ""), "sub\\master, cut.jxl": ("none", "")}
    for n in ("p4", "p5", "p7"):
        assert a[n + ".jxl"]["jpeg"] == hashlib.md5((packed / "jpg" / f"{n}.jpg").read_bytes()).hexdigest()
        st = (box / f"{n}.jxl").stat()
        assert (a[n + ".jxl"]["size"], a[n + ".jxl"]["date"]) == (st.st_size, st.st_mtime_ns)


# --- what a file that can't be read now is never called ---------------------------------------------

def held(f):
    """The file as a program has it that lets nobody else in."""
    import ctypes
    k = ctypes.WinDLL("kernel32")
    k.CreateFileW.restype = ctypes.c_void_p
    h = k.CreateFileW(str(f), 0x80000000, 0, None, 3, 0, None)
    assert h not in (None, ctypes.c_void_p(-1).value)
    return lambda: k.CloseHandle(ctypes.c_void_p(h))


@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_a_file_that_is_open_elsewhere(box):
    free = held(box / "p1.jxl")
    lines = held(box / "checksums.md5")
    try:
        a, _, r = ask(box)
    finally:
        free(), lines()
    assert r.returncode == 1 and (a["p1.jxl"]["state"], a["p1.jxl"]["reason"]) == ("unread", "open")
    assert {(x["state"], x["reason"]) for k, x in a.items() if k != "p1.jxl"} == {("unread", "lines")}        # comes back, and what its line says nobody can read


@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_folders_that_cannot_be_listed_are_named(box):
    (box / "shut").mkdir()
    who = os.environ["USERDOMAIN"] + "\\" + os.environ["USERNAME"]
    subprocess.run(["icacls", str(box / "shut"), "/deny", who + ":(RD)"], check=True, capture_output=True)
    try:
        _, first, _ = ask(box)
    finally:
        subprocess.run(["icacls", str(box / "shut"), "/remove:d", who], check=True, capture_output=True)
    assert first["folders_unread"] == [str(box / "shut")]


# --- asked twice, in this process, with a tool that says what the test wants ----------------------------

@pytest.fixture
def one(box, monkeypatch):
    """judge(state, facts, answers): the line of p7, where djxl says these, one after another."""
    f = box / "p7.jxl"
    monkeypatch.setattr(tr.time, "sleep", lambda s: None)
    monkeypatch.setattr(tr, "_STOP_TOOLS", set())

    def judge(state, facts, *answers, do=None):
        left = list(answers)

        def djxl(path):
            if do:
                do(f)
            return left.pop(0)
        monkeypatch.setattr(tr, "_ask_for_jpeg", djxl)
        d = tr._answer_of(f, state, {"stat": tr._stat_identity(f), **facts})
        assert not left
        return d["state"], d["reason"]
    judge.f, judge.line = f, tr.read_md5_db(f)
    return judge


NO, YES, BUSY, DEAD = (None, "no"), lambda x: (x, ""), (None, "open"), (None, "tool")


def test_a_no_is_asked_a_second_time(one):
    good = one.line
    assert one("broken", {"why": "no"}, NO) == ("broken", "no_marks")
    assert one("broken", {"why": "no"}, YES(good)) == ("differs", "no_yes")           # a computer with bad memory
    assert one("repaired", {"why": "no"}, YES(good)) == ("differs", "no_yes")
    assert one("mismatch", {"jpeg": "x" * 32, "line": True}, YES("x" * 32)) == ("another", "line")
    assert one("mismatch", {"jpeg": "x" * 32, "line": True}, YES("y" * 32)) == ("differs", "two_jpegs")
    assert one("mismatch", {"jpeg": "x" * 32, "line": True}, YES(good)) == ("differs", "two_jpegs")
    assert one("mismatch", {"jpeg": "x" * 32, "line": True}, NO) == ("differs", "no_yes")


def test_what_was_no_answer_is_no_no(one):
    good = one.line
    assert one("broken", {"why": "open"}, BUSY) == ("unread", "open")
    assert one("broken", {"why": "tool"}, DEAD) == ("unread", "tool")
    assert one("broken", {"why": "open"}, YES(good)) == ("same", "")                  # it was open elsewhere for a moment: nobody is at fault
    assert one("broken", {"why": "tool"}, YES(good)) == ("same", "")
    assert one("broken", {"why": "open"}, NO, NO) == ("broken", "no_marks")           # the first no, and the second
    assert one("broken", {"why": "open"}, NO, YES(good)) == ("differs", "no_yes")
    assert one("broken", {"why": "open"}, NO, BUSY) == ("unread", "open")
    assert one("unread", {}, YES(good)) == ("same", "")


def test_a_line_that_is_no_md5_names_no_jpeg(one):
    """Torn by a power cut, or of another program: it speaks against no file."""
    good, db = one.line, one.f.parent / "checksums.md5"
    for line in (good[:9], good[:12] + good, "ab" * 20, "\0" * 30 + good):
        db.write_text(f"{line}  p7.jxl\n", "utf-8")
        assert one("mismatch", {"jpeg": good, "line": True}, YES(good)) == ("back", "no_line")
    db.write_text(f"{good.upper()}  p7.jxl\n", "utf-8")
    assert one("mismatch", {"jpeg": good, "line": True}, YES(good)) == ("same", "")


def test_no_memory_is_no_no(one):
    """Out of memory djxl says what it says of a damaged file. Asked alone it has more room."""
    good, full = one.line, (None, "memory")
    assert one("broken", {"why": "memory"}, full, YES(good)) == ("same", "")
    assert one("broken", {"why": "memory"}, full, full) == ("unread", "memory")
    assert one("broken", {"why": "memory"}, full, NO, NO) == ("broken", "no_marks")
    assert one("broken", {"why": "no"}, full, YES(good)) == ("differs", "no_yes")
    assert (tr._TURNS.asking, tr._TURNS.waiting, tr._TURNS.alone) == (0, 0, False)


def test_what_djxl_says(box, monkeypatch):
    f, said = box / "p7.jxl", b"JPEG XL decoder v0.13.0\r\n"
    says = lambda rc, err: monkeypatch.setattr(tr, "_run_to_memory", lambda *a, **k: subprocess.CompletedProcess(a, rc, b"", said + err))
    says(1, b"Error: could not decode losslessly to JPEG.\r\n")
    assert tr._ask_for_jpeg(f) == (None, "no")
    says(1, b"")                                                          # ended from outside, as the Task Manager does it
    assert tr._ask_for_jpeg(f) == (None, "tool")
    says(1, b"Failed to decode image\r\nError: could not decode losslessly to JPEG.\r\n")
    monkeypatch.setattr(tr._common, "_available_commit_bytes", lambda: 90 << 20)
    assert tr._ask_for_jpeg(f) == (None, "memory")
    assert tr._common._header_pixels(f) == 300 * 200


def test_who_asks_alone_waits_for_the_others():
    turns, now, most, alone = tr._Turns(), [0], [0], []

    def ask(n):
        with turns.together():
            now[0] += 1
            most[0] = max(most[0], now[0])
            time.sleep(.01)
            now[0] -= 1
            if n % 5 == 0:
                with turns.by_itself():
                    alone.append(now[0])
                    time.sleep(.01)
                    alone.append(now[0])
    with tr.ThreadPoolExecutor(8) as pool:
        list(pool.map(ask, range(60)))
    assert most[0] > 1 and alone == [0] * 24 and (turns.asking, turns.waiting, turns.alone) == (0, 0, False)


@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_what_waits_in_the_cloud_is_left_alone(box):
    """The mark OFFLINE is the one of the three that can be put on a file by hand."""
    subprocess.run(["attrib", "+O", str(box / "p1.jxl")], check=True)
    free = held(box / "p1.jxl")                                           # whoever reads it is told so
    try:
        a, first, r = ask(box)
    finally:
        free()
    assert (a["p1.jxl"]["state"], a["p1.jxl"]["reason"]) == ("cloud", "") and first["files"] == 8 and r.returncode == 0
    assert {x["state"] for k, x in a.items() if k != "p1.jxl"} == {"same"} and "1 wait in the cloud" in r.stdout


def test_a_file_that_changes_or_goes_meanwhile(one):
    keep = one.f.read_bytes()
    assert one("broken", {"why": "no"}, NO, do=lambda f: f.write_bytes(keep + b"x")) == ("unread", "changed")
    one.f.write_bytes(keep)
    assert one("ok", {"jpeg": one.line, "line": True, "stat": (1, 2)}) == ("unread", "changed")
    assert one("broken", {"why": "no"}, NO, do=lambda f: f.unlink()) == ("unread", "tool")          # (ExifTool has nothing to say of it)
    assert one("broken", {"why": "no"}) == ("unread", "gone")


def test_an_old_djxl_calls_nothing_broken(one, monkeypatch):
    real = tr._tool_at_least
    monkeypatch.setattr(tr, "_tool_at_least", lambda n, a, b: (a, b) <= (0, 12) if n == "djxl" else real(n, a, b))
    assert one("broken", {"why": "no"}, NO) == ("unread", "old_djxl")
    assert one("mismatch", {"jpeg": "x" * 32, "line": True}, YES("x" * 32)) == ("unread", "old_djxl")


def test_exiftool_that_does_not_answer_is_no_no(one, monkeypatch):
    def dead(*a, **k):
        raise subprocess.TimeoutExpired("exiftool", 1)
    monkeypatch.setattr(tr, "_run_exiftool_argfile", dead)
    assert one("broken", {"why": "no"}, NO) == ("unread", "tool")


def test_djxl_tells_a_file_it_cannot_open_from_a_damaged_one(box):
    assert tr._ask_for_jpeg(box / "none.jxl") == (None, "open")
    good = tr._ask_for_jpeg(box / "p7.jxl")
    assert good == (tr.read_md5_db(box / "p7.jxl"), "")
    (box / "p7.jxl").write_bytes((box / "p7.jxl").read_bytes()[:-500])
    assert tr._ask_for_jpeg(box / "p7.jxl") == (None, "no")


def test_masters_are_not_read_whole(box, monkeypatch):
    f = box / "bare.jxl"
    f.write_bytes(b"\xff\x0a" + b"\0" * 1000)
    monkeypatch.setattr(tr, "_whole_md5", lambda p: pytest.fail("read"))
    assert tr._answer_of(f, "no_jbrd", {"stat": tr._stat_identity(f)})["state"] == "none"


def test_what_a_ctrl_c_cut_is_not_written(box, monkeypatch):
    out = box.parent / "a.jsonl"
    a = tr._Answer(str(out), box)
    monkeypatch.setattr(tr, "_answer_of", lambda *x: {"state": "broken"})
    monkeypatch.setattr(tr, "_STOP_TOOLS", {True})
    a.file(box / "p1.jxl", "broken", {})
    a.close()
    assert out.read_text() == ""


# --- the option -----------------------------------------------------------------------------------------

def test_where_it_may_stand(box, tmp_path):
    out = tmp_path / "x.jsonl"
    for more in (["--repair-jbrd"], ["--dry-run"], []):
        r = run(box, *more, "--answer", out)
        assert r.returncode == 2 and "--answer" in r.stderr and not out.exists()
    (tmp_path / "mine.jsonl").write_text("my notes\n")
    for f in (tmp_path / "x.txt", tmp_path / "none" / "x.jsonl", tmp_path / "mine.jsonl", box):
        r = run(box, "--repair-jbrd", "--dry-run", "--answer", f)
        assert r.returncode == 2 and "--answer" in r.stderr
    assert (tmp_path / "mine.jsonl").read_text() == "my notes\n"
    ask(box), ask(box)                                                    # an earlier answer is written over
    assert "answer" in tr._SERVE_REFUSED


def test_an_empty_folder_and_one_file(box, tmp_path):
    (tmp_path / "empty").mkdir()
    out = tmp_path / "x.jsonl"
    for where, n, code in ((tmp_path / "empty", 0, 0), (box / "p7.jxl", 1, 0)):
        r = run(where, "--repair-jbrd", "--dry-run", "--answer", out)
        lines = [json.loads(x) for x in out.read_text("utf-8").splitlines()]
        assert r.returncode == code and lines[0]["files"] == n and len(lines) == n + 2 and not lines[0]["folders_unread"]


@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_the_second_question_goes_to_the_disk(tmp_path):
    """Windows' memory may hold the damage and the disk not."""
    f = tmp_path / "big"
    f.write_bytes(os.urandom(1 << 20) * 200)
    os.sync() if hasattr(os, "sync") else None
    time.sleep(1)

    def takes():
        t = time.perf_counter()
        with open(f, "rb", buffering=0) as h:
            while h.read(1 << 22):
                pass
        return time.perf_counter() - t
    takes()
    known = min(takes() for _ in range(3))
    again = []
    for _ in range(3):
        tr._read_from_disk_next(f)
        again.append(takes())
    if min(again) < known * 1.3:
        pytest.skip("this disk is as fast as memory, or somebody has it open")
    assert min(takes() for _ in range(3)) < min(again)

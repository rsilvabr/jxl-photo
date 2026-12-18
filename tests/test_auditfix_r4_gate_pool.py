#!/usr/bin/env python3
"""R4 of the 2026-11-30 audit fixes (2.31.1-dev7), part B — R3-S2: the
recompressor's delete gate checks the pixels of the outputs that were
already there (--delete-skipped) in a pool, as the encoder's gate does
(_delete_sources), instead of one at a time (1.65 s per 45 MP file).

Nothing changes in WHAT is deleted: the cheap gates of pass 1 are one
function (_gate_cheap_checks) read by pass 1 and by the pool's filter, each
check's result is read in pass 1 where it was called (same order, same
lines), a check that raises keeps its own source only, a Ctrl+C starts no new
check, the group veto of pass 2 sees the pool's results and pass 3 still asks
each source's identity right before its unlink (A-014).

Real codecs and ExifTool, in a folder named with Japanese, [ ], a space and
"100%off %d". Controls (pass on the base too, which checks one at a time):
1, 2, 5, 6, 7, 8 and test 4 with --workers 1; test 4 with --workers 4 (more
than one check at once) fails on the base, and so does test 3 (there a check
that raised ended the whole gate with the exception).
"""

import json
import logging
import os
import re
import shutil
import subprocess
import sys
import struct
import tempfile
import threading
import time
from pathlib import Path

import numpy as np
import pytest
import tifffile

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import jxl_recompressor as rec  # noqa: E402

real = pytest.mark.skipif(
    any(shutil.which(t) is None for t in ("cjxl", "djxl", "exiftool")),
    reason="needs cjxl, djxl and exiftool")

HOSTILE = "250118_吾妻山公園_菜の花 [FINAL] 100%off %d"
NAMES = [f"DSC_000{i} (2).tif" for i in range(1, 7)]


# ----------------------------------------------------------------- helpers
def _env():
    return {**os.environ, "JXLPHOTO_SETTINGS": "", "JXLPHOTO_JXL_THUMB": "0"}


def _script(name, *args):
    r = subprocess.run([sys.executable, str(REPO / name), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=900, env=_env(), stdin=subprocess.DEVNULL)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def _main(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["jxl_recompressor.py", *map(str, args)])
    try:
        rec.main()
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else (1 if e.code else 0)
    return 0


def _page(seed: int, h: int = 96, w: int = 128, invert=False) -> np.ndarray:
    """A smooth 16-bit page with a little grain (lesson L5)."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w]
    base = np.stack([xx * 300 + 8000 + seed * 700, yy * 380 + 9000, (xx + yy) * 150 + 10000],
                    axis=-1)
    a = (base + rng.integers(0, 512, base.shape)).clip(0, 65535).astype(np.uint16)
    return (65535 - a[:, ::-1]).astype(np.uint16) if invert else a


def _et(*args):
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".args", delete=False) as f:
        f.write("-charset\nfilename=utf8\n-charset\nUTF8\n")
        for a in args:
            f.write(str(a) + "\n")
        af = f.name
    try:
        r = subprocess.run(["exiftool", "-@", af], capture_output=True, timeout=300,
                           stdin=subprocess.DEVNULL)
    finally:
        os.unlink(af)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


def _boxes(data: bytes) -> list:
    """The top-level ISOBMFF boxes of a JXL container: [(type, whole box)]."""
    out, at = [], 0
    while at < len(data):
        size, kind = struct.unpack(">I4s", data[at:at + 8])
        head = 8
        if size == 1:
            size, head = struct.unpack(">Q", data[at + 8:at + 16])[0], 16
        elif size == 0:
            size = len(data) - at
        out.append((kind, data[at:at + size]))
        at += size
    return out


def _with_codestream_of(meta_file, pixels_file) -> bytes:
    """meta_file's boxes with pixels_file's codestream, and no integrity
    record in the XMP (a forger copying it is refused before any decode:
    test_crossfix_r115_codesum.py)."""
    cs = [b for k, b in _boxes(Path(pixels_file).read_bytes()) if k in (b"jxlc", b"jxlp")]
    out, placed = b"", False
    for kind, box in _boxes(Path(meta_file).read_bytes()):
        if kind in (b"jxlc", b"jxlp"):
            if not placed:
                out += b"".join(cs)
                placed = True
            continue
        if kind == b"xml ":
            body = re.sub(rb"<rdf:li>jxlphoto-codesum:[^<]*</rdf:li>\s*", b"", box[8:])
            assert body != box[8:], "no integrity record in the plain XMP box"
            box = struct.pack(">I", 8 + len(body)) + b"xml " + body
        out += box
    assert placed
    return out


def _relation(p) -> list:
    _rc, out, _e = _et("-j", "-XMP-dc:Relation", p)
    rel = json.loads(out or "[{}]")[0].get("Relation")
    return [] if rel is None else [str(v) for v in (rel if isinstance(rel, list) else [rel])]


def _library(root: Path, names=NAMES, pages=1, other=False):
    """Lossless masters (encoder) and their recompressed copies in another
    folder (recompressor, d=0.5): a second run with --delete-skipped finds
    every output already there."""
    src = root / "TIFF"
    src.mkdir(parents=True, exist_ok=True)
    for i, n in enumerate(names):
        with tifffile.TiffWriter(str(src / n)) as w:
            for k in range(pages):
                w.write(_page(i * 10 + k), photometric="rgb", metadata=None)
    if other:
        with tifffile.TiffWriter(str(src / "zz other (9).tif")) as w:
            w.write(_page(77, invert=True), photometric="rgb", metadata=None)
    masters = root / "JXL"
    rc, log = _script("jxl_tiff_encoder.py", src, masters, "--mode", "0", "--distance", "0",
                      "--effort", "1", "--workers", "4")
    assert rc == 0, log[-3000:]
    small = root / "small"
    rc, log = _script("jxl_recompressor.py", masters, small, "--mode", "2", "--distance", "0.5",
                      "--effort", "3", "--workers", "4")
    assert rc == 0, log[-3000:]
    return masters, small


def _second_run(masters, small, *extra):
    return _script("jxl_recompressor.py", masters, small, "--mode", "2", "--distance", "0.5",
                   "--effort", "3", "--delete-source", "--delete-skipped",
                   "--delete-confirm-off", *extra)


def _gate_lines(log: str) -> list:
    """The gate's lines, without the clock: KEEP / DELETED, in order."""
    out = []
    for line in log.splitlines():
        m = re.search(r"\|\s+((KEEP|DELETED|DELETE FAILED)\b.*)$", line)
        if m:
            out.append(m.group(1).strip())
    return out


def _counting_check(monkeypatch, delay=0.4, fail_for=None, raise_for=None):
    """A wrapper of the real _verify_roundtrip_jxl that counts the calls, the
    most at once, and can fail or raise for one source."""
    real_check = rec._verify_roundtrip_jxl
    state = {"calls": 0, "now": 0, "most": 0, "srcs": []}
    lock = threading.Lock()

    def check(src, out, src_d, new_d):
        with lock:
            state["calls"] += 1
            state["now"] += 1
            state["most"] = max(state["most"], state["now"])
            state["srcs"].append(Path(src).name)
        try:
            time.sleep(delay)
            if raise_for and Path(src).name == raise_for:
                raise MemoryError("test: the comparison ran out of memory")
            if fail_for and Path(src).name == fail_for:
                return False, "test: pixels differ"
            return real_check(src, out, src_d, new_d)
        finally:
            with lock:
                state["now"] -= 1
    monkeypatch.setattr(rec, "_verify_roundtrip_jxl", check)
    return state


# ======================================================= test 1 — same lines
@real
def test_1_workers_4_deletes_the_same_with_the_same_lines_as_workers_1(tmp_path):
    root = tmp_path / HOSTILE
    masters, small = _library(root / "a")
    m2 = root / "b" / "JXL"
    s2 = root / "b" / "small"
    shutil.copytree(masters, m2)
    shutil.copytree(small, s2)
    rc1, log1 = _second_run(masters, small, "--workers", "1")
    rc4, log4 = _second_run(m2, s2, "--workers", "4")
    assert rc1 == 0 and rc4 == 0, (log1[-2000:], log4[-2000:])
    assert not list(masters.glob("*.jxl")), log1[-3000:]
    assert not list(m2.glob("*.jxl")), log4[-3000:]
    l1, l4 = _gate_lines(log1), _gate_lines(log4)
    assert len(l1) == len(NAMES), log1[-3000:]
    assert l1 == l4, (l1, l4)


# ======================================= test 2 — another photo, the right marks
@real
def test_2_only_the_forged_output_keeps_its_source(tmp_path):
    root = tmp_path / HOSTILE
    masters, small = _library(root, other=True)
    other_master = masters / "zz other (9).jxl"
    other_small = small / "zz other (9).jxl"
    other_master.unlink()                         # not part of the second run
    target = small / "DSC_0001 (2).jxl"
    # Round 115: a forger who copies the integrity record too is refused by
    # it, before any decode (test_crossfix_r115_codesum.py); this one copies
    # the marks only, and the pixel check is what catches it.
    # Round 124: the metadata check compares every box, so the forger keeps
    # the target's boxes byte for byte (its EXIF and XMP), puts the other
    # photo's codestream in and takes the integrity record out of the XMP:
    # the pixels are all that is left to catch.
    forged = tempfile.mkdtemp(prefix="r4forge_")
    tmp = Path(forged) / "f.jxl"
    tmp.write_bytes(_with_codestream_of(target, other_small))
    shutil.copy2(tmp, target)
    other_small.unlink()
    shutil.rmtree(forged, ignore_errors=True)
    t = time.time() + 60
    os.utime(target, (t, t))
    rc, log = _second_run(masters, small, "--workers", "4")
    assert (masters / "DSC_0001 (2).jxl").exists(), log[-3000:]
    # Round 124: the metadata check may catch the forgery first (its marks
    # are not the source's); either check keeps the source.
    assert "round-trip verification failed" in log, log[-3000:]
    left = sorted(p.name for p in masters.glob("*.jxl"))
    assert left == ["DSC_0001 (2).jxl"], (left, log[-3000:])


# ========================================== test 3 — a check that raises
@real
def test_3_a_check_that_raises_keeps_its_own_source(tmp_path, monkeypatch):
    root = tmp_path / HOSTILE
    masters, small = _library(root)
    _counting_check(monkeypatch, delay=0.05, raise_for="DSC_0003 (2).jxl")
    rc = _main(monkeypatch, masters, small, "--mode", "2", "--distance", "0.5",
               "--effort", "3", "--delete-source", "--delete-skipped",
               "--delete-confirm-off", "--workers", "4")
    left = sorted(p.name for p in masters.glob("*.jxl"))
    assert left == ["DSC_0003 (2).jxl"], left
    assert rc == 0                      # a KEEP is not an error of the run


# ========================================== test 4 — checks at once
@real
@pytest.mark.parametrize("workers,most", [("4", "many"), ("1", "one")])
def test_4_the_checks_run_at_once_up_to_the_cap(tmp_path, monkeypatch, workers, most):
    root = tmp_path / HOSTILE
    masters, small = _library(root)
    state = _counting_check(monkeypatch)
    rc = _main(monkeypatch, masters, small, "--mode", "2", "--distance", "0.5",
               "--effort", "3", "--delete-source", "--delete-skipped",
               "--delete-confirm-off", "--workers", workers)
    assert rc == 0
    assert state["calls"] == len(NAMES)
    assert not list(masters.glob("*.jxl"))
    if most == "one":
        assert state["most"] == 1, state
    else:
        assert 1 < state["most"] <= int(workers), state


# ========================================== test 5 — a group's veto
@real
def test_5_a_failed_page_keeps_its_whole_group(tmp_path, monkeypatch):
    root = tmp_path / HOSTILE
    masters, small = _library(root, names=["scan (1).tif"], pages=3)
    pages = sorted(masters.glob("*.jxl"))
    assert len(pages) == 3, pages
    page2 = [p for p in pages if p.name != "scan (1).jxl"][-1].name
    _counting_check(monkeypatch, delay=0.05, fail_for=page2)
    rc = _main(monkeypatch, masters, small, "--mode", "2", "--distance", "0.5",
               "--effort", "3", "--delete-source", "--delete-skipped",
               "--delete-confirm-off", "--workers", "4")
    assert sorted(masters.glob("*.jxl")) == pages, "a page of the group was deleted"


# ============================ test 6 — rewritten after its check, before pass 3
@real
def test_6_a_source_rewritten_after_its_check_is_kept(tmp_path, monkeypatch):
    root = tmp_path / HOSTILE
    masters, small = _library(root)
    first = masters / "DSC_0001 (2).jxl"
    real_check = rec._verify_roundtrip_jxl
    seen = {"n": 0}
    lock = threading.Lock()

    def check(src, out, src_d, new_d):
        got = real_check(src, out, src_d, new_d)
        with lock:
            seen["n"] += 1
            last = seen["n"] == len(NAMES)
        if last:                        # every check is done, its own too: pass 3 next
            first.write_bytes(first.read_bytes() + b"\0" * 16)
            t = time.time() + 5
            os.utime(first, (t, t))
        return got
    monkeypatch.setattr(rec, "_verify_roundtrip_jxl", check)
    rc = _main(monkeypatch, masters, small, "--mode", "2", "--distance", "0.5",
               "--effort", "3", "--delete-source", "--delete-skipped",
               "--delete-confirm-off", "--workers", "4")
    left = sorted(p.name for p in masters.glob("*.jxl"))
    assert left == ["DSC_0001 (2).jxl"], left


# ========================================== test 7 — Ctrl+C before the gate
@real
def test_7_after_a_ctrl_c_no_check_starts(tmp_path, monkeypatch):
    root = tmp_path / HOSTILE
    masters, small = _library(root)
    state = _counting_check(monkeypatch, delay=0.0)
    real_gate = rec._delete_gate

    def gate(*a, **k):
        monkeypatch.setattr(rec, "_interrupted", lambda: True)
        return real_gate(*a, **k)
    monkeypatch.setattr(rec, "_delete_gate", gate)
    _main(monkeypatch, masters, small, "--mode", "2", "--distance", "0.5",
          "--effort", "3", "--delete-source", "--delete-skipped",
          "--delete-confirm-off", "--workers", "4")
    assert state["calls"] == 0, state
    assert len(list(masters.glob("*.jxl"))) == len(NAMES)


# ======================================= test 8 — a cheap gate keeps first
@real
def test_8_a_foreign_output_never_starts_a_check(tmp_path, monkeypatch, caplog):
    root = tmp_path / HOSTILE
    masters, small = _library(root, names=NAMES[:3])
    target = small / "DSC_0002 (2).jxl"
    rc, _o, err = _et("-overwrite_original", "-XMP-dc:Relation=",
                      "-XMP-dc:Relation+=jxlphoto-src:0123456789abcdef",
                      "-XMP-dc:Relation+=jxlphoto-srcsum:fedcba9876543210", target)
    assert rc == 0, err
    t = time.time() + 60
    os.utime(target, (t, t))
    state = _counting_check(monkeypatch, delay=0.0)
    with caplog.at_level(logging.WARNING):
        rc = _main(monkeypatch, masters, small, "--mode", "2", "--distance", "0.5",
                   "--effort", "3", "--delete-source", "--delete-skipped",
                   "--delete-confirm-off", "--workers", "4")
    assert "DSC_0002 (2).jxl" not in state["srcs"], state
    assert state["calls"] == 2, state
    assert sorted(p.name for p in masters.glob("*.jxl")) == ["DSC_0002 (2).jxl"]
    text = " ".join(r.getMessage() for r in caplog.records)
    assert "existing output carries no matching provenance marker" in text, text[-3000:]


# ============ test 9 (the review's) — Ctrl+C after the checks, before the unlinks
@real
def test_9_a_ctrl_c_between_the_checks_and_the_deletes_keeps_every_source(
        tmp_path, monkeypatch, caplog):
    """Every check ran and passed; the press comes when the last one ends,
    before pass 3: no source is deleted (#702), and each says why. A control:
    the base, which checks one at a time, keeps them all too."""
    root = tmp_path / HOSTILE
    masters, small = _library(root)
    real_check = rec._verify_roundtrip_jxl
    seen = {"n": 0, "pressed": False}
    lock = threading.Lock()

    def check(src, out, src_d, new_d):
        got = real_check(src, out, src_d, new_d)
        with lock:
            seen["n"] += 1
            if seen["n"] == len(NAMES):
                seen["pressed"] = True
        return got
    real_interrupted = rec._interrupted
    monkeypatch.setattr(rec, "_verify_roundtrip_jxl", check)
    monkeypatch.setattr(rec, "_interrupted",
                        lambda *a, **k: seen["pressed"] or real_interrupted(*a, **k))
    with caplog.at_level(logging.WARNING):
        _main(monkeypatch, masters, small, "--mode", "2", "--distance", "0.5",
              "--effort", "3", "--delete-source", "--delete-skipped",
              "--delete-confirm-off", "--workers", "4")
    assert seen["n"] == len(NAMES), seen
    assert len(list(masters.glob("*.jxl"))) == len(NAMES), "a source was deleted after Ctrl+C"
    text = " ".join(r.getMessage() for r in caplog.records)
    # Round 126: the KEEP lines; the list at the end of the run names them again.
    assert text.count("KEEP (interrupted with Ctrl+C)") == len(NAMES), text[-3000:]

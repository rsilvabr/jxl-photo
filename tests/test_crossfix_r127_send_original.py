"""Round 127 (2.31.2-dev3): send the original when the JXL is not perfect.

The owner's decision of 2026-12-18 (section 9 "Rodada 2" and section 11 of
AI_tools 261218_imperfect_jxl_decision): `--on-imperfect list|complete|all`
and the per-class `--on-left-out`, `--on-content-out`, `--on-failed` (default
`list`). The original goes into the JXL's folder, same name, its own
extension: copied when the run deletes nothing, MOVED when it deletes (a
rename on one volume; on another a copy, read back and compared, the source
deleted only then). Classes G, H, I, J never; never over a file; a place a
copy would be converted again from (modes 3, 4) is "not sent". Every finder
leaves out an original sent earlier (_drop_sent_originals) and a copy whose
photo now has a perfect JXL goes while its source is there with the same
bytes (_drop_redundant_copies). Plus the five minors of round 126's last
check (m1-m3 here; m4, m5 are docs).

Hostile folder and file names; REAL cjxl, djxl and exiftool where a file is
written (skipped without them); the owner's fixtures for the JPEG cases
(JXLPHOTO_FIXTURES, else E:\\TESTE). Every test that changes behaviour fails
against v2.31.2-dev2 (JXLPHOTO_SCRIPTS_UNDER_TEST=<a git archive of it>).
"""
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest
import tifffile

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("JXLPHOTO_SCRIPTS_UNDER_TEST") or REPO)
HOSTILE = "190815_Film_伊豆沼_夏 [FINAL] 50%"
NAME = "a [1] 50%off.tif"
_TOOLS = ("cjxl", "djxl", "exiftool")
needs_tools = pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                                 reason=f"needs {', '.join(_TOOLS)} on PATH")
FIXTURES = Path(os.environ.get("JXLPHOTO_FIXTURES") or r"E:\TESTE")
needs_fixtures = pytest.mark.skipif(not (FIXTURES / "JPEG_varied").is_dir(),
                                    reason="needs the owner's fixtures (JXLPHOTO_FIXTURES)")
# A small volume of its own, another drive than the suite's temp folder: the
# move across volumes (copy, compare, then delete).
SECOND = Path(os.environ.get("JXLPHOTO_SECOND_VOLUME") or r"C:\Users\yhang\tw_second_volume")
_MODS = {}


def _load(name):
    if name not in _MODS:
        sys.path.insert(0, str(SCRIPTS))
        try:
            spec = importlib.util.spec_from_file_location(f"r127_{name}",
                                                          str(SCRIPTS / f"{name}.py"))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        finally:
            sys.path.remove(str(SCRIPTS))
        _MODS[name] = mod
    return _MODS[name]


def _env(tmp):
    (tmp / "appdata").mkdir(exist_ok=True)
    return {**os.environ, "JXLPHOTO_LOG_DIR": str(tmp / "logs"), "JXLPHOTO_SETTINGS": "",
            "JXLPHOTO_JXL_THUMB": "0", "JXLPHOTO_NO_UPDATE_CHECK": "1",
            "APPDATA": str(tmp / "appdata"), "PYTHONIOENCODING": "utf-8",
            "COLUMNS": "400"}


def _run(tmp, script, *args, timeout=900):
    r = subprocess.run([sys.executable, str(SCRIPTS / script)] + [str(a) for a in args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout, env=_env(tmp), stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def _summary(out):
    for line in out.splitlines():
        if line.startswith("##JXLSUM## "):
            return json.loads(line[len("##JXLSUM## "):])
    raise AssertionError(f"no ##JXLSUM## line:\n{out[-3000:]}")


def _md5(p):
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


_LEDGER = "jxlphoto_sent_originals.txt"


def _names(folder):
    """The file names of a folder but the toolkit's ledger of sent originals."""
    return [p.name for p in Path(folder).iterdir() if p.name != _LEDGER]


def _snapshot(root, lists=True):
    """{relative path: (size, md5, mtime_ns)} of every file under root.
    lists=False leaves out jxlphoto_not_perfect.txt: round 126 rewrites its
    lines once on the second run (an up-to-date output's reason comes from
    its mark), before and without this round."""
    out = {}
    for p in sorted(Path(root).rglob("*")):
        if p.is_file() and (lists or p.name != "jxlphoto_not_perfect.txt"):
            st = p.stat()
            out[str(p.relative_to(root))] = (st.st_size, _md5(p), st.st_mtime_ns)
    return out


def _tiff(path, extratags=(), seed=1, pages=1, photometric="rgb"):
    """A small photo-like 16-bit TIFF (a gradient plus grain: noise alone is
    below the pixel check's floor at a lossy distance)."""
    rng = np.random.default_rng(seed)
    path.parent.mkdir(parents=True, exist_ok=True)
    y, x = np.mgrid[0:48, 0:64]
    with tifffile.TiffWriter(path) as w:
        for i in range(pages):
            base = np.stack([x * 900 + 2000, y * 1200 + 3000, (x + y) * 500 + 1000], -1)
            img = np.clip(base + rng.normal(0, 300, base.shape) + i * 500, 0,
                          65535).astype(np.uint16)
            w.write(img, photometric=photometric, extratags=list(extratags), metadata=None)
    return path


def _cmyk(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(path, np.full((32, 32, 4), 80, np.uint8), photometric="separated",
                     metadata=None)
    return path


_LAYERS = [(37724, 7, 16, b"\x00" * 16, True)]        # Photoshop layers: class B
_DNG = [(50740, 1, 16, b"\x01" * 16, True)]           # DNG private data: class A


def _tree(tmp_path):
    """<HOSTILE>\\_EXPORT\\TIFF16 with one TIFF per case: a perfect one, CMYK
    (F, not converted), layers (B), DNG private data (A)."""
    src = tmp_path / HOSTILE / "_EXPORT" / "TIFF16"
    _tiff(src / NAME, seed=1)
    _cmyk(src / "cmyk [1] 50%off.tif")
    _tiff(src / "layers [1] 50%off.tif", extratags=_LAYERS, seed=2)
    _tiff(src / "dng [1] 50%off.tif", extratags=_DNG, seed=3)
    return tmp_path / HOSTILE, src, tmp_path / HOSTILE / "_EXPORT" / "16B_JXL"


# ============================================================ units
def test_the_choices_send_their_classes_and_never_g_h_i_j():
    com = _load("jxl_tiff_encoder")._common
    A, B = com.NP_METADATA, com.NP_PICTURE
    failed = {com.NP_UNEXPECTED, com.NP_PIXELS, com.NP_DAMAGED, com.NP_UNSUPPORTED}
    assert com._send_classes("list") == frozenset()
    assert com._send_classes("complete") == frozenset({B} | failed)
    assert com._send_classes("all") == frozenset({A, B} | failed)
    assert com._send_classes("list", left_out="send") == frozenset({A})
    assert com._send_classes("all", left_out="list") == frozenset({B} | failed)
    assert com._send_classes("complete", failed="list", content_out="list") == frozenset()
    never = {com.NP_ENVIRONMENT, com.NP_SAFETY, com.NP_POLICY, com.NP_UNVERIFIED}
    for c in ("list", "complete", "all"):
        assert not (com._send_classes(c, "send", "send", "send") & never)


def _g(enc):
    """The encoder's namespace with a run's sending state (in-process units)."""
    enc._SEND_STATE.clear()
    enc._SEND_STATE.update(classes=frozenset(), sources={}, counts={})
    enc._ctrl_c_seen = False
    return enc._G


def test_a_copy_lands_once_and_is_never_written_over(tmp_path):
    enc = _load("jxl_tiff_encoder")
    com, g = enc._common, _g(enc)
    src = tmp_path / HOSTILE / "in" / NAME
    src.parent.mkdir(parents=True)
    src.write_bytes(b"original bytes " * 1000)
    os.chmod(src, 0o444)                              # a read-only original stays so
    dest = tmp_path / HOSTILE / "out" / NAME
    status, words = com._send_original(g, src, dest, move=False)
    assert status == "copied", words
    assert dest.read_bytes() == src.read_bytes() and src.exists()
    assert not os.access(dest, os.W_OK)
    assert os.stat(dest).st_mtime_ns == os.stat(src).st_mtime_ns
    assert _names(dest.parent) == [NAME]                            # no temp left
    assert (dest.parent / _LEDGER).exists()                         # the send is recorded
    # Again: already there, nothing written.
    before = _snapshot(dest.parent)
    assert com._send_original(g, src, dest, move=False)[0] == "there"
    assert _snapshot(dest.parent) == before
    # Another content at the name: never written over.
    other = tmp_path / HOSTILE / "out2" / NAME
    other.parent.mkdir()
    other.write_bytes(b"another photo")
    status, words = com._send_original(g, src, other, move=False)
    assert status == "not_sent" and "never overwritten" in words
    assert other.read_bytes() == b"another photo"
    os.chmod(src, 0o666)
    os.chmod(dest, 0o666)


def test_a_move_on_one_volume_is_a_rename(tmp_path):
    enc = _load("jxl_tiff_encoder")
    com, g = enc._common, _g(enc)
    src = tmp_path / HOSTILE / "in" / NAME
    src.parent.mkdir(parents=True)
    src.write_bytes(b"x" * 5000)
    ino = os.stat(src).st_ino
    dest = tmp_path / HOSTILE / "out" / NAME
    status, words = com._send_original(g, src, dest, move=True)
    assert status == "moved", words
    assert not src.exists() and dest.read_bytes() == b"x" * 5000
    assert os.stat(dest).st_ino == ino                 # renamed, not copied


@pytest.mark.skipif(not SECOND.is_dir(), reason="needs a folder on another drive")
def test_a_move_across_volumes_is_a_compared_copy_then_the_delete(tmp_path):
    if os.path.splitdrive(str(SECOND))[0].lower() == os.path.splitdrive(str(tmp_path))[0].lower():
        pytest.skip("the second folder is on the suite's own drive")
    enc = _load("jxl_tiff_encoder")
    com, g = enc._common, _g(enc)
    src = tmp_path / HOSTILE / "in" / NAME
    src.parent.mkdir(parents=True)
    src.write_bytes(os.urandom(300_000))
    data = src.read_bytes()
    out = SECOND / f"r127_{os.getpid()}_{tmp_path.name}" / HOSTILE
    try:
        status, words = com._send_original(g, src, out / NAME, move=True)
        assert status == "moved" and "compared" in words, words
        assert not src.exists() and (out / NAME).read_bytes() == data
        assert _names(out) == [NAME]
        # The source changed during the copy: kept, the copy removed.
        src.write_bytes(data)
        real = com._changed_since
        try:
            com._changed_since = lambda path, st: True
            status, words = com._send_original(g, src, out / ("b" + NAME), move=True)
        finally:
            com._changed_since = real
        assert status == "not_sent" and "changed" in words
        assert src.read_bytes() == data and not (out / ("b" + NAME)).exists()
        assert _names(out) == [NAME]
        # Ctrl+C before the delete: both copies stay (never zero).
        g._ctrl_c_seen = True
        try:
            status, words = com._send_original(g, src, out / ("c" + NAME), move=True)
        finally:
            g._ctrl_c_seen = False
        assert status == "copied" and "kept" in words
        assert src.exists() and (out / ("c" + NAME)).read_bytes() == data
    finally:
        shutil.rmtree(SECOND / f"r127_{os.getpid()}_{tmp_path.name}", ignore_errors=True)


def test_ctrl_c_full_disk_or_a_folder_refused_leave_the_source_and_no_temp(tmp_path,
                                                                        monkeypatch):
    enc = _load("jxl_tiff_encoder")
    com, g = enc._common, _g(enc)
    src = tmp_path / HOSTILE / "in" / NAME
    src.parent.mkdir(parents=True)
    src.write_bytes(b"y" * 70000)
    out = tmp_path / HOSTILE / "out"

    def _half(fsrc, fdst, n=0):
        fdst.write(fsrc.read(1000))
        raise KeyboardInterrupt

    monkeypatch.setattr(com.shutil, "copyfileobj", _half)
    with pytest.raises(KeyboardInterrupt):
        com._send_original(g, src, out / NAME, move=False)
    assert src.read_bytes() == b"y" * 70000 and list(out.iterdir()) == []

    def _full(fsrc, fdst, n=0):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(com.shutil, "copyfileobj", _full)
    for move in (False, True):
        if move:            # a rename that does not cross: the copy route
            monkeypatch.setattr(com.os, "rename",
                                lambda a, b: (_ for _ in ()).throw(OSError(18, "cross")))
        status, words = com._send_original(g, src, out / NAME, move=move)
        assert status == "not_sent" and "No space" in words
        assert src.read_bytes() == b"y" * 70000 and list(out.iterdir()) == []
    monkeypatch.undo()
    blocked = tmp_path / HOSTILE / "blocked"
    blocked.write_bytes(b"a file where the folder would be")
    status, words = com._send_original(g, src, blocked / "sub" / NAME, move=True)
    assert status == "not_sent" and src.exists()


_KILL_CHILD = r'''
import os, sys, time, importlib.util
sys.path.insert(0, sys.argv[1])
spec = importlib.util.spec_from_file_location("enc_k", os.path.join(sys.argv[1], "jxl_tiff_encoder.py"))
enc = importlib.util.module_from_spec(spec); spec.loader.exec_module(enc)
com = enc._common
enc._SEND_STATE.update(classes=frozenset(), sources={}, counts={})
where = sys.argv[4]
if where == "copy":
    real = com.shutil.copyfileobj
    def slow(fsrc, fdst, n=0):
        fdst.write(fsrc.read(4096)); fdst.flush()
        print("IN-COPY", flush=True); time.sleep(600)
    com.shutil.copyfileobj = slow
else:   # after the compared copy took its name, before the source is deleted
    real = com._send_delete_source
    def stop(*a, **k):
        print("BEFORE-DELETE", flush=True); time.sleep(600)
    com._send_delete_source = stop
    _real_rename = com.os.rename
    def _rename(a, b):
        if str(a).endswith(".tmp"):
            return _real_rename(a, b)
        raise OSError(18, "another volume")
    com.os.rename = _rename
print(com._send_original(enc._G, sys.argv[2], sys.argv[3], move=(where != "copy")), flush=True)
'''


@pytest.mark.parametrize("where", ["copy", "move"])
def test_a_kill_during_a_copy_or_a_move_leaves_one_temp_at_most_and_never_zero_copies(
        tmp_path, where):
    src = tmp_path / HOSTILE / "in" / NAME
    src.parent.mkdir(parents=True)
    src.write_bytes(os.urandom(200_000))
    data = src.read_bytes()
    dest = tmp_path / HOSTILE / "out" / NAME
    child = tmp_path / "child.py"
    child.write_text(_KILL_CHILD, encoding="utf-8")
    p = subprocess.Popen([sys.executable, str(child), str(SCRIPTS), str(src), str(dest), where],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=_env(tmp_path))
    marker = b"IN-COPY" if where == "copy" else b"BEFORE-DELETE"
    t0 = time.time()
    seen = b""
    while marker not in seen and time.time() - t0 < 120:
        line = p.stdout.readline()
        if not line:
            break
        seen += line
    p.kill()
    p.wait(30)
    assert marker in seen, seen
    assert src.read_bytes() == data                   # the source is never touched
    left = [q for q in dest.parent.iterdir() if q.name != _LEDGER]
    if where == "copy":
        assert len(left) == 1 and left[0].name.endswith(".tmp"), left
        # The orphan sweep of a later run that plans that output removes it.
        enc = _load("jxl_tiff_encoder")
        assert enc._ORPHAN_TEMP_RE.match(left[0].name).group(1) == Path(NAME).stem
        real_age = enc._STAGING_MIN_AGE_SECONDS
        enc._STAGING_MIN_AGE_SECONDS = 0          # a creation date cannot be aged
        try:
            time.sleep(0.05)
            assert enc._sweep_orphan_temps([dest.with_suffix(".jxl")]) == 1
        finally:
            enc._STAGING_MIN_AGE_SECONDS = real_age
        assert list(dest.parent.iterdir()) == []
    else:
        assert [q.name for q in left] == [NAME] and dest.read_bytes() == data


def _record(com, copy, source):
    """A ledger line for `copy`, as _send_original writes it."""
    com._ledger_update(Path(copy).parent, Path(copy).name, entry={
        "name": Path(copy).name, "size": Path(copy).stat().st_size,
        "md5": hashlib.md5(Path(copy).read_bytes()).hexdigest(), "how": "copied",
        "source": str(source)})


def test_a_copy_leaves_only_while_its_source_is_there_with_the_same_bytes(tmp_path):
    enc = _load("jxl_tiff_encoder")
    com, g = enc._common, _g(enc)
    enc._reset_not_perfect()
    enc._SEND_STATE["classes"] = com._send_classes("complete")
    out = tmp_path / HOSTILE / "out"
    out.mkdir(parents=True)

    def case(name, src_bytes, copy_bytes, jxl=True, listed=False, gone=False):
        src = tmp_path / HOSTILE / "in" / name
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_bytes(src_bytes)
        (out / name).write_bytes(copy_bytes)
        _record(com, out / name, src)                   # as a send records it
        o = out / (Path(name).stem + ".jxl")
        if jxl:
            o.write_bytes(b"JXL")
        enc._note_handled([(src, o)])
        if listed:
            enc._note_not_perfect(src, com.NP_PICTURE, "layers", output=o)
        if gone:
            src.unlink()
        return out / name

    keep = [case("same but listed.tif", b"a" * 99, b"a" * 99, listed=True),
            case("other bytes.tif", b"b" * 99, b"B" * 99),
            case("source gone.tif", b"c" * 99, b"c" * 99, gone=True),
            case("no jxl.tif", b"d" * 99, b"d" * 99, jxl=False)]
    goes = case("perfect now.tif", b"e" * 99, b"e" * 99)
    assert com._drop_redundant_copies(g, None) == 1
    assert not goes.exists() and (tmp_path / HOSTILE / "in" / "perfect now.tif").exists()
    for k in keep:
        assert k.exists(), k
    # Nothing goes when the run sends nothing.
    enc._SEND_STATE["classes"] = frozenset()
    goes2 = case("perfect again.tif", b"f" * 99, b"f" * 99)
    assert com._drop_redundant_copies(g, None) == 0 and goes2.exists()
    enc._reset_not_perfect()


def test_the_finders_leave_out_an_original_sent_earlier_and_only_that(tmp_path):
    enc = _load("jxl_tiff_encoder")
    com, g = enc._common, _g(enc)
    a = tmp_path / HOSTILE / "TIFF16" / NAME
    a.parent.mkdir(parents=True)
    a.write_bytes(b"p" * 500)
    out = tmp_path / HOSTILE / "16B_JXL" / NAME
    out.parent.mkdir()
    out.write_bytes(b"p" * 500)
    jxl = out.with_suffix(".jxl")
    where = lambda s_: jxl
    # Fix pass 3 (B1): nothing recorded = not an original sent: kept (the
    # duplicate stop of dev2).
    assert com._drop_sent_originals(g, [a, out], where) == [a, out]
    _record(com, out, a)                              # the copy sent earlier
    assert com._drop_sent_originals(g, [a, out], where) == [a]
    out.write_bytes(b"q" * 500)                       # changed after the record
    assert com._drop_sent_originals(g, [a, out], where) == [a, out]          # the run reads
    assert com._drop_sent_originals(g, [a, out], where, read=False) == [a]   # the plan: size
    _record(com, out, a)                              # an older original of `a`
    assert com._drop_sent_originals(g, [a, out], where) == [a]
    _record(com, out, tmp_path / "another photo.tif")  # sent from another source
    assert com._drop_sent_originals(g, [a, out], where) == [a, out]
    # A JXL is never an original sent (the decoder, the recompressor).
    j1, j2 = tmp_path / "x.jxl", tmp_path / "o" / "x.jxl"
    assert com._drop_sent_originals(g, [j1, j2], lambda s_: j2.with_suffix(".tif")) == [j1, j2]


def test_m1_m2_m3_of_round_126s_last_check(tmp_path):
    enc = _load("jxl_tiff_encoder")
    com = enc._common
    # m3: the class says what it lists.
    title, meaning, retry = com._NP_CLASSES[com.NP_UNVERIFIED]
    assert "marks could not be read" in meaning and retry == "check the JXL"
    # m2: what the walk cannot read is said, in plain words.
    box = lambda t, p: (len(p) + 8).to_bytes(4, "big") + t + p
    head = b"\x00\x00\x00\x0cJXL \r\n\x87\n" + box(b"ftyp", b"jxl \x00\x00\x00\x00jxl ")
    xml = box(b"xml ", b"<x>jxlphoto-leftout:picture:pages</x>")
    p = tmp_path / HOSTILE / "m [1].jxl"
    p.parent.mkdir(parents=True)
    for data in (head + box(b"jxlc", b"\xff\x0a" * 10)[:-6] + xml,      # cut in the codestream
                 head + (9999).to_bytes(4, "big") + b"jxlc" + b"\x00" * 30 + xml,
                 b"",
                 b"GIF89a not a jxl"):
        p.write_bytes(data)
        marks, why = com._read_leftout_marks(p)
        assert marks is None and why, (data[:20], marks, why)
        assert "Error" not in why and ":" not in why.split("(")[0], why
    p.write_bytes(b"\xff\x0a" + b"\x00" * 40)          # a bare codestream: no mark, no doubt
    assert com._read_leftout_marks(p) == ([], None)
    p.write_bytes(head + xml)
    assert com._read_leftout_marks(p) == (["jxlphoto-leftout:picture:pages"], None)
    # m1: a dry run's "not converted" of a TIFF it would refuse keeps no B entry.
    enc._reset_not_perfect()
    src = tmp_path / "cmyk_layers.tif"
    enc._note_not_perfect(src, com.NP_PICTURE, "Photoshop layers", action="JXL written, "
                          "source kept")
    enc._note_not_perfect(src, com.NP_UNSUPPORTED, "CMYK TIFFs are not supported",
                          action="not converted")
    assert [e["class"] for e in com._np_entries(enc._G)] == [com.NP_UNSUPPORTED]
    enc._reset_not_perfect()


# ============================================================ the encoder
def _files(root):
    return sorted(str(p.relative_to(root)) for p in Path(root).rglob("*") if p.is_file()
                  and p.name != "jxlphoto_not_perfect.txt")


def _e(sub, name):
    return str(Path("_EXPORT") / sub / name)


@needs_tools
@pytest.mark.parametrize("choice, sent", [
    ("list", set()),
    ("complete", {"cmyk [1] 50%off.tif", "layers [1] 50%off.tif"}),
    ("all", {"cmyk [1] 50%off.tif", "layers [1] 50%off.tif", "dng [1] 50%off.tif"}),
])
def test_each_objective_copies_its_classes_and_a_rerun_changes_nothing(tmp_path, choice,
                                                                       sent):
    root, src, dst = _tree(tmp_path)
    originals = {p.name: _md5(p) for p in src.iterdir()}
    args = [root, "--mode", "6", "--sync", "--on-imperfect", choice, "--workers", "2",
            "--summary-json"]
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args)
    assert rc == 1, out[-3000:]                      # CMYK is an error, as before
    s = _summary(out)
    for n in originals:                               # nothing leaves the source
        assert _md5(src / n) == originals[n]
    copied = {p.name for p in dst.glob("*.tif")}
    assert copied == sent, out[-3000:]
    for n in sent:
        assert _md5(dst / n) == originals[n]
    assert s.get("originals_copied", 0) == len(sent)
    if choice != "list":
        by = {Path(e["file"]).name: e for e in s["not_perfect"]}
        for n in sent:
            assert "original copied to" in by[n]["action"], by[n]
        listed = (dst / "jxlphoto_not_perfect.txt").read_text(encoding="utf-8")
        assert all(f"{n}" in listed for n in sent)
    # A run that sends checks the pixels of every page it writes (the
    # line is DEBUG: in the log file).
    log = Path(s["log"]).read_text(encoding="utf-8", errors="replace")
    assert ("Round-trip verified page" in log) == (choice != "list"), log[-2000:]
    # Twice more: no abort, no reconversion, nothing changes after the first.
    snap = _snapshot(root, lists=False)
    for i in range(2):
        rc2, out2 = _run(tmp_path, "jxl_tiff_encoder.py", *args)
        assert rc2 == 1 and "Duplicate output destination" not in out2, out2[-3000:]
        assert _snapshot(root, lists=False) == snap
        if i == 0:
            full = _snapshot(root)
        else:
            assert _snapshot(root) == full
        assert _summary(out2).get("originals_copied", 0) == 0


@needs_tools
@pytest.mark.parametrize("choice, moved", [
    ("complete", {"cmyk [1] 50%off.tif", "layers [1] 50%off.tif"}),
    ("all", {"cmyk [1] 50%off.tif", "layers [1] 50%off.tif", "dng [1] 50%off.tif"}),
])
def test_a_deleting_run_moves_its_classes_and_keeps_the_rest_where_it_was(tmp_path,
                                                                        choice, moved):
    root, src, dst = _tree(tmp_path)
    originals = {p.name: _md5(p) for p in src.iterdir()}
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", root, "--mode", "6", "--on-imperfect",
                   choice, "--delete-source", "--delete-confirm-off", "--workers", "2",
                   "--summary-json")
    assert rc == 1, out[-3000:]
    left = {p.name for p in src.iterdir()}
    # The perfect TIFF was deleted by the gate; the sent ones were moved; "only
    # metadata" stays at the source unless everything matters.
    assert NAME not in left and (dst / Path(NAME).with_suffix(".jxl").name).exists()
    assert left == set(originals) - moved - {NAME}, (left, out[-3000:])
    for n in moved:
        assert _md5(dst / n) == originals[n]
    assert _summary(out).get("originals_moved") == len(moved)
    # A second deleting run: the moved originals are sources next to their
    # output now, and nothing is lost or written twice.
    rc2, out2 = _run(tmp_path, "jxl_tiff_encoder.py", root, "--mode", "6", "--sync",
                     "--on-imperfect", choice, "--delete-source", "--delete-confirm-off",
                     "--workers", "2", "--summary-json")
    assert "Duplicate output destination" not in out2, out2[-3000:]
    for n in moved:
        assert _md5(dst / n) == originals[n]


@needs_tools
def test_a_copy_goes_when_its_photo_gets_a_perfect_jxl(tmp_path):
    root = tmp_path / HOSTILE
    src = root / "_EXPORT" / "TIFF16"
    _tiff(src / NAME, pages=2)
    dst = root / "_EXPORT" / "16B_JXL"
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", root, "--mode", "6", "--on-imperfect",
                   "complete", "--multipage-mode", "ignore")
    assert rc == 0 and (dst / NAME).exists(), out[-3000:]
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", root, "--mode", "6", "--on-imperfect",
                   "complete", "--multipage-mode", "split", "--overwrite")
    assert rc == 0, out[-3000:]
    assert not (dst / NAME).exists() and (src / NAME).exists()
    assert "Removed" in out


@needs_tools
def test_another_file_at_the_name_is_never_written_over(tmp_path):
    src = tmp_path / HOSTILE / "in"
    _cmyk(src / "cmyk [1] 50%off.tif")
    out = tmp_path / HOSTILE / "out"
    out.mkdir()
    (out / "cmyk [1] 50%off.tif").write_bytes(b"the user's own file")
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", src, out, "--mode", "0",
                    "--on-imperfect", "complete", "--summary-json")
    assert rc == 1
    assert (out / "cmyk [1] 50%off.tif").read_bytes() == b"the user's own file"
    s = _summary(text)
    assert s.get("originals_not_sent") == 1
    assert "never overwritten" in s["not_perfect"][0]["action"]


@needs_tools
@pytest.mark.parametrize("mode", ["3", "4"])
def test_modes_3_and_4_never_send_a_copy_that_would_be_converted_again(tmp_path, mode):
    root = tmp_path / HOSTILE
    _cmyk(root / "TIFF" / "cmyk [1] 50%off.tif")
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", root, "--mode", mode, "--on-imperfect",
                   "complete", "--summary-json")
    assert rc == 1
    assert [p.name for p in root.rglob("*.tif")] == ["cmyk [1] 50%off.tif"]
    assert "would be taken again as a photo" in _summary(out)["not_perfect"][0]["action"]
    assert "not found as a token" not in out


@needs_tools
def test_a_dry_run_says_what_it_would_send_and_writes_nothing(tmp_path):
    root, src, dst = _tree(tmp_path)
    before = _snapshot(root)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", root, "--mode", "6", "--on-imperfect",
                   "complete", "--dry-run", "--summary-json")
    assert _snapshot(root) == before
    s = _summary(out)
    acts = {Path(e["file"]).name: e["action"] for e in s["not_perfect"]}
    assert "would copy the original" in acts["layers [1] 50%off.tif"], acts
    assert s.get("originals_would", 0) >= 1


@needs_tools
def test_the_refusals_and_serve_mode(tmp_path):
    root, _src, _dst = _tree(tmp_path)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", root, "--mode", "6", "--on-imperfect",
                   "complete", "--no-overwrite-guard")
    assert rc == 2 and "--no-overwrite-guard" in out
    r = subprocess.run([sys.executable, str(SCRIPTS / "jxl_tiff_encoder.py"), "--serve",
                        "--mode", "0", "--on-imperfect", "complete"],
                       input=b"", capture_output=True, timeout=120, env=_env(tmp_path))
    assert r.returncode == 2 and b"on-imperfect" in r.stderr + r.stdout
    r = subprocess.run([sys.executable, str(SCRIPTS / "jxl_tiff_encoder.py"), "--serve",
                        "--mode", "0", "--on-failed", "send"],
                       input=b"", capture_output=True, timeout=120, env=_env(tmp_path))
    assert r.returncode == 2


# ============================================================ the transcoder
_COM = "com_marker__wall14.jpg"
_GAIN = "mpo_pixel7a_gainmap_urniso__PXL_20250111_150408169~2.jpg"
_CUT = "truncated_512_bytes__Reveillon 31-12-2002 029.jpg"


def _jpegs(tmp_path):
    src = tmp_path / HOSTILE / "_EXPORT" / "JPEG"
    src.mkdir(parents=True)
    for n, new in ((_COM, "com [1] 50%off.jpg"), (_GAIN, "gm [1] 50%off.jpg"),
                   (_CUT, "cut [1] 50%off.jpg")):
        shutil.copyfile(FIXTURES / "JPEG_varied" / n, src / new)
    return tmp_path / HOSTILE, src, tmp_path / HOSTILE / "_EXPORT" / "JXL_jpeg"


@needs_tools
@needs_fixtures
@pytest.mark.parametrize("choice, sent", [
    ("list", set()),
    ("complete", {"gm [1] 50%off.jpg", "cut [1] 50%off.jpg"}),
    ("all", {"gm [1] 50%off.jpg", "cut [1] 50%off.jpg", "com [1] 50%off.jpg"}),
])
def test_the_transcoder_sends_a_gain_map_a_cut_jpeg_and_a_comment_by_objective(
        tmp_path, choice, sent):
    root, src, dst = _jpegs(tmp_path)
    args = [root, "--mode", "6", "--force-convert", "--distance", "1", "--sync",
            "--on-imperfect", choice, "--workers", "2", "--summary-json"]
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", *args)
    assert rc == 1, out[-3000:]
    assert {p.name for p in dst.glob("*.jpg")} == sent
    for n in sent:
        assert _md5(dst / n) == _md5(src / n)
    snap = _snapshot(root, lists=False)
    for i in range(2):
        rc2, out2 = _run(tmp_path, "jxl_jpeg_transcoder.py", *args)
        assert "Duplicate output destination" not in out2 and "Aborting" not in out2
        assert _snapshot(root, lists=False) == snap, out2[-3000:]
        if i == 0:
            full = _snapshot(root)
        else:
            assert _snapshot(root) == full
        assert _summary(out2).get("originals_copied", 0) == 0


@needs_tools
@needs_fixtures
def test_the_transcoders_auto_mode_with_an_original_in_the_jxl_folder(tmp_path):
    root, src, dst = _jpegs(tmp_path)
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", root, "--mode", "6",
                   "--on-imperfect", "complete", "--workers", "2")
    assert rc == 1                                   # the cut JPEG
    assert (dst / "cut [1] 50%off.jpg").exists()
    sent = _md5(dst / "cut [1] 50%off.jpg")
    # The second auto run decodes the archives the first wrote into
    # JPEG_recovered (an auto run's own behaviour, the same on 2.31.2-dev2):
    # the snapshot is taken after it.
    _run(tmp_path, "jxl_jpeg_transcoder.py", root, "--mode", "6", "--on-imperfect",
         "complete", "--workers", "2")
    snap = _snapshot(root, lists=False)
    for _ in range(2):
        rc2, out2 = _run(tmp_path, "jxl_jpeg_transcoder.py", root, "--mode", "6",
                         "--on-imperfect", "complete", "--workers", "2")
        assert "Duplicate output destination" not in out2, out2[-3000:]
        assert "Output would overwrite another input" not in out2
        assert _snapshot(root, lists=False) == snap
    assert _md5(dst / "cut [1] 50%off.jpg") == sent
    assert not list(dst.glob("*_jxlphoto-error*")) and len(list(dst.glob("*.jpg"))) == 1


@needs_tools
def test_the_transcoder_refuses_a_derivative_that_sends(tmp_path):
    src = tmp_path / HOSTILE / "in"
    src.mkdir(parents=True)
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", src, "--mode", "1", "--force-convert",
                   "--icc-profile", "sRGB", "--on-imperfect", "complete")
    assert rc == 2 and "derivative" in out


# ============================================================ decoder, recompressor
@needs_tools
def test_the_decoder_and_the_recompressor_leave_a_sent_tiff_next_to_its_jxl_alone(tmp_path):
    root = tmp_path / HOSTILE
    src = root / "_EXPORT" / "TIFF16"
    _tiff(src / NAME, pages=2)
    dst = root / "_EXPORT" / "16B_JXL"
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", root, "--mode", "6", "--on-imperfect",
                   "complete", "--multipage-mode", "ignore")
    assert rc == 0 and (dst / NAME).exists()
    sent = _md5(dst / NAME)
    # The decoder in place over that folder: the sent TIFF is an original
    # master, never written over.
    rc, out = _run(tmp_path, "jxl_tiff_decoder.py", dst, "--mode", "0")
    assert _md5(dst / NAME) == sent
    # The recompressor takes the JXL only.
    rc, out = _run(tmp_path, "jxl_recompressor.py", dst, root / "small", "--mode", "2",
                   "--distance", "2")
    assert rc == 0, out[-3000:]
    assert [p.name for p in (root / "small").glob("*") if p.suffix != ".txt"] == \
        [Path(NAME).with_suffix(".jxl").name]
    assert _md5(dst / NAME) == sent


# ============================================================ the wizard
def _menu(tmp_path, monkeypatch):
    wp = _load("jxl_photo")
    monkeypatch.setattr(wp.ConfigManager, "_get_config_path",
                        lambda self: tmp_path / ".jxl_tools_config.json")
    cfg = wp.ConfigManager()
    return wp, wp.InteractiveMenu(cfg, wp.DependencyChecker(cfg))


def _wf(origin="tiff", dest="jxl", mode=6, adv=None, conv="jxl_tiff_encoder"):
    return {"origin_format": origin, "dest_format": dest, "conversion_type": conv,
            "mode": mode, "input_dir": str(Path(HOSTILE)), "workers": 2,
            "mode_config": {}, "advanced_options": dict(adv or {}), "expert_flags": ""}


def test_the_wizard_passes_the_choice_only_when_it_sends(tmp_path, monkeypatch):
    wp, menu = _menu(tmp_path, monkeypatch)
    for origin, conv in (("tiff", "jxl_tiff_encoder"), ("jpeg", "convert_lossy")):
        for choice, want in ((None, []), ("list", []), ("complete", ["--on-imperfect",
                                                                     "complete"]),
                             ("all", ["--on-imperfect", "all"])):
            ctx = wp._CmdCtx(origin, "jxl", HOSTILE, None, 6, 2,
                             _wf(origin, adv={"on_imperfect": choice}, conv=conv),
                             {"on_imperfect": choice}, False, None)
            opt = [o for o in wp.REGISTRY if o.id == "on_imperfect"][0]
            assert wp._emit_opt(opt, ctx) == want, (origin, choice)
    # Never for a direction that never sends.
    opt = [o for o in wp.REGISTRY if o.id == "on_imperfect"][0]
    assert "jxl2tiff" not in opt.directions and "jxl2jxl" not in opt.directions
    # The guard off is refused before the HHMM.
    wf = _wf(adv={"on_imperfect": "complete", "overwrite_guard": False})
    assert "overwrite guard" in (wp._registry_rule_problem(wf) or "")
    assert wp._registry_rule_problem(_wf(adv={"on_imperfect": "complete"})) is None


def test_the_review_row_asks_by_objective_and_is_fixed_where_nothing_can_go(tmp_path,
                                                                          monkeypatch):
    wp, menu = _menu(tmp_path, monkeypatch)
    menu._ui = wp.ScriptedUI({"review.imperfect": ["3", "1"]})
    wf = _wf()
    key, label, shown, edit = menu._imperfect_row(wf, False)
    assert key == "imperfect" and shown == "list them only" and edit is not None
    edit()
    assert wf["advanced_options"]["on_imperfect"] == "all"
    _k, _l, shown, _e2 = menu._imperfect_row(wf, True)
    assert "MOVED" in shown
    edit()
    assert "on_imperfect" not in wf["advanced_options"]
    for mode, cfg in ((8, {}), (0, {}), (3, {}), (4, {})):
        w = _wf(mode=mode)
        w["mode_config"] = cfg
        assert menu._imperfect_row(w, False)[3] is None, mode
    w = _wf(mode=0)
    w["mode_config"] = {"output_dir": str(tmp_path / "out")}
    assert menu._imperfect_row(w, False)[3] is not None


def test_the_wizard_summary_counts_the_originals(tmp_path, monkeypatch):
    wp, menu = _menu(tmp_path, monkeypatch)
    line = "##JXLSUM## " + json.dumps({
        "ok": 1, "errors": 1, "extras": {}, "failures": [], "log": "",
        "originals_copied": 2, "originals_not_sent": 1, "originals_moved": 0,
        "not_perfect": [{"file": f"D:\\{HOSTILE}\\{NAME}", "class": "unsupported",
                         "reason": "CMYK", "output": "", "action": "original copied to x"}]})
    s = menu._parse_child_summary(line)
    assert s["originals"]["copied"] == 2
    rep = {"index": 1, "mode": 0, "source": "x", "state": "ok", "summary": s}
    lines = menu._build_manifest_summary_lines([rep], {"ok": 1, "overwritten": 0,
                                                       "skipped": 0, "unreadable": 0,
                                                       "errors": 1}, {}, [], [], [], 1, 0, 0,
                                               False, False)
    text = "\n".join(t for t, _s in lines)
    assert "Originals sent to the destination: 2 copied, 1 not sent" in text


# ============================================================ the fix pass
# B1: the sent place is the source itself under another name.
def _junction(link, target):
    r = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                       capture_output=True)
    if not link.exists():
        pytest.skip(f"no junction: {r.stdout!r}{r.stderr!r}")
    return link


def _unlink_junction(link):
    try:
        os.rmdir(str(link))           # a junction is removed as a folder, its target kept
    except OSError:
        pass


def _aliases(tmp_path):
    """(kind, the folder `in` under another spelling, clean-up) for every
    alias this PC can make without admin rights."""
    inp = tmp_path / HOSTILE / "in"
    inp.mkdir(parents=True, exist_ok=True)
    out = []
    j = tmp_path / HOSTILE / "junction"
    r = subprocess.run(["cmd", "/c", "mklink", "/J", str(j), str(inp)], capture_output=True)
    if j.exists():
        out.append(("junction", j, lambda: _unlink_junction(j)))
    sl = tmp_path / HOSTILE / "symlink"
    try:
        os.symlink(str(inp), str(sl), target_is_directory=True)
        out.append(("symlink", sl, lambda: os.rmdir(str(sl))))
    except OSError:
        pass
    for letter in "QRSTUVWXYZ":
        if not os.path.exists(f"{letter}:\\"):
            r = subprocess.run(["subst", f"{letter}:", str(inp)], capture_output=True)
            if r.returncode == 0 and os.path.exists(f"{letter}:\\"):
                out.append(("subst", Path(f"{letter}:\\"),
                            lambda L=letter: subprocess.run(["subst", f"{L}:", "/D"],
                                                            capture_output=True)))
            break
    drive, rest = os.path.splitdrive(str(inp))
    unc = Path(f"\\\\localhost\\{drive[0]}$" + rest)
    try:
        if unc.is_dir():
            out.append(("unc", unc, lambda: None))
    except OSError:
        pass
    out.append(("case", Path(str(inp).upper()), lambda: None))
    return inp, out


def test_b1_an_alias_of_the_source_is_never_its_copy_never_deleted_never_removed(tmp_path):
    enc = _load("jxl_tiff_encoder")
    com, g = enc._common, _g(enc)
    inp, aliases = _aliases(tmp_path)
    assert any(k == "junction" for k, _a, _c in aliases)
    src = inp / NAME
    try:
        for kind, alias, _clean in aliases:
            src.write_bytes(b"the only copy " * 999)
            dest = alias / NAME
            assert dest.exists(), kind
            assert com._same_file(src, dest) is True, kind
            for move in (False, True):
                status, words = com._send_original(g, src, dest, move=move)
                assert status == "in_place" and src.exists(), (kind, move, status, words)
            st0 = os.stat(src)
            assert com._send_delete_source(g, src, st0, dest) and src.exists(), kind
            # The copy that leaves: never the source itself.
            enc._reset_not_perfect()
            enc._SEND_STATE["classes"] = com._send_classes("complete")
            (alias / "a.jxl").write_bytes(b"JXL")
            enc._note_handled([(src, alias / "a.jxl")])
            assert com._drop_redundant_copies(g, None) == 0 and src.exists(), kind
            (inp / "a.jxl").unlink()
            # The finder rule: not a copy either.
            assert com._drop_sent_originals(g, [src, dest], lambda s_: alias / "a.jxl") \
                == [src, dest], kind
    finally:
        enc._reset_not_perfect()
        for _k, _a, clean in aliases:
            clean()


@needs_tools
@pytest.mark.parametrize("delete", [False, True])
def test_b1_an_output_folder_that_is_the_input_under_another_name_loses_nothing(tmp_path,
                                                                             delete):
    root = tmp_path / HOSTILE
    inp = root / "in"
    _tiff(inp / NAME, pages=2)                        # picture left out (ignore)
    _tiff(inp / "perfect [1].tif", seed=4)            # a perfect JXL: "the copy that leaves"
    _cmyk(inp / "cmyk [1] 50%off.tif")                # no JXL at all
    out = _junction(root / "out", inp)
    try:
        before = {p.name: _md5(p) for p in inp.iterdir()}
        args = [inp, out, "--mode", "0", "--on-imperfect", "complete",
                "--multipage-mode", "ignore"]
        if delete:
            args += ["--delete-source", "--delete-confirm-off"]
        rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *args)
        for n, h in before.items():
            if delete and n == "perfect [1].tif":
                # The delete gate deletes a perfect photo's TIFF: its verified
                # JXL is there (the run deletes; nothing of round 127).
                assert (inp / "perfect [1].jxl").exists(), text[-3000:]
                continue
            assert (inp / n).exists() and _md5(inp / n) == h, (n, text[-3000:])
        assert "ORIGINAL MOVED" not in text and "Removed " not in text
        # The transcoder too.
        jp = root / "jin"
        jp.mkdir()
        shutil.copyfile(FIXTURES / "JPEG_varied" / _COM, jp / "com [1].jpg") \
            if (FIXTURES / "JPEG_varied").is_dir() else _tiff(jp / "x.tif")
        jout = _junction(root / "jout", jp)
        try:
            jb = {p.name: _md5(p) for p in jp.iterdir()}
            rc, text = _run(tmp_path, "jxl_jpeg_transcoder.py", jp, jout, "--mode", "0",
                            "--force-convert", "--distance", "1", "--on-imperfect", "all")
            for n, h in jb.items():
                assert (jp / n).exists() and _md5(jp / n) == h, text[-3000:]
        finally:
            _unlink_junction(jout)
    finally:
        _unlink_junction(out)


# B2: --staging: the original goes to the JXL's final folder.
@needs_tools
@pytest.mark.parametrize("where", ["same", "other"])
@pytest.mark.parametrize("delete", [False, True])
def test_b2_with_staging_the_original_goes_to_the_final_folder(tmp_path, where, delete):
    if where == "other":
        if not SECOND.is_dir() or os.path.splitdrive(str(SECOND))[0].lower() == \
                os.path.splitdrive(str(tmp_path))[0].lower():
            pytest.skip("needs a folder on another drive")
        stg = SECOND / f"r127fx_{os.getpid()}_{tmp_path.name}"
    else:
        stg = tmp_path / "staging [1] 50%"
    stg.mkdir(parents=True, exist_ok=True)
    try:
        root = tmp_path / HOSTILE
        src = root / "_EXPORT" / "TIFF16"
        _tiff(src / "layers [1] 50%off.tif", extratags=_LAYERS, seed=2)
        _cmyk(src / "cmyk [1] 50%off.tif")
        dst = root / "_EXPORT" / "16B_JXL"
        orig = {p.name: _md5(p) for p in src.iterdir()}
        args = [root, "--mode", "6", "--staging", stg, "--on-imperfect", "complete",
                "--summary-json"]
        if delete:
            args += ["--delete-source", "--delete-confirm-off"]
        rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args)
        for n, h in orig.items():
            assert (dst / n).exists() and _md5(dst / n) == h, (n, out[-3000:])
            assert (src / n).exists() != delete, (n, out[-3000:])
        assert not [p for p in stg.rglob("*") if p.is_file()], list(stg.rglob("*"))
        assert (dst / "jxlphoto_not_perfect.txt").exists()
        if (FIXTURES / "JPEG_varied").is_dir():
            j = root / "_EXPORT" / "JPEG"
            j.mkdir()
            shutil.copyfile(FIXTURES / "JPEG_varied" / _COM, j / "com [1].jpg")
            h = _md5(j / "com [1].jpg")
            targs = [root, "--mode", "6", "--force-convert", "--from-jpeg", "--distance", "1",
                     "--staging", stg, "--on-imperfect", "all"]
            if delete:
                targs += ["--delete-source", "--delete-confirm-off"]
            rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", *targs)
            jd = root / "_EXPORT" / "JXL_jpeg"
            assert (jd / "com [1].jpg").exists() and _md5(jd / "com [1].jpg") == h, out[-3000:]
            assert (j / "com [1].jpg").exists() != delete
            assert not [p for p in stg.rglob("*") if p.is_file()], list(stg.rglob("*"))
    finally:
        if where == "other":
            shutil.rmtree(stg, ignore_errors=True)


# B3: a word of the path never decides the class.
_KEYWORDS = ["Damaged negatives", "truncated", "corrupt", "unsupported scans",
             "round-trip PSNR", "metadata check", "not supported", "pixel check",
             "interrupted", "refused"]


def test_b3_the_class_is_read_without_the_paths(tmp_path):
    enc = _load("jxl_tiff_encoder")
    com = enc._common
    for kw in _KEYWORDS:
        src = tmp_path / kw / "in" / f"{kw} a.tif"
        out = tmp_path / kw / "out" / f"{kw} a.jxl"
        enc._reset_not_perfect()
        enc._note_handled([(src, out)])
        reason = (f"refusing to overwrite {out}: its marker names another source "
                  f"({src}) -- the overwrite guard")
        e = com._np_entries(enc._G, failures=[(str(src), reason)])
        assert [x["class"] for x in e] == [com.NP_SAFETY], (kw, e)
        enc._reset_not_perfect()
        com._note_kept_line(enc._G, src, f" KEEP (source changed since it was read: {src}) "
                                         f"| {src.name}", output=out)
        assert [x["class"] for x in com._np_entries(enc._G)] == [com.NP_ENVIRONMENT], kw
    enc._reset_not_perfect()


@needs_tools
def test_b3_a_guard_refusal_in_a_damaged_folder_is_never_sent(tmp_path):
    root = tmp_path / "Damaged negatives [1] 50%"
    inp = root / "in"
    _tiff(inp / NAME)
    out = root / "out truncated"
    out.mkdir()
    # Another program's JXL at the output name: the overwrite guard refuses it (H).
    shutil.copyfile(_foreign_jxl(tmp_path), out / Path(NAME).with_suffix(".jxl").name)
    h = _md5(inp / NAME)
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", inp, out, "--mode", "0",
                    "--on-imperfect", "complete", "--delete-source", "--delete-confirm-off",
                    "--summary-json")
    s = _summary(text)
    classes = {e["class"] for e in s["not_perfect"]}
    assert com_classes_ok(classes), s["not_perfect"]
    assert (inp / NAME).exists() and _md5(inp / NAME) == h
    assert not (out / NAME).exists()


def _foreign_jxl(tmp_path):
    """A real JXL with no provenance marker (cjxl of a small PNG)."""
    from PIL import Image
    png = tmp_path / "foreign.png"
    Image.new("RGB", (16, 16), (90, 120, 30)).save(png)
    jxl = tmp_path / "foreign.jxl"
    subprocess.run(["cjxl", str(png), str(jxl), "-d", "1"], capture_output=True, check=True)
    return jxl


def com_classes_ok(classes):
    return "damaged" not in classes and classes <= {"safety_gate", "environment"} \
        and classes


# The minors.
def test_m2_m3_the_wizard_passes_what_the_row_says_and_checks_typed_flags(tmp_path,
                                                                         monkeypatch):
    wp, menu = _menu(tmp_path, monkeypatch)
    opt = [o for o in wp.REGISTRY if o.id == "on_imperfect"][0]
    for mode, cfg, want in ((3, {}, []), (4, {}, []), (8, {}, []), (0, {}, []),
                            (0, {"output_dir": "X"}, ["--on-imperfect", "all"]),
                            (6, {}, ["--on-imperfect", "all"])):
        wf = _wf(mode=mode, adv={"on_imperfect": "all"})
        wf["mode_config"] = cfg
        ctx = wp._CmdCtx("tiff", "jxl", HOSTILE, None, mode, 2, wf, wf["advanced_options"],
                         False, None)
        assert wp._emit_opt(opt, ctx) == want, (mode, cfg)
    for flags in ("--on-failed send", "--on-content-out send", "--on-left-out send",
                  "--on-imperfect complete"):
        wf = _wf(adv={"overwrite_guard": False})
        wf["expert_flags"] = flags
        assert "overwrite guard" in (wp._registry_rule_problem(wf) or ""), flags
        wf = _wf(origin="jpeg", conv="convert_lossy")
        wf["icc_profile"] = "sRGB"                    # the review's Output profile
        wf["expert_flags"] = flags
        assert wp._registry_rule_problem(wf), flags
        wf = _wf(origin="jpeg", conv="convert_lossy")
        wf["expert_flags"] = flags + " --icc-profile sRGB"   # both typed
        assert wp._registry_rule_problem(wf), flags
    wf = _wf()
    wf["expert_flags"] = "--on-failed list"
    assert wp._registry_rule_problem(wf) is None


def test_m4_m5_a_temp_is_swept_at_the_send_and_a_copy_is_flushed_before_the_delete(
        tmp_path, monkeypatch):
    import argparse
    enc = _load("jxl_tiff_encoder")
    com, g = enc._common, _g(enc)
    src = tmp_path / HOSTILE / "in" / NAME
    src.parent.mkdir(parents=True)
    src.write_bytes(b"z" * 4000)
    dest_dir = tmp_path / HOSTILE / "out"
    dest_dir.mkdir()
    old_temp = dest_dir / f"{'0' * 32}_{Path(NAME).stem}.tmp"
    old_temp.write_bytes(b"half")
    enc._SEND_STATE.update(classes=com._send_classes("complete"),
                           args=argparse.Namespace(input=src.parent, mode=2))
    monkeypatch.setattr(enc, "_STAGING_MIN_AGE_SECONDS", 0)
    time.sleep(0.05)
    group = [{"file": str(src), "class": com.NP_UNSUPPORTED, "action": "not converted"}]
    status, _w = com._send_decide(g, src, dest_dir / "a.jxl", {com.NP_UNSUPPORTED}, group,
                                  False)
    assert status == "copied" and not old_temp.exists()
    # m5: the "already there" move flushes the copy before the source goes.
    monkeypatch.setattr(enc, "DELETE_SOURCE", True)
    monkeypatch.setattr(com, "_flush_to_disk", lambda g_, p: False)
    status, words = com._send_original(g, src, dest_dir / NAME, move=True)
    assert status == "there" and "flushed" in words and src.exists()


@needs_tools
def test_m6_a_decode_says_nothing_and_a_single_file_in_mode_2_is_sent(tmp_path):
    src = tmp_path / HOSTILE / "in"
    _cmyk(src / "cmyk [1] 50%off.tif")
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", src / "cmyk [1] 50%off.tif", "--mode", "2",
                   "--on-imperfect", "complete", "--summary-json")
    s = _summary(out)
    assert s.get("originals_copied") == 1, s["not_perfect"]
    assert (src / "converted_jxl" / "cmyk [1] 50%off.tif").exists()
    j = tmp_path / HOSTILE / "jx"
    j.mkdir()
    (j / "x.jxl").write_bytes(b"\xff\x0a" + b"\x00" * 30)
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", j, "--mode", "1", "--decode",
                   "--on-imperfect", "complete")
    assert "is COPIED into its JXL's folder" not in out


# ============================================================ fix pass 2
# B1: a class word in the photo's own name never makes H or G a class that sends.
_CLASS_WORDS = ["damaged", "truncated", "corrupt", "unsupported", "PSNR scan",
                "round-trip", "not supported", "cut short", "unreadable", "metadata check"]


def test_f2_b1_words_never_give_a_class_that_sends():
    enc = _load("jxl_tiff_encoder")
    com = enc._common
    sends = com._send_classes("all")
    for w in _CLASS_WORDS:
        src = Path(HOSTILE) / "in" / f"{w}.tif"
        out = Path(HOSTILE) / "out" / f"{w}.jxl"
        for reason in (f"refused: output {out.parent / (w + '_page1.jxl')} already exists",
                       f"REFUSED to write 0123abcd_{w}_p0.jxl: it changed",
                       f"MOVE FAILED: {w}_page1.jxl did not reach its folder cleanly",
                       f"[Errno 28] No space left on device: '{out.parent}\\{'0' * 32}_{w}.jxl.tmp'",
                       "the new JXL fails its own integrity record: its picture data could "
                       "not be checked (cut short?)",
                       f"cjxl: {w} {w}"):
            enc._reset_not_perfect()
            enc._note_handled([(src, out)])
            got = com._np_entries(enc._G, failures=[(str(src), reason)])
            assert not ({e["class"] for e in got} & sends), (w, reason, got)
            enc._reset_not_perfect()
            com._note_kept_line(enc._G, src, f" KEEP ({reason}) | {src.name}", output=out)
            got = com._np_entries(enc._G)
            assert not ({e["class"] for e in got} & sends), (w, reason, got)
    enc._reset_not_perfect()


def _tiff2(path, seed=1):
    return _tiff(path, pages=2, seed=seed)


@needs_tools
@pytest.mark.parametrize("delete", [False, True])
@pytest.mark.parametrize("word", ["damaged", "truncated", "unsupported"])
def test_f2_b1_a_refused_page_of_a_photo_named_with_a_class_word_is_never_sent(
        tmp_path, word, delete):
    root = tmp_path / HOSTILE
    inp = root / "in"
    _tiff2(inp / f"{word}.tif")
    out = root / "out"
    out.mkdir(parents=True)
    if delete:
        # A markerless JXL at the page's name: the strict guard refuses.
        shutil.copyfile(_foreign_jxl(tmp_path), out / f"{word}_page1.jxl")
    else:
        # A JXL of this toolkit whose marker names ANOTHER TIFF of that name,
        # older than ours: the run would overwrite it, the guard refuses.
        other = root / "other" / f"{word}.tif"
        _tiff2(other, seed=9)
        o_out = root / "other_out"
        o_out.mkdir()
        rc0, t0 = _run(tmp_path, "jxl_tiff_encoder.py", other.parent, o_out, "--mode", "0")
        assert rc0 == 0, t0[-2000:]
        shutil.copyfile(o_out / f"{word}_page1.jxl", out / f"{word}_page1.jxl")
        old = time.time() - 3600
        os.utime(out / f"{word}_page1.jxl", (old, old))
    h = _md5(inp / f"{word}.tif")
    args = [inp, out, "--mode", "0", "--on-imperfect", "complete", "--summary-json"]
    if delete:
        args += ["--delete-source", "--delete-confirm-off"]
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *args)
    s = _summary(text)
    assert "REFUSING" in text or "refused" in text, text[-3000:]
    assert {e["class"] for e in s["not_perfect"]} <= {"safety_gate", "environment"}, \
        s["not_perfect"]
    assert (inp / f"{word}.tif").exists() and _md5(inp / f"{word}.tif") == h
    assert not (out / f"{word}.tif").exists()
    assert "ORIGINAL" not in text.replace("ORIGINAL NOT SENT", "")


# B2: a spelling with no file id is "cannot tell".
def test_f2_b2_no_file_id_is_cannot_tell_and_nothing_is_deleted(tmp_path, monkeypatch):
    enc = _load("jxl_tiff_encoder")
    com, g = enc._common, _g(enc)
    a = tmp_path / HOSTILE / "in" / NAME
    a.parent.mkdir(parents=True)
    a.write_bytes(b"only copy " * 500)
    b = tmp_path / HOSTILE / "noid" / NAME
    b.parent.mkdir(parents=True)
    b.write_bytes(b"only copy " * 500)              # same bytes, a "copy" seen without id
    real = os.stat

    class _NoId:
        def __init__(self, st):
            self._st = st

        def __getattr__(self, k):
            return 0 if k == "st_ino" else getattr(self._st, k)

    def stat(p, *a, **k):
        st = real(p, *a, **k)
        return _NoId(st) if "noid" in str(p) else st

    monkeypatch.setattr(com.os, "stat", stat)
    assert com._same_file(a, b) is None
    status, words = com._send_original(g, a, b, move=True)
    assert status == "not_sent" and a.exists() and "cannot be told" in words
    st0 = real(a)
    assert com._send_delete_source(g, a, st0, b) and a.exists()


# Minors.
@needs_tools
@pytest.mark.parametrize("mode", ["3", "4"])
def test_f2_m1_a_single_file_run_in_modes_3_and_4_sends_nothing(tmp_path, mode):
    folder = tmp_path / HOSTILE / "shoot_TIFF"
    _cmyk(folder / "cmyk [1] 50%off.tif")
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", folder / "cmyk [1] 50%off.tif", "--mode",
                    mode, "--on-imperfect", "complete", "--delete-source",
                    "--delete-confirm-off", "--summary-json")
    assert (folder / "cmyk [1] 50%off.tif").exists()
    assert len(list((tmp_path / HOSTILE).rglob("*.tif"))) == 1, text[-3000:]
    assert "would be taken again" in _summary(text)["not_perfect"][0]["action"]


def test_f2_m2_typed_flags_that_send_nothing_are_not_refused(tmp_path, monkeypatch):
    wp, menu = _menu(tmp_path, monkeypatch)
    wf = _wf(adv={"overwrite_guard": False})
    wf["expert_flags"] = "--on-imperfect complete --on-content-out list --on-failed list"
    assert wp._registry_rule_problem(wf) is None
    wf["expert_flags"] = "--on-imperfect complete --on-failed list"
    assert "overwrite guard" in (wp._registry_rule_problem(wf) or "")


# The owner's m1 (option 2): a photo saved again after its original was sent.
@needs_tools
@pytest.mark.parametrize("mode", ["2", "5", "6", "7"])
def test_f2_owner_m1_an_older_original_never_stops_a_run(tmp_path, mode):
    root = tmp_path / HOSTILE
    sub = root / "_EXPORT" / "TIFF16" if mode in ("6", "7") else root / "shoot" / "TIFF"
    _tiff(sub / "layers [1] 50%off.tif", extratags=_LAYERS, seed=2)
    extra = ["--export-subfolder", "TIFF16"] if mode == "7" else []
    args = [root, "--mode", mode, "--on-imperfect", "complete", *extra, "--summary-json"]
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *args)
    assert rc == 0, text[-3000:]
    sent = [p for p in root.rglob("*.tif")
            if p.name == "layers [1] 50%off.tif" and p.parent != sub]
    assert len(sent) == 1, sent
    old = _md5(sent[0])
    jxl = sent[0].with_suffix(".jxl")
    jxl_before = _md5(jxl)
    time.sleep(1.1)
    _tiff(sub / "layers [1] 50%off.tif", extratags=_LAYERS, seed=7)   # saved again
    for _ in range(2):
        rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *args)
        assert "Duplicate output destination" not in text and rc == 0, text[-3000:]
        assert _md5(sent[0]) == old                     # never overwritten nor removed
        acts = [e["action"] for e in _summary(text)["not_perfect"]]
        if mode != "7":
            assert "an older original" in text
            assert any("an older original is already there" in a for a in acts), acts
        else:
            # Mode 7 takes only its subfolder: the copy is never a source,
            # and the send says another file is there.
            assert any("never overwritten" in a for a in acts), acts
    assert _md5(jxl) != jxl_before                       # the new version is converted


@needs_tools
def test_f2_owner_m1_another_photo_put_there_by_hand_is_left_out_and_kept(tmp_path):
    """Fix pass 3 (B1 of its check): option 2 is only for a file this toolkit
    sent. Another photo of that name put there by hand stops the run as on
    v2.31.2-dev2 (exit 2, nothing converted, nothing changed)."""
    root = tmp_path / HOSTILE
    sub = root / "_EXPORT" / "TIFF16"
    _tiff(sub / NAME, seed=1)
    dst = root / "_EXPORT" / "16B_JXL"
    _tiff(dst / NAME, seed=9)                            # another photo, same name
    h = _md5(dst / NAME)
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", root, "--mode", "6", "--summary-json")
    assert rc == 2 and "Duplicate output destination" in text, text[-3000:]
    assert _md5(dst / NAME) == h and not (dst / Path(NAME).with_suffix(".jxl").name).exists()


# ============================================================ fix pass 3
# B1: option 2 only for a file this toolkit sent (its ledger).
@needs_tools
def test_f3_b1_a_same_name_photo_nothing_sent_stops_as_before(tmp_path):
    """Mode 2 without an output folder: X at the root, another photo X in a
    subfolder, a deleting `list` run: "Duplicate output destination", exit 2,
    nothing done -- as v2.31.2-dev2 (dec5c50 converted Y under X's name)."""
    root = tmp_path / HOSTILE
    _tiff(root / NAME, seed=1)
    _tiff(root / "sub" / NAME, seed=2)
    before = _snapshot(root)
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", root, "--mode", "2", "--delete-source",
                    "--delete-confirm-off")
    assert rc == 2 and "Duplicate output destination" in text, text[-3000:]
    assert _snapshot(root) == before


@needs_tools
@pytest.mark.parametrize("mode", ["3", "4"])
def test_f3_b1_modes_3_and_4_never_leave_a_photo_out(tmp_path, mode):
    """Nothing is ever sent in modes 3 and 4: a TIFF of another photo in the
    JXL folder is converted as on v2.31.2-dev2, never left out."""
    root = tmp_path / HOSTILE
    folder = root / "shoot_TIFF"
    _tiff(folder / NAME, seed=1)
    jdir = folder / "JXL_16bits" if mode == "3" else root / "shoot_JXL"
    _tiff(jdir / NAME, seed=2)                    # another photo of that name
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", root, "--mode", mode, "--summary-json")
    assert "Left out:" not in text, text[-3000:]
    assert len([p for p in root.rglob("*.jxl")]) == 2, text[-3000:]


@needs_tools
@pytest.mark.parametrize("mode", ["2", "5", "6"])
def test_f3_b1_the_owners_case_with_a_delete_never_ends_in_exit_1(tmp_path, mode):
    """v1 sent (B), v2 and v3 saved again (left out), v4 perfect: converted
    and its source deleted; later deleting runs leave the old copy out (fix
    pass 4: decided at each run -- its photo is gone and the JXL holds
    another version of it): exit 0, never refused, never changed."""
    root = tmp_path / HOSTILE
    sub = root / "_EXPORT" / "TIFF16" if mode == "6" else root / "shoot" / "TIFF"
    out_args = [root / "out"] if mode == "2" else []
    args = [root, *out_args, "--mode", mode, "--on-imperfect", "complete", "--sync",
            "--summary-json"]
    _tiff(sub / "a.tif", extratags=_LAYERS, seed=2)
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *args)
    assert rc == 0, text[-3000:]
    sent = [p for p in root.rglob("a.tif") if p.parent != sub]
    assert len(sent) == 1, sent
    old = _md5(sent[0])
    for seed in (3, 4):
        time.sleep(1.1)
        _tiff(sub / "a.tif", extratags=_LAYERS, seed=seed)
        rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *args)
        assert rc == 0 and "an older original" in text, text[-3000:]
    time.sleep(1.1)
    _tiff(sub / "a.tif", seed=5)                  # v4: no layers, a perfect JXL
    for i in range(3):
        rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *args, "--delete-source",
                        "--delete-confirm-off")
        assert rc == 0 and "REFUSING" not in text, text[-3000:]
        assert _md5(sent[0]) == old
        if i:                                     # v4 was archived and deleted
            assert "no longer there" in text, text[-3000:]
    assert not (sub / "a.tif").exists()           # v4 archived and deleted
    # Fix pass 4: the ledger keeps no state (no "superseded" column) and
    # names the photo relative to its own folder (m3).
    ledger = (sent[0].parent / _LEDGER).read_text(encoding="utf-8").splitlines()
    line = [ln for ln in ledger if ln.startswith("a.tif | ")]
    assert len(line) == 1 and len(line[0].split(" | ")) == 5, ledger
    assert not os.path.isabs(line[0].split(" | ")[4]), ledger


@needs_tools
def test_f3_b1_a_lost_ledger_means_nothing_was_sent(tmp_path):
    root = tmp_path / HOSTILE
    sub = root / "_EXPORT" / "TIFF16"
    _tiff(sub / "layers [1] 50%off.tif", extratags=_LAYERS, seed=2)
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", root, "--mode", "6", "--on-imperfect",
                    "complete")
    dst = root / "_EXPORT" / "16B_JXL"
    assert rc == 0 and (dst / "layers [1] 50%off.tif").exists()
    time.sleep(1.1)
    _tiff(sub / "layers [1] 50%off.tif", extratags=_LAYERS, seed=3)
    (dst / _LEDGER).unlink()
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", root, "--mode", "6", "--on-imperfect",
                    "complete")
    assert rc == 2 and "Duplicate output destination" in text, text[-3000:]


# B2: the transcoder's F2 and C3 keep their classes.
def _cmyk_jpeg(path):
    from PIL import Image
    path.parent.mkdir(parents=True, exist_ok=True)
    a = np.zeros((32, 48, 4), np.uint8)
    a[..., 0] = 40
    a[..., 3] = 90
    Image.fromarray(a, "CMYK").save(path, quality=90)
    return path


def _arith_jpeg(path, tmp):
    from PIL import Image
    plain = tmp / "plain.jpg"
    Image.new("RGB", (48, 32), (90, 120, 30)).save(plain, quality=90)
    path.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["magick", str(plain), "-define", "jpeg:arithmetic-coding=true",
                        str(path)], capture_output=True)
    if r.returncode != 0 or not path.exists():
        pytest.skip("no ImageMagick with arithmetic coding")
    return path


@needs_tools
@pytest.mark.parametrize("route", [[], ["--force-convert", "--distance", "1"]])
def test_f3_b2_cmyk_and_arithmetic_jpegs_are_not_supported_and_sent(tmp_path, route):
    root = tmp_path / HOSTILE
    src = root / "_EXPORT" / "JPEG"
    _cmyk_jpeg(src / "cmyk [1] 50%off.jpg")
    _arith_jpeg(src / "arith [1].jpg", tmp_path)
    rc, text = _run(tmp_path, "jxl_jpeg_transcoder.py", root, "--mode", "6", *route,
                    "--on-imperfect", "complete", "--summary-json")
    s = _summary(text)
    by = {Path(e["file"]).name: e for e in s["not_perfect"]}
    for n in ("cmyk [1] 50%off.jpg", "arith [1].jpg"):
        if n not in by:
            continue                              # this cjxl reads it: nothing to say
        assert by[n]["class"] == "unsupported", by[n]
        assert (root / "_EXPORT" / "JXL_jpeg" / n).exists(), by[n]
    assert by, s


def test_f3_b2_metadata_partial_and_the_jpeg_header_reader():
    trn = _load("jxl_jpeg_transcoder")
    com = trn._common
    trn._reset_not_perfect()
    e = com._NPFailure(com.NP_UNEXPECTED, "METADATA PARTIAL: the JPEG's EXIF (31 tags) did "
                                          "not reach the JXL")
    trn._note_failure_class(Path(HOSTILE) / "damaged unsupported.jpg", e)
    assert [x["class"] for x in com._np_entries(trn._G)] == [com.NP_UNEXPECTED]
    trn._reset_not_perfect()
    # The transcoder raises it with its class (no word reading).
    import inspect
    assert "_NPFailure(NP_UNEXPECTED" in inspect.getsource(trn)


def test_f3_b2_the_header_reader_on_real_files(tmp_path):
    trn = _load("jxl_jpeg_transcoder")
    assert trn._jpeg_unsupported_kind(_cmyk_jpeg(tmp_path / "c.jpg"))
    from PIL import Image
    Image.new("RGB", (8, 8)).save(tmp_path / "p.jpg")
    assert trn._jpeg_unsupported_kind(tmp_path / "p.jpg") is None
    if shutil.which("magick"):
        assert "arithmetic" in (trn._jpeg_unsupported_kind(_arith_jpeg(tmp_path / "a.jpg",
                                                                       tmp_path)) or "")


# B3: the metadata gate's class is the verdict's, never its words.
def test_f3_b3_the_metadata_gate_class_is_never_read_from_the_name(monkeypatch):
    enc = _load("jxl_tiff_encoder")
    monkeypatch.setattr(enc, "_metadata_keep_reason", lambda k: None)
    monkeypatch.setattr(enc, "STRIP_METADATA", False)
    monkeypatch.setattr(enc, "_metadata_judge",
                        lambda *a, **k: ("left out", "EXIF source unread"))
    r = [((str(Path(HOSTILE) / "an unexpected visitor.tif"), 0), "skipped",
          str(Path(HOSTILE) / "out" / "an unexpected visitor.jxl"))]
    why = enc._metadata_gate_why(r[0][0][0], r)
    assert "unexpected" in why and enc._metadata_gate_class(why) == enc.NP_METADATA
    monkeypatch.setattr(enc, "_metadata_judge", lambda *a, **k: ("unexpected", "x"))
    why = enc._metadata_gate_why(r[0][0][0], r)
    assert enc._metadata_gate_class(why) == enc.NP_UNEXPECTED
    monkeypatch.setattr(enc, "_metadata_keep_reason", lambda k: "the unexpected thing")
    assert enc._metadata_gate_class(enc._metadata_gate_why(r[0][0][0], r)) == enc.NP_METADATA


# m1: a source that cannot be read is the environment, never "damaged".
def test_f3_m1_a_read_error_is_the_environment(tmp_path):
    enc = _load("jxl_tiff_encoder")
    com = enc._common
    d = tmp_path / HOSTILE / "a folder.tif"
    d.mkdir(parents=True)                         # opening it for reading fails
    why = com._tiff_structure_problem(d)
    assert why.startswith(com.READ_ERROR_PREFIX), why
    enc._reset_not_perfect()
    got = com._np_entries(enc._G, unreadable=[(str(d), why)])
    assert [e["class"] for e in got] == [com.NP_ENVIRONMENT]
    enc._reset_not_perfect()


# ============================================================ fix pass 4
# B1, B3: option 2 keeps no state; each run decides from the ledger's line
# and the files as they are then.
_DEL = ["--delete-source", "--delete-confirm-off"]


def _ledger_as_a_kill_left_it(folder):
    """What fix pass 3 left when a deleting run died after its gate (before
    its end-of-run flush): the older original's line NOT marked superseded
    (its sixth column 0). A ledger of fix pass 4 has no such column: this
    changes nothing there."""
    p = Path(folder) / _LEDGER
    out = []
    for ln in p.read_text(encoding="utf-8").splitlines():
        parts = ln.split(" | ")
        if not ln.startswith("#") and len(parts) == 6:
            parts[5] = "0"
        out.append(" | ".join(parts))
    p.write_bytes(("\r\n".join(out) + "\r\n").encode("utf-8"))


def _entries_of(summary, path):
    return [e for e in summary["not_perfect"]
            if os.path.normcase(os.path.abspath(e["file"])) == os.path.normcase(str(path))]


def _layout(root, mode):
    sub = root / "_EXPORT" / "TIFF16" if mode == "6" else root / "shoot" / "TIFF"
    out_args = [root / "JXL"] if mode == "2" else []
    return sub, [root, *out_args, "--mode", mode, "--summary-json"]


@needs_tools
@pytest.mark.parametrize("mode", ["2", "5", "6"])
def test_f4_b1_a_deleting_run_killed_after_its_gate_never_leaves_exit_1(tmp_path, mode):
    """B1 of the fix-pass-3 check: v1 (layers) sent; v2 (perfect) saved; a
    deleting run archives and deletes v2 and dies before its end (the
    ledger as such a kill left it on fix pass 3). Every later run, deleting
    or not: exit 0, nothing refused, the old copy left out (listed H, also
    in its folder's list file: m1) and never changed."""
    root = tmp_path / HOSTILE
    sub, base = _layout(root, mode)
    _tiff(sub / NAME, extratags=_LAYERS, seed=2)
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *base, "--on-imperfect", "complete")
    assert rc == 0, text[-3000:]
    sent = [p for p in root.rglob("*.tif") if p.name == NAME and p.parent != sub]
    assert len(sent) == 1, sent
    old = _md5(sent[0])
    time.sleep(1.1)
    _tiff(sub / NAME, seed=5)                         # v2: a perfect JXL
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *base, "--on-imperfect", "complete",
                    *_DEL)
    assert rc == 0 and not (sub / NAME).exists(), text[-3000:]
    _ledger_as_a_kill_left_it(sent[0].parent)
    for extra in (["--on-imperfect", "complete", "--sync", *_DEL],
                  ["--on-imperfect", "complete", "--sync", *_DEL], ["--sync"]):
        rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *base, *extra)
        assert rc == 0 and "REFUSING" not in text, text[-3000:]
        assert _md5(sent[0]) == old
        mine = _entries_of(_summary(text), sent[0])
        assert mine and {e["class"] for e in mine} == {"safety_gate"}, mine
        assert "no longer there" in mine[0]["reason"] and "delete it" not in mine[0]["reason"]
        assert "SKIP (sync" not in "\n".join(ln for ln in text.splitlines()
                                              if sent[0].name in ln)
        lst = (sent[0].parent / "jxlphoto_not_perfect.txt").read_text(encoding="utf-8")
        assert any(ln.startswith("safety_gate | ") and sent[0].name in ln
                   for ln in lst.splitlines()), lst


@needs_tools
def test_f4_b1_a_real_kill_after_the_gate_deleted_the_new_version(tmp_path):
    """The same with a real taskkill /F the moment the gate has deleted v2's
    TIFF (40 other photos after it keep the gate busy)."""
    root = tmp_path / HOSTILE
    sub, base = _layout(root, "6")
    _tiff(sub / NAME, extratags=_LAYERS, seed=2)
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *base, "--on-imperfect", "complete")
    assert rc == 0, text[-3000:]
    sent = root / "_EXPORT" / "16B_JXL" / NAME
    old = _md5(sent)
    for i in range(40):
        _tiff(sub / f"zz_other_{i:02d}.tif", seed=100 + i)
    time.sleep(1.1)
    _tiff(sub / NAME, seed=5)
    p = subprocess.Popen([sys.executable, str(SCRIPTS / "jxl_tiff_encoder.py"),
                          *[str(a) for a in base], "--on-imperfect", "complete", *_DEL],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         stdin=subprocess.DEVNULL, env=_env(tmp_path))
    killed = False
    deadline = time.monotonic() + 900
    while p.poll() is None and time.monotonic() < deadline:
        if not (sub / NAME).exists():
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
            killed = True
            break
        time.sleep(0.005)
    p.wait(60)
    assert killed and not (sub / NAME).exists()
    for _ in range(2):
        rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *base, "--on-imperfect", "complete",
                        "--sync", *_DEL)
        assert rc == 0 and "REFUSING" not in text, text[-3000:]
        assert _md5(sent) == old


def _cmyk_v(path, v):
    path.parent.mkdir(parents=True, exist_ok=True)
    y, x = np.mgrid[0:32, 0:48]
    img = (np.stack([x * 3, y * 4, x + y, x * 0 + 10 * v], -1) % 256).astype(np.uint8)
    tifffile.imwrite(path, img, photometric="separated", metadata=None)


@needs_tools
@pytest.mark.parametrize("kind", ["B", "F"])
def test_f4_b3_a_photo_put_back_makes_the_copy_its_copy_again(tmp_path, kind):
    """B3 of the fix-pass-3 check: v1 sent, v2 saved (v1 left out), the
    source put back to v1's bytes, a deleting run (the source moves onto its
    copy), then more runs. The copy is never called an older original once
    the photo has its bytes again, and when it is the only copy it is a
    photo of the run with its own class -- never left out."""
    root = tmp_path / HOSTILE
    src = root / "_EXPORT" / "TIFF16" / NAME
    dest = root / "_EXPORT" / "16B_JXL" / NAME
    base = [root, "--mode", "6", "--summary-json"]

    def write(v):
        if kind == "B":
            _tiff(src, extratags=_LAYERS, seed=v)
        else:
            _cmyk_v(src, v)

    write(1)
    v1 = _md5(src)
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *base, "--on-imperfect", "complete")
    assert dest.exists() and _md5(dest) == v1, text[-3000:]
    time.sleep(1.1)
    write(2)
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *base, "--on-imperfect", "complete")
    assert "an older original" in text, text[-3000:]
    time.sleep(1.1)
    shutil.copyfile(dest, src)                        # put back (a restore)
    steps = [["--on-imperfect", "complete", *_DEL], ["--sync"],
             ["--on-imperfect", "complete", "--sync", *_DEL]]
    for i, extra in enumerate(steps):
        rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *base, *extra)
        for words in ("an older original", "another version", "REFUSING"):
            assert words not in text, (i, text[-3000:])
        assert [p for p in root.rglob("*.tif") if _md5(p) == v1], i
        if i == 0:
            continue
        assert not src.exists() and dest.exists() and _md5(dest) == v1
        mine = _entries_of(_summary(text), dest)
        if kind == "F":
            # The only copy, no JXL: a photo of the run, its own class.
            assert [e["class"] for e in mine] == ["unsupported"], (i, mine)
        else:
            # Its JXL was made from it: left out, never "delete it".
            assert [e["class"] for e in mine] == ["safety_gate"], (i, mine)
            assert "was made from it" in mine[0]["reason"], mine
            assert "delete" not in mine[0]["reason"], mine


@needs_tools
def test_f4_b1_a_recorded_copy_whose_photo_is_gone_is_never_skipped_silently(tmp_path):
    """The photo deleted by hand after its original was sent: with no JXL
    (a CMYK TIFF) the copy is the only one and a photo of the run, tried
    again every run; with a JXL made from it (a layered TIFF) it is left
    out with a WARNING that names it and its JXL -- a deleting run never
    refuses it (fix pass 3: exit 1 at every deleting run). Never changed,
    never deleted, never "delete it"."""
    root = tmp_path / HOSTILE
    sub = root / "_EXPORT" / "TIFF16"
    dst = root / "_EXPORT" / "16B_JXL"
    _cmyk_v(sub / "cmyk [1].tif", 3)
    _tiff(sub / "layers [1].tif", extratags=_LAYERS, seed=4)
    base = [root, "--mode", "6", "--summary-json"]
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *base, "--on-imperfect", "complete")
    assert (dst / "cmyk [1].tif").exists() and (dst / "layers [1].tif").exists(), text[-3000:]
    (sub / "cmyk [1].tif").unlink()
    (sub / "layers [1].tif").unlink()
    h = {n: _md5(dst / n) for n in ("cmyk [1].tif", "layers [1].tif")}
    for extra in (["--on-imperfect", "complete", "--sync", *_DEL], ["--sync"], []):
        rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *base, *extra)
        assert "REFUSING" not in text, text[-3000:]
        s = _summary(text)
        assert {e["class"] for e in _entries_of(s, dst / "cmyk [1].tif")} == {"unsupported"}
        lay = _entries_of(s, dst / "layers [1].tif")
        assert [e["class"] for e in lay] == ["safety_gate"], lay
        assert "was made from it" in lay[0]["reason"] and "delete" not in lay[0]["reason"]
        assert {n: _md5(dst / n) for n in h} == h


@needs_tools
def test_f4_m6_a_restored_earlier_version_is_never_called_the_older_one(tmp_path):
    """m6 of the fix-pass-3 check: a deleting run MOVED v2 into the JXL's
    folder; the user restores v1 (older date) at the source. The moved v2
    is "another version", never "an older original ... delete it"."""
    root = tmp_path / HOSTILE
    src = root / "_EXPORT" / "TIFF16" / NAME
    dest = root / "_EXPORT" / "16B_JXL" / NAME
    base = [root, "--mode", "6", "--summary-json"]
    _tiff(src, extratags=_LAYERS, seed=1)
    v1 = src.read_bytes()
    old = time.time() - 7200
    _tiff(src, extratags=_LAYERS, seed=2)
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *base, "--on-imperfect", "complete", *_DEL)
    assert not src.exists() and dest.exists(), text[-3000:]
    v2 = _md5(dest)
    src.write_bytes(v1)
    os.utime(src, (old, old))
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *base, "--on-imperfect", "complete")
    assert "another version" in text and "an older original" not in text, text[-3000:]
    assert _md5(dest) == v2 and src.read_bytes() == v1


def test_f4_m2_the_plan_needs_the_recorded_photo(tmp_path):
    """m2 of the fix-pass-3 check: the wizard's plan (no reads) leaves out a
    recorded file only for the photo the ledger names, as the run does; a
    file recorded from another photo stays (the run stops on it too)."""
    enc = _load("jxl_tiff_encoder")
    com, g = enc._common, _g(enc)
    a = tmp_path / HOSTILE / "TIFF16" / NAME
    a.parent.mkdir(parents=True)
    a.write_bytes(b"p" * 500)
    out = tmp_path / HOSTILE / "16B_JXL" / NAME
    out.parent.mkdir()
    out.write_bytes(b"p" * 500)
    where = lambda s_: out.with_suffix(".jxl")
    _record(com, out, tmp_path / "another photo.tif")
    assert com._drop_sent_originals(g, [a, out], where, read=False) == [a, out]
    assert com._drop_sent_originals(g, [a, out], where) == [a, out]
    _record(com, out, a)
    assert com._drop_sent_originals(g, [a, out], where, read=False) == [a]
    assert com._drop_sent_originals(g, [a, out], where) == [a]


def test_f4_any_doubt_is_a_photo_of_the_run(tmp_path, monkeypatch):
    """A recorded file whose photo cannot be looked at, whose JXL's marks
    cannot be read, or that is the photo under another name: never left
    out (v2.31.2-dev2's behaviour)."""
    enc = _load("jxl_tiff_encoder")
    com, g = enc._common, _g(enc)
    a = tmp_path / HOSTILE / "TIFF16" / NAME
    a.parent.mkdir(parents=True)
    a.write_bytes(b"new" * 200)
    out = tmp_path / HOSTILE / "16B_JXL" / NAME
    out.parent.mkdir()
    out.write_bytes(b"old" * 200)
    jxl = out.with_suffix(".jxl")
    where = lambda s_: jxl
    _record(com, out, a)
    assert com._drop_sent_originals(g, [a, out], where) == [a]          # other bytes
    real = com._path_state
    monkeypatch.setattr(com, "_path_state",
                        lambda p: com.PATH_UNREADABLE if Path(str(p)) == a else real(p))
    assert com._drop_sent_originals(g, [a, out], where) == [a, out]
    monkeypatch.setattr(com, "_path_state", real)
    a.unlink()                                       # the photo gone
    assert com._drop_sent_originals(g, [out], where) == [out]           # no JXL
    jxl.write_bytes(b"\x00\x00\x00\x0cJXL \r\n\x87\n" + b"\x00\x00\x00\x05xml ")  # cut box
    assert com._drop_sent_originals(g, [out], where) == [out]           # marks unread


def test_f4_m3_m4_the_ledger_is_relative_and_never_another_programs(tmp_path):
    enc = _load("jxl_tiff_encoder")
    com = enc._common
    a = tmp_path / HOSTILE / "TIFF16" / NAME
    a.parent.mkdir(parents=True)
    a.write_bytes(b"x" * 10)
    d = tmp_path / HOSTILE / "16B_JXL"
    d.mkdir()
    (d / NAME).write_bytes(b"x" * 10)
    _record(com, d / NAME, a)
    line = (d / _LEDGER).read_text(encoding="utf-8").splitlines()[2]
    assert line.split(" | ")[4] == os.path.join("..", "TIFF16", NAME), line
    moved = tmp_path / "moved [2] 50%" / HOSTILE
    shutil.copytree(tmp_path / HOSTILE, moved)
    assert com._ledger_entry_of(moved / "16B_JXL" / NAME)["source"] == \
        os.path.normpath(str(moved / "TIFF16" / NAME))
    # m4: another program's file of that name is never written over.
    f = tmp_path / "other" / _LEDGER
    f.parent.mkdir()
    f.write_text("my own notes\n", encoding="utf-8")
    (f.parent / "x.tif").write_bytes(b"x")
    with pytest.raises(OSError):
        _record(com, f.parent / "x.tif", a)
    assert f.read_text(encoding="utf-8") == "my own notes\n"


@needs_tools
def test_f4_m3_a_copied_tree_keeps_its_records(tmp_path):
    """m3: the whole tree copied to another folder, then the photo saved
    again there: its old copy is an older original (no duplicate stop)."""
    root = tmp_path / HOSTILE
    sub = root / "_EXPORT" / "TIFF16"
    _tiff(sub / NAME, extratags=_LAYERS, seed=2)
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", root, "--mode", "6", "--on-imperfect",
                    "complete")
    assert rc == 0, text[-3000:]
    other = tmp_path / "archive drive [2]" / HOSTILE
    shutil.copytree(root, other)
    time.sleep(1.1)
    _tiff(other / "_EXPORT" / "TIFF16" / NAME, extratags=_LAYERS, seed=3)
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", other, "--mode", "6", "--on-imperfect",
                    "complete")
    # The copied JXL names the first tree's path: the overwrite guard then
    # refuses the new version as for any copied tree (v2.31.2-dev2, exit
    # 1); never the duplicate stop on the old copy (exit 2).
    assert rc != 2 and "Duplicate output destination" not in text, text[-3000:]
    assert "an older original" in text


@needs_tools
def test_f4_m4_a_foreign_ledger_sends_nothing_into_its_folder(tmp_path):
    root = tmp_path / HOSTILE
    sub = root / "_EXPORT" / "TIFF16"
    _tiff(sub / NAME, extratags=_LAYERS, seed=2)
    dst = root / "_EXPORT" / "16B_JXL"
    dst.mkdir(parents=True)
    (dst / _LEDGER).write_text("my own notes\n", encoding="utf-8")
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", root, "--mode", "6", "--on-imperfect",
                    "complete", "--summary-json")
    assert (dst / _LEDGER).read_text(encoding="utf-8") == "my own notes\n"
    assert not (dst / NAME).exists() and (sub / NAME).exists(), text[-3000:]
    assert _summary(text)["originals_not_sent"] == 1


def test_f4_m5_two_runs_at_once_never_lose_a_line(tmp_path):
    """m5: two processes record 60 originals each into one folder at the
    same time: every line is there and no write failed."""
    d = tmp_path / HOSTILE / "16B_JXL"
    d.mkdir(parents=True)
    for i in range(120):
        (d / f"p{i:03d} [1].tif").write_bytes(b"x")
    code = (
        "import sys, os\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "import jxl_photo_common as c\n"
        "d, first = sys.argv[2], int(sys.argv[3])\n"
        "bad = 0\n"
        "for i in range(first, first + 60):\n"
        "    n = f'p{i:03d} [1].tif'\n"
        "    try:\n"
        "        c._ledger_update(d, n, entry={'name': n, 'size': 1, 'md5': 'x' * 32,\n"
        "                         'how': 'copied', 'source': os.path.join(d, '..', n)})\n"
        "    except OSError as e:\n"
        "        bad += 1\n"
        "print(bad)\n")
    script = tmp_path / "w.py"
    script.write_text(code, encoding="utf-8")
    ps = [subprocess.Popen([sys.executable, str(script), str(SCRIPTS), str(d), str(k)],
                           stdout=subprocess.PIPE, text=True, env=_env(tmp_path))
          for k in (0, 60)]
    outs = [p.communicate(timeout=300)[0].strip() for p in ps]
    assert outs == ["0", "0"], outs
    names = {ln.split(" | ")[0] for ln in
             (d / _LEDGER).read_text(encoding="utf-8").splitlines()[2:]}
    assert len(names) == 120
    assert not (d / (_LEDGER + ".lock")).exists()


# B2: the JPEG's frame header wherever it is, and 4:1:1.
def _big_app2_cmyk(path, size):
    """A CMYK JPEG with `size` bytes of APP2 before its frame header (as a
    print profile puts them: ISOcoated_v2_eci is 1.8 MB)."""
    from PIL import Image
    path.parent.mkdir(parents=True, exist_ok=True)
    a = np.random.default_rng(1).integers(0, 255, (32, 48, 4)).astype("uint8")
    Image.fromarray(a, "CMYK").save(path, quality=90)
    data = path.read_bytes()
    pad = b""
    while len(pad) < size:
        pad += b"\xff\xe2" + (65000).to_bytes(2, "big") + b"PADDING\x00" + b"\x00" * 64990
    path.write_bytes(data[:2] + pad + data[2:])
    return path


def test_f4_b2_the_frame_header_past_the_first_mib(tmp_path):
    trn = _load("jxl_jpeg_transcoder")
    assert "CMYK" in (trn._jpeg_unsupported_kind(_big_app2_cmyk(tmp_path / "c.jpg",
                                                                3 << 20)) or "")
    from PIL import Image
    Image.fromarray(np.random.default_rng(2).integers(0, 255, (32, 48, 3)).astype("uint8"),
                    "RGB").save(tmp_path / "p.jpg", quality=90)
    data = (tmp_path / "p.jpg").read_bytes()
    pad = b"\xff\xe1" + (65000).to_bytes(2, "big") + b"\x00" * 64998
    (tmp_path / "big.jpg").write_bytes(data[:2] + pad * 30 + data[2:])
    assert trn._jpeg_unsupported_kind(tmp_path / "big.jpg") is None
    (tmp_path / "cut.jpg").write_bytes(data[:2] + pad * 30)       # no frame
    assert trn._jpeg_unsupported_kind(tmp_path / "cut.jpg") is None
    if shutil.which("magick"):
        for sf, bad in (("4x1", True), ("3x1", True), ("2x2", False), ("2x1", False),
                        ("1x2", False), ("1x1", False)):
            p = tmp_path / f"s{sf}.jpg"
            subprocess.run(["magick", str(tmp_path / "p.jpg"), "-sampling-factor", sf,
                            str(p)], check=True, capture_output=True)
            kind = trn._jpeg_unsupported_kind(p)
            assert bool(kind) == bad and (not bad or "sampling" in kind), (sf, kind)


@needs_tools
def test_f4_b2_a_print_profile_big_xmp_and_4_1_1_are_not_supported_and_sent(tmp_path):
    """The transcoder's default route, --on-imperfect complete: a CMYK JPEG
    with 2.5 MB before its frame header (a real print profile when this PC
    has one), an arithmetic JPEG behind 1.3 MB of XMP, a 4:1:1 JPEG: each
    "unsupported" and sent."""
    from PIL import Image
    root = tmp_path / HOSTILE
    src = root / "_EXPORT" / "JPEG"
    src.mkdir(parents=True)
    a = np.random.default_rng(1).integers(0, 255, (32, 48, 4)).astype("uint8")
    prof = Path(r"C:\Windows\System32\spool\drivers\color\ISOcoated_v2_eci.icc")
    names = ["cmyk big [1].jpg"]
    if prof.is_file():
        Image.fromarray(a, "CMYK").save(src / "cmyk big [1].jpg", quality=90,
                                         icc_profile=prof.read_bytes())
    else:
        _big_app2_cmyk(src / "cmyk big [1].jpg", 5 << 19)
    if shutil.which("magick"):
        arith = _arith_jpeg(tmp_path / "arith.jpg", tmp_path)
        data = arith.read_bytes()
        pad = b"".join(b"\xff\xe1" + (65000).to_bytes(2, "big")
                       + b"http://ns.adobe.com/xmp/extension/\x00" + b" " * (65000 - 37)
                       for _ in range(20))
        (src / "arith xmp 50%.jpg").write_bytes(data[:2] + pad + data[2:])
        Image.fromarray(a[..., :3], "RGB").save(tmp_path / "plain.jpg", quality=90)
        subprocess.run(["magick", str(tmp_path / "plain.jpg"), "-sampling-factor", "4x1",
                        str(src / "s411 [1].jpg")], check=True, capture_output=True)
        names += ["arith xmp 50%.jpg", "s411 [1].jpg"]
    rc, text = _run(tmp_path, "jxl_jpeg_transcoder.py", root, "--mode", "6",
                    "--on-imperfect", "complete", "--summary-json")
    by = {Path(e["file"]).name: e for e in _summary(text)["not_perfect"]}
    for n in names:
        assert by[n]["class"] == "unsupported", (n, by.get(n), text[-3000:])
        assert (root / "_EXPORT" / "JXL_jpeg" / n).exists(), n


@needs_tools
def test_f4_a_moved_original_never_ends_a_later_deleting_run_in_exit_1(tmp_path):
    """Found in fix pass 4: a deleting `complete` run MOVES a layered TIFF
    beside its JXL; every later deleting run then refused it (the overwrite
    guard: its JXL names the old place) and ended in exit 1. It is left out
    with a WARNING that names its JXL, and never changed."""
    root = tmp_path / HOSTILE
    sub = root / "_EXPORT" / "TIFF16"
    _tiff(sub / NAME, extratags=_LAYERS, seed=2)
    h = _md5(sub / NAME)
    base = [root, "--mode", "6", "--on-imperfect", "complete", *_DEL, "--summary-json"]
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *base)
    moved = root / "_EXPORT" / "16B_JXL" / NAME
    assert rc == 0 and moved.exists() and not (sub / NAME).exists(), text[-3000:]
    for _ in range(2):
        rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *base, "--sync")
        assert rc == 0 and "REFUSING" not in text, text[-3000:]
        assert "was made from it" in text and _md5(moved) == h

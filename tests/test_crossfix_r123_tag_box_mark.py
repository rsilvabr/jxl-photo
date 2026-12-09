"""Round 123, after the checker (B-1, M-1, M-2, N-5): the mark of the tag box.

The encoder writes `jxlphoto-tagbox:<sha256 of the box's records>` into
dc:Relation with the tag box (U-17). Every gate that deletes or replaces a
JXL holds the box against it (_tagbox_mark_problem / _tagbox_state, common):
a mark whose box is gone or emptied, a box without its mark, a box whose
records are not the ones the mark names (altered with its own digest made
again), a mark altered -- each keeps the source:

- the encoder's --delete-skipped keeps the TIFF;
- the decoder's decode is the group's error, the JXL kept (M-2);
- the transcoder's JXL -> 16-bit PNG keeps a JXL with a tag box at all: a PNG
  cannot hold those tags (B-1: before, the master was deleted);
- the recompressor's re-encode, in place or with --delete-source, is the
  file's error when its tag box or mark is not the source's (M-1: a carry
  sabotaged in the process replaced or deleted the master);
- the metadata verifier says it (group "tag box").

`exiftool -all=` takes the box AND the whole XMP (the mark with it): the
stripped master holds none of those tags any more, so the encoder's gate,
which still has the TIFF, keeps it; a decoder or an export deletes nothing
the file still had (see the coder report).

REAL cjxl, djxl, exiftool, on the owner's real Photoshop TIFF (a copy, in a
hostile folder); skipped when E:\\TESTE is not present.
"""
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("JXLPHOTO_SCRIPTS_UNDER_TEST") or REPO)
HOSTILE = "写真 [r123 mark] 100%off %d (2)"
REAL = Path(r"E:\TESTE\TIFF_scans_varied\rgb16_photoshop_noicc__000015990010.tif")
_TOOLS = ("cjxl", "djxl", "exiftool")
pytestmark = [
    pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                       reason=f"needs {', '.join(_TOOLS)} on PATH"),
    pytest.mark.skipif(not REAL.is_file(), reason=f"{REAL} not present"),
]
PLANTS = ("box_removed", "box_emptied", "box_altered", "mark_removed", "mark_altered")
_MODS = {}


def _common():
    """The helpers that plant and read: this checkout's (a pre-fix proof runs
    the scripts of another commit, SCRIPTS, against the same plants)."""
    if "c" not in _MODS:
        sys.path.insert(0, str(REPO))
        try:
            spec = importlib.util.spec_from_file_location(
                "r123mark_common", str(REPO / "jxl_photo_common.py"))
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
        finally:
            sys.path.remove(str(REPO))
        _MODS["c"] = m
    return _MODS["c"]


def _env(tmp):
    (tmp / "appdata").mkdir(exist_ok=True)
    return {**os.environ, "JXLPHOTO_LOG_DIR": str(tmp / "logs"), "JXLPHOTO_SETTINGS": "",
            "JXLPHOTO_JXL_THUMB": "0", "JXLPHOTO_NO_UPDATE_CHECK": "1",
            "APPDATA": str(tmp / "appdata")}


def _run(tmp, script, *args, launcher=None):
    cmd = [sys.executable, str(launcher)] if launcher else [sys.executable,
                                                           str(SCRIPTS / script)]
    r = subprocess.run(cmd + [str(a) for a in args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=900, env=_env(tmp),
                       stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def _argfile_path():
    # The argfile's own path is on exiftool's command line, read in the ANSI
    # code page: an ASCII folder of its own (the files it names are UTF-8).
    import tempfile
    fd, p = tempfile.mkstemp(suffix=".args")
    os.close(fd)
    return Path(p)


def _exiftool(*args):
    argfile = _argfile_path()
    argfile.write_text("\n".join(["-charset", "filename=utf8", "-overwrite_original",
                                  *map(str, args)]) + "\n", encoding="utf-8")
    r = subprocess.run(["exiftool", "-@", str(argfile)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    argfile.unlink()
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


def _relation(jxl):
    import json
    argfile = _argfile_path()
    argfile.write_text("\n".join(["-charset", "filename=utf8", "-j", "-XMP-dc:Relation",
                                  str(jxl)]) + "\n", encoding="utf-8")
    r = subprocess.run(["exiftool", "-@", str(argfile)], capture_output=True)
    argfile.unlink()
    rel = json.loads(r.stdout.decode("utf-8"))[0].get("Relation", [])
    return [str(v) for v in (rel if isinstance(rel, list) else [rel])]


@pytest.fixture(scope="module")
def master(tmp_path_factory):
    """The real TIFF and its master, written once per worker."""
    tmp = tmp_path_factory.mktemp("r123mark")
    d = tmp / HOSTILE / "base"
    (d / "TIFF").mkdir(parents=True)
    tif = d / "TIFF" / REAL.name
    shutil.copy2(REAL, tif)
    rc, log = _run(tmp, "jxl_tiff_encoder.py", d / "TIFF", d / "JXL", "--distance", "0",
                   "--effort", "1", "--no-preflight")
    assert rc == 0, log[-3000:]
    jxl = d / "JXL" / (REAL.stem + ".jxl")
    return tmp, tif, jxl


def _case(tmp_path, master, plant, tiff=False):
    """A copy of the master (and of the TIFF when asked) in a case folder of
    its own, with `plant` done to the master."""
    _tmp, tif, jxl = master
    d = tmp_path / HOSTILE / plant
    (d / "JXL").mkdir(parents=True)
    j = d / "JXL" / jxl.name
    shutil.copy2(jxl, j)
    t = None
    if tiff:
        (d / "TIFF").mkdir()
        t = d / "TIFF" / tif.name
        shutil.copy2(tif, t)
    _plant(j, plant)
    return d, t, j


def _plant(j, plant):
    c = _common()
    if plant == "none":
        return
    recs = c._tagbox_records(j)
    mark = c._tagbox_mark(recs)
    if plant in ("mark_removed", "mark_altered"):
        extra = ([] if plant == "mark_removed"
                 else ["-XMP-dc:Relation+=" + c.TAGBOX_PREFIX + "0" * 64])
        _exiftool("-XMP-dc:Relation-=" + mark, *extra, j)
        assert (mark in _relation(j)) is False
        return
    if plant == "exiftool_all":
        _exiftool("-all=", j)
        return
    boxes = c._box_list(j.read_bytes())
    out = []
    for b in boxes:
        if b[0] == b"uuid" and bytes(b[2][:16]) == c.TAGBOX_UUID:
            if plant == "box_removed":
                continue
            new = [] if plant == "box_emptied" else [
                (code, typ, raw[:100] + bytes([raw[100] ^ 1]) + raw[101:], o)
                for code, typ, raw, o in recs]
            box = c._tagbox_bytes(new)
            b = (b"uuid", box[:8], memoryview(box)[8:])
        out.append(b)
    c._write_box_parts(j, out)
    assert c._tagbox_read(j) != recs


# ------------------------------------------------------------------ the master
def test_the_master_carries_the_mark_of_its_box(master):
    c = _common()
    _tmp, tif, jxl = master
    recs = c._tagbox_records(jxl)
    assert [code for code, *_ in recs] == [34377]
    assert c._tagbox_mark(recs) in _relation(jxl)
    assert c._tagbox_state(jxl, _relation(jxl)) is None


# ------------------------------------------------------------------ encoder (TIFF)
@pytest.mark.parametrize("plant", PLANTS + ("exiftool_all",))
def test_the_encoder_keeps_the_tiff_of_a_planted_master(tmp_path, master, plant):
    d, t, j = _case(tmp_path, master, plant, tiff=True)
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", d / "TIFF", d / "JXL", "--distance", "0",
                   "--effort", "1", "--no-preflight", "--delete-source", "--delete-skipped", "--provenance", "content",
                   "--delete-confirm-off")
    assert t.exists(), log[-3000:]
    flat = " ".join(log.split())
    if plant == "exiftool_all":
        # Nothing names this TIFF any more (its marks went with the XMP): the
        # overwrite guard refuses the file before any gate.
        assert "Sources DELETED: 0" in flat, log[-3000:]
    else:
        assert "KEEP source" in flat and "tag box" in flat, log[-3000:]


def test_the_encoder_deletes_the_tiff_of_an_untouched_master(tmp_path, master):
    d, t, j = _case(tmp_path, master, "none", tiff=True)
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", d / "TIFF", d / "JXL", "--distance", "0",
                   "--effort", "1", "--no-preflight", "--delete-source", "--delete-skipped", "--provenance", "content",
                   "--delete-confirm-off")
    assert rc == 0 and not t.exists(), log[-3000:]


# ------------------------------------------------------------------ decoder (JXL)
@pytest.mark.parametrize("plant", PLANTS)
def test_the_decoder_keeps_a_planted_master(tmp_path, master, plant):
    d, _t, j = _case(tmp_path, master, plant)
    rc, log = _run(tmp_path, "jxl_tiff_decoder.py", d / "JXL", d / "BACK", "--delete-source",
                   "--delete-confirm-off")
    assert j.exists(), log[-3000:]
    assert rc != 0, log[-3000:]
    assert any(l.startswith(tuple("0123456789")) and "ERROR" in l and "tag box" in l
               for l in log.splitlines()), log[-3000:]


def test_the_decoder_deletes_an_untouched_master_and_writes_the_block_back(tmp_path, master):
    _tmp, tif, _jxl = master
    d, _t, j = _case(tmp_path, master, "none")
    rc, log = _run(tmp_path, "jxl_tiff_decoder.py", d / "JXL", d / "BACK", "--delete-source",
                   "--delete-confirm-off")
    assert rc == 0 and not j.exists(), log[-3000:]
    c = _common()
    assert c._tagbox_problem(d / "BACK" / tif.name, 0, master[2]) is None


def test_a_stripped_master_holds_neither_box_nor_mark(tmp_path, master):
    """`exiftool -all=`: nothing of the tags is left in the file (so a delete
    of it loses nothing it still held); the encoder's gate above keeps the
    TIFF, the only place they still are."""
    c = _common()
    d, _t, j = _case(tmp_path, master, "exiftool_all")
    assert c._tagbox_read(j) is None and c._tagbox_marks(_relation(j)) == []


# ------------------------------------------------------------------ transcoder (B-1)
@pytest.mark.parametrize("plant", ("none", "box_removed", "mark_removed", "box_altered"))
def test_a_16_bit_png_export_never_deletes_a_master_with_a_tag_box(tmp_path, master, plant):
    d, _t, j = _case(tmp_path, master, plant)
    rc, log = _run(tmp_path, "jxl_jpeg_transcoder.py", d / "JXL", "--mode", "1", "--format",
                   "png", "--bit-depth", "16", "--from-jxl", "--delete-source",
                   "--delete-confirm-off")
    assert j.exists(), log[-3000:]
    flat = " ".join(log.split())
    if plant == "none":
        # A clean master: the export is written and its gate keeps the JXL.
        assert rc == 0, log[-3000:]
        assert ("KEEP (the JXL's tag box holds TIFF tags a PNG cannot hold" in flat
                ), log[-3000:]
    else:
        # Round 124: a planted box or mark disagrees with the source's own
        # mark -- the export's metadata check makes it the file's error (no
        # PNG, exit 1), before any gate.
        assert rc == 1, log[-3000:]
        assert ("metadata check: 1 unexpected difference(s) from the source (jxl->png): "
                "tag box src mark changed" in flat), log[-3000:]


# ------------------------------------------------------------------ recompressor (M-1)
_LAUNCHER = r'''
import importlib.util, sys
from pathlib import Path
scripts, how = sys.argv[1], sys.argv[2]
sys.path.insert(0, scripts)
spec = importlib.util.spec_from_file_location("jxl_recompressor",
                                              str(Path(scripts) / "jxl_recompressor.py"))
m = importlib.util.module_from_spec(spec)
sys.modules["jxl_recompressor"] = m
spec.loader.exec_module(m)
C = m._common
orig = C._carry_source_boxes

def sabotaged(g, src, dst, derivative=False):
    n = orig(g, src, dst, derivative)
    out = []
    for b in C._box_list(Path(dst).read_bytes()):
        if b[0] == b"uuid" and bytes(b[2][:16]) == C.TAGBOX_UUID:
            if how == "drop":
                continue
            if how == "flip":
                p = bytearray(bytes(b[2]))
                p[len(p) // 2] ^= 0xFF
                b = (b[0], b[1], memoryview(bytes(p)))
            elif how == "alter":
                recs = [(c, t, r[:-1] + bytes([r[-1] ^ 1]), o)
                        for c, t, r, o in C._tagbox_records(src)]
                box = C._tagbox_bytes(recs)
                b = (b"uuid", box[:8], memoryview(box)[8:])
        out.append(b)
    C._write_box_parts(Path(dst), out)
    return n

if how != "none":
    C._carry_source_boxes = sabotaged
sys.argv = ["jxl_recompressor.py"] + sys.argv[3:]
m.main()
'''


def _recompress(tmp_path, d, how, where):
    launcher = tmp_path / "launch_rec.py"
    launcher.write_text(_LAUNCHER, encoding="utf-8")
    common = ["--distance", "0.05", "--effort", "1", "--workers", "1", "--on-downgrade",
              "convert", "--on-regeneration", "convert", "--on-unknown", "convert",
              "--no-keep-smaller", "--delete-confirm-off", "--no-preflight"]
    if where == "inplace":
        args = [d / "JXL", "--mode", "8"] + common
    else:
        args = [d / "JXL", d / "SMALL", "--mode", "0", "--delete-source"] + common
    return _run(tmp_path, None, SCRIPTS, how, *args, launcher=launcher)


@pytest.mark.parametrize("where", ["inplace", "delete"])
@pytest.mark.parametrize("how", ["drop", "flip", "alter"])
def test_a_sabotaged_carry_never_replaces_nor_deletes_the_master(tmp_path, master, how,
                                                                 where):
    c = _common()
    d, _t, j = _case(tmp_path, master, "none")
    before = j.read_bytes()
    rc, log = _recompress(tmp_path, d, how, where)
    assert rc != 0, log[-3000:]
    assert j.exists() and j.read_bytes() == before, log[-3000:]
    assert "the tag box:" in " ".join(log.split()), log[-3000:]
    assert c._tagbox_state(j, _relation(j)) is None


@pytest.mark.parametrize("plant", PLANTS)
def test_the_recompressor_keeps_a_planted_master(tmp_path, master, plant):
    d, _t, j = _case(tmp_path, master, plant)
    before = j.read_bytes()
    rc, log = _recompress(tmp_path, d, "none", "delete")
    assert j.exists() and j.read_bytes() == before, log[-3000:]
    assert rc != 0, log[-3000:]


@pytest.mark.parametrize("where", ["inplace", "delete"])
def test_an_untouched_master_is_recompressed_with_its_box_and_mark(tmp_path, master, where):
    c = _common()
    d, _t, j = _case(tmp_path, master, "none")
    want = c._tagbox_records(j)
    rc, log = _recompress(tmp_path, d, "none", where)
    assert rc == 0, log[-3000:]
    new = j if where == "inplace" else d / "SMALL" / j.name
    assert c._tagbox_records(new) == want
    assert c._tagbox_state(new, _relation(new)) is None
    if where == "delete":
        assert not j.exists()


# ------------------------------------------------------------------ verifier
@pytest.mark.parametrize("plant", PLANTS)
def test_the_verifier_says_a_planted_box_or_mark(tmp_path, master, plant):
    sys.path.insert(0, str(SCRIPTS))
    try:
        spec = importlib.util.spec_from_file_location(
            "r123mark_rec", str(SCRIPTS / "jxl_recompressor.py"))
        rec = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rec)
    finally:
        sys.path.remove(str(SCRIPTS))
    _tmp, _tif, jxl = master
    d, _t, j = _case(tmp_path, master, plant)
    diffs = rec._common._metadata_diff(rec._G, str(jxl), str(j), "jxl->jxl", 0, 0)
    assert any(g == "tag box" for g, _k, _kind, _d in diffs), diffs
    assert rec._common._metadata_diff(rec._G, str(jxl), str(jxl), "jxl->jxl", 0, 0) == []

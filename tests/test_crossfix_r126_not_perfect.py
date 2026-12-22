"""Round 126 (2.31.2-dev2): the list of every photo that did not become a
perfect output, the distance floor only for the libjxl versions measured,
and the three minors of round 125's fix-pass check.

- One record per run (_note_not_perfect, common), ten classes; shown at the
  end of the run (WARNING), in --summary-json and a serve answer
  (`not_perfect`), in the wizard's summary, in a file of the destination
  folder (jxlphoto_not_perfect.txt), and for classes A and B as a mark in the
  JXL (jxlphoto-leftout:<picture|metadata>:<what>).
- The transcoder's lossy pixel check runs in every run; a JXL that fails it
  is set aside as <name>_jxlphoto-error.jxl (the encoder's #701).
- 3b: the floor is known only for libjxl 0.11 (0.01), 0.12 and 0.13 (0.05);
  any other version records the distance asked and is judged at 0.05.
- 3c: m1 (true advice per file), m2 (the banner; a record of an unknown
  writer judged cautiously), m3 (a guess said as a guess).

Hostile folder and file names; REAL cjxl, djxl and exiftool where a file is
written (skipped without them), and the owner's fixtures (JXLPHOTO_FIXTURES,
else E:\\TESTE; skipped without them). Each test that changes behaviour fails
against v2.31.2-dev1 (JXLPHOTO_SCRIPTS_UNDER_TEST=<a git archive of it>).
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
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
_MODS = {}


def _load(name):
    if name not in _MODS:
        sys.path.insert(0, str(SCRIPTS))
        try:
            spec = importlib.util.spec_from_file_location(f"r126_{name}",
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


def _np_of(summary):
    return {(Path(e["file"]).name, e["class"]) for e in summary.get("not_perfect", [])}


def _flat(text):
    return " ".join(str(text).split())


def _tiff(path, extratags=(), seed=1, pages=1):
    rng = np.random.default_rng(seed)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tifffile.TiffWriter(path) as w:
        for i in range(pages):
            img = (rng.random((48, 64, 3)) * 65535).astype(np.uint16)
            w.write(img, photometric="rgb", extratags=list(extratags), metadata=None)
    return path


def _relation(path):
    """dc:Relation of `path` (ExifTool through a UTF-8 argfile)."""
    import tempfile
    fd, argfile = tempfile.mkstemp(suffix=".args")
    os.close(fd)
    Path(argfile).write_text("\n".join(["-charset", "filename=utf8", "-j",
                                        "-XMP-dc:Relation", str(path)]) + "\n",
                             encoding="utf-8")
    r = subprocess.run(["exiftool", "-@", argfile], capture_output=True)
    os.unlink(argfile)
    v = json.loads(r.stdout.decode("utf-8"))[0].get("Relation", [])
    return [str(x) for x in (v if isinstance(v, list) else [v])]


def _copy_fixtures(dst, names, sub="JPEG_varied", rename=None):
    dst.mkdir(parents=True, exist_ok=True)
    for n in names:
        target = dst / ((rename or {}).get(n, n))
        shutil.copyfile(FIXTURES / sub / n, target)
        os.chmod(target, 0o666)
        if n == _LOW:
            # Round 130: that real scan reaches the floor of a far distance
            # now (18 dB); colour noise does not (11 dB at distance 15).
            import numpy as np
            from PIL import Image
            Image.fromarray(np.random.default_rng(7).integers(
                0, 256, (160, 200, 3), dtype=np.uint8)).save(target, quality=100, subsampling=0)
    return dst


_COM = "com_marker__wall14.jpg"
_GAIN = "mpo_pixel7a_gainmap_urniso__PXL_20250111_150408169~2.jpg"
_LOW = "orientation0_line__1655120621225.jpg"
_CUT = "truncated_512_bytes__Reveillon 31-12-2002 029.jpg"
_WEBP = "not_a_jpeg_webp__IMG_20220603_225205_612.jpg"


# ============================================================ the record (unit)
def test_the_record_keeps_one_entry_per_source_and_class_and_fills_the_output():
    enc = _load("jxl_tiff_encoder")
    enc._reset_not_perfect()
    src = Path(HOSTILE) / NAME
    enc._note_not_perfect(src, enc.NP_METADATA, "first  reason")
    enc._note_not_perfect(src, enc.NP_METADATA, "second", output=Path("x.jxl"),
                          action="source kept")
    enc._note_not_perfect(src, enc.NP_PICTURE, "layers")
    enc._note_not_perfect(src, "no such class", "ignored")
    got = enc._common._np_entries(enc._G, failures=[(str(src.with_name("b.tif")),
                                                     "CMYK TIFFs are not supported")],
                                  unreadable=[(str(src.with_name("c.tif")), "cut")])
    cls = [(Path(e["file"]).name, e["class"]) for e in got]
    # Round 127 fix pass 2 (B1): an error not classed where it was raised is
    # G or H, never a class read from its words ("not supported").
    assert cls == [(NAME, "picture_left_out"), (NAME, "metadata_left_out"),
                   ("c.tif", "damaged"), ("b.tif", "environment")], got
    meta = got[1]
    assert meta["reason"] == "first reason" and meta["output"] == "x.jxl"
    assert meta["action"] == "source kept" and meta["retry"]
    enc._reset_not_perfect()


# Round 127 fix pass 2 (B1 of its check): words give only G or H; the classes
# that send an original (C to F) are given where the error is raised.
@pytest.mark.parametrize("reason, cls", [
    ("round-trip verification FAILED on page 0: PSNR 12 dB", "environment"),
    ("the pixel check failed (the JXL is not this picture: ...)", "environment"),
    ("the metadata check: 2 unexpected difference(s) (tiff->jxl)", "environment"),
    ("the image is damaged or cut short (...) -- not converted", "environment"),
    ("cannot analyze TIFF: no readable pages", "environment"),
    ("CMYK TIFFs are not supported", "environment"),
    ("cjxl: Getting pixel data failed.", "environment"),
    ("refused: the output belongs to another source", "safety_gate"),
    ("cjxl: TIMEOUT after 600 s", "environment"),
])
def test_an_error_is_classed_by_its_reason(reason, cls):
    assert _load("jxl_tiff_encoder")._common._failure_class(reason) == cls


@pytest.mark.parametrize("line, cls", [
    (" KEEP (interrupted with Ctrl+C) | a.jpg", "environment"),
    (" KEEP (could not delete source) | a.jpg: [WinError 5]", "environment"),
    # Round 127 fix pass 2: a KEEP whose source the run has not classed is H
    # (G when its words say so), never a class that sends.
    (" KEEP (the JPEG carries an HDR gain map (Ultra HDR)) | a.jpg", "safety_gate"),
    (" KEEP (the JPEG holds COM comment (36 bytes)) | a.jpg", "safety_gate"),
    (" KEEP (the JXL is not this picture: PSNR 20 dB) | a.jpg", "safety_gate"),
    (" KEEP (already archived, but no checksum to prove it came from this file) | a.jpg",
     "safety_gate"),
    (" KEPT 1 source(s) | a.jxl | the TIFF is a degraded copy (--depth 8)", "safety_gate"),
    (" KEPT 1 source(s) | a.jxl | a.jxl holds floating-point samples", "safety_gate"),
])
def test_a_keep_line_is_classed_by_its_reason(line, cls):
    enc = _load("jxl_tiff_encoder")
    enc._reset_not_perfect()
    enc._note_kept_line(Path(HOSTILE) / "a.jpg", line)
    got = enc._common._np_entries(enc._G)
    assert [e["class"] for e in got] == [cls], got
    assert got[0]["action"] == "source kept"
    enc._reset_not_perfect()


def test_the_destination_file_merges_replaces_and_removes_only_its_own(tmp_path):
    enc = _load("jxl_tiff_encoder")
    enc.setup_logger()
    out = tmp_path / HOSTILE / "out"
    out.mkdir(parents=True)
    src = tmp_path / HOSTILE / "in"
    src.mkdir()
    a, b = src / NAME, src / "b [2].tif"
    a.write_bytes(b"a")
    b.write_bytes(b"b")
    enc._reset_not_perfect()
    enc._note_handled([(a, out / "a [1] 50%off.jxl"), (b, out / "b [2].jxl")])
    enc._note_not_perfect(a, enc.NP_PICTURE, "layers", output=out / "a [1] 50%off.jxl",
                          action="source kept")
    enc._note_not_perfect(b, enc.NP_METADATA, "tag 51169", action="source kept")
    enc._common._write_not_perfect_files(enc._G, enc._common._np_entries(enc._G))
    f = out / enc.NOT_PERFECT_FILE
    text = f.read_text(encoding="utf-8")
    assert text.startswith(enc._common._NOT_PERFECT_HEADER)
    assert f"picture_left_out | {a} | a [1] 50%off.jxl | source kept | layers" in text
    assert f"metadata_left_out | {b} | b [2].jxl | source kept | tag 51169" in text
    assert not [p for p in out.iterdir() if p.name.endswith(".tmp")]
    # A run over b only: a's line stays (another source), b's goes (perfect now).
    enc._reset_not_perfect()
    enc._note_handled([(b, out / "b [2].jxl")])
    enc._common._write_not_perfect_files(enc._G, enc._common._np_entries(enc._G))
    text = f.read_text(encoding="utf-8")
    assert str(a) in text and str(b) not in text
    # a's photo gone: its line goes, the file with it.
    a.unlink()
    enc._reset_not_perfect()
    enc._note_handled([(b, out / "b [2].jxl")])
    enc._common._write_not_perfect_files(enc._G, enc._common._np_entries(enc._G))
    assert not f.exists()
    # Another program's file of that name is never touched.
    f.write_text("my own notes\n", encoding="utf-8")
    enc._reset_not_perfect()
    enc._note_handled([(b, out / "b [2].jxl")])
    enc._note_not_perfect(b, enc.NP_METADATA, "x")
    enc._common._write_not_perfect_files(enc._G, enc._common._np_entries(enc._G))
    assert f.read_text(encoding="utf-8") == "my own notes\n"
    enc._reset_not_perfect()


def test_a_temp_name_is_never_the_output_an_entry_names(tmp_path):
    enc = _load("jxl_tiff_encoder")
    enc._reset_not_perfect()
    src = tmp_path / HOSTILE / NAME
    tmp_out = src.parent / f"{'a' * 32}_a [1] 50%off.jxl.tmp"
    enc._note_not_perfect(src, enc.NP_METADATA, "x", output=tmp_out)
    enc._note_not_perfect(src, enc.NP_METADATA, "x", output=src.with_suffix(".jxl"))
    assert enc._common._np_entries(enc._G)[0]["output"] == str(src.with_suffix(".jxl"))
    enc._reset_not_perfect()


def test_the_mark_reads_back_in_python_and_names_its_class(tmp_path):
    com = _load("jxl_tiff_encoder")._common
    assert com._leftout_token("picture", "Photoshop layers (TIFF tag 37724)") == \
        "jxlphoto-leftout:picture:photoshop-layers-tiff-tag-37724"
    got = com._leftout_entries(["jxlphoto-src:x", "jxlphoto-leftout:picture:gain-map",
                                "jxlphoto-leftout:metadata:com-comment",
                                "jxlphoto-leftout:other:x"])
    assert got == [("picture_left_out", "gain map"), ("metadata_left_out", "com comment")]
    # A container with a plain xml box before the codestream.
    xml = (b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:li>jxlphoto-leftout:picture:pages'
           b'</rdf:li></x:xmpmeta>')
    box = lambda t, p: (len(p) + 8).to_bytes(4, "big") + t + p
    data = (b"\x00\x00\x00\x0cJXL \r\n\x87\n" + box(b"ftyp", b"jxl \x00\x00\x00\x00jxl ")
            + box(b"xml ", xml) + box(b"jxlc", b"\xff\x0a" + b"\x00" * 16))
    p = tmp_path / HOSTILE / "m [1].jxl"
    p.parent.mkdir(parents=True)
    p.write_bytes(data)
    assert com._xmp_leftout_marks(p) == ["jxlphoto-leftout:picture:pages"]
    p.write_bytes(data[:40])
    assert com._xmp_leftout_marks(p) is None or com._xmp_leftout_marks(p) == []
    assert com._xmp_leftout_marks(tmp_path / "gone.jxl") is None


# ============================================================ classes, real files
@needs_tools
@needs_fixtures
def test_each_class_lands_with_its_reason_and_the_list_shows_everywhere(tmp_path):
    """A (a COM comment), B (an HDR gain map), D (a JXL below the PSNR floor,
    set aside as _jxlphoto-error), E (a cut JPEG), F (a WebP named .jpg): the
    same list in the block at the end, in --summary-json and in the file of
    the destination folder; the marks in the JXLs."""
    src = _copy_fixtures(tmp_path / HOSTILE / "in",
                         [_COM, _GAIN, _LOW, _CUT, _WEBP], rename={_COM: "a [1] 50%off.jpg"})
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", src, "--mode", "1",
                   "--force-convert", "--distance", "15", "--workers", "2", "--summary-json")
    assert rc == 1, out[-4000:]
    s = _summary(out)
    want = {("a [1] 50%off.jpg", "metadata_left_out"), (_GAIN, "picture_left_out"),
            (_LOW, "pixels"), (_CUT, "damaged"), (_WEBP, "unsupported")}
    assert want <= _np_of(s), s.get("not_perfect")
    by = {(Path(e["file"]).name, e["class"]): e for e in s["not_perfect"]}
    assert "COM comment" in by[("a [1] 50%off.jpg", "metadata_left_out")]["reason"]
    assert "gain map" in by[(_GAIN, "picture_left_out")]["reason"]
    assert "_jxlphoto-error.jxl" in by[(_LOW, "pixels")]["action"]
    # The old keys as they were.
    assert s["metadata_left_out"] >= 2 and isinstance(s["extras"], dict)
    # D: never under the final name; the error name kept for a look.
    conv = src / "converted_jxl"
    assert not (conv / (Path(_LOW).stem + ".jxl")).exists()
    assert (conv / (Path(_LOW).stem + "_jxlphoto-error.jxl")).exists()
    # The marks: A metadata, B picture.
    rel_a = _relation(conv / "a [1] 50%off.jxl")
    assert "jxlphoto-leftout:metadata:com-comment" in rel_a, rel_a
    rel_b = _relation(conv / (Path(_GAIN).stem + ".jxl"))
    assert "jxlphoto-leftout:picture:gain-map" in rel_b, rel_b
    # The destination's file names the same photos.
    text = (conv / "jxlphoto_not_perfect.txt").read_text(encoding="utf-8")
    for name, cls in want:
        assert any(cls in ln and name in ln for ln in text.splitlines()), (name, cls, text)
    # Without --summary-json: the block at the end names them (WARNING lines).
    shutil.rmtree(conv)
    rc2, out2 = _run(tmp_path, "jxl_jpeg_transcoder.py", src, "--mode", "1",
                     "--force-convert", "--distance", "15", "--workers", "2")
    assert rc2 == 1
    block = out2[out2.index("Not a perfect output ("):]
    for name, _cls in want:
        assert name in block, block
    assert not [ln for ln in block.splitlines() if "| ERROR |" in ln]


@needs_tools
@needs_fixtures
def test_a_second_sync_run_lists_the_marked_outputs_again(tmp_path):
    src = _copy_fixtures(tmp_path / HOSTILE / "in", [_COM, _GAIN],
                         rename={_COM: "a [1] 50%off.jpg"})
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", src, "--mode", "1",
                   "--force-convert", "--distance", "1", "--summary-json")
    assert rc == 0, out[-4000:]
    first = _np_of(_summary(out))
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", src, "--mode", "1",
                   "--force-convert", "--distance", "1", "--summary-json")
    assert rc == 0, out[-4000:]
    s = _summary(out)
    assert s["skipped"] == 2 and s["metadata_left_out"] == 0
    second = _np_of(s)
    assert {("a [1] 50%off.jpg", "metadata_left_out"), (_GAIN, "picture_left_out")} <= second
    assert second <= first
    for e in s["not_perfect"]:
        assert "up to date" in e["action"], e


@needs_tools
@needs_fixtures
def test_the_list_is_the_same_with_and_without_delete_and_in_a_dry_run(tmp_path):
    names = [_COM, _GAIN, _CUT]
    lists = {}
    for how, extra in (("plain", []), ("delete", ["--delete-source", "--delete-confirm-off"])):
        src = _copy_fixtures(tmp_path / how / HOSTILE, names)
        rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", src, "--mode", "1",
                       "--force-convert", "--distance", "1", "--summary-json", *extra)
        lists[how] = {(n, c) for n, c in _np_of(_summary(out))
                      if c in ("picture_left_out", "metadata_left_out", "damaged")}
        for n in names:     # nothing of the list was deleted
            assert (src / n).exists(), (how, n)
    assert lists["plain"] == lists["delete"], lists
    # The encoder's planning findings in a dry run: the same as a real run's.
    tif = _tiff(tmp_path / "dry" / HOSTILE / NAME, pages=2)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", tif.parent, tmp_path / "dry" / "out",
                   "--mode", "0", "--multipage-mode", "ignore", "--dry-run", "--summary-json")
    assert rc == 0, out[-4000:]
    s = _summary(out)
    assert (NAME, "picture_left_out") in _np_of(s), s["not_perfect"]
    assert not (tmp_path / "dry" / "out" / "jxlphoto_not_perfect.txt").exists()


@needs_tools
def test_the_encoder_lists_and_marks_layers_and_pages_and_the_decoder_drops_the_mark(
        tmp_path):
    folder = tmp_path / HOSTILE
    _tiff(folder / NAME, extratags=[(37724, 7, 16, b"\x00" * 16, True)])
    _tiff(folder / "b [2] 50%off.tif", pages=2, seed=2)
    out_dir = tmp_path / "out"
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", folder, out_dir, "--mode", "0",
                   "--multipage-mode", "ignore", "--summary-json")
    assert rc == 0, out[-4000:]
    s = _summary(out)
    assert {(NAME, "picture_left_out"), ("b [2] 50%off.tif", "picture_left_out")} \
        <= _np_of(s), s["not_perfect"]
    rel = _relation(out_dir / "a [1] 50%off.jxl")
    assert "jxlphoto-leftout:picture:photoshop-layers" in rel, rel
    assert "jxlphoto-leftout:picture:pages" in _relation(out_dir / "b [2] 50%off.jxl")
    assert (out_dir / "jxlphoto_not_perfect.txt").exists()
    # The decoder's TIFF does not carry what the JXL left out of ITS source.
    tif_out = tmp_path / "back"
    rc, out = _run(tmp_path, "jxl_tiff_decoder.py", out_dir, tif_out, "--mode", "0",
                   "--no-preview")
    assert rc == 0, out[-4000:]
    back = list(tif_out.glob("*.tif"))
    assert back, out[-3000:]
    for t in back:
        assert not [v for v in _relation(t) if v.startswith("jxlphoto-leftout:")], t


@needs_tools
def test_a_safety_gate_names_the_tiff_it_kept(tmp_path):
    """H: MASTER_MAX_DISTANCE keeps a TIFF encoded at 1 (limit 0.1): named
    with the class safety_gate, the KEEP count unchanged."""
    folder = tmp_path / HOSTILE
    tif = _tiff(folder / NAME)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", folder, "--mode", "8", "--distance", "1",
                   "--scan-distance", "same", "--delete-source", "--delete-confirm-off",
                   "--summary-json")
    assert rc == 0, out[-4000:]
    s = _summary(out)
    assert tif.exists()
    assert (NAME, "safety_gate") in _np_of(s), s["not_perfect"]
    e = [e for e in s["not_perfect"] if e["class"] == "safety_gate"][0]
    assert "MASTER_MAX_DISTANCE" in e["reason"] and e["action"] == "source kept"
    assert s["extras"].get("Sources KEPT by a delete gate") == 1


@needs_tools
def test_a_serve_job_answers_its_list(tmp_path):
    folder = tmp_path / HOSTILE
    tif = _tiff(folder / NAME, pages=2)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    job = json.dumps({"id": "1", "input": str(tif), "output": str(out_dir)})
    r = subprocess.run([sys.executable, str(SCRIPTS / "jxl_tiff_encoder.py"), "--serve",
                        "--mode", "0", "--multipage-mode", "ignore", "--workers", "1"],
                       input=(job + "\n").encode("utf-8"), capture_output=True,
                       timeout=600, env=_env(tmp_path))
    answers = [json.loads(ln) for ln in r.stdout.decode("ascii").splitlines()
               if ln.startswith("{")]
    ans = [a for a in answers if a.get("id") == "1"][0]
    assert ans["exit"] == 0, ans
    assert [(Path(e["file"]).name, e["class"]) for e in ans["not_perfect"]] == \
        [(NAME, "picture_left_out")], ans
    # No list file in a serve job's folder: its answer carries the list.
    assert not (out_dir / "jxlphoto_not_perfect.txt").exists()
    assert "jxlphoto_not_perfect.txt" not in ans["outputs"]


@needs_tools
def test_the_mark_does_not_change_a_delete_skipped_judgement_or_a_derivative_sync(
        tmp_path):
    """An existing master with the mark judged against its TIFF: no
    difference for it; a derivative of a marked master is up to date on the
    second run (the mark changes no recipe)."""
    enc = _load("jxl_tiff_encoder")
    enc.setup_logger()
    folder = tmp_path / HOSTILE
    tif = _tiff(folder / NAME, pages=2)
    out_dir = tmp_path / "out"
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", folder, out_dir, "--mode", "0",
                   "--multipage-mode", "ignore")
    assert rc == 0, out[-4000:]
    jxl = out_dir / "a [1] 50%off.jxl"
    assert "jxlphoto-leftout:picture:pages" in _relation(jxl)
    diffs = enc._common._metadata_diff(enc._G, tif, jxl, "tiff->jxl")
    assert not [d for d in diffs if "leftout" in str(d[1])], diffs
    der = tmp_path / "der"
    for i in range(2):
        rc, out = _run(tmp_path, "jxl_recompressor.py", out_dir, der, "--mode", "2",
                       "--resize-long", "32", "--summary-json")
        assert rc == 0, out[-4000:]
    s = _summary(out)
    assert s["ok"] == 0 and s["skipped"] >= 1, s
    assert "jxlphoto-leftout:picture:pages" in _relation(next(der.glob("*.jxl")))


# ============================================================ the wizard
def test_the_wizard_shows_the_list_by_class_and_no_child_log_hint(tmp_path, monkeypatch):
    wp = _load("jxl_photo")
    monkeypatch.setattr(wp.ConfigManager, "_get_config_path",
                        lambda self: tmp_path / ".jxl_tools_config.json")
    cfg = wp.ConfigManager()
    menu = wp.InteractiveMenu(cfg, wp.DependencyChecker(cfg))
    line = "##JXLSUM## " + json.dumps({
        "ok": 1, "errors": 0, "extras": {"Sources KEPT by a delete gate": 1},
        "failures": [], "log": "",
        "not_perfect": [{"file": f"D:\\{HOSTILE}\\{NAME}", "class": "picture_left_out",
                         "reason": "Photoshop layers (TIFF tag 37724)", "output": "",
                         "action": "source kept"}]})
    s = menu._parse_child_summary(line)
    assert s["not_perfect"][0]["class"] == "picture_left_out"
    rep = {"index": 1, "mode": 0, "source": "x", "state": "ok", "summary": s}
    lines = menu._build_manifest_summary_lines([rep], {"ok": 1, "overwritten": 0,
                                                       "skipped": 0, "unreadable": 0,
                                                       "errors": 0},
                                               {"Sources KEPT by a delete gate": 1},
                                               [], [], [], 1, 0, 0, False, False)
    text = "\n".join(t for t, _s in lines)
    assert "NOT A PERFECT OUTPUT (1):" in text
    assert "picture content left out (1)" in text and NAME in text
    assert "see the child logs for why" not in text


# ============================================================ 3b: the floor
@pytest.mark.parametrize("version, floor", [
    ((0, 11, 2), 0.01), ((0, 12, 0), 0.05), ((0, 13, 0), 0.05),
    ((0, 14, 0), None), ((0, 10, 1), None), ((1, 0, 0), None), (None, None)])
def test_the_floor_is_known_only_for_the_versions_measured(monkeypatch, version, floor):
    com = _load("jxl_tiff_encoder")._common
    monkeypatch.setattr(com, "_tool_version", lambda exe: version)
    assert com._known_distance_floor("cjxl") == floor
    # The record: the floor of a measured version, the distance asked otherwise.
    assert com._effective_distance("cjxl", 0.01) == (floor if floor and 0.01 < floor
                                                     else 0.01)
    # Every judgement: the cautious 0.05 when not known.
    assert com._min_effective_distance("cjxl") == (floor if floor is not None else 0.05)
    known = com._floor_known("cjxl")
    assert (known is True) == (floor is not None)
    text = com._distance_clamp_text("--distance 0.01", 0.01, 0.05, known)
    if version and floor is None:
        assert "not tested" in text and "keeps 0.01" in text, text
    elif version is None:
        assert "could not be read" in text, text


_BUILDS = Path(r"C:\user_tools\libjxl")


@pytest.mark.skipif(not all((_BUILDS / v / "cjxl.exe").exists()
                            for v in ("0.11.2", "0.12.0", "0.13.0")),
                    reason="needs the three libjxl builds of the owner's machine")
def test_the_measured_floors_hold_on_the_installed_builds(tmp_path):
    """0.11.2: one file for 0.001-0.01, another at 0.02; 0.12.0 and 0.13.0:
    one file for 0.001-0.05, another at 0.06 -- _TESTED_DISTANCE_FLOORS."""
    import hashlib
    rng = np.random.default_rng(7)
    img = (rng.random((96, 128, 3)) * 255).astype(np.uint8)
    png = tmp_path / HOSTILE / "f [1] 50%off.png"
    png.parent.mkdir(parents=True)
    import imagecodecs
    png.write_bytes(imagecodecs.png_encode(img))
    com = _load("jxl_tiff_encoder")._common
    for v in ("0.11.2", "0.12.0", "0.13.0"):
        sums = {}
        for d in ("0.001", "0.01", "0.02", "0.04", "0.05", "0.06"):
            out = tmp_path / f"{v}_{d}.jxl"
            subprocess.run([str(_BUILDS / v / "cjxl.exe"), str(png), str(out), "-d", d,
                            "-e", "7", "--num_threads=1", "--quiet"], check=True,
                           capture_output=True)
            sums[d] = hashlib.sha256(out.read_bytes()).hexdigest()
        floor = com._TESTED_DISTANCE_FLOORS[tuple(int(x) for x in v.split(".")[:2])]
        same = [d for d in sums if sums[d] == sums["0.001"]]
        assert max(float(d) for d in same) == floor, (v, same)


def test_the_banner_names_a_version_the_probe_could_not_read(monkeypatch):
    com = _load("jxl_tiff_encoder")._common
    exe = r"C:\no such\cjxl.exe"
    com._tool_version._found.pop(exe, None)
    com._learn_version_from_banner(exe, "JPEG XL encoder v0.13.0 5a7da83 [_AVX2_]\n"
                                        "Encoding [VarDCT, d1.000, effort: 7]")
    try:
        assert com._tool_version._found[exe] == (0, 13, 0)
        com._learn_version_from_banner(exe, "JPEG XL encoder v0.11.2")     # known: kept
        assert com._tool_version._found[exe] == (0, 13, 0)
    finally:
        com._tool_version._found.pop(exe, None)


@needs_tools
def test_the_banner_fills_the_record_when_the_version_probe_fails(tmp_path, monkeypatch):
    """m2: with --version failing, the record of a 0.01 encode by cjxl 0.12+
    says d=0.05 (read from the encode's banner), not the 0.01 asked."""
    com = _load("jxl_tiff_encoder")._common
    real = shutil.which("cjxl")
    v = subprocess.run([real, "--version"], capture_output=True, text=True).stdout
    if "v0.12" not in v and "v0.13" not in v:
        pytest.skip("needs cjxl 0.12 or 0.13 on PATH")
    # A cjxl whose --version fails: a copy that answers --version with exit 1
    # through a wrapper is not possible for an .exe; drop the probe's answer.
    enc = _load("jxl_tiff_encoder")
    monkeypatch.setattr(com, "_VERSION_PROBE_TIMEOUTS", ())
    com._tool_version.cache_clear()
    try:
        assert com._tool_version("cjxl") is None
        png = tmp_path / HOSTILE / "b [1].png"
        png.parent.mkdir(parents=True)
        import imagecodecs
        png.write_bytes(imagecodecs.png_encode(np.zeros((16, 16, 3), np.uint8)))
        enc.setup_logger()
        r = enc._run_captured(["cjxl", str(png), str(tmp_path / "x.jxl"), "-d", "0.01"], 120)
        assert r.returncode == 0
        assert com._tool_version("cjxl")[:2] in ((0, 12), (0, 13))
        assert com._effective_distance("cjxl", 0.01) == 0.05
    finally:
        com._tool_version.cache_clear()


# ============================================================ 3c: m1, m2, m3
def _fake_version(monkeypatch, enc, version):
    monkeypatch.setattr(enc._common, "_tool_version", lambda exe: version)
    monkeypatch.setattr(enc, "_get_cjxl_cmd", lambda: "cjxl")


@pytest.mark.parametrize("judged, words", [
    (1.0, "raise MASTER_MAX_DISTANCE to 0.05 and encode it again at distance 0.05"),
    (0.05, "raise MASTER_MAX_DISTANCE to 0.05, to delete it"),
    (None, "raise MASTER_MAX_DISTANCE to 0.05 and encode it again at distance 0.05"),
    (False, "--distance 0 (lossless), to delete it"),
])
def test_m1_the_advice_is_true_for_the_file(monkeypatch, judged, words):
    enc = _load("jxl_tiff_encoder")
    _fake_version(monkeypatch, enc, (0, 13, 0))
    text = enc._limit_fix(0.03, again=True, judged=judged)
    assert words in text, text
    if judged is False:
        assert "raise MASTER_MAX_DISTANCE" not in text, text
    if judged == 1.0 or judged is None:
        assert "raise MASTER_MAX_DISTANCE to 0.05, to delete" not in text, text


def test_m2_a_record_whose_writer_is_unknown_is_judged_cautiously(monkeypatch):
    """A 0.01 record written by cjxl 0.13 with its version unknown, judged
    by cjxl 0.11 under 0.03: KEPT (0.05), like the same encode recorded with
    its version known; a record a cjxl 0.11 wrote is judged at its 0.01."""
    enc = _load("jxl_tiff_encoder")
    _fake_version(monkeypatch, enc, (0, 11, 2))
    unknown = enc._recorded_distance([("gen=1 | cjxl d=0.01 e=7",
                                       "jxl-photo 2.31.2-dev1 (https://x)")])
    known13 = enc._recorded_distance([("gen=1 | cjxl d=0.01 e=7",
                                       "jxl-photo 2.31.1 (https://x) with libjxl 0.13.0")])
    known11 = enc._recorded_distance([("gen=1 | cjxl d=0.01 e=7",
                                       "jxl-photo 2.31.1 (https://x) with libjxl 0.11.2")])
    assert enc._limit_judged(unknown) == 0.05
    assert enc._limit_judged(known13) == 0.05
    assert enc._limit_judged(known11) == 0.01
    assert "the cjxl that wrote it is not known" in enc._recorded_text(unknown)
    assert "which the cjxl that wrote it encodes as 0.05" in enc._recorded_text(known13)
    assert enc._recorded_text(known11) == "distance 0.01"
    assert unknown == 0.01 and isinstance(unknown, float)


def test_m3_an_unknown_floor_is_said_as_a_judgement(monkeypatch):
    enc = _load("jxl_tiff_encoder")
    _fake_version(monkeypatch, enc, None)
    text = enc._recorded_text(0.01)
    assert "judged as 0.05" in text and "could not be read" in text, text
    assert "which this cjxl encodes as" not in text
    _fake_version(monkeypatch, enc, (0, 14, 0))
    text = enc._recorded_text(0.01)
    assert "judged as 0.05" in text and "not tested" in text, text
    _fake_version(monkeypatch, enc, (0, 13, 0))
    assert "which this cjxl encodes as 0.05" in enc._recorded_text(0.01)


# ============================================================ the fix pass
@needs_tools
@needs_fixtures
def test_fix_b1_the_transcoders_dry_run_lists_what_the_real_run_lists(tmp_path):
    """B1: a dry run records the A and B entries of a pixel encode (read from
    the source) and the real run the same; what only a write can find (a cut
    JPEG's error) may be absent from the dry run."""
    src = _copy_fixtures(tmp_path / HOSTILE, [_COM, _GAIN, _CUT],
                         rename={_COM: "a [1] 50%off.jpg"})
    got = {}
    for how, extra in (("dry", ["--dry-run"]), ("real", [])):
        rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", src, "--mode", "1",
                       "--force-convert", "--distance", "1", "--summary-json", *extra)
        got[how] = {(n, c) for n, c in _np_of(_summary(out))
                    if c in ("picture_left_out", "metadata_left_out")}
        if how == "dry":
            # The dry run writes nothing: no output folder, no list file
            # (fix pass 2, m8: the old assert was always true).
            assert not (src / "converted_jxl").exists(), out[-3000:]
    assert got["dry"] and got["dry"] == got["real"], got
    assert ("a [1] 50%off.jpg", "metadata_left_out") in got["dry"]
    assert (_GAIN, "picture_left_out") in got["dry"]
    assert (src / "converted_jxl" / "jxlphoto_not_perfect.txt").exists()


@needs_tools
@needs_fixtures
def test_fix_b1_the_recompressors_dry_run_lists_its_policy_skips(tmp_path):
    m = tmp_path / HOSTILE
    m.mkdir(parents=True)
    shutil.copyfile(FIXTURES / "JPEG_varied" / "baseline420__DSCN9990.jpg",
                    m / "a [1] 50%off.jpg")
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", m, "--mode", "0")
    assert rc == 0, out[-3000:]
    (m / "a [1] 50%off.jpg").unlink()
    got = {}
    for how, extra in (("dry", ["--dry-run"]), ("real", [])):
        rc, out = _run(tmp_path, "jxl_recompressor.py", m, tmp_path / "d", "--mode", "2",
                       "--resize-long", "256", "--summary-json", *extra)
        assert rc == 0, out[-3000:]
        got[how] = _np_of(_summary(out))
    assert got["dry"] == got["real"] == {("a [1] 50%off.jxl", "policy")}, got


def _long8_tiff(path):
    """The r118 test's builder: a camera page whose ExifIFD holds a LONG8
    (42037), a tag the JXL's EXIF block cannot hold (A4)."""
    spec = importlib.util.spec_from_file_location(
        "r118_for_r126", str(SCRIPTS / "tests" / "test_crossfix_r118_encoder_raw_exif.py"))
    r118 = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(SCRIPTS / "tests"))
    try:
        spec.loader.exec_module(r118)
    finally:
        sys.path.remove(str(SCRIPTS / "tests"))
    page = r118.camera_page(maker_note=None)
    page["exif"][42037] = r118.Q(1, 2)
    r118.build_tiff(path, [page])
    return path


@needs_tools
def test_fix_b2_an_up_to_date_master_with_the_mark_stays_on_the_list(tmp_path):
    """B2: what only the encode found (an EXIF tag the block cannot hold) is
    listed by the first run, and from the JXL's mark by a second run, a
    --sync run and a dry run that find the master up to date."""
    src = tmp_path / HOSTILE / "syn"
    _long8_tiff(src / "a [1] 50%off.tif")
    out = tmp_path / HOSTILE / "out"
    lists = []
    for extra in ([], [], ["--sync"], ["--dry-run"]):
        rc, log = _run(tmp_path, "jxl_tiff_encoder.py", src, out, "--mode", "0",
                       "--summary-json", *extra)
        assert rc == 0, log[-4000:]
        lists.append(_np_of(_summary(log)))
    assert "jxlphoto-leftout:metadata:exif-42037" in _relation(out / "a [1] 50%off.jxl")
    assert all(l == {(NAME, "metadata_left_out")} for l in lists), lists


def test_fix_m1_a_layered_tiff_is_one_picture_entry():
    enc = _load("jxl_tiff_encoder")
    enc.setup_logger()
    enc._reset_not_perfect()
    src = Path(HOSTILE) / NAME
    enc._note_not_perfect(src, enc.NP_PICTURE, "Photoshop layers (TIFF tag 37724)",
                          action="source kept")
    enc._common._metadata_left_out(enc._G, [src], src.with_suffix(".jxl"),
                                   [(None, "IFD0", "37724", "lost", "layers"),
                                    (None, "tifftag", "37724", "lost", "layers")], "x")
    got = enc._common._np_entries(enc._G)
    assert [e["class"] for e in got] == ["picture_left_out"], got
    enc._reset_not_perfect()


def _marks_within(com, path, seconds=20):
    """_xmp_leftout_marks in a thread: a reader that loops is a failure, never a
    hang of the suite (the pre-fix proof runs it on the old code)."""
    import threading
    box = {}
    t = threading.Thread(target=lambda: box.setdefault("v", com._xmp_leftout_marks(path)),
                         daemon=True)
    t.start()
    t.join(seconds)
    assert "v" in box, f"_xmp_leftout_marks did not return in {seconds} s"
    return box["v"]


def test_fix_m2_a_last_box_of_size_0_never_hangs(tmp_path):
    com = _load("jxl_tiff_encoder")._common
    box = lambda t, p: (len(p) + 8).to_bytes(4, "big") + t + p
    head = b"\x00\x00\x00\x0cJXL \r\n\x87\n" + box(b"ftyp", b"jxl \x00\x00\x00\x00jxl ")
    p = tmp_path / HOSTILE / "z [0].jxl"
    p.parent.mkdir(parents=True)
    p.write_bytes(head + box(b"jxlc", b"\xff\x0a" + b"\x00" * 8)
                  + b"\x00\x00\x00\x00brobExif" + b"\x00" * 32)
    assert _marks_within(com, p) == []
    xml = b"<x>jxlphoto-leftout:picture:pages</x>"
    p.write_bytes(head + b"\x00\x00\x00\x00xml " + xml)
    assert _marks_within(com, p) == ["jxlphoto-leftout:picture:pages"]


def test_fix_m4_a_failed_source_keeps_no_written_output_entry():
    """m4: a planning entry ("the output is written") of a source whose
    conversion failed or was refused is dropped; an up-to-date mark stays."""
    enc = _load("jxl_tiff_encoder")
    enc._reset_not_perfect()
    a, b = Path(HOSTILE) / NAME, Path(HOSTILE) / "b.tif"
    enc._note_not_perfect(a, enc.NP_PICTURE, "layers", action="source kept")
    enc._note_not_perfect(b, enc.NP_METADATA, "exif 42037", action="up to date; source kept")
    got = enc._common._np_entries(enc._G, failures=[(str(a), "refused: output x already "
                                                             "exists and belongs to another"),
                                                    (str(b), "cjxl: TIMEOUT")])
    cls = sorted((Path(e["file"]).name, e["class"]) for e in got)
    assert cls == [(NAME, "safety_gate"), ("b.tif", "environment"),
                   ("b.tif", "metadata_left_out")], got
    enc._reset_not_perfect()


@needs_tools
@needs_fixtures
def test_fix_m3_with_staging_the_failed_jxl_gets_the_error_name(tmp_path):
    """m3: with a staging folder (another folder, here another drive when the
    test's temp is on C:), a JXL below the floor reaches the destination as
    <name>_jxlphoto-error.jxl; it was deleted before."""
    src = _copy_fixtures(tmp_path / HOSTILE / "in", [_LOW])
    stage = Path(os.environ.get("TEMP", str(tmp_path))) / f"r126 stage {os.getpid()} [s]"
    stage.mkdir(parents=True, exist_ok=True)
    try:
        rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", src, "--mode", "1",
                       "--force-convert", "--distance", "15", "--staging", stage)
        assert rc == 1, out[-4000:]
        conv = src / "converted_jxl"
        assert (conv / (Path(_LOW).stem + "_jxlphoto-error.jxl")).exists(), out[-4000:]
        assert not (conv / (Path(_LOW).stem + ".jxl")).exists()
        assert (src / _LOW).exists()
    finally:
        shutil.rmtree(stage, ignore_errors=True)



# ============================================================ fix pass 2
def _r118():
    spec = importlib.util.spec_from_file_location(
        "r118_for_r126b", str(SCRIPTS / "tests" / "test_crossfix_r118_encoder_raw_exif.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(SCRIPTS / "tests"))
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(str(SCRIPTS / "tests"))
    return mod


@needs_tools
def test_fix2_b1_the_encoders_dry_run_lists_its_header_and_exif_decisions(tmp_path):
    """B1 of the fix pass's check: a CMYK TIFF (class F, refused by its
    header) and an EXIF tag the block cannot hold (class A, found by the
    encode's reading of the TIFF) are on a first-run dry run's list, as on
    the real run's."""
    src = tmp_path / HOSTILE / "in"
    _long8_tiff(src / NAME)
    rng = np.random.default_rng(3)
    tifffile.imwrite(str(src / "cmyk [2].tif"),
                     (rng.random((32, 40, 4)) * 255).astype(np.uint8),
                     photometric="separated")
    _tiff(src / "plain.tif", seed=4)
    out = tmp_path / "out"
    got = {}
    for how, extra in (("dry", ["--dry-run"]), ("real", [])):
        rc, log = _run(tmp_path, "jxl_tiff_encoder.py", src, out, "--mode", "0",
                       "--summary-json", *extra)
        got[how] = _np_of(_summary(log))
    assert got["dry"] == got["real"] == {(NAME, "metadata_left_out"),
                                         ("cmyk [2].tif", "unsupported")}, got


def test_fix2_m2_a_damaged_box_is_cannot_tell_never_a_crash(tmp_path):
    """m2 of the fix pass's check: a box whose size field reads 1 and whose
    64-bit size is cut short, or past 2**63, raised out of the reader."""
    com = _load("jxl_tiff_encoder")._common
    box = lambda t, p: (len(p) + 8).to_bytes(4, "big") + t + p
    head = b"\x00\x00\x00\x0cJXL \r\n\x87\n" + box(b"ftyp", b"jxl \x00\x00\x00\x00jxl ")
    p = tmp_path / HOSTILE / "d [1].jxl"
    p.parent.mkdir(parents=True)
    for tail in (b"\x00\x00\x00\x01jxlc\x00\x00",
                 b"\x00\x00\x00\x01jxlc\xff\xff\xff\xff\xff\xff\xff\xff"):
        p.write_bytes(head + tail)
        assert _marks_within(com, p) is None
        marks, why = com._read_leftout_marks(p) if hasattr(com, "_read_leftout_marks") \
            else (None, None)
        assert marks is None and why, why


@needs_tools
def test_fix2_m2_a_damaged_up_to_date_master_never_stops_a_sync_run(tmp_path):
    src = tmp_path / HOSTILE / "in"
    _tiff(src / NAME, seed=5)
    _tiff(src / "b.tif", seed=6)
    out = tmp_path / "out"
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", src, out, "--mode", "0")
    assert rc == 0, log[-3000:]
    jxl = out / "a [1] 50%off.jxl"
    data = jxl.read_bytes()
    # A container whose first box after ftyp claims a 64-bit size cut short:
    # its XMP box cannot be reached.
    i = data.index(b"ftyp") - 4 + int.from_bytes(data[data.index(b"ftyp") - 4:
                                                     data.index(b"ftyp")], "big")
    jxl.write_bytes(data[:i] + b"\x00\x00\x00\x01jxlc\x00\x00")
    os.utime(jxl, (os.stat(src / NAME).st_mtime + 60,) * 2)
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", src, out, "--mode", "0", "--sync",
                   "--summary-json")
    assert "Traceback" not in log, log[-4000:]
    s = _summary(log)
    assert s["skipped"] == 2, s
    assert (NAME, "not_verified") in _np_of(s), s["not_perfect"]


def test_fix2_m3_the_cross_volume_temp_is_the_sweeps_kind(tmp_path, monkeypatch):
    """m3: the temp of the cross-volume copy is named as the final output's
    temp (<uuid>_<name>.jxl.tmp), which the next run's orphan sweep removes."""
    enc = _load("jxl_tiff_encoder")
    enc.setup_logger()
    stage = tmp_path / "stage"
    dest = tmp_path / HOSTILE / "out"
    stage.mkdir()
    bad = stage / "x_a [1].jxl"
    bad.write_bytes(b"jxl")
    final = dest / "a [1] 50%off.jxl"
    seen = []
    real_replace = os.replace

    def fake_replace(a, b):
        if Path(a) == bad:
            raise OSError(17, "not the same device")
        seen.append(Path(a).name)
        return real_replace(a, b)

    monkeypatch.setattr(enc._common.os, "replace", fake_replace)
    words = enc._set_failed_output_aside(bad, final=final)
    assert "moved to" in words, words
    assert (dest / "a [1] 50%off_jxlphoto-error.jxl").read_bytes() == b"jxl"
    assert seen and enc._ORPHAN_TEMP_RE.match(seen[0]), seen
    assert enc._ORPHAN_TEMP_RE.match(seen[0]).group(1) == final.name, seen


@needs_tools
def test_fix2_m4_a_refused_up_to_date_output_is_not_listed_under_this_tiff(tmp_path):
    """m4: in a deleting run of a collapsing mode, an up-to-date output that
    another TIFF of the same name made is refused; its mark is not this
    TIFF's."""
    one, two = tmp_path / HOSTILE / "one", tmp_path / HOSTILE / "two"
    _long8_tiff(one / NAME)
    out = tmp_path / "out"
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", one, out, "--mode", "2")
    assert rc == 0, log[-3000:]
    _tiff(two / NAME, seed=9)
    os.utime(two / NAME, (os.stat(out / "a [1] 50%off.jxl").st_mtime - 60,) * 2)
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", two, out, "--mode", "2",
                   "--delete-source", "--delete-confirm-off", "--summary-json")
    s = _summary(log)
    assert ("a [1] 50%off.tif", "safety_gate") in _np_of(s), s["not_perfect"]
    assert not [e for e in s["not_perfect"] if e["class"] == "metadata_left_out"], \
        s["not_perfect"]
    assert (two / NAME).exists()


@needs_tools
def test_fix2_m5_a_policy_skip_keeps_no_written_output_entry(tmp_path):
    """m5: a 2-page TIFF with layers under --multipage-mode skip writes
    nothing: its policy entry only, in the dry run and the real run."""
    folder = tmp_path / HOSTILE
    _tiff(folder / NAME, extratags=[(37724, 7, 16, b"\x00" * 16, True)], pages=2)
    for extra in (["--dry-run"], []):
        rc, log = _run(tmp_path, "jxl_tiff_encoder.py", folder, tmp_path / "out",
                       "--mode", "2", "--multipage-mode", "skip", "--summary-json", *extra)
        assert rc == 0, log[-3000:]
        assert _np_of(_summary(log)) == {(NAME, "policy")}, _summary(log)["not_perfect"]


@needs_tools
def test_fix2_m6_an_a4_master_in_a_delete_skipped_run_is_one_entry(tmp_path):
    src = tmp_path / HOSTILE / "in"
    _long8_tiff(src / NAME)
    out = tmp_path / "out"
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", src, out, "--mode", "0")
    assert rc == 0, log[-3000:]
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", src, out, "--mode", "0", "--sync",
                   "--delete-source", "--delete-skipped", "--delete-confirm-off",
                   "--summary-json")
    s = _summary(log)
    assert _np_of(s) == {(NAME, "metadata_left_out")}, s["not_perfect"]
    assert (src / NAME).exists()


@needs_tools
@needs_fixtures
def test_fix2_m7_a_transcoder_dry_run_keeps_failures_empty(tmp_path):
    """m7: the refusals of a dry run are safety_gate entries; the old
    `failures` key stays as it was (empty) and no `Errors (N):` recap. An
    older output made from ANOTHER JPEG of the same name: --sync would write
    over it, so the provenance check refuses it."""
    other = _copy_fixtures(tmp_path / HOSTILE / "other", [_COM],
                           rename={_COM: "a [1] 50%off.jpg"})
    mine = _copy_fixtures(tmp_path / HOSTILE / "mine", [_COM],
                          rename={_COM: "a [1] 50%off.jpg"})
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", other, "--mode", "1",
                   "--force-convert", "--distance", "1")
    assert rc == 0, out[-3000:]
    (mine / "converted_jxl").mkdir()
    dst = mine / "converted_jxl" / "a [1] 50%off.jxl"
    shutil.copy2(other / "converted_jxl" / "a [1] 50%off.jxl", dst)
    old = os.stat(mine / "a [1] 50%off.jpg").st_mtime - 86400
    os.utime(dst, (old, old))
    for summary in (True, False):
        rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", mine, "--mode", "1", "--sync",
                       "--force-convert", "--distance", "1", "--dry-run",
                       *(["--summary-json"] if summary else []))
        assert "REFUS" in out, out[-3000:]
        if summary:
            s = _summary(out)
            assert s["errors"] == 1 and s["failures"] == [], s
            assert ("a [1] 50%off.jpg", "safety_gate") in _np_of(s), s["not_perfect"]
        else:
            assert "Errors (" not in out, out[-3000:]


@needs_tools
def test_fix2_m8_the_decoders_dry_run_lists_its_refusals(tmp_path):
    """m8: an original master where the decode goes: the dry run and the real
    run list the same refusal."""
    src = tmp_path / HOSTILE / "tif"
    _tiff(src / NAME, seed=11)
    jx, dec = tmp_path / HOSTILE / "jxl", tmp_path / HOSTILE / "dec"
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", src, jx, "--mode", "2")
    assert rc == 0, log[-3000:]
    dec.mkdir()
    shutil.copyfile(src / NAME, dec / NAME)          # an original master there
    os.utime(jx / "a [1] 50%off.jxl")
    got = {}
    for how, extra in (("dry", ["--dry-run"]), ("real", [])):
        rc, log = _run(tmp_path, "jxl_tiff_decoder.py", jx, dec, "--mode", "2", "--sync",
                       "--summary-json", *extra)
        got[how] = _np_of(_summary(log))
    assert got["dry"] == got["real"] == {("a [1] 50%off.jxl", "safety_gate")}, got

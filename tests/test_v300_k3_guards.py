"""3.0.0-dev3 (K3): guards of the delete gates that worked and had no test: with
any one of them taken out, the whole suite stayed green (the round of the quicker
tests, 2026-12-23). Each test here is red without its guard.

- transcoder, _delete_converted_sources: a photo whose conversion FAILED beside an
  older JXL of it;
- encoder, _capture_identity_mismatch: --provenance adopt --no-adopt-scan and the
  JXL of another frame of the burst;
- recompressor, _gate_cheap_checks: an output already there without the master's
  box of private tags;
- decoder, _skipped_tiff_reduced: only the TIFF's own mark says it is a reduced
  decode;
- encoder, _release_pixel_problem: a photo saved again during the run is no fault
  of its JXL;
- common, _tagbox_state: two different marks for one tag box."""
import json
import os
import shutil
import subprocess
import sys
import time

import numpy as np
import pytest

tifffile = pytest.importorskip("tifffile")
Image = pytest.importorskip("PIL.Image")
pytestmark = pytest.mark.skipif(
    any(shutil.which(t) is None for t in ("cjxl", "djxl", "exiftool")),
    reason="needs cjxl, djxl and exiftool")
DELETE = ["--delete-source", "--delete-confirm-off"]


def _pixels(seed=3, h=60, w=80):
    y, x = np.mgrid[0:h, 0:w]
    a = np.stack([np.sin(x / 6 + c) + np.cos(y / 5 + c + seed) for c in range(3)], -1) * .2 + .5
    return (a * 60000).astype(np.uint16)


def _tif(p, pixels, **kw):
    p.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(p, pixels, photometric="rgb", metadata=None, **kw)
    _old(p)
    return p


def _old(p, days=3):
    t = time.time() - 86400 * days
    os.utime(p, (t, t))


def _exiftool(*args):
    r = subprocess.run(["exiftool", "-@", "-"], input="\n".join(
        ["-charset", "filename=utf8", *map(str, args)]) + "\n", capture_output=True, text=True,
        encoding="utf-8")
    assert r.returncode == 0, (args, r.stderr)
    return r.stdout


def _marks(f):
    v = json.loads(_exiftool("-j", "-XMP-dc:Relation", f))[0].get("Relation") or []
    return v if isinstance(v, list) else [v]


def _set_marks(f, marks):
    st = os.stat(f)
    _exiftool("-q", "-overwrite_original", "-XMP-dc:Relation=",
              *[f"-XMP-dc:Relation={m}" for m in marks], f)
    os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns))


def _main(module, *args, code=0):
    old = sys.argv
    sys.argv = [module.__file__, *map(str, args)]
    try:
        module.main()
        got = 0
    except SystemExit as e:
        got = e.code or 0
    finally:
        sys.argv = old
    assert code is None or got == code, got
    return got


@pytest.mark.parametrize("auto", [False, True])
def test_a_photo_whose_conversion_failed_stays_though_an_older_jxl_is_there(
        tmp_path, monkeypatch, auto):
    import jxl_jpeg_transcoder as tra
    d, out = tmp_path / "in", tmp_path / "out"
    d.mkdir()
    Image.fromarray((_pixels() >> 8).astype(np.uint8)).save(d / "p.png")
    args = [d, out, "--mode", "0", "--distance", "0", "--effort", "1", "--workers", "1",
            *([] if auto else ["--force-convert"])]
    _main(tra, *args)
    assert (out / "p.jxl").exists()
    monkeypatch.setattr(tra, "encode_to_jxl", lambda src, *a, **k: (str(src), "error", "made up",
                                                                    None))
    _main(tra, *args, "--overwrite", *DELETE, code=1)
    assert (d / "p.png").exists()


def test_the_jxl_of_another_frame_is_not_adopted_without_the_scan(tmp_path):
    """One second, one scene, nearly the same pixels: only the photo's own
    number tells the two frames apart."""
    import jxl_tiff_encoder as enc
    a, b, out = tmp_path / "a" / "x.tif", tmp_path / "b" / "x.tif", tmp_path / "out"
    _tif(a, _pixels())
    _tif(b, _pixels() + 40)
    for f, n in ((a, "1" * 32), (b, "2" * 32)):
        _exiftool("-q", "-overwrite_original", "-DateTimeOriginal=2024:05:01 10:00:00",
                  f"-ExifIFD:ImageUniqueID={n}", f)
        _old(f)
    _main(enc, a.parent, out, "--mode", "0", "--distance", "0.05", "--effort", "1")
    _set_marks(out / "x.jxl", [m for m in _marks(out / "x.jxl")
                               if not m.startswith(("jxlphoto-src", "jxlphoto-codesum"))])
    before = (out / "x.jxl").read_bytes()
    _main(enc, b.parent, out, "--mode", "0", "--distance", "0.05", "--sync", "--provenance",
          "adopt", "--no-adopt-scan", *DELETE, "--delete-skipped", code=1)
    assert b.exists() and (out / "x.jxl").read_bytes() == before


def test_a_smaller_jxl_without_the_masters_private_tags_does_not_let_it_go(tmp_path, capsys):
    import jxl_photo_common as com
    import jxl_recompressor as rec
    import jxl_tiff_encoder as enc
    big = os.urandom(9000)
    for name in ("with", "without"):
        _tif(tmp_path / "t" / f"{name}.tif", _pixels(), extratags=[(50001, 7, len(big), big, True)])
    lib, out = tmp_path / "lib", tmp_path / "out"
    _main(enc, tmp_path / "t", lib, "--mode", "0", "--distance", "0", "--effort", "1")
    for f in lib.glob("*.jxl"):
        assert com._tagbox_read(f), "the master holds its box"
        _old(f)
    args = [lib, out, "--mode", "0", "--distance", "0.05", "--effort", "1", "--sync"]
    _main(rec, *args)
    # The box and its mark both gone: another program rewrote the file.
    jxl = out / "without.jxl"
    data, boxes = jxl.read_bytes(), []
    with open(jxl, "rb") as f:
        for t, start, _head, size in _boxes(data):
            if not (t == b"uuid" and data[start + 8:start + 24] == com.TAGBOX_UUID):
                boxes.append(data[start:start + size])
    st = os.stat(jxl)
    jxl.write_bytes(b"".join(boxes))
    os.utime(jxl, ns=(st.st_atime_ns, st.st_mtime_ns))
    _set_marks(jxl, [m for m in _marks(jxl) if not m.startswith("jxlphoto-tagbox")])
    assert com._tagbox_read(jxl) is None and rec._tagbox_mark_problem(jxl) is None
    _main(rec, *args, *DELETE, "--delete-skipped", code=None)
    assert (lib / "without.jxl").exists()
    # The metadata check would hold it too, one step later: this is the guard's own word.
    assert "the tag box: the new file lost the source's tag box" in capsys.readouterr().out
    assert not (lib / "with.jxl").exists()      # the same run lets a whole one go


def _boxes(data):
    at = 0
    while at < len(data):
        size, head = int.from_bytes(data[at:at + 4], "big"), 8
        if size == 1:
            size, head = int.from_bytes(data[at + 8:at + 16], "big"), 16
        size = size or len(data) - at
        yield data[at + 4:at + 8], at, head, size
        at += size


@pytest.mark.parametrize("mark", ["exif", "matrix"])
def test_only_the_tiffs_own_mark_says_it_is_reduced(tmp_path, mark):
    import jxl_tiff_decoder as dec
    import jxl_tiff_encoder as enc
    lib, out = tmp_path / "lib", tmp_path / "out"
    for name in ("whole", "reduced"):
        _tif(tmp_path / "t" / f"{name}.tif", _pixels())
    _main(enc, tmp_path / "t", lib, "--mode", "0", "--distance", "0", "--effort", "1")
    for f in lib.glob("*.jxl"):
        _old(f)
    args = [lib, out, "--mode", "0", "--sync"]
    _main(dec, *args)
    _set_marks(out / "reduced.tif", [*_marks(out / "reduced.tif"), f"jxlphoto-reduced:{mark}"])
    _main(dec, *args, *DELETE, "--delete-skipped", code=None)
    assert (lib / "reduced.jxl").exists()
    assert not (lib / "whole.jxl").exists()     # the same run lets a whole one go


def test_a_photo_saved_again_is_no_fault_of_its_jxl(tmp_path, monkeypatch):
    import jxl_tiff_encoder as enc
    t, j = _tif(tmp_path / "x.tif", _pixels()), tmp_path / "x.jxl"
    j.write_bytes(b"a sound JXL of the version before")
    enc._source_identity.clear()
    enc._record_source_identity(t)
    _tif(t, _pixels(9))
    os.utime(t)
    monkeypatch.setattr(enc, "_verify_roundtrip_page",
                        lambda *a, **k: (False, "PSNR 9.0 dB — below the 32.0 dB floor"))
    errors = {}
    why = enc._release_pixel_problem(str(t), [((str(t), 0), "ok", str(j), 1.0)],
                                     verify_errors=errors)
    assert "changed since this run read it" in why
    assert j.exists() and not errors
    assert [f.name for f in tmp_path.iterdir() if f.suffix == ".jxl"] == ["x.jxl"]


def test_two_marks_for_one_tag_box_are_refused(tmp_path):
    import jxl_photo_common as com
    import jxl_tiff_encoder as enc
    big = os.urandom(9000)
    _tif(tmp_path / "t" / "x.tif", _pixels(), extratags=[(50001, 7, len(big), big, True)])
    _main(enc, tmp_path / "t", tmp_path / "out", "--mode", "0", "--distance", "0", "--effort", "1")
    jxl = tmp_path / "out" / "x.jxl"
    marks = _marks(jxl)
    true = next(m for m in marks if m.startswith(com.TAGBOX_PREFIX))
    assert com._tagbox_state(jxl, marks) is None
    other = true[:-4] + ("0000" if not true.endswith("0000") else "1111")
    assert "2 different" in com._tagbox_state(jxl, [true, other])
    assert com._tagbox_state(jxl, [true, true]) is None

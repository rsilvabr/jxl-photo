#!/usr/bin/env python3
"""R1 of the 2026-11-30 audit fixes (2.31.1-dev4), part b: "could not read"
is not "nothing there", outside the jbrd box.

  A-008  transcoder: with no jxlinfo answer (missing, or installed and
  A-009  failing) a FLOAT JXL decoded to a 16-bit PNG (A-008) or TIFF (A-009)
         was deleted — "no answer" read as "a full copy". Now the codestream
         header is read in Python (_header_image_info, the owner's decision
         #4); neither answering = keep. Control: an ordinary 16-bit master
         is still deleted without jxlinfo (the header proves it).
  A-004  decoder: --delete-skipped took a decoded TIFF WITHOUT a pixel
         record (decoded before v2.8.1) and retouched since as "not edited"
         and deleted the JXL. Now kept (the owner's decision #7); the sync
         itself judges such a TIFF as before.
  A-007  transcoder: a PNG export retouched and saved by ImageMagick (its
         XMP in a zTXt "Raw profile type xmp") read as "no pixel record",
         and --sync wrote over the retouch. Now the walk goes to IEND and
         XMP it cannot read is asked of ExifTool: REFUSED … EDITED.
  A-043  recompressor keep-smaller: a verbatim copy that failed half-way
  A-143  (OSError) was swallowed — the truncated file counted OK and "up to
         date" for ever. Now the file's error; and a copy that differs by
         one byte is an error (_verbatim_copy_verified, mutation R15).

Real codecs and ExifTool, every fixture in a hostile folder (Japanese, [ ],
a space, %). Pre-fix proof: as part a.
"""

import hashlib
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
sys.path.insert(0, str(REPO))

from _kept_bytecode import RUN  # noqa: E402
import jxl_recompressor as rec  # noqa: E402

real = pytest.mark.skipif(
    any(shutil.which(t) is None for t in ("cjxl", "djxl", "exiftool", "magick")),
    reason="needs cjxl, djxl, exiftool and magick")

HOSTILE = "250118_吾妻山公園_菜の花 [FINAL] 100%off %d"

# Runs a script with shutil.which answering for jxlinfo what the test asks:
# nothing (missing) or a fake that exits 1 (installed, failing).
_LAUNCHER = RUN + '''
import os, shutil, sys
from pathlib import Path
_which = shutil.which
_fake = os.environ.get("R1_FAKE_JXLINFO") or None
shutil.which = lambda n, *a, **k: (_fake if str(n).lower().startswith("jxlinfo")
                                   else _which(n, *a, **k))
script = sys.argv[1]
sys.argv = [script] + sys.argv[2:]
sys.path.insert(0, str(Path(script).parent))
run_script(script)
'''


# ----------------------------------------------------------------- helpers
def _folder(tmp_path, *parts) -> Path:
    d = tmp_path / HOSTILE / "01_Z7"
    for p in parts:
        d = d / p
    d.mkdir(parents=True, exist_ok=True)
    return d


def _md5(p) -> str:
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


def _env(tmp_path, fake_jxlinfo=None):
    e = {**os.environ, "JXLPHOTO_SETTINGS": "", "JXLPHOTO_JXL_THUMB": "0",
         "JXLPHOTO_LOG_DIR": str(tmp_path / "logs")}
    e.pop("R1_FAKE_JXLINFO", None)
    if fake_jxlinfo:
        e["R1_FAKE_JXLINFO"] = str(fake_jxlinfo)
    return e


def _run(tmp_path, script, *args, jxlinfo="real"):
    """jxlinfo: "real", "missing" or "failing"."""
    cmd = [sys.executable]
    fake = None
    if jxlinfo != "real":
        launcher = tmp_path / "r1_launcher.py"
        launcher.write_text(_LAUNCHER, encoding="utf-8")
        cmd.append(str(launcher))
        if jxlinfo == "failing":
            fake = tmp_path / "fakebin" / "jxlinfo.bat"
            fake.parent.mkdir(exist_ok=True)
            fake.write_text("@exit /b 1\r\n", encoding="ascii")
    cmd += [str(REPO / script), *map(str, args)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=900, env=_env(tmp_path, fake),
                       stdin=subprocess.DEVNULL)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def _float_jxl(folder: Path) -> Path:
    h, w = 40, 56
    img = np.random.default_rng(1).uniform(-0.5, 2.0, (h, w, 3)).astype("<f4")
    pfm = folder.parent / "_src.pfm"
    with open(pfm, "wb") as f:
        f.write(f"PF\n{w} {h}\n-1.0\n".encode("ascii"))
        f.write(img[::-1].tobytes())
    jxl = folder / "浮動 [HDR] (1).jxl"
    r = subprocess.run(["cjxl", str(pfm), str(jxl), "-d", "0"], capture_output=True)
    pfm.unlink()
    assert r.returncode == 0, r.stderr
    return jxl


def _master16(tmp_path, folder: Path, stem="DSC_0001 (2) [写真]") -> Path:
    """A real master: a 16-bit TIFF encoded by the encoder (mode 0), the TIFF
    removed (the archive is the only copy)."""
    rng = np.random.default_rng(7)
    a = (np.linspace(0, 65535, 56, dtype=np.float64)[None, :, None]
         * np.ones((40, 1, 3))).astype(np.uint16)
    a[..., 1] = rng.integers(0, 65535, (40, 56), dtype=np.uint16)
    tif = folder / f"{stem}.tif"
    tifffile.imwrite(str(tif), a, photometric="rgb")
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", folder, "--mode", "0", "--workers", "1")
    assert rc == 0, out[-3000:]
    tif.unlink()
    jxl = folder / f"{stem}.jxl"
    assert jxl.exists(), out[-2000:]
    return jxl


# ============================== the header reader itself, against jxlinfo
def _pam(path: Path, depth, maxval, tupl, rng) -> Path:
    a = rng.integers(0, maxval, (24, 32, depth)).astype(">u2" if maxval > 255 else "u1")
    head = f"P7\nWIDTH 32\nHEIGHT 24\nDEPTH {depth}\nMAXVAL {maxval}\n"
    head += "".join(f"TUPLTYPE {t}\n" for t in tupl) + "ENDHDR\n"
    path.write_bytes(head.encode("ascii") + a.tobytes())
    return path


@pytest.mark.skipif(shutil.which("cjxl") is None or shutil.which("jxlinfo") is None,
                    reason="needs cjxl and jxlinfo")
def test_header_reader_agrees_with_jxlinfo_and_never_guesses(tmp_path):
    """_header_image_info (the review of R1): the same answer as jxlinfo on
    one JXL of each kind the gates tell apart, and None — never another
    answer — for a header cut short or bytes that are no JXL. Whoever widens
    what the reader accepts adds its kind here."""
    import re
    from PIL import Image
    import jxl_photo_common as common
    d = _folder(tmp_path, "hdr")
    rng = np.random.default_rng(4)
    srcs = {
        "rgb8": _pam(d / "rgb8.pam", 3, 255, ["RGB"], rng),
        "rgb10": _pam(d / "rgb10.pam", 3, 1023, ["RGB"], rng),
        "rgb12": _pam(d / "rgb12.pam", 3, 4095, ["RGB"], rng),
        "rgb16": _pam(d / "rgb16.pam", 3, 65535, ["RGB"], rng),
        "gray16": _pam(d / "gray16.pam", 1, 65535, ["GRAYSCALE"], rng),
        "rgba16": _pam(d / "rgba16.pam", 4, 65535, ["RGB_ALPHA"], rng),
        "alpha+alpha": _pam(d / "aa.pam", 5, 255, ["RGB", "Alpha", "Alpha"], rng),
        "alpha+depth": _pam(d / "ad.pam", 5, 65535, ["RGB", "Alpha", "Depth"], rng),
        "depth": _pam(d / "dp.pam", 4, 255, ["RGB", "Depth"], rng),
        "spot": _pam(d / "sp.pam", 4, 65535, ["RGB", "SpotColor"], rng),
        "black": _pam(d / "k.pam", 4, 255, ["RGB", "Black"], rng),
        "selection+cfa": _pam(d / "sc.pam", 5, 255, ["RGB", "SelectionMask", "CFA"], rng),
        "thermal": _pam(d / "th.pam", 4, 65535, ["RGB", "Thermal"], rng),
    }
    pfm = d / "float.pfm"
    pfm.write_bytes(b"PF\n32 24\n-1.0\n"
                    + rng.uniform(-0.5, 2.0, (24, 32, 3)).astype("<f4").tobytes())
    srcs["float"] = pfm
    frames = [Image.fromarray(rng.integers(0, 255, (24, 32, 3), dtype=np.uint8))
              for _ in range(3)]
    frames[0].save(d / "anim.png", save_all=True, append_images=frames[1:], duration=100)
    srcs["animation"] = d / "anim.png"
    seen = set()
    for kind, src in srcs.items():
        for dist, extra in (("1", []), ("0", []), ("1", ["--container=1"])):
            jxl = d / f"{kind} 写真 [d{dist}{len(extra)}].jxl"
            r = subprocess.run(["cjxl", str(src), str(jxl), "-d", dist, *extra],
                               capture_output=True, timeout=120)
            if r.returncode != 0:
                continue                       # cjxl 0.13 refuses a lossless float PFM
            text = subprocess.run(["jxlinfo", "-v", str(jxl)], capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=60).stdout
            m = re.search(r"^JPEG XL (image|animation),[^\n]*", text, re.M)
            assert m, (kind, text)
            line = m.group(0)
            want = {"bits": int(re.search(r"\b(\d+)-bit\b", line).group(1)),
                    "float": "float" in line,
                    "extra": re.findall(r"^\s+type: (\w+)", text.split(line, 1)[1], re.M),
                    "animation": m.group(1) == "animation",
                    "preview": bool(int(re.search(r"^Have preview: (\d)", text, re.M).group(1)))}
            got = common._header_image_info(jxl)
            assert got == want, (kind, dist, extra, line)
            seen.add(kind)
            # The gates' own verdict: the header never says LESS than jxlinfo
            # (it says more for CMYK, whose Black channel jxlinfo's line hides).
            for frames_kept in (False, True):
                by_text = common._reduced_by_integer_decode(text, frames_kept)
                by_head = common._reduced_by_header(got, frames_kept)
                assert by_head == by_text or (by_text is None and kind == "black"), \
                    (kind, frames_kept, by_text, by_head)
            # Cut short: None, or the whole file's answer once the header fits.
            data = jxl.read_bytes()
            cut = d / "cut 100%.jxl"
            if data[:2] == b"\xff\x0a":
                for n in range(0, min(len(data), 48)):
                    cut.write_bytes(data[:n])
                    assert common._header_image_info(cut) in (None, got), (kind, n)
    assert seen == set(srcs), set(srcs) - seen
    assert common._reduced_by_header(common._header_image_info(
        d / "rgb16 写真 [d00].jxl"), False) is None           # a full copy, proven
    junk = d / "junk [x].jxl"
    for raw in (b"", b"x", b"\xff", b"\xff\x0a", b"\xff\x0a\x00", b"\x00" * 64,
                b"\x00\x00\x00\x0cJXL \r\n\x87\n",
                b"\x00\x00\x00\x0cJXL \r\n\x87\n\x00\x00\x00\x08jxlc"):
        junk.write_bytes(raw)
        assert common._header_image_info(junk) is None, raw
    assert common._header_image_info(d / "missing.jxl") is None
    for _ in range(3000):                                       # never raises
        junk.write_bytes(b"\xff\x0a" + rng.bytes(int(rng.integers(0, 60))))
        common._header_image_info(junk)


# ================================================= A-008 transcoder, float JXL
@real
@pytest.mark.parametrize("jxlinfo", ["missing", "failing"])
def test_a008_transcoder_float_jxl_without_jxlinfo_is_kept(tmp_path, jxlinfo):
    folder = _folder(tmp_path, "float")
    jxl = _float_jxl(folder)
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", folder, "--force-convert",
                   "--decode", "--format", "png", "--bit-depth", "16", "--mode", "0",
                   "--delete-source", "--delete-confirm-off", "--workers", "1",
                   jxlinfo=jxlinfo)
    assert list(folder.glob("*.png")), out[-3000:]
    assert jxl.exists(), "the float JXL was deleted behind a 16-bit PNG:\n" + out[-3000:]
    assert "floating-point" in out, out[-3000:]


@real
def test_a008_transcoder_float_jxl_with_jxlinfo_is_kept(tmp_path):
    """Control (#622, passes before and after)."""
    folder = _folder(tmp_path, "float")
    jxl = _float_jxl(folder)
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", folder, "--force-convert",
                   "--decode", "--format", "png", "--bit-depth", "16", "--mode", "0",
                   "--delete-source", "--delete-confirm-off", "--workers", "1")
    assert jxl.exists(), out[-3000:]


# ==================================================== A-009 decoder, float JXL
@real
@pytest.mark.parametrize("jxlinfo", ["missing", "failing"])
def test_a009_decoder_float_jxl_without_jxlinfo_is_kept(tmp_path, jxlinfo):
    folder = _folder(tmp_path, "float")
    jxl = _float_jxl(folder)
    rc, out = _run(tmp_path, "jxl_tiff_decoder.py", folder, "--mode", "0",
                   "--delete-source", "--delete-confirm-off", "--workers", "1",
                   jxlinfo=jxlinfo)
    assert list(folder.glob("*.tif")), out[-3000:]
    assert jxl.exists(), "the float JXL was deleted behind a 16-bit TIFF:\n" + out[-3000:]
    assert "floating-point" in out, out[-3000:]
    if jxlinfo == "failing":
        assert "jxlinfo is installed but gave no answer" in out, out[-3000:]


@real
@pytest.mark.parametrize("jxlinfo", ["real", "missing"])
def test_a009_control_ordinary_16bit_master_is_still_deleted(tmp_path, jxlinfo):
    """The header proves a full copy: the gate did not become "never"."""
    folder = _folder(tmp_path, "m")
    jxl = _master16(tmp_path, folder)
    rc, out = _run(tmp_path, "jxl_tiff_decoder.py", folder, "--mode", "0",
                   "--delete-source", "--delete-confirm-off", "--workers", "1",
                   jxlinfo=jxlinfo)
    assert rc == 0, out[-3000:]
    assert list(folder.glob("*.tif")), out[-3000:]
    assert not jxl.exists(), "an ordinary 16-bit master was kept:\n" + out[-3000:]


@real
def test_a008_control_ordinary_16bit_master_png_is_still_deleted(tmp_path):
    folder = _folder(tmp_path, "m")
    jxl = _master16(tmp_path, folder)
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", folder, "--force-convert",
                   "--decode", "--format", "png", "--bit-depth", "16", "--mode", "0",
                   "--delete-source", "--delete-confirm-off", "--workers", "1",
                   jxlinfo="missing")
    assert rc == 0, out[-3000:]
    assert list(folder.glob("*.png")), out[-3000:]
    assert not jxl.exists(), "an ordinary 16-bit master was kept:\n" + out[-3000:]


# ======================================== A-004 decoder, TIFF without pixsum
def _exiftool(tmp_path, *args):
    af = tmp_path / "r1_exiftool.args"
    af.write_text("\n".join(map(str, args)) + "\n", encoding="utf-8")
    try:
        return subprocess.run(["exiftool", "-charset", "filename=utf8", "-@", str(af)],
                              capture_output=True, text=True, encoding="utf-8",
                              errors="replace")
    finally:
        af.unlink()


def _relation(tmp_path, path):
    import json
    r = _exiftool(tmp_path, "-j", "-XMP-dc:Relation", path)
    rel = json.loads(r.stdout)[0].get("Relation") or []
    return [str(t) for t in (rel if isinstance(rel, list) else [rel])]


def _decode_and_retouch(tmp_path, folder, strip_pixsum):
    """mode-1 decode of the master, then a retouch (a black patch) saved by
    "another program" that keeps the XMP; the pixel record removed when
    `strip_pixsum` (a TIFF decoded before v2.8.1). Returns the TIFF."""
    rc, out = _run(tmp_path, "jxl_tiff_decoder.py", folder, "--mode", "1", "--workers", "1")
    assert rc == 0, out[-3000:]
    tif = next((folder / "converted_tiff").glob("*.tif"))
    pix = [t for t in _relation(tmp_path, tif) if t.startswith("jxlphoto-pixsum:")]
    assert pix, "the decoder wrote no pixel record"
    a = tifffile.imread(str(tif), key=0).copy()
    a[: a.shape[0] // 2, : a.shape[1] // 2] = 0
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    edited = work / "edited.tif"
    tifffile.imwrite(str(edited), a, photometric="rgb", compression="zlib")
    xmp = subprocess.run(["exiftool", "-charset", "filename=utf8", "-@", "-"],
                         input=f"-b\n-xmp\n{tif}\n".encode("utf-8"),
                         capture_output=True).stdout
    assert xmp
    (work / "block.xmp").write_bytes(xmp)
    r = _exiftool(tmp_path, "-overwrite_original", f"-xmp<={work / 'block.xmp'}", edited)
    assert r.returncode == 0, r.stderr
    if strip_pixsum:
        r = _exiftool(tmp_path, "-overwrite_original", f"-XMP-dc:Relation-={pix[0]}", edited)
        assert r.returncode == 0, r.stderr
    os.replace(edited, tif)
    now = time.time() + 5
    os.utime(tif, (now, now))
    return tif


@real
def test_a004_delete_skipped_keeps_the_jxl_of_a_tiff_without_pixel_record(tmp_path):
    folder = _folder(tmp_path, "B no-pixsum")
    jxl = _master16(tmp_path, folder)
    tif = _decode_and_retouch(tmp_path, folder, strip_pixsum=True)
    assert not any(t.startswith("jxlphoto-pixsum:") for t in _relation(tmp_path, tif))
    rc, out = _run(tmp_path, "jxl_tiff_decoder.py", folder, "--mode", "1", "--workers", "1",
                   "--sync", "--delete-source", "--delete-skipped", "--delete-confirm-off")
    assert jxl.exists(), "the JXL was deleted behind a TIFF nothing proves unedited:\n" \
        + out[-3000:]
    assert "no pixel record" in out, out[-3000:]
    # The dry run says the same.
    rc, out = _run(tmp_path, "jxl_tiff_decoder.py", folder, "--mode", "1", "--workers", "1",
                   "--sync", "--delete-source", "--delete-skipped", "--delete-confirm-off",
                   "--dry-run")
    assert "no pixel record" in out, out[-3000:]
    assert jxl.exists()


@real
def test_a004_control_edited_tiff_with_pixel_record_keeps_the_jxl(tmp_path):
    folder = _folder(tmp_path, "C pixsum")
    jxl = _master16(tmp_path, folder)
    _decode_and_retouch(tmp_path, folder, strip_pixsum=False)
    rc, out = _run(tmp_path, "jxl_tiff_decoder.py", folder, "--mode", "1", "--workers", "1",
                   "--sync", "--delete-source", "--delete-skipped", "--delete-confirm-off")
    assert jxl.exists(), out[-3000:]
    assert "EDITED" in out, out[-3000:]


@real
def test_a004_control_sync_without_delete_is_as_before(tmp_path):
    """No delete: a TIFF without a pixel record and newer than its JXL is
    still a plain sync skip (the edit is not overwritten, nothing refused)."""
    folder = _folder(tmp_path, "D sync")
    jxl = _master16(tmp_path, folder)
    tif = _decode_and_retouch(tmp_path, folder, strip_pixsum=True)
    before = _md5(tif)
    rc, out = _run(tmp_path, "jxl_tiff_decoder.py", folder, "--mode", "1", "--workers", "1",
                   "--sync")
    assert rc == 0, out[-3000:]
    assert _md5(tif) == before and jxl.exists()
    assert "SKIP" in out, out[-3000:]


# =========================================== A-007 a PNG retouched by magick
@real
def test_a007_png_export_retouched_by_imagemagick_is_refused(tmp_path):
    folder = _folder(tmp_path, "png")
    jxl = _master16(tmp_path, folder)
    argv = [folder, "--force-convert", "--decode", "--format", "png", "--bit-depth", "16",
            "--mode", "0", "--workers", "1"]
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", *argv)
    assert rc == 0, out[-3000:]
    png = jxl.with_suffix(".png")
    assert png.exists()
    # The retouch: ImageMagick reads and writes plain paths (it globs [ ] and
    # formats % in what it writes); the XMP it carries lands in a zTXt.
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    shutil.copy2(png, work / "in.png")
    r = subprocess.run(["magick", str(work / "in.png"), "-negate", str(work / "out.png")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    data = (work / "out.png").read_bytes()
    assert b"zTXt" in data or b"tEXt" in data, "fixture: ImageMagick kept no text chunk"
    os.replace(work / "out.png", png)
    retouched = _md5(png)
    t = time.time() + 30
    os.utime(jxl, (t, t))                      # the master was written again
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", *argv, "--sync")
    assert _md5(png) == retouched, "the retouched export was overwritten:\n" + out[-3000:]
    assert "EDITED" in out, out[-3000:]


# ========================================= A-043 / A-143 keep-smaller copy
_REAL_COPY2 = shutil.copy2


def _lossless_noise_jxl(folder: Path) -> Path:
    from PIL import Image
    png = folder.parent / "_noise.png"
    Image.fromarray(np.random.default_rng(3).integers(0, 255, (48, 64, 3),
                                                      dtype=np.uint8)).save(png)
    jxl = folder / "写真 (2) [a].jxl"
    r = subprocess.run(["cjxl", str(png), str(jxl), "-d", "0", "-e", "9",
                        "--container=1"], capture_output=True, timeout=120)
    png.unlink()
    assert r.returncode == 0, r.stderr
    return jxl


def _rec_main(monkeypatch, folder):
    monkeypatch.setattr(sys, "argv", [
        "jxl_recompressor.py", str(folder), "--mode", "1", "--distance", "0",
        "--effort", "1", "--workers", "1", "--no-preflight", "--on-unknown", "convert"])
    try:
        rec.main()
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    return 0


def _copy_fails(monkeypatch, src: Path, how):
    real_copy2 = shutil.copy2
    hits = []

    def copy2(a, b, *k, **kw):
        if Path(a) == src and not hits:
            hits.append(str(b))
            data = Path(a).read_bytes()
            if how == "half":
                Path(b).write_bytes(data[: len(data) // 2])
                raise OSError(28, "No space left on device")
            flipped = bytearray(data)
            flipped[len(flipped) // 2] ^= 0x01
            Path(b).write_bytes(bytes(flipped))
            return str(b)
        return real_copy2(a, b, *k, **kw)

    monkeypatch.setattr(shutil, "copy2", copy2)
    return hits


@real
def test_a043_keep_smaller_copy_that_fails_is_an_error(tmp_path, monkeypatch, caplog):
    folder = _folder(tmp_path, "rec")
    src = _lossless_noise_jxl(folder)
    final = folder / rec.CONVERTED_JXL_FOLDER / src.name
    hits = _copy_fails(monkeypatch, src, "half")
    caplog.set_level("INFO", logger=rec.logger.name)
    rc = _rec_main(monkeypatch, folder)
    assert hits, "fixture: the re-encode was smaller, keep-smaller never copied:\n" \
        + caplog.text[-2000:]
    assert not final.exists(), "a half copy took the final name"
    assert rc not in (0, None), rc
    # The next run copies again — never "SKIP (exists)".
    monkeypatch.setattr(shutil, "copy2", _REAL_COPY2)
    caplog.clear()
    rc2 = _rec_main(monkeypatch, folder)
    assert rc2 in (0, None), caplog.text[-2000:]
    assert final.exists() and _md5(final) == _md5(src)
    assert "SKIP (exists)" not in caplog.text


@real
def test_a143_keep_smaller_copy_one_byte_off_is_an_error(tmp_path, monkeypatch):
    folder = _folder(tmp_path, "rec")
    src = _lossless_noise_jxl(folder)
    final = folder / rec.CONVERTED_JXL_FOLDER / src.name
    hits = _copy_fails(monkeypatch, src, "flip")
    rc = _rec_main(monkeypatch, folder)
    assert hits
    assert not final.exists(), "a copy that is not the source byte for byte was kept"
    assert rc not in (0, None), rc


#!/usr/bin/env python3
"""T0, second pass: what comes after a mend. Menu 6 changes the bytes of a JXL,
and a TIFF or a JPEG made from it names it by them.

A TIFF that came back from another program's JXL, synced onto it once menu 6 had
mended it, wrote the master over, exit 0 (so did a small picture put in by menu 6
since 2.16); a JPEG exported from it did the same with --overwrite after its folder
was renamed. Real codecs; every path has Japanese, [ ], a space, %.
"""
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest
from _icc_fixtures import romm_toe_icc

import jxl_jpeg_transcoder as tra
import jxl_photo_common as com
import jxl_recompressor as rec
import jxl_tiff_encoder as enc

REPO = Path(__file__).resolve().parent.parent
HOSTILE = "250118_吾妻山公園 [FINAL] 100%off"
_TOOLS = ("cjxl", "djxl", "exiftool", "magick", "jxlinfo")
pytestmark = pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                                reason=f"needs {', '.join(_TOOLS)} on PATH")
DAY = 86400


def _run(tmp_path, script, *args, ok=(0,)):
    env = {**os.environ, "JXLPHOTO_LOG_DIR": str(tmp_path / "logs"), "JXLPHOTO_JXL_THUMB": "0"}
    r = subprocess.run([sys.executable, str(REPO / f"{script}.py"), *map(str, args)],
                       capture_output=True, check=False, text=True, encoding="utf-8",
                       errors="replace", timeout=900, env=env, stdin=subprocess.DEVNULL)
    assert r.returncode in ok, (r.stdout + r.stderr)[-6000:]
    return r.stdout + r.stderr


def _picture(h=900, w=1300):
    y, x = np.mgrid[0:h, 0:w]
    a = np.stack([x * 65535 / w, y * 65535 / h, (np.sin(x / 40) * np.cos(y / 55) + 1) * 30000], -1)
    part = slice(h // 4, h // 2), slice(w // 4, w // 2)
    a[part] = a[part][::-1, ::-1]
    return np.clip(a + np.random.default_rng(3).normal(0, 300, a.shape), 0, 65535).astype("uint16")


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    """JXLs as cjxl writes them (compressed EXIF, so IrfanView shows none), all a month old."""
    if not all(shutil.which(t) for t in _TOOLS):
        pytest.skip("needs the codecs")
    import imagecodecs
    from PIL import Image
    d = tmp_path_factory.mktemp("made")
    a, out = _picture(), {}
    (d / "toe.icc").write_bytes(romm_toe_icc())

    def one(name, src, *args, icc=None, turn=1):
        r = rec._run_exiftool_argfile(
            ["-overwrite_original", "-Model=NIKON Z f", "-DateTimeOriginal=2024:09:24 10:21:13",
             f"-Orientation#={turn}", "-XMP-dc:Description=菜の花"]
            + ([f"-icc_profile<={icc}"] if icc else []) + [str(src)])
        assert r.returncode == 0, r.stderr
        out[name] = d / f"{name}.jxl"
        r = subprocess.run(["cjxl", str(src), str(out[name]), *args], capture_output=True,
                           check=False)
        assert r.returncode == 0, r.stderr[-400:]
    png, jpg = d / "a.png", d / "a.jpg"
    png.write_bytes(imagecodecs.png_encode(a))
    one("lossless", png, "-d", "0", "-e", "1")
    one("lossy", png, "-d", "1", "-e", "3")
    one("lossy_table_curve", png, "-d", "1", "-e", "3", icc=d / "toe.icc")
    Image.fromarray((a >> 8).astype("uint8")).save(jpg, quality=95)
    one("turned", jpg, "-d", "1", "-e", "3", "--lossless_jpeg=0", turn=6)
    one("lossy_8_bits", jpg, "-d", "1", "-e", "3", "--lossless_jpeg=0")
    return out


class Lib:
    def __init__(self, made, tmp_path, name):
        self.tmp, self.top = tmp_path, tmp_path / HOSTILE
        self.top.mkdir()
        self.place(self.top)
        self.jxl.parent.mkdir()
        shutil.copyfile(made[name], self.jxl)
        os.utime(self.jxl, (time.time() - 30 * DAY,) * 2)

    def place(self, top):
        self.top = top
        self.jxl, self.tif = top / "J" / "p (1).jxl", top / "T" / "p (1).tif"

    def back(self, *args):
        _run(self.tmp, "jxl_tiff_decoder", self.jxl.parent, self.tif.parent, "--mode", "2", *args)
        assert self.tif.is_file()

    def mend(self, policy="keep"):
        was = self.jxl.read_bytes()
        log = _run(self.tmp, "jxl_recompressor", self.jxl.parent, "--mode", "0",
                   "--refresh-explorer-thumbnails", "--explorer-thumbnail", policy)
        assert self.jxl.read_bytes() != was, log[-2000:]

    def rename(self):
        self.top.rename(self.top.with_name("renamed 旅 [2]"))
        self.place(self.top.with_name("renamed 旅 [2]"))

    def sync(self, *args, ok=(0,)):
        return _run(self.tmp, "jxl_tiff_encoder", self.tif.parent, self.jxl.parent, "--mode", "2",
                    "--distance", "0.1", "--effort", "3", "--no-preflight", *args, ok=ok)


# ----------------------------------------------------------- the TIFF that came back
@pytest.mark.parametrize("name, policy, args", [
    *((n, p, ("--sync",)) for n in ("lossless", "lossy", "lossy_table_curve", "turned")
      for p in ("keep", "on", "")), ("lossless", "keep", ()), ("lossy", "keep", ())])
def test_a_sync_of_the_tiff_never_writes_the_master_over(made, tmp_path, name, policy, args):
    lib = Lib(made, tmp_path, name)
    lib.back()
    if policy:
        lib.mend(policy)
    master = lib.jxl.read_bytes()
    log = lib.sync(*args)
    assert lib.jxl.read_bytes() == master, log[-3000:]
    assert "decoded from this JXL and not changed" in log


def test_so_after_the_folder_was_renamed(made, tmp_path):
    lib = Lib(made, tmp_path, "lossy")
    lib.back()
    lib.mend()
    lib.rename()
    master = lib.jxl.read_bytes()
    log = lib.sync("--sync")
    assert lib.jxl.read_bytes() == master, log[-3000:]


@pytest.mark.parametrize("edit", ["picture", "caption"])
def test_a_tiff_that_was_worked_on_is_still_encoded(made, tmp_path, edit):
    import tifffile
    lib = Lib(made, tmp_path, "lossless")
    lib.back("--compression", "none")
    lib.mend()
    if edit == "picture":
        with tifffile.TiffFile(str(lib.tif)) as t:
            at, n = t.pages[0].dataoffsets[0], t.pages[0].databytecounts[0]
            assert t.pages[0].compression == 1
        with open(lib.tif, "r+b") as f:
            f.seek(at + n // 2)
            f.write(bytes(4000))
    else:
        assert rec._run_exiftool_argfile(["-overwrite_original", "-XMP-dc:Title=x",
                                          str(lib.tif)]).returncode == 0
    master = lib.jxl.read_bytes()
    assert "1 reconverted" in lib.sync("--sync")
    assert lib.jxl.read_bytes() != master


def test_another_version_of_the_photo_is_not_its_jxl(made, tmp_path):
    """The TIFF came from the lossless one; a lossy one lies there now, just as old."""
    lib = Lib(made, tmp_path, "lossless")
    lib.back()
    shutil.copyfile(made["lossy"], lib.jxl)
    os.utime(lib.jxl, (time.time() - 30 * DAY,) * 2)
    lib.mend()
    assert enc._own_decode(lib.tif, [(lib.jxl, 0)]) is False


def test_two_versions_of_djxl_are_one_decode_and_two_encodes_are_not(made):
    pages = list(com._decoded_pages(enc._G, [made["lossy"]]))
    one = pages[0].astype(int) + np.random.default_rng(1).integers(-1, 2, pages[0].shape)
    one = np.clip(one, 0, 65535).astype("uint16")
    assert com._is_their_decode(enc._G, [made["lossy"]], lambda i: one) is True
    other = next(com._decoded_pages(enc._G, [made["lossless"]]))
    assert com._is_their_decode(enc._G, [made["lossy"]], lambda i: other) is False
    assert com._is_their_decode(enc._G, [made["lossy"]], lambda i: other[:, ::-1]) is False
    assert com._is_their_decode(enc._G, [made["lossy"]], lambda i: pages[0][:-1]) is False
    assert com._is_their_decode(enc._G, [made["lossy_table_curve"]], lambda i: other) is None


def _spot(a, by, size=20):
    """The page with one spot healed: every value of it moved by `by`."""
    b, at = a.astype(int), (slice(300, 300 + size), slice(400, 400 + size))
    b[at] += np.where(b[at] > 30000, -by, by)
    return b.astype(a.dtype)


def test_what_two_versions_of_djxl_do_and_what_an_edit_does(made):
    """Measured: 0.11.2 against 0.13.0. 8 bits: a third of the values one step apart, for
    0.12 began to dither them (in the mean 144 of 65535, more than a healed spot). 16 bits:
    1, and near black, 9 times in 45 megapixels, 0 against 349."""
    def same(name, a):
        return com._is_their_decode(enc._G, [made[name]], lambda i: a)
    eight = next(com._decoded_pages(enc._G, [made["lossy_8_bits"]]))
    assert not (eight % 257).any()
    rng = np.random.default_rng(5)
    dithered = np.clip(eight.astype(int) + 257 * rng.choice([-1, 0, 1], eight.shape,
                                                          p=[1 / 6, 2 / 3, 1 / 6]), 0, 65535)
    dithered = dithered.astype("uint16")
    assert same("lossy_8_bits", dithered) is True
    assert same("lossy_8_bits", _spot(eight, 257 * 3)) is False
    assert same("lossy_8_bits", _spot(dithered, 257 * 3, size=1)) is False

    lossy = next(com._decoded_pages(enc._G, [made["lossy"]]))
    assert same("lossy", _spot(lossy, 300)) is False
    assert same("lossy", _spot(lossy, 5000, size=1)) is False
    # One without loss is the same in every version: one step in one pixel is another file.
    lossless = next(com._decoded_pages(enc._G, [made["lossless"]]))
    assert same("lossless", lossless) is True and same("lossless", _spot(lossless, 1, 1)) is False


def test_a_few_values_near_black_are_the_rounding(made):
    a = np.full((400, 400, 3), 30000, "uint16")
    a[:100] = 0
    b = a.copy()
    b[0, :3] = 349
    assert com._one_decode(a, b) and com._one_decode(b, a)
    b[0, 3:9] = 349
    assert not com._one_decode(a, b)                # a healed spot in the dark
    b = a.copy()
    b[0, 0, 0] = 3000
    assert not com._one_decode(a, b)


@pytest.mark.parametrize("name", ["lossless", "lossy_table_curve"])
def test_a_question_that_cannot_be_asked_writes_nothing_over(made, tmp_path, monkeypatch, name):
    """No memory, a full temp disk (djxl ends with 1 and its own words for both), a djxl that
    does not end or a JXL that is damaged: no answer, so the master stays, and it is said."""
    lib = Lib(made, tmp_path, name)
    lib.back()
    lib.mend()
    said, js = [], [(lib.jxl, 0)]
    monkeypatch.setattr(enc.logger, "warning", lambda m, *a: said.append(m))
    for e in (MemoryError("x"), subprocess.TimeoutExpired("djxl", 9), OSError("x"),
              RuntimeError("djxl: Failed to create image frame."), ValueError("x")):
        def fails(*a, _e=e, **k):
            raise _e
        monkeypatch.setattr(enc, "_decode_jxl_for_verify", fails)
        said.clear()
        assert enc._own_decode(lib.tif, js) is True and "kept as it is" in said[0], e


def _exclusive(path):
    """`path` held open by somebody who shares nothing: every other open fails."""
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32")
    k.CreateFileW.restype = wintypes.HANDLE
    h = k.CreateFileW(str(path), 0x80000000, 0, None, 3, 0, None)
    assert h not in (None, wintypes.HANDLE(-1).value)
    return lambda: k.CloseHandle(wintypes.HANDLE(h))


@pytest.mark.parametrize("name, mend", [("lossless", True), ("lossless", False),
                                        ("lossy_table_curve", True)])
def test_an_exiftool_that_fails_writes_nothing_over(made, tmp_path, monkeypatch, name, mend):
    """Ended from outside, out of memory, too slow: the answer is missing, not empty. Each
    request of the decision alone, then all of them. And it is told from a real change."""
    lib = Lib(made, tmp_path, name)
    lib.back()
    if mend:
        lib.mend()
    js, said, at, bad = [(lib.jxl, 0)], [], [0, 0], [None]
    monkeypatch.setattr(enc.logger, "warning", lambda m, *a: said.append(m))
    monkeypatch.setattr(com, "_exiftool_via_server", lambda *a, **k: None)
    real = enc._run_captured

    def run(cmd, timeout, *a, **k):
        if "exiftool" not in str(cmd[0]).lower():
            return real(cmd, timeout, *a, **k)
        at[0] += 1
        if at[1] not in (0, at[0]):
            return real(cmd, timeout, *a, **k)
        if isinstance(bad[0], Exception):
            raise bad[0]
        text = "" if k.get("text") else b""
        return subprocess.CompletedProcess(cmd, bad[0], text, text)
    monkeypatch.setattr(enc, "_run_captured", run)
    at[1] = -1
    assert enc._own_decode(lib.tif, js) is True and not said
    n = at[0]
    assert n >= 2
    for bad[0] in (1, 0, 0xC000013A, subprocess.TimeoutExpired("exiftool", 9), OSError("x")):
        for at[1] in range(n + 1):
            at[0] = 0
            assert enc._own_decode(lib.tif, js) is True, (bad[0], at[1])
    assert any("the JXL is kept as it is" in x for x in said)
    at[1] = -1
    _rate(lib.tif, "-XMP-dc:Title=x")
    assert enc._own_decode(lib.tif, js) is False


@pytest.mark.skipif(os.name != "nt", reason="Windows' locks")
@pytest.mark.parametrize("which", ["jxl", "tif"])
@pytest.mark.parametrize("mend", [True, False])
def test_a_file_that_is_locked_for_a_moment_is_no_change(made, tmp_path, monkeypatch, which, mend):
    lib = Lib(made, tmp_path, "lossless")
    lib.back()
    if mend:
        lib.mend()
    said = []
    monkeypatch.setattr(enc.logger, "warning", lambda m, *a: said.append(m))
    free = _exclusive(getattr(lib, which))
    try:
        assert enc._own_decode(lib.tif, [(lib.jxl, 0)]) is True
    finally:
        free()
    assert said and "kept as it is" in said[0]
    # A JXL that is not there is another thing: it is to be made.
    lib.jxl.unlink()
    assert enc._own_decode(lib.tif, [(lib.jxl, 0)]) is False


def test_a_turned_photo_turned_again_in_the_tiff(made, tmp_path):
    """It came back upright; the tag somebody sets then can be the very one the JXL has."""
    lib = Lib(made, tmp_path, "turned")
    lib.back()
    assert enc._own_decode(lib.tif, [(lib.jxl, 0)]) is True
    assert rec._run_exiftool_argfile(["-overwrite_original", "-IFD0:Orientation#=6",
                                      str(lib.tif)]).returncode == 0
    assert enc._own_decode(lib.tif, [(lib.jxl, 0)]) is False


def _rate(path, *what):
    r = rec._run_exiftool_argfile(["-overwrite_original", "-P", *what, str(path)])
    assert r.returncode == 0, r.stderr


def test_a_rating_that_came_into_the_jxl_later_is_not_lost(made, tmp_path):
    """With its date kept, so the TIFF is still the newer one."""
    lib = Lib(made, tmp_path, "lossless")
    lib.back()
    _rate(lib.jxl, "-XMP:Rating=5", "-XMP-dc:Title=海")
    master = lib.jxl.read_bytes()
    log = lib.sync("--sync")
    assert lib.jxl.read_bytes() == master, log[-3000:]
    # What was changed in the TIFF too is somebody's work: encoded.
    _rate(lib.tif, "-XMP-dc:Description=changed")
    os.utime(lib.tif)
    lib.sync("--sync")
    assert lib.jxl.read_bytes() != master


def test_a_smaller_copy_is_refused_in_a_renamed_folder_too(made, tmp_path):
    """An 8-bit decode without its mark, as older versions wrote them."""
    lib = Lib(made, tmp_path, "lossless")
    lib.back("--depth", "8")
    packet = re.search(rb"jxlphoto-reduced:[^<]*", lib.tif.read_bytes())
    data = lib.tif.read_bytes()
    lib.tif.write_bytes(data.replace(packet.group(), b"x" * len(packet.group())))
    lib.mend()
    lib.rename()
    master = lib.jxl.read_bytes()
    log = lib.sync("--sync", ok=(1,))
    assert lib.jxl.read_bytes() == master and "holds 8 bits" in log, log[-3000:]


# ----------------------------------------------------------------- the exported JPEG
@pytest.mark.parametrize("mend", [True, False])
def test_an_export_never_replaces_the_jxl_it_came_from(made, tmp_path, mend):
    lib = Lib(made, tmp_path, "lossless")
    _run(tmp_path, "jxl_jpeg_transcoder", lib.jxl.parent, lib.top / "P", "--mode", "2",
         "--decode", "--force-convert", "--format", "jpeg")
    if mend:
        lib.mend()
    lib.rename()
    master = lib.jxl.read_bytes()
    log = _run(tmp_path, "jxl_jpeg_transcoder", lib.top / "P", lib.jxl.parent, "--mode", "2",
               "--from-jpeg", "--distance", "1", "--force-convert", "--overwrite", ok=(1,))
    assert lib.jxl.read_bytes() == master, log[-3000:]
    assert "never done, even with --overwrite" in " ".join(log.split())


def test_what_the_rule_leaves_as_it_was(made, tmp_path):
    """The user's own JPEG, and an export over the JXL that was made from it."""
    from PIL import Image
    own = tmp_path / "写真 [1].jpg"
    Image.fromarray(np.zeros((16, 16, 3), "uint8")).save(own)
    nobody = {"src": None, "srcsum": None}
    assert tra._export_over_master_why(own, made["lossless"], nobody) is None
    assert tra._run_exiftool_argfile(["-overwrite_original", "-XMP-dc:Relation=jxlphoto-src:"
                                      + "a" * 16, str(own)]).returncode == 0
    assert "names no source" in tra._export_over_master_why(own, made["lossless"], nobody)
    mine = {"src": tra._source_path_id(own), "srcsum": "1" * 16}
    assert tra._export_over_master_why(own, made["lossless"], mine) is None


# ----------------------------------------------------------------- the mend itself
def _box(typ, payload):
    return struct.pack(">I4s", 8 + len(payload), typ) + payload


SIG = _box(b"JXL ", b"\r\n\x87\n") + _box(b"ftyp", b"jxl \0\0\0\0jxl ")
TIFF = b"II*\0" + struct.pack("<IHHHI4sI", 8, 1, 0x0112, 3, 1, b"\1\0\0\0", 0)


@pytest.mark.parametrize("payload, mended", [
    (bytes(4) + TIFF, True), (b"\0\0\0\6Exif\0\0" + TIFF, True),
    (b"\0\0\0\x08abcdefgh" + TIFF, False), (b"\0\0\0\6Exif\1\0" + TIFF, False)],
    ids=["plain", "six", "eight strange", "six strange"])
@pytest.mark.parametrize("packed", [True, False])
def test_no_byte_of_the_exif_box_is_lost_without_a_word(tmp_path, monkeypatch, payload,
                                                        mended, packed):
    import imagecodecs
    monkeypatch.setattr(rec, "EXPLORER_THUMBNAIL", "keep")
    f = tmp_path / HOSTILE / "x.jxl"
    f.parent.mkdir()
    (tmp_path / "s.png").write_bytes(imagecodecs.png_encode(_picture(40, 40)))
    subprocess.run(["cjxl", str(tmp_path / "s.png"), str(tmp_path / "s.jxl"), "-d", "0",
                    "--container=0"], check=True, capture_output=True)
    exif = (_box(b"brob", b"Exif" + imagecodecs.brotli_encode(payload)) if packed
            else _box(b"Exif", payload))
    f.write_bytes(SIG + _box(b"uuid", bytes(2000)) + exif
                  + _box(b"jxlc", (tmp_path / "s.jxl").read_bytes()))
    raw = f.read_bytes()
    status, why = rec._refresh_one_thumbnail(f, False)
    if mended:
        assert status == "reordered" and _box(b"Exif", bytes(4) + TIFF) in f.read_bytes(), why
    else:
        assert status == "skipped" and "holds more than the EXIF" in why
        assert f.read_bytes() == raw


@pytest.mark.parametrize("n", range(4, 10))
def test_a_stump_of_an_exif_block_is_not_shown(tmp_path, n):
    f = tmp_path / "x.jxl"
    f.write_bytes(SIG + _box(b"Exif", bytes(4) + TIFF[:n]) + _box(b"jxlc", b"\xff\x0a" + b"c" * 50))
    assert com._exif_place(f)[0] == "unread"


@pytest.mark.skipif(os.name != "nt", reason="Windows' marks")
def test_the_day_it_was_made_and_hidden_stay(made, tmp_path, monkeypatch):
    import ctypes
    import stat
    monkeypatch.setattr(rec, "EXPLORER_THUMBNAIL", "keep")
    f = tmp_path / "x [1].jxl"
    shutil.copyfile(made["lossless"], f)
    born = f.stat().st_ctime_ns
    time.sleep(1.1)
    ctypes.WinDLL("kernel32").SetFileAttributesW(str(f), 0x2)
    assert rec._refresh_one_thumbnail(f, False)[0] == "reordered"
    assert f.stat().st_ctime_ns == born
    assert f.stat().st_file_attributes & stat.FILE_ATTRIBUTE_HIDDEN


@pytest.mark.skipif(os.name != "nt", reason="Windows' creation date")
def test_the_sweep_of_another_run_leaves_the_living_copy(made, tmp_path, monkeypatch):
    """S-1: the sweep goes by the newest date of a leftover. A copy that had the old day of
    birth before it took its place was swept while it was flushed."""
    import ctypes
    from ctypes import wintypes
    monkeypatch.setattr(rec, "EXPLORER_THUMBNAIL", "keep")
    f = tmp_path / "x [1].jxl"
    shutil.copyfile(made["lossless"], f)
    k = ctypes.WinDLL("kernel32")
    k.CreateFileW.restype = wintypes.HANDLE
    h = k.CreateFileW(str(f), 0x100, 7, None, 3, 0, None)
    old = int((time.time() - 300 * DAY + 11644473600) * 1e7)
    k.SetFileTime(wintypes.HANDLE(h), ctypes.byref(
        wintypes.FILETIME(old & 0xFFFFFFFF, old >> 32)), None, None)
    k.CloseHandle(wintypes.HANDLE(h))
    os.utime(f, (time.time() - 200 * DAY,) * 2)
    born, swept = f.stat().st_ctime_ns, []

    def with_a_sweep(real):
        def meanwhile(*a, **k_):
            swept.append(rec._sweep_orphan_temps([f]))
            return real(*a, **k_)
        return meanwhile
    for name in ("_flush_to_disk", "_changed_since"):
        monkeypatch.setattr(rec, name, with_a_sweep(getattr(rec, name)))
    status, why = rec._refresh_one_thumbnail(f, False)
    assert status == "reordered" and swept == [0, 0], why
    assert f.stat().st_ctime_ns == born


def test_a_photo_whose_small_page_was_left_out(tmp_path):
    """A camera export with its small preview page: the master has no JXL for that page, the
    decoder makes it again. The master has no History, and its bytes are others since."""
    import tifffile
    lib = Lib({"own": __file__}, tmp_path, "own")
    lib.jxl.unlink()
    src = lib.top / "S" / "p (1).tif"
    src.parent.mkdir()
    a = _picture()
    with tifffile.TiffWriter(src) as t:
        t.write(a, photometric="rgb", metadata=None, software="Capture One")
        t.write((a[::8, ::8] >> 8).astype("uint8"), photometric="rgb", metadata=None,
                subfiletype=1)
    _run(tmp_path, "jxl_tiff_encoder", src.parent, lib.jxl.parent, "--mode", "2",
         "--distance", "0", "--effort", "1", "--no-preflight")
    _rate(lib.jxl, "-XMP-xmpMM:History=")
    os.utime(lib.jxl, (time.time() - 30 * DAY,) * 2)
    assert b"jxlphoto-droppedpage:1" in com._jxl_plain_boxes(lib.jxl)[1]
    lib.back()
    with tifffile.TiffFile(lib.tif) as t:
        assert len(t.pages) == 2
    _rate(lib.jxl, "-XMP:Rating=4")
    assert enc._own_decode(lib.tif, [(lib.jxl, 0)]) is True

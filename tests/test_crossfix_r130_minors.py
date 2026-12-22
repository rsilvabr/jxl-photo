"""Round 130 (2.31.3-dev4), the minors of round 129's check: #1126, the
decoder waits a moment for its own new TIFF when another program holds it at
the second write; #1127, a JXL whose Exif box is compressed (cjxl's own) is
restamped and adopted again, the box left as it is."""
import os
import struct
import subprocess
import sys

import pytest

from _r129_helpers import (HOSTILE, SCRIPTS, Round, dated, env, load, needs_tools, own, page,
                           relation, tag, tiff)
from test_crossfix_r129_neighbours import boxes

windows_only = pytest.mark.skipif(os.name != "nt", reason="share modes are Windows'")

# The decoder with another program's open file arranged at one moment: right
# after ExifTool's last write, before the note goes in.
_CHILD = r"""
import ctypes, importlib, os, signal, sys, threading, time
from ctypes import wintypes
sys.path.insert(0, sys.argv[1])
how, share, secs = sys.argv[2].split(",")
m = importlib.import_module("jxl_tiff_decoder")
real, state = m._patch_plain_notes, {}
def held(path, plans):
    t0 = time.monotonic()
    if how == "hold":
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateFileW.restype = wintypes.HANDLE
        k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                  wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
                                  wintypes.HANDLE]
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        h = k.CreateFileW(str(path), 0x80000000, int(share), None, 3, 0, None)
        assert h not in (None, wintypes.HANDLE(-1).value)
        if float(secs):
            threading.Timer(float(secs), lambda: k.CloseHandle(h)).start()
    elif how == "gone":
        os.replace(path, str(path) + ".moved")
    elif how == "ctrl_c":
        def refuse(f, mode="r", *a, **kw):         # held for half a second, Ctrl+C meanwhile
            if mode == "r+b" and str(f) == str(path) and time.monotonic() - t0 < 0.5:
                if not state.get("sent"):
                    state["sent"] = True
                    signal.raise_signal(signal.SIGINT)
                raise PermissionError(13, "Permission denied")
            return open(f, mode, *a, **kw)
        m.open = refuse
    try:
        return real(path, plans)
    finally:
        print(f"HELD-FOR {time.monotonic() - t0:.2f}", flush=True)
m._patch_plain_notes = held
sys.argv = ["jxl_tiff_decoder.py"] + sys.argv[3:]
try:
    m.main()
except KeyboardInterrupt:
    sys.exit(130)
"""


def _decode(r, how, *args):
    p = subprocess.run([sys.executable, "-c", _CHILD, str(SCRIPTS), how, str(r.jxl), str(r.back),
                        "--workers", "1", *map(str, args)], stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=600, env=env(r.tmp))
    out = p.stdout + p.stderr
    waited = [float(ln.split()[1]) for ln in out.splitlines() if ln.startswith("HELD-FOR")]
    return p.returncode, out, waited


def _archived(tmp_path):
    r = Round(tmp_path, {"scan": tiff([page("Canon", "lsi1", full=True),
                                       page("Canon", "lsi1")], high=True)})
    assert r.archive() == 0 and not list(r.src.glob("*.tif")), r.out[-3000:]
    r.back = tmp_path / HOSTILE / "back"
    return r


# ------------------------------------------------ #1126

@needs_tools
@windows_only
@pytest.mark.parametrize("share", [1, 0], ids=["others_may_read", "nobody_may"])
def test_a_new_tiff_held_for_a_moment_is_waited_for(tmp_path, share):
    r = _archived(tmp_path)
    for secs in (0.05, 0.4, 1.5):
        rc, out, waited = _decode(r, f"hold,{share},{secs}", "--overwrite")
        assert rc == 0, out[-3000:]
        assert not r.differences("scan"), secs
        assert waited[0] < 1.95 and waited[0] >= secs - 0.1, (secs, waited)
        assert not list(r.back.glob("*.tmp"))


@needs_tools
@windows_only
def test_a_new_tiff_held_for_a_moment_in_staging(tmp_path):
    r = _archived(tmp_path)
    rc, out, _w = _decode(r, "hold,1,0.4", "--staging", tmp_path / "staging 旅 [1]")
    assert rc == 0, out[-3000:]
    assert not r.differences("scan")


@needs_tools
@windows_only
def test_a_new_tiff_shared_for_everything_is_not_waited_for(tmp_path):
    r = _archived(tmp_path)
    rc, out, waited = _decode(r, "hold,7,0")
    assert rc == 0 and waited[0] < 0.6, (waited, out[-3000:])
    assert not r.differences("scan")


@needs_tools
@windows_only
@pytest.mark.parametrize("share", [1, 0], ids=["others_may_read", "nobody_may"])
def test_a_new_tiff_held_for_good_is_an_error_that_says_so(tmp_path, share):
    """The JXLs stay, also in a run that deletes; the next run is exact."""
    r = _archived(tmp_path)
    rc, out, waited = _decode(r, f"hold,{share},0", "--delete-source", "--delete-confirm-off")
    assert rc == 1, out[-3000:]
    assert "another program holds the new TIFF (Permission denied)" in out
    assert 1.9 <= waited[0] < 4, waited
    assert len(r.jxls("scan")) == 2 and not (r.back / "scan.tif").exists()
    assert r.decode() == 0, r.dec_out[-3000:]
    assert not r.differences("scan")


@needs_tools
def test_a_new_tiff_that_is_gone_is_not_waited_for(tmp_path):
    r = _archived(tmp_path)
    rc, out, waited = _decode(r, "gone,0,0", "--delete-source", "--delete-confirm-off")
    assert rc == 1 and "the new TIFF is gone" in out, out[-3000:]
    assert waited[0] < 0.5, waited
    assert len(r.jxls("scan")) == 2 and not (r.back / "scan.tif").exists()


@needs_tools
def test_ctrl_c_during_the_wait_ends_the_file_and_deletes_nothing(tmp_path):
    """The file in work ends as always, whole; no source goes after it."""
    r = _archived(tmp_path)
    rc, out, _w = _decode(r, "ctrl_c,0,0", "--delete-source", "--delete-confirm-off")
    assert rc == 130, (rc, out[-3000:])
    assert len(r.jxls("scan")) == 2, out[-3000:]
    if (r.back / "scan.tif").exists():
        assert not r.differences("scan")


@needs_tools
@windows_only
def test_a_file_that_cannot_be_opened_is_not_called_another_kind(tmp_path):
    import ctypes
    from ctypes import wintypes
    f = tmp_path / "旅 [1].tif"
    f.write_bytes(tiff([page("Canon", "lsi1")]))
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = wintypes.HANDLE
    k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                              wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    h = k.CreateFileW(str(f), 0x80000000, 0, None, 3, 0, None)
    com = load("jxl_photo_common")
    try:
        with pytest.raises(com._RawTiffError, match="cannot open the file"):
            com._exif_dirs(str(f))
    finally:
        k.CloseHandle(h)
    f.write_bytes(b"no picture at all")
    with pytest.raises(com._RawTiffError, match="not a TIFF, JPEG, PNG or JXL"):
        com._exif_dirs(str(f))


# ------------------------------------------------ #1127

def _compress(j, *kinds):
    """The JXL's boxes of these types as brob boxes, as cjxl writes them."""
    imagecodecs = pytest.importorskip("imagecodecs")
    if not hasattr(imagecodecs, "brotli_encode"):
        pytest.skip("imagecodecs without brotli")
    out = b""
    for typ, whole in boxes(j):
        if typ in kinds:
            p = typ + bytes(imagecodecs.brotli_encode(whole[8:]))
            whole = struct.pack(">I", len(p) + 8) + b"brob" + p
        out += whole
    j.write_bytes(out)


def _brob(j):
    return [b for t, b in boxes(j) if t == b"brob"]


@needs_tools
@pytest.mark.parametrize("kind", [b"Exif", b"xml "], ids=["exif", "only_the_xmp"])
def test_a_compressed_box_is_restamped(tmp_path, kind):
    """No maker note in it: until now "the EXIF did not come back as it was"."""
    r = Round(tmp_path, {"a": tiff([page("Canon", exif=True)])})
    assert r.archive(delete=False) == 0
    (j,) = r.jxls("a")
    _compress(j, kind)
    before = [b for b in boxes(j) if b[1][4:12] not in (b"xml ", b"brobxml ")
              and b[0] != b"xml "]
    r.src.rename(r.src.with_name("in 改名 [2]"))
    r.src = r.src.with_name("in 改名 [2]")
    assert r.archive("--restamp-moved", delete=False) == 0, r.out[-3000:]
    assert "RESTAMP FAILED" not in r.out and "1 rewritten" in r.out
    assert [b for b in boxes(j) if b[1][4:12] not in (b"xml ", b"brobxml ")
            and b[0] != b"xml "] == before
    if kind == b"Exif":
        assert len(_brob(j)) == 1
    assert r.archive("--sync", "--delete-skipped") == 0, r.out[-3000:]
    assert not list(r.src.glob("*.tif")), r.out[-3000:]


@needs_tools
def test_a_compressed_exif_is_adopted(tmp_path):
    """A JXL without the toolkit's record, its EXIF compressed as cjxl does."""
    r = Round(tmp_path, {"a": tiff([page("Canon", exif=True)])})
    assert r.archive(delete=False) == 0
    (j,) = r.jxls("a")
    tag(j, *[f"-XMP-dc:Relation-={t}" for t in relation(j)
             if t.startswith(("jxlphoto-src:", "jxlphoto-srcsum:"))])
    _compress(j, b"Exif")
    dated(j, 60)
    before = _brob(j)
    assert len(before) == 1
    r.archive("--sync", "--provenance", "adopt", "--delete-skipped")
    assert "stamped 1 of 1" in r.out, r.out[-3000:]
    assert _brob(j) == before
    assert [t for t in relation(j) if t.startswith("jxlphoto-src:")]
    assert not (r.src / "a.tif").exists(), r.out[-3000:]


@needs_tools
def test_a_compressed_exif_nobody_can_read_is_an_error_as_before(tmp_path):
    r = Round(tmp_path, {"a": tiff([page("Canon", exif=True)])})
    assert r.archive(delete=False) == 0
    enc, (j,) = own("jxl_tiff_encoder"), r.jxls("a")
    _compress(j, b"Exif")
    b = j.read_bytes()
    at = b.index(b"brobExif") + 8
    j.write_bytes(b[:at] + bytes(x ^ 0xFF for x in b[at:at + 40]) + b[at + 40:])
    before = j.read_bytes()
    old = [t for t in relation(j) if t.startswith("jxlphoto-src:")]
    args = [f"-XMP-dc:Relation-={t}" for t in old] + ["-XMP-dc:Relation+=jxlphoto-src:new"]
    why = enc._rewrite_master_relation(j, args, "new")
    assert why and j.read_bytes() == before, why
    assert [p.name for p in j.parent.iterdir()] == [j.name]

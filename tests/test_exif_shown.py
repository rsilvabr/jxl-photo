#!/usr/bin/env python3
"""T0 of 2.31/3.0 beta 2: any JXL shows its camera data in IrfanView.

--refresh-explorer-thumbnails puts the EXIF of other programs' JXLs where
IrfanView reads it (plain, offset 0, at the front), --explorer-thumbnail keep
does only that, and a new small picture no longer hides an EXIF that was shown
(cjxl's plain boxes stand behind the first 32 bytes of the image).

The rule was asked of IrfanView 4.76 itself; `_sees` below is a reader of its
own, not the scripts'. Real codecs; every path has Japanese, [ ], a space, %.
"""
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import jxl_jpeg_transcoder as tra
import jxl_photo_common as com
import jxl_recompressor as rec

REPO = Path(__file__).resolve().parent.parent
HOSTILE = "250118_吾妻山公園 [FINAL] 100%off"
_TOOLS = ("cjxl", "djxl", "exiftool", "magick", "jxlinfo")
needs_tools = pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                                 reason=f"needs {', '.join(_TOOLS)} on PATH")
OLD = 1_600_000_000
THUMB = bytes.fromhex("4e0b4016f51c473d9669bc35aebe3c16")


# --------------------------------------------------------------------- helpers
def _box(typ, payload):
    return struct.pack(">I4s", 8 + len(payload), typ) + payload


def _boxes(path):
    """[(type, whole box)], read without the scripts' help."""
    data, out, pos = Path(path).read_bytes(), [], 0
    assert data[:2] != b"\xff\x0a", "a bare codestream"
    while pos < len(data):
        size, typ = struct.unpack(">I4s", data[pos:pos + 8])
        size = struct.unpack(">Q", data[pos + 8:pos + 16])[0] if size == 1 else size or (
            len(data) - pos)
        out.append((typ, data[pos:pos + size]))
        pos += size
    assert pos == len(data)
    return out


def _rest(path):
    """Every box but the EXIF and the small picture."""
    return [b for t, b in _boxes(path) if t != b"Exif" and b[8:12] != b"Exif"
            and b[8:24] != THUMB]


def _sees(path):
    head = Path(path).read_bytes()[:1024]
    at = head.find(b"Exif")
    return at >= 0 and head[at + 4:at + 8] == bytes(4) and head[at + 8:at + 12] in (
        b"II*\0", b"MM\0*")


def _has_picture(path):
    return any(b[8:24] == THUMB for _t, b in _boxes(path))


def _run(tmp_path, *args, script="jxl_recompressor.py", ok=(0,)):
    env = {**os.environ, "JXLPHOTO_LOG_DIR": str(tmp_path / "logs"), "JXLPHOTO_JXL_THUMB": "0"}
    r = subprocess.run([sys.executable, str(REPO / script), *map(str, args)],
                       capture_output=True, check=False, text=True, encoding="utf-8",
                       errors="replace", timeout=900, env=env, stdin=subprocess.DEVNULL)
    assert r.returncode in ok, (r.stdout + r.stderr)[-6000:]
    return r.stdout + r.stderr


def _refresh(tmp_path, folder, policy, *more, ok=(0,)):
    return _run(tmp_path, folder, "--mode", "0", "--refresh-explorer-thumbnails",
                "--explorer-thumbnail", policy, *more, ok=ok)


def _tags(path):
    """Every tag ExifTool reads, without what is the file's own or a place in it."""
    r = rec._run_exiftool_argfile(["-j", "-G1", "-a", "-u", "-n", str(path)])
    return {k: v for k, v in json.loads(r.stdout)[0].items()
            if not k.startswith(("System:", "File:", "ExifTool:", "Brotli", "Jpeg2000:"))
            and k != "SourceFile" and "ThumbnailOffset" not in k}


def _photo(folder, h=1400, w=2000):
    """A PNG and a JPEG with camera EXIF, a small EXIF picture, and XMP."""
    from PIL import Image
    folder.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(11)
    y, x = np.mgrid[0:h, 0:w]
    a = np.stack([x * 255 / w, y * 255 / h, (x + y) * 255 / (h + w)], -1)
    a = np.clip(a + rng.normal(0, 12, a.shape), 0, 255).astype("uint8")
    png, jpg = folder / "s.png", folder / "s.jpg"
    Image.fromarray(a).save(png, compress_level=1)
    Image.fromarray(a).save(jpg, quality=92)
    for f in (png, jpg):
        r = rec._run_exiftool_argfile([
            "-overwrite_original", "-Make=NIKON CORPORATION", "-Model=NIKON Z f", "-ISO=200",
            "-DateTimeOriginal=2024:09:24 10:21:13", "-Orientation#=1",
            "-XMP-dc:Description=菜の花", "-XMP-dc:Subject=" + "k" * 1500, str(f)])
        assert r.returncode == 0, r.stderr
    return png, jpg


def _tool(*cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, check=False,
                       stdin=subprocess.DEVNULL)
    assert r.returncode == 0, r.stderr[-600:]


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    """One JXL of every layout of the plan's section 3 that can be made here."""
    if not all(shutil.which(t) for t in _TOOLS):
        pytest.skip("needs the codecs")
    d = tmp_path_factory.mktemp("made")     # (magick reads the % of a name it writes)
    png, jpg = _photo(d)
    j = {}

    def cjxl(name, src, *a):
        j[name] = d / f"{name}.jxl"
        _tool("cjxl", src, j[name], *a)
    cjxl("cjxl_plain", png, "-d", "1", "--compress_boxes=0")
    cjxl("cjxl_lossy", png, "-d", "1")
    cjxl("cjxl_lossless", png, "-d", "0", "-e", "1")
    cjxl("cjxl_jpeg_pixels", jpg, "-d", "1", "--lossless_jpeg=0")
    cjxl("packed", jpg)
    j["magick"] = d / "magick.jxl"
    _tool("magick", png, "-quality", "90", j["magick"])
    parts = _boxes(j["cjxl_plain"])
    front = b"".join(b for t, b in parts if t in (b"JXL ", b"ftyp", b"jxll"))
    exif = next(b for t, b in parts if t == b"Exif")
    xml = next(b for t, b in parts if t == b"xml ")
    cs = b"".join(b[12:] for t, b in parts if t == b"jxlp")
    image = _box(b"jxlc", cs)

    def put(name, *p):
        j[name] = d / f"{name}.jxl"
        j[name].write_bytes(front + b"".join(p))
    put("behind_image", image, exif, xml)       # as ExifTool puts them in
    put("to_the_end", image, xml, struct.pack(">I", 0) + exif[4:])
    put("behind_box", _box(b"uuid", bytes(5000)), exif, xml, image)
    put("behind_xml", xml, exif, image)
    put("ours", exif, xml, image)
    put("two", _box(b"Exif", bytes(4)), exif, xml, image)
    put("no_exif", xml, image)
    put("empty_exif", _box(b"Exif", bytes(4)), xml, image)
    put("damaged", _box(b"Exif", bytes(4) + b"no exif at all" * 9), xml, image)
    put("past_end", _box(b"Exif", b"\0\0\xff\0" + exif[12:]), xml, image)
    put("strange_bytes", _box(b"Exif", b"\0\0\0\5hello" + exif[12:]), xml, image)
    jumb = _box(b"jumb", _box(b"jumd", bytes(16) + b"\3c2pa\0") + _box(b"json", b"{}"))
    put("signed", image, exif, xml, jumb)
    put("shown_signed", exif, xml, jumb, image)
    put("piece", _box(b"jxlp", bytes(4) + cs[:4000]), exif, xml,
        _box(b"jxlp", b"\x80\0\0\1" + cs[4000:]))
    return j


def _place(made, tmp_path, *names):
    d = tmp_path / HOSTILE / "out (2)"
    d.mkdir(parents=True)
    for n in names:
        shutil.copyfile(made[n], d / f"{n}.jxl")
        os.utime(d / f"{n}.jxl", (OLD, OLD))
    return d


HIDDEN = ("cjxl_lossy", "cjxl_lossless", "cjxl_jpeg_pixels", "magick", "behind_image",
          "to_the_end", "behind_box", "behind_xml", "piece")
SHOWN = ("cjxl_plain", "ours")
LEFT = {"two": "more than one EXIF block", "damaged": "its EXIF block is damaged",
        "past_end": "its EXIF block is damaged",
        "strange_bytes": "its EXIF box holds more than the EXIF",
        "signed": "it may hold a signature"}


# ------------------------------------------------------------ the real script
@pytest.mark.parametrize("policy", ["keep", "on", "off"])
def test_every_hidden_exif_is_shown_and_nothing_else_changes(made, tmp_path, policy):
    d = _place(made, tmp_path, *HIDDEN)
    before = {n: (_tags(d / f"{n}.jxl"), _rest(d / f"{n}.jxl")) for n in HIDDEN}
    raw = {n: (d / f"{n}.jxl").read_bytes() for n in HIDDEN}
    assert not any(_sees(d / f"{n}.jxl") for n in HIDDEN)

    log = _refresh(tmp_path, d, policy, "--dry-run")
    assert log.count("camera data put where IrfanView reads it") == len(HIDDEN), log[-4000:]
    assert {n: (d / f"{n}.jxl").read_bytes() for n in HIDDEN} == raw, "a dry run writes nothing"

    log = _refresh(tmp_path, d, policy)
    assert f"Camera data for IrfanView: {len(HIDDEN)} file(s) put in order" in log, log[-4000:]
    for n in HIDDEN:
        f = d / f"{n}.jxl"
        tags, rest = before[n]
        assert _sees(f), (n, [t for t, _b in _boxes(f)])
        assert _rest(f) == rest, n
        now = _tags(f)
        assert now["IFD0:Model"] == "NIKON Z f", n
        # (ExifTool reads no box "to the end of the file": more after than before.)
        assert now == tags or n == "to_the_end" and tags.items() <= now.items(), n
        assert f.stat().st_mtime == OLD, n
        assert _has_picture(f) is (policy == "on"), n
        assert com._verify_jxl_integrity(rec._G, f)
    assert not list(d.glob("*.tmp"))
    done = {n: (d / f"{n}.jxl").read_bytes() for n in HIDDEN}
    log = _refresh(tmp_path, d, policy)
    assert "put in order" not in log
    assert {n: (d / f"{n}.jxl").read_bytes() for n in HIDDEN} == done, "a second run does nothing"


def test_a_small_picture_does_not_hide_an_exif_that_was_shown(made, tmp_path):
    """The defect: cjxl's plain boxes stand behind the first piece of the
    image, and the picture went before that piece (38 tags before, 0 after)."""
    d = _place(made, tmp_path, *SHOWN)
    before = {n: (_tags(d / f"{n}.jxl"), _rest(d / f"{n}.jxl")) for n in SHOWN}
    assert all(_sees(d / f"{n}.jxl") for n in SHOWN)
    log = _refresh(tmp_path, d, "on")
    assert "2 written" in log, log[-3000:]
    for n in SHOWN:
        f = d / f"{n}.jxl"
        assert _has_picture(f) and _sees(f), (n, [t for t, _b in _boxes(f)])
        assert (_tags(f), _rest(f)) == before[n], n


@pytest.mark.parametrize("policy", ["keep", "off", "auto"])
def test_an_exif_that_is_shown_stays_where_it_is(made, tmp_path, policy):
    d = _place(made, tmp_path, *SHOWN)
    raw = {n: (d / f"{n}.jxl").read_bytes() for n in SHOWN}
    _refresh(tmp_path, d, policy)
    assert {n: (d / f"{n}.jxl").read_bytes() for n in SHOWN} == raw


def test_keep_leaves_the_small_pictures_as_they_are(made, tmp_path):
    """Menu 6 of before put a picture in front of the EXIF: keep mends the
    EXIF, and the picture (also one that is out of date) keeps its bytes."""
    d = _place(made, tmp_path, "cjxl_plain", "ours")
    for n, fp in (("cjxl_plain", com._codestream_fingerprint(d / "cjxl_plain.jxl")),
                  ("ours", "1:0000000000000000")):
        com._write_thumbnail_box(d / f"{n}.jxl", b"\xff\xd8" + b"picture" * 200 + b"\xff\xd9", fp)
    assert not _sees(d / "cjxl_plain.jxl") and _sees(d / "ours.jxl")
    pictures = {n: [b for _t, b in _boxes(d / f"{n}.jxl") if b[8:24] == THUMB] for n in SHOWN}
    ours = (d / "ours.jxl").read_bytes()
    _refresh(tmp_path, d, "keep")
    assert _sees(d / "cjxl_plain.jxl") and (d / "ours.jxl").read_bytes() == ours
    assert {n: [b for _t, b in _boxes(d / f"{n}.jxl") if b[8:24] == THUMB]
            for n in SHOWN} == pictures


def test_what_is_left_alone_is_said(made, tmp_path):
    names = [*LEFT, "no_exif", "empty_exif", "packed", "shown_signed"]
    d = _place(made, tmp_path, *names)
    raw = {n: (d / f"{n}.jxl").read_bytes() for n in names}
    log = _refresh(tmp_path, d, "keep")
    assert {n: (d / f"{n}.jxl").read_bytes() for n in names} == raw
    said = {n: next(x for x in log.split("\n") if x.rstrip().endswith(f"| {n}.jxl"))
            for n in names}
    for n, words in {**LEFT, "no_exif": "no camera data in it",
                     "empty_exif": "no camera data in it", "packed": "menu 7"}.items():
        assert "SKIPPED" in said[n] and words in said[n], said[n]
    assert "CURRENT" in said["shown_signed"]

    # With pictures: none into a signed file, none that could hide an EXIF.
    _refresh(tmp_path, d, "on")
    for n in ("signed", "shown_signed", "packed"):
        assert (d / f"{n}.jxl").read_bytes() == raw[n], n
    for n in ("two", "damaged", "past_end", "strange_bytes", "no_exif"):
        assert _has_picture(d / f"{n}.jxl"), n
        com._write_thumbnail_box(d / f"{n}.jxl", None, None)
        assert (d / f"{n}.jxl").read_bytes() == raw[n], n


def test_a_picture_goes_out_of_a_signed_file_and_leaves_the_file_of_before(made, tmp_path):
    d = _place(made, tmp_path, "shown_signed")
    f = d / "shown_signed.jxl"
    raw = f.read_bytes()
    com._write_thumbnail_box(f, b"\xff\xd8x\xff\xd9", "1:0")
    assert "1 removed" in _refresh(tmp_path, d, "off")
    assert f.read_bytes() == raw


def test_packed_jpegs_are_menu_7s_and_give_the_same_jpeg(made, tmp_path):
    d = _place(made, tmp_path, "packed")
    f = d / "packed.jxl"
    jpeg = tra._jxl_reconstruct_md5(f)
    assert not _sees(f)
    _run(tmp_path, d, "--repair-jbrd", script="jxl_jpeg_transcoder.py")
    assert _sees(f) and tra._jxl_reconstruct_md5(f) == jpeg
    done = f.read_bytes()
    _run(tmp_path, d, "--repair-jbrd", script="jxl_jpeg_transcoder.py")
    _refresh(tmp_path, d, "keep")
    assert f.read_bytes() == done


@needs_tools
@pytest.mark.parametrize("kind", ["big_endian", "300 KB", "cut", *range(2, 9)])
def test_the_exif_keeps_its_bytes(made, tmp_path, kind):
    """In a compressed box, whatever is in the block; turned the seven ways
    too: djxl, one of the two readers, says "upright" for each of them."""
    d = tmp_path / HOSTILE
    d.mkdir()
    f = d / "x [1].jxl"
    parts = _boxes(made["ours"])
    exif = next(b for t, b in parts if t == b"Exif")[12:]
    if kind == "big_endian":
        block = b"MM\0*" + struct.pack(">IHHHI4sI", 8, 1, 0x0112, 3, 1, b"\0\6\0\0", 0)
    elif isinstance(kind, int):
        block = com._exif_block_edited(exif, orientation=kind)
        assert block != exif and len(block) == len(exif)
    else:
        block = exif + bytes(range(256)) * 1200 if kind == "300 KB" else exif[:60]
    import imagecodecs
    brob = _box(b"brob", b"Exif" + imagecodecs.brotli_encode(bytes(4) + block))
    f.write_bytes(b"".join(brob if t == b"Exif" else b for t, b in parts))
    log = _refresh(tmp_path, d, "keep")
    assert _sees(f), log[-2000:]
    assert next(b for t, b in _boxes(f) if t == b"Exif") == _box(b"Exif", bytes(4) + block)


def test_keep_belongs_to_the_refresh_alone(tmp_path):
    d = tmp_path / HOSTILE
    d.mkdir()
    log = _run(tmp_path, d, "--mode", "0", "--explorer-thumbnail", "keep", ok=(2,))
    assert "goes with --refresh-explorer-thumbnails only" in " ".join(log.split())


# -------------------------------------------------- what may go wrong meanwhile
@pytest.fixture
def one(made, tmp_path, monkeypatch):
    monkeypatch.setattr(rec, "EXPLORER_THUMBNAIL", "keep")
    return _place(made, tmp_path, "magick") / "magick.jxl"


def _untouched(f, raw):
    assert f.read_bytes() == raw and not list(f.parent.glob("*.tmp"))


@pytest.mark.parametrize("when", ["look", "flush"])
def test_a_file_saved_meanwhile_is_never_put_back(one, monkeypatch, when):
    """Between the look and the work, and while the copy is flushed: the look
    began before both, and the last question stands right before the swap."""
    newer = one.read_bytes() + b"\0\0\0\x0czzzzsave"
    name = {"look": "_codesum_refusal", "flush": "_flush_to_disk"}[when]
    real = getattr(rec, name)

    def meanwhile(*a, **k):
        r = real(*a, **k)
        one.write_bytes(newer)
        return r
    monkeypatch.setattr(rec, name, meanwhile)
    status, why = rec._refresh_one_thumbnail(one, False)
    assert status == "error" and "changed while it was being worked on" in why, why
    _untouched(one, newer)


def test_read_only_held_open_and_a_full_disk(one, monkeypatch):
    raw = one.read_bytes()
    os.chmod(one, 0o444)
    try:
        for dry in (True, False):
            status, why = rec._refresh_one_thumbnail(one, dry)
            assert status == "error" and "read-only" in why
            _untouched(one, raw)
    finally:
        os.chmod(one, 0o666)

    if os.name == "nt":
        with open(one, "rb"):               # no other program may replace it now
            status, why = rec._refresh_one_thumbnail(one, False)
            assert status == "error" and "open in another program" in why, why
            _untouched(one, raw)

    def full(path, blob):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(com, "_put_exif_first", full)
    status, why = rec._refresh_one_thumbnail(one, False)
    assert status == "error" and "No space left" in why
    _untouched(one, raw)


def test_a_file_that_waits_in_the_cloud_is_not_even_opened(one, monkeypatch):
    from types import SimpleNamespace
    assert com._waits_in_cloud(SimpleNamespace(st_file_attributes=0x400020))
    assert not com._waits_in_cloud(one.stat())
    monkeypatch.setattr(com, "_waits_in_cloud", lambda st: True)
    monkeypatch.setattr(rec, "_jbrd_box_state", None)
    status, why = rec._refresh_one_thumbnail(one, False)
    assert status == "skipped" and "waits in the cloud" in why


@pytest.mark.parametrize("fault, words", [
    ("exif", "the EXIF changed"), ("box", "another box changed"),
    ("image", "the codestream changed"), ("place", "would not show the camera data")])
def test_a_copy_that_is_not_proven_never_replaces_the_file(one, monkeypatch, fault, words):
    raw, real = one.read_bytes(), com._put_exif_first

    def wrong(path, blob):
        real(path, blob)
        parts = _boxes(path)
        k = next(i for i, (t, _b) in enumerate(parts) if t == {
            "exif": b"Exif", "box": b"xml ", "image": b"jxlp", "place": b"Exif"}[fault])
        if fault == "place":
            parts.append(parts.pop(k))
        else:
            t, b = parts[k]
            parts[k] = t, b[:-1] + bytes([b[-1] ^ 1])
        Path(path).write_bytes(b"".join(b for _t, b in parts))
    monkeypatch.setattr(com, "_put_exif_first", wrong)
    status, why = rec._refresh_one_thumbnail(one, False)
    assert status == "error" and words in why, why
    _untouched(one, raw)


def test_two_readers_that_disagree_leave_the_exif_as_it_is(made, tmp_path, monkeypatch):
    monkeypatch.setattr(rec, "EXPLORER_THUMBNAIL", "keep")
    f = _place(made, tmp_path, "cjxl_lossy") / "cjxl_lossy.jxl"
    raw = f.read_bytes()
    real = com._exif_blob_via_exiftool
    monkeypatch.setattr(com, "_exif_blob_via_exiftool", lambda *a, **k: real(*a, **k) + b"\0")
    for dry in (True, False):
        status, why = rec._refresh_one_thumbnail(f, dry)
        assert status == "skipped" and "not what ExifTool reads" in why, why
        _untouched(f, raw)


# ------------------------------------------------------------------- the rule
SIG = _box(b"JXL ", b"\r\n\x87\n") + _box(b"ftyp", b"jxl \0\0\0\0jxl ")
TIFF = b"II*\0" + b"e" * 30
EXIF = _box(b"Exif", bytes(4) + TIFF)
IMAGE = _box(b"jxlc", b"\xff\x0a" + b"c" * 50)


@pytest.mark.parametrize("parts, state", [
    ((EXIF, IMAGE), "shown"),
    ((_box(b"uuid", bytes(968)), EXIF, IMAGE), "shown"),       # begins at byte 1,008
    ((_box(b"uuid", bytes(969)), EXIF, IMAGE), "behind"),      # and at 1,009
    ((_box(b"xml ", b"<x/>"), EXIF, IMAGE), "shown"),
    ((_box(b"xml ", b"<x>Exif</x>"), EXIF, IMAGE), "behind"),  # the first "Exif" counts
    ((_box(b"brob", b"xml zz"), EXIF, IMAGE), "shown"),
    ((struct.pack(">I4sQ", 1, b"Exif", 20 + len(TIFF)) + bytes(4) + TIFF, IMAGE), "behind"),
    ((_box(b"Exif", b"\0\0\0\6Exif\0\0" + TIFF), IMAGE), "offset"),
    ((_box(b"brob", b"Exifzz"), IMAGE), "compressed"),
    ((EXIF, _box(b"brob", b"Exifzz"), IMAGE), "several"),
    ((_box(b"Exif", b""), EXIF, IMAGE), "several"),
    ((_box(b"Exif", b""), IMAGE), "none"),
    ((_box(b"Exif", b"\0\0\0\2ab"), IMAGE), "none"),
    ((IMAGE,), "none"),
    ((_box(b"Exif", bytes(4) + b"Exif\0\0" + TIFF), IMAGE), "unread"),
    ((_box(b"Exif", b"\xff\xff\xff\xff" + TIFF), IMAGE), "unread"),
    ((EXIF, IMAGE[:-5]), "unread"),
])
def test_the_rule_state_by_state(tmp_path, parts, state):
    f = tmp_path / "写真 [x] 5%.jxl"
    f.write_bytes(SIG + b"".join(parts))
    assert com._exif_place(f)[0] == state
    if state in ("shown", "behind", "offset", "compressed"):
        assert _sees(f) is (state == "shown")


def test_a_bare_file_has_none_and_a_file_nobody_can_open_is_unread(tmp_path):
    f = tmp_path / "写真 [x].jxl"
    assert com._exif_place(f)[0] == "unread"
    f.write_bytes(b"\xff\x0a" + b"Exif\0\0\0\0II*\0" * 9)
    assert com._exif_place(f)[0] == "none"
    f.write_bytes(b"")
    assert com._exif_place(f)[0] == "unread"

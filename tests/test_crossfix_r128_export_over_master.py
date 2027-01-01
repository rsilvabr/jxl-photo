"""Round 128 (2.31.3-dev1), #1113: a JPEG or PNG made from a JXL never
replaces that JXL. #804 stopped a plain export coming back over its JXL in one
place only; a resized or converted export, auto mode, a run that deletes in a
mode that collapses folders, and a renamed folder with the guard off let the
smaller copy take the master's place. One test per state of the round's table,
end to end with REAL cjxl, djxl, ExifTool (and ImageMagick for a resize) in a
hostile folder.

The states marked `changed` fail against v2.31.2 (JXLPHOTO_SCRIPTS_UNDER_TEST)."""
import shutil

import imagecodecs
import numpy as np
import pytest

import _r128_helpers as h
from _r128_helpers import HOSTILE, NAME, needs_tools

needs_magick = pytest.mark.skipif(not shutil.which("magick"), reason="needs ImageMagick")
RESIZED = ["--resize-long", "200"]


def _own(p, seed=3, bits=16):
    a = h.picture(seed, 300, 420)
    if p.suffix == ".png":
        p.write_bytes(imagecodecs.png_encode(a if bits == 16 else (a >> 8).astype(np.uint8)))
    else:
        p.write_bytes(imagecodecs.jpeg_encode((a >> 8).astype(np.uint8), level=95))
    h.dated(p, -9999)
    return p


class Case:
    def __init__(self, tmp):
        self.tmp, self.d, self.rc, self.log = tmp, tmp / HOSTILE, None, ""
        self.d.mkdir()

    def run(self, src, *flags, out=(), mode="8", script="jxl_jpeg_transcoder"):
        self.rc, self.log = h.run(self.tmp, script, src, *out, "--mode", mode, "--workers", "1",
                                  "--effort", "1", *flags)
        return self.rc

    def to_jxl(self, src, *flags, **k):
        return self.run(src, "--force-convert", "--distance", "0.5", *flags, **k)

    def export(self, src, fmt, *flags, **k):
        """JXL -> PNG/JPEG beside it (mode 8), dated after the JXL."""
        flags = ["--force-convert", "--decode", "--format", fmt, *flags]
        assert self.run(src, *flags, **k) == 0, self.log[-3000:]

    def master(self, d=None, name=f"{NAME}.png"):
        """A PNG or JPEG archived as a lossy JXL, then deleted by its owner."""
        d = d or self.d
        d.mkdir(exist_ok=True)
        s = _own(d / name)
        assert self.to_jxl(d) == 0, self.log[-3000:]
        j = s.with_suffix(".jxl")
        s.unlink()
        h.dated(j, -500)
        return s, j


STATES = {}


def state(name, want, rc, changed=True):
    def w(f):
        STATES[name] = (f, want, rc, changed)
        return f
    return w


def _smaller_copy(fmt, recipe, *flags, auto=False):
    def f(c):
        # The master of a PNG, or of a JPEG: the export takes its very name.
        s, j = c.master(name=f"{NAME}{'.png' if fmt == 'png' else '.jpg'}")
        b = j.read_bytes()
        c.export(c.d, fmt, *recipe)
        assert s.exists(), c.log[-3000:]
        h.dated(s, 30)
        if auto:
            c.run(c.d, "--distance", "0.5", *flags)
        else:
            c.to_jxl(c.d, *flags)
        assert s.exists()
        return j, b
    return f


for _f in ("png", "jpeg"):
    for _rn, _r in {"resized": RESIZED, "srgb": ["--to-srgb"]}.items():
        for _w in ("--sync", "--overwrite"):
            state(f"{_rn}_{_f}_convert{_w}", "kept", 1)(_smaller_copy(_f, _r, _w))


def _auto(flag):
    """A folder with the master's JXL and its resized PNG, given to auto mode."""
    def f(c):
        s, j = c.master()
        b = j.read_bytes()
        c.export(c.d, "png", *RESIZED)
        h.dated(s, 30)
        # Only the PNG goes in; the JXL sits where its output goes.
        c.run(s, "--distance", "0.5", flag)
        return j, b
    return f


state("resized_png_auto--sync", "kept", 1)(_auto("--sync"))
state("resized_png_auto--overwrite", "kept", 1)(_auto("--overwrite"))
# The whole folder, its JXL beside the PNG: what a user gives auto mode.
state("resized_png_auto_folder--sync", "kept", 1)(
    _smaller_copy("png", RESIZED, "--sync", auto=True))


@state("plain_8bit_png_mode2_delete", "kept", 1)
def _(c):
    a, o = c.d / "a", c.d / "o"
    a.mkdir()
    s = _own(a / f"{NAME}.png")
    rm = ["--delete-source", "--delete-confirm-off"]
    c.to_jxl(a, *rm, out=[o], mode="2")
    j = o / f"{NAME}.jxl"
    assert j.exists() and not s.exists(), c.log[-3000:]
    b = j.read_bytes()
    c.export(o, "png", "--bit-depth", "8", out=[a], mode="0")
    h.dated(s, 30)
    c.to_jxl(a, "--sync", *rm, out=[o], mode="2")
    assert s.exists(), "the export stays too"
    return j, b


def _renamed(recipe):
    def f(c):
        a, z = c.d / "2025", c.d / "2025 発表会 [final]"
        s, j = c.master(a)
        c.export(a, "png", *recipe)
        a.rename(z)
        j = z / j.name
        b = j.read_bytes()
        h.dated(z / s.name, 30)
        c.to_jxl(z, "--sync", "--no-overwrite-guard")
        return j, b
    return f


state("folder_renamed_guard_off_plain", "kept", 1)(_renamed(["--bit-depth", "8"]))
state("folder_renamed_guard_off_resized", "kept", 1)(_renamed(RESIZED))


@state("resized_jpeg_beside_a_tiff_master", "kept", 1)
def _(c):
    import tifffile
    t = c.d / f"{NAME}.tif"
    tifffile.imwrite(t, h.picture(1, 300, 420), photometric="rgb", iccprofile=h.profile(),
                     metadata=None, software="")
    h.dated(t, -9999)
    rc, log = h.run(c.tmp, "jxl_tiff_encoder", c.d, "--mode", "8", "--distance", "0", "--effort",
                    "1", "--workers", "1", "--no-preflight", "--delete-source",
                    "--delete-confirm-off")
    j = t.with_suffix(".jxl")
    assert rc == 0 and j.exists() and not t.exists(), log[-3000:]
    b = j.read_bytes()
    c.export(c.d, "jpeg", *RESIZED)
    h.dated(j.with_suffix(".jpg"), 30)
    c.to_jxl(c.d, "--sync", "--no-overwrite-guard")
    return j, b


def _plain(mode, auto):
    def f(c):
        s, j = c.master()
        b = j.read_bytes()
        c.export(c.d, "png", "--bit-depth", "8")
        h.dated(s, 30)
        out = [c.d] if mode == "0" else []
        if auto:
            c.run(s, "--distance", "0.5", "--sync", out=out, mode=mode)
        else:
            c.to_jxl(s, "--sync", out=out, mode=mode)
        assert "an export OF that JXL (its jxlphoto-src names it)" in c.log, c.log[-3000:]
        return j, b
    return f


for _m in ("0", "8"):
    for _au in (True, False):
        state(f"plain_png_mode{_m}_{'auto' if _au else 'convert'}", "kept", 1,
              changed=False)(_plain(_m, _au))


@state("resized_export_beside_a_lossless_jpeg_archive", "kept", 1, changed=False)
def _(c):
    s = _own(c.d / f"{NAME}.jpg")
    assert c.run(c.d, "--force-transcode") == 0, c.log[-3000:]
    j = s.with_suffix(".jxl")
    b = j.read_bytes()
    s.unlink()
    x = c.d / "x"
    x.mkdir()
    c.export(c.d, "jpeg", *RESIZED, out=[x], mode="0")
    shutil.move(x / s.name, s)
    h.dated(s, 30)
    c.to_jxl(s, "--sync", "--overwrite")
    return j, b


def _new_version(ext):
    """The user's own file, saved again: its JXL follows it."""
    def f(c):
        s = _own(c.d / f"{NAME}{ext}")
        c.to_jxl(c.d)
        j = s.with_suffix(".jxl")
        b = j.read_bytes()
        _own(s, seed=9)
        h.dated(s, 30)
        c.to_jxl(c.d, "--sync")
        return j, b
    return f


state("own_new_png", "replaced", 0, changed=False)(_new_version(".png"))
state("own_new_jpeg", "replaced", 0, changed=False)(_new_version(".jpg"))


@state("own_new_png_mode2_delete", "replaced", 0, changed=False)
def _(c):
    # (a camera's: one without a time is asked for a proof where the run deletes)
    shot = "-ExifIFD:DateTimeOriginal=2024:01:01 10:00:00", "-ExifIFD:ExposureTime=1/125"
    a, o = c.d / "a", c.d / "o"
    a.mkdir()
    s = _own(a / f"{NAME}.png")
    h.tag(s, *shot)
    c.to_jxl(a, out=[o], mode="2")
    j = o / f"{NAME}.jxl"
    b = j.read_bytes()
    h.tag(_own(s, seed=9), *shot)
    h.dated(s, 30)
    c.to_jxl(a, "--sync", "--delete-source", "--delete-confirm-off", out=[o], mode="2")
    assert not s.exists(), c.log[-3000:]
    return j, b


def _work_folder(recipe, again):
    """An export in a folder of its own, archived there and exported again."""
    def f(c):
        m, w = c.d / "m", c.d / "work"
        s, j = c.master(m)
        w.mkdir()
        c.export(m, "png", *recipe, out=[w], mode="0")
        assert c.to_jxl(w) == 0, c.log[-3000:]
        j2 = w / j.name
        h.dated(j2, -100)
        b = j2.read_bytes()
        (w / s.name).unlink()
        # The master changed (a title), so the new export is another file.
        h.tag(j, "-XMP-dc:Title=again")
        c.export(m, "png", *again, out=[w], mode="0")
        h.dated(w / s.name, 30)
        c.to_jxl(w, "--sync")
        return j2, b
    return f


state("work_folder_plain", "replaced", 0, changed=False)(_work_folder([], []))
state("work_folder_resized_same_recipe", "replaced", 0,
      changed=False)(_work_folder(RESIZED, RESIZED))
state("work_folder_resized_other_recipe", "kept", 1)(
    _work_folder(RESIZED, ["--resize-long", "20"]))
# "@long20" is not "@long200": the label is compared whole.
state("work_folder_longer_label", "kept", 1)(
    _work_folder(["--resize-long", "20"], RESIZED))


@needs_tools
@needs_magick
@pytest.mark.parametrize("name", sorted(STATES))
def test_state(tmp_path, name):
    f, want, rc, _changed = STATES[name]
    c = Case(tmp_path)
    j, before = f(c)
    got = "kept" if j.read_bytes() == before else "replaced"
    assert (got, c.rc) == (want, rc), c.log[-4000:]
    if want == "kept":
        assert "REFUSING" in c.log


# --- the rule alone ---
def _png(path, relation):
    items = "".join(f"<rdf:li>{r}</rdf:li>" for r in relation)
    xmp = ("<x:xmpmeta xmlns:x='adobe:ns:meta/'><rdf:RDF xmlns:rdf="
           "'http://www.w3.org/1999/02/22-rdf-syntax-ns#'><rdf:Description rdf:about='' "
           "xmlns:dc='http://purl.org/dc/elements/1.1/'><dc:relation><rdf:Bag>" + items
           + "</rdf:Bag></dc:relation></rdf:Description></rdf:RDF></x:xmpmeta>").encode()
    raw = imagecodecs.png_encode(np.zeros((8, 8, 3), np.uint8))
    data = b"XML:com.adobe.xmp\0\0\0\0\0" + xmp
    import struct
    import zlib
    chunk = struct.pack(">I", len(data)) + b"iTXt" + data + struct.pack(
        ">I", zlib.crc32(b"iTXt" + data))
    path.write_bytes(raw[:33] + (chunk if relation else b"") + raw[33:])
    return path


def test_the_rule(tmp_path):
    tr = h.load("jxl_jpeg_transcoder")
    src, out = tmp_path / "a.png", tmp_path / "a.jxl"
    out.write_bytes(b"\xff\x0a")
    mine = {"src": tr._source_path_id(src), "srcsum": "1" * 16}
    other = {"src": "b" * 16, "srcsum": "1" * 16}

    def why(relation, info):
        return tr._export_over_master_why(_png(src, relation), out, info)
    # The user's own file.
    assert why([], mine) is None and why([], other) is None
    assert why(["a book"], mine) is None
    # A plain export: of this JXL by path or by content, or of another one.
    assert "an export OF" in why(["jxlphoto-src:" + tr._source_path_id(out)], mine)
    assert "an export OF" in why(["jxlphoto-src:" + "a" * 16,
                                  "jxlphoto-srcsum:" + tr._file_content_id(out)], mine)
    assert "an export OF" in why(["jxlphoto-src:" + "a" * 16], other)
    assert why(["jxlphoto-src:" + "a" * 16, "jxlphoto-srcsum:" + "c" * 16], mine) is None
    # A derivative: only the same recipe over its own JXL.
    q9 = ["jxlphoto-derived:sRGB q9"]
    assert "smaller copy" in why(q9, mine)
    assert why(q9, {**mine, "derived": "sRGB q9"}) is None
    assert "smaller copy" in why(q9, {**mine, "derived": "sRGB q92"})
    assert "smaller copy" in why(["jxlphoto-derived:sRGB q92"], {**mine, "derived": "sRGB q9"})
    assert "smaller copy" in why(q9, {**other, "derived": "sRGB q9"})
    # A name XML writes otherwise.
    assert why(["jxlphoto-derived:A &amp; B"], {**mine, "derived": "A & B"}) is None
    # Its XMP cannot be read.
    src.write_bytes(b"not a picture")
    assert tr._export_over_master_why(src, out, mine) is None
    assert "cannot tell" in tr._export_over_master_why(src, out, other)

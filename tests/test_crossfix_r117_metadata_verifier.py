"""Round 117 (U-29, base; enforced since round 124): ONE function compares, tag by tag,
what went into a conversion with what came out, on every route, by reading
both files (never by trusting the writer's exit code).

- _metadata_diff(g, src, dst, route, src_page, dst_page) reads the EXIF
  directories raw (a TIFF page, a JXL Exif box -- also a Brotli `brob` one --,
  a JPEG APP1, a PNG eXIf), ONE ExifTool reading of both sides for XMP, IPTC,
  Photoshop and the maker note, and an inventory (TIFF tags carried as
  jxlphoto-tifftag tokens, IPTC/Photoshop blocks, the ICC profile, the page
  count, round 116's JPEG segments and PNG chunks).
- Each script logs one INFO line per output, "metadata check: N
  difference(s)", the detail at DEBUG. Round 124 enforces every route
  (_METADATA_ENFORCE): a declared difference is silent, a reported one a
  WARNING and a kept source, any other the file's error
  (tests/test_crossfix_r124_metadata_enforced.py).

The tests: one mutator per unit of _VERIFIER_UNITS (a unit nobody changes
here fails test_every_unit_has_a_mutator -- the tiff-workflow's B-1, a
comparator blind to IPTC and Photoshop for a whole round); the key format of
a real -G0:1 reading; the three kinds (lost, changed, added); fail closed; the
fields docs/metadata_written.md names; and, on the current code, the findings
of the cross-review (A-2a ... C-4c) the verifier must FIND -- each one an
xfail(strict=True) that the round fixing it removes.

Synthetic files in a hostile folder (Japanese, [ ], a space, %), REAL cjxl,
djxl and exiftool; the owner's real files when present.
"""
import importlib.util
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageCms, PngImagePlugin

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("JXLPHOTO_SCRIPTS_UNDER_TEST") or REPO)

HOSTILE = "\u5199\u771f [\u4e00\u6642] 100%off %d (2)"
_TOOLS = ("cjxl", "djxl", "exiftool")
needs_tools = pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                                 reason=f"needs {', '.join(_TOOLS)} on PATH")
OWNER = Path(os.environ.get("JXLPHOTO_FIXTURES") or r"E:\TESTE")
NIKON_JPEG = OWNER / "JPEG_varied" / "nikon_srgb_profile__DSC_1242.JPG"


# ----------------------------------------------------------------- modules
_MODS = {}


def _load(name):
    if name not in _MODS:
        sys.path.insert(0, str(SCRIPTS))
        try:
            spec = importlib.util.spec_from_file_location(f"r117_{name}",
                                                          str(SCRIPTS / f"{name}.py"))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        finally:
            sys.path.remove(str(SCRIPTS))
        _MODS[name] = mod
    return _MODS[name]


def _tr():
    return _load("jxl_jpeg_transcoder")


def _common():
    return _tr()._common


def _diff(src, dst, route, sp=0, dp=0, mod=None):
    mod = mod or _tr()
    return mod._common._metadata_diff(mod._G, str(src), str(dst), route, sp, dp)


def _keys(diffs):
    return {(d[0], d[1], d[2]) for d in diffs}


def _run(tmp, script, *args, timeout=600):
    env = {**os.environ, "JXLPHOTO_LOG_DIR": str(tmp / "logs"),
           "JXLPHOTO_SETTINGS": "", "JXLPHOTO_JXL_THUMB": "0",
           "JXLPHOTO_NO_UPDATE_CHECK": "1", "APPDATA": str(tmp / "appdata")}
    r = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, env=env,
                       stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


# ----------------------------------------------------------------- the TIFF builder
# A classic little-endian TIFF with the exact tag bytes asked (the cross-
# review's mk_tiff, E:\TEMP\jxl_crossreview\A): a tag is (type, count, bytes).
def A(s):
    b = s if isinstance(s, bytes) else s.encode("utf-8")
    return (2, len(b) + 1, b + b"\0")


def S(*v):
    return (3, len(v), struct.pack("<" + "H" * len(v), *v))


def L(*v):
    return (4, len(v), struct.pack("<" + "I" * len(v), *v))


def R(*pairs):
    return (5, len(pairs), b"".join(struct.pack("<II", n, d) for n, d in pairs))


def SR(*pairs):
    return (10, len(pairs), b"".join(struct.pack("<ii", n, d) for n, d in pairs))


def U(b):
    return (7, len(b), bytes(b))


def B(b):
    return (1, len(b), bytes(b))


def F(*v):
    return (11, len(v), struct.pack("<" + "f" * len(v), *v))


def D(*v):
    return (12, len(v), struct.pack("<" + "d" * len(v), *v))


class _W:
    def __init__(self):
        self.buf = bytearray(b"II*\0\0\0\0\0")

    def add(self, b):
        if len(self.buf) % 2:
            self.buf += b"\0"
        off = len(self.buf)
        self.buf += b
        return off

    def ifd(self, tags):
        entries = []
        for code in sorted(tags):
            typ, cnt, raw = tags[code]
            field = raw + b"\0" * (4 - len(raw)) if len(raw) <= 4 else \
                struct.pack("<I", self.add(raw))
            entries.append(struct.pack("<HHI", code, typ, cnt) + field)
        if len(self.buf) % 2:
            self.buf += b"\0"
        off = len(self.buf)
        self.buf += struct.pack("<H", len(entries)) + b"".join(entries) + b"\0\0\0\0"
        return off, len(self.buf) - 4


def _pixels(w, h, bits, spp, seed=0):
    y, x = np.mgrid[0:h, 0:w]
    base = (x * 37 + y * 101 + seed * 7) % 251
    a = np.stack([(base + c * 40) % 251 for c in range(spp)], axis=-1) / 250.0
    dt = {8: np.uint8, 16: np.uint16}[bits]
    return (a * np.iinfo(dt).max).astype(dt)


def build_tiff(path, pages):
    """pages: dicts {w, h, bits, spp, subfiletype, ifd, exif, gps, interop}."""
    w = _W()
    prev_next = 4
    for i, p in enumerate(pages):
        pw, ph, bits, spp = p.get("w", 64), p.get("h", 48), p.get("bits", 16), p.get("spp", 3)
        data = _pixels(pw, ph, bits, spp, seed=i).astype(f"<u{bits // 8}").tobytes()
        strip = w.add(data)
        tags = {256: L(pw), 257: L(ph), 258: S(*([bits] * spp)), 259: S(1),
                262: S(2 if spp >= 3 else 1), 273: L(strip), 277: S(spp),
                278: L(ph), 279: L(len(data)), 284: S(1)}
        if p.get("subfiletype") is not None:
            tags[254] = L(p["subfiletype"])
        tags.update(p.get("ifd") or {})
        exif = dict(p.get("exif") or {})
        if p.get("interop"):
            exif[40965] = L(w.ifd(p["interop"])[0])
        if exif:
            tags[34665] = L(w.ifd(exif)[0])
        if p.get("gps"):
            tags[34853] = L(w.ifd(p["gps"])[0])
        off, nxt = w.ifd(tags)
        struct.pack_into("<I", w.buf, prev_next, off)
        prev_next = nxt
    Path(path).write_bytes(bytes(w.buf))
    return Path(path)


# ----------------------------------------------------------------- blocks
def _xmp_packet(values, extra=""):
    """An XMP packet with one property per family; `values` maps the family
    to its value."""
    v = values
    body = (
        '<rdf:Description rdf:about=""'
        ' xmlns:dc="http://purl.org/dc/elements/1.1/"'
        ' xmlns:xmp="http://ns.adobe.com/xap/1.0/"'
        ' xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/"'
        ' xmlns:photoshop="http://ns.adobe.com/photoshop/1.0/"'
        ' xmlns:exif="http://ns.adobe.com/exif/1.0/"'
        ' xmlns:tiff="http://ns.adobe.com/tiff/1.0/"'
        ' xmlns:aux="http://ns.adobe.com/exif/1.0/aux/"'
        ' xmlns:xmpMM="http://ns.adobe.com/xap/1.0/mm/"'
        ' xmlns:Iptc4xmpCore="http://iptc.org/std/Iptc4xmpCore/1.0/xmlns/"'
        ' xmlns:zz="http://example.com/zz/1.0/"'
        f' xmp:Label="{v["XMP-xmp"]}"'
        f' crs:CameraProfile="{v["XMP-crs"]}"'
        f' photoshop:Headline="{v["XMP-photoshop"]}"'
        f' exif:ImageUniqueID="{v["XMP-exif"]}"'
        f' tiff:Artist="{v["XMP-tiff"]}"'
        f' aux:Lens="{v["XMP-aux"]}"'
        f' xmpMM:DocumentID="{v["XMP-xmpMM"]}"'
        f' Iptc4xmpCore:Location="{v["XMP-iptcCore"]}"'
        f' zz:Odd="{v["XMP-unknown"]}"{extra}>'
        f'<dc:title><rdf:Alt><rdf:li xml:lang="x-default">{v["XMP-dc"]}</rdf:li>'
        '</rdf:Alt></dc:title>'
        '</rdf:Description>')
    return ('<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>'
            '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
            'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
            + body + '</rdf:RDF></x:xmpmeta><?xpacket end="w"?>').encode("utf-8")


XMP_FAMILIES = ("XMP-dc", "XMP-xmp", "XMP-crs", "XMP-photoshop", "XMP-exif", "XMP-tiff",
                "XMP-aux", "XMP-xmpMM", "XMP-iptcCore", "XMP-unknown")
# The family-1 group ExifTool names each family by.
XMP_GROUP = {f: f for f in XMP_FAMILIES}
XMP_GROUP["XMP-unknown"] = "XMP-zz"


def _xmp_values(changed=None):
    v = {f: f"value of {f} \u677e\u7530\u5c71" for f in XMP_FAMILIES}
    if changed:
        v[changed] = f"another value of {changed}"
    return v


def _iim(*datasets):
    """An IPTC IIM block: (record, dataset, bytes)."""
    return b"".join(b"\x1c" + bytes([r, d]) + struct.pack(">H", len(x)) + x
                    for r, d, x in datasets)


def _irb(*records):
    out = b""
    for rid, data in records:
        out += b"8BIM" + struct.pack(">H", rid) + b"\x00\x00" + struct.pack(">I", len(data))
        out += data + (b"\x00" if len(data) % 2 else b"")
    return out


def _icc(desc_byte=None):
    data = bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    if desc_byte is not None:
        data[-1] = desc_byte
    return bytes(data)


MAKER_NOTE = b"XYZMAKERNOTE\x00\x01\x02\x03" + bytes(range(200))


def rich_page(**change):
    """One page holding every TIFF unit; `change` names the unit to change."""
    c = change.get
    iptc = _iim((1, 90, b"\x1b%G"), (2, 0, b"\x00\x04"),
                (2, 5, b"object name" if not c("IPTC") else b"another name"),
                (2, 25, b"sakura"))
    irb = _irb((0x03ED, struct.pack(">IHHIHH", 300 << 16, 1, 1, 300 << 16, 1, 1)),
               (0x0425, bytes(16) if not c("Photoshop") else bytes(15) + b"\x01"))
    xmp = _xmp_packet(_xmp_values(c("xmp")),
                      ' zz:Added="a new value"' if c("xmp_added") else "")
    return dict(
        ifd={271: A("TestCam"), 272: A("Model X" if not c("IFD0") else "Model Y"),
             282: R((300, 1)), 283: R((300, 1)), 296: S(2),
             700: B(xmp), 33723: U(iptc), 34377: U(irb),
             34675: U(_icc(0x20 if c("ICC") else None)), 65000: A("private 65000")},
        exif={33434: R((1, 250)), 36867: A("2025:02:28 10:11:12"),
              37500: U(MAKER_NOTE if not c("MakerNotes") else MAKER_NOTE[:-1] + b"\xff"),
              42036: A("lens" if not c("ExifIFD") else "other lens")},
        interop={1: A("R98" if not c("Interop") else "THM"), 2: U(b"0100")},
        gps={1: A("N"), 2: R((35, 1), (20, 1), (1234, 100) if not c("GPS") else (1235, 100))},
    )


# ----------------------------------------------------------------- JXL / JPEG / PNG
def _picture(seed=1, h=48, w=64):
    y, x = np.mgrid[0:h, 0:w]
    return np.stack([(x * 3 + seed) % 255, (y * 5) % 255, (x + y) % 255], -1).astype(np.uint8)


def _jxl_with_tokens(folder, name, tokens):
    folder.mkdir(parents=True, exist_ok=True)
    png = folder / f"{name}.png"
    Image.fromarray(_picture()).save(png)
    jxl = folder / f"{name}.jxl"
    r = subprocess.run(["cjxl", str(png), str(jxl), "-d", "1", "--container=1"],
                       capture_output=True)
    assert r.returncode == 0, r.stderr
    png.unlink()
    _exiftool_write(jxl, [f"-XMP-dc:Relation+={t}" for t in tokens])
    return jxl


def _exiftool_write(path, args):
    if not args:
        return
    # The argfile on stdin: its own path would reach exiftool in the ANSI
    # code page.
    text = "\n".join(["-overwrite_original", "-charset", "filename=utf8", *args,
                      str(path)]) + "\n"
    r = subprocess.run(["exiftool", "-@", "-"], input=text.encode("utf-8"),
                       capture_output=True)
    assert r.returncode == 0, r.stderr


def _seg(marker, payload):
    return b"\xff" + bytes([marker]) + struct.pack(">H", len(payload) + 2) + payload


def _jpeg(path, segments=(), exif=None):
    buf = io.BytesIO()
    kw = {"exif": exif} if exif else {}
    Image.fromarray(_picture()).save(buf, "JPEG", quality=92, **kw)
    data = buf.getvalue()
    at = 2
    if data[2:4] == b"\xff\xe0":
        at = 4 + struct.unpack(">H", data[4:6])[0]
    data = data[:at] + b"".join(_seg(m, p) for m, p in segments) + data[at:]
    Path(path).write_bytes(data)
    return Path(path)


def _png(path, text=None):
    info = None
    if text:
        info = PngImagePlugin.PngInfo()
        info.add_text(*text)
    Image.fromarray(_picture()).save(path, pnginfo=info)
    return Path(path)


# ================================================================= structure
def test_the_lists_live_in_one_place():
    """The lists of the plan, in the common module. Round 124: every route
    enforced, and _REPORTED -- with its reader, _metadata_verdicts -- has a
    table per route (tests/test_crossfix_r124_metadata_enforced.py)."""
    c = _common()
    for name in ("_TIFF_STRUCTURAL_TAGS", "_MAY_CHANGE", "_OWN_KEYS", "_METADATA_ENFORCE",
                 "_DIFF_GROUPS", "_VERIFIER_UNITS", "_STRUCTURE_TOKENS", "_REPORTED"):
        assert hasattr(c, name), name
    assert set(c._METADATA_ENFORCE) == set(c._MAY_CHANGE) == set(c._REPORTED)
    assert all(c._METADATA_ENFORCE.values())              # round 124: enforced
    for code in (254, 256, 257, 258, 259, 262, 273, 277, 278, 279, 284, 317, 338, 339):
        assert code in c._TIFF_STRUCTURAL_TAGS, code
    assert set(c._DIFF_GROUPS) == {"XMP-", "IPTC:", "Photoshop:", "MakerNotes:"}
    for script in ("jxl_tiff_encoder", "jxl_tiff_decoder", "jxl_recompressor",
                   "jxl_jpeg_transcoder"):
        mod = _load(script)
        assert callable(getattr(mod, "_metadata_check", None)), script


# ================================================================= per unit
def _mutate_tiff(tmp, unit):
    src = build_tiff(tmp / "src.tif", [rich_page()])
    if unit.startswith("XMP-"):
        dst = build_tiff(tmp / "dst.tif", [rich_page(xmp=unit)])
    elif unit == "pages":
        dst = build_tiff(tmp / "dst.tif", [rich_page(), dict(w=16, h=12, bits=8,
                                                             subfiletype=0)])
    else:
        dst = build_tiff(tmp / "dst.tif", [rich_page(**{unit: True})])
    return src, dst, "tiff->tiff"


def _mutate_tifftag(tmp, unit):
    tok = "jxlphoto-tifftag:65000:2:7072697661746500:II"
    src = _jxl_with_tokens(tmp / "a", "src", [tok])
    dst = _jxl_with_tokens(tmp / "b", "dst", [tok.replace("7072697661746500",
                                                          "7072697661746600")])
    return src, dst, "jxl->jxl"


def _mutate_tokens(tmp, unit):
    toks = ["jxlphoto-depth:16", "jxlphoto-mpg:abc", "jxlphoto-page:0", "jxlphoto-pages:2"]
    src = _jxl_with_tokens(tmp / "a", "src", toks)
    dst = _jxl_with_tokens(tmp / "b", "dst", toks[1:])
    return src, dst, "jxl->jxl"


def _mutate_jpeg_segment(tmp, unit):
    src = _jxl_with_tokens(tmp / "a", "src", [])
    return src, (_jpeg(tmp / "base.jpg"),
                 _jpeg(tmp / "dst.jpg", [(0xFE, b"a comment nobody carries")])), "jxl->jpeg"


def _mutate_png_chunk(tmp, unit):
    src = _jxl_with_tokens(tmp / "a", "src", [])
    return src, (_png(tmp / "base.png"),
                 # Round 123 (U-16): a short text chunk rides as a token now;
                 # one past the 4 KB budget is still carried by nothing.
                 _png(tmp / "dst.png", ("Comment", "a comment nobody carries " * 200))), \
        "jxl->png"


MUTATORS = {u: _mutate_tiff for u in ("IFD0", "ExifIFD", "GPS", "Interop", "MakerNotes",
                                       "IPTC", "Photoshop", "ICC", "pages", *XMP_FAMILIES)}
def _mutate_tag_box(tmp, unit):
    """Round 123 (U-17): the toolkit's tag box of the output damaged (one byte
    of a record changed, its digest left as it was): a box that cannot be
    read is an unread difference of its own group."""
    c = _common()
    recs = [(34377, 1, b"8BIM" + bytes(range(256)) * 20, "II")]
    src = _jxl_with_tokens(tmp / "a", "src", [c._tagbox_mark(recs)])
    c._add_box_before_codestream(src, c._tagbox_bytes(recs))
    dst = tmp / "b" / "dst.jxl"
    dst.parent.mkdir(parents=True, exist_ok=True)
    data = bytearray(src.read_bytes())
    at = data.find(c.TAGBOX_MARKER) + len(c.TAGBOX_MARKER) + 65 + 12 + 100
    data[at] ^= 0xFF
    dst.write_bytes(bytes(data))
    return src, dst, "jxl->jxl"


MUTATORS["tifftag"] = _mutate_tifftag
MUTATORS["tag box"] = _mutate_tag_box
MUTATORS["tokens"] = _mutate_tokens
MUTATORS["JPEG segment"] = _mutate_jpeg_segment
MUTATORS["PNG chunk"] = _mutate_png_chunk


def _mutate_exif_byteorder(tmp, unit):
    """N-1 of round 118's check: the same tags in the other byte order (the
    round-118 builder writes MM too)."""
    spec = importlib.util.spec_from_file_location(
        "r118_builder_for_r117", str(Path(__file__).with_name(
            "test_crossfix_r118_encoder_raw_exif.py")))
    t = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(t)
    page = t.camera_page(maker_note=None)
    src = t.build_tiff(tmp / "src.tif", [page])
    dst = t.build_tiff(tmp / "dst.tif", [page], bo=">")
    return src, dst, "tiff->tiff"


MUTATORS["EXIF"] = _mutate_exif_byteorder


def _unit_group(unit):
    return XMP_GROUP.get(unit, unit)


def test_every_unit_has_a_mutator():
    """A unit with no test of its own could stop being compared unseen;
    each prefix ExifTool's reading is filtered by has its units."""
    c = _common()
    assert set(c._VERIFIER_UNITS) == set(MUTATORS), \
        set(c._VERIFIER_UNITS) ^ set(MUTATORS)
    for prefix in c._DIFF_GROUPS:
        units = [u for u in c._VERIFIER_UNITS
                 if (_unit_group(u) + ":").startswith(prefix)
                 or prefix.startswith(_unit_group(u))]
        assert units, f"no unit of {prefix!r} has a mutator"


@needs_tools
@pytest.mark.parametrize("unit", sorted(MUTATORS))
def test_a_change_of_one_unit_is_a_difference_in_that_group(tmp_path, unit):
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    src, dst, route = MUTATORS[unit](tmp, unit)
    if isinstance(dst, tuple):                   # an export: against its base
        base, dst = dst
        before = _keys(_diff(src, base, route))
    else:
        before = set()
        assert _diff(src, src, route) == [], "a file compared with itself"
    after = _keys(_diff(src, dst, route))
    new = after - before
    group = _unit_group(unit)
    assert any(g == group for g, _k, _kind in new), (unit, sorted(after))


@needs_tools
def test_the_same_file_twice_is_no_difference(tmp_path):
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    a = build_tiff(tmp / "a.tif", [rich_page()])
    b = build_tiff(tmp / "b.tif", [rich_page()])
    assert _diff(a, b, "tiff->tiff") == []


# ================================================================= the readings
@needs_tools
def test_a_real_reading_names_iptc_and_photoshop_keys(tmp_path):
    """The B-1 pin: ExifTool's -G0:1 answer for IPTC and Photoshop has ONE
    group ("IPTC:Keywords"); the verifier must keep it as it is."""
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    irb = _irb((0x0404, _iim((2, 25, b"sakura"), (2, 5, b"name"))),
               (0x03ED, struct.pack(">IHHIHH", 72 << 16, 1, 1, 72 << 16, 1, 1)))
    jpg = _jpeg(tmp / "iptc.jpg", [(0xED, b"Photoshop 3.0\x00" + irb)])
    tr = _tr()
    reading = tr._common._exiftool_readings(tr._G, [[jpg]])[0][str(jpg)]
    assert any(k.startswith("IPTC:") and k.count(":") == 1 for k in reading), reading
    assert any(k.startswith("Photoshop:") and k.count(":") == 1 for k in reading), reading
    assert reading.get("IPTC:Keywords") == "sakura"
    # ... and a change there is a difference.
    irb2 = _irb((0x0404, _iim((2, 25, b"sakura"), (2, 5, b"another"))),
                (0x03ED, struct.pack(">IHHIHH", 96 << 16, 1, 1, 96 << 16, 1, 1)))
    jpg2 = _jpeg(tmp / "iptc2.jpg", [(0xED, b"Photoshop 3.0\x00" + irb2)])
    groups = {d[0] for d in _diff(jpg, jpg2, "jpeg->jpeg")}
    assert {"IPTC", "Photoshop"} <= groups, groups


@needs_tools
@pytest.mark.skipif(not NIKON_JPEG.is_file(), reason="the owner's Nikon JPEG")
def test_a_real_maker_note_is_read_under_its_brand(tmp_path):
    tr = _tr()
    reading = tr._common._exiftool_readings(tr._G, [[NIKON_JPEG]])[0][str(NIKON_JPEG)]
    assert any(re.match(r"MakerNotes:Nikon:\w+$", k) for k in reading), \
        sorted(k for k in reading if k.startswith("MakerNotes"))[:10]


@needs_tools
def test_a_brotli_exif_box_is_read(tmp_path):
    """cjxl's default for the EXIF it copies from a JPEG is a `brob` box; its
    directories are read through ExifTool and are the JPEG's."""
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    exif = Image.Exif()
    exif[0x010F] = "BrobCam"
    exif[0x8769] = {0x829A: (1, 250), 0x9003: "2025:02:28 10:11:12"}
    jpg = _jpeg(tmp / "b.jpg", exif=exif.tobytes())
    jxl = tmp / "b.jxl"
    r = subprocess.run(["cjxl", str(jpg), str(jxl), "-d", "1", "--lossless_jpeg=0",
                        "--compress_boxes=1"], capture_output=True)
    assert r.returncode == 0, r.stderr
    assert b"brob" in jxl.read_bytes()[:4096]
    c = _common()
    _bo, jdirs = c._exif_dirs(jpg, 0, _tr()._G)
    _bo, xdirs = c._exif_dirs(jxl, 0, _tr()._G)
    assert set(xdirs["ExifIFD"]) == set(jdirs["ExifIFD"]) and xdirs["ExifIFD"]
    assert not [d for d in _diff(jpg, jxl, "jpeg->jxl") if d[0] in ("IFD0", "ExifIFD")
                or d[2] == "unread" and d[0] == "EXIF"]


@needs_tools
def test_an_extended_xmp_arrives_whole_and_its_pointer_is_no_difference(tmp_path):
    """A JPEG's XMP over 64 KB is split (xmpNote:HasExtendedXMP points to the
    rest); a JXL holds it whole. The long field is compared; the pointer,
    a JPEG's storage, is not a difference."""
    tmp = tmp_path / HOSTILE
    folder = tmp / "in"
    folder.mkdir(parents=True)
    jpg = _jpeg(folder / "e.jpg")
    _exiftool_write(jpg, ["-XMP-dc:Description=" + "x" * 90000, "-XMP-xmp:Label=Red"])
    reading = _tr()._common._exiftool_readings(_tr()._G, [[jpg]])[0][str(jpg)]
    assert "XMP-xmpNote:HasExtendedXMP" in reading           # it IS extended
    rc, log = _run(tmp, "jxl_jpeg_transcoder.py", folder, tmp / "out", "--mode", "0",
                   "--force-convert", "--distance", "1", "--workers", "1")
    assert rc == 0, log[-2000:]
    assert _diff(jpg, tmp / "out" / "e.jxl", "jpeg->jxl") == []
    # ... and a long field cut short would be one.
    short = _jpeg(tmp / "short.jpg")
    _exiftool_write(short, ["-XMP-dc:Description=" + "x" * 89999, "-XMP-xmp:Label=Red"])
    assert ("XMP-dc", "XMP-dc:Description", "changed") in _keys(
        _diff(jpg, short, "jpeg->jpeg"))


# ================================================================= three kinds
KINDS = {
    "rational 10/2500 -> 1/250": (dict(exif={33434: R((10, 2500))}),
                                 dict(exif={33434: R((1, 250))}),
                                 ("ExifIFD", "33434", "changed")),
    "a trailing space": (dict(ifd={315: A("Name ")}), dict(ifd={315: A("Name")}),
                         ("IFD0", "315", "changed")),
    "LONG -> SHORT": (dict(exif={40962: L(64)}), dict(exif={40962: S(64)}),
                      ("ExifIFD", "40962", "changed")),
    "lost": (dict(exif={36867: A("2025:02:28 10:11:12"), 33434: R((1, 250))}),
             dict(exif={33434: R((1, 250))}), ("ExifIFD", "36867", "lost")),
    "added ExifVersion": (dict(exif={33434: R((1, 250))}),
                          dict(exif={33434: R((1, 250)), 36864: U(b"0232")}),
                          ("ExifIFD", "36864", "added")),
}


@needs_tools
@pytest.mark.parametrize("case", sorted(KINDS))
def test_each_kind_of_change_is_a_difference(tmp_path, case):
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    a, b, want = KINDS[case]
    src = build_tiff(tmp / "a.tif", [a])
    dst = build_tiff(tmp / "b.tif", [b])
    assert _keys(_diff(src, dst, "tiff->tiff")) == {want}


@needs_tools
def test_an_xmp_property_the_source_lacks_is_added(tmp_path):
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    src = build_tiff(tmp / "a.tif", [rich_page()])
    dst = build_tiff(tmp / "b.tif", [rich_page(xmp_added=True)])
    assert _keys(_diff(src, dst, "tiff->tiff")) == {("XMP-zz", "XMP-zz:Added", "added")}
    assert _keys(_diff(dst, src, "tiff->tiff")) == {("XMP-zz", "XMP-zz:Added", "lost")}


# ================================================================= fail closed
@needs_tools
def test_a_file_that_cannot_be_read_is_a_difference(tmp_path):
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    src = build_tiff(tmp / "a.tif", [rich_page()])
    garbage = tmp / "g.jxl"
    garbage.write_bytes(b"not an image at all" * 10)
    cut = tmp / "cut.tif"
    cut.write_bytes(src.read_bytes()[:60])
    for dst in (garbage, cut):
        diffs = _diff(src, dst, "tiff->tiff")
        assert diffs and any(d[2] == "unread" for d in diffs), (dst.name, diffs)


@needs_tools
def test_an_exiftool_that_does_not_answer_is_a_difference(tmp_path, monkeypatch):
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    src = build_tiff(tmp / "a.tif", [rich_page()])
    tr = _tr()

    class _R:
        returncode, stdout, stderr = 1, "", "Error: something"

    monkeypatch.setattr(tr, "_run_exiftool_argfile", lambda *a, **k: _R())
    diffs = _diff(src, src, "tiff->tiff", mod=tr)
    assert diffs and all(d[2] == "unread" for d in diffs), diffs


def test_a_check_that_raises_is_said_and_is_the_files_error(tmp_path, monkeypatch):
    """Round 117 said it and went on (report mode); since round 124 a check
    that cannot run is the file's error (fail closed), still said."""
    tr = _tr()

    def boom(*a, **k):
        raise RuntimeError("cannot")

    monkeypatch.setattr(tr._common, "_metadata_diff", boom)
    lines = []
    monkeypatch.setattr(tr._G.logger, "info", lambda m, *a, **k: lines.append(m))
    with pytest.raises(tr._common._MetadataMismatch, match="could not run"):
        tr._metadata_check(tmp_path / "a.tif", tmp_path / "b.jxl", "tiff->jxl")
    assert any("metadata check: could not run" in m for m in lines), lines


# ================================================================= the doc
def test_every_field_the_doc_says_the_toolkit_writes_is_an_own_key():
    text = (REPO / "docs" / "metadata_written.md").read_text(encoding="utf-8")
    table = text.split("## The fields at a glance", 1)[1].split("\n### ", 1)[0]
    fields = set()
    for row in table.splitlines():
        if not row.startswith("| `"):
            continue
        for f in re.findall(r"`([^`]+)`", row.split("|")[1]):
            m = re.match(r"(.*?)(\w+)([XY]|Width)/(\w+)$", f)
            if m and m.group(3) in ("X", "Y"):       # PixelX/YDimension
                fields |= {f"{m.group(1)}{m.group(2)}X{m.group(4)[1:]}",
                           f"{m.group(1)}{m.group(2)}Y{m.group(4)[1:]}"}
            elif f.endswith("Width/Height"):
                fields |= {f.replace("Width/Height", "Width"),
                           f.replace("Width/Height", "Height")}
            else:
                fields.add(f)
    assert {"XMP-dc:Relation", "XMP-xmpMM:History", "ExifImageWidth",
            "XMP-exif:PixelYDimension"} <= fields, fields
    own = _common()._OWN_KEYS
    assert not fields - set(own), sorted(fields - set(own))


# ================================================================= the pipelines
def _acr_page():
    return dict(
        ifd={271: A("NIKON CORPORATION"), 272: A("NIKON D700"),
             305: A("Adobe Photoshop Camera Raw 4.6"),
             65000: A("ACR owner"), 65001: A("ACR-serial-999"), 65002: A("24.0-70.0 mm f/2.8"),
             65102: A("As Shot"), 65108: A("+25"), 65109: A("0"), 65110: A("25")},
        exif={36864: U(b"0221"), 36867: A("2009:05:01 10:11:12"),
              0xa403: S(1), 0xa408: S(2), 0xa409: S(1), 0xa40a: S(2),
              0xa430: A("Camera Owner"), 0xa431: A("2123456")})


def _report_cases(folder):
    """The cross-review's synthetic cases (E:\\TEMP\\jxl_crossreview\\A, B)."""
    folder.mkdir(parents=True, exist_ok=True)
    build_tiff(folder / "A_exifvals.tif", [dict(
        ifd={271: A("FUJIFILM  "), 272: A("FinePix S5Pro  "), 282: R((3000000, 10000)),
             283: R((3000000, 10000)), 296: S(2), 315: A("  Name With Spaces  ")},
        exif={33434: R((10, 2500)), 37377: SR((7965784, 1000000)), 36864: U(b"0221"),
              37121: U(bytes([1, 2, 3, 0])), 40961: S(1),
              0x9999: S(77), 0xfde8: A("OwnerInExifIFD")},
        gps={1: A("N"), 2: R((35, 1), (20, 1), (1234567, 100000))})])
    build_tiff(folder / "B1_private_small.tif", [dict(ifd={
        280: S(1, 1, 1), 281: S(65000, 65000, 65000), 333: A("ink"),
        20000: A("unknown low tag"), 4660: S(1, 2),
        50000: S(1, 2, 3), 50001: F(1.5, -2.25), 50002: D(3.141592653589793),
        65000: A("private ascii 65000"), 65001: U(bytes(range(64)))})])
    build_tiff(folder / "E2_exif_min.tif", [dict(exif={36867: A("2025:02:28 10:11:12")})])
    build_tiff(folder / "FULL_mandatory.tif", [dict(
        ifd={282: R((300, 1)), 283: R((300, 1)), 296: S(2), 531: S(2)},
        exif={36864: U(b"0230"), 37121: U(bytes([4, 5, 6, 0])), 40960: U(b"0100"),
              40961: S(1), 36867: A("2025:02:28 10:11:12")})])
    build_tiff(folder / "D_pages.tif", [
        dict(ifd={305: A("SilverFast 9.2.2 r6"), 65000: A("page0 private")}),
        dict(w=32, h=24, bits=8, subfiletype=1,
             ifd={65000: A("page1 private"), 285: A("preview page"),
                  270: A("desc of page 1")}),
        dict(bits=16, spp=1, subfiletype=4,
             ifd={65000: A("page2 private"), 285: A("IR page"), 270: A("desc of page 2")},
             exif={36867: A("1999:01:01 00:00:00")}),
    ])
    build_tiff(folder / "ACR_conflict.tif", [_acr_page()])
    import tifffile
    tifffile.imwrite(folder / "app_using_tifffile.tif",
                     _pixels(64, 48, 16, 3), photometric="rgb", metadata=None,
                     software="FilmLab 3.1 (tifffile 2024.8)", description="my caption")


XMPVAL = (
    '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
    'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
    '<rdf:Description rdf:about="" xmlns:exif="http://ns.adobe.com/exif/1.0/"'
    ' xmlns:acme="http://example.com/acme/1.0/"'
    ' xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/"'
    ' exif:FocalLength="662/100" exif:FNumber="283/100" acme:Roll="12" acme:Frame="7A"'
    ' crs:Saturation="-10" crs:Sharpness="25" crs:WhiteBalance="As Shot"/>'
    '</rdf:RDF></x:xmpmeta>').encode("utf-8")


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    """Every route once, on the report cases, in a hostile folder."""
    if not all(shutil.which(t) for t in _TOOLS):
        pytest.skip("needs cjxl, djxl, exiftool")
    root = tmp_path_factory.mktemp("r117") / HOSTILE
    syn = root / "syn"
    _report_cases(syn)
    out = {"root": root}
    rc, log = _run(root, "jxl_tiff_encoder.py", syn, root / "masters", "--mode", "0",
                   "--workers", "2")
    out["encode"] = (rc, log)
    dec_in = root / "dec_in"
    dec_in.mkdir()
    for f in (root / "masters").glob("*.jxl"):
        if f.name.startswith(("D_pages", "app_using")):
            shutil.copy2(f, dec_in / f.name)
    out["decode"] = _run(root, "jxl_tiff_decoder.py", dec_in, root / "back", "--mode", "0",
                         "--workers", "1", "--no-preview")
    rec_in = root / "rec_in"
    rec_in.mkdir()
    shutil.copy2(root / "masters" / "ACR_conflict.jxl", rec_in / "ACR_conflict.jxl")
    out["recompress"] = _run(root, "jxl_recompressor.py", rec_in, root / "recomp",
                             "--mode", "0", "--distance", "1", "--workers", "1")
    out["derive"] = _run(root, "jxl_recompressor.py", rec_in, root / "derived",
                         "--mode", "0", "--distance", "1", "--workers", "1",
                         "--resize-long", "32")
    jin = root / "jpg_in"
    jin.mkdir()
    _jpeg(jin / "x.jpg", [(0xE1, b"http://ns.adobe.com/xap/1.0/\x00" + XMPVAL)])
    if NIKON_JPEG.is_file():
        shutil.copy2(NIKON_JPEG, jin / NIKON_JPEG.name)
    out["lossy"] = _run(root, "jxl_jpeg_transcoder.py", jin, root / "jxl_out", "--mode", "0",
                        "--force-convert", "--distance", "1", "--workers", "1")
    out["export_jpeg"] = _run(root, "jxl_jpeg_transcoder.py", root / "jxl_out",
                              root / "jpeg_out", "--mode", "0", "--force-convert",
                              "--format", "jpeg", "--workers", "1")
    out["export_png"] = _run(root, "jxl_jpeg_transcoder.py", root / "jxl_out",
                             root / "png_out", "--mode", "0", "--force-convert",
                             "--format", "png", "--workers", "1")
    return out


# ----------------------------------------------------------------- wiring
WIRING = {
    "encode": ("tiff->jxl", "masters", 7),
    "decode": ("jxl->tiff", "back", 2),
    "recompress": ("jxl->jxl", "recomp", 1),
    "derive": ("jxl->jxl:derived", "derived", 1),
    "lossy": ("jpeg->jxl", "jxl_out", 1),
    "export_jpeg": ("jxl->jpeg", "jpeg_out", 1),
    "export_png": ("jxl->png", "png_out", 1),
}


@needs_tools
@pytest.mark.parametrize("step", sorted(WIRING))
def test_each_route_says_its_check(runs, step):
    """Each route logs its line, and the synthetic files of the run carry
    everything (round 124: an unexpected difference would be the file's
    error and exit 1 -- rc 0 also says no file had one)."""
    route, folder, at_least = WIRING[step]
    rc, log = runs[step]
    assert rc == 0, log[-3000:]
    lines = re.findall(r"metadata check: (\d+) difference\(s\) \(" + re.escape(route) + r"\)",
                       log)
    assert len(lines) >= at_least, log[-3000:]
    assert "could not run" not in log, log[-3000:]
    assert "unexpected difference" not in log, log[-3000:]
    files = [f for f in (runs["root"] / folder).rglob("*") if f.is_file()
             and f.suffix.lower() in (".jxl", ".tif", ".jpg", ".png")]
    assert len(files) >= at_least


# ----------------------------------------------------------------- the findings
def _master(runs, name):
    return runs["root"] / "masters" / name


def _src(runs, name):
    return runs["root"] / "syn" / name


def _finding(diffs, *wanted):
    return [d for d in diffs if (d[0], d[1], d[2]) in wanted]


_EXIF_GROUPS = ("IFD0", "ExifIFD", "GPS", "Interop", "MakerNotes", "EXIF")

FIND = pytest.mark.xfail(strict=True, raises=AssertionError,
                         reason="found by the verifier; the round that fixes it removes this")


@needs_tools
def test_finding_A_2a_a_mandatory_value_is_replaced(runs):
    d = _diff(_src(runs, "FULL_mandatory.tif"), _master(runs, "FULL_mandatory.jxl"),
              "tiff->jxl")
    # Round 118: the EXIF is the page's raw block -- nothing of the
    # finding left, and nothing else in the EXIF groups.
    assert not [x for x in d if x[0] in _EXIF_GROUPS], d


@needs_tools
def test_finding_A_2b_values_are_rewritten(runs):
    d = _diff(_src(runs, "A_exifvals.tif"), _master(runs, "A_exifvals.jxl"), "tiff->jxl")
    # Round 118: the EXIF is the page's raw block -- nothing of the
    # finding left, and nothing else in the EXIF groups.
    assert not [x for x in d if x[0] in _EXIF_GROUPS], d


@needs_tools
def test_finding_A_3a_mandatory_tags_are_invented(runs):
    d = _diff(_src(runs, "E2_exif_min.tif"), _master(runs, "E2_exif_min.jxl"), "tiff->jxl")
    # Round 118: the EXIF is the page's raw block -- nothing of the
    # finding left, and nothing else in the EXIF groups.
    assert not [x for x in d if x[0] in _EXIF_GROUPS], d


@needs_tools
def test_finding_A_3b_private_tags_become_exif_tags(runs):
    d = _diff(_src(runs, "B1_private_small.tif"), _master(runs, "B1_private_small.jxl"),
              "tiff->jxl")
    # Round 118: the EXIF is the page's raw block -- nothing of the
    # finding left, and nothing else in the EXIF groups.
    assert not [x for x in d if x[0] in _EXIF_GROUPS], d


@needs_tools
def test_finding_A_4a_low_ifd0_tags_are_lost(runs):
    d = _diff(_src(runs, "B1_private_small.tif"), _master(runs, "B1_private_small.jxl"),
              "tiff->jxl")
    # Round 118: the EXIF is the page's raw block -- nothing of the
    # finding left, and nothing else in the EXIF groups.
    assert not [x for x in d if x[0] in _EXIF_GROUPS], d


@needs_tools
def test_finding_A_4b_unknown_exififd_tags_are_lost(runs):
    d = _diff(_src(runs, "A_exifvals.tif"), _master(runs, "A_exifvals.jxl"), "tiff->jxl")
    # Round 118: the EXIF is the page's raw block -- nothing of the
    # finding left, and nothing else in the EXIF groups.
    assert not [x for x in d if x[0] in _EXIF_GROUPS], d


@needs_tools
def test_finding_B_2a_the_recompressor_drops_acr_ifd0_tags(runs):
    d = _diff(_master(runs, "ACR_conflict.jxl"), runs["root"] / "recomp" / "ACR_conflict.jxl",
              "jxl->jxl", mod=_load("jxl_recompressor"))
    # Round 118: the master keeps its IFD0 (raw block), and the '%' route's
    # container and the copy invent no ColorSpace (-api NoMandatory=1).
    assert not [x for x in d if x[0] in _EXIF_GROUPS], d


@needs_tools
def test_finding_B_4a_later_pages_lose_their_own_tags(runs):
    back = runs["root"] / "back" / "D_pages.tif"
    dec = _load("jxl_tiff_decoder")
    found = []
    for page, jxl in ((0, "D_pages.jxl"), (1, "D_pages_page1_thumbnail.jxl"),
                      (2, "D_pages_page2.jxl")):
        found += [(page,) + x for x in _diff(_master(runs, jxl), back, "jxl->tiff", 0, page,
                                             mod=dec) if x[0] in _EXIF_GROUPS]
    # Round 119: each page of the TIFF holds its JXL's EXIF block as stored
    # -- nothing of the finding left, and nothing else in the EXIF groups.
    assert not found, found
    # And against the original TIFF, page by page: nothing at all.
    for page in (0, 1, 2):
        d = _diff(_src(runs, "D_pages.tif"), back, "tiff->tiff", page, page, mod=dec)
        assert not [x for x in d if x[0] in _EXIF_GROUPS], (page, d)


@needs_tools
def test_finding_B_4b_the_decoder_erases_a_tifffile_software(runs):
    d = _diff(_master(runs, "app_using_tifffile.jxl"),
              runs["root"] / "back" / "app_using_tifffile.tif", "jxl->tiff",
              mod=_load("jxl_tiff_decoder"))
    # Round 119: no clean-up of Software/ImageDescription (U-21) -- the
    # program's "tifffile" and the caption come back, nothing else differs.
    assert not [x for x in d if x[0] in _EXIF_GROUPS], d


@needs_tools
@pytest.mark.skipif(not NIKON_JPEG.is_file(), reason="the owner's Nikon JPEG")
def test_finding_C_1_the_lossy_route_drops_maker_note_content(runs):
    d = _diff(runs["root"] / "jpg_in" / NIKON_JPEG.name,
              runs["root"] / "jxl_out" / (NIKON_JPEG.stem + ".jxl"), "jpeg->jxl")
    # Round 121: the JPEG's EXIF block as stored, maker note included --
    # nothing of the finding left, and nothing else in the EXIF groups.
    assert not [x for x in d if x[0] in _EXIF_GROUPS], d


@needs_tools
def test_finding_C_2b_xmp_is_copied_by_name(runs):
    d = _diff(runs["root"] / "jpg_in" / "x.jpg", runs["root"] / "jxl_out" / "x.jxl",
              "jpeg->jxl")
    # Round 121: the XMP is one block, as stored -- nothing of the finding
    # left, and no other XMP difference.
    assert not [x for x in d if x[0].startswith("XMP")], d


@needs_tools
def test_finding_C_4c_an_unknown_xmp_namespace_is_lost(runs):
    d = _diff(runs["root"] / "jpg_in" / "x.jpg", runs["root"] / "jxl_out" / "x.jxl",
              "jpeg->jxl")
    # Round 121: the block carries every namespace -- acme's Roll and Frame
    # arrive, and no other XMP difference.
    assert not [x for x in d if x[0].startswith("XMP")], d


# ================================================================= round 117's check
# Each test is built from the checker's counterexample (261208, M-1 ... M-5,
# N-1 ... N-9): on 27e4b42 every one of them gave an empty list.
def _xmp_one(attrs="", body="", ns=""):
    return ('<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
            'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
            '<rdf:Description rdf:about=""'
            ' xmlns:exif="http://ns.adobe.com/exif/1.0/"'
            ' xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/"'
            ' xmlns:xmpMM="http://ns.adobe.com/xap/1.0/mm/"'
            ' xmlns:stRef="http://ns.adobe.com/xap/1.0/sType/ResourceRef#"'
            ' xmlns:zz="http://example.com/zz/1.0/"' + ns + attrs + '>' + body
            + '</rdf:Description></rdf:RDF></x:xmpmeta>').encode("utf-8")


def _xmp_tiff(path, packet):
    return build_tiff(path, [dict(ifd={} if packet is None else {700: B(packet)})])


@needs_tools
@pytest.mark.parametrize("packet", ["cut", "garbage"])
def test_m1_an_xmp_exiftool_cannot_read_is_unread_both_ways(tmp_path, packet):
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    good = _xmp_packet(_xmp_values())
    bad = good[:150] if packet == "cut" else b"<x:xmpmeta>not xml at all & <<"
    broken = _xmp_tiff(tmp / "broken.tif", bad)
    none = _xmp_tiff(tmp / "none.tif", None)
    full = _xmp_tiff(tmp / "full.tif", good)
    for src, dst in ((broken, none), (none, broken), (broken, full), (full, broken)):
        d = _diff(src, dst, "tiff->tiff")
        assert ("XMP", "source" if src is broken else "output", "unread") in _keys(d), d
        # ... and its fields are not counted as added or lost for it.
        assert not [x for x in d if x[0].startswith("XMP-")], d


@needs_tools
@pytest.mark.parametrize("prop,before,after", [
    ("exif:ExposureTime", "10/2500", "1/250"),
    ("exif:FNumber", "283/100", "2.83"),
    ("crs:Version", "15.10", "15.1"),
    ("zz:Roll", "007", "7"),
    ("zz:Roll", "1e3", "1000"),
    ("zz:Roll", "1234567.8", "1234567.9"),
    ("zz:Roll", "12345678", "12345679"),
])
def test_m4_an_xmp_value_is_compared_as_text(tmp_path, prop, before, after):
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    a = _xmp_tiff(tmp / "a.tif", _xmp_one(f' {prop}="{before}"'))
    b = _xmp_tiff(tmp / "b.tif", _xmp_one(f' {prop}="{after}"'))
    same = _xmp_tiff(tmp / "c.tif", _xmp_one(f' {prop}="{before}"'))
    assert _diff(a, same, "tiff->tiff") == []
    group = "XMP-" + prop.split(":")[0]
    d = _diff(a, b, "tiff->tiff")
    assert [x for x in d if x[0] == group and x[2] == "changed"], d


@needs_tools
def test_n2_a_long_xmp_value_is_compared_as_text_not_by_its_size(tmp_path):
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    a = _xmp_tiff(tmp / "a.tif", _xmp_one(' zz:Odd="' + "x" * 66000 + '"'))
    b = _xmp_tiff(tmp / "b.tif", _xmp_one(' zz:Odd="' + "x" * 65999 + 'y"'))
    assert ("XMP-zz", "XMP-zz:Odd", "changed") in _keys(_diff(a, b, "tiff->tiff"))


@needs_tools
def test_n3_a_field_added_inside_a_struct_is_a_difference(tmp_path):
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    one = '<xmpMM:DerivedFrom rdf:parseType="Resource"><stRef:documentID>d1</stRef:documentID>'
    a = _xmp_tiff(tmp / "a.tif", _xmp_one(body=one + "</xmpMM:DerivedFrom>"))
    b = _xmp_tiff(tmp / "b.tif", _xmp_one(
        body=one + "<stRef:instanceID>INVENTED</stRef:instanceID></xmpMM:DerivedFrom>"))
    for x, y in ((a, b), (b, a)):
        assert ("XMP-xmpMM", "XMP-xmpMM:DerivedFrom", "changed") in _keys(
            _diff(x, y, "tiff->tiff"))


@needs_tools
def test_n1_an_xmp_or_profile_too_large_to_load_is_unread(tmp_path, monkeypatch):
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    a = build_tiff(tmp / "a.tif", [rich_page()])
    b = build_tiff(tmp / "b.tif", [dict(ifd={})])
    monkeypatch.setattr(_common(), "_RAW_TIFF_MAX_VALUE", 400)
    keys = _keys(_diff(a, b, "tiff->tiff"))
    assert ("XMP", "source", "unread") in keys, keys
    assert ("ICC", "profile", "unread") in keys, keys


@needs_tools
def test_m2_the_structure_tokens_travel_from_jxl_to_jxl(tmp_path):
    tmp = tmp_path / HOSTILE
    toks = ["jxlphoto-depth:16", "jxlphoto-grayscale", "jxlphoto-subfiletype:4",
            "jxlphoto-thumb", "jxlphoto-page:1", "jxlphoto-pages:3", "jxlphoto-mpg:abc",
            "jxlphoto-scan:raw", "jxlphoto-extrasamples:0",
            "jxlphoto-droppedpage:1:160:120:8:3:1", "jxlphoto-origin:tiff16"]
    src = _jxl_with_tokens(tmp / "src", "s", toks)
    c = _common()
    assert set(c._STRUCTURE_TOKENS) <= {t.split(":")[0] for t in toks}
    assert _diff(src, src, "jxl->jxl") == []
    for i, tok in enumerate(toks):
        name = tok.split(":")[0]
        lost = _jxl_with_tokens(tmp / f"l{i}", "d", toks[:i] + toks[i + 1:])
        assert ("tokens", name, "lost") in _keys(_diff(src, lost, "jxl->jxl")), tok
    other = _jxl_with_tokens(tmp / "o", "d", [t.replace("16", "8") for t in toks])
    assert ("tokens", "jxlphoto-depth", "changed") in _keys(_diff(src, other, "jxl->jxl"))
    # A derivative drops an IR channel's marker (#695) and nothing else.
    ir = _jxl_with_tokens(tmp / "ir", "d", [t for t in toks if "extrasamples" not in t])
    assert ("tokens", "jxlphoto-extrasamples", "lost") not in _keys(
        _diff(src, ir, "jxl->jxl:derived"))
    alpha = [t.replace("extrasamples:0", "extrasamples:2") for t in toks]
    asrc = _jxl_with_tokens(tmp / "as", "s", alpha)
    adst = _jxl_with_tokens(tmp / "ad", "d", [t for t in alpha if "extrasamples" not in t])
    assert ("tokens", "jxlphoto-extrasamples", "lost") in _keys(
        _diff(asrc, adst, "jxl->jxl:derived"))


@needs_tools
def test_m2_the_structure_tokens_are_held_to_the_tiff_page(tmp_path):
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    tif = build_tiff(tmp / "p.tif", [dict(), dict(bits=8, spp=1, subfiletype=4)])

    c = _common()
    # Round 118 (R-6): a master of a TIFF also carries its provenance; given
    # here so the structure tokens alone are judged.
    prov = {0: ["jxlphoto-origin:tiff16"], 1: ["jxlphoto-origin:tiff8"]}

    def tokens_of(page, toks):
        toks = toks + [f"jxlphoto-src:{c._source_path_id(tif)}", "jxlphoto-srcsum:0",
                       "jxlphoto-codesum:x"] + prov[page]
        jxl = _jxl_with_tokens(tmp / f"j{len(list(tmp.iterdir()))}", "x", toks)
        return {(k, kind) for g, k, kind in _keys(_diff(tif, jxl, "tiff->jxl", page, 0))
                if g == "tokens"}

    group = ["jxlphoto-mpg:abc", "jxlphoto-pages:2"]
    assert tokens_of(0, ["jxlphoto-depth:16", "jxlphoto-page:0", *group]) == set()
    assert tokens_of(1, ["jxlphoto-depth:8", "jxlphoto-grayscale", "jxlphoto-page:1",
                         "jxlphoto-subfiletype:4", *group]) == set()
    assert tokens_of(0, ["jxlphoto-page:0", *group]) == {("jxlphoto-depth", "lost")}
    assert tokens_of(0, ["jxlphoto-depth:8", "jxlphoto-page:0", *group]) == {
        ("jxlphoto-depth", "changed")}
    assert tokens_of(1, ["jxlphoto-depth:8", "jxlphoto-page:1", "jxlphoto-subfiletype:4",
                         *group]) == {("jxlphoto-grayscale", "lost")}
    assert tokens_of(1, ["jxlphoto-depth:8", "jxlphoto-grayscale", "jxlphoto-page:1",
                         "jxlphoto-mpg:abc"]) == {("jxlphoto-pages", "lost"),
                                                  ("jxlphoto-subfiletype", "lost")}
    assert tokens_of(1, ["jxlphoto-depth:8", "jxlphoto-grayscale", "jxlphoto-subfiletype:4",
                         *group]) == {("jxlphoto-page", "lost")}


@needs_tools
def test_m2_the_toolkit_s_own_outputs_keep_their_structure_tokens(runs):
    """The positive side: the real encoder, decoder and recompressor give no
    token difference (a rule of the verifier that does not match the
    encoder's would show here)."""
    root = runs["root"]
    dec = _load("jxl_tiff_decoder")
    rec = _load("jxl_recompressor")
    enc = _load("jxl_tiff_encoder")
    cases = [(_src(runs, "D_pages.tif"), _master(runs, n), "tiff->jxl", p, 0, enc)
             for p, n in ((0, "D_pages.jxl"), (1, "D_pages_page1_thumbnail.jxl"),
                          (2, "D_pages_page2.jxl"))]
    cases += [(_master(runs, n), root / "back" / "D_pages.tif", "jxl->tiff", 0, p, dec)
              for p, n in ((0, "D_pages.jxl"), (1, "D_pages_page1_thumbnail.jxl"),
                           (2, "D_pages_page2.jxl"))]
    cases += [(_master(runs, "ACR_conflict.jxl"), root / "recomp" / "ACR_conflict.jxl",
               "jxl->jxl", 0, 0, rec),
              (_master(runs, "ACR_conflict.jxl"), root / "derived" / "ACR_conflict.jxl",
               "jxl->jxl:derived", 0, 0, rec)]
    for src, dst, route, sp, dp, mod in cases:
        assert dst.is_file(), dst
        d = [x for x in _diff(src, dst, route, sp, dp, mod=mod) if x[0] == "tokens"]
        assert d == [], (route, dst.name, sp, dp, d)


def _gamma_png(path, pixels):
    import zlib
    Image.fromarray(pixels).save(path)
    d = Path(path).read_bytes()

    def chunk(t, data):
        return (struct.pack(">I", len(data)) + t + data
                + struct.pack(">I", zlib.crc32(t + data) & 0xffffffff))

    i = d.index(b"IDAT") - 4
    Path(path).write_bytes(d[:i] + chunk(b"gAMA", struct.pack(">I", 100000)) + d[i:])
    return Path(path)


def _cjxl(src, dst, *args):
    r = subprocess.run(["cjxl", str(src), str(dst), *args], capture_output=True)
    assert r.returncode == 0, r.stderr
    return Path(dst)


@needs_tools
def test_m3_a_profile_in_the_codestream_only_is_compared_or_unread(tmp_path):
    sys.path.insert(0, str(REPO / "tests"))
    try:
        from _icc_fixtures import romm_toe_icc
    finally:
        sys.path.remove(str(REPO / "tests"))
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    icc = romm_toe_icc()
    icc2 = bytearray(icc)
    icc2[-5] ^= 1
    Image.fromarray(_picture()).save(tmp / "a.png", icc_profile=icc)
    Image.fromarray(_picture()).save(tmp / "b.png", icc_profile=bytes(icc2))
    a = _cjxl(tmp / "a.png", tmp / "a.jxl", "-d", "0")
    b = _cjxl(tmp / "b.png", tmp / "b.jxl", "-d", "0")
    assert _common()._header_fields(a)["icc"] is True       # an ICC blob, no copy
    jpg = _jpeg(tmp / "none.jpg")
    tif = build_tiff(tmp / "none.tif", [dict(bits=8)])
    blob = ("ICC", "profile", "unread")
    # Round 124: two ICC blobs in their codestreams are read back with djxl
    # and compared byte for byte; against no profile there is still no copy.
    assert ("ICC", "profile", "changed") in _keys(_diff(a, b, "jxl->jxl"))
    assert not [x for x in _diff(a, a, "jxl->jxl") if x[0] == "ICC"]
    assert blob in _keys(_diff(a, jpg, "jxl->jpeg"))
    assert blob in _keys(_diff(a, tif, "jxl->tiff"))
    assert blob in _keys(_diff(tif, a, "tiff->jxl"))
    # An enum colour encoding is compared: sRGB is "no profile", linear is not.
    srgb = _cjxl(_png(tmp / "s.png"), tmp / "s.jxl", "-d", "1")
    lin = _cjxl(_gamma_png(tmp / "l.png", _picture()), tmp / "l.jxl", "-d", "1")
    assert _common()._header_fields(lin)["colour"] == (0, 1, 1, ("tf", 8))
    assert not [x for x in _diff(srgb, jpg, "jxl->jpeg") if x[0] == "ICC"]
    assert ("ICC", "profile", "changed") in _keys(_diff(lin, jpg, "jxl->jpeg"))
    assert ("ICC", "profile", "changed") in _keys(_diff(srgb, lin, "jxl->jxl"))
    assert not [x for x in _diff(lin, lin, "jxl->jxl") if x[0] == "ICC"]


def _nikon_maker_note(quality=b"FINE   ", unknown=b"ABCDEFGH"):
    """A Nikon type-3 maker note (its own TIFF header: offsets inside it):
    MakerNoteVersion, Quality and an unknown tag 0x7777."""
    entries = [(0x0001, 7, 4, b"0210"), (0x0004, 2, len(quality) + 1, None),
               (0x7777, 7, len(unknown), None)]
    data_at = 8 + 2 + 12 * len(entries) + 4
    ifd, blob = struct.pack("<H", len(entries)), b""
    for code, typ, count, inline in entries:
        if inline is not None:
            ifd += struct.pack("<HHI", code, typ, count) + inline
        else:
            val = quality + b"\0" if code == 4 else unknown
            ifd += struct.pack("<HHII", code, typ, count, data_at + len(blob))
            blob += val
    ifd += b"\0\0\0\0"
    return b"Nikon\0\x02\x10\0\0" + b"II*\0" + struct.pack("<I", 8) + ifd + blob


def _nikon_jpeg(path, **kw):
    exif = Image.Exif()
    exif[0x010F] = "NIKON CORPORATION"
    exif[0x0110] = "NIKON D700"
    exif[0x8769] = {0x927C: _nikon_maker_note(**kw)}
    return _jpeg(path, exif=exif.tobytes())


@needs_tools
def test_n10_a_maker_note_is_read_under_its_brand_without_the_owner_s_files(tmp_path):
    """The -G0:1 key format of a maker note, on a file the repo makes."""
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    jpg = _nikon_jpeg(tmp / "n.jpg")
    tr = _tr()
    reading = tr._common._exiftool_readings(tr._G, [[jpg]])[0][str(jpg)]
    assert any(re.match(r"MakerNotes:Nikon:\w+$", k) for k in reading), reading
    other = _nikon_jpeg(tmp / "q.jpg", quality=b"NORMAL ")
    # Round 124 (M-3): a note whose bytes differ is judged whole: one
    # "bytes" difference that names the value ExifTool reads differently.
    d = [x for x in _diff(jpg, other, "jpeg->jpeg") if x[0] == "MakerNotes"]
    assert [x[:3] for x in d] == [("MakerNotes", "37500", "bytes")], d
    assert "Quality" in d[0][3], d


@needs_tools
def test_m5_a_maker_note_byte_exiftool_does_not_show_is_a_bytes_difference(tmp_path):
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    jpg = _nikon_jpeg(tmp / "n.jpg")
    assert _diff(jpg, _nikon_jpeg(tmp / "same.jpg"), "jpeg->jpeg") == []
    other = _nikon_jpeg(tmp / "u.jpg", unknown=b"ABCDEFGX")
    assert _keys(_diff(jpg, other, "jpeg->jpeg")) == {("MakerNotes", "37500", "bytes")}
    d = _diff(jpg, other, "jpeg->jpeg")[0]
    assert "the first difference at byte" in d[3], d


@needs_tools
def test_n4a_a_second_iptc_record_is_compared(tmp_path):
    tmp = tmp_path / HOSTILE
    tmp.mkdir()

    def app13(word):
        return (0xED, b"Photoshop 3.0\x00" + _irb((0x0404, _iim((2, 25, word)))))

    two = _jpeg(tmp / "two.jpg", [app13(b"sakura"), app13(b"ume")])
    one = _jpeg(tmp / "one.jpg", [app13(b"sakura")])
    d = _diff(two, one, "jpeg->jpeg")
    assert [x for x in d if x[0] == "IPTC" and "IPTC2" in x[1] and x[2] == "lost"], d


@needs_tools
def test_n6_an_xmp_twin_that_only_starts_with_the_iptc_text_is_no_copy(tmp_path):
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    tif = build_tiff(tmp / "c.tif", [dict(ifd={33723: U(_iim((2, 120, b"my caption")))})])
    jxl = _jxl_with_tokens(tmp / "j", "c", [])
    _exiftool_write(jxl, ["-XMP-dc:Description=my caption and words nobody wrote"])
    # The IPTC fill copies the caption; a description that only starts with
    # it is the output's own text, not that copy.
    filled = ("XMP-dc", "XMP-dc:Description", "added")
    assert filled in _keys(_diff(tif, jxl, "tiff->jxl"))
    exact = _jxl_with_tokens(tmp / "k", "c", [])
    _exiftool_write(exact, ["-XMP-dc:Description=my caption"])
    assert filled not in _keys(_diff(tif, exact, "tiff->jxl"))


@needs_tools
def test_n8_a_file_that_cannot_be_opened_says_so(tmp_path):
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    a = build_tiff(tmp / "a.tif", [dict()])
    d = _diff(a, tmp / "gone.jxl", "tiff->jxl")
    assert len(d) == 1 and d[0][2] == "unread" and d[0][3].startswith("cannot open"), d


def _routes_the_scripts_pass():
    routes = set()
    for script in ("jxl_tiff_encoder", "jxl_tiff_decoder", "jxl_recompressor",
                   "jxl_jpeg_transcoder"):
        text = (SCRIPTS / f"{script}.py").read_text(encoding="utf-8")
        for m in re.finditer(r"(?<![\w.])_metadata_check\(", text):
            if text[max(0, m.start() - 4):m.start()] == "def ":
                continue
            call = text[m.end():m.end() + 400].split("name=", 1)[0]
            found = re.findall(r'"([a-z]+->[a-z]+(?::derived)?)"', call)
            assert found, (script, call)
            routes |= set(found)
            if '":derived"' in call:
                routes |= {r + ":derived" for r in found}
    return routes


def test_n9_every_route_a_script_passes_is_known_and_an_unknown_one_is_unread(tmp_path):
    c = _common()
    routes = _routes_the_scripts_pass()
    assert {"tiff->jxl", "jxl->tiff", "jxl->jxl", "jxl->jxl:derived", "jpeg->jxl",
            "png->jxl", "jxl->jpeg", "jxl->png", "jxl->jpeg:derived",
            "jxl->png:derived"} <= routes, routes
    assert not routes - set(c._MAY_CHANGE), routes - set(c._MAY_CHANGE)
    assert "image->jxl" not in (SCRIPTS / "jxl_jpeg_transcoder.py").read_text(encoding="utf-8")
    d = _diff(tmp_path / "a.tif", tmp_path / "b.jxl", "image->jxl")
    assert _keys(d) == {("route", "image->jxl", "unread")}, d

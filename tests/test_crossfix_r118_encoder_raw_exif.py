"""Round 118 (U-13, U-19, U-20, U-22; the owner's decisions D-6 and D-8): the
encoder writes a master's EXIF as ONE raw block of the TIFF page's own
directories (`-Exif<=`, _exif_blob_from_tiff_page): every tag with its type,
count and bytes as stored, in the TIFF's byte order -- nothing invented
(ExifVersion, ColorSpace...), nothing rewritten (10/2500 stays 10/2500),
nothing dropped (280, 281, 333, unknown tags). The maker note is copied by
ExifTool after the block (its offsets follow it) and put back as stored when
ExifTool cannot rebuild it (D-8, a WARNING). A later page without an ExifIFD
of its own carries page 0's with `jxlphoto-exif:inherited` (D-6).

The round-117 verifier is the safety net: every master here compares with
its TIFF page with no difference in the EXIF groups. Also the verifier's
own fixes of this round (the checker's R-1 to R-6, the maker note moved by
ExifTool, Windows' Padding).

Synthetic TIFFs (little- and big-endian, BigTIFF, two pages) in hostile
folders -- one with a '%' (the TIFF read through a link with a plain name) and one
without (the SavePath route); REAL cjxl, djxl and exiftool; the owner's real
files when present.
"""
import importlib.util
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("JXLPHOTO_SCRIPTS_UNDER_TEST") or REPO)

HOSTILE_PCT = "\u5199\u771f [\u4e00\u6642] 100%off %d (2)"
HOSTILE = "\u5199\u771f [\u4e00\u6642] (2)"
_TOOLS = ("cjxl", "djxl", "exiftool")
needs_tools = pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                                 reason=f"needs {', '.join(_TOOLS)} on PATH")
OWNER = Path(os.environ.get("JXLPHOTO_FIXTURES") or r"E:\TESTE")
EXIF_GROUPS = ("IFD0", "ExifIFD", "GPS", "Interop", "MakerNotes", "EXIF")

_MODS = {}


def _load(name):
    if name not in _MODS:
        sys.path.insert(0, str(SCRIPTS))
        try:
            spec = importlib.util.spec_from_file_location(f"r118_{name}",
                                                          str(SCRIPTS / f"{name}.py"))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        finally:
            sys.path.remove(str(SCRIPTS))
        _MODS[name] = mod
    return _MODS[name]


def _enc():
    return _load("jxl_tiff_encoder")


def _c():
    return _enc()._common


def _diff(src, dst, route="tiff->jxl", sp=0, dp=0, mod=None):
    mod = mod or _enc()
    return mod._common._metadata_diff(mod._G, str(src), str(dst), route, sp, dp)


def _keys(diffs):
    return {(d[0], d[1], d[2]) for d in diffs}


def _exif_only(diffs):
    return [d for d in diffs if d[0] in EXIF_GROUPS]


def _run(tmp, script, *args, timeout=600):
    env = {**os.environ, "JXLPHOTO_LOG_DIR": str(tmp / "logs"),
           "JXLPHOTO_SETTINGS": "", "JXLPHOTO_JXL_THUMB": "0",
           "JXLPHOTO_NO_UPDATE_CHECK": "1", "APPDATA": str(tmp / "appdata")}
    r = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, env=env,
                       stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def _exiftool(args, path):
    """ExifTool with its argfile on stdin (a hostile path on its command
    line reaches it in the ANSI code page, and `[ ]` as a wildcard)."""
    text = "\n".join(["-charset", "filename=utf8", *args, str(path)]) + "\n"
    return subprocess.run(["exiftool", "-@", "-"], input=text.encode("utf-8"),
                          capture_output=True)


def _encode(tmp, src_folder, out_folder, *extra):
    rc, log = _run(tmp, "jxl_tiff_encoder.py", src_folder, out_folder, "--mode", "0",
                   "--workers", "2", *extra)
    assert rc == 0, log[-3000:]
    return log


# ----------------------------------------------------------------- the TIFF builder
class Tag:
    """A tag as stored: TIFF type, count and the values packed by `fmt` in
    the file's byte order (`raw` bytes for types 1, 2, 6, 7)."""

    def __init__(self, typ, values, fmt=None):
        self.typ, self.values, self.fmt = typ, values, fmt

    def pack(self, bo):
        if self.fmt is None:
            b = bytes(self.values)
            return self.typ, len(b), b
        vals = self.values if isinstance(self.values, (list, tuple)) else [self.values]
        b = struct.pack(bo + self.fmt * len(vals), *vals)
        per = {5: 2, 10: 2}.get(self.typ, 1)
        return self.typ, len(vals) // per, b


def A(s):
    b = s if isinstance(s, bytes) else s.encode("utf-8")
    return Tag(2, b + b"\0")


def S(*v):
    return Tag(3, list(v), "H")


def L(*v):
    return Tag(4, list(v), "I")


def R(*pairs):
    return Tag(5, [x for p in pairs for x in p], "I")


def SR(*pairs):
    return Tag(10, [x for p in pairs for x in p], "i")


def U(b):
    return Tag(7, bytes(b))


def Q(*v):
    return Tag(16, list(v), "Q")


class _W:
    def __init__(self, bo, big):
        self.bo, self.big = bo, big
        head = (b"II" if bo == "<" else b"MM")
        self.buf = bytearray(head + (struct.pack(bo + "HHHQ", 43, 8, 0, 0) if big
                                     else struct.pack(bo + "HI", 42, 0)))
        self.first = 8 if big else 4

    def add(self, b):
        if len(self.buf) % 2:
            self.buf += b"\0"
        off = len(self.buf)
        self.buf += b
        return off

    def ifd(self, tags):
        bo, big = self.bo, self.big
        slot = 8 if big else 4
        entries = []
        for code in sorted(tags):
            typ, cnt, raw = tags[code].pack(bo)
            if len(raw) <= slot:
                field = raw + b"\0" * (slot - len(raw))
            else:
                field = struct.pack(bo + ("Q" if big else "I"), self.add(raw))
            entries.append(struct.pack(bo + ("HHQ" if big else "HHI"), code, typ, cnt) + field)
        if len(self.buf) % 2:
            self.buf += b"\0"
        off = len(self.buf)
        self.buf += (struct.pack(bo + ("Q" if big else "H"), len(entries)) + b"".join(entries)
                     + b"\0" * slot)
        return off, len(self.buf) - slot


def _pixels(w, h, bits, spp, seed=0):
    y, x = np.mgrid[0:h, 0:w]
    base = (x * 37 + y * 101 + seed * 7) % 251
    a = np.stack([(base + c * 40) % 251 for c in range(spp)], axis=-1) / 250.0
    dt = {8: np.uint8, 16: np.uint16}[bits]
    return (a * np.iinfo(dt).max).astype(dt)


def build_tiff(path, pages, bo="<", big=False):
    """pages: dicts {w, h, bits, spp, subfiletype, ifd, exif, gps, interop}."""
    w = _W(bo, big)
    ptr = "Q" if big else "I"
    prev_next = w.first
    for i, p in enumerate(pages):
        pw, ph, bits, spp = p.get("w", 64), p.get("h", 48), p.get("bits", 16), p.get("spp", 3)
        data = _pixels(pw, ph, bits, spp, seed=i).astype(
            np.dtype(f"u{bits // 8}").newbyteorder(bo)).tobytes()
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
        struct.pack_into(bo + ptr, w.buf, prev_next, off)
        prev_next = nxt
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(bytes(w.buf))
    return Path(path)


UNKNOWN_MAKER_NOTE = b"XYZMAKERNOTE\x00\x01\x02\x03" + bytes(range(200))


def camera_page(maker_note=UNKNOWN_MAKER_NOTE, date="2025:02:28 10:11:12", **extra):
    """A page with what the cross-review found rewritten, invented or lost:
    IFD0 280/281/333 and an unknown low tag, a private tag (its token), an
    ExposureTime of 10/2500, an unknown ExifIFD tag, a maker note, GPS and
    Interop -- and NO ExifVersion, ColorSpace or ComponentsConfiguration,
    which ExifTool's tag copy invented."""
    page = dict(
        ifd={271: A("TestCam"), 272: A("Model X"), 274: S(1), 280: S(10), 281: S(60000),
             282: R((300, 1)), 283: R((300, 1)), 296: S(2), 315: A("Artist \u677e\u7530"),
             333: A("RGB"), 4660: S(7), 65000: A("private 65000")},
        exif={33434: R((10, 2500)), 36867: A(date), 39321: A("unknown exif tag"),
              42036: A("lens")},
        interop={1: A("R98"), 2: U(b"0100")},
        gps={1: A("N"), 2: R((35, 1), (20, 1), (1234, 100))},
    )
    if maker_note is not None:
        page["exif"][37500] = U(maker_note)
    for k, v in extra.items():
        page[k] = v
    return page


def _box_order(jxl):
    data = Path(jxl).read_bytes()
    out, pos = [], 0
    while pos + 8 <= len(data):
        size, typ = struct.unpack(">I4s", data[pos:pos + 8])
        out.append(typ.decode("latin-1"))
        if size == 1:
            size = struct.unpack(">Q", data[pos + 8:pos + 16])[0]
        if size == 0:
            break
        pos += size
    return out


def _exif_dirs_of(path, page=0):
    c = _c()
    return c._exif_dirs(str(path), page, _enc()._G)


def _raw_equal(src, dst, sp=0):
    """Every IFD0 tag the block takes, and every ExifIFD/GPS/Interop tag but
    the maker note, with the same type, count and bytes (in the canonical
    order) in the master."""
    c = _c()
    sbo, s = _exif_dirs_of(src, sp)
    dbo, d = _exif_dirs_of(dst)
    bad = []
    for name in ("IFD0", "ExifIFD", "GPS", "Interop"):
        for code, t in s[name].items():
            if name == "IFD0" and (code in c._TIFF_STRUCTURAL_TAGS
                                   or code in c._VERIFY_EXIF_POINTERS
                                   or code in c._VERIFY_OTHER_POINTERS
                                   or code in c._VERIFY_TIFF_ELSEWHERE
                                   or code >= 32768):
                continue
            if code in c._VERIFY_EXIF_POINTERS or code == 37500:
                continue
            o = d[name].get(code)
            if o is None or (o.type, o.count) != (t.type, t.count) or \
                    c._raw_canonical(t.type, t.value, sbo) != c._raw_canonical(
                        o.type, o.value, dbo):
                bad.append((name, code))
        for code in d[name]:
            if code not in s[name] and code not in c._VERIFY_EXIF_POINTERS:
                bad.append((name, code, "added"))
    return bad, sbo, dbo


# ----------------------------------------------------------------- end to end
@pytest.fixture(scope="module")
def synth(tmp_path_factory):
    """The synthetic cases, encoded in a folder with a '%' and in one
    without."""
    if not all(shutil.which(t) for t in _TOOLS):
        pytest.skip("needs cjxl, djxl, exiftool")
    out = {}
    for label, folder in (("pct", HOSTILE_PCT), ("plain", HOSTILE)):
        root = tmp_path_factory.mktemp(f"r118{label}") / folder
        syn = root / "syn"
        build_tiff(syn / "le.tif", [camera_page()])
        build_tiff(syn / "be.tif", [camera_page()], bo=">")
        build_tiff(syn / "big.tif", [camera_page()], big=True)
        # Two pages, each with its OWN ExifIFD and maker note.
        build_tiff(syn / "two.tif", [camera_page(),
                                     camera_page(maker_note=b"PAGE1NOTE\x00" + bytes(100),
                                                 date="2025:03:01 09:00:00")])
        # Page 1 without an ExifIFD or GPS of its own (D-6).
        p1 = dict(ifd={271: A("TestCam")})
        build_tiff(syn / "inh.tif", [camera_page(), p1])
        # An EXIF tag a classic block cannot hold (a LONG8 in the ExifIFD).
        lo = camera_page(maker_note=None)
        lo["exif"][42037] = Q(1, 2)
        build_tiff(syn / "long8.tif", [lo])
        rc_log = _encode(root, syn, root / "out")
        out[label] = {"root": root, "syn": syn, "out": root / "out", "log": rc_log}
    return out


@needs_tools
@pytest.mark.parametrize("label", ["pct", "plain"])
@pytest.mark.parametrize("name", ["le", "be", "big"])
def test_the_master_s_exif_is_the_page_s_own_block(synth, label, name):
    s = synth[label]
    src, dst = s["syn"] / f"{name}.tif", s["out"] / f"{name}.jxl"
    d = _diff(src, dst)
    assert not _exif_only(d), d
    bad, sbo, dbo = _raw_equal(src, dst)
    assert not bad, bad
    # The TIFF's byte order, also for a BigTIFF (a classic block).
    assert dbo == sbo
    # JP-4: the XMP box plain, before the codestream; the Exif box first (#561).
    boxes = _box_order(dst)
    assert "xml " in boxes and "Exif" in boxes, boxes
    cs = min(i for i, b in enumerate(boxes) if b in ("jxlc", "jxlp"))
    assert boxes.index("Exif") < boxes.index("xml ") < cs, boxes
    # The maker note (unknown to ExifTool) is there byte for byte, and said.
    dirs = _exif_dirs_of(dst)[1]
    assert bytes(dirs["ExifIFD"][37500].value) == UNKNOWN_MAKER_NOTE
    assert re.search(r"Maker note as stored \| " + re.escape(name) + r"\.jxl", s["log"]), \
        s["log"][-3000:]


@needs_tools
@pytest.mark.parametrize("label", ["pct", "plain"])
def test_each_page_keeps_its_own_exififd_and_maker_note(synth, label):
    s = synth[label]
    src = s["syn"] / "two.tif"
    for page, name in ((0, "two.jxl"), (1, "two_page1.jxl")):
        dst = s["out"] / name
        assert dst.is_file(), sorted(p.name for p in s["out"].iterdir())
        d = _diff(src, dst, sp=page)
        assert not _exif_only(d), (page, d)
        bad, _sbo, _dbo = _raw_equal(src, dst, page)
        assert not bad, (page, bad)
        mn = bytes(_exif_dirs_of(dst)[1]["ExifIFD"][37500].value)
        assert mn == (UNKNOWN_MAKER_NOTE if page == 0 else b"PAGE1NOTE\x00" + bytes(100))


@needs_tools
@pytest.mark.parametrize("label", ["pct", "plain"])
def test_a_later_page_without_exif_carries_page_0_s_and_says_so(synth, label):
    """D-6: the page alone still shows its date and camera; the token says
    the EXIF is page 0's, and the verifier compares it with page 0's."""
    s = synth[label]
    src = s["syn"] / "inh.tif"
    c = _c()
    p0 = _exif_dirs_of(s["out"] / "inh.jxl")[1]
    p1 = _exif_dirs_of(s["out"] / "inh_page1.jxl")[1]
    assert bytes(p1["ExifIFD"][36867].value) == bytes(p0["ExifIFD"][36867].value)
    assert p1["GPS"] and 271 in p1["IFD0"] and 280 not in p1["IFD0"]
    toks = _tokens(s["out"] / "inh_page1.jxl")
    assert c.EXIF_INHERITED_FLAG in toks, toks
    assert c.EXIF_INHERITED_FLAG not in _tokens(s["out"] / "inh.jxl")
    d = _diff(src, s["out"] / "inh_page1.jxl", sp=1)
    assert not _exif_only(d), d
    assert ("tokens", c.EXIF_INHERITED_FLAG) not in {(x[0], x[1]) for x in d}


@needs_tools
@pytest.mark.parametrize("label", ["pct", "plain"])
def test_an_exif_tag_the_block_cannot_hold_is_said_and_holds_the_tiff(synth, label):
    s = synth[label]
    assert re.search(r"Not carried \| long8\.tif \| this TIFF holds EXIF tag\(s\) the JXL's "
                     r"EXIF cannot hold \(ExifIFD 42037", s["log"]), s["log"][-3000:]
    d = _diff(s["syn"] / "long8.tif", s["out"] / "long8.jxl")
    assert ("ExifIFD", "42037", "lost") in _keys(d), d
    assert not [x for x in _exif_only(d) if x[1] != "42037"], d


def _tokens(jxl):
    r = _exiftool(["-j", "-XMP-dc:Relation"], jxl)
    import json
    v = json.loads(r.stdout.decode("utf-8") or "[{}]")[0].get("Relation", [])
    return [v] if isinstance(v, str) else list(v)


@needs_tools
def test_a_maker_note_exiftool_moves_is_not_a_bytes_difference(tmp_path):
    """The owner's Olympus C-5050Z TIFF: ExifTool copies its maker note to
    another place and corrects the offsets inside it (M2). The verifier
    tells that from a changed maker note (round 118); the master has no
    difference in the EXIF groups."""
    src = OWNER / "TIFF16_varied" / "C5050Z_omworkspace_srgb_iptc__P1010028.tif"
    if not src.is_file():
        pytest.skip("the owner's fixture is not here")
    root = tmp_path / HOSTILE
    (root / "in").mkdir(parents=True)
    shutil.copy2(src, root / "in" / src.name)
    log = _encode(root, root / "in", root / "out")
    dst = root / "out" / (src.stem + ".jxl")
    d = _diff(root / "in" / src.name, dst)
    assert d == [], d
    c = _c()
    a = _exif_dirs_of(root / "in" / src.name)[1]["ExifIFD"][37500]
    b = _exif_dirs_of(dst)[1]["ExifIFD"][37500]
    assert bytes(a.value) != bytes(b.value) and a.size == b.size
    assert c._maker_note_relocated(a, b)
    assert "Maker note as stored" not in log


@needs_tools
@pytest.mark.parametrize("rel", [
    "TIFF_camera_thumb/nxstudio_portrait_thumb107x160__DSC_0068_NXstudio.tif",
    "TIFF_camera_thumb/finepix_s5pro_hu_thumb160x120__DSCF0626.TIF",
    "silverfast_xmp/provia_slide.tif",
    "TIFF_tagless/E990/DSCN0834_in_camera.TIF",
])
def test_the_owner_s_tiffs_keep_every_exif_tag(tmp_path, rel):
    src = OWNER / rel
    if not src.is_file():
        pytest.skip("the owner's fixture is not here")
    root = tmp_path / HOSTILE_PCT
    (root / "in").mkdir(parents=True)
    shutil.copy2(src, root / "in" / src.name)
    _encode(root, root / "in", root / "out")
    tif = root / "in" / src.name
    n = len(_c()._raw_tiff(str(tif)).pages)
    for jxl in sorted((root / "out").glob("*.jxl")):
        m = re.search(r"_page(\d+)(?:_thumbnail)?\.jxl$", jxl.name)
        page = int(m.group(1)) if m else 0
        assert page < n
        d = _diff(tif, jxl, sp=page)
        assert not _exif_only(d), (jxl.name, d)


@needs_tools
def test_exiftool_validate_finds_nothing_new_in_the_exif(synth):
    """`exiftool -validate` of a master: no warning about the EXIF's own
    structure (offsets, IFDs, entries) -- the block is a valid TIFF
    structure -- and no tag it calls missing that the TIFF had."""
    s = synth["plain"]
    for name in ("le", "be", "big", "two"):
        r = _exiftool(["-validate", "-warning", "-a", "-s", "-G1"], s["out"] / f"{name}.jxl")
        out = r.stdout.decode("utf-8", "replace")
        bad = [ln for ln in out.splitlines()
               if re.search(r"offset|entries|IFD format|overlap|Bad |out of sequence"
                            r"|Duplicate", ln, re.I)
               and "MakerNotes" not in ln]
        assert not bad, (name, out)


# ----------------------------------------------------------------- the verifier's fixes
def _jxl_with_xmp(folder, name, xmp_bytes=None, tokens=()):
    folder.mkdir(parents=True, exist_ok=True)
    png = folder / f"{name}.png"
    y, x = np.mgrid[0:48, 0:64]
    Image.fromarray(np.stack([(x * 3) % 255, (y * 5) % 255, (x + y) % 255], -1)
                    .astype(np.uint8)).save(png)
    jxl = folder / f"{name}.jxl"
    r = subprocess.run(["cjxl", str(png), str(jxl), "-d", "1", "--container=1"],
                       capture_output=True)
    assert r.returncode == 0, r.stderr
    png.unlink()
    if xmp_bytes is not None:
        xp = folder / f"{name}.xmp"
        xp.write_bytes(xmp_bytes)
        r = _exiftool(["-overwrite_original", "-api", "Compress=0", f"-XMP<={xp}"], jxl)
        assert r.returncode == 0, r.stderr
    if tokens:
        r = _exiftool(["-overwrite_original"] + [f"-XMP-dc:Relation+={t}" for t in tokens],
                      jxl)
        assert r.returncode == 0, r.stderr
    return jxl


def _packet(body, ns=""):
    return ('<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>'
            '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
            'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
            f'<rdf:Description rdf:about=""{ns}>{body}</rdf:Description>'
            '</rdf:RDF></x:xmpmeta><?xpacket end="w"?>').encode("utf-8")


EXIF_NS = ' xmlns:exif="http://ns.adobe.com/exif/1.0/"'


@needs_tools
def test_r1_r2_a_renamed_xmp_property_is_one_difference_and_its_allowance_matches(tmp_path):
    tmp = tmp_path / HOSTILE
    a = _jxl_with_xmp(tmp / "a", "a", _packet("<exif:PixelXDimension>64</exif:PixelXDimension>"
                                              "<exif:ExposureBiasValue>1/3</exif:ExposureBiasValue>",
                                              EXIF_NS))
    b = _jxl_with_xmp(tmp / "b", "b", _packet("<exif:PixelXDimension>32</exif:PixelXDimension>"
                                              "<exif:ExposureBiasValue>2/6</exif:ExposureBiasValue>",
                                              EXIF_NS))
    d = _diff(a, b, "jxl->jxl")
    keys = [(x[0], x[1]) for x in d]
    # Each change once, under the reading's name.
    assert keys.count(("XMP-exif", "XMP-exif:ExifImageWidth")) == 1, d
    assert ("XMP-exif", "XMP-exif:PixelXDimension") not in keys, d
    assert keys.count(("XMP-exif", "XMP-exif:ExposureCompensation")) == 1, d
    # A resized derivative's own size is allowed; another change is not.
    dd = _diff(a, b, "jxl->jxl:derived")
    assert ("XMP-exif", "XMP-exif:ExifImageWidth") not in {(x[0], x[1]) for x in dd}, dd
    assert ("XMP-exif", "XMP-exif:ExposureCompensation") in {(x[0], x[1]) for x in dd}, dd


def test_r1_the_rename_table_is_exiftool_s_reading():
    c = _c()
    assert c._xmp_text_key("http://ns.adobe.com/exif/1.0/", "PixelXDimension", {}) == \
        "XMP-exif:ExifImageWidth"
    assert c._xmp_text_key("http://ns.adobe.com/tiff/1.0/", "ImageLength", {}) == \
        "XMP-tiff:ImageHeight"
    assert c._xmp_text_key("http://ns.adobe.com/exif/1.0/", "ExposureTime", {}) == \
        "XMP-exif:ExposureTime"


@needs_tools
def test_r1_the_rename_table_matches_a_real_reading(tmp_path):
    """Every entry of _XMP_READING_NAMES is the name a real ExifTool gives."""
    c = _c()
    uris = {g: u for u, g in c._XMP_GROUP_OF_URI.items()}
    props = "".join(f'<{g}:{p}>1</{g}:{p}>' for (g, p) in c._XMP_READING_NAMES)
    ns = "".join(f' xmlns:{g}="{uris[g]}"' for g in {g for g, _p in c._XMP_READING_NAMES})
    xp = tmp_path / HOSTILE / "x.xmp"
    xp.parent.mkdir(parents=True)
    xp.write_bytes(_packet(props, ns))
    r = _exiftool(["-j", "-G1"], xp)
    import json
    keys = set(json.loads(r.stdout.decode("utf-8"))[0])
    for (g, p), name in c._XMP_READING_NAMES.items():
        assert f"XMP-{g}:{name}" in keys, (g, p, name, sorted(keys))


@needs_tools
def test_r3_a_structure_key_is_not_compared_as_text(tmp_path):
    tmp = tmp_path / HOSTILE
    ns = ' xmlns:xmpNote="http://ns.adobe.com/xmp/note/"'
    a = _jxl_with_xmp(tmp / "a", "a", _packet("<xmpNote:HasExtendedXMP>AAA</xmpNote:"
                                              "HasExtendedXMP>", ns))
    b = _jxl_with_xmp(tmp / "b", "b", _packet("<xmpNote:HasExtendedXMP>BBB</xmpNote:"
                                              "HasExtendedXMP>", ns))
    d = _diff(a, b, "jxl->jxl")
    assert not [x for x in d if "HasExtendedXMP" in x[1]], d


@needs_tools
def test_r4_a_valid_empty_packet_is_no_xmp_not_unread(tmp_path):
    tmp = tmp_path / HOSTILE
    a = _jxl_with_xmp(tmp / "a", "a", _packet("", ""))
    b = _jxl_with_xmp(tmp / "b", "b", _packet("", ""))
    d = _diff(a, b, "jxl->jxl")
    assert not [x for x in d if x[2] == "unread"], d
    # A packet that is not XML is still unread.
    assert _c()._xmp_property_count([_packet("", "")]) == 0
    assert _c()._xmp_property_count([_packet("<exif:A>1</exif:A>", EXIF_NS)]) == 1
    with pytest.raises(ValueError):
        _c()._xmp_property_count([b"<x:xmpmeta><rdf:RDF"])


def test_r5_the_structure_token_table_is_what_runs(monkeypatch):
    c = _c()
    assert callable(c._STRUCTURE_TOKENS["jxlphoto-depth"])
    seen = []
    monkeypatch.setitem(c._STRUCTURE_TOKENS, "jxlphoto-depth",
                        lambda ctx: seen.append(ctx["page"]) or [("jxlphoto-depth", "x", "")])
    out = c._structure_token_problems([], {}, "<", 3)
    assert seen == [3] and ("jxlphoto-depth", "x", "") in out


@needs_tools
def test_r6_tiff_to_jxl_sees_the_group_thumb_and_provenance_tokens_go(tmp_path):
    tmp = tmp_path / HOSTILE
    tmp.mkdir()
    tif = build_tiff(tmp / "p.tif", [dict(), dict(bits=8, spp=1, subfiletype=1)])
    c = _c()
    prov = [f"jxlphoto-src:{c._source_path_id(tif)}", "jxlphoto-srcsum:0",
            "jxlphoto-codesum:x"]
    p0 = ["jxlphoto-depth:16", "jxlphoto-mpg:abc", "jxlphoto-pages:2",
          "jxlphoto-origin:tiff16"] + prov
    p1 = ["jxlphoto-depth:8", "jxlphoto-grayscale", "jxlphoto-page:1", "jxlphoto-thumb",
          "jxlphoto-mpg:abc", "jxlphoto-pages:2", "jxlphoto-origin:tiff8"] + prov

    def toks(page, tokens):
        jxl = _jxl_with_xmp(tmp / f"j{len(list(tmp.iterdir()))}", "x", tokens=tokens)
        return {(k, kind) for g, k, kind in _keys(_diff(tif, jxl, "tiff->jxl", page, 0))
                if g == "tokens"}

    assert toks(0, p0) == set()
    assert toks(1, p1) == set()
    assert toks(0, [t for t in p0 if "mpg" not in t]) == {("jxlphoto-mpg", "lost")}
    assert ("jxlphoto-subfiletype", "lost") in toks(1, [t for t in p1 if "thumb" not in t])
    for name in ("jxlphoto-src", "jxlphoto-srcsum", "jxlphoto-codesum", "jxlphoto-origin"):
        assert (name, "lost") in toks(0, [t for t in p0 if not t.startswith(name + ":")]), name
    assert ("jxlphoto-origin", "changed") in toks(0, [t.replace("tiff16", "tiff8")
                                                     for t in p0])


def _raw(value, offset):
    return _c()._RawTag(7, len(value), value, offset, len(value))


def test_a_moved_maker_note_is_told_from_a_changed_one():
    c = _c()
    base = bytearray(b"OLYMP\x00\x01\x00" + bytes(40))
    struct.pack_into("<I", base, 12, 1000)
    struct.pack_into(">I", base, 24, 1200)
    moved = bytearray(base)
    struct.pack_into("<I", moved, 12, 1000 + 64)
    struct.pack_into(">I", moved, 24, 1200 + 64)
    assert c._maker_note_relocated(_raw(bytes(base), 500), _raw(bytes(moved), 564))
    changed = bytearray(moved)
    changed[30] ^= 1
    assert not c._maker_note_relocated(_raw(bytes(base), 500), _raw(bytes(changed), 564))
    assert not c._maker_note_relocated(_raw(bytes(base), 500), _raw(bytes(moved), 500))
    assert not c._maker_note_relocated(_raw(bytes(base), 500), _raw(bytes(moved[:-1]), 564))


@needs_tools
def test_windows_padding_may_be_left_out_but_not_changed(tmp_path):
    tmp = tmp_path / HOSTILE
    page = camera_page(maker_note=None)
    page["ifd"][59932] = U(b"\x1c\xea" + bytes(30))
    tif = build_tiff(tmp / "pad.tif", [page])
    log = _encode(tmp, tmp, tmp / "out")
    d = _diff(tif, tmp / "out" / "pad.jxl")
    assert not _exif_only(d) and not [x for x in d if x[0] == "tifftag"], (d, log[-2000:])
    c = _c()
    assert c._MAY_CHANGE["tiff->jxl"][("tifftag", "59932")][1] == "if_lost_padding"


@needs_tools
@pytest.mark.parametrize("mode", ["history", "software"])
def test_the_encoder_s_software_value_rides_in_the_block(tmp_path, mode):
    """The block is written last, after the encoder's `-Software=` (the
    record's visible copy, or a stale record taken out): it carries that
    value, or it would put the TIFF's back -- and a write after it is refused
    when the maker note cannot be parsed (this page's cannot)."""
    tmp = tmp_path / HOSTILE_PCT
    page = camera_page()
    page["ifd"][305] = A("MySoft | gen=1 | cjxl d=1.0 e=8")
    tif = build_tiff(tmp / "sw.tif", [page])
    log = _encode(tmp, tmp, tmp / "out", "--encode-tag", mode, "--distance", "0.5")
    jxl = tmp / "out" / "sw.jxl"
    _bo, dirs = _exif_dirs_of(jxl)
    sw = bytes(dirs["IFD0"][305].value).rstrip(b"\x00").decode("utf-8")
    if mode == "history":
        assert sw == "MySoft", (sw, log[-2000:])
    else:
        assert sw.startswith("MySoft | gen=2 | cjxl d=1.0 e=8 | cjxl d=0.5 e="), sw
    # Nothing else of the EXIF moves for it.
    d = [x for x in _diff(tif, jxl) if x[0] in ("IFD0", "ExifIFD", "GPS", "Interop")
         and x[1] != "305"]
    assert not d, d


@needs_tools
def test_the_inherited_flag_on_a_page_with_its_own_exif_is_said(synth):
    s = synth["plain"]
    c = _c()
    src = s["syn"] / "two.tif"
    lying = s["root"] / "lying"
    lying.mkdir()
    shutil.copy2(s["out"] / "two_page1.jxl", lying / "x.jxl")
    # -m: its maker note (unknown to ExifTool) blocks any write otherwise.
    r = _exiftool(["-overwrite_original", "-m",
                   f"-XMP-dc:Relation+={c.EXIF_INHERITED_FLAG}"], lying / "x.jxl")
    assert r.returncode == 0, r.stderr
    d = _diff(src, lying / "x.jxl", sp=1)
    assert ("tokens", c.EXIF_INHERITED_FLAG, "added") in _keys(d), d


def test_a_derivative_drops_the_inherited_exif_flag():
    c = _c()
    assert ("tokens", "jxlphoto-exif") in c._MAY_CHANGE["jxl->jxl:derived"]
    rec = _load("jxl_recompressor")
    dec = _load("jxl_tiff_decoder")
    assert rec.EXIF_INHERITED_XMP_FLAG == c.EXIF_INHERITED_FLAG
    assert c.EXIF_INHERITED_FLAG in _enc()._INTERNAL_RELATION_PREFIXES
    assert dec._common.EXIF_INHERITED_FLAG == c.EXIF_INHERITED_FLAG

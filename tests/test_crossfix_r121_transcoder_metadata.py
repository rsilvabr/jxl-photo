"""Round 121 (v2.31.1-dev22): the transcoder's lossy routes carry the EXIF and
the XMP as stored (U-12, U-15, U-19, U-20, U-22; the cross-review's C-1 to
C-4c).

Up to 2.31.1-dev21 the lossy JPEG/PNG -> JXL and every JXL -> JPEG/PNG export
copied the EXIF tag by tag (`-exif:all#`: maker notes rebuilt, a Nikon's
ContrastCurve and preview gone, the "mandatory" tags invented, a PNG's Interop
IFD lost) and the XMP by name (`-xmp:all`: exif:FNumber 283/100 rewritten as
2.83, Camera Raw's properties moved into another namespace, a namespace
ExifTool does not know left out). Now:
- the EXIF is the source's block AS STORED, written with `-Exif<=` in the
  output's LAST command (cjxl's or the codec's own copy taken out first);
  the export's edits (the orientation, the IFD1 thumbnail, the sizes, the
  Interop clear) are made on the block in Python (_exif_block_edited);
- the XMP is one block (`-XMP`), a JPEG's Extended XMP put together with it
  for a JXL;
- a JPEG's IPTC record rides as `jxlphoto-tifftag:33723:7:<hex>`, and the
  source's ICC profile as `jxlphoto-iccprofile` when cjxl did not keep it.

REAL cjxl, djxl and exiftool, in hostile folders (Japanese, `[ ]`, a space,
`%`, and one path longer than 260 characters). The owner's files in
E:\\TESTE are used when present (skipped otherwise), copied, never changed.
"""
import hashlib
import importlib.util
import json
import os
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

HOSTILE = "写真 [r121] 100%off %d (2)"
_TOOLS = ("cjxl", "djxl", "exiftool")
needs_tools = pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                                 reason=f"needs {', '.join(_TOOLS)} on PATH")

OWNER = Path(r"E:\TESTE\JPEG_varied")
NIKON = OWNER / "nikon_srgb_profile__DSC_1242.JPG"
NIKON_ZF = OWNER / "nikonzf_mpo3_422_o8___DSC0133.JPG"
BASELINE420 = OWNER / "baseline420__DSCN9990.jpg"
BAD_IFD1 = OWNER / "bad_ifd1__0005 (2).jpg"
MN_OFFSETS = OWNER / "makernote_offsets__DSC03715.JPG"
PIXEL_EXT = OWNER / "mpf_pixel_srgb__PXL_20250210_050603096.jpg"
owner = pytest.mark.skipif(not OWNER.is_dir(), reason="E:\\TESTE\\JPEG_varied not present")

ACME_XMP = (
    '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'
    '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
    'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
    '<rdf:Description rdf:about="" xmlns:exif="http://ns.adobe.com/exif/1.0/" '
    'xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/" '
    'xmlns:acme="http://acme.example/ns/1.0/" '
    'exif:FNumber="283/100" crs:Saturation="+10" acme:Roll="12" acme:Frame="3"/>'
    '</rdf:RDF></x:xmpmeta>\n<?xpacket end="w"?>')


# ----------------------------------------------------------------- helpers
_MODS = {}


def _tr():
    if "tr" not in _MODS:
        sys.path.insert(0, str(SCRIPTS))
        try:
            spec = importlib.util.spec_from_file_location(
                "r121_transcoder", str(SCRIPTS / "jxl_jpeg_transcoder.py"))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        finally:
            sys.path.remove(str(SCRIPTS))
        _MODS["tr"] = mod
    return _MODS["tr"]


def _run(tmp, *args, timeout=900):
    env = {**os.environ, "JXLPHOTO_LOG_DIR": str(tmp / "logs"), "JXLPHOTO_SETTINGS": "",
           "JXLPHOTO_JXL_THUMB": "0", "JXLPHOTO_NO_UPDATE_CHECK": "1",
           "APPDATA": str(tmp / "appdata")}
    (tmp / "appdata").mkdir(exist_ok=True)
    r = subprocess.run([sys.executable, str(SCRIPTS / "jxl_jpeg_transcoder.py"),
                        *map(str, args)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, env=env, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def _exiftool(*args, cwd=None):
    """exiftool with `args`; a Path among them is handed over by its NAME, run
    in its folder (ExifTool reads `[ ]` in a folder as a wildcard, and its
    command line in the ANSI code page)."""
    paths = [a for a in args if isinstance(a, Path)]
    if paths:
        cwd = paths[0].parent
        args = [a.name if isinstance(a, Path) else a for a in args]
    r = subprocess.run(["exiftool", *map(str, args)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", cwd=cwd)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


def _find(folder, name):
    """Files of that exact name below `folder` (never a glob: `[a]`)."""
    return [Path(d) / f for d, _s, files in os.walk(folder) for f in files if f == name]


def _block(path):
    m = _tr()
    head = Path(path).read_bytes()[:8]
    kind = ("jpeg" if head[:2] == b"\xff\xd8" else
            "png" if head == b"\x89PNG\r\n\x1a\n" else "jxl")
    return m._common._exif_blob_of(m._G, str(path), kind)


def _xmp_text(path):
    m = _tr()
    head = Path(path).read_bytes()[:8]
    kind = ("jpeg" if head[:2] == b"\xff\xd8" else
            "png" if head == b"\x89PNG\r\n\x1a\n" else "jxl")
    return b"".join(m._common._xmp_packets(m._G, kind, str(path), None)).decode("utf-8")


def _relation(path):
    out = json.loads(_exiftool("-j", "-XMP-dc:Relation", path))[0].get("Relation", [])
    return [out] if isinstance(out, str) else list(out)


def _diff(src, dst, route):
    m = _tr()
    return m._common._metadata_diff(m._G, str(src), str(dst), route)


_EXIF_GROUPS = ("IFD0", "ExifIFD", "GPS", "Interop", "MakerNotes", "EXIF")


def _photo_like(shape, top, seed):
    """Round 126: a gradient plus grain, not pure noise: every lossy JPEG/PNG
    -> JXL of the transcoder is checked against its 25 dB PSNR floor since
    2.31.2-dev2, and noise at d=1 decodes at about 21 dB."""
    grad = np.linspace(0.1, 0.9, shape[1])[None, :, None] * np.ones(shape)
    return (grad + np.random.default_rng(seed).random(shape) * 0.1) * top


def _plain_jpeg(path, seed=1, w=160, h=120, icc=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.fromarray(_photo_like((h, w, 3), 255, seed).astype(np.uint8))
    img.save(path, quality=90, **({"icc_profile": icc} if icc else {}))
    return path


def _jpeg_with_segment(path, marker, payload):
    data = path.read_bytes()
    path.write_bytes(data[:2] + bytes((0xFF, marker)) + struct.pack(">H", len(payload) + 2)
                     + payload + data[2:])


def _exif_rotated(orientation=6, w=160, h=120):
    """IFD0 Make + Orientation, an ExifIFD with the stored sizes and a
    rational FNumber, an IFD1 thumbnail pointer: big-endian (a camera's)."""
    bo = ">"
    make = b"R121CAM\x00"
    ifd0_off = 8
    n0 = 3
    exif_off = ifd0_off + 2 + 12 * n0 + 4
    n1 = 3
    ifd1_off = exif_off + 2 + 12 * n1 + 4
    make_off = ifd1_off + 2 + 12 + 4
    fn_off = make_off + len(make)
    ifd0 = (struct.pack(bo + "H", n0)
            + struct.pack(bo + "HHII", 0x010F, 2, len(make), make_off)
            + struct.pack(bo + "HHIHH", 0x0112, 3, 1, orientation, 0)
            + struct.pack(bo + "HHII", 0x8769, 4, 1, exif_off)
            + struct.pack(bo + "I", ifd1_off))
    exif = (struct.pack(bo + "H", n1)
            + struct.pack(bo + "HHII", 0x829D, 5, 1, fn_off)
            + struct.pack(bo + "HHIHH", 0xA002, 3, 1, w, 0)
            + struct.pack(bo + "HHIHH", 0xA003, 3, 1, h, 0)
            + struct.pack(bo + "I", 0))
    ifd1 = (struct.pack(bo + "H", 1) + struct.pack(bo + "HHIHH", 0x0103, 3, 1, 6, 0)
            + struct.pack(bo + "I", 0))
    return (b"MM\x00*" + struct.pack(bo + "I", ifd0_off) + ifd0 + exif + ifd1 + make
            + struct.pack(bo + "II", 283, 100))


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """Every input of the module made once, converted once (JPEG/PNG -> JXL,
    lossy), and exported once (JPEG and PNG)."""
    if not all(shutil.which(t) for t in _TOOLS):
        pytest.skip("needs cjxl, djxl, exiftool")
    tmp = tmp_path_factory.mktemp("r121")
    root = tmp / HOSTILE
    jpgs = root / "jpg_in"
    pngs = root / "png_in"
    jpgs.mkdir(parents=True)
    pngs.mkdir(parents=True)
    # 1. EXIF from ExifTool + the acme/crs/283-100 XMP packet
    x = _plain_jpeg(jpgs / "xmpval [a] 1.jpg")
    (tmp / "acme.xmp").write_text(ACME_XMP, encoding="utf-8")
    _exiftool("-overwrite_original", "-Make=R121", "-Model=Test", "-FNumber=2.83",
              "-ISO=200", f"-XMP<={tmp / 'acme.xmp'}", x.name, cwd=x.parent)
    # 2. a rotated JPEG, its EXIF raw (big-endian, IFD1, a rational)
    rot = _plain_jpeg(jpgs / "rotated 6.jpg")
    _jpeg_with_segment(rot, 0xE1, b"Exif\x00\x00" + _exif_rotated(6))
    # 3. IPTC + an sRGB profile littleCMS made (cjxl turns it into its enum)
    from PIL import ImageCms
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    ip = _plain_jpeg(jpgs / "iptc icc.jpg", icc=icc)
    _exiftool("-overwrite_original", "-IPTC:Caption-Abstract=caption r121",
              "-IPTC:Keywords=a", "-IPTC:Keywords=b", "-IPTC:SpecialInstructions=only iim",
              "-Make=R121", ip.name, cwd=ip.parent)
    # 4. the owner's files
    for f in (NIKON, NIKON_ZF, BASELINE420, BAD_IFD1, MN_OFFSETS, PIXEL_EXT):
        if f.is_file():
            shutil.copy2(f, jpgs / f.name)
    # 5. a 16-bit PNG with an eXIf of its own: an Interop IFD, no
    #    YCbCrPositioning (written with NoMandatory)
    m = _tr()
    arr = _photo_like((48, 64, 3), 65535, 5).astype(np.uint16)
    p16 = pngs / "png16 [del].png"
    p16.write_bytes(m._common.make_png_bytes(arr))
    _exiftool("-overwrite_original", "-api", "NoMandatory=1", "-IFD0:Make=R121PNG",
              "-InteropIndex=R98", "-InteropVersion=0100", "-ExifIFD:ISO=400",
              p16.name, cwd=p16.parent)
    srcs = {f.name: f.read_bytes() for d in (jpgs, pngs) for f in d.iterdir()}
    rc_j, out_j = _run(tmp, jpgs, "--mode", "1", "--force-convert", "--from-jpeg",
                       "--distance", "1", "--workers", "4")
    rc_p, out_p = _run(tmp, pngs, "--mode", "1", "--force-convert", "--distance", "1",
                       "--workers", "4")
    exports = {}
    for fmt in ("jpeg", "png"):
        rc, out = _run(tmp, jpgs / "converted_jxl", "--mode", "1", "--decode",
                       "--force-convert", "--format", fmt, "--workers", "4")
        exports[fmt] = (rc, out)
    return {"tmp": tmp, "jpgs": jpgs, "pngs": pngs, "icc": icc, "srcs": srcs,
            "enc": (rc_j, out_j), "enc_png": (rc_p, out_p), "exports": exports}


def _jxl(built, name, folder="jpgs"):
    return built[folder] / "converted_jxl" / (Path(name).stem + ".jxl")


def _export(built, name, fmt):
    folder = built["jpgs"] / "converted_jxl"
    hits = _find(folder, Path(name).stem + (".jpg" if fmt == "jpeg" else ".png"))
    assert len(hits) == 1, (name, fmt, hits, built["exports"][fmt][1][-3000:])
    return hits[0]


# ------------------------------------------------------------------- runs
@needs_tools
def test_every_run_ends_well(built):
    assert built["enc"][0] == 0, built["enc"][1]
    assert built["enc_png"][0] == 0, built["enc_png"][1]
    for fmt, (rc, out) in built["exports"].items():
        assert rc == 0, (fmt, out)
    for _rc, out in [built["enc"], built["enc_png"], *built["exports"].values()]:
        assert "Traceback" not in out, out


@needs_tools
def test_the_sources_are_untouched(built):
    for d in (built["jpgs"], built["pngs"]):
        for f in d.iterdir():
            if f.is_file():
                assert f.read_bytes() == built["srcs"][f.name], f


# ------------------------------------------------------- EXIF as stored
@needs_tools
@pytest.mark.parametrize("name", ["xmpval [a] 1.jpg", "rotated 6.jpg", "iptc icc.jpg",
                                  NIKON.name, NIKON_ZF.name, BASELINE420.name, BAD_IFD1.name,
                                  MN_OFFSETS.name, PIXEL_EXT.name])
def test_the_jxl_holds_the_jpeg_s_exif_block_as_stored(built, name):
    src = built["jpgs"] / name
    if not src.exists():
        pytest.skip("the owner's file is not present")
    assert _block(_jxl(built, name)) == _block(src)


@needs_tools
def test_the_png_s_exif_block_as_stored_no_mandatory_tag_interop_kept(built):
    src = built["pngs"] / "png16 [del].png"
    jxl = _jxl(built, src.name, "pngs")
    assert _block(jxl) == _block(src)
    tags = json.loads(_exiftool("-j", "-G1", "-a", "-YCbCrPositioning", "-InteropIndex",
                                "-ExifVersion", jxl))[0]
    assert "IFD0:YCbCrPositioning" not in tags, tags
    assert "ExifIFD:ExifVersion" not in tags, tags
    assert tags.get("InteropIFD:InteropIndex", "").startswith("R98"), tags


@needs_tools
@owner
@pytest.mark.parametrize("nikon", [NIKON, NIKON_ZF], ids=["DSC_1242", "Zf_DSC0133"])
def test_c1_a_nikon_s_maker_note_keeps_its_contrast_curve_and_preview(built, nikon):
    if not nikon.is_file():
        pytest.skip("the owner's Nikon JPEG")
    jxl = _jxl(built, nikon.name)
    # ContrastCurve (578 bytes) and the maker note's own preview (PreviewIFD;
    # the Zf's preview is an MPF image after the picture, not EXIF), byte for
    # byte as the JPEG holds them.
    names = ("-Nikon:ContrastCurve", "-PreviewIFD:PreviewImage")
    want = json.loads(_exiftool("-j", "-G1", "-b", *names, built["jpgs"] / nikon.name))[0]
    got = json.loads(_exiftool("-j", "-G1", "-b", *names, jxl))[0]
    assert "Nikon:ContrastCurve" in want
    want.pop("SourceFile"), got.pop("SourceFile")
    assert got == want, (sorted(got), sorted(want))
    d = _diff(built["jpgs"] / nikon.name, jxl, "jpeg->jxl")
    assert not [x for x in d if x[0] in _EXIF_GROUPS], d


@needs_tools
def test_no_metadata_difference_on_a_plain_lossy_jpeg(built):
    name = "xmpval [a] 1.jpg"
    d = _diff(built["jpgs"] / name, _jxl(built, name), "jpeg->jxl")
    assert d == [], d


# ---------------------------------------------------------- XMP as stored
@needs_tools
@pytest.mark.parametrize("fmt", [None, "jpeg", "png"])
def test_c2b_c4c_the_xmp_values_and_namespaces_arrive_as_written(built, fmt):
    name = "xmpval [a] 1.jpg"
    out = _jxl(built, name) if fmt is None else _export(built, name, fmt)
    text = _xmp_text(out)
    assert 'exif:FNumber="283/100"' in text or "<exif:FNumber>283/100<" in text, text
    assert "acme:Roll" in text and "acme:Frame" in text, text
    assert "crs:Saturation" in text, text
    reading = json.loads(_exiftool("-j", "-G1", "-XMP-crs:Saturation",
                                   "-XMP-exif:Saturation", out))[0]
    assert "XMP-crs:Saturation" in reading and "XMP-exif:Saturation" not in reading, reading


@needs_tools
@owner
@pytest.mark.parametrize("fmt", [None, "png"])
def test_camera_raw_settings_of_a_real_jpeg_stay_in_their_namespace(built, fmt):
    if not BASELINE420.is_file():
        pytest.skip("the owner's file")
    src = built["jpgs"] / BASELINE420.name
    want = {k: v for k, v in json.loads(_exiftool("-j", "-G1", "-XMP-crs:all", src))[0].items()
            if k.startswith("XMP-crs:")}
    if not want:
        pytest.skip("no Camera Raw settings in this file")
    out = _jxl(built, src.name) if fmt is None else _export(built, src.name, fmt)
    got = json.loads(_exiftool("-j", "-G1", "-XMP-crs:all", out))[0]
    assert {k: got.get(k) for k in want} == want


@needs_tools
@owner
def test_a_jpeg_s_extended_xmp_is_put_together_in_the_jxl(built):
    if not PIXEL_EXT.is_file():
        pytest.skip("the owner's Pixel JPEG")
    jxl = _jxl(built, PIXEL_EXT.name)
    tags = json.loads(_exiftool("-j", "-G1", "-XMP-GCamera:HDRPlusMakerNote",
                                "-XMP-xmpNote:HasExtendedXMP", "-XMP-hdrgm:all", jxl))[0]
    assert "XMP-GCamera:HDRPlusMakerNote" in tags, tags
    assert "XMP-xmpNote:HasExtendedXMP" not in tags, tags
    assert not [k for k in tags if k.startswith("XMP-hdrgm")], tags     # #641


def test_the_extended_xmp_merge_refuses_a_wrong_md5(tmp_path):
    """The extension is put in only when its MD5 is the GUID the main packet
    names; anything else falls back to the copy by name (RuntimeError)."""
    m = _tr()
    guid = "0" * 32
    main = (b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/'
            b'1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about="" xmlns:xmpNote='
            b'"http://ns.adobe.com/xmp/note/" xmpNote:HasExtendedXMP="' + guid.encode()
            + b'"/></rdf:RDF></x:xmpmeta>')
    ext = (b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/'
           b'1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about="" xmlns:a="urn:a" '
           b'a:b="c"/></rdf:RDF></x:xmpmeta>')
    p = _plain_jpeg(tmp_path / "写真 [x] e.jpg")
    _jpeg_with_segment(p, 0xE1, b"http://ns.adobe.com/xmp/extension/\x00" + guid.encode()
                       + struct.pack(">II", len(ext), 0) + ext)
    _jpeg_with_segment(p, 0xE1, b"http://ns.adobe.com/xap/1.0/\x00" + main)
    with pytest.raises(RuntimeError, match="MD5"):
        m._jpeg_xmp_merged(p)
    good = hashlib.md5(ext).hexdigest().upper()
    q = _plain_jpeg(tmp_path / "写真 [x] g.jpg")
    _jpeg_with_segment(q, 0xE1, b"http://ns.adobe.com/xmp/extension/\x00" + good.encode()
                       + struct.pack(">II", len(ext), 0) + ext)
    _jpeg_with_segment(q, 0xE1, b"http://ns.adobe.com/xap/1.0/\x00"
                       + main.replace(guid.encode(), good.encode()))
    merged = m._jpeg_xmp_merged(q)
    assert b'a:b="c"' in merged and b"HasExtendedXMP" not in merged, merged


# ------------------------------------------------------------ IPTC and ICC
@needs_tools
def test_the_iptc_record_rides_as_its_token(built):
    m = _tr()
    src = built["jpgs"] / "iptc icc.jpg"
    segs = m._common._jpeg_app_segments(str(src))
    body = b"".join(p[14:] for k, p in segs if k == 0xED)
    iim = b"".join(v for rid, v in m._common._irb_resources(body) if rid == 0x0404)
    assert iim
    toks = [t for t in _relation(_jxl(built, src.name))
            if t.startswith("jxlphoto-tifftag:33723:")]
    assert toks == [f"jxlphoto-tifftag:33723:7:{iim.hex()}"], toks
    # never into an export (#646)
    for fmt in ("jpeg", "png"):
        assert not [t for t in _relation(_export(built, src.name, fmt))
                    if t.startswith("jxlphoto-tifftag:")]


@needs_tools
def test_the_profile_cjxl_turned_into_its_enum_rides_as_its_token(built):
    m = _tr()
    src = built["jpgs"] / "iptc icc.jpg"
    jxl = _jxl(built, src.name)
    if m._header_fields(jxl).get("icc") is not False:
        pytest.skip("this cjxl kept the profile as a blob")
    toks = [t for t in _relation(jxl) if t.startswith("jxlphoto-iccprofile:")]
    assert toks == [m._icc_profile_token(built["icc"])]
    # and the export gets the original profile back, byte for byte
    out = _export(built, src.name, "jpeg")
    assert m._common._side_icc("jpeg", str(out), None, None, None) == built["icc"]
    assert not [t for t in _relation(out) if t.startswith("jxlphoto-iccprofile:")]


# ----------------------------------------------------- exports: the edits
@needs_tools
def test_a_rotated_jpeg_comes_back_with_its_block_as_stored(built):
    """JPEG_ORIENTATION "original": the pixels turned back, the tag back to
    6 -- made on the block, which is then the JPEG's own, byte for byte."""
    name = "rotated 6.jpg"
    assert _block(_export(built, name, "jpeg")) == _block(built["jpgs"] / name)


@needs_tools
def test_an_upright_png_export_gets_its_edits_on_the_block(built):
    m = _tr()
    name = "rotated 6.jpg"
    out = _export(built, name, "png")
    blob = _block(out)
    src = _block(built["jpgs"] / name)
    bo, dirs = m._common._exif_blob_dirs(blob)
    assert struct.unpack(bo + "H", bytes(dirs["IFD0"][274].value)[:2])[0] == 1
    assert struct.unpack(bo + "I", blob[4:8])[0] == 8
    # IFD1 dropped (IFD0's next pointer 0), the sizes swapped, the rest as stored
    n0 = struct.unpack(bo + "H", blob[8:10])[0]
    assert struct.unpack(bo + "I", blob[10 + 12 * n0:14 + 12 * n0])[0] == 0
    e = dirs["ExifIFD"]
    assert (struct.unpack(bo + "H", bytes(e[40962].value)[:2])[0],
            struct.unpack(bo + "H", bytes(e[40963].value)[:2])[0]) == (120, 160)
    assert blob[-8:] != b"" and src[:8] == blob[:8]
    assert bytes(dirs["ExifIFD"][0x829D].value) == struct.pack(">II", 283, 100)


@needs_tools
@pytest.mark.parametrize("fmt", ["jpeg", "png"])
def test_exports_keep_the_exif_groups_of_their_jxl(built, fmt):
    for name in ("xmpval [a] 1.jpg", "iptc icc.jpg", NIKON.name, NIKON_ZF.name,
                 BAD_IFD1.name, MN_OFFSETS.name):
        if not (built["jpgs"] / name).exists():
            continue
        out = _export(built, name, fmt)
        d = _diff(_jxl(built, name), out, f"jxl->{fmt}")
        assert not [x for x in d if x[0] in _EXIF_GROUPS], (name, d)


# -------------------------------------------- fallbacks and the safety rule
@needs_tools
def test_a_block_exiftool_refuses_goes_tag_by_tag_once(tmp_path, monkeypatch):
    """The last command with `-Exif<=` fails: it runs again once with the
    EXIF copied tag by tag (an INFO line); the output still has EXIF."""
    m = _tr()
    m.setup_logger()
    src = _plain_jpeg(tmp_path / HOSTILE / "refused.jpg")
    _exiftool("-overwrite_original", "-Make=R121", "-ISO=100", src.name, cwd=src.parent)
    real = m._run_exiftool_argfile
    refused = []

    def once(args, *a, **k):
        if not refused and any(str(x).startswith("-Exif<=") for x in args):
            refused.append(list(args))
            return subprocess.CompletedProcess(args, 1, "", "Error: simulated")
        return real(args, *a, **k)

    monkeypatch.setattr(m, "_run_exiftool_argfile", once)
    out = src.parent / "converted_jxl" / "refused.jxl"
    out.parent.mkdir()
    res = m.encode_to_jxl(src, out, out, 7, 1.0, False, False)
    assert res[1] == "ok", res
    assert refused
    tags = json.loads(real(["-j", "-IFD0:Make", str(out)], timeout=60).stdout)[0]
    assert tags.get("Make") == "R121", tags


@needs_tools
def test_a_png_block_too_large_for_a_jpeg_is_copied_tag_by_tag(tmp_path):
    """A PNG's eXIf can outgrow a JPEG's APP1; its JPEG export copies it tag
    by tag (dev21's way), with an INFO line, and still ends well. On the
    ImageMagick route (a resize): djxl's own JPEG of such a JXL fails in djxl
    ("Bogus marker length"), in dev21 as here."""
    folder = tmp_path / HOSTILE / "big"
    folder.mkdir(parents=True)
    png = folder / "big exif.png"
    Image.fromarray(_photo_like((40, 50, 3), 255, 9).astype(np.uint8)).save(png)
    (folder / "comment.txt").write_text("x" * 70000, encoding="ascii")
    _exiftool("-overwrite_original", "-IFD0:Make=R121BIG", "-ExifIFD:UserComment<=comment.txt",
              png.name, cwd=folder)
    (folder / "comment.txt").unlink()
    assert len(_block(png)) > 65527
    rc, out = _run(tmp_path, folder, "--mode", "1", "--force-convert", "--distance", "1")
    assert rc == 0, out
    jxl = folder / "converted_jxl" / "big exif.jxl"
    assert _block(jxl) == _block(png)
    rc, out = _run(tmp_path, folder / "converted_jxl", "--mode", "1", "--decode",
                   "--force-convert", "--format", "jpeg", "--resize-long", "40")
    assert rc == 0, out
    assert "EXIF copied tag by tag" in " ".join(out.split()), out
    jpg = _find(folder / "converted_jxl", "big exif.jpg")[0]
    assert json.loads(_exiftool("-j", "-Make", jpg))[0].get("Make") == "R121BIG"


_DUP_XMP = (b"<?xpacket begin='\xef\xbb\xbf' id='W5M0MpCehiHzreSzNTczkc9d'?>\n"
            b"<x:xmpmeta xmlns:x='adobe:ns:meta/'>\n"
            b"<rdf:RDF xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#'>\n"
            b" <rdf:Description xmlns:xmp='http://ns.adobe.com/xap/1.0/'>\n"
            b"  <xmp:Rating>3</xmp:Rating>\n  <xmp:Rating>3</xmp:Rating>\n"
            b" </rdf:Description>\n"
            b" <rdf:Description xmlns:dc='http://purl.org/dc/elements/1.1/'>\n"
            b"  <dc:format>image/jpeg</dc:format>\n"
            b" </rdf:Description>\n"
            b"</rdf:RDF>\n</x:xmpmeta>\n<?xpacket end='r'?>")


@needs_tools
@pytest.mark.parametrize("delete", [False, True], ids=["convert", "delete"])
def test_an_xmp_exiftool_will_not_edit_is_copied_by_name(tmp_path, delete):
    """A JPEG whose XMP repeats a property (Canon's Digital Photo Professional
    wrote such packets): ExifTool reads it without a word but leaves the whole
    XMP write of a command out ("[Minor] Duplicate XMP property", exit 0).
    The block copied as stored then took none of the marks, and the codesum
    check failed the file -- dev21 converted it (its copy by name). Now the
    XMP is copied by name for that file (an INFO line), the marks land, and
    --delete-source deletes it behind a complete JXL."""
    folder = tmp_path / HOSTILE / ("dupdel" if delete else "dup")
    folder.mkdir(parents=True)
    jpg = folder / "dup [xmp] 1.jpg"
    _plain_jpeg(jpg, seed=12)
    (folder / "dup.xmp").write_bytes(_DUP_XMP)
    _exiftool("-overwrite_original", "-XMP<=dup.xmp", jpg.name, cwd=folder)
    (folder / "dup.xmp").unlink()
    assert _xmp_text(jpg).count("xmp:Rating>3<") >= 2
    args = ["--mode", "1", "--force-convert", "--from-jpeg", "--distance", "1"]
    if delete:
        args += ["--delete-source", "--delete-confirm-off"]
    rc, out = _run(tmp_path, folder, *args)
    assert rc == 0, out
    flat = " ".join(out.split())
    assert "XMP copied by name (ExifTool would not edit the block" in flat, out
    jxl = folder / "converted_jxl" / "dup [xmp] 1.jxl"
    rel = _relation(jxl)
    assert any(t.startswith("jxlphoto-codesum:") for t in rel), rel
    assert any(t.startswith("jxlphoto-src:") for t in rel), rel
    assert json.loads(_exiftool("-j", "-XMP-xmp:Rating", jxl))[0].get("Rating") == 3
    assert jpg.exists() is (not delete), out


@needs_tools
def test_delete_source_deletes_only_behind_a_jxl_holding_the_block(tmp_path):
    """The PNG goes with --delete-source: its JXL holds its EXIF block and
    XMP. A JPEG whose block would not land (simulated by the test double of
    the round's own check, in-process) is kept: see the #639 tests."""
    folder = tmp_path / HOSTILE / "del"
    folder.mkdir(parents=True)
    m = _tr()
    arr = _photo_like((40, 50, 3), 65535, 6).astype(np.uint16)
    png = folder / "png16 del.png"
    png.write_bytes(m._common.make_png_bytes(arr))
    _exiftool("-overwrite_original", "-api", "NoMandatory=1", "-IFD0:Make=R121DEL",
              "-InteropIndex=R98", png.name, cwd=folder)
    want = _block(png)
    # Round 124: the transcoder's lossy floor is 25 dB; noise at d=1 gives
    # 20-21 dB, so a sound JXL of these noise pictures is made at d=0.2.
    rc, out = _run(tmp_path, folder, "--mode", "1", "--force-convert", "--distance", "0.2",
                   "--delete-source", "--delete-confirm-off")
    assert rc == 0, out
    assert not png.exists(), out
    assert _block(folder / "converted_jxl" / "png16 del.jxl") == want


@needs_tools
def test_a_path_past_260_characters(tmp_path):
    deep = tmp_path / HOSTILE
    while len(str(deep)) < 250:
        deep = deep / "長いフォルダ [x] 名前"
    deep.mkdir(parents=True)
    src = _plain_jpeg(deep / "DSC_0001 (2).jpg")
    _jpeg_with_segment(src, 0xE1, b"Exif\x00\x00" + _exif_rotated(6))
    rc, out = _run(tmp_path, deep, "--mode", "1", "--force-convert", "--from-jpeg",
                   "--distance", "1")
    assert rc == 0, out
    jxl = deep / "converted_jxl" / "DSC_0001 (2).jxl"
    assert len(str(jxl)) > 260
    assert _block(jxl) == _block(src)
    rc, out = _run(tmp_path, deep / "converted_jxl", "--mode", "1", "--decode",
                   "--force-convert", "--format", "jpeg")
    assert rc == 0, out
    back = _find(deep / "converted_jxl", "DSC_0001 (2).jpg")[0]
    assert _block(back) == _block(src)


def test_an_edit_in_place_keeps_the_field_s_unused_bytes():
    """A firmware's SHORT Orientation stored as `08 00 15 00`: the export
    that writes the same orientation back (JPEG_ORIENTATION "original")
    gave `08 00 00 00`, one byte of the block that was not where it was. A
    value of the same type and count keeps the field's other bytes; a new
    value changes its own two only."""
    m = _tr()
    blk = bytes.fromhex(
        "49492a000800000003001201030001000000080015003201020014000000320000006987"
        "0400010000004600000058000000323031343a30363a30312032333a31393a333000010007"
        "92030001000000ffff000000000000020001020400010000007600000002020400010000"
        "000000000000000000")
    assert m._common._exif_block_edited(blk, orientation=8) == blk
    one = m._common._exif_block_edited(blk, orientation=1)
    assert one[18:22] == bytes.fromhex("01001500")
    assert one[:18] == blk[:18] and one[22:] == blk[22:]

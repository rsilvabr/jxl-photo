"""Round 123 (v2.31.1-dev23): the toolkit's tag box (U-17, the owner's
decision D-9 b of 2026-12-09).

A TIFF page's private tags larger than PRIVATE_TAG_MAX_BYTES (4 KB) and its
Photoshop image resources (34377) larger than that ride in ONE `uuid` box of
the master (TAGBOX_UUID), byte for byte, up to PRIVATE_TAG_BOX_MAX_BYTES
each. The decoder writes them back (same tag, type, count and bytes); the
encoder's delete gate compares the box with the TIFF page and keeps the TIFF
when the box is missing, cannot be read or differs; the decoder's gate keeps
a JXL whose box its TIFF does not hold. A recompression carries the box, a
derivative does not. Layers (37724) stay out. Before: such a TIFF was held
by every delete gate (round 116) and the tags never reached the JXL.

REAL cjxl, djxl and exiftool, in hostile folders (one past 260 characters).
"""
import importlib.util
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import tifffile

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("JXLPHOTO_SCRIPTS_UNDER_TEST") or REPO)
HOSTILE = "写真 [r123 tags] 100%off %d (2)"
_TOOLS = ("cjxl", "djxl", "exiftool")
needs_tools = pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                                 reason=f"needs {', '.join(_TOOLS)} on PATH")
_MODS = {}


def _mod(name):
    if name not in _MODS:
        sys.path.insert(0, str(SCRIPTS))
        try:
            spec = importlib.util.spec_from_file_location(
                f"r123box_{name}", str(SCRIPTS / f"{name}.py"))
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
        finally:
            sys.path.remove(str(SCRIPTS))
        _MODS[name] = m
    return _MODS[name]


def _common():
    return _mod("jxl_photo_common")


def _run(tmp, script, *args, timeout=900):
    env = {**os.environ, "JXLPHOTO_LOG_DIR": str(tmp / "logs"), "JXLPHOTO_SETTINGS": "",
           "JXLPHOTO_JXL_THUMB": "0", "JXLPHOTO_NO_UPDATE_CHECK": "1",
           "APPDATA": str(tmp / "appdata")}
    (tmp / "appdata").mkdir(exist_ok=True)
    r = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout, env=env, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def _folder(tmp_path, long_path=False):
    d = tmp_path / HOSTILE
    if long_path:
        # Past 260 characters with the file names below.
        d = d / ("深い フォルダ [長い] " * 6).strip() / ("another level (x) " * 5).strip()
    d.mkdir(parents=True)
    return d


def _irb(*resources):
    out = b""
    for rid, data in resources:
        out += b"8BIM" + struct.pack(">H", rid) + b"\x00\x00" + struct.pack(">I", len(data))
        out += data + (b"\x00" if len(data) % 2 else b"")
    return out


# An IIM caption inside the Photoshop block (resource 0x0404), the way Sony's
# Edit and Lightroom store it, beside a 6 KB "preview".
_CAPTION = "菜の花 [r123]".encode("utf-8")
_IIM = (b"\x1c\x01\x5a\x00\x03\x1b%G"                    # 1:90 CodedCharacterSet UTF-8
        + b"\x1c\x02\x78" + struct.pack(">H", len(_CAPTION)) + _CAPTION)
PS_BLOCK = _irb((0x0404, _IIM), (0x0409, bytes(range(256)) * 24))
BIG_BYTES = bytes((i * 7) & 0xFF for i in range(5000))        # 51169, BYTE
BIG_SHORTS = tuple(range(3000))                               # 51170, SHORT: 6000 bytes
SMALL = b"scanner id\x00"                                     # 51168, a token


def _tiff(path):
    px = (np.arange(40 * 30 * 3, dtype=np.uint32).reshape(30, 40, 3) * 37 % 65535
          ).astype(np.uint16)
    tifffile.imwrite(str(path), px, photometric="rgb", metadata=None,
                     extratags=[(34377, 1, len(PS_BLOCK), PS_BLOCK, True),
                                (51168, 1, len(SMALL), SMALL, True),
                                (51169, 1, len(BIG_BYTES), BIG_BYTES, True),
                                (51170, 3, len(BIG_SHORTS), BIG_SHORTS, True)])
    return path


def _raw_tag(path, code, page=0):
    with tifffile.TiffFile(str(path)) as t:
        tag = t.pages[page].tags.get(code)
        if tag is None:
            return None
        t.filehandle.seek(tag.valueoffset)
        return int(tag.dtype), int(tag.count), t.filehandle.read(int(tag.valuebytecount))


def _relation(tmp, jxl):
    r = subprocess.run(["exiftool", "-@", "-"], capture_output=True,
                       input=("\n".join(["-charset", "filename=utf8", "-j", "-XMP-dc:Relation",
                                         str(jxl)]) + "\n").encode("utf-8"))
    import json
    rel = json.loads(r.stdout.decode("utf-8"))[0].get("Relation", [])
    return [str(v) for v in (rel if isinstance(rel, list) else [rel])]


_BOX_GROUPS = {"tifftag", "Photoshop", "IPTC", "tag box"}


def _verify(src, dst, route):
    enc = _mod("jxl_tiff_encoder")
    return enc._common._metadata_diff(enc._G, str(src), str(dst), route, 0, 0)


def _encode(tmp, src, out, *extra):
    return _run(tmp, "jxl_tiff_encoder.py", src, out, "--distance", "0", "--effort", "3",
                "--no-preflight", *extra)


# ================================================================= the format
def test_the_box_reads_back_what_it_was_given_and_refuses_a_damaged_one(tmp_path):
    c = _common()
    recs = [(34377, 1, PS_BLOCK, "II"), (51170, 3, struct.pack(">3000H", *BIG_SHORTS), "MM")]
    d = tmp_path / HOSTILE
    d.mkdir()
    # A minimal container: a JXL signature box, the tag box, a codestream box.
    sig = bytes.fromhex("0000000c4a584c200d0a870a")
    cs = struct.pack(">I4s", 8 + 4, b"jxlc") + b"\xff\x0a\x00\x00"
    box = c._tagbox_bytes(recs)
    f = d / "a.jxl"
    f.write_bytes(sig + box + cs)
    assert c._tagbox_records(f) == recs
    # No box, a bare codestream: None.
    (d / "none.jxl").write_bytes(sig + cs)
    assert c._tagbox_records(d / "none.jxl") is None
    (d / "bare.jxl").write_bytes(b"\xff\x0a\x00\x00")
    assert c._tagbox_records(d / "bare.jxl") is None
    # One byte changed: the digest does not match.
    bad = bytearray(sig + box + cs)
    bad[len(sig) + 200] ^= 1
    (d / "bad.jxl").write_bytes(bytes(bad))
    with pytest.raises(c._TagBoxError, match="digest"):
        c._tagbox_records(d / "bad.jxl")
    # Two boxes: cannot tell which.
    (d / "two.jxl").write_bytes(sig + box + box + cs)
    with pytest.raises(c._TagBoxError, match="two"):
        c._tagbox_records(d / "two.jxl")
    # _add_box_before_codestream puts it right before the codestream.
    (d / "add.jxl").write_bytes(sig + cs)
    c._add_box_before_codestream(d / "add.jxl", box)
    assert (d / "add.jxl").read_bytes() == sig + box + cs


# ================================================================= the round trip
@needs_tools
@pytest.mark.parametrize("long_path", [False, True], ids=["hostile", "past260"])
def test_large_tags_ride_in_the_box_come_back_byte_for_byte_and_the_tiff_goes(
        tmp_path, long_path):
    c = _common()
    d = _folder(tmp_path, long_path)
    src = d / "TIFF16"
    src.mkdir()
    tif = _tiff(src / "DSC_0001 (2) [ps].tif")
    if long_path:
        assert len(str(tif)) > 260
    want = {code: _raw_tag(tif, code) for code in (34377, 51168, 51169, 51170)}
    jxl_dir = d / "JXL"
    rc, log = _encode(tmp_path, src, jxl_dir)
    assert rc == 0, log[-3000:]
    master = jxl_dir / (tif.stem + ".jxl")
    recs = c._tagbox_records(master)
    assert [(code, typ, len(raw)) for code, typ, raw, _o in recs] == [
        (34377, 1, len(PS_BLOCK)), (51169, 1, 5000), (51170, 3, 6000)]
    assert c._tagbox_problem(tif, 0, master, want={34377, 51169, 51170}) is None
    rel = _relation(tmp_path, master)
    tifftags = [t.split(":")[1] for t in rel if t.startswith("jxlphoto-tifftag:")]
    # The small tag as its token; no 33723 taken out of a block the box carries.
    assert tifftags == ["51168"], rel
    flat = " ".join(log.split())
    assert "Not carried" not in flat and "private TIFF tags are not kept" not in flat, log
    # The verifier: nothing of the tags, the blocks or the box differs (the
    # IPTC fill of a caption held only inside the Photoshop block reads as an
    # XMP "added" -- the verifier's own pairing, not this round's).
    assert not [x for x in _verify(tif, master, "tiff->jxl") if x[0] in _BOX_GROUPS]
    # Back to a TIFF: every tag with its type, count and bytes.
    back = d / "BACK"
    rc, log = _run(tmp_path, "jxl_tiff_decoder.py", jxl_dir, back)
    assert rc == 0, log[-3000:]
    out = back / tif.name
    for code, value in want.items():
        assert _raw_tag(out, code) == value, code
    assert "metadata check: 0 difference(s) (jxl->tiff)" in " ".join(log.split()), log[-3000:]
    assert not [x for x in _verify(master, out, "jxl->tiff") if x[0] in _BOX_GROUPS]
    # A deleting run fed its own output: the box proves the tags archived.
    rc, log = _encode(tmp_path, src, jxl_dir, "--delete-source", "--delete-skipped",
                      "--delete-confirm-off")
    assert rc == 0, log[-3000:]
    assert not tif.exists(), log[-3000:]


@needs_tools
@pytest.mark.parametrize("damage", ["damaged", "removed"])
def test_the_gate_keeps_the_tiff_when_the_box_is_damaged_or_missing(tmp_path, damage):
    c = _common()
    d = _folder(tmp_path)
    src = d / "TIFF16"
    src.mkdir()
    tif = _tiff(src / "DSC_0002 (2).tif")
    jxl_dir = d / "JXL"
    rc, log = _encode(tmp_path, src, jxl_dir)
    assert rc == 0, log[-3000:]
    master = jxl_dir / (tif.stem + ".jxl")
    data = master.read_bytes()
    if damage == "damaged":
        at = data.find(c.TAGBOX_MARKER) + 400
        data = data[:at] + bytes([data[at] ^ 0xFF]) + data[at + 1:]
        master.write_bytes(data)
    else:
        boxes = [b for b in c._box_list(data)
                 if not (b[0] == b"uuid" and bytes(b[2][:16]) == c.TAGBOX_UUID)]
        c._write_box_parts(master, boxes)
        assert c._tagbox_records(master) is None
    rc, log = _encode(tmp_path, src, jxl_dir, "--delete-source", "--delete-skipped",
                      "--delete-confirm-off")
    assert tif.exists(), log[-3000:]
    flat = " ".join(log.split())
    assert "KEEP source (the JXL of page 0 does not hold its large private tags" in flat, \
        log[-3000:]
    assert ("cannot be read" if damage == "damaged" else "no tag box") in flat, log[-3000:]


@needs_tools
def test_a_damaged_box_is_the_decoders_error_and_the_jxl_stays(tmp_path):
    c = _common()
    d = _folder(tmp_path)
    src = d / "TIFF16"
    src.mkdir()
    tif = _tiff(src / "DSC_0003 (2).tif")
    jxl_dir = d / "JXL"
    rc, log = _encode(tmp_path, src, jxl_dir)
    assert rc == 0, log[-3000:]
    master = jxl_dir / (tif.stem + ".jxl")
    data = bytearray(master.read_bytes())
    data[data.find(c.TAGBOX_MARKER) + 400] ^= 0xFF
    master.write_bytes(bytes(data))
    rc, log = _run(tmp_path, "jxl_tiff_decoder.py", jxl_dir, d / "BACK", "--delete-source",
                   "--delete-confirm-off")
    assert rc != 0, log[-3000:]
    assert any(l.startswith(tuple("0123456789")) and "ERROR" in l and "tag box" in l
               for l in log.splitlines()), log[-3000:]
    assert master.exists()
    assert not (d / "BACK" / tif.name).exists()


@needs_tools
def test_the_decoder_keeps_a_jxl_whose_tiff_lacks_the_box_tags(tmp_path):
    """The decoder's gate: a TIFF that does not hold the box's tags as they
    are (decoded before the box, or edited since) does not vouch for the
    JXL."""
    c = _common()
    dec = _mod("jxl_tiff_decoder")
    d = _folder(tmp_path)
    src = d / "TIFF16"
    src.mkdir()
    tif = _tiff(src / "DSC_0004 (2).tif")
    rc, log = _encode(tmp_path, src, d / "JXL")
    assert rc == 0, log[-3000:]
    master = d / "JXL" / (tif.stem + ".jxl")
    assert dec._tag_box_not_in_tiff(master, tif) is None
    plain = d / "plain.tif"
    tifffile.imwrite(str(plain), np.zeros((30, 40, 3), np.uint16), photometric="rgb",
                     extratags=[(34377, 1, len(PS_BLOCK), PS_BLOCK, True)])
    why = dec._tag_box_not_in_tiff(master, plain)
    assert why and "its page of the TIFF does not hold" in why, why
    assert c._tagbox_problem(plain, 0, master) is not None
    # The checker's N-5: the tags on ANOTHER page of the TIFF do not vouch
    # for this JXL's page; on its own page they do.
    boxed = {code for code, *_ in c._tagbox_records(master)}
    with tifffile.TiffFile(str(tif)) as t:
        page0 = t.pages[0].asarray()
        tags0 = [(tg.code, tg.dtype, tg.count, tg.value, True)
                 for tg in t.pages[0].tags.values() if tg.code in boxed]
    assert {code for code, *_ in tags0} == boxed
    other = d / "other page.tif"
    with tifffile.TiffWriter(str(other)) as w:
        w.write(np.zeros((30, 40, 3), np.uint16), photometric="rgb")
        w.write(page0, photometric="rgb", extratags=tags0)
    why = dec._tag_box_not_in_tiff(master, other, pages=[0])
    assert why and "its page of the TIFF does not hold" in why, why
    assert dec._tag_box_not_in_tiff(master, other, pages=[1]) is None


# ================================================================= the limits
def test_a_tag_over_the_box_limit_keeps_the_old_rule(tmp_path, monkeypatch):
    enc = _mod("jxl_tiff_encoder")
    d = _folder(tmp_path)
    tif = d / "big.tif"
    doc = bytes(range(256)) * 32                        # 8192 bytes: a "document"
    tifffile.imwrite(str(tif), np.zeros((8, 8, 3), np.uint16), photometric="rgb",
                     extratags=[(34377, 1, len(PS_BLOCK), PS_BLOCK, True),
                                (51168, 1, len(SMALL), SMALL, True),
                                (51169, 1, len(BIG_BYTES), BIG_BYTES, True),
                                (51171, 7, len(doc), doc, True)])
    monkeypatch.setattr(enc, "PRIVATE_TAG_BOX_MAX_BYTES", len(PS_BLOCK))
    with tifffile.TiffFile(str(tif)) as t:
        page = t.pages[0]
        boxed = enc._boxed_tiff_tags(t, page)
        tokens, why = enc._private_tiff_tags(t, page)
        note = enc._photoshop_left_out_note(t, page)
    # 51171 is over the box's limit: none of the program's own tags rides
    # (all or nothing: 51168 and 51169 neither), the Photoshop block still does.
    assert [c for c, _t, _r, _o in boxed] == [34377]
    assert tokens == [] and why == f"tag 51171 is 8,192 bytes (limit {len(PS_BLOCK):,})"
    assert note == (None, False)
    monkeypatch.setattr(enc, "PRIVATE_TAG_BOX_MAX_BYTES", len(PS_BLOCK) - 1)
    with tifffile.TiffFile(str(tif)) as t:
        assert enc._boxed_tiff_tags(t, t.pages[0]) == []
        assert enc._photoshop_left_out_note(t, t.pages[0])[0].startswith(
            f"Photoshop resource block is {len(PS_BLOCK):,} bytes")


def test_layers_and_pointers_never_go_in_the_box(tmp_path):
    enc = _mod("jxl_tiff_encoder")
    d = _folder(tmp_path)
    tif = d / "layers.tif"
    layers = bytes(range(256)) * 40
    tifffile.imwrite(str(tif), np.zeros((8, 8, 3), np.uint16), photometric="rgb",
                     extratags=[(37724, 7, len(layers), layers, True),
                                (50740, 1, len(layers), layers, True),
                                (59932, 7, len(layers), layers, True)])
    with tifffile.TiffFile(str(tif)) as t:
        assert enc._boxed_tiff_tags(t, t.pages[0]) == []


# ================================================================= recompression
@needs_tools
def test_a_recompression_carries_the_box_and_a_derivative_does_not(tmp_path):
    c = _common()
    d = _folder(tmp_path)
    src = d / "TIFF16"
    src.mkdir()
    tif = _tiff(src / "DSC_0005 (2).tif")
    rc, log = _encode(tmp_path, src, d / "JXL")
    assert rc == 0, log[-3000:]
    master = d / "JXL" / (tif.stem + ".jxl")
    want = c._tagbox_records(master)
    rc, log = _run(tmp_path, "jxl_recompressor.py", d / "JXL", d / "REC", "--mode", "0",
                   "--distance", "0.05", "--effort", "3", "--no-keep-smaller",
                   "--on-downgrade", "convert", "--on-unknown", "convert", "--no-preflight")
    assert rc == 0, log[-3000:]
    rec = next((d / "REC").rglob(master.name))
    assert c._tagbox_records(rec) == want
    assert "metadata check: 0 difference(s) (jxl->jxl)" in " ".join(log.split()), log[-3000:]
    rc, log = _run(tmp_path, "jxl_recompressor.py", d / "JXL", d / "DER", "--mode", "0",
                   "--distance", "1", "--effort", "3", "--resize-long", "20",
                   "--no-preflight")
    assert rc == 0, log[-3000:]
    der = next((d / "DER").rglob(master.name))
    assert c._tagbox_records(der) is None
    flat = " ".join(log.split())
    assert "box 'uuid'" not in flat, log[-3000:]           # no WARNING for it
    assert "metadata check: 0 difference(s) (jxl->jxl:derived)" in flat, log[-3000:]


@needs_tools
def test_a_derivative_may_lose_only_the_box_tags_a_lost_token_still_shows(tmp_path):
    """The verifier's allowance of jxl->jxl:derived is the tags of the
    source's tag box only: the same group ("tifftag") still shows a token
    the derivative lost."""
    c = _common()
    d = tmp_path / HOSTILE
    d.mkdir()
    sys.path.insert(0, str(Path(__file__).parent))
    try:
        spec = importlib.util.spec_from_file_location(
            "r117_for_r123box", str(Path(__file__).with_name(
                "test_crossfix_r117_metadata_verifier.py")))
        t = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(t)
    finally:
        sys.path.remove(str(Path(__file__).parent))
    tok = "jxlphoto-tifftag:51168:1:" + SMALL.hex()
    src = t._jxl_with_tokens(d / "a", "src", [tok])
    c._add_box_before_codestream(src, c._tagbox_bytes([(34377, 1, PS_BLOCK, "II")]))
    with_token = t._jxl_with_tokens(d / "b", "dst", [tok])
    without = t._jxl_with_tokens(d / "c", "dst", [])
    keys = lambda diffs: {(g, k, kind) for g, k, kind, _d in diffs}
    route = "jxl->jxl:derived"
    assert not keys(t._diff(src, with_token, route)) & {("tifftag", "34377", "lost")}
    assert ("tifftag", "51168", "lost") in keys(t._diff(src, without, route))
    # The plain recompression's route allows neither.
    assert ("tifftag", "34377", "lost") in keys(t._diff(src, with_token, "jxl->jxl"))

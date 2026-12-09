"""Round 124: N-10 of round 120's second re-check.

`_exif_block_free_tail` (common) gives the place from which the EXIF block's
editor may write over the block's unreferenced tail. Before round 124 it
took a maker note's end as its declared size, while a note that counts from
its own TIFF header (Nikon's) may point PAST that size: a preview, or four
SHORTs "14 0 0 0" whose last bytes are zeros. Those bytes were taken as free
and written over (cases 3b, 5, 5b and 5c of the checker's `plant3.py`, both
byte orders, the IFD1 dropped or kept).

Here the checker's builder and judge, as they were, on the common module of
this tree: every place a block's own structure points at must come back as
it was (or the editor refuses: the fallback, ExifTool's edits), the edits
must be made. Case 6 with the IFD1 dropped (an IFD2 chained to it: the
editor drops IFD1 and what follows it) is the one known exception, accepted
since round 120 (the dropped IFD1's chain is not EXIF a JPEG or JXL holds).

Fails at 68d8683 (v2.31.1-dev23): cases 3b (IFD1 dropped), 5, 5b and 5c
overwrite the Nikon preview or its "14 0 0 0".
"""
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_crossfix_r117_metadata_verifier import _load  # noqa: E402


def _c():
    return _load("jxl_recompressor")._common


JUNK = bytes((i * 7 + 13) % 251 + 1 for i in range(600))          # no zero byte
THUMB = b"\xff\xd8" + bytes((i % 250) + 1 for i in range(900)) + b"\xff\xd9"
SIZES = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8, 13: 4}
POINTERS = {34665: "ExifIFD", 34853: "GPS", 40965: "Interop"}


def raw_tags(blob):
    """The checker's independent reader (chk.py): IFD0, its sub-IFDs, IFD1."""
    bo = "<" if blob[:2] == b"II" else ">"
    out = {"__bo__": blob[:2]}

    def ifd(at, name):
        n = struct.unpack_from(bo + "H", blob, at)[0]
        for i in range(n):
            e = at + 2 + 12 * i
            tag, typ, cnt = struct.unpack_from(bo + "HHI", blob, e)
            size = SIZES.get(typ, 1) * cnt
            if size <= 4:
                val, voff = blob[e + 8:e + 8 + size], None
            else:
                voff = struct.unpack_from(bo + "I", blob, e + 8)[0]
                val = blob[voff:voff + size]
            if tag in POINTERS and name in ("IFD0", "ExifIFD"):
                ifd(struct.unpack_from(bo + "I", blob, e + 8)[0], POINTERS[tag])
                continue
            out[(name, tag)] = (typ, cnt, val, voff)
        return struct.unpack_from(bo + "I", blob, at + 2 + 12 * n)[0]

    nxt = ifd(struct.unpack_from(bo + "I", blob, 4)[0], "IFD0")
    if nxt:
        ifd(nxt, "IFD1")
    return out


def build(c, bo, items, mn="nikon", pad_to=None, thumb_at=None, thumb_len=None,
          ifd1_extra=None):
    """plant3.py's builder: a block with a maker note and, after it, the
    `items` in order. Returns (blob, protected {name: (start, end)})."""
    MAX = c._EXIF_BLOCK_JPEG_MAX
    if pad_to is None:
        pad_to = MAX - 1
    P = lambda f, *v: struct.pack(bo + f, *v)                    # noqa: E731
    b = bytearray((b"II*\0" if bo == "<" else b"MM\0*") + P("I", 8))
    n0 = 4
    ifd0_at = 8
    vals = ifd0_at + 2 + 12 * n0 + 4
    make = b"Cam\0"
    sw = b"FW 1.0\0\0"
    sw_at = vals
    exif_at = sw_at + len(sw)
    ne = 3 if mn else 2
    mn_at = exif_at + 2 + 12 * ne + 4
    if mn == "nikon":
        note = bytearray(b"Nikon\0\x02\x10\0\0" + (b"II*\0" if bo == "<" else b"MM\0*")
                         + P("I", 8))
        note += (P("H", 2) + P("HHI", 0x0011, 4, 1) + b"PPPP" + P("HHI", 0x0e22, 3, 4)
                 + b"BBBB" + P("I", 0))
        note += b"N" * 40
    elif mn == "unknown":
        note = bytearray(b"\x01\x02\x03weird" * 20)
    else:
        note = bytearray()
    b += P("H", n0) + P("HHI", 271, 2, 4) + make + P("HHI", 274, 3, 1) + P("H", 6) + b"\0\0"
    b += P("HHII", 305, 2, len(sw), sw_at) + P("HHII", 34665, 4, 1, exif_at)
    nxt_at = len(b)
    b += P("I", 0)
    assert len(b) == vals
    b += sw
    assert len(b) == exif_at
    b += (P("H", ne) + P("HHI", 40962, 4, 1) + P("I", 4000) + P("HHI", 40963, 3, 1)
          + P("H", 3000) + b"\0\0")
    if mn:
        b += P("HHII", 37500, 7, len(note), mn_at)
    b += P("I", 0)
    prot = {}
    if mn:
        assert len(b) == mn_at
        b += note
        prot["maker note"] = (mn_at, mn_at + len(note))
    ifd1_at = 0
    thumb_pos = None
    for it in items:
        if len(b) % 2:
            b.append(0)
        if it == "junk":
            prot["junk"] = (len(b), len(b) + len(JUNK))
            b += JUNK
        elif it == "junk2":
            prot["junk2"] = (len(b), len(b) + 77)
            b += JUNK[:77]
        elif it == "preview":                # data the Nikon note points at, past its count
            at = len(b)
            data = b"\xff\xd8" + JUNK[:300] + b"\xff\xd9"
            b[mn_at + 10 + 8 + 2 + 8: mn_at + 10 + 8 + 2 + 12] = P("I", at - (mn_at + 10))
            b += data
            prot["nikon preview"] = (at, at + len(data))
        elif it == "bitdepth":               # 4 SHORTs "14 0 0 0": ends in zeros that are data
            at = len(b)
            b[mn_at + 10 + 8 + 2 + 12 + 8: mn_at + 10 + 8 + 2 + 24] = P("I", at - (mn_at + 10))
            b += P("4H", 14, 0, 0, 0)
            prot["nikon bitdepth (14 0 0 0)"] = (at, at + 8)
        elif it == "thumb":
            thumb_pos = len(b)
            b += THUMB
        elif it == "ifd1":
            ifd1_at = len(b)
            ents = [(259, 3, 1, P("H", 6) + b"\0\0"), (513, 4, 1, b"TTTT"), (514, 4, 1, b"LLLL")]
            if ifd1_extra:
                ents.insert(1, (270, 2, 50, b"XXXX"))
            b += P("H", len(ents))
            for t, ty, cn, v in ents:
                b += P("HHI", t, ty, cn) + v
            b += P("I", 0)
        elif it == "ifd2":
            at = len(b)
            b += P("H", 1) + P("HHI", 256, 3, 1) + P("H", 5) + b"\0\0" + P("I", 0)
            prot["ifd2"] = (at, len(b))
            b[ifd1_at + 2 + 36: ifd1_at + 2 + 40] = P("I", at)
    if ifd1_at:
        b[nxt_at:nxt_at + 4] = P("I", ifd1_at)
        tp = thumb_pos if thumb_at is None else thumb_at(prot, mn_at, len(note))
        tl = len(THUMB) if thumb_len is None else thumb_len
        i = bytes(b).find(b"TTTT", ifd1_at)
        b[i:i + 4] = P("I", tp or 0)
        i = bytes(b).find(b"LLLL", ifd1_at)
        b[i:i + 4] = P("I", tl)
        if ifd1_extra:
            i = bytes(b).find(b"XXXX", ifd1_at)
            b[i:i + 4] = P("I", ifd1_extra(prot))
        prot["_ifd1"] = (ifd1_at, ifd1_at + 2 + 36 + 4 + (12 if ifd1_extra else 0))
    if pad_to and len(b) < pad_to:
        b += bytes(pad_to - len(b))
    return bytes(b), prot


def judge(c, bo, drop, **kw):
    """plant3.py's judge: "refused" (the fallback), or the list of what the
    editor broke (empty = every protected place as it was, the edits made)."""
    blob, prot = build(c, bo, **kw)
    sw = b"FW 1.0 | " + b"r" * 150
    try:
        c._exif_block_free_tail(blob, bo, drop)
        out = c._exif_block_edited(blob, orientation_one=True, drop_ifd1=drop,
                                   swap_sizes=True, software=sw)
    except c._RawTiffError:
        return "refused"
    bad = []
    for k, (a, z) in prot.items():
        if k == "_ifd1" and drop:
            continue
        if out[a:z] != blob[a:z]:
            bad.append(k + " overwritten or cut")
    t = raw_tags(out)
    if t.get(("IFD0", 274), (0, 0, b""))[2][:2] != struct.pack(bo + "H", 1):
        bad.append("orientation not 1")
    if not t.get(("IFD0", 305), (0, 0, b""))[2].startswith(sw):
        bad.append("software wrong")
    if drop and any(k[0] == "IFD1" for k in t if k != "__bo__"):
        bad.append("IFD1 still there")
    if not drop and "_ifd1" in prot:
        if not any(k[0] == "IFD1" for k in t if k != "__bo__"):
            bad.append("IFD1 lost")
        tb = raw_tags(blob)
        a = struct.unpack(bo + "I", tb[("IFD1", 513)][2][:4])[0]
        n = struct.unpack(bo + "I", tb[("IFD1", 514)][2][:4])[0]
        if out[a:a + n] != blob[a:a + n]:
            bad.append("thumbnail changed with IFD1 kept")
    if len(out) > c._EXIF_BLOCK_JPEG_MAX:
        bad.append("over the JPEG segment's size")
    return bad


CASES = {
    "1 ifd1+thumb, zeros": dict(items=["ifd1", "thumb"]),
    "2 ifd1, junk, thumb": dict(items=["ifd1", "junk", "thumb"]),
    "2b thumb, junk, ifd1, junk2": dict(items=["thumb", "junk", "ifd1", "junk2"]),
    "2c no maker note": dict(mn=None, items=["ifd1", "junk", "thumb"]),
    "3 thumbnail starts inside the maker note": dict(
        items=["ifd1", "junk"], thumb_at=lambda p, a, n: a + n - 30, thumb_len=60),
    "3b thumbnail = the Nikon preview's bytes": dict(
        items=["preview", "ifd1"], thumb_at=lambda p, a, n: p["nikon preview"][0],
        thumb_len=304),
    "3c thumbnail over junk": dict(
        items=["junk", "ifd1"], thumb_at=lambda p, a, n: p["junk"][0] + 100, thumb_len=200),
    "4 preview then ifd1+thumb": dict(items=["preview", "ifd1", "thumb"]),
    "4b ifd1+thumb then preview": dict(items=["ifd1", "thumb", "preview"]),
    "5 data ending in zeros is last (14 0 0 0)": dict(items=["ifd1", "thumb", "bitdepth"]),
    "5b same, no IFD1": dict(items=["bitdepth"]),
    "5c preview, bitdepth last": dict(items=["preview", "bitdepth"]),
    "6 IFD1 followed by IFD2": dict(items=["ifd1", "thumb", "ifd2"]),
    "7 an IFD1 value points into junk": dict(
        items=["junk", "ifd1", "thumb"], ifd1_extra=lambda p: p["junk"][0] + 20),
    "8 unknown maker note, zeros": dict(mn="unknown", items=["ifd1", "thumb"]),
    "9 junk up to the end": dict(items=["ifd1", "thumb", "junk"], pad_to=0),
    "10 odd-length junk last": dict(items=["ifd1", "thumb", "junk2"]),
}
# Accepted since round 120: the editor drops IFD1 and the IFD chained after it.
ACCEPTED = {("6 IFD1 followed by IFD2", True): ["ifd2 overwritten or cut"]}


@pytest.mark.parametrize("case", sorted(CASES))
@pytest.mark.parametrize("drop", [True, False])
@pytest.mark.parametrize("bo", ["<", ">"])
def test_n10_the_editor_never_writes_over_what_the_block_points_at(case, drop, bo):
    c = _c()
    got = judge(c, bo, drop, **CASES[case])
    if got == "refused":
        return                                   # the fallback: ExifTool edits it
    assert got == ACCEPTED.get((case, drop), []), (case, bo, drop, got)


@pytest.mark.parametrize("bo", ["<", ">"])
def test_n10_a_nikon_note_s_data_past_its_size_ends_the_free_tail(bo):
    """The free tail starts after the "14 0 0 0" the note points at past its
    declared size, never inside it (the plain cause of cases 5/5b/5c)."""
    c = _c()
    blob, prot = build(c, bo, items=["bitdepth"])
    free = c._exif_block_free_tail(blob, bo, False)
    assert free is None or free >= prot["nikon bitdepth (14 0 0 0)"][1]
    blob, prot = build(c, bo, items=["preview"])
    free = c._exif_block_free_tail(blob, bo, False)
    assert free is None or free >= prot["nikon preview"][1]


def test_n10_the_layout_of_a_note_reads_its_values_past_its_size():
    """_maker_note_layout: the note's own directory and each value it points
    at, in the block's coordinates (a Nikon note counts from its own
    header)."""
    c = _c()
    blob, prot = build(c, "<", items=["preview", "bitdepth"])
    bo, dirs = "<", None
    mn_at = prot["maker note"][0]
    size = prot["maker note"][1] - mn_at
    layout = c._maker_note_layout(blob[mn_at:mn_at + size], bo, mn_at)
    assert layout is not None
    extents, _targets = layout
    ends = {b for _a, b in extents}
    assert prot["nikon bitdepth (14 0 0 0)"][1] in ends


# ------------------------------------------------- the veto: the verifier sees it
from test_crossfix_r117_metadata_verifier import HOSTILE, _diff, needs_tools  # noqa: E402


def _jpeg_with_exif(path, blob):
    app1 = b"Exif\0\0" + blob
    path.write_bytes(b"\xff\xd8" + b"\xff\xe1" + struct.pack(">H", len(app1) + 2) + app1
                     + b"\xff\xd9")


@needs_tools
@pytest.mark.parametrize("unknown_tag", [False, True])
@pytest.mark.parametrize("bo", ["<", ">"])
def test_n10_a_writer_that_writes_over_the_note_s_data_is_caught(tmp_path, bo, unknown_tag):
    """The veto (the checker: "the veto must catch"): an output whose
    maker note has the same bytes but whose data past the note's declared
    end (Nikon's "14 0 0 0", counted from the note's own header) differs is
    a "changed" maker note, never the same note."""
    c = _c()
    blob, prot = build(c, bo, items=["bitdepth"], pad_to=0)
    a, z = prot["nikon bitdepth (14 0 0 0)"]
    if unknown_tag:
        # A tag ExifTool does not know: only the raw comparison can see it
        # (dev23 saw NEFBitDepth through ExifTool's reading alone).
        blob = bytearray(blob)
        e = prot["maker note"][0] + 10 + 8 + 2 + 12
        blob[e:e + 2] = struct.pack(bo + "H", 0x7777)
        blob = bytes(blob)
    broken = bytearray(blob)
    broken[a + 2:z] = b"\xaa" * (z - a - 2)          # what a careless writer puts there
    d = tmp_path / HOSTILE
    d.mkdir()
    src, good, bad = d / "src [a].jpg", d / "good [b].jpg", d / "bad [c].jpg"
    _jpeg_with_exif(src, blob)
    _jpeg_with_exif(good, blob)
    _jpeg_with_exif(bad, bytes(broken))
    assert not [x for x in _diff(src, good, "jpeg->jpeg") if x[0] == "MakerNotes"]
    got = [x for x in _diff(src, bad, "jpeg->jpeg") if x[0] == "MakerNotes"]
    assert any(x[2] == "changed" and "past its end" in x[3] for x in got), got

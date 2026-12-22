"""Shared by the test files of round 129 (v2.31.3-dev3): small TIFFs with any
maker note at any place, made by a writer of their own, and a reader of their
own to compare them tag by tag -- neither is the toolkit's. The scripts run as
the user runs them (_r128_helpers), in a hostile folder."""
import importlib.util
import random
import struct
import sys
import uuid

import numpy as np
import tifffile

from _r128_helpers import (FIXTURES, HOSTILE, REPO, SCRIPTS, dated, env, load, needs_tools,  # noqa: F401
                           relation, run, tag)


def own(name):
    """The script `name` as a module nobody else has: load()'s is shared, and
    a run another test made in it leaves its options there (--none)."""
    spec = importlib.util.spec_from_file_location(f"r129_{name}_{uuid.uuid4().hex}",
                                                  str(SCRIPTS / f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(SCRIPTS))
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(str(SCRIPTS))
    return mod


_SZ = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 9: 4, 10: 8, 13: 4, 16: 8}


def _lsi1():
    """A SilverFast note as its files hold them: the signature, 15 entries of
    8 bytes (code, kind, value: 2400 dpi x 10000, gamma x 10000...), KIEL."""
    values = (2, 8, 2, 7, 0x16E36, 1, 0, 1, 24_000_000, 22_000, 0x3D1E, 0x1033E, 0xE678,
              0x17AE8, 0x155F0)
    out = b"LSI1\0" + bytes([len(values)])
    for i, v in enumerate(values):
        out += struct.pack(">HHI", 0xC000 + i, 1, v)
    return out + b"KIEL"


LSI1 = _lsi1()
assert len(LSI1) == 130
TEXT = b"scanner settings: gamma=2.2 curve=film"
BLOB = b"ACME SCAN 3.1\0" + bytes((i * 37 + 11) % 251 for i in range(90))


def camera_note(at, bo, tags=None):
    """A note of Canon's kind: a bare directory whose values sit after it,
    their offsets counted from the file's start (the note sits at `at`)."""
    vals = tags or [(6, 2, b"Canon EOS TEST".ljust(32, b"\0")),
                    (7, 2, b"Firmware 1.0".ljust(24, b"\0")),
                    (9, 2, b"The Owner Name".ljust(32, b"\0")),
                    (0x10, 4, struct.pack(bo + "I", 0x80000001))]
    data_at = at + 2 + 12 * len(vals) + 4
    ents = data = b""
    for code, typ, v in vals:
        if len(v) > 4:
            field = struct.pack(bo + "I", data_at + len(data))
            data += v
        else:
            field = v.ljust(4, b"\0")
        ents += struct.pack(bo + "HHI", code, typ, len(v) // _SZ[typ]) + field
    return struct.pack(bo + "H", len(vals)) + ents + b"\0" * 4 + data


def note_bytes(kind, at, bo):
    """The bytes of the note `kind` when it starts at byte `at` of the file."""
    if isinstance(kind, bytes):
        return kind
    if kind == "lsi1":
        return LSI1
    if kind == "lsi1_cut":
        return LSI1[:61]
    if kind == "lsi1_long":
        return LSI1 + bytes(range(256)) * 280              # past 60 KiB
    if kind == "text":
        return TEXT
    if kind == "blob":
        return BLOB                                        # another scanner's binary note
    if kind == "canon":
        return camera_note(at, bo)
    if kind == "damaged":                                  # an entry of an impossible type
        v = bytearray(camera_note(at, bo))
        v[2 + 12 + 2:2 + 12 + 4] = b"\x7f\x7f"
        return bytes(v)
    if kind == "cut":                                      # its last value ends outside it
        return camera_note(at, bo)[:-40]
    if kind == "nikon":                                    # its own TIFF header
        return (b"Nikon\0\x02\x10\0\0" + b"MM\0*" + struct.pack(">I", 8)
                + camera_note(8, ">", [(1, 7, b"0210"), (2, 3, struct.pack(">2H", 0, 200)),
                                       (4, 2, b"FINE   \0"), (5, 2, b"AUTO        \0\0")]))
    raise KeyError(kind)


def page(make=None, note=None, **more):
    """One page for tiff(): `make`, `note` (a kind or its bytes), `exif` True =
    an EXIF directory without a note, `dup` a second note, `full` GPS, Interop
    and an Orientation too, `thumb` a reduced page."""
    return dict(make=make, note=note, **more)


def tiff(pages, bo=">", big=False, bits=16, high=False, w=96, h=64, seed=5):
    """The bytes of a TIFF. `high`: 80 KiB of nothing and the image come
    first, so that a note sits past the 60 KiB its own offset may have in a
    JXL's EXIF block; else the EXIF comes right after the header."""
    ptr, inline = ("Q", 8) if big else ("I", 4)
    out = bytearray((b"MM" if bo == ">" else b"II")
                    + (struct.pack(bo + "HHHQ", 43, 8, 0, 0) if big
                       else struct.pack(bo + "HI", 42, 0)))
    link = 8 if big else 4
    rnd = random.Random(seed)

    def even():
        if len(out) % 2:
            out.append(0)

    def put(value):
        even()
        out.extend(value)
        return len(out) - len(value)

    def field(code, typ, value):
        v = (struct.pack(bo + ptr, put(value)) if len(value) > inline
             else value.ljust(inline, b"\0"))
        return struct.pack(bo + "HH" + ptr, code, typ, len(value) // _SZ[typ]) + v

    def at_field(code, typ, count, where):
        return struct.pack(bo + "HH" + ptr, code, typ, count) + struct.pack(
            bo + ptr, where)

    def directory(fields):
        even()
        where = len(out)
        out.extend(struct.pack(bo + ("Q" if big else "H"), len(fields)) + b"".join(fields)
                   + b"\0" * inline)
        return where

    def text(s):
        return 2, s.encode() + b"\0"

    def number(n):
        return struct.pack(bo + "I", n)

    def pointer(n):                      # tifffile wants a BigTIFF's as LONG8
        return (16, struct.pack(bo + "Q", n)) if big else (4, number(n))

    if high:
        out.extend(b"\0" * 80 * 1024)
    for p, d in enumerate(pages):
        pw, ph = (w // 2, h // 2) if d.get("thumb") else (w, h)
        px = np.array([[((x * 600 + p * 999) & 65535, (y * 900) & 65535, rnd.randrange(65536))
                        for x in range(pw)] for y in range(ph)], np.uint16)
        px = ((px >> 8).astype(np.uint8) if bits == 8 else px.astype(bo + "u2")).tobytes()
        image = put(px) if high else None
        tags = {254: (4, number(1 if d.get("thumb") else 0)),
                256: (3, struct.pack(bo + "H", pw)), 257: (3, struct.pack(bo + "H", ph)),
                258: (3, struct.pack(bo + "3H", bits, bits, bits)),
                259: (3, struct.pack(bo + "H", 1)), 262: (3, struct.pack(bo + "H", 2)),
                277: (3, struct.pack(bo + "H", 3)), 278: (3, struct.pack(bo + "H", ph)),
                279: (4, number(len(px))),
                282: (5, struct.pack(bo + "II", 2400, 1)),
                283: (5, struct.pack(bo + "II", 2400, 1)),
                296: (3, struct.pack(bo + "H", 2)),
                305: text("SilverFast 8.8.0 r16 (May  9 2019)  6e6d7cc 09.05. "),
                306: text("2020:01:02 03:04:05")}
        if d.get("make"):
            tags[271], tags[272] = text(d["make"]), text("AE-1")
        if d.get("note") or d.get("exif"):
            ents = [(36864, field(36864, 7, b"0221")),
                    (36867, field(36867, *text("2023:03:01 00:00:00"))),
                    (37386, field(37386, 5, struct.pack(bo + "II", 500, 10))),
                    (37510, field(37510, 7, b"ASCII\0\0\0Film: Kodak Gold 200"))]
            for kind in filter(None, (d.get("note"), d.get("dup"))):
                even()
                nb = note_bytes(kind, len(out), bo)
                ents.append((37500, at_field(37500, 7, len(nb), put(nb))))
            for code, value in (d.get("exif_tags") or {}).items():
                ents.append((code, field(code, *value)))
            if d.get("full"):
                where = directory([field(1, 2, b"R98\0"), field(2, 7, b"0100")])
                ents.append((40965, field(40965, *pointer(where))))
                where = directory([field(0, 1, bytes([2, 3, 0, 0])), field(1, 2, b"N\0"),
                                   field(2, 5, struct.pack(bo + "6I", 35, 1, 40, 1, 123, 10))])
                tags[34853] = pointer(where)
                tags[274] = (3, struct.pack(bo + "H", 6))
            tags[34665] = pointer(directory([f for _c, f in sorted(ents,
                                                                   key=lambda e: e[0])]))
        if image is None:
            image = put(px)
        tags[273] = pointer(image)
        fields = [field(c, *tags[c]) for c in sorted(tags)]
        where = directory(fields)
        out[link:link + inline] = struct.pack(bo + ptr, where)
        link = len(out) - inline
    return bytes(out)


_LAYOUT = {254, 256, 257, 258, 259, 262, 266, 273, 277, 278, 279, 284, 317, 322, 323, 324, 325,
           330, 338, 339, 700, 34665, 34675, 34853}


def tags_of(path):
    """[{directory: {code: (type, count, bytes, multi-byte values big-endian)}}]
    of every page of a TIFF: IFD0 without its layout, ExifIFD, GPS, Interop."""
    b = path.read_bytes()
    bo = "<" if b[:2] == b"II" else ">"
    big = struct.unpack(bo + "H", b[2:4])[0] == 43
    ptr, inline, head = ("Q", 8, "Q") if big else ("I", 4, "H")
    size_of = {**_SZ, 8: 2, 11: 4, 12: 8, 17: 8, 18: 8}
    swap = {3: 2, 8: 2, 4: 4, 5: 4, 9: 4, 10: 4, 11: 4, 13: 4, 12: 8, 16: 8, 17: 8, 18: 8}

    def ifd(at):
        n = struct.unpack_from(bo + head, b, at)[0]
        at += struct.calcsize(head)
        out = {}
        for _i in range(n):
            code, typ, count = struct.unpack_from(bo + "HH" + ptr, b, at)
            vat, size = at + 4 + inline, size_of[typ] * count
            if size > inline:
                vat = struct.unpack_from(bo + ptr, b, vat)[0]
            v = b[vat:vat + size]
            u = swap.get(typ)
            if u and bo == "<":
                v = b"".join(v[i:i + u][::-1] for i in range(0, len(v), u))
            assert code not in out, f"tag {code} twice"
            out[code] = (typ, count, v)
            at += 4 + 2 * inline
        return out, struct.unpack_from(bo + ptr, b, at)[0]

    def follow(tags, code):
        if code not in tags:
            return {}
        return ifd(int.from_bytes(tags[code][2], "big"))[0]

    pages, at = [], struct.unpack_from(bo + ptr, b, 8 if big else 4)[0]
    while at:
        ifd0, at = ifd(at)
        exif = follow(ifd0, 34665)
        interop = follow(exif, 40965)
        pages.append({"IFD0": {c: v for c, v in ifd0.items() if c not in _LAYOUT},
                      "ExifIFD": {c: v for c, v in exif.items() if c != 40965},
                      "GPS": follow(ifd0, 34853), "Interop": interop})
    return pages


def tiff_differences(original, back, notes=True, pixels=True):
    """What the TIFF `back` has that `original` has not, or the other way
    round, page by page: its EXIF tags as stored and its pixels. The XMP (the
    toolkit's own marks) and a preview page added at the end are left out;
    `notes` False: the maker notes too. An IPTC record a scanner stored as
    LONG comes back as the same bytes (UNDEFINED), as before round 129."""
    a, b, out = tags_of(original), tags_of(back), []
    if len(b) < len(a):
        out.append(f"{len(a)} pages -> {len(b)}")
    for i, (x, y) in enumerate(zip(a, b)):
        for name in x:
            for code in sorted(set(x[name]) | set(y[name])):
                if code == 37500 and not notes:
                    continue
                if x[name].get(code) != y[name].get(code) and not (
                        code == 33723 and code in x[name] and code in y[name]
                        and x[name][code][2] == y[name][code][2]):
                    out.append(f"page {i} {name} {code}: {str(x[name].get(code))[:60]} -> "
                               f"{str(y[name].get(code))[:60]}")
    if pixels:
        with tifffile.TiffFile(original) as t, tifffile.TiffFile(back) as u:
            for i, (p, q) in enumerate(zip(t.pages, u.pages)):
                if not np.array_equal(p.asarray(), q.asarray()):
                    out.append(f"page {i}: other pixels")
    return out


def notes_of(path):
    """The maker note of every page of a TIFF, None where there is none."""
    return [(p["ExifIFD"].get(37500) or (0, 0, None))[2] for p in tags_of(path)]


def exif_box(jxl):
    """The payload of a JXL's Exif boxes, plain ones only."""
    b, i, out = jxl.read_bytes(), 0, []
    while i < len(b):
        size, typ, hdr = struct.unpack(">I", b[i:i + 4])[0], b[i + 4:i + 8], 8
        if size == 1:
            size, hdr = struct.unpack(">Q", b[i + 8:i + 16])[0], 16
        size = size or len(b) - i
        if typ == b"Exif":
            out.append(b[i + hdr:i + size])
        i += size
    return out


def jxl_note(jxl, tmp):
    """The maker note in a JXL's Exif box, None when there is none."""
    boxes = exif_box(jxl)
    if not boxes:
        return None
    f = tmp / "box.tif"
    f.write_bytes(boxes[0][4 + struct.unpack(">I", boxes[0][:4])[0]:])
    return notes_of(f)[0]


ENC = ("--no-preflight", "--delete-confirm-off", "--effort", "1", "--workers", "2")


class Round:
    """A hostile folder with TIFFs, archived and decoded by the scripts."""

    def __init__(self, tmp, files):
        self.tmp = tmp
        self.src, self.jxl, self.keep = (tmp / HOSTILE / n for n in ("in", "jxl", "keep"))
        self.src.mkdir(parents=True)
        self.keep.mkdir()
        for name, data in files.items():
            (self.src / f"{name}.tif").write_bytes(data)
            (self.keep / f"{name}.tif").write_bytes(data)

    def archive(self, *args, delete=True):
        rc, self.out = run(self.tmp, "jxl_tiff_encoder", self.src, self.jxl, "--distance", "0",
                           *(["--delete-source"] if delete else []), *ENC, *args)
        return rc

    def decode(self, *args, to="back"):
        self.back = self.tmp / HOSTILE / to
        rc, self.dec_out = run(self.tmp, "jxl_tiff_decoder", self.jxl, self.back,
                               "--workers", "2", *args)
        return rc

    def jxls(self, name):
        """The file's JXLs in page order."""
        return sorted(p for p in self.jxl.rglob("*.jxl")
                      if p.stem == name or p.stem.startswith(f"{name}_"))

    def differences(self, name, **k):
        back = self.back / f"{name}.tif"
        if not back.exists():
            return ["no TIFF"]
        return tiff_differences(self.keep / f"{name}.tif", back, **k)

#!/usr/bin/env python3
"""jxl_photo_common - the helpers the jxl-photo scripts share, one copy each.

This file must sit next to the scripts. Each script imports the copy in ITS
OWN folder (`_import_common` at the top of every script), never another one
found on sys.path, and refuses to start when the versions differ.

Two kinds of functions live here (AGENTS.md, "The common module"):

- Pure helpers read nothing from the calling script. A script binds them by
  name: `reorder_jxl_boxes = _common.reorder_jxl_boxes`.
- The others take the calling script's namespace as their first parameter,
  `g` (a `Script`), and read through it at CALL time: every setting, the
  logger, `__file__`, the run state and every other toolkit helper they call
  (`g.TEMP_DIR`, `g.logger`, `g._run_captured(...)`). So the settings overlay,
  the per-run reset of the run-scoped globals and a test's monkeypatch on the
  script module all reach the code here, and the state stays per script. The
  script keeps a one-line shim with the same name:
  `def _run_captured(*a, **k): return _common._run_captured(_G, *a, **k)`.

Never define a setting here: the settings live at the top of each script.
Only the standard library is imported at the top: numpy, Pillow and tifffile
are the scripts' (a function here reaches them as g.np, g.Image, ...).
"""

import atexit
import base64
import collections
import contextlib
import hashlib
import io
import json
import logging
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import uuid
import zlib
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from stat import S_ISDIR, S_ISLNK

TOOLKIT_VERSION = "3.0.0-beta1"


class Script:
    """A script's globals, read and written at call time (never copied).

    `g.NAME` reads the script's global NAME as it is NOW; `g.NAME = v` sets
    it (what a `global NAME` statement did in the script's own copy)."""

    __slots__ = ("_g",)

    def __init__(self, namespace: dict):
        object.__setattr__(self, "_g", namespace)

    def __getattr__(self, name):
        try:
            return self._g[name]
        except KeyError:
            raise AttributeError(f"the calling script defines no {name!r}") from None

    def __setattr__(self, name, value):
        self._g[name] = value


def _script_get(g, name, default=None):
    """The script's global `name`, or `default` when it defines none."""
    return g._g.get(name, default)


# === Boxes and codestream ===

_THUMB_HEAD = 65536

# Peak private memory of ONE cjxl, in bytes per pixel of the image, measured on
# libjxl 0.12.0 with 45 MP 16-bit photos (+~10% margin). Plan
# 261004_Claude_plan_memoria-workers.md has the full table.
_STREAMING_BYTES_PER_PIXEL = 40
_WHOLE_IMAGE_E7_BYTES_PER_PIXEL = 90
_WHOLE_IMAGE_E8_BYTES_PER_PIXEL = 320
_MODULAR_LOSSY_BYTES_PER_PIXEL = 110


def reorder_jxl_boxes(jxl_path):
    """Reorders ISOBMFF boxes so Exif comes BEFORE the codestream.
    IrfanView reads JXL boxes linearly and stops at the codestream — Exif must come first.
    Supports both lossless (single jxlc) and lossy (multiple jxlp) JXL."""
    data = jxl_path.read_bytes()
    # Payloads are views into `data`, never copies (#583): the file is held
    # in memory once, and the output is written box by box.
    # (A stand-in that only slices -- the tests' 4 GiB file -- is used as is.)
    view = memoryview(data) if isinstance(data, (bytes, bytearray)) else data
    file_size = len(data)
    
    # Sanity check: reasonable file size (prevent OOM on malformed files)
    MAX_JXL_SIZE = 4 * 1024 * 1024 * 1024  # 4GB max
    if file_size > MAX_JXL_SIZE:
        raise RuntimeError(f"JXL file too large ({file_size} bytes), skipping box reorder")
    if file_size < 12:  # Minimum valid JXL: 12-byte signature
        return  # Too small to have boxes, leave as-is

    # Bare codestream has no boxes to reorder; leave as-is.
    if data[:2] == b'\xff\x0a':
        return

    boxes = []

    i = 0
    MAX_BOX_SIZE = min(file_size, MAX_JXL_SIZE)
    
    while i < file_size:
        if i + 8 > file_size:
            # Do NOT rewrite the file with only the parsed boxes — that would
            # silently drop the trailing bytes and turn a file that fails the
            # integrity gate into one that passes it (this runs BEFORE
            # _verify_jxl_integrity, and mode 8 deletes the source on pass).
            raise RuntimeError(f"Truncated box header at offset {i}: {file_size - i} trailing byte(s)")

        size = int.from_bytes(data[i:i+4], "big")
        name = data[i+4:i+8]
        
        # Validate size to prevent integer overflow / OOM
        if size > MAX_BOX_SIZE:
            raise RuntimeError(f"Invalid JXL box size {size} at offset {i}, possible corrupted file")
        if 1 < size < 8:
            raise RuntimeError(f"Invalid JXL box size {size} at offset {i}, minimum is 8")
        
        if size == 1:
            # Extended size (64-bit)
            if i + 16 > file_size:
                raise RuntimeError(f"Truncated extended box at offset {i}: file too short for 16-byte header")
            ext_size = int.from_bytes(data[i+8:i+16], "big")
            if ext_size > MAX_JXL_SIZE:
                raise RuntimeError(f"Invalid JXL extended box size {ext_size}, possible corrupted file")
            if ext_size < 16:
                raise RuntimeError(f"Invalid JXL extended box size {ext_size}, minimum is 16")
            if i + ext_size > file_size:
                raise RuntimeError(f"Truncated extended box at offset {i}: declared {ext_size} but only {file_size - i} bytes remain")
            header, payload = data[i:i+16], view[i+16:i+ext_size]
            size = ext_size
            boxes.append((name, header, payload))
        elif size == 0:
            # Box extends to end of file
            header, payload = data[i:i+8], view[i+8:]
            boxes.append((name, header, payload))
            break
        else:
            if i + size > file_size:
                raise RuntimeError(f"Truncated box at offset {i}: declared {size} but only {file_size - i} bytes remain")
            header, payload = data[i:i+8], view[i+8:i+size]
            boxes.append((name, header, payload))
        i += size if size != 0 else file_size

    parts = _ordered_box_parts(boxes)

    # Every header is settled before the file is opened: a box that cannot
    # be re-headered above raises with the file untouched.
    _write_box_parts(jxl_path, parts)


# A name the toolkit gave a temp beside an output: _write_box_parts swaps its
# uuid instead of adding one.
_BOX_TEMP_OF_A_TEMP = re.compile(r"^[0-9a-f]{32}_.+\.tmp$")


def _box_temp_path(path: Path) -> Path:
    """The temp beside `path` that a rewrite of its boxes writes first:
    '<uuid4>_<name>.tmp', or — when `path` is itself one of the toolkit's
    temps ('<32 hex>_<name>.tmp') — the same name with another uuid, never 37
    characters more (the review of R8a; _write_thumbnail_box too since
    2.31.1-dev12, its S6)."""
    name = path.name
    if _BOX_TEMP_OF_A_TEMP.match(name):
        return path.parent / f"{uuid.uuid4().hex}{name[32:]}"
    return path.parent / f"{uuid.uuid4().hex}_{name}.tmp"


def _write_box_parts(path, parts) -> None:
    """Write `parts` [(type, header, payload)] as the new content of `path`,
    atomically: into a temp of the same folder ('<uuid4>_<name>.tmp', the
    leftover form _ORPHAN_TEMP_RE knows), then os.replace — a process killed
    in the middle leaves the old file or the new one at the name, never a
    part of one (the should-fix of R7's review, 2.31.1-dev11: the rewrite
    truncated the file in place). The temp is removed when the write fails.
    The callers check the file's integrity afterwards, as before.

    A `path` that is itself one of the toolkit's temps ('<32 hex>_<name>.tmp',
    what every backend hands in as its write path) gets a temp of the SAME
    length — another uuid in place of its own — and not 37 characters more
    (the review of R8a): the write path is already 37 longer than the final
    name, and where Windows opens no path past 260 characters the outputs
    from 186 characters on would have failed here (#754's kind)."""
    path = Path(path)
    tmp = _box_temp_path(path)
    try:
        with open(tmp, "wb") as w:
            for _name, h, p in parts:
                w.write(h)
                w.write(p)
        os.replace(str(tmp), str(path))
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def _ordered_box_parts(boxes):
    """[(type, header, payload)] of a container's boxes in the order every
    output gets: the structure boxes (JXL , ftyp, jxll), the metadata ones
    (Exif first, _exif_box_rank, stable), any other box that sat before the
    codestream, the codestream boxes, the rest. A size-0 ("to the end of the
    file") box moved off the end gets its real size; RuntimeError when that
    size does not fit. The one copy of the rule reorder_jxl_boxes and the
    one-pass assembly (#675) share."""
    # Split boxes into groups: metadata (before codestream) and codestream
    CODESTREAM = {b"jxlc", b"jxlp"}
    META_ORDER = {b"JXL ", b"ftyp", b"jxll"}       # required structure first
    META_EXTRA = {b"Exif", b"xml ", b"jbrd", b"brob"}  # metadata before codestream
    # brob is the Brotli-compressed metadata box libjxl/exiftool may write;
    # leaving it after the codestream is exactly the bug this function exists
    # to fix (IrfanView stops reading at the codestream).

    # Group by type preserving appearance order (important for multiple jxlp)
    meta_order_boxes  = []
    meta_extra_boxes  = []
    codestream_boxes  = []
    other_boxes       = []
    pre_codestream_boxes = []

    for name, h, p in boxes:
        if name in META_ORDER:
            meta_order_boxes.append((name, h, p))
        elif name in META_EXTRA:
            meta_extra_boxes.append((name, h, p))
        elif name in CODESTREAM:
            codestream_boxes.append((name, h, p))
        elif codestream_boxes:
            other_boxes.append((name, h, p))
        else:
            # E-G (2026-11-03 audit): an unknown box that sat BEFORE the
            # codestream stays before it — the Explorer thumbnail (uuid) box is
            # put there so a reader finds it without crossing the image data.
            # (jxl-thumb reads every box, so Explorer showed it either way; a
            # reader that stops at the codestream would not.)
            pre_codestream_boxes.append((name, h, p))

    # Exif before the XMP: IrfanView shows no EXIF when the xml box comes
    # first. Since v2.17.0 the encoder writes the source's XMP block in its
    # own exiftool command BEFORE the EXIF (_xmp_block_preload_args), so the Exif box
    # arrived second (#561). Stable sort: every other box keeps its order
    # (jbrd reconstruction pairs boxes by type, never across types).
    meta_extra_boxes.sort(key=_exif_box_rank)

    # Final order: structure -> metadata -> codestream -> others
    ordered = (meta_order_boxes + meta_extra_boxes + pre_codestream_boxes
               + codestream_boxes + other_boxes)

    # A box that declared size 0 ("extends to EOF") is only valid as the LAST
    # box in the file. If regrouping moved it earlier, rewrite its header with
    # the real computed size, otherwise everything after it becomes payload
    # and the file is corrupt.
    parts = []
    for idx, (name, h, p) in enumerate(ordered):
        declared = int.from_bytes(h[0:4], "big")
        if declared == 0 and idx < len(ordered) - 1:
            real_size = 8 + len(p)
            try:
                h = real_size.to_bytes(4, "big") + h[4:8]
            except OverflowError:
                # A file just under 4 GiB whose trailing size-0 box spans
                # most of it computes a real_size that no longer fits the
                # 32-bit field — report it like the truncation guards above,
                # not as an uncaught traceback.
                raise RuntimeError(
                    f"Cannot re-header size-0 box {name!r}: real size {real_size} "
                    f"exceeds the 32-bit box size field") from None
        parts.append((name, h, p))
    return parts


# The owner's decision #23 (2.31.1-dev10): on a recompression, the boxes of
# the old file that describe its OLD codestream are left out, each with a
# WARNING — the rest come back (_carry_source_boxes).
_BOXES_OF_THE_OLD_CODESTREAM = {
    b"jbrd": "it rebuilds the original JPEG from the old codestream",
    b"jhgm": "an HDR gain map made for the old codestream",
    b"jumb": "a JUMBF/C2PA box: its signature covers the old file",
    b"jxli": "a frame index of the old codestream",
}
# Boxes every output gets from its own encode or its own metadata writes.
_BOXES_WRITTEN_AGAIN = {b"JXL ", b"ftyp", b"jxll", b"jxlc", b"jxlp", b"Exif", b"xml "}
# The ones of _BOXES_OF_THE_OLD_CODESTREAM that cjxl copies ITSELF from a JXL
# input into its output, as `brob` boxes (measured with cjxl 0.13.0,
# 2026-11-30: `jumb` and `jhgm`; the versions before this fix kept them the
# same way). Leaving them out of what is carried is not enough: they are
# taken out of the new file too. Never `jxli` (cjxl's own index of the NEW
# codestream) nor `jbrd` (cjxl writes none from a JXL input).
_OLD_BOXES_CJXL_COPIES = frozenset({b"jumb", b"jhgm"})


def _carry_source_boxes(g, src_path, dst_path, derivative: bool = False) -> int:
    """Put the boxes of `src_path` that cjxl and the metadata writes do not
    make again into `dst_path` (the new encode of it), byte for byte, in the
    order of _ordered_box_parts; return how many (decision #23). cjxl
    rewrites the file and only Exif and XMP came back: another program's
    box (a `uuid`, a `jumb`...) was gone without a word.

    Left out: the structure and codestream boxes, Exif and XMP (a `brob`
    holding one of them), the Explorer thumbnail (made again from the new
    file) — silently; the boxes of _BOXES_OF_THE_OLD_CODESTREAM — with a
    WARNING each; and, for a `derivative`, every other box too, with a
    WARNING each (a derivative is a new image) -- the toolkit's tag box
    (TAGBOX_UUID, U-17) at DEBUG: it belongs to an archive. A `brob` is judged by the
    box it holds. Raises when a file cannot be read: a box must not go
    missing in silence.

    "Left out" is true of the new file, not only of what is carried: cjxl
    copies a JXL input's `jumb` and `jhgm` into its output itself, as `brob`
    boxes (_OLD_BOXES_CJXL_COPIES) — when the source holds one, the copies
    are taken out of `dst_path` (review of R7: the WARNING said "left out"
    and the box was still there). A source whose box chain stops before the
    end of the file (a malformed header) gets a WARNING: what follows cannot
    be read as boxes and is not carried."""
    src_path, dst_path = Path(src_path), Path(dst_path)
    with open(src_path, "rb") as f:
        end = f.seek(0, 2)
        f.seek(0)
        if f.read(2) == b"\xff\x0a":
            return 0                                     # a bare codestream
        boxes = _jxl_boxes(f, end)
        _read_to = boxes[-1][1] + boxes[-1][3] if boxes else 0
        if _read_to != end:
            g.logger.warning(f"  >the boxes of the source could be read up to byte "
                             f"{_read_to} of {end} only: what follows is not in the "
                             f"new file | {src_path.name}")
        carried, seen_cs, stale = [], False, set()
        for typ, pos, hdr, size in boxes:
            if typ in (b"jxlc", b"jxlp"):
                seen_cs = True
            inner = typ
            if typ == b"brob":
                f.seek(pos + hdr)
                inner = f.read(4)
            if typ in _BOXES_WRITTEN_AGAIN or inner in _BOXES_WRITTEN_AGAIN:
                continue
            if typ == b"uuid":
                f.seek(pos + hdr)
                _uuid = f.read(16)
                if _uuid == THUMB_BOX_UUID:
                    continue
                if _uuid == TAGBOX_UUID and derivative:
                    # U-17: the TIFF page's large tags are the archive's, and
                    # a derivative is no archive (it drops jxlphoto-src too).
                    g.logger.debug(f"  >the tag box of the source is not carried into a "
                                   f"derivative | {src_path.name}")
                    continue
            name = inner.decode("latin-1")
            why = _BOXES_OF_THE_OLD_CODESTREAM.get(inner)
            if why is None and derivative:
                why = "a derivative is a new image"
            if why is not None:
                if inner in _OLD_BOXES_CJXL_COPIES:
                    stale.add(inner)
                g.logger.warning(f"  >box '{name}' of the source left out of the new "
                                 f"file: {why} | {src_path.name}")
                continue
            f.seek(pos)
            data = f.read(size)
            if len(data) != size:
                raise RuntimeError(f"could not read the box '{name}' of {src_path.name}")
            carried.append((typ, data[:hdr], memoryview(data)[hdr:], seen_cs))
    if not carried and not stale:
        return 0
    out = _box_list(dst_path.read_bytes())
    if stale:
        # cjxl's own copies of the old codestream's boxes (plain, or the
        # `brob` it writes them as).
        kept = [b for b in out
                if (bytes(b[2][:4]) if b[0] == b"brob" else b[0]) not in stale]
        if not carried and len(kept) == len(out):
            return 0                                     # cjxl copied none
        out = kept
    first_cs = next((i for i, b in enumerate(out) if b[0] in (b"jxlc", b"jxlp")), len(out))
    # Where each sat in the source: before the codestream, or after it.
    ahead = [(t, h, p) for t, h, p, past_cs in carried if not past_cs]
    behind = [(t, h, p) for t, h, p, past_cs in carried if past_cs]
    parts = _ordered_box_parts(out[:first_cs] + ahead + out[first_cs:] + behind)
    _write_box_parts(dst_path, parts)           # atomic (R7's review)
    return len(carried)


def _exif_box_rank(box) -> int:
    """Sort key of reorder_jxl_boxes: 0 for an Exif box (plain, or brob
    holding one), 1 for the rest."""
    name, _header, payload = box
    return 0 if name == b"Exif" or (name == b"brob" and payload[:4] == b"Exif") else 1


def _jxl_boxes(f, end):
    """(type, box start, header size, box size) of each top-level box, read
    with seeks from an open file. Stops at the first malformed header."""
    out, pos = [], 0
    while pos + 8 <= end:
        f.seek(pos)
        size, typ = struct.unpack(">I4s", f.read(8))
        hdr = 8
        if size == 1:
            size = struct.unpack(">Q", f.read(8))[0]
            hdr = 16
        elif size == 0:
            size = end - pos
        if size < hdr or pos + size > end:
            break
        out.append((typ, pos, hdr, size))
        pos += size
    return out


# === One-pass assembly of a container (#675) and metadata stubs (#676) ===

# The codestream bytes a metadata stub keeps: its headers (size, the image
# header exiftool reads for ImageWidth/ImageHeight) sit in the first ones.
_STUB_CODESTREAM_BYTES = 4096


class _FilePayload:
    """A codestream payload left where it is in the encode's file."""
    __slots__ = ("off", "length")

    def __init__(self, off, length):
        self.off, self.length = off, length

    def __len__(self):
        return self.length


def _container_boxes(f, end):
    """_jxl_boxes of an open container the stub routes take, else
    RuntimeError: a bare codestream, a chain that does not end at the end of
    the file, no codestream box, a codestream box with a 64-bit header, a
    file over 4 GiB."""
    if end > 0xFFFFFFFF:
        raise RuntimeError("over 4 GiB")
    f.seek(0)
    if f.read(2) == b"\xff\x0a":
        raise RuntimeError("a bare codestream")
    boxes = _jxl_boxes(f, end)
    if not boxes or boxes[-1][1] + boxes[-1][3] != end:
        raise RuntimeError("the box chain does not end at the end of the file")
    cs = [b for b in boxes if b[0] in (b"jxlc", b"jxlp")]
    if not cs:
        raise RuntimeError("no codestream box")
    if any(hdr != 8 for _typ, _pos, hdr, _size in cs):
        raise RuntimeError("a codestream box with a 64-bit header")
    return boxes


def _write_metadata_stub(real_path, stub_path, drop_thumbnail=False):
    """Write `stub_path`: the container at `real_path` with each codestream
    payload cut to its first _STUB_CODESTREAM_BYTES bytes (a jxlp keeps its
    4-byte index too) and every other box as it is — without the Explorer
    thumbnail box when `drop_thumbnail`. A few KB to a few tens of KB for a
    48 MB master. Raises for a file the stub routes do not take
    (_container_boxes) or cannot read."""
    with open(real_path, "rb") as f:
        end = f.seek(0, 2)
        out = []
        for typ, pos, hdr, size in _container_boxes(f, end):
            if typ in (b"jxlc", b"jxlp"):
                f.seek(pos + hdr)
                keep = min(size - hdr, _STUB_CODESTREAM_BYTES + (4 if typ == b"jxlp" else 0))
                payload = f.read(keep)
                out.append(struct.pack(">I4s", 8 + len(payload), typ) + payload)
                continue
            if drop_thumbnail and typ == b"uuid":
                f.seek(pos + hdr)
                if f.read(16) == THUMB_BOX_UUID:
                    continue
            f.seek(pos)
            data = f.read(size)
            if len(data) != size:
                raise OSError("short read")
            out.append(data)
    Path(stub_path).write_bytes(b"".join(out))


def _box_list(data):
    """[(type, header bytes, payload memoryview)] of a container held in
    memory, each box as its header declares it. Raises RuntimeError on a
    chain that does not end exactly at the end of the data."""
    view = memoryview(data)
    end = len(data)
    out, i = [], 0
    while i < end:
        if i + 8 > end:
            raise RuntimeError(f"truncated box header at offset {i}")
        size = int.from_bytes(data[i:i + 4], "big")
        typ = bytes(data[i + 4:i + 8])
        hdr = 8
        if size == 1:
            if i + 16 > end:
                raise RuntimeError(f"truncated extended box header at offset {i}")
            size = int.from_bytes(data[i + 8:i + 16], "big")
            hdr = 16
        elif size == 0:
            size = end - i
        if size < hdr or i + size > end:
            raise RuntimeError(f"invalid box size {size} at offset {i}")
        out.append((typ, bytes(data[i:i + hdr]), view[i + hdr:i + size]))
        i += size
    return out


# === The toolkit's tag box (round 123, U-17, the owner's D-9 b) ===
#
# A TIFF page's private tags larger than a token may be (the encoder's
# PRIVATE_TAG_MAX_BYTES) and its Photoshop image resources (34377) larger
# than that ride in ONE `uuid` box of the master, before the codestream,
# byte for byte as the TIFF stores them -- never in the XMP (a 300 KB block
# of hex would bloat every reading). The decoder writes each back as the
# page's tag (same code, type, count and bytes); the encoder's delete gate
# compares the box with the TIFF page before a delete (_tagbox_problem) and
# keeps the TIFF when the box is missing, cannot be read or differs. A
# recompression carries the box (_carry_source_boxes); a derivative does
# not. Layers (37724) never go in. Payload: TAGBOX_UUID, TAGBOX_MARKER, the
# SHA-256 of the records (hex), "\n", then per tag ">HH2sI" (code, TIFF
# type, the TIFF's byte order b"II"/b"MM", length) and its bytes as stored.
TAGBOX_UUID = bytes.fromhex("3ec2d701d332420e97ba9a67bdf338ce")
TAGBOX_MARKER = b"jxlphoto-tifftags:v1:"
_TAGBOX_RECORD = struct.Struct(">HH2sI")


class _TagBoxError(ValueError):
    """A tag box that is there but cannot be read as one: "cannot tell"."""


def _tagbox_bytes(records) -> bytes:
    """The whole `uuid` box (header included) holding `records`, a list of
    (code, type, bytes as stored, "II"|"MM")."""
    body = b"".join(_TAGBOX_RECORD.pack(int(code), int(typ), str(order).encode("ascii"),
                                        len(raw)) + bytes(raw)
                    for code, typ, raw, order in records)
    payload = (TAGBOX_UUID + TAGBOX_MARKER
               + hashlib.sha256(body).hexdigest().encode("ascii") + b"\n" + body)
    if 8 + len(payload) > 0xFFFFFFFF:
        raise ValueError("the tag box would be over 4 GiB")
    return struct.pack(">I4s", 8 + len(payload), b"uuid") + payload


def _tagbox_digest(records) -> str:
    """The SHA-256 (hex) of the records' body as _tagbox_bytes lays it out:
    the value of the box's own digest line and of its mark."""
    return hashlib.sha256(b"".join(
        _TAGBOX_RECORD.pack(int(code), int(typ), str(order).encode("ascii"), len(raw))
        + bytes(raw) for code, typ, raw, order in records)).hexdigest()


# The mark that says a master HAS a tag box, and which one (post-checker
# fix of round 123: M-1, M-2, B-1). The encoder writes it into dc:Relation
# with the box; a recompression carries both, a derivative, an export and a
# decoded TIFF neither. Every gate that deletes or replaces a JXL asks
# _tagbox_mark_problem: a mark without its box (removed, emptied), a box
# without its mark, or a box whose records are not the ones the mark names
# (altered, even with its own digest line made again) keeps the file.
TAGBOX_PREFIX = "jxlphoto-tagbox:"
_TAGBOX_MARK_VALUE = re.compile(r"[0-9a-f]{64}")


def _tagbox_mark(records) -> str:
    """The dc:Relation token naming the tag box that holds `records`."""
    return TAGBOX_PREFIX + _tagbox_digest(records)


def _tagbox_marks(tokens) -> list:
    """The values of the jxlphoto-tagbox tokens among `tokens`."""
    return [str(t).strip()[len(TAGBOX_PREFIX):] for t in tokens or ()
            if str(t).strip().startswith(TAGBOX_PREFIX)]


def _tagbox_state(path, tokens):
    """None when the JXL at `path` and its dc:Relation `tokens` agree: no
    tag box and no mark, or one box whose records the one mark names; else
    why not, in words. A box that cannot be read is a reason (fail closed)."""
    marks = _tagbox_marks(tokens)
    try:
        read = _tagbox_read(path)
    except _TagBoxError as e:
        return f"its tag box cannot be read ({e})"
    if read is None:
        return (None if not marks else
                f"its mark {TAGBOX_PREFIX}... names a tag box the file does not hold "
                f"(removed or emptied since it was written)")
    if not marks:
        return (f"it holds a tag box without the mark ({TAGBOX_PREFIX}...) that names it: "
                f"not a box this version wrote with the file")
    if len(set(marks)) > 1:
        return f"it carries {len(set(marks))} different {TAGBOX_PREFIX} marks"
    if not _TAGBOX_MARK_VALUE.fullmatch(marks[0]):
        return f"its {TAGBOX_PREFIX} mark is not one this toolkit writes"
    if marks[0] != _tagbox_digest(read):
        return "its tag box does not hold the tags its mark names (changed since it was written)"
    return None


def _tagbox_mark_problem(g, jxl_path, tokens=None):
    """_tagbox_state of a JXL, its dc:Relation read here when the caller has
    not (the run's cached reading, _read_creator_and_relation). Marks that
    cannot be read are a reason: "cannot tell" keeps the file."""
    if tokens is None:
        try:
            _creator, tokens = g._read_creator_and_relation(Path(jxl_path))
        except Exception as e:
            return f"its marks could not be read to check its tag box ({e})"
    return _tagbox_state(jxl_path, tokens)


def _tagbox_carry_problem(src, dst, derivative=False):
    """None when the JXL `dst` made from the JXL `src` holds the tag box it
    must: the source's records exactly for a re-encode or a copy, no box at
    all for a derivative; else why not. Either box that cannot be read is a
    reason. The marks are judged apart (_tagbox_mark_problem on `dst`)."""
    try:
        want = None if derivative else _tagbox_read(src)
    except _TagBoxError as e:
        return f"the source's tag box cannot be read ({e})"
    try:
        have = _tagbox_read(dst)
    except _TagBoxError as e:
        return f"the new file's tag box cannot be read ({e})"
    if want is None and have is None:
        return None
    if have is None:
        return "the new file lost the source's tag box (the TIFF's large tags)"
    if want is None:
        return ("a derivative carries a tag box" if derivative
                else "the new file holds a tag box its source does not")
    if have != want:
        return "the new file's tag box does not hold the source's tags as they are"
    return None


def _tagbox_records(path):
    """The records of the toolkit's tag box of the JXL at `path`: a list of
    (code, type, bytes, "II"|"MM"), or None when the file has no such box
    (a bare codestream has none). _TagBoxError when the box is there but is
    not one this version can read (two of them, another marker, a digest
    that does not match, records that do not fill it) or the file cannot be
    read: the caller's "cannot tell", never "no box"."""
    return _tagbox_read(path)


def _tagbox_read(path):
    """_tagbox_records' reading (one copy)."""
    try:
        with open(path, "rb") as f:
            end = f.seek(0, 2)
            f.seek(0)
            if f.read(2) == b"\xff\x0a":
                return None
            found = []
            for typ, pos, hdr, size in _jxl_boxes(f, end):
                if typ != b"uuid" or size - hdr < 16:
                    continue
                f.seek(pos + hdr)
                if f.read(16) == TAGBOX_UUID:
                    found.append((pos + hdr + 16, size - hdr - 16))
            if not found:
                return None
            if len(found) > 1:
                raise _TagBoxError("the file holds two tag boxes")
            at, length = found[0]
            f.seek(at)
            payload = f.read(length)
    except OSError as e:
        raise _TagBoxError(f"the file cannot be read ({e})") from e
    if len(payload) != length:
        raise _TagBoxError("the tag box is cut short")
    if not payload.startswith(TAGBOX_MARKER):
        raise _TagBoxError("the tag box is not of a version this one reads")
    head_end = payload.find(b"\n", len(TAGBOX_MARKER))
    if head_end < 0:
        raise _TagBoxError("the tag box has no digest line")
    digest = payload[len(TAGBOX_MARKER):head_end]
    body = payload[head_end + 1:]
    if hashlib.sha256(body).hexdigest().encode("ascii") != digest:
        raise _TagBoxError("the tag box's digest does not match its records")
    out, i, size = [], 0, _TAGBOX_RECORD.size
    while i < len(body):
        if i + size > len(body):
            raise _TagBoxError("a record of the tag box is cut short")
        code, typ, order, n = _TAGBOX_RECORD.unpack_from(body, i)
        i += size
        if order not in (b"II", b"MM") or i + n > len(body):
            raise _TagBoxError("a record of the tag box is malformed")
        out.append((code, typ, bytes(body[i:i + n]), order.decode("ascii")))
        i += n
    if len({c for c, _t, _r, _o in out}) != len(out):
        raise _TagBoxError("the tag box names one tag twice")
    return out


def _tagbox_problem(tiff_path, page_idx, jxl_path, want=None):
    """None when every tag of the JXL's tag box is on page `page_idx` of the
    TIFF with the same type, count and bytes (a numeric type's values in
    either byte order) -- and, when `want` (codes) is given, every one of
    those is in the box; else why not, in words. A box or a TIFF that
    cannot be read is a reason too (fail closed). The encoder's delete gate
    asks it with `want` = the page's tags that belong in the box; the
    decoder's TIFF is compared without it."""
    want = set(want or ())
    try:
        recs = _tagbox_records(jxl_path)
    except _TagBoxError as e:
        return f"its tag box cannot be read ({e})"
    if recs is None:
        recs = []
        if want:
            return (f"it has no tag box for tag(s) {', '.join(map(str, sorted(want)))}")
    box = {code: (typ, raw, order) for code, typ, raw, order in recs}
    missing = sorted(want - set(box))
    if missing:
        return f"its tag box does not hold tag(s) {', '.join(map(str, missing))}"
    if not box:
        return None
    try:
        tags, bo, _n = _tiff_page_tags(tiff_path, page_idx)
    except (_RawTiffError, OSError) as e:
        return f"the TIFF page cannot be read to compare its tags ({e})"
    for code in sorted(box):
        typ, raw, order = box[code]
        a = tags.get(code)
        if a is None:
            return f"tag {code} of the tag box is not on the TIFF page"
        if a.type != typ:
            return f"tag {code} is of type {a.type} in the TIFF, {typ} in the tag box"
        if a.value is None:
            return f"tag {code} is too large to compare ({a.size:,} bytes)"
        if (_raw_canonical(a.type, bytes(a.value), bo)
                != _raw_canonical(typ, raw, ">" if order == "MM" else "<")):
            return f"tag {code} holds other bytes in the TIFF than in the tag box"
    return None


def _add_box_before_codestream(path, box: bytes) -> None:
    """Put `box` (a whole box, header included) into the container at
    `path` right before its first codestream box, the file rewritten
    through a temp and os.replace (_write_box_parts). RuntimeError for a
    bare codestream or a box chain that does not read."""
    path = Path(path)
    data = path.read_bytes()
    if data[:2] == b"\xff\x0a":
        raise RuntimeError("a bare codestream has no place for a box")
    boxes = _box_list(data)
    first_cs = next((i for i, b in enumerate(boxes) if b[0] in (b"jxlc", b"jxlp")), None)
    if first_cs is None:
        raise RuntimeError("no codestream box")
    hdr = 16 if int.from_bytes(box[:4], "big") == 1 else 8
    new = (bytes(box[4:8]), bytes(box[:hdr]), memoryview(box)[hdr:])
    _write_box_parts(path, boxes[:first_cs] + [new] + boxes[first_cs:])


def _stub_assembly(real_f, real_end, stub_path):
    """(type, header, payload) of the output of _assemble_from_stub, in
    file order and before the reorder: the stub's boxes, each codestream box
    carrying cjxl's payload from the open real file (_FilePayload). Raises
    RuntimeError when the stub and the encode disagree."""
    stub = _box_list(Path(stub_path).read_bytes())
    real_cs = [(typ, pos + hdr, size - hdr)
               for typ, pos, hdr, size in _container_boxes(real_f, real_end)
               if typ in (b"jxlc", b"jxlp")]
    stub_cs = [i for i, b in enumerate(stub) if b[0] in (b"jxlc", b"jxlp")]
    if len(stub_cs) != len(real_cs):
        raise RuntimeError("the stub and the encode disagree on the codestream boxes")
    boxes = list(stub)
    for k, i in enumerate(stub_cs):
        typ, off, length = real_cs[k]
        name, _header, head = stub[i]
        if name != typ:
            raise RuntimeError("a codestream box changed its type")
        real_f.seek(off)
        if real_f.read(len(head)) != bytes(head):
            raise RuntimeError("the stub's codestream is not the encode's")
        boxes[i] = (name, struct.pack(">I4s", 8 + length, name), _FilePayload(off, length))
    return boxes


def _assembled_size(real_path, stub_path) -> int:
    """The size of the file _assemble_from_stub writes, before any thumbnail
    box: the "small" rule of _add_explorer_thumbnail compares the thumbnail
    with the file it goes into, which does not exist yet."""
    with open(real_path, "rb") as f:
        end = f.seek(0, 2)
        return sum(len(h) + len(p) for _n, h, p in _stub_assembly(f, end, stub_path))


def _assemble_from_stub(real_path, stub_path, jpeg, fingerprint) -> None:
    """Write `real_path` ONCE (#675) from the stub after its exiftool writes:
    the stub's boxes in reorder_jxl_boxes's order (_ordered_box_parts), each
    codestream box carrying cjxl's payload, and the Explorer thumbnail box
    (`jpeg` with `fingerprint`; None = none) right before the codestream —
    what reorder_jxl_boxes and _write_thumbnail_box made in two rewrites.
    Through a temp beside it and os.replace; raises before the replace when
    the stub and the encode disagree (the file is then untouched)."""
    real_path = Path(real_path)
    tmp = real_path.parent / f"{uuid.uuid4().hex}_{real_path.name}.tmp"
    try:
        with open(real_path, "rb") as f:
            end = f.seek(0, 2)
            parts = _ordered_box_parts(_stub_assembly(f, end, stub_path))
            thumb = b""
            if jpeg is not None:
                payload = (THUMB_BOX_UUID + THUMB_BOX_MARKER
                           + fingerprint.encode("ascii") + b"\n" + jpeg)
                thumb = struct.pack(">I4s", 8 + len(payload), b"uuid") + payload
            with open(tmp, "wb") as out:
                placed = False
                for name, h, p in parts:
                    if not placed and name in (b"jxlc", b"jxlp"):
                        out.write(thumb)
                        placed = True
                    out.write(h)
                    if isinstance(p, _FilePayload):
                        f.seek(p.off)
                        left = p.length
                        while left:
                            chunk = f.read(min(left, 1 << 22))
                            if not chunk:
                                raise OSError("short read of the codestream")
                            out.write(chunk)
                            left -= len(chunk)
                    else:
                        out.write(p)
                if not placed:
                    out.write(thumb)
        os.replace(str(tmp), str(real_path))
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def _thumbnail_for_assembly(g, real_path, tmp_dir, assembled_size, marker_source=None,
                            jpeg=None):
    """(jpeg, fingerprint) for _assemble_from_stub's thumbnail box, or
    (None, None): the decisions of _add_explorer_thumbnail, with the size the
    file will have before its box (`assembled_size`). Made from cjxl's file
    unless `jpeg` is given (the page in memory, V2): the codestream — all
    djxl and the fingerprint read — is the master's. `marker_source`: the
    metadata stub, whose XMP says what an extra channel is (#700) — cjxl's
    file has none yet."""
    fp = g._codestream_fingerprint(real_path)
    if fp is None:
        g.logger.warning(f"  >Explorer thumbnail skipped (not a JPEG XL container) "
                         f"| {Path(real_path).name}")
        return None, None
    if jpeg is None:
        jpeg = g._make_explorer_thumbnail(real_path, tmp_dir, marker_source=marker_source)
    if jpeg is None:
        return None, None
    import io
    from PIL import Image
    with Image.open(io.BytesIO(jpeg)) as im:
        long_side = max(im.size)
    if (long_side < int(g.EXPLORER_THUMBNAIL_SIZE)
            or len(jpeg) > float(g.EXPLORER_THUMBNAIL_MAX_SHARE) * assembled_size):
        return None, None
    return jpeg, fp


def has_jbrd_box(jxl_path: Path) -> bool:
    """Check if JXL has jbrd (JPEG Bitstream Reconstruction Data) box.
    Returns True if this JXL can be losslessly transcoded back to JPEG.
    Parses ISOBMFF boxes sequentially until jbrd is found or EOF, so files
    with large metadata headers before jbrd are detected correctly.
    A file that cannot be read answers False here; _jbrd_box_state tells
    that case apart.
    """
    return _jbrd_box_state(jxl_path) is True


def _jbrd_box_state(jxl_path):
    """has_jbrd_box's answer, or None when the file could not be read (an
    OSError: locked by another program, gone, no permission) — "cannot tell",
    never "no jbrd box" (#563's rule; rc7, the targeted review's T1b)."""
    try:
        with open(jxl_path, 'rb') as f:
            header = f.read(12)

            if header[:2] == b'\xff\x0a':  # Bare codestream
                return False
            if header[:12] != b'\x00\x00\x00\x0cJXL \x0d\x0a\x87\x0a':
                return False

            while True:
                box_header = f.read(8)
                if len(box_header) < 8:
                    return False

                size = int.from_bytes(box_header[:4], 'big')
                box_type = box_header[4:8]

                if box_type == b'jbrd':
                    return True

                if size == 0:  # Box extends to end of file
                    return False
                elif size == 1:  # Extended 64-bit size
                    ext_size = f.read(8)
                    if len(ext_size) < 8:
                        return False
                    size = int.from_bytes(ext_size, 'big')
                    if size < 16:
                        return False
                    payload = size - 16
                else:
                    if size < 8:
                        return False
                    payload = size - 8

                if payload > 0:
                    f.seek(payload, 1)
        return False
    except OSError:
        return None
    except Exception:
        return False


def _codestream_head(jxl_path, n=64):
    """The first `n` bytes of a JXL's codestream - a bare codestream, or the
    jxlc / jxlp boxes of a container (a jxlp payload without its 4-byte
    index) - or None when the file is not a JXL or cannot be read."""
    try:
        with open(jxl_path, "rb") as f:
            first = f.read(12)
            if first[:2] == b"\xff\x0a":
                return (first + f.read(max(0, n - len(first))))[:n]
            if first != b"\x00\x00\x00\x0cJXL \r\n\x87\n":
                return None
            out = b""
            while len(out) < n:
                hdr = f.read(8)
                if len(hdr) < 8:
                    break
                size, kind = struct.unpack(">I", hdr[:4])[0], hdr[4:8]
                head_len = 8
                if size == 1:
                    ext = f.read(8)
                    if len(ext) < 8:
                        break
                    size, head_len = struct.unpack(">Q", ext)[0], 16
                left = None if size == 0 else size - head_len
                if left is not None and left < 0:
                    return None
                if kind in (b"jxlc", b"jxlp"):
                    if kind == b"jxlp":
                        if left is not None and left < 4:
                            return None
                        f.seek(4, 1)
                        left = None if left is None else left - 4
                    want = n - len(out) if left is None else min(left, n - len(out))
                    data = f.read(want)
                    out += data
                    if kind == b"jxlc" or left is None:
                        break
                    f.seek(left - len(data), 1)
                    continue
                if left is None:
                    break
                f.seek(left, 1)
            return out or None
    except OSError:
        return None


def _header_orientation(jxl_path):
    """The orientation (1-8) in a JXL codestream's ImageMetadata, read in
    Python from its first bytes (ISO/IEC 18181-1: the signature, SizeHeader,
    then all_default, extra_fields and the 3-bit orientation), or None when
    the file cannot be parsed. Needs no jxlinfo (#636)."""
    data = _codestream_head(jxl_path)
    if not data or data[:2] != b"\xff\x0a":
        return None
    bits, total, pos = int.from_bytes(data, "little"), len(data) * 8, 16

    def take(k):
        nonlocal pos
        if pos + k > total:
            raise ValueError("JXL header cut short")
        v = (bits >> pos) & ((1 << k) - 1)
        pos += k
        return v

    try:
        small = take(1)
        if small:
            take(5)                                  # height / 8 - 1
        else:
            take((9, 13, 18, 30)[take(2)])           # height - 1 (U32)
        if take(3) == 0:                             # no fixed aspect ratio
            if small:
                take(5)
            else:
                take((9, 13, 18, 30)[take(2)])
        if take(1) or not take(1):                   # all_default / no extra_fields
            return 1
        return take(3) + 1
    except ValueError:
        return None


# jxlinfo's names of the extra channel types (tools/jxlinfo.cc, libjxl
# 0.13.0), by the type's number in the codestream (JxlExtraChannelType).
# 7-15 (Reserved0-7, Unknown) are refused by libjxl's own reader.
_HEADER_EXTRA_NAMES = {0: "Alpha", 1: "Depth", 2: "Spotcolor", 3: "Selection",
                       4: "Black", 5: "CFA", 6: "Thermal", 16: "Optional"}


def _header_image_info(jxl_path):
    """What a JXL codestream says it holds, read in Python from its first
    1024 bytes (ISO/IEC 18181-1 ImageMetadata, checked field by field
    against libjxl 0.13.0's lib/jxl/image_metadata.cc, headers.cc and
    frame_header.h): {"bits": int, "float": bool, "extra": [jxlinfo's type
    names], "animation": bool, "preview": bool}, or None when any field
    could not be read — a header cut short, a value libjxl itself would
    refuse, not a JPEG XL. Never a guess: the delete gates read None as
    "cannot tell" (#4 of the owner's audit decisions, A-008/A-009)."""
    info = _header_fields(jxl_path)
    if info is None:
        return None
    return {k: v for k, v in info.items() if k not in ("xyb", "icc", "colour")}


def _header_lossy_icc_blob(jxl_path):
    """Is this JXL a LOSSY file (xyb_encoded) whose colour encoding is an ICC
    blob — the kind djxl hands back in linear sRGB and the decoder converts
    (A-003)? True / False, or None when the header cannot be read that far
    ("cannot tell"). Read in Python (_header_fields)."""
    info = _header_fields(jxl_path)
    if info is None or info.get("xyb") is None or info.get("icc") is None:
        return None
    return bool(info["xyb"] and info["icc"])


def _header_fields(jxl_path):
    """_header_image_info's dict plus "xyb" (xyb_encoded: a lossy file),
    "icc" (the colour encoding is an ICC blob) and "colour" (the enum colour
    encoding, for the metadata verifier), each None when the header cannot
    be read that far; None when the fields of _header_image_info cannot be
    read. _header_image_info leaves the three out: its answer keeps its
    shape."""
    data = _codestream_head(jxl_path, 1024)
    if not data or data[:2] != b"\xff\x0a":
        return None
    bits, total, pos = int.from_bytes(data, "little"), len(data) * 8, 16

    def take(k):
        nonlocal pos
        if pos + k > total:
            raise ValueError("JXL header cut short")
        v = (bits >> pos) & ((1 << k) - 1)
        pos += k
        return v

    def u32(*dist):
        # Each entry: ("val", v) / ("bits", n, offset).
        d = dist[take(2)]
        return d[1] if d[0] == "val" else take(d[1]) + d[2]

    def size_header():
        small = take(1)
        if small:
            take(5)
        else:
            u32(("bits", 9, 1), ("bits", 13, 1), ("bits", 18, 1), ("bits", 30, 1))
        if take(3) == 0:
            if small:
                take(5)
            else:
                u32(("bits", 9, 1), ("bits", 13, 1), ("bits", 18, 1), ("bits", 30, 1))

    def bit_depth():
        if take(1):                                  # floating_point_sample
            b = u32(("val", 32), ("val", 16), ("val", 24), ("bits", 6, 1))
            exp = take(4) + 1
            if exp < 2 or exp > 8 or not (2 <= b - exp - 1 <= 23):
                raise ValueError("invalid float bit depth")
            return b, True
        b = u32(("val", 8), ("val", 10), ("val", 12), ("bits", 6, 1))
        if b > 31:
            raise ValueError("invalid bit depth")
        return b, False

    try:
        size_header()
        info = {"bits": 8, "float": False, "extra": [], "animation": False,
                "preview": False}
        if take(1):                                  # all_default: XYB, sRGB
            info["xyb"], info["icc"] = True, False
            info["colour"] = _JXL_SRGB_COLOUR
            return info
        if take(1):                                  # extra_fields
            take(3)                                  # orientation - 1
            if take(1):                              # have_intrinsic_size
                size_header()
            if take(1):                              # have_preview
                info["preview"] = True
                div8 = take(1)
                pv = ((("val", 16), ("val", 32), ("bits", 5, 1), ("bits", 9, 33))
                      if div8 else
                      (("bits", 6, 1), ("bits", 8, 65), ("bits", 10, 321),
                       ("bits", 12, 1345)))
                u32(*pv)
                if take(3) == 0:
                    u32(*pv)
            if take(1):                              # have_animation
                info["animation"] = True
                u32(("val", 100), ("val", 1000), ("bits", 10, 1), ("bits", 30, 1))
                u32(("val", 1), ("val", 1001), ("bits", 8, 1), ("bits", 10, 1))
                u32(("val", 0), ("bits", 3, 0), ("bits", 16, 0), ("bits", 32, 0))
                take(1)                              # have_timecodes
        info["bits"], info["float"] = bit_depth()
        take(1)                                      # modular_16_bit_buffer_sufficient
        n_extra = u32(("val", 0), ("val", 1), ("bits", 4, 2), ("bits", 12, 1))
        for _ in range(n_extra):
            if take(1):                              # all_default: an 8-bit alpha
                info["extra"].append(_HEADER_EXTRA_NAMES[0])
                continue
            kind = u32(("val", 0), ("val", 1), ("bits", 4, 2), ("bits", 6, 18))
            if kind not in _HEADER_EXTRA_NAMES:
                raise ValueError("extra channel type libjxl refuses")
            bit_depth()
            if (1 << u32(("val", 0), ("val", 3), ("val", 4), ("bits", 3, 1))) > 8:
                raise ValueError("dim_shift too large")
            for _c in range(u32(("val", 0), ("bits", 4, 0), ("bits", 5, 16),
                                ("bits", 10, 48))):
                take(8)                              # the name, byte by byte
            if kind == 0:
                take(1)                              # alpha_associated
            elif kind == 2:
                take(64)                             # spot colour: 4 x F16
            elif kind == 5:
                u32(("val", 1), ("bits", 2, 0), ("bits", 4, 3), ("bits", 8, 19))
            info["extra"].append(_HEADER_EXTRA_NAMES[kind])
    except ValueError:
        return None
    # xyb_encoded, then the ColourEncoding's all_default and want_icc (A-003:
    # a lossy file carrying an ICC blob). Read apart: a field these two keys
    # cannot read leaves them None ("cannot tell") and the rest stands.
    try:
        xyb = bool(take(1))
        all_default = take(1)
        icc = False if all_default else bool(take(1))
        info["xyb"], info["icc"] = xyb, icc
    except ValueError:
        info["xyb"] = info["icc"] = None
        return info
    # Round 117 (M-3): the colour encoding itself when it is not an ICC blob,
    # (space, white point, primaries, transfer) as the spec's ColourEncoding
    # bundle writes them; None when it cannot be read that far.
    info["colour"] = None
    try:
        if all_default:
            info["colour"] = _JXL_SRGB_COLOUR
        else:
            def enum():
                return u32(("val", 0), ("val", 1), ("bits", 4, 2), ("bits", 6, 18))

            def xy():
                return tuple(u32(("bits", 19, 0), ("bits", 19, 524288),
                                 ("bits", 20, 1048576), ("bits", 21, 2097152))
                             for _ in range(2))

            space = enum()
            if not icc:
                white = primaries = transfer = None
                if space != 2:                       # not XYB
                    white = enum()
                    if white == 2:                   # custom
                        white = ("custom", xy())
                if space not in (1, 2):              # RGB: primaries
                    primaries = enum()
                    if primaries == 2:
                        primaries = ("custom", xy(), xy(), xy())
                if space != 2:
                    transfer = ("gamma", take(24)) if take(1) else ("tf", enum())
                enum()                               # rendering intent: not colour
                info["colour"] = (space, white, primaries, transfer)
    except ValueError:
        info["colour"] = None
    return info


# The colour encoding of an image with no profile (JPEG, PNG, TIFF without
# one: sRGB), as _header_fields names a JXL's: RGB, D65, sRGB primaries, the
# sRGB curve. A grey one has no primaries.
_JXL_SRGB_COLOUR = (0, 1, 1, ("tf", 13))
_JXL_SRGB_GREY = (1, 1, None, ("tf", 13))


def _reduced_by_header(info, frames_kept: bool):
    """_reduced_by_integer_decode's answer from _header_image_info's dict
    (same reasons, same words), or None for a full copy. `info` must not be
    None: "cannot tell" is the caller's to decide."""
    if info["animation"] and not frames_kept:
        return "an animation (only its first frame is decoded)"
    if info["float"]:
        return "floating-point samples (16-bit integers clip and round them)"
    if info["bits"] > 16:
        return f"{info['bits']}-bit samples"
    extras = info["extra"]
    if len(extras) > 1 or (extras and extras[0] != "Alpha"):
        return f"extra channels ({'+'.join(extras)}) that a decode cannot keep whole"
    return None


def _jxl_is_animation(g, jxl_path) -> bool:
    """True when the JXL is an animation: jxlinfo's first line when it
    answers, else the codestream header read in Python (_header_image_info).
    False when it is a still image or neither can tell (A-038: positive
    evidence refuses a derivative, which would keep only the first frame)."""
    m = re.search(r"^JPEG XL (image|animation),", g._jxlinfo_text(jxl_path) or "", re.M)
    if m:
        return m.group(1) == "animation"
    info = _header_image_info(jxl_path)
    return bool(info and info["animation"])


# The derivative refusal of an animation (A-038), one wording for both scripts.
_ANIMATION_DERIVATIVE_MSG = "an animation: a derivative would keep only its first frame"


def _codestream_orientation(info_text):
    """The orientation (1-8) the JXL codestream carries, or None."""
    m = re.search(r"^Orientation:\s*([1-8])\b", info_text or "", re.M)
    return int(m.group(1)) if m else None


def _jxlp_sequence_complete(f, boxes):
    """True when the jxlp boxes among `boxes` (_jxl_boxes' answer, `f` the
    open file) are a whole codestream: their 4-byte indexes run 0, 1, 2, ...
    and only the LAST one carries the 0x80000000 "last part" bit — the rule
    of _verify_jxl_integrity. No jxlp box at all: True (a jxlc, or nothing).
    A file cut right after a jxlp box (a process killed between two box
    writes) answers False (A-149, F2-5-02)."""
    parts = [(pos, hdr, size) for typ, pos, hdr, size in boxes if typ == b"jxlp"]
    for i, (pos, hdr, size) in enumerate(parts):
        if size - hdr < 4:
            return False
        f.seek(pos + hdr)
        raw = f.read(4)
        if len(raw) < 4:
            return False
        idx = struct.unpack(">I", raw)[0]
        last = bool(idx & 0x80000000)
        if (idx & 0x7FFFFFFF) != i or last != (i == len(parts) - 1):
            return False
    return True


def _codestream_fingerprint(jxl_path):
    """'<codestream bytes>:<FNV-1a 64 of its first 64 KiB, 16 hex digits>', or
    None when the file is not a JPEG XL. The codestream is the whole file for
    a bare one, else the jxlc box or the jxlp boxes joined without their
    4-byte index — never the metadata boxes around it. None too for jxlp
    boxes that are not a whole codestream (_jxlp_sequence_complete: a
    thumbnail must never name a cut one)."""
    try:
        with open(jxl_path, "rb") as f:
            end = f.seek(0, 2)
            f.seek(0)
            if f.read(2) == b"\xff\x0a":
                f.seek(0)
                length, head = end, f.read(_THUMB_HEAD)
            else:
                length, head, found = 0, b"", False
                boxes = _jxl_boxes(f, end)
                if not _jxlp_sequence_complete(f, boxes):
                    return None
                for typ, pos, hdr, size in boxes:
                    skip = {b"jxlc": 0, b"jxlp": 4}.get(typ)
                    if skip is None or size - hdr < skip:
                        continue
                    found = True
                    payload = size - hdr - skip
                    length += payload
                    if len(head) < _THUMB_HEAD:
                        f.seek(pos + hdr + skip)
                        head += f.read(min(payload, _THUMB_HEAD - len(head)))
                if not found:
                    return None
    except (OSError, struct.error):
        return None
    h = 0xcbf29ce484222325
    for b in head:
        h = ((h ^ b) * 0x100000001b3) & 0xFFFFFFFFFFFFFFFF
    return f"{length}:{h:016x}"


def _codestream_digest(jxl_path):
    """sha256 hex of a JXL's WHOLE codestream (the same bytes
    _codestream_fingerprint names: a bare file, or the jxlc box / the jxlp
    boxes without their 4-byte index), or None when the file is not a JPEG XL
    or cannot be read. The pixels and the profiles djxl gives come from the
    codestream only: two files with the same digest decode the same. None
    too for jxlp boxes that are not a whole codestream
    (_jxlp_sequence_complete)."""
    h = hashlib.sha256()
    try:
        with open(jxl_path, "rb") as f:
            end = f.seek(0, 2)
            f.seek(0)
            if f.read(2) == b"\xff\x0a":
                spans = [(0, end)]
            else:
                spans = []
                boxes = _jxl_boxes(f, end)
                if not _jxlp_sequence_complete(f, boxes):
                    return None
                for typ, pos, hdr, size in boxes:
                    skip = {b"jxlc": 0, b"jxlp": 4}.get(typ)
                    if skip is None or size - hdr < skip:
                        continue
                    spans.append((pos + hdr + skip, size - hdr - skip))
                if not spans:
                    return None
            for off, length in spans:
                f.seek(off)
                left = length
                while left:
                    chunk = f.read(min(left, 1 << 22))
                    if not chunk:
                        return None
                    h.update(chunk)
                    left -= len(chunk)
    except (OSError, struct.error):
        return None
    return h.hexdigest()


def _take_kept_decode(g, jxl_path):
    """(pam bytes, out_icc, orig_icc) of the decode the Explorer thumbnail
    kept for this thread (_make_explorer_thumbnail, the encoder's
    _KEPT_DECODE), when it was a decode of the SAME codestream as `jxl_path`
    now holds; else None. Used once: taken or not, it is dropped."""
    keep = _script_get(g, "_KEPT_DECODE")
    kept = getattr(keep, "kept", None) if keep is not None else None
    if kept is None:
        return None
    keep.kept = None
    digest, pam, out_icc, orig_icc = kept
    if digest is None or _codestream_digest(jxl_path) != digest:
        return None
    return pam, out_icc, orig_icc


# === Integrity record of a master (round 115, U-04, the owner's decision D-1) ===

# "jxlphoto-codesum:<32 hex>" in dc:Relation: the first 32 hex digits of the
# SHA-256 of the JXL's codestream (_codestream_digest: the whole file when it
# is bare, else the jxlc box or the jxlp boxes joined without their 4-byte
# index). A lossless (modular) codestream carries no checksum of its own: a
# bit changed in it can decode with exit 0 and other pixels (checker B-8b: 7
# of 40 bits changed decoded "fine"). The encoder, the recompressor and the
# transcoder (a pixel encode only) write it in the same ExifTool write as
# their other marks, from the codestream cjxl wrote: ExifTool and the box
# reorder never change those bytes, so the record stays true through any
# metadata edit and any box order. Never in a jbrd archive (JP-16). A reader
# compares it before it decodes a master, deletes something on its strength
# or replaces it (_codesum_problem).
CODESUM_PREFIX = "jxlphoto-codesum:"
_CODESUM_HEX = 32
_CODESUM_VALUE = re.compile(r"[0-9a-f]{%d}" % _CODESUM_HEX)
# The error of a file whose codestream is not the one its record names. Not
# "damaged": another program that re-encoded the file and kept its XMP gives
# the same answer; nor "the picture changed": a bit changed inside the record
# itself gives it too (checker N-4 of round 115).
CODESUM_CHANGED = ("its picture data does not match its integrity record "
                   "(changed or damaged since, or the record is)")
CODESUM_UNREAD = "its picture data could not be checked against its integrity record"


def _codesum_token(jxl_path):
    """The jxlphoto-codesum token of the codestream `jxl_path` holds now, or
    None when it cannot be read whole (_codestream_digest)."""
    digest = _codestream_digest(jxl_path)
    return None if digest is None else CODESUM_PREFIX + digest[:_CODESUM_HEX]


def _codesum_values(tokens):
    """The values of the jxlphoto-codesum tokens among `tokens` (dc:Relation
    values), in order; [] when there is none."""
    return [str(t).strip()[len(CODESUM_PREFIX):] for t in tokens or ()
            if str(t).strip().startswith(CODESUM_PREFIX)]


def _codesum_problem(g, jxl_path, tokens=None, count=True):
    """(state, phrase) of a JXL's integrity record against the codestream it
    holds now:
      "ok"     every jxlphoto-codesum token it carries names this codestream;
      "none"   it carries none (written before 2.31.1, by another program, a
               jbrd archive, --strip-metadata): the caller goes on as before;
      "bad"    a token names another codestream, or is not one this toolkit
               writes (CODESUM_CHANGED);
               A jbrd archive whose token (the JPEG's XMP, copied) names
               another codestream is "none" too.
      "unread" its tokens or its codestream could not be read: never "none",
               never "ok": the caller treats it as "bad" (keep, decode
               nothing), with its own words.
    `tokens`: the file's dc:Relation values when the caller has read them
    (a batch), else they are read here (_read_creator_and_relation). A
    "none" that is not a jbrd archive is counted for the run's summary line
    (_log_codesum_none) unless `count` is False."""
    if tokens is None:
        try:
            _creator, tokens = g._read_creator_and_relation(Path(jxl_path))
        except Exception as e:
            return "unread", f"{CODESUM_UNREAD} (its metadata could not be read: {e})"
    values = _codesum_values(tokens)
    if not values:
        if count:
            _note_codesum_none(g, jxl_path)
        return "none", ""
    digest = _codestream_digest(jxl_path)
    if digest is None:
        return "unread", (f"{CODESUM_UNREAD} (its codestream could not be read whole: "
                          f"locked by another program, cut short, or gone?)")
    want = digest[:_CODESUM_HEX]
    if any(v != want or not _CODESUM_VALUE.fullmatch(v) for v in values):
        # A lossless JPEG archive (jbrd) holds the JPEG's own XMP byte for
        # byte; a token there was never written for this codestream (a JPEG
        # whose XMP was copied from a master by another program): no record
        # of this file, its proof is the JPEG it rebuilds.
        if _jbrd_box_state(jxl_path) is True:
            return "none", ""
        return "bad", CODESUM_CHANGED
    return "ok", ""


def _note_codesum_none(g, jxl_path) -> None:
    """Count a file without an integrity record for _log_codesum_none, in the
    script's _CODESUM_NONE (run state), unless it is a lossless JPEG archive
    (jbrd): those never carry one, the JPEG they rebuild is their proof."""
    seen = _script_get(g, "_CODESUM_NONE")
    if seen is None:
        return
    if _jbrd_box_state(jxl_path) is True:
        return
    seen.add(os.path.normcase(os.path.abspath(str(jxl_path))))


def _log_codesum_none(g) -> None:
    """The run's summary line for the files whose picture data could not be
    checked because they carry no integrity record (decision D-1b: they are
    used as before, and said once)."""
    seen = _script_get(g, "_CODESUM_NONE")
    if seen:
        g.logger.info(f"{len(seen)} file(s) carry no integrity record (written before "
                      f"2.31.1, or by another program): their picture data could not "
                      f"be checked")


def _dry_run_replaced(g, outputs) -> int:
    """How many of `outputs`, the files a real run would WRITE (no skip, no
    refusal), exist now: the dry run says it, and its summary carries it as
    `overwritten`, the count the real run gives for the same files."""
    n = sum(1 for p in outputs if _path_state(p) == PATH_PRESENT)
    if n:
        g.logger.info(f"Dry run: {n} of the outputs would REPLACE the one that is there now.")
    return n


def _codesum_tokens_of(info):
    """The tokens argument of _codesum_problem from an entry of
    _read_source_markers_batch: None (read again) when the batch did not
    answer for the file, else its codesum tokens ([] = none)."""
    if not info or info.get("unread"):
        return None
    return list(info.get("codesum") or ())


def _codesum_refusal(g, jxl_path, tokens=None):
    """The reason a JXL must not be decoded, used as proof or replaced, or
    None: its record is "bad" or "unread" (_codesum_problem). "none" is None
    (decision D-1b)."""
    state, why = _codesum_problem(g, jxl_path, tokens)
    return why if state in ("bad", "unread") else None


def _own_codesum_problem(g, jxl_path):
    """None when a JXL this run has just finished writing carries the
    integrity record of its codestream ("ok"), else why not: read back after
    its last mutation (box reorder, thumbnail): the file's error."""
    state, why = _codesum_problem(g, jxl_path, count=False)
    if state == "ok":
        return None
    if state == "none":
        return "the new JXL does not carry its integrity record (jxlphoto-codesum)"
    return f"the new JXL fails its own integrity record: {why}"


def _cjxl_whole_image(distance, effort, buffering=None):
    """True when cjxl encodes the whole image at once instead of streaming
    (libjxl 0.12 with buffering left to the encoder: effort 10+, effort 8-9
    above distance 0.5, effort 7 from distance 3; --buffering 0 always,
    1-3 never)."""
    if buffering is not None:
        return buffering == 0
    return (effort >= 10 or (effort in (8, 9) and distance > 0.5)
            or (effort == 7 and distance >= 3))


def _cjxl_threads_for(concurrent):
    """cjxl's --num_threads when `concurrent` encodes run at once (Fable's
    sweep V1, 2026-11-22). Each cjxl starts one thread per logical core, so 8
    to 16 of them were hundreds of threads on 32: max(4, 2 x cores /
    concurrent) made the same files 6-13 % faster (40 varied exports and 8 of
    45 MP, 8 and 16 workers; the files byte for byte the same — lossy and
    lossless, --buffering 0 too, 16-bit RGB and 8-bit gray). None — cjxl's
    own, every core — for a single encode or when that is every core anyway."""
    try:
        concurrent = int(concurrent or 0)
    except (TypeError, ValueError):
        return None
    if concurrent <= 1:
        return None
    cores = os.cpu_count() or 1
    n = max(4, (2 * cores) // concurrent)
    return None if n >= cores else n


def _cjxl_threads_flag(g):
    """The run's --num_threads for its full-size encodes (g._CJXL_THREADS,
    set while the script's pool runs; _cjxl_threads_for), else nothing."""
    n = g._CJXL_THREADS
    return [f"--num_threads={n}"] if n else []


@contextlib.contextmanager
def _cjxl_threads_while(g, concurrent):
    """g._CJXL_THREADS for `concurrent` encodes at once while the block runs
    (the script's pool), back to None after it however it ends — no run, and
    no --serve job, inherits another's."""
    g._CJXL_THREADS = _cjxl_threads_for(concurrent)
    try:
        yield
    finally:
        g._CJXL_THREADS = None


def _cjxl_bytes_per_pixel(distance, effort, buffering=None, modular=False):
    """Estimated peak bytes per pixel of one cjxl process."""
    if modular and distance > 0:
        return _MODULAR_LOSSY_BYTES_PER_PIXEL
    if _cjxl_whole_image(distance, effort, buffering):
        return (_WHOLE_IMAGE_E8_BYTES_PER_PIXEL if effort >= 8
                else _WHOLE_IMAGE_E7_BYTES_PER_PIXEL)
    return _STREAMING_BYTES_PER_PIXEL


# === ICC and PNG ===

ICC_PROFILE_PREFIX = "jxlphoto-iccprofile:"
# The names every script writes these two marks under (the encoder's
# DEPTH_XMP_PREFIX, the scripts' DERIVED_XMP_PREFIX), for
# _read_source_markers_batch.
DEPTH_MARK_PREFIX = "jxlphoto-depth:"
DERIVED_MARK_PREFIX = "jxlphoto-derived:"
# Round 123 (U-16, the owner's decision D-4): a PNG's chunks a JXL has no
# place for, one token per chunk (`jxlphoto-pngchunk:<type>:<base64>`), and
# the PNG's chunk types (`jxlphoto-pngchunks:d<bits>c<colour type>:<types>`):
# written by the transcoder's PNG -> JXL, read back by its PNG export.
PNGCHUNK_PREFIX = "jxlphoto-pngchunk:"
PNGCHUNKS_PREFIX = "jxlphoto-pngchunks:"

# A-026 (the owner's decision #17, 2.31.1-dev9): a thumbnail page the encoder
# left out of the JXL (a Capture One export's preview), recorded on the TIFF's
# main page as "jxlphoto-droppedpage:<index>:<W>x<H>:<bits>:<samples>:
# <SubfileType>" so the decoder rebuilds a page of that size and role from the
# main image (not the original's bytes: nothing of it is kept). Never
# "jxlphoto-thumb...": that prefix says "this JXL IS a thumbnail page".
DROPPEDPAGE_PREFIX = "jxlphoto-droppedpage:"

# Round 118 (the owner's decision D-6): a page after the first that has no
# ExifIFD (or no GPS IFD) of its own gets page 0's in its JXL's EXIF block, so
# a page alone still shows its date and camera; this flag on that page's JXL
# says so, like jxlphoto-icc:inherited for the profile. A page-level fact:
# never carried into a TIFF, another master or a derivative.
EXIF_INHERITED_FLAG = "jxlphoto-exif:inherited"


def _carried_icc(creator, tokens):
    """The original ICC profile a toolkit JXL carries in XMP, or None: the
    jxlphoto-iccprofile token in dc:Relation first, else the ICC:<base64>
    segment of CreatorTool (where JXLs written up to v2.18.x keep it). Same
    validation for both: strict base64, >= 128 bytes, 'acsp' at offset 36.
    """
    for token in tokens or ():
        token = str(token).strip()
        if not token.startswith(ICC_PROFILE_PREFIX):
            continue
        try:
            data = base64.b64decode(token[len(ICC_PROFILE_PREFIX):], validate=True)
        except Exception:
            continue
        if len(data) >= 128 and data[36:40] == b"acsp":
            return data
    return _xmp_icc_from_creator_tool(creator)


def _xmp_icc_from_creator_tool(text: str):
    """The encoder's ICC:<base64> segment of CreatorTool, validated — the same
    rules as jxl_tiff_decoder.extract_icc_from_xmp (split on '|', 'ICC:'
    prefix, strict base64, >= 128 bytes, 'acsp' at 36)."""
    for segment in (text or "").split("|"):
        segment = segment.strip()
        if not segment.startswith("ICC:"):
            continue
        try:
            data = base64.b64decode(segment[4:].strip(), validate=True)
        except Exception:
            continue
        if len(data) >= 128 and data[36:40] == b"acsp":
            return data
    return None


def _icc_a2b_only(icc) -> bool:
    """Can this ICC profile NOT be a faithful conversion TARGET?

    True for a profile with A2B tables and no B2A — an input (scanner)
    profile such as the film scanner's SFprofT. It is a fine SOURCE (A2B0
    takes its pixels to the PCS), but converting INTO it makes LittleCMS fall
    back to the matrix/TRC, which is not the inverse of A2B0: a real scan came
    back at 27 dB instead of ~49. A profile with B2A tables, or a plain
    matrix/TRC one, is invertible. Unparsable -> False (no claim made).
    """
    try:
        if not icc or len(icc) < 132:
            return False
        n = struct.unpack(">I", bytes(icc[128:132]))[0]
        if n > 1000 or len(icc) < 132 + 12 * n:
            return False
        sigs = {bytes(icc[132 + 12 * i:136 + 12 * i]) for i in range(n)}
    except Exception:
        return False
    has_a2b = bool(sigs & {b"A2B0", b"A2B1", b"A2B2"})
    has_b2a = bool(sigs & {b"B2A0", b"B2A1", b"B2A2"})
    return has_a2b and not has_b2a


def _djxl_icc_args(tmp_dir: Path) -> tuple:
    """(extra djxl args, out_icc_path, orig_icc_path) that make ONE djxl call
    also report which colour space it decoded to and what the file's own is."""
    out_icc = Path(tmp_dir) / "djxl_out.icc"
    orig_icc = Path(tmp_dir) / "djxl_orig.icc"
    for p in (out_icc, orig_icc):
        try:
            p.unlink()
        except OSError:
            pass
    return ([f"--icc_out={out_icc}", f"--orig_icc_out={orig_icc}"], out_icc, orig_icc)


def _icc_profile_token(icc_bytes: bytes) -> str:
    """The dc:Relation token that carries an ICC profile byte for byte.
    """
    return ICC_PROFILE_PREFIX + base64.b64encode(icc_bytes).decode("ascii")


# The creation date (year, month, day, hour, minute, second) written into the
# sRGB profile the toolkit generates (_generated_srgb_icc).
_GENERATED_ICC_DATE = (2026, 11, 13, 0, 0, 0)


def _generated_srgb_icc() -> bytes:
    """Pillow's (littleCMS's) built-in sRGB profile with a FIXED creation
    date. Generated as it is, it carries the moment it was made in its header
    (bytes 24-35), so two identical derivatives made on different days
    differed in their jxlphoto-iccprofile token. The profile ID (bytes 84-99)
    covers the date: littleCMS leaves it zero (not computed); should it ever
    be set, it is computed again for the new date (ICC.1 7.2.18: MD5 of the
    profile with flags, rendering intent and ID zeroed). ImportError when
    Pillow is missing: the caller says what needs it."""
    from PIL import ImageCms
    raw = bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    raw[24:36] = struct.pack(">6H", *_GENERATED_ICC_DATE)
    if any(raw[84:100]):
        h = bytearray(raw)
        h[44:48] = bytes(4)
        h[64:68] = bytes(4)
        h[84:100] = bytes(16)
        raw[84:100] = hashlib.md5(bytes(h)).digest()
    return bytes(raw)


def _png_stream(png):
    """A binary stream of the PNG `png`: a path, opened, or the PNG itself
    (bytes held in memory: the recompressor's derivative PNG, v2.31.0)."""
    if isinstance(png, (bytes, bytearray, memoryview)):
        import io
        return io.BytesIO(png)
    return open(png, "rb")


def _png_name(png) -> str:
    return "<in memory>" if isinstance(png, (bytes, bytearray, memoryview)) else Path(png).name


def _png_without_colour_chunks(src: Path, dst: Path = None):
    """Copy a PNG dropping iCCP/sRGB/gAMA/cHRM/cICP: cjxl then reads the
    pixels as sRGB and keeps their numbers — the encoder's "skip" layout,
    with the real profile carried in XMP (the jxlphoto-iccprofile token).
    `src` may be the PNG's bytes; without `dst` the copy is returned as bytes
    (the derivative PNG held in memory, v2.31.0). With `dst` the copy goes to
    that file block by block (the encoder's retry without the iCCP, A-064:
    no second copy of a page in memory)."""
    import io
    drop = {b"iCCP", b"sRGB", b"gAMA", b"cHRM", b"cICP"}
    with _png_stream(src) as fi, (io.BytesIO() if dst is None else open(dst, "wb")) as fo:
        sig = fi.read(8)
        if sig != b"\x89PNG\r\n\x1a\n":
            raise RuntimeError(f"not a PNG: {_png_name(src)}")
        fo.write(sig)
        while True:
            head = fi.read(8)
            if len(head) < 8:
                break
            n = struct.unpack(">I", head[:4])[0]
            t = head[4:8]
            if t in drop:
                fi.seek(n + 4, 1)
                continue
            fo.write(head)
            remaining = n + 4
            while remaining:
                block = fi.read(min(remaining, 1 << 20))
                if not block:
                    raise RuntimeError(f"truncated PNG: {_png_name(src)}")
                fo.write(block)
                remaining -= len(block)
            if t == b"IEND":
                break
        if dst is None:
            return fo.getvalue()
    return None


def _png_iccp(png_path: Path):
    """The ICC profile in a PNG's iCCP chunk (decompressed), or None. Reads
    chunk headers only up to the first IDAT. `png_path` may be the PNG's
    bytes."""
    import zlib
    try:
        with _png_stream(png_path) as f:
            if f.read(8) != b"\x89PNG\r\n\x1a\n":
                return None
            while True:
                head = f.read(8)
                if len(head) < 8:
                    return None
                n = struct.unpack(">I", head[:4])[0]
                t = head[4:8]
                if t == b"IDAT":
                    return None
                if t == b"iCCP":
                    data = f.read(n)
                    sep = data.index(b"\x00")
                    return zlib.decompress(data[sep + 2:])
                f.seek(n + 4, 1)
    except Exception:
        return None


def _png_has_alpha(png_path: Path) -> bool:
    """True when the PNG djxl just wrote has an alpha channel (colour type 4
    or 6). Only the 26-byte signature + IHDR is read."""
    try:
        with open(png_path, "rb") as f:
            head = f.read(26)
    except OSError:
        return False
    if len(head) < 26 or head[:8] != b"\x89PNG\r\n\x1a\n":
        return False
    return head[25] in (4, 6)          # 4 = grey + alpha, 6 = RGBA


def _png_is_grayscale(png_path: Path) -> bool:
    """True when the PNG djxl just wrote is single-channel (colour type 0 or 4).

    Only the 26-byte signature + IHDR is read: this runs per file, and the
    decoded intermediate of a 93 MP scan is hundreds of MB.
    """
    try:
        with open(png_path, "rb") as f:
            head = f.read(26)
    except OSError:
        return False
    if len(head) < 26 or head[:8] != b"\x89PNG\r\n\x1a\n":
        return False
    return head[25] in (0, 4)          # 0 = grey, 4 = grey + alpha


def _png_chunk_types(png_path: Path) -> list:
    """Chunk types before the first IDAT (iCCP/sRGB must precede it per the PNG
    spec) — reads a few KB, not the whole 16-bit intermediate. `png_path` may
    be the PNG's bytes."""
    types = []
    with _png_stream(png_path) as f:
        if f.read(8) != b"\x89PNG\r\n\x1a\n":
            raise RuntimeError(f"not a PNG: {_png_name(png_path)}")
        while True:
            head = f.read(8)
            if len(head) < 8:
                break
            n = struct.unpack(">I", head[:4])[0]
            t = head[4:8].decode("latin-1")
            if t == "IDAT":
                break
            types.append(t)
            f.seek(n + 4, 1)                         # data + CRC
    return types


def _png_size(png_path: Path):
    """(width, height) from the IHDR of a PNG djxl just wrote."""
    with open(png_path, "rb") as f:
        head = f.read(24)
    if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        raise RuntimeError(f"not a PNG: {png_path}")
    return struct.unpack(">II", head[16:24])


def _decoded_in_original_space(out_icc: Path, orig_icc: Path):
    """True when djxl returned the pixels in the file's own colour space
    (native colour, lossless, or an encoder 'skip' file): pasting/assigning
    that profile is correct. False for a LOSSY file carrying an ICC blob:
    djxl then returns LINEAR sRGB and the pixels must be CONVERTED, from a
    float decode. None when djxl did not write the profiles: nothing then
    proves the pixels kept the file's own colour space, and pasting the
    original ICC on a lossy ICC-blob decode is exactly the linear-sRGB trap
    (round 43, D-5) — the decoder fails CLOSED on it."""
    try:
        a, b = out_icc.read_bytes(), orig_icc.read_bytes()
    except OSError:
        return None
    return a == b


# === Paths and folder names ===

# The modes that COLLAPSE folder structure (2/4/5/6/7) drop the source's folder
# from the output path, so two sources in different folders resolve to the same
# output. _abort_on_duplicate_outputs catches that inside one run; only a
# recorded marker catches it ACROSS runs — and with --delete-source the second
# run would otherwise overwrite the first archive and delete both originals.
_COLLAPSING_MODES = frozenset({2, 4, 5, 6, 7})

# cjxl and djxl fail on a path of 260 characters or more ("Could not write
# jxl file", "couldn't load") even with Windows long paths enabled; given the
# extended-length prefix \\?\ they read and write it, Japanese included
# (measured with libjxl 0.12 on a 320-character path, 2026-10-22). A temp
# written beside the output adds ~50 characters to the source path, and 1459
# files of the owner's library reach the limit that way. exiftool handles long
# paths itself, and ImageMagick only ever sees short temp paths, so only the
# two codecs get it.
_LONG_PATH_THRESHOLD = 240


def _abort_on_duplicate_outputs(g, pairs):
    """Abort the run if two outputs map to the same destination file.

    Modes 6/7 drop the first subfolder level under EXPORT_MARKER, so same-named
    files in different recipe subfolders would silently overwrite each other
    (and with mode 8 + delete, a single validated output could justify deleting
    several distinct sources). Better to stop loudly than to lose data.

    pairs: list of (source_path, dest_path) tuples. Each child sees only its own
    run: a clash between two manifest entries is the wrapper's to catch.
    """
    from collections import Counter, defaultdict
    _refuse_into_aside(g, pairs)
    norm = {}
    by_dest = defaultdict(list)
    for src, dst in pairs:
        norm.setdefault(os.path.normcase(str(dst)), str(dst))
        by_dest[os.path.normcase(str(dst))].append(str(src))
    counts = Counter(os.path.normcase(str(d)) for _, d in pairs)
    dupes = sorted(norm[d] for d, c in counts.items() if c > 1)
    if dupes:
        for d in dupes[:10]:
            srcs = by_dest[os.path.normcase(d)]
            g.logger.error(f"Duplicate output destination: {d}")
            for s in srcs[:4]:
                g.logger.error(f"    <- from: {s}")
            if len(srcs) > 4:
                g.logger.error(f"    <- ... and {len(srcs) - 4} more source(s)")
        if len(dupes) > 10:
            g.logger.error(f"... and {len(dupes) - 10} more")
        g.logger.error("Aborting: multiple inputs map to the same output file. "
                       "Rename inputs, or pick a mode that keeps the folders (3 or 8). Do not split "
                       "the run into the same folder: the second photo finds the name taken.")
        g.logger.error("  Hint: marker-anchored modes (6/7) drop ONE folder level under the marker, "
                       "so nested marker folders (X/X/photo.tif and X/photo.tif) and same-named files "
                       "in sibling recipe folders both collapse onto the same .jxl name.")
        sys.exit(2)


def _long_codec_paths(cmd):
    """`cmd` with every long absolute path argument of cjxl/djxl/jxlinfo given the
    Windows extended-length prefix (Windows only; otherwise unchanged)."""
    if os.name != "nt" or not cmd:
        return cmd
    exe = os.path.basename(str(cmd[0])).lower()
    if not exe.startswith(("cjxl", "djxl", "jxlinfo")):
        return cmd
    out = [cmd[0]]
    for a in cmd[1:]:
        s = str(a) if isinstance(a, (str, os.PathLike)) else None
        if s is not None and s.startswith("--") and "=" in s:
            # The value of an option that names a file (--icc_out=<path>,
            # --orig_icc_out=<path>): prefixed like a positional when it is
            # an ABSOLUTE path that long (A-096, 2.31.1-dev12: with a temp
            # folder of 233-260 characters every decode that asked for the
            # profile failed "Could not open ... for writing"). A relative
            # value is never taken for a path here.
            opt, _eq, val = s.partition("=")
            if (os.path.isabs(val) and not val.startswith("\\\\?\\")
                    and len(os.path.abspath(val)) >= _LONG_PATH_THRESHOLD):
                val = os.path.abspath(val)
                out.append(opt + "=" + ("\\\\?\\UNC\\" + val[2:] if val.startswith("\\\\")
                                        else "\\\\?\\" + val))
                continue
            out.append(a)
            continue
        if s is None or s.startswith("-") or s.startswith("\\\\?\\"):
            out.append(a)
            continue
        if not os.path.isabs(s):
            # A relative path is long by its ABSOLUTE form (#575: an input
            # given relative to a deep working folder). Only a token that
            # looks like a path counts: a separator or an extension, no '='
            # and not a number — option values (-d 0.1, --effort 7,
            # -x strip=xmp) are never paths (261104 review, M1).
            looks_like_path = (
                "=" not in s
                and (os.sep in s or (os.altsep and os.altsep in s)
                     or bool(os.path.splitext(s)[1])))
            try:
                float(s)
                looks_like_path = False
            except ValueError:
                pass
            if not looks_like_path:
                out.append(a)
                continue
        s = os.path.abspath(s)
        if len(s) < _LONG_PATH_THRESHOLD:
            out.append(a)
            continue
        out.append("\\\\?\\UNC\\" + s[2:] if s.startswith("\\\\") else "\\\\?\\" + s)
    return out


def _magick_out_path(path) -> str:
    """`path` as an ImageMagick OUTPUT operand. ImageMagick formats the name
    it writes like printf does (%d, %o, %x: the scene number), so a folder
    named "100%off" became "1000ff" and the write failed with "No such file
    or directory" (#647). A doubled percent sign is a literal one. Inputs are
    not formatted and must not be escaped."""
    return str(path).replace("%", "%%")


def _ansi_encodable(text) -> bool:
    """Whether a program that reads its command line in the ANSI code page
    gets `text` intact. Always True off Windows and with the UTF-8 code page."""
    if os.name != "nt":
        return True
    try:
        import ctypes
        acp = ctypes.windll.kernel32.GetACP()
    except Exception:
        return True
    if acp == 65001:
        return True
    try:
        str(text).encode(f"cp{acp}")
    except (UnicodeEncodeError, LookupError):
        return False
    return True


def _exclude_names(value) -> tuple:
    """The folder names, lower-cased, of --exclude-folders ("a;b") or of the
    setting EXCLUDE_FOLDERS (a tuple or list of names; a text with ';' does too,
    alone or in the tuple: `("_EXPORT")` without its comma is one). ValueError with the words for
    a path or anything else that is no name."""
    if value is None:
        return ()
    names = value.split(";") if isinstance(value, str) else value
    if not isinstance(names, (tuple, list, set, frozenset)) or any(
            not isinstance(n, str) for n in names):
        raise ValueError(f"takes folder NAMES, as (\"_EXPORT\", \"temp\"): {value!r}")
    names = [n.strip() for text in names for n in text.split(";") if n.strip()]
    for n in names:
        if "\\" in n or "/" in n:
            raise ValueError(f"takes folder NAMES, not paths: {n!r} (use a ';'-separated list of "
                             f"bare names, e.g. --exclude-folders \"_EXPORT;temp\")")
    return tuple(n.lower() for n in names)


def _run_exclude_names(g, parser, args) -> tuple:
    """This run's: the flag when it was given (given empty = none), else the
    script's setting. One that is not made of names ends the run (exit 2)."""
    said = args.exclude_folders
    try:
        return _exclude_names(g.EXCLUDE_FOLDERS if said is None else said)
    except ValueError as e:
        parser.error(f"{'EXCLUDE_FOLDERS' if said is None else '--exclude-folders'} {e}")


def _path_excluded_below_root(file_path: Path, root, names) -> bool:
    """True when any folder segment of file_path BELOW root matches one
    of `names` (lower-cased). Relative to root, segment match,
    fail-closed."""
    if not names or root is None:
        return False
    try:
        rel = file_path.parent.relative_to(root)
    except ValueError:
        try:
            rel = file_path.parent.resolve().relative_to(root.resolve())
        except (ValueError, OSError):
            rel = file_path.parent  # fail closed, like _is_tool_output_path
    return any(seg.lower() in names for seg in rel.parts)


def _new_in(folder, prefix: str, suffix: str, make):
    """(what `make` returned, the path): a file or folder of this process's own
    in `folder`, under a name nothing had. Not tempfile's mkstemp and mkdtemp:
    in a folder that refuses writes they try again without end on Windows
    before Python 3.13 (#1143). OSError at once here."""
    for _ in range(100):
        path = os.path.join(str(folder), f"{prefix}{os.urandom(5).hex()}{suffix}")
        try:
            return make(path), path
        except FileExistsError:
            pass
    raise FileExistsError(f"no free name in {folder}")


def _new_file_in(folder, prefix: str, suffix: str) -> tuple:
    """(open descriptor, path) of a new file, as tempfile.mkstemp gives them."""
    flags = os.O_RDWR | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    return _new_in(folder, prefix, suffix, lambda p: os.open(p, flags, 0o600))


def _new_folder_in(folder, prefix: str, suffix: str = "") -> Path:
    """A new folder, as tempfile.mkdtemp makes it."""
    return Path(_new_in(folder, prefix, suffix, lambda p: os.mkdir(p, 0o700))[1])


def _takes_no_file(folder, folders=False):
    """Why no file (with `folders`: or no folder) can be made in `folder`, or
    None: a drive that is read-only, a folder without the right to write. One
    is made and removed."""
    try:
        fd, name = _new_file_in(folder, ".jxlphoto_", ".tmp")
        os.close(fd)
        os.unlink(name)
        if folders:
            os.rmdir(_new_folder_in(folder, ".jxlphoto_"))
    except OSError as e:
        return str(e)
    return None


def _work_dir_problem(path, label, dry_run, dry_run_uses_it=False):
    """Why a work folder (TEMP_DIR, staging) cannot be used, or None. A real
    run creates it. A DRY RUN creates nothing (a simulation that leaves new
    folders on disk is not a simulation): a path that exists but is not a
    folder is refused, and a folder the dry run itself writes into
    (dry_run_uses_it: TEMP_DIR holds the exiftool argfiles and the captured
    output of every planning read) must already exist, or every marker read
    fails and a good archive is refused as unreadable."""
    if path is None:
        return None
    p = Path(path)
    try:
        if dry_run:
            if p.exists() and not p.is_dir():
                return f"{label} is not a directory: {path}"
            if dry_run_uses_it and not p.is_dir():
                return (f"{label} does not exist: {path}. A dry run creates no "
                        f"folders: create it, or run without --dry-run (a real "
                        f"run creates it).")
            if not dry_run_uses_it:
                return None
        else:
            p.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        return f"{label} is not usable: {path} ({e})"
    # Asked here, once: in a folder that refuses writes, tempfile (Python 3.12
    # and older, Windows) tries again without end at the run's first temp.
    why = _takes_no_file(p, folders=dry_run_uses_it)
    return f"{label} is not usable, nothing can be made in it: {path} ({why})" if why else None


def _percent_temp_problem(temp_dir):
    """Why the run's temp folder cannot hold ExifTool's own files, or None.
    ExifTool reads a '%' in the name of a file it writes (-o) or reads a tag
    from (<=) as a format code (#550), and the toolkit keeps such files in
    the temp folder: the XMP block of a TIFF, the container of a '%' path,
    the decoder's block file. In a folder with a '%' some steps failed file by
    file and the encoder kept only the XMP fields ExifTool can write (it
    dropped SilverFast's LSI settings). Checked once, at the start of a run:
    the EFFECTIVE folder — TEMP_DIR, else the system's (TEMP/TMP, which
    photo-backup points at its work folder)."""
    folder = str(temp_dir) if temp_dir else tempfile.gettempdir()
    if "%" not in folder:
        return None
    return (f"the temp folder has a '%' in its path ({folder}): ExifTool reads a '%' in "
            f"a file name as a format code, so it cannot keep its files there. Set "
            f"TEMP_DIR at the top of the script (or the TEMP and TMP variables) to a "
            f"folder without '%'.")


def _work_dir_in_input_problem(input_path, *dirs):
    """Why a work folder of the run cannot be used with this input, or None
    (A-088, 2.31.1-dev11). `dirs`: (label, path) pairs — the staging folder
    (--staging or TEMP2_DIR) and TEMP_DIR, when set; the system's temp folder
    is not looked at. Inside the input tree, what a killed run leaves there
    (a staged output, a temp) is taken as a source by the next run. Only for
    an input FOLDER: a single file is never scanned. Checked once, at the
    start of a run (main(), right after the '%' check)."""
    try:
        if not input_path or not Path(input_path).is_dir():
            return None
        root = os.path.normcase(os.path.realpath(str(input_path))).rstrip("\\/")
    except (OSError, ValueError):
        return None
    for label, d in dirs:
        if not d:
            continue
        try:
            dr = os.path.normcase(os.path.realpath(str(d))).rstrip("\\/")
        except (OSError, ValueError):
            continue
        if dr == root or dr.startswith(root + os.sep):
            return (f"{label} ({d}) is inside the input folder ({input_path}): what a "
                    f"stopped run leaves there would be taken as a source by the next "
                    f"run. Pick a folder outside the input.")
    return None


# The length of TMP (TEMP when TMP is not set), in UTF-16 units as Windows
# counts them, from which a Windows process hangs when it starts a program.
_TEMP_ENV_HANG = 261


def _long_temp_problem(environ=None):
    """Why this process cannot start a program, or None. On Windows, a
    process whose TMP — its TEMP only when TMP is not set at all — is
    _TEMP_ENV_HANG characters long or longer hangs inside GetTempPathW, the
    call that hands out the temp folder, and starting a program makes that
    call: the first cjxl, djxl or ExifTool never starts and nothing shows
    (#689, found by photo-backup, which points TMP at its work folder;
    measured 2026-11-22 on build 26300 with cmd and djxl alike: 260 runs,
    261 hangs; counted in UTF-16 units, a trailing backslash included; a long
    TEMP is harmless while TMP is set, even empty — measured, review of rc4).
    Checked before the first program of a run, of a serve process and of the
    wizard. TEMP_DIR does not count: the toolkit never puts it in a child's
    environment."""
    if os.name != "nt":
        return None
    env = os.environ if environ is None else environ
    name = "TMP" if "TMP" in env else "TEMP"
    value = env.get(name) or ""
    units = len(value.encode("utf-16-le", "surrogatepass")) // 2
    if units < _TEMP_ENV_HANG:
        return None
    return (f"the {name} variable is {units} characters long ({value}): a Windows "
            f"process with a {name} of {_TEMP_ENV_HANG} characters or more hangs when it "
            f"starts a program, so cjxl, djxl and ExifTool would never finish. Point TMP "
            f"and TEMP to a shorter folder.")


# ImageMagick's own temp file names add up to ~27 characters to the folder it
# writes in; Windows' 260-character limit then fails ImageMagick (which gets
# no long-path prefix from the scripts) for a temp folder this long.
_MAGICK_TEMP_RISK_FROM = 233


def _warn_if_temp_path_long(g) -> None:
    """One WARNING at the start of a run (R8b's F3-3/p5, the owner's call: a
    warning, never a refusal) when the EFFECTIVE temp folder — TEMP_DIR, else
    the system's — is 233 to 260 characters long and ImageMagick is on the
    PATH: its files there can pass Windows' 260-character limit, and each file
    that needs ImageMagick then fails by itself (a thumbnail, a colour
    conversion); nothing is lost. 261 or more is _long_temp_problem's."""
    if os.name != "nt":
        return
    folder = str(g.TEMP_DIR) if g.TEMP_DIR else tempfile.gettempdir()
    units = len(folder.encode("utf-16-le", "surrogatepass")) // 2
    if not (_MAGICK_TEMP_RISK_FROM <= units < _TEMP_ENV_HANG) or shutil.which("magick") is None:
        return
    g.logger.warning(
        f"The temp folder is {units} characters long ({folder}): ImageMagick cannot open "
        f"files past Windows' 260-character limit, so a file that needs it (an Explorer "
        f"thumbnail, a colour conversion) may fail on its own while the rest goes on. "
        f"Point TEMP_DIR (or the TEMP and TMP variables) to a shorter folder.")


def _absolute_io(args) -> None:
    """The input and output positionals of a parsed command line made
    absolute in place, right after parse_args (A-066, A-060, 2.31.1-dev12):
    os.path.abspath, never resolve() — a junction or a subst drive stays as
    the user wrote it. Given relative, a name starting with '#', '-' or a
    space reached ExifTool as an argfile line it read as a comment or an
    option (and cjxl took '-name' for an option), and modes 6/7 found no
    export marker in a path that did not hold it. No mark changes: the
    location id is made from the absolute path already (_source_path_id),
    a split's group id from the resolved one."""
    for name in ("input", "output"):
        value = getattr(args, name, None)
        if value is None:
            continue
        absolute = os.path.abspath(str(value))
        setattr(args, name, Path(absolute) if isinstance(value, Path) else absolute)


def _source_path_id(src_path) -> str:
    """Stable id for a source's LOCATION. Free to compute."""
    return _norm_path_id(os.path.normcase(os.path.abspath(str(src_path))))


def _norm_path_id(norm) -> str:
    """_source_path_id of a path that is absolute and in normcase already."""
    return hashlib.sha256(norm.encode("utf-8", "surrogatepass")).hexdigest()[:16]


def _run_collapses_structure(mode, output_arg, source_root) -> bool:
    """Does THIS run drop the source's folder from the output path?

    _COLLAPSING_MODES holds the modes that always do. Mode 0 also does, but only
    when an output folder was given: every file then lands in that one folder,
    flat, exactly like mode 2 — so a second run over a DIFFERENT source folder
    writes the same names into it, and with --delete-source it overwrites the
    first archive after that archive's own source is already gone. Mode 0 is
    flat, so _abort_on_duplicate_outputs never sees this: the recorded marker is
    the only defence there is.

    Mode 0 IN PLACE (no output folder) is NOT collapsing and must not be treated
    as one: demanding a marker there would refuse existing archives that can
    never collide, which is the dead end #271 exists to avoid.
    """
    if mode in _COLLAPSING_MODES:
        return True
    if mode != 0 or not output_arg:
        return False
    try:
        return (os.path.normcase(os.path.abspath(str(output_arg)))
                != os.path.normcase(os.path.abspath(str(source_root))))
    except (OSError, ValueError):
        return True     # cannot tell -> assume it collapses (fail closed)


# === --keep-folders: mode 2 with the subfolders of the input ===

KEEP_FOLDERS_HELP = ("Mode 2 with an output folder: keep the subfolders of the input there "
                     "(<output>/<subfolder>/<name>) instead of writing every file into one "
                     "folder. The output folder lies outside the input. Not with a delete")


def _keep_folders_problem(mode, source, output, deletes):
    """Why a run with --keep-folders cannot start, or None. Asked by the four
    scripts and, before anything starts, by the wizard."""
    if mode != 2:
        return (f"--keep-folders is for mode 2 (one output folder); this is mode {mode}, which "
                f"has a layout of its own")
    if not output:
        return "--keep-folders needs an output folder"
    if deletes:
        return "--keep-folders never runs with a delete: drop one of the two"
    if os.path.isfile(str(source)):
        return None
    src, out = _real_key(source), _real_key(output)
    if _in_folder(src, out):
        return (f"--keep-folders needs an output folder that is not the input folder nor "
                f"one above it ({output}): its subfolders would mix with the originals")
    typed_src, typed_out = (os.path.normcase(_without_prefix(os.path.abspath(str(p))))
                            for p in (source, output))
    inside = _in_folder(out, src) or _in_folder(typed_out, typed_src)
    link = None if inside else _link_into(source, src, out)
    back = None if inside or link else _link_into(output, out, src)
    if not (inside or link or back):
        return None
    through = (f", which the input holds through {link}" if link else
               f", which leads back into the input through {back}" if back else "")
    near = Path(os.path.abspath(str(source)))
    example = f", for example {near.with_name(near.name + ' - converted')}" if near.name else ""
    return (f"--keep-folders needs an output folder outside the input folder, not {output}"
            f"{through}: choose one beside it{example}")


def _link_into(source, src: str, out: str):
    """The junction or symlink in the folder `source` through which a search
    of it comes to the output folder, or to a file in it; else None. `src`
    and `out`: their _real_key. The other way round, the one in the output
    folder through which an output would land in the input."""
    junction = 0xA0000003           # stat.IO_REPARSE_TAG_MOUNT_POINT, on Windows alone
    seen, folders = {src}, [str(source)]

    def is_link(e):
        return e.is_symlink() or os.name == "nt" and (
            e.stat(follow_symlinks=False).st_reparse_tag == junction)
    while folders:
        try:
            with os.scandir(folders.pop()) as it:
                entries = list(it)
        except OSError:
            continue                # the search can't read it either
        for e in entries:
            try:
                if is_link(e):
                    real = _real_key(e.path)
                    if _in_folder(out, real) or _in_folder(real, out):
                        return e.path
                    if real in seen:
                        continue
                    seen.add(real)
                if e.is_dir():
                    folders.append(e.path)
            except OSError:
                continue
    return None


def _real_key(path) -> str:
    """A file's or folder's real place as one spelling: a junction, a subst
    drive, a short name, the \\\\?\\ form or a share of this computer gives the
    same. Compare with _in_folder. What is not there yet is taken by the
    folder above it that is; a share elsewhere stays the share."""
    p = os.path.realpath(str(path))
    if os.name == "nt":
        p = _without_prefix(p)
        if p.startswith("\\\\"):
            local = _local_side_of_share(p)
            if local:
                p = _without_prefix(os.path.realpath(local))
    return os.path.normcase(p)


def _in_folder(key: str, folder: str) -> bool:
    """Is this _real_key the folder's, or one below it?"""
    return key == folder or key.startswith(folder.rstrip(os.sep) + os.sep)


def _without_prefix(p: str) -> str:
    if p.startswith("\\\\?\\UNC\\"):
        return "\\\\" + p[8:]
    return p[4:] if p.startswith("\\\\?\\") and p[5:6] == ":" else p


def _shared_folder(name: str):
    """The folder this computer shares under that name, or None (cannot tell
    included). X$ is a drive; the others stand in the registry."""
    if re.fullmatch(r"[A-Za-z]\$", name):
        return name[0] + ":\\"
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SYSTEM\CurrentControlSet\Services\LanmanServer\Shares") as k:
            for line in winreg.QueryValueEx(k, name)[0]:
                if line[:5].lower() == "path=":
                    return line[5:]
    except (OSError, ImportError, TypeError):
        pass
    return None


def _local_side_of_share(p: str):
    """The local path of \\\\host\\share\\..., only when both lead to one folder
    (volume and file id of the deepest part that is there): another computer
    may share a drive under the same name. Else None."""
    parts = [x for x in p[2:].split("\\") if x]
    root = _shared_folder(parts[1]) if len(parts) > 1 else None
    if not root:
        return None
    share, rest = "\\\\" + "\\".join(parts[:2]) + "\\", parts[2:]
    for n in range(len(rest), -1, -1):
        try:
            there = os.stat(os.path.join(share, *rest[:n]))
        except OSError:
            continue
        try:
            here = os.stat(os.path.join(root, *rest[:n]))
        except OSError:
            return None
        return (os.path.join(root, *rest) if there.st_ino and os.path.samestat(there, here)
                else None)
    return None


def _kept_root(src: Path, args, single_file: bool = False) -> Path:
    """The folder mode 2 writes src's output into: the output folder and,
    with --keep-folders, src's own subfolder of the input below it."""
    if single_file or not getattr(args, "keep_folders", False):
        return args.output
    return args.output / src.parent.relative_to(args.input)


# Backport of Path.is_relative_to for Python < 3.9
def _is_relative_to(path: Path, anchor: Path) -> bool:
    """Backport of Path.is_relative_to for Python < 3.9."""
    try:
        path.relative_to(anchor)
        return True
    except ValueError:
        return False


def _marker_matches(part_lower: str, marker_lower: str) -> bool:
    """Folder-name part matches the export marker.

    Matches start/end with the marker (e.g. _EXPORT, _Export_2024, My_EXPORT)
    and, for underscore-wrapped markers, also the bare word — so the default
    '_EXPORT' also detects 'Export_Lightroom' and 'Lightroom_Export', as the
    documentation promises.
    """
    # startswith needs a token boundary after the marker, otherwise '_EXPORTS'
    # (a backup folder, different thing) would match the '_EXPORT' marker.
    # endswith is inherently safe: the marker's own leading underscore anchors it.
    if not marker_lower:
        # An empty marker matches nothing: without this, endswith("") is True
        # and marker_lower[0] raises IndexError. Fail closed — a run without a
        # marker must not silently treat every folder as an anchor.
        return False
    if part_lower.startswith(marker_lower):
        rest = part_lower[len(marker_lower):]
        if not rest or rest[0] in '_- ':
            return True
    if part_lower.endswith(marker_lower):
        s = len(part_lower) - len(marker_lower)
        # endswith also needs a left anchor: either the marker brings its own
        # (a leading underscore, as in the default '_EXPORT') or the name
        # must boundary it — otherwise marker 'EXPORT' would match 'ReExport'.
        if s == 0 or marker_lower[0] in '_- ' or part_lower[s - 1] in '_- ':
            return True
    bare = marker_lower.strip('_')
    if not bare or bare == marker_lower:
        return False
    # The bare word must be a complete TOKEN at the START or END of the name
    # (bounded by _, -, space, or the string edges). This keeps the documented
    # cases (Export_Lightroom, Lightroom_Export, My_EXPORT) while rejecting
    # 'exports', 'EXPORTED_RAWS', 'reexport' — and mid-name tokens like
    # 'backup_export_old'.
    if part_lower.startswith(bare):
        e = len(bare)
        if e == len(part_lower) or part_lower[e] in '_- ':
            return True
    if part_lower.endswith(bare):
        s = len(part_lower) - len(bare)
        if s == 0 or part_lower[s - 1] in '_- ':
            return True
    return False


def _replace_suffix_token(name: str, suffix_from: str, suffix_to: str) -> str:
    """Replace the FIRST occurrence of suffix_from in a folder name, but only
    when it is a complete token (bounded by _, -, space, or string edges) —
    otherwise 'MyJXLArchive' would become 'MyTIFFArchive'. No token match
    returns the name unchanged (caller applies the append fallback).
    """
    import re as _re
    pat = _re.compile(
        _re.escape(suffix_from) + r'(?=$|[_\- ])', _re.IGNORECASE)
    # A non-token match must NOT stop the search: in 'MyTIFF_TIFF' the
    # embedded 'TIFF' fails the left-boundary test, but the trailing '_TIFF'
    # is a valid token and gets replaced.
    for m in pat.finditer(name):
        if m.start() == 0 or name[m.start() - 1] in '_- ':
            return name[:m.start()] + suffix_to + name[m.end():]
    return name


def _argfile_safe(value) -> str:
    """Sanitize a value for inclusion in an exiftool argfile (-@).

    Argfiles are parsed one argument per line, so embedded newlines in XMP
    text (multi-line captions, etc.) would split one argument into several
    bogus ones. Collapse all CR/LF runs into a single space.
    """
    return re.sub(r"[\r\n]+", " ", str(value))


# Lines libjxl's cjxl/djxl print on stderr that never say why a run failed:
# the version banner ("JPEG XL encoder v0.13.0 5a7da83 [_AVX2_,SSE4,SSE2]
# {Clang 22.1.3}"), the note about the JPEG default, the progress and the
# speed lines (cjxl/djxl 0.13, 2026-11-22).
_STDERR_NOISE = re.compile(
    r"^(?:JPEG XL (?:en|de)coder v"
    r"|Note: Implicit-default for JPEG is lossless-transcoding"
    r"|Encoding \["
    r"|Compressed to "
    r"|Decoded to pixels\."
    r"|Reconstructed to JPEG\."
    r"|\d+ x \d+, [\d.]+ MP/s)")
# How long the reason in an error message may be (the serve answer's `error`
# holds up to _SERVE_ERROR_MAX, photo-backup shows 600).
_STDERR_LIMIT = 400


def _cut_middle(text: str, size: int) -> str:
    """`text` in at most `size` characters: its start (what failed) and its
    end (why) around " ... " — an ImageMagick line names the file in the
    middle and the cause at the end."""
    if len(text) <= size:
        return text
    if size < 7:            # no room for " ... " and both ends
        return text[:max(size, 0)]
    keep = size - 5
    head = (keep * 3) // 5
    return text[:head] + " ... " + text[len(text) - (keep - head):]


def _stderr_tail(stderr, limit=_STDERR_LIMIT):
    """What a tool said about why it failed, on ONE line, for an error
    message: the lines of its stderr (or of whatever text is given) that say
    something — not cjxl/djxl's banner, progress or speed (_STDERR_NOISE) —
    whole, joined by " | ", the LAST ones, as many as fit in `limit`
    characters. A line that does not fit whole keeps its start and its end
    (_cut_middle): the last line always, an earlier one when at least
    80 characters are left for it. Only noise: the noise, rather than nothing.

    Why: the old tail was the last 200 characters with the line breaks kept.
    cjxl prints its banner and an "Encoding [...]" line first and the cause
    after them, so the cut fell inside a line — "cjxl:  be created. Possibly
    there is too much tail data." — or inside the banner, with the cause on
    the next lines of the log, which carry no time and do not start with
    ERROR (photo-backup reads the lines that do). The head is the wrong end
    as well: it filled the [:200] slice before that — 97 of the 314 errors of
    the 2026-10-04 run were logged without the line that said what failed."""
    if isinstance(stderr, bytes):
        stderr = stderr.decode(errors="replace")
    lines = [ln.strip() for ln in (stderr or "").splitlines()]
    lines = [ln for ln in lines if ln]
    said = [ln for ln in lines if not _STDERR_NOISE.match(ln)] or lines
    picked, size = [], 0
    for ln in reversed(said):
        sep = 3 if picked else 0
        if size + sep + len(ln) <= limit:
            picked.append(ln)
            size += sep + len(ln)
            continue
        room = limit - size - sep
        if not picked or room >= 80:
            picked.append(_cut_middle(ln, room if picked else limit))
        break
    return " | ".join(reversed(picked))


# === Encode record and lineage ===

# dc:Relation token naming what the FIRST master of this photo was made from:
# tiff8 / tiff16 (encoder), jpeg / png8 / png16 / png (transcoder, pixel
# re-encode), jpeg (recompressor re-encoding a jbrd JXL), jxl-lossy /
# jxl-lossless (recompressor, a JXL no toolkit script wrote, as jxlinfo reads
# its header; plain `jxl` when jxlinfo could not tell, and in files written by
# v2.10.0). Written once by the script that first touches a clean input, then
# carried forward unchanged — absent means unknown, never guessed. The only
# reader is the recompressor's --on-regeneration guard (_hidden_generations).
ORIGIN_PREFIX = "jxlphoto-origin:"

# A distance as the records hold it. Since 2.31.1-dev10 every writer stores it
# in fixed notation (_fixed_distance); the exponent form is still READ (A-039:
# `--distance 0.00001` wrote "cjxl d=1e-05", which no reader parsed, and the
# master's generation was missing from its lineage).
_DISTANCE_NUM = r"[0-9.]+(?:e-?\d+)?"

_ENCODE_TAG_RE = re.compile(r"cjxl\s+d=(" + _DISTANCE_NUM + r")\s+e=(\d+)")

# The stored generation token, read ONLY as a complete " | "-delimited segment
# (or bounded by the field's start/end): "Project gen=3 phase 2" is running
# text, not a token, and must never be read as one.
_GEN_TAG_RE = re.compile(r"(?:^|\|)\s*gen=(\d+)\s*(?=\||$)")

# The whole machine block as ONE unit: an optional gen= lead segment followed
# by the contiguous cjxl d=/e= chain. The block only starts at a segment
# boundary ((?:^|\|)), so it never bites into a caption's running text; and
# matching only the first cjxl entry would leave an orphaned gen= and a
# partial chain behind. Legacy fields (a chain with no gen=) are the normal
# case and match in full.
# It also ENDS at a segment boundary (A-046): "cjxl d=1 e=7 was my export
# setting" is the user's text, kept byte for byte — it used to be cut down to
# "was my export setting" and counted as a generation.
_MACHINE_BLOCK_RE = re.compile(
    r"(?:^|\|)\s*"
    r"(?:gen=\d+\s*\|\s*)?"
    r"cjxl\s+d=" + _DISTANCE_NUM + r"\s+e=\d+"
    r"(?:\s*\|\s*cjxl\s+d=" + _DISTANCE_NUM + r"\s+e=\d+)*"
    r"(?=\s*(?:\||$))"
)

# The History entry a deliberate "--encode-tag off" writes: a reader that meets
# it before any record stops there (the lineage was discarded on purpose, an
# older entry's record must not come back).
_NO_RECORD_SEGMENT = "no encode record"

_TOOLKIT_MARKER_NAMESPACE = "jxlphoto-"


def _json_text(stdout):
    """exiftool's `-j` answer with every value kept as TEXT (A-040): a number
    stays the string exiftool printed ("1.50", "1e3", not 1.5 / 1000.0), and
    a JSON true/false/null comes back as that word in lower case
    (_json_word). For the readers that write the values back (dc:Relation):
    a value read as a Python float or bool was written back changed."""
    return json.loads(stdout, parse_float=str, parse_int=str)


def _json_word(v) -> str:
    """One value of a _json_text answer as the text it was: a JSON literal
    (true, false, null) as its word, anything else str()."""
    if v is True:
        return "true"
    if v is False:
        return "false"
    if v is None:
        return "null"
    return str(v)


def _fixed_distance(d) -> str:
    """A distance as a record entry stores it: its own text ("0.1", "1.0",
    "0.10" stay as they are), never an exponent (A-039: str(1e-05) is
    "1e-05", which the readers did not take before 2.31.1-dev10). An entry
    read from an older file in that form is rewritten in fixed notation when
    the chain is written again; anything that is not a number is returned as
    it came."""
    s = str(d)
    if "e" not in s.lower():
        return s
    try:
        return format(Decimal(s), "f")
    except (InvalidOperation, ValueError):
        return s


def _append_encode_entry(text: str, new_d, new_e):
    """(new_text, stored, counted_before, orphans): append "cjxl d=new_d
    e=new_e" to the field's chain and rewrite the gen= token at the head of
    the machine block.

    Append-only is the design: the chain is the lineage history, and
    replacing it would erase the generation count that --on-regeneration
    guards. The user's own text (a caption) stays FIRST — dc:Description is
    visible in Windows Properties and machine output must not push a caption
    behind it. gen is reconciled over the final chain (never incremented):
    a wrong value self-corrects on the next pass. `stored`/`counted_before`
    are returned so the caller can log a divergence (once per run); `orphans`
    comes from _strip_encode_params.

    Chain entries are read back from the MACHINE BLOCKS only: a caption that
    merely contains "cjxl d=1 e=7" is user text and is not absorbed into the
    chain (and not counted as a generation).
    """
    s = str(text)
    _gen_old, stored, counted = _reconcile_gen(s)
    user, orphans = _strip_encode_params(s)
    entries = []
    for block in _MACHINE_BLOCK_RE.findall(s):
        entries.extend(f"cjxl d={_fixed_distance(d)} e={e}"
                       for d, e in _ENCODE_TAG_RE.findall(block))
    entries.append(f"cjxl d={_fixed_distance(new_d)} e={new_e}")
    counted_new = counted
    try:
        if float(new_d) > 0:
            counted_new += 1
    except (TypeError, ValueError):
        pass
    gen = max(stored, counted_new)
    block = " | ".join([f"gen={gen}"] + entries)
    return (f"{user} | {block}" if user else block), stored, counted, orphans


def _reconcile_gen(text: str):
    """(gen, stored, counted) for the field — gen is DERIVED, never incremented.

    counted = number of "cjxl d=X" chain entries with X > 0 (a d=0 lossless
    entry is appended to the chain but costs no quality, so it is not a
    generation). stored = the LARGEST gen= token, 0 when absent or unparseable
    (a corrupt field carrying several self-corrects upward — undercounting is
    the damaging direction).
    gen = max(stored, counted): if chain entries were removed the stored gen
    is the better number, if entries were added without updating gen the
    count is better — undercounting generations is the error that causes
    damage, so the larger value wins in both directions. A malformed chain
    entry never stops the rest from being counted. Legacy fields (chain, no
    gen=) need no special case: max(0, counted) == counted.

    Only MACHINE-BLOCK segments count: a caption merely containing
    "cjxl d=1 e=7" is user text, not an encode record, and must not raise the
    generation count.
    """
    s = str(text)
    stored = max((int(v) for v in _GEN_TAG_RE.findall(s)), default=0)
    counted = 0
    for block in _MACHINE_BLOCK_RE.findall(s):
        for d, _e in _ENCODE_TAG_RE.findall(block):
            try:
                if float(d) > 0:
                    counted += 1
            except ValueError:
                continue  # malformed entry (e.g. d=1.2.3): skip, keep counting
    return max(stored, counted), stored, counted


def _strip_encode_params(text: str):
    """(cleaned_text, orphans) with the machine block removed.

    Removes the gen= token and the WHOLE cjxl d=/e= chain (one unit) from a
    " | "-joined metadata string, keeping any unrelated text (an original
    caption, a real CreatorTool). Orphaned gen= segments — left behind by a
    corrupted or hand-edited field — are removed ONLY as whole segments and
    ONLY at the tail (the machine-block region): "Project gen=3 phase 2" and
    "gen=2 | My caption" are user text and stay. `orphans` counts how many
    were stripped so the caller can log it: an orphan means something wrote
    the field badly earlier.

    The user's own text stays byte for byte (#697): only the block, the
    separator next to it and a tail orphan go. The field used to be split on
    every '|' and joined again with ' | ': a caption "Tokyo|Kyoto" came back
    "Tokyo | Kyoto" and "A || B" came back "A | B" — rewritten in the master
    even when the record lives in the History. Nothing to remove: the text is
    returned exactly as it came.
    """
    s = str(text)
    pieces = [p.strip() for p in _MACHINE_BLOCK_RE.split(s)]
    had_block = len(pieces) > 1
    # Each piece after a block starts with the separator that followed it.
    pieces = [p if i == 0 else p.lstrip("|").strip() for i, p in enumerate(pieces)]
    pieces = [p for p in pieces if p]
    orphans = 0
    if pieces:
        segs = pieces[-1].split("|")
        while segs and re.fullmatch(r"\s*gen=\d+\s*", segs[-1]):
            segs.pop()
            orphans += 1
        if orphans:
            pieces[-1] = "|".join(segs).strip().rstrip("|").strip()
            pieces = [p for p in pieces if p]
    if not had_block and not orphans:
        return s, 0
    return " | ".join(pieces), orphans


def _history_record(values) -> str:
    """The encode record carried by xmpMM:History, or "" — pure.

    `values` is exiftool's HistoryParameters: a str (one entry), a list, or
    None. Since v2.24.0 every write appends one History entry whose
    parameters END with the whole record ("jxl_tiff_encoder: from image/tiff
    to image/jxl | gen=1 | cjxl d=0.05 e=9"). The newest entry that carries
    one wins; an entry with a "no encode record" segment (--encode-tag off)
    stops the walk first; entries with neither (a decode, another program's
    entry, a version before v2.24.0) are skipped.
    """
    if values is None:
        return ""
    items = values if isinstance(values, list) else [values]
    for text in reversed([str(v) for v in items]):
        if any(seg.strip() == _NO_RECORD_SEGMENT for seg in text.split("|")):
            return ""
        blocks = _MACHINE_BLOCK_RE.findall(text)
        if blocks:
            return " | ".join(b.strip().lstrip("|").strip() for b in blocks)
    return ""


def _origin_for_output(tokens, has_record, fresh):
    """(value, inherited) for the jxlphoto-origin token of a new output.

    tokens: the INPUT's dc:Relation items, or None when unreadable.
    has_record: the input carries a gen=/cjxl lineage record.
    fresh: the origin this script assigns to a clean input.
    An inherited origin wins; an input this toolkit already touched without
    one (an older version) stays unknown; only a clean input gets `fresh`."""
    if tokens is None:
        return None, False
    for t in tokens:
        if t.startswith(ORIGIN_PREFIX) and len(t) > len(ORIGIN_PREFIX):
            return t[len(ORIGIN_PREFIX):], True
    if has_record or any(t.startswith(_TOOLKIT_MARKER_NAMESPACE) for t in tokens):
        return None, False
    return fresh, False


def _merge_lineage_blocks(desc: str, software: str, history: str = ""):
    """Merge the fields' machine blocks: (entries, stored_gen).

    `history` (v2.24.0) is the record xmpMM:History carries
    (_history_record): the newest home of the record. The three are folded
    in age order, desc -> software -> history, with the rule below applied
    pairwise; with history="" the result is the two-field merge's.

    The record can be SPLIT across dc:Description and Software (the user
    switched --encode-tag, a file came through a tool that keeps only one
    field, or an older version left a shadow copy behind). Whichever side
    holds it, the chain must survive the restamp.

    Entries are NEVER deduplicated inside one field: "cjxl d=0.1 e=7 | cjxl
    d=0.1 e=7" is two real generations (decode, then re-encode at the same
    settings — exactly what the append-only chain exists to record), and
    collapsing them undercounts gen in the damaging direction. Across the two
    fields:
      * the same chain in both (a mirror), or one a prefix of the other (a
        copy that was later extended), is ONE history -> the longer one;
      * anything else is split history -> both, dc:Description first (the
        older side in every case this toolkit produces: a decoder-made TIFF
        carries the JXL's chain there, and the new encode lands in Software).
    stored gen = max of ALL gen= tokens in both fields (_GEN_TAG_RE.findall,
    like _reconcile_gen — a repeated gen= token is a real generation, never
    deduped, and reading only the first one made a restamp rewrite a gen=5
    file back down to gen=1). Entries inside a caption's running
    text never match: the block regex only matches whole " | "-delimited
    segments.
    """
    def _chain(text):
        chain = []
        for block in _MACHINE_BLOCK_RE.findall(str(text)):
            chain.extend(_ENCODE_TAG_RE.findall(block))
        return chain

    def _union(a, b):
        if not a or b[:len(a)] == a:
            return list(b) if len(b) >= len(a) else list(a)
        if not b or a[:len(b)] == b:
            return list(a)
        return a + b

    entries = _union(_union(_chain(desc), _chain(software)), _chain(history))
    stored = 0
    for text in (desc, software, history):
        # findall + max per field: a field can carry SEVERAL gen= tokens (a
        # badly merged/written field) and search() reads only the FIRST —
        # "gen=1 | cjxl d=0.1 e=7 | gen=5 | cjxl d=1.0 e=7" would store 1 and
        # the restamp would erase gen=5, undercounting gen in the damaging
        # direction. Same fix _reconcile_gen got (round 38).
        gen_tokens = _GEN_TAG_RE.findall(str(text))
        if gen_tokens:
            stored = max(stored, max(int(v) for v in gen_tokens))
    return entries, stored


def _collapse_list_reset(lines, tag="-XMP-dc:Relation"):
    """exiftool lines with `tag=` + `tag+=v...` turned into `tag=v...`.

    In ONE exiftool call, any `+=` on a list tag puts every assignment to it in
    add mode: `-X=` then `-X+=v` keeps the values the FILE already holds and
    appends v. Only all-`=` assignments replace the list. While the XMP came
    in through -tagsfromfile in that same call, the reset worked (a later
    assignment overrides a copied tag); now that the source's XMP is written
    into the file as a block first, the old list would survive — stale
    jxlphoto-src/srcsum on a derivative, doubled markers. Lines without the
    bare reset are returned unchanged (add mode is what they ask for).
    """
    reset, add = tag + "=", tag + "+="
    if reset not in lines:
        return list(lines)
    out, values, slot = [], [], None
    for ln in lines:
        if ln == reset or ln.startswith(add):
            if slot is None:
                slot = len(out)
                out.append(None)
            if ln.startswith(add):
                values.append(ln[len(add):])
            continue
        out.append(ln)
    return out[:slot] + ([reset + v for v in values] or [reset]) + out[slot + 1:]


# === Settings overlay reader ===


def _overlay_value(spec, value):
    """`value` (from JSON) checked against an _OVERLAY_SETTINGS spec:
    (True, the value to use) or (False, what it should have been)."""
    kind = spec[0]
    if kind == "choice":
        for c in spec[1:]:
            if value == c and type(value) is type(c):
                return True, c
        return False, "one of " + ", ".join(json.dumps(c) for c in spec[1:])
    if kind == "bool":
        return (True, value) if isinstance(value, bool) else (False, "true or false")
    if kind in ("int?", "float?"):
        if value is None:
            return True, None
        spec = (kind[:-1],) + tuple(spec[1:])
        kind = spec[0]
    if kind in ("int", "float"):
        lo, hi = spec[1], spec[2]
        number = (isinstance(value, int) if kind == "int"
                  else isinstance(value, (int, float))) and not isinstance(value, bool)
        if number and (lo is None or value >= lo) and (hi is None or value <= hi):
            return True, (float(value) if kind == "float" else value)
        what = "a whole number" if kind == "int" else "a number"
        if lo is not None and hi is not None:
            what += f" from {lo} to {hi}"
        elif lo is not None:
            what += f" of at least {lo}"
        return False, what
    if kind in ("name", "name?"):
        if isinstance(value, str):
            v = value.strip()
            if not v and kind == "name?":
                return True, v
            if v and v not in (".", "..") and not any(ch in v for ch in '/\\:*?"<>|'):
                return True, v
        return False, "a folder or file name (no path separators)"
    if kind == "path?":
        if value is None:
            return True, None
        if isinstance(value, str) and value.strip():
            return True, value.strip()
        return False, "a folder path, or null"
    if kind == "strs":
        if isinstance(value, list) and all(isinstance(v, str) and v.strip() for v in value):
            return True, tuple(v.strip() for v in value)
        return False, "a list of names"
    return False, "a setting the overlay cannot change"


def _settings_overlay_section(path, module: str):
    """{name: value} of `module`'s section of the overlay file at `path`, or
    None (no path, no file, no section). Raises ValueError/OSError on a file
    that cannot be read or is not a JSON object of objects."""
    if path is None or not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("not a JSON object")
    section = data.get(module)
    if section is not None and not isinstance(section, dict):
        raise ValueError(f"the '{module}' entry is not an object")
    return section


# === Staging, locks and small helpers ===

# Must match the encoder's PAGE_XMP_PREFIX: which page of its TIFF this JXL
# holds. It carries the page index of a split page, so reconstruction does
# not depend on the file name (which breaks for sources named *_page<N> or
# *_thumbnail).
PAGE_PREFIX = "jxlphoto-page:"

_CAMERA_THUMB_MAX_SIDE = 160

# Staging leftovers. A file whose conversion failed is deliberately KEPT in
# staging for manual recovery ("KEEP in staging"), and nothing ever swept it.
# Over weeks of scheduled runs that is a slow leak on precisely the small
# scratch SSD the disk-full abort exists to protect -- the leftovers eventually
# cause the condition they were evidence of.
#
# Every staging name the toolkit writes starts with a uuid4 hex prefix, and
# that is what makes a sweep safe: a staging directory is frequently a shared
# scratch folder, so nothing that did not come from here may be touched. The
# scan is non-recursive for the same reason. A REAL uuid4 since 2.31.1-dev11
# (A-089): the version nibble 4 and the variant nibble 8, 9, a or b — any 32
# hex digits took another program's "<md5>_x.jxl" (every name the toolkit
# writes there comes from uuid.uuid4().hex).
_STAGING_PREFIX_RE = re.compile(r"^[0-9a-f]{12}4[0-9a-f]{3}[89ab][0-9a-f]{15}_")


def _newest_file_time(st) -> float:
    """The newest of a file's dates (A-089, A-097): modification, the
    st_ctime Windows gives as the creation, and st_birthtime where Python has
    it. A copy made now with shutil.copy2 has an old modification date and a
    new creation date: its age is the creation's."""
    times = [st.st_mtime, st.st_ctime]
    birth = getattr(st, "st_birthtime", None)
    if birth is not None:
        times.append(birth)
    return max(times)


def _staging_leftovers(staging_dir):
    """(paths, total_bytes) for files this tool left behind in staging."""
    found, total = [], 0
    try:
        entries = list(Path(staging_dir).iterdir())
    except OSError:
        return [], 0
    for f in entries:
        if not _STAGING_PREFIX_RE.match(f.name):
            continue
        try:
            if not f.is_file():
                continue
            total += f.stat().st_size
        except OSError:
            continue
        found.append(f)
    return found, total


def _try_lock_nb(fh) -> bool:
    """Lock an open file without waiting. False when another holder has it."""
    try:
        if os.name == "nt":
            import msvcrt
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def _unlock_nb(fh) -> None:
    """Release a lock _try_lock_nb took (closing the file releases it too)."""
    try:
        if os.name == "nt":
            import msvcrt
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    except OSError:
        pass


def _stat_identity(path):
    """(size, mtime_ns) of the file at `path` now, or None when it cannot be
    read (gone)."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    return (st.st_size, st.st_mtime_ns)


def _changed_since(path, st) -> bool:
    """Is `path` no longer the file `st` (its os.stat before an in-place edit
    began) describes? A file that cannot be read counts as changed. Checked
    right before the edited copy replaces it (#559): one rewritten meanwhile
    by another run would otherwise be put back to its old version."""
    try:
        now = os.stat(path)
    except OSError:
        return True
    return (now.st_size, now.st_mtime_ns) != (st.st_size, st.st_mtime_ns)


# The words a refusal's reason uses when the output NAMES ANOTHER source (the
# only refusal the "renamed folder / different photo" hint explains).
_NAMES_ANOTHER_WORDS = ("different source", "names another", "names other",
                        "naming the same source")


def _guard_refusal_hint(g, restamp: bool, reasons=None) -> list:
    """The lines every non-delete provenance refusal ends with: the two likely
    causes, what to do about each, and where the details are. `restamp` names
    --restamp-moved, which only the encoder has. `reasons` (A-148, last, optional):
    the refusals' own reason texts; when none of them says the output names
    another source (marks that could not be read, a JPEG archive, no marks), the
    "renamed folder / turn the guard off" advice would explain the wrong cause
    and only the pointer to the details is given."""
    if reasons is not None and not any(
            w in str(r).lower() for r in reasons for w in _NAMES_ANOTHER_WORDS):
        return ["  This refusal is not about a renamed or moved folder: see the reason "
                "on each line above (turning the overwrite guard off would not be the "
                "answer).",
                f"  Details: {g.GUARD_DOC_URL}"]
    lines = [
        "  Why: every output records the full PATH of the file that made it. This "
        "output names a different path, so it is either (a) the same photo after "
        "its folder was renamed or moved, or (b) a different photo with the same "
        "name.",
        "  (a) Renamed/moved folder:"
        + (" if the source was not edited since, run once with --restamp-moved "
           "(rewrites the record, no re-encode), or" if restamp else "")
        + " re-run with --overwrite --provenance content (accepts an unchanged "
        "source). If you never delete sources and rename folders often, turn the "
        "guard off: --no-overwrite-guard, or OVERWRITE_GUARD = False at the top "
        "of the script, or 'Overwrite guard: off' in the wizard.",
        "  (b) Different photo: rename one of them, or write into another folder.",
        f"  Details: {g.GUARD_DOC_URL}",
    ]
    return lines


def _fmt_size(n):
    """Human size that stays informative below a gigabyte.

    A fixed GB format printed "0.0 GB" for everything under ~50 MB, which is
    exactly the reading someone with a nearly-full staging drive needs to see.
    """
    for unit, step in (("TB", 1024 ** 4), ("GB", 1024 ** 3), ("MB", 1024 ** 2)):
        if n >= step:
            return f"{n / step:.1f} {unit}"
    return f"{n / 1024:.0f} KB"


def _is_camera_thumbnail_page(tokens, width, height) -> bool:
    """True for a page other than the first of a split TIFF that is at most
    160 px on its long side: the thumbnail a camera or its software writes
    into its own TIFF WITHOUT the reduced-image flag (NX Studio: 160x107 or
    107x160; Fuji Hyper Utility: 160x120). The encoder archives it as a page
    like any other, so the TIFF comes back whole; a derivative run makes no
    copy of it, like the flagged thumbnail pages. Pure: `tokens` are the
    JXL's dc:Relation values, width/height its pixel size (0 or None when
    unknown: then it is not one)."""
    try:
        side = max(int(width or 0), int(height or 0))
    except (TypeError, ValueError):
        return False
    if not 0 < side <= _CAMERA_THUMB_MAX_SIDE:
        return False
    for t in tokens or ():
        t = str(t).strip()
        if t.startswith(PAGE_PREFIX):
            try:
                return int(t[len(PAGE_PREFIX):]) > 0
            except ValueError:
                return False
    return False


_SUBFILETYPE_TOKEN = "jxlphoto-subfiletype:"


def _is_mask_page(tokens) -> bool:
    """True for a page the encoder marked as a MASK (jxlphoto-subfiletype with
    the TIFF's mask bit, 4: SilverFast's infrared page). A derivative run makes
    no copy of it, like a thumbnail page: a 2048 px grey copy of the infrared
    landed in sRGB_JXL beside the photo (rc7, the targeted review's F4); a
    plain recompression keeps it, so the split stays complete. Only a page
    other than the first of a split, like _is_camera_thumbnail_page: a
    single-page TIFF whose only page carries the flag is still a photo (the
    rc7 review's N4). Pure: `tokens` are the JXL's dc:Relation values."""
    mask = later_page = False
    for t in tokens or ():
        t = str(t).strip()
        if t.startswith(_SUBFILETYPE_TOKEN):
            try:
                mask = bool(int(t[len(_SUBFILETYPE_TOKEN):]) & 4)
            except ValueError:
                mask = False
        elif t.startswith(PAGE_PREFIX):
            try:
                later_page = int(t[len(PAGE_PREFIX):]) > 0
            except ValueError:
                later_page = False
    return mask and later_page


def _resize_geometry(w: int, h: int, mode, value, allow_upscale: bool = False):
    """(new_w, new_h) for --resize-long/--resize-short/--resize-percent, or None
    when the image keeps its size (no resize requested, same size, or a
    would-be upscale without --allow-upscale). Aspect ratio always kept."""
    if not mode:
        return None
    if mode == "long":
        scale = float(value) / max(w, h)
    elif mode == "short":
        scale = float(value) / min(w, h)
    elif mode == "percent":
        scale = float(value) / 100.0
    else:
        raise ValueError(f"unknown resize mode: {mode}")
    if scale <= 0:
        raise ValueError("resize value must be positive")
    if scale > 1.0 and not allow_upscale:
        return None
    nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
    if (nw, nh) == (w, h):
        return None
    return nw, nh


def _batch_read_state(g, label: str, total: int) -> dict:
    """Bookkeeping for a planning-time exiftool batch reader. See
    _batch_read_tick."""
    now = time.monotonic()
    return {"label": label, "total": total, "t0": now,
            "next": now + g._SCAN_QUIET_SECONDS, "gap": g._SCAN_REPORT_EVERY}


def _scan_state(g, root):
    """Bookkeeping for a directory walk. See _scan_tick."""
    now = time.monotonic()
    return {"root": str(root) if root is not None else "", "scanned": 0,
            "t0": now, "next": now + g._SCAN_QUIET_SECONDS,
            "gap": g._SCAN_REPORT_EVERY, "announced": False}


# Captured at import, like the scripts' own _DEVNULL: a test may replace a
# script's `subprocess` with a stub that has only run() (and the conftest
# mirror then this module's).
_VERSION_STDIN = subprocess.DEVNULL


# libjxl version detection - used to gate flags that only exist in newer
# cjxl/djxl builds. Unknown versions are treated as "old" (safe fallback:
# no new flags are ever appended).
# The limits of the version probe: a second, longer try before "unknown"
# (#694: one 10 s timeout under load left a whole run without the libjxl 0.13
# safeguards, and nothing said so).
_VERSION_PROBE_TIMEOUTS = (10, 60)


def _tool_version(exe: str):
    """Return (major, minor, patch) of a cjxl/djxl-like tool, or None if unknown.
    stdin is NUL: a tool that read it would take a line of a --serve process's
    jobs. A probe that fails or times out is tried once more with a longer
    limit; the scripts that encode say at their start when the version is
    unknown (_warn_if_version_unknown).

    Only a version FOUND is remembered (for the process; cache_clear()
    forgets it): an unknown one is probed again at the next call (A-093 — an
    lru_cache kept the None of one probe that timed out under load for every
    later job of a --serve process, each JPEG archive without
    --jpeg_reconstruction_lfs=0, #669)."""
    found = _tool_version._found.get(exe)
    if found is not None:
        return found
    for timeout in _VERSION_PROBE_TIMEOUTS:
        try:
            # In a process group of its own (C4): a probe killed by the first
            # Ctrl+C would leave the version unknown for the files that finish.
            r = subprocess.run([exe, "--version"], capture_output=True, text=True,
                               timeout=timeout, stdin=_VERSION_STDIN,
                               **(_OWN_GROUP if subprocess.run is _REAL_RUN else {}),
                               **_chosen_exe([exe]))
            out = (r.stdout or "") + " " + (r.stderr or "")
        except Exception:
            continue
        m = re.search(r"v?(\d+)\.(\d+)\.(\d+)", out)
        if m:
            version = tuple(int(x) for x in m.groups())
            _tool_version._found[exe] = version
            return version
    return None


# The versions _tool_version found (never an unknown one); cache_clear()
# keeps the name the lru_cache had (the tests and the serve loop call it).
_tool_version._found = {}
_tool_version.cache_clear = _tool_version._found.clear


def _warn_if_version_unknown(g, exe: str) -> None:
    """One WARNING at the start of a run that encodes when `exe --version`
    gave no version (#694): every flag gated on libjxl's version then reads
    as "old" for the run, so `--jpeg_reconstruction_lfs=0` (#669) and
    `--strip_alpha=0` (#670) are not passed. The owner's call (2026-11-22):
    say it, do not refuse the run."""
    if g._tool_version(exe) is None:
        g.logger.warning(
            f"{exe} --version gave no version (it failed or timed out): this run cannot "
            f"tell whether it is libjxl 0.13 or newer, so the 0.13 safeguards are not "
            f"applied — a lossless JPEG archive may not be rebuilt bit for bit by djxl "
            f"0.12 or older (#669), and a lossy encode may drop an all-opaque alpha "
            f"channel (#670). Check that {exe} runs from this prompt.")


def _reduced_by_integer_decode(info_text, frames_kept: bool):
    """Why a 16-bit integer decode of this JXL is not a full copy of it (#622),
    or None. Positive evidence only: no jxlinfo answer means None."""
    m = re.search(r"^JPEG XL (image|animation),[^\n]*", info_text or "", re.M)
    if not m:
        return None
    line = m.group(0)
    if m.group(1) == "animation" and not frames_kept:
        return "an animation (only its first frame is decoded)"
    if "float" in line:
        return "floating-point samples (16-bit integers clip and round them)"
    b = re.search(r"\b(\d+)-bit\b", line)
    if b and int(b.group(1)) > 16:
        return f"{b.group(1)}-bit samples"
    # rc8 (Fable's L5): the channels jxlinfo names after the depth ("8-bit
    # RGB+Alpha+Depth"). A TIFF or a 16-bit PNG holds the colour and ONE
    # alpha: more extra channels, or one that is not Alpha (a depth map, a
    # spot colour), are left out. The toolkit's own RGB+IR masters read
    # "RGB+Alpha" (the IR rides as the alpha) and are full copies.
    ch = re.search(r"\b\d+-bit (?:RGB|Grayscale)((?:\+[^,+\n]+)*)", line)
    extras = ([e.strip() for e in ch.group(1).split("+") if e.strip()]
              if ch and ch.group(1) else [])
    if len(extras) > 1 or (extras and extras[0].lower() != "alpha"):
        return f"extra channels ({'+'.join(extras)}) that a decode cannot keep whole"
    return None


def _integer_decode_keep_reason(g, jxl_path, frames_kept: bool):
    """Why a 16-bit integer decode of this JXL must not replace it (the
    delete gates' reason to KEEP), or None when it is PROVEN a full copy
    (A-008/A-009, the owner's decision #4). Two readers: jxlinfo when it
    answers (_reduced_by_integer_decode) and the codestream header read in
    Python (_header_image_info); either one saying "reduced" keeps the JXL.
    Without a jxlinfo answer the header decides; with neither, "cannot
    tell" = keep. A jxlinfo that is installed but fails is said once per
    run (the missing one is said by _jxlinfo_text)."""
    text = g._jxlinfo_text(jxl_path)
    answered = bool(text and re.search(r"^JPEG XL (image|animation),", text, re.M))
    if answered:
        why = _reduced_by_integer_decode(text, frames_kept)
        if why:
            return why
    elif shutil.which("jxlinfo") and "failed" not in g._JXLINFO_NOTES:
        g._JXLINFO_NOTES.add("failed")
        g.logger.warning(f"jxlinfo is installed but gave no answer for "
                         f"{Path(jxl_path).name}: what a JXL holds is read from its "
                         f"header in Python instead; when that cannot be read either, "
                         f"the JXL is kept")
    info = _header_image_info(jxl_path)
    if info is not None:
        why = _reduced_by_header(info, frames_kept)
        if why:
            return why
    elif not answered:
        return _INTEGER_DECODE_UNKNOWN
    return None


# _integer_decode_keep_reason's "cannot tell" (neither reader answered): a
# reason of its own, not "the JXL holds ...".
_INTEGER_DECODE_UNKNOWN = ("could not tell what the JXL holds (jxlinfo missing or "
                           "failed, header not readable)")


# Round 123 (the checker's N-2): the identity of an output that could not be
# looked at. _delete_partial_if_written never deletes a file captured so:
# "nothing there" it is not.
_IDENTITY_UNREAD = ("unread",)


def _capture_output_identity(write_path: Path, final_path: Path):
    """Capture (mtime_ns, size) of a pre-existing output (non-staging only).
    Returns None for staging paths or nonexistent outputs, _IDENTITY_UNREAD
    for an output that cannot be looked at (_path_state)."""
    if write_path != final_path:
        return None
    state = _path_state(final_path)
    if state == PATH_ABSENT:
        return None
    if state != PATH_PRESENT:
        return _IDENTITY_UNREAD
    try:
        st = final_path.stat()
        return (st.st_mtime_ns, st.st_size)
    except FileNotFoundError:
        return None
    except OSError:
        return _IDENTITY_UNREAD


def _linux_mem_available():
    """/proc/meminfo MemAvailable in bytes, or None."""
    with open("/proc/meminfo", encoding="ascii") as f:
        for line in f:
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) * 1024
    return None


def _resize_label(mode, value, allow_upscale=False):
    if not mode:
        return ""
    tag = {"long": "long", "short": "short", "percent": "pct"}[mode]
    v = int(value) if float(value).is_integer() else value
    return f"@{tag}{v}" + ("+up" if allow_upscale else "")


def _derived_label(icc_label, resize_mode=None, resize_value=None,
                   allow_upscale=False, sharpen=None):
    """jxlphoto-derived:<label>. Changing any part re-derives on the next sync."""
    return ((icc_label or "keep")
            + _resize_label(resize_mode, resize_value, allow_upscale)
            + (f"+{sharpen}" if sharpen and sharpen != "none" else ""))


# The colour part of the label of a derivative of a GREY master that a colour
# conversion was asked for and not made (a grey image is never converted:
# A-109, A-110, 2.31.1-dev10). It used to carry the target's name ("sRGB").
GREY_LABEL = "grey"


def _grey_recipe_equal(stored: str, wanted: str, icc_label) -> bool:
    """True when `stored` is a grey master's recipe (GREY_LABEL) and `wanted`
    the same recipe with the run's colour part (`icc_label`, "keep" when
    none) — pure. A grey master is never converted, whatever the target: the
    derivative is up to date, never re-derived for it on every run."""
    lead = icc_label or "keep"
    return (stored.startswith(GREY_LABEL) and wanted.startswith(lead)
            and stored[len(GREY_LABEL):] == wanted[len(lead):])


def md5_of_file(path: Path) -> str:
    h = hashlib.md5()
    held = getattr(path, "held_reader", None)
    if held is not None:
        # Round M2 (m1 of the M1 check): a file the release holds
        # (_HeldFile) is read through the handle it holds, from its start.
        f = held()
        f.seek(0)
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
        return h.hexdigest()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class _HeldFile(os.PathLike):
    """Round M2 (m1 of the M1 check): a file the release of a source reads
    while no other program may change it. On Windows it is opened sharing
    reads only: while it is held, a write, a rename over it or a delete by
    any other handle fails (and opening it fails when another program holds
    it open for writing, or -- `delete=True` -- without delete sharing, as
    most readers do: OSError, the caller keeps the source);
    `delete=True` also asks the right to delete it through this handle
    (delete()), so the file compared is the file deleted. Elsewhere a plain
    read; the caller compares the file ids and dates again. os.fspath()
    gives its path; md5_of_file reads it through the handle."""

    _GENERIC_READ, _DELETE, _SHARE_READ = 0x80000000, 0x00010000, 0x1
    _OPEN_EXISTING, _SEQUENTIAL = 3, 0x08000000
    _FILE_DISPOSITION_INFO = 4
    _FILE_RENAME_INFO = 3
    # Round dev8 (N1 of the M2 check): FileDispositionInfoEx with
    # FILE_DISPOSITION_FLAG_DELETE | FILE_DISPOSITION_FLAG_POSIX_SEMANTICS:
    # the name goes when this handle closes, even while another program
    # holds the file open sharing delete (a viewer, the shell, an antivirus);
    # with the old class the name stayed "delete pending" until that program
    # closed it. No IGNORE_READONLY: a read-only photo is still refused.
    _FILE_DISPOSITION_INFO_EX = 21
    _DISPOSITION_DELETE_POSIX = 0x1 | 0x2
    # The answers of a volume or a Windows that has no POSIX delete
    # (FAT/exFAT, some network shares, Windows 10 before 1709): the old
    # class is asked instead. ERROR_INVALID_FUNCTION, ERROR_NOT_SUPPORTED,
    # ERROR_INVALID_PARAMETER, ERROR_INVALID_LEVEL.
    _NO_POSIX_DELETE = (1, 50, 87, 124)

    def __init__(self, path, delete=False):
        self.path = str(path)
        self._handle = None
        self._k32 = None
        if os.name != "nt":
            self._f = open(self.path, "rb")
            return
        import ctypes
        import msvcrt
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateFileW.restype = wintypes.HANDLE
        k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                    ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
                                    wintypes.HANDLE]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        k32.SetFileInformationByHandle.argtypes = [wintypes.HANDLE, ctypes.c_int,
                                                   ctypes.c_void_p, wintypes.DWORD]
        k32.SetFileInformationByHandle.restype = wintypes.BOOL
        access = self._GENERIC_READ | (self._DELETE if delete else 0)
        h = k32.CreateFileW(self.path, access, self._SHARE_READ, None, self._OPEN_EXISTING,
                            self._SEQUENTIAL, None)
        if h is None or h == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            fd = msvcrt.open_osfhandle(h, os.O_RDONLY)
        except OSError:
            k32.CloseHandle(h)
            raise
        self._f = os.fdopen(fd, "rb")
        self._handle, self._k32 = h, k32

    def __fspath__(self):
        return self.path

    def __str__(self):
        return self.path

    def held_reader(self):
        return self._f

    def stat(self):
        return os.fstat(self._f.fileno())

    def delete(self) -> None:
        """Delete the file (raises OSError): on Windows through the handle
        held since the compare (the name goes when it is closed, even while
        another program reads the file sharing delete; where the volume has
        no POSIX delete, the old disposition: the name then stays until the
        last other handle closes)."""
        if self._handle is None:
            os.unlink(self.path)
            return
        import ctypes
        flags = ctypes.c_ulong(self._DISPOSITION_DELETE_POSIX)
        if self._k32.SetFileInformationByHandle(self._handle, self._FILE_DISPOSITION_INFO_EX,
                                                ctypes.byref(flags), ctypes.sizeof(flags)):
            return
        err = ctypes.get_last_error()
        if err not in self._NO_POSIX_DELETE:
            raise ctypes.WinError(err)
        flag = ctypes.c_ubyte(1)
        if not self._k32.SetFileInformationByHandle(self._handle, self._FILE_DISPOSITION_INFO,
                                                    ctypes.byref(flag), 1):
            raise ctypes.WinError(ctypes.get_last_error())

    def rename_to(self, target) -> None:
        """Rename the file, on the same volume, through the handle held since
        it was read: the file proven is the file that leaves. Never over a
        file, and never as a copy to another volume (OSError: 183 or 80, 17)."""
        target = os.path.abspath(str(target))
        if self._handle is None:
            os.link(self.path, target)      # refuses a name that is taken
            os.unlink(self.path)
            return
        import ctypes
        from ctypes import wintypes
        name = _long_path(target).encode("utf-16-le", "surrogatepass")

        class _RenameInfo(ctypes.Structure):
            _fields_ = [("replace", wintypes.DWORD), ("root", wintypes.HANDLE),
                        ("length", wintypes.DWORD), ("name", ctypes.c_byte * (len(name) + 2))]
        info = _RenameInfo()                # replace 0, root None
        info.length = len(name)
        ctypes.memmove(info.name, name, len(name))
        if not self._k32.SetFileInformationByHandle(self._handle, self._FILE_RENAME_INFO,
                                                    ctypes.byref(info), ctypes.sizeof(info)):
            raise ctypes.WinError(ctypes.get_last_error())

    def close(self) -> None:
        self._f.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def _delete_partial_if_written(write_path: Path, final_path: Path, pre_identity) -> None:
    """Delete write_path ONLY if this run actually wrote to it.

    - Staging (write != final): always this run's file -> delete.
    - No pre-existing identity: anything there is this run's partial -> delete.
    - Identity changed: this run truncated/rewrote it -> delete.
    - Identity UNCHANGED: this run never touched it (e.g. the codec failed at
      startup with rc!=0) -> the good pre-existing file is KEPT.
    """
    try:
        if write_path == final_path and pre_identity == _IDENTITY_UNREAD:
            # Round 123 (N-2): a file this run could not look at before it
            # wrote is not known to be its own partial: kept.
            return
        if write_path != final_path or pre_identity is None:
            write_path.unlink(missing_ok=True)
            return
        st = write_path.stat()
        if (st.st_mtime_ns, st.st_size) != pre_identity:
            write_path.unlink()
    except OSError:
        pass


# === Marker anchor, argfiles and export names ===


def _marker_anchor_index(dir_parts, root, marker_lower):
    """Index in `dir_parts` (the folder parts of a file's path) of the export
    marker folder that anchors modes 6/7: the FIRST matching folder at or
    below the input `root` (the root folder itself included), else the
    CLOSEST matching one above it (a run pointed inside an export folder).
    A folder ABOVE the root used to win whenever it came first — a library
    under 'Lightroom_Export' or 'C1_Export' (both match '_EXPORT') anchored
    there instead of on the real '_EXPORT' below (E-H of the 2026-11-03
    audit). A path that is not under `root` keeps the old rule (the first
    match from the top). None when no folder matches.

    Both sides are compared ABSOLUTE (A-060, 2.31.1-dev12): a root given
    relative from inside the export folder ('TIFF16 [a]', run from _EXPORT)
    held no marker, and modes 6/7 found nothing ("No JXL files found", exit
    0). The callers pass the parts of the absolute path
    (Path(os.path.abspath(p)).parts); the index is into the parts passed.
    Parts given relative are made absolute for the search, and a marker
    found above them (outside what was passed) is None for such a caller."""
    dir_parts = list(dir_parts)
    if dir_parts and not Path(*dir_parts).is_absolute():
        whole = list(Path(os.path.abspath(os.path.join(*dir_parts))).parts)
        offset = len(whole) - len(dir_parts)
        if offset >= 0 and [os.path.normcase(p) for p in whole[offset:]] == [
                os.path.normcase(p) for p in dir_parts]:
            idx = _marker_anchor_index(whole, root, marker_lower)
            return None if idx is None or idx < offset else idx - offset
        # '.' or '..' among the parts: searched as they are, as before.
    start = 0
    if root is not None:
        try:
            rp = [os.path.normcase(p) for p in Path(os.path.abspath(str(root))).parts]
        except TypeError:
            rp = []
        dp = [os.path.normcase(p) for p in dir_parts]
        if rp and dp[:len(rp)] == rp:
            start = len(rp) - 1         # the root folder itself counts
        elif rp and dp == rp[:-1]:
            start = len(dp)             # the root is this very file
    for i in range(start, len(dir_parts)):
        if _marker_matches(dir_parts[i].lower(), marker_lower):
            return i
    for i in range(min(start, len(dir_parts)) - 1, -1, -1):
        if _marker_matches(dir_parts[i].lower(), marker_lower):
            return i
    return None


def _argfile_via_stdin(g, cmd):
    """(cmd, None) unchanged — or, when `cmd` names an exiftool argfile
    (`-@ <file>`) whose PATH the ANSI code page cannot carry, (the same
    command with `-@ -`, the file's bytes for its stdin). exiftool reads that
    path from its command line in the ANSI code page: with %TEMP% outside it
    (a Windows user name in another script) every call failed with "Error
    opening arg file". The file's CONTENT is UTF-8 with `-charset
    filename=utf8` and is read the same way from stdin."""
    try:
        i = list(cmd).index("-@")
    except ValueError:
        return cmd, None
    if i + 1 >= len(cmd):
        return cmd, None
    path = str(cmd[i + 1])
    if path == "-" or g._ansi_encodable(path):
        return cmd, None
    with open(path, "rb") as f:
        data = f.read()
    return list(cmd[:i + 1]) + ["-"] + list(cmd[i + 2:]), data


def _validate_export_folder_name(name: str, marker: str, subfolder: str):
    """None when `name` is usable as the modes 6/7 output folder, else the reason.

    The output folder is created directly under the export marker, so it must be
    ONE plain path component; a name that itself matches the marker would be
    read as a second anchor by every later mode 6/7 scan; and a name equal to
    the requested input subfolder would write the outputs among the sources.
    """
    n = (name or "").strip()
    if not n:
        return "the folder name is empty"
    if n in (".", "..") or any(c in n for c in '/\\:*?"<>|'):
        return f"'{n}' is not a single plain folder name"
    if marker and _marker_matches(n.lower(), marker.lower()):
        return f"'{n}' matches the export marker '{marker}' — it would become a new anchor"
    if subfolder and n.lower() == subfolder.lower():
        return f"'{n}' is the input subfolder itself — outputs would land among the sources"
    return None


def _struct_escape(value) -> str:
    """A value inside an exiftool serialized structure ({Field=value,...}):
    , [ ] { } and | are escaped with a leading |, and newlines are flattened
    like every other argfile value."""
    return re.sub(r"([,\[\]{}|])", r"|\1", _argfile_safe(value))


# === Progress, staging and disk ===


def _scan_tick(g, st, found, path=None):
    """Report that a slow walk is still moving; stay quiet while it is fast.

    The clock is read once every _SCAN_CHECK_INTERVAL entries rather than on
    every one: this runs for every file on the volume, not just the matches.

    `path`, the entry the walk is at: one whose name ends in a space or a dot
    is noted for _scan_done's WARNING (A-098, 2.31.1-dev12). Windows cannot
    open such a name (it drops the space or the dot), so the files in such a
    folder were left out without a word, exit 0. One character looked at per
    entry."""
    if path is not None and os.fspath(path)[-1:] in (" ", "."):
        st.setdefault("odd", []).append(path)
    st["scanned"] += 1
    if st["scanned"] % g._SCAN_CHECK_INTERVAL:
        return
    now = time.monotonic()
    if now < st["next"]:
        return
    if not st["announced"]:
        g.logger.info(f"Searching for files under {st['root']} -- a large or "
                    f"network drive can take a while...")
        st["announced"] = True
    g.logger.info(f"  Scanned {st['scanned']} entries, {found} match(es) so far "
                f"({now - st['t0']:.0f}s)")
    st["gap"] = min(st["gap"] * g._SCAN_REPORT_FACTOR, g._SCAN_REPORT_MAX)
    st["next"] = now + st["gap"]


def _scan_done(g, st, found):
    """Close the report, but only if one was ever opened; then the WARNING
    for the names _scan_tick noted (A-098)."""
    if st["announced"]:
        g.logger.info(f"  Scan finished: {found} match(es) from {st['scanned']} "
                    f"entries in {time.monotonic() - st['t0']:.0f}s")
    if st.get("odd"):
        _warn_unopenable_names(g, st["odd"])


def _warn_unopenable_names(g, paths) -> None:
    """One WARNING for the folders (or files) whose name ends in a space or a
    dot (A-098, 2.31.1-dev12): Windows cannot open such a name, so what is in
    them is not seen, or fails. Once per run for each name: the script's
    _UNOPENABLE_NAMES_SAID (run state, emptied per run) keeps the ones said,
    so the transcoder's several walks of one tree say it once. The exit code
    does not change."""
    said = _script_get(g, "_UNOPENABLE_NAMES_SAID")
    new = []
    for p in paths:
        key = os.path.normcase(os.fspath(p))
        if said is not None:
            if key in said:
                continue
            said.add(key)
        new.append(os.fspath(p))
    if not new:
        return
    g.logger.warning(
        f"{len(new)} folder(s) or file(s) whose name ends in a space or a dot: Windows "
        f"cannot open such a name, so the files in them are not seen by this run (or "
        f"fail). Rename them to include them:")
    for p in new[:_RECAP_MAX]:
        g.logger.warning(f"  -> {p}")
    if len(new) > _RECAP_MAX:
        g.logger.warning(f"  -> ... and {len(new) - _RECAP_MAX} more")


def _batch_read_tick(g, st, done: int) -> None:
    """Between two batches of a planning-time read: "<label>: N/M read" once
    the read is slow, quiet while it is fast (W-A of the 2026-11-03 audit).
    A busy disk made one 400-file batch take minutes (#537), and these reads
    printed nothing until they finished: the wrapper, which stops a child
    that prints nothing for its idle timeout, took a long planning phase for
    a hung child. Same pacing as _scan_tick."""
    if not 0 < done < st["total"]:
        return
    now = time.monotonic()
    if now < st["next"]:
        return
    elapsed = now - st["t0"]
    left = max(0.0, elapsed / done * (st["total"] - done))
    eta = f"~{left / 60:.0f} min left" if left >= 60 else f"~{left:.0f}s left"
    g.logger.info(f"  {st['label']}: {done}/{st['total']} read ({elapsed:.0f}s, {eta})")
    st["gap"] = min(st["gap"] * g._SCAN_REPORT_FACTOR, g._SCAN_REPORT_MAX)
    st["next"] = now + st["gap"]


def _same_file_bytes(a, b) -> bool:
    """Same size and same MD5 (rc8, L4). A file that cannot be read: False."""
    try:
        if os.path.getsize(a) != os.path.getsize(b):
            return False
        return md5_of_file(Path(a)) == md5_of_file(Path(b))
    except OSError:
        return False


def _rename_into_place(tmp_path, final_path, may_replace) -> None:
    """The last step of every swap: os.replace when the final name may be
    replaced, else os.rename, which on Windows refuses an existing target
    (FileExistsError) — a file that appears at the final name in between is
    never replaced (#615; _swap_into_place and _promote_from_staging, A-018)."""
    if os.name == "nt" and not may_replace:
        os.rename(str(tmp_path), str(final_path))
        return
    os.replace(str(tmp_path), str(final_path))


def _promote_from_staging(g, write_path, final_path, changed=None) -> bool:
    """Move one finished output out of staging. True when it landed.

    The move goes to a temp file IN THE DESTINATION FOLDER first and only then
    to the final name (E6/X3 of the 2026-10-08 audit): a copy straight onto an
    existing output truncates it first, and a kill or power cut mid-copy left
    the old archive destroyed and a partial file with a fresh mtime that smart
    sync then treats as up to date forever. The final name holds either the
    old file or the complete new one, never a mix. The steps (R3: A-018, A-019,
    the owner's decision #12):

    1. os.rename into the temp. It works = one volume: the bytes cannot
       change, nothing to compare. It fails = another volume (or a path a
       rename does not cross; the volume's serial number is NOT asked: a
       share of the same disk, \\\\localhost\\C$, has the same one and a
       rename still fails — A-019): shutil.copy2, then the copy is compared
       with the staged file (size + MD5) — in a run that deletes always
       (#749: the gates proved the STAGED file), in any other run unless the
       script's VERIFY_STAGING_COPY is off. A copy that differs is a MOVE
       FAILED, the staged file kept.
    2. The final name is checked again with the caller's checker `changed`
       (final_path -> the reason it must not be written now, or None): the
       caller checked BEFORE the move, and a copy to another volume takes
       long enough for another run to write that name (A-018). A reason =
       the move is undone (the temp renamed back into staging, or the copy
       removed) and MOVE FAILED, kept in staging.
    3. _rename_into_place: an output that was not there when the move began
       is renamed in without replacing (a file that appears meanwhile is not
       replaced: the same undo); one that was there (and that the checker
       accepted) is replaced.
    4. Only then, on the copy route, is the staged file removed: the only
       complete copy is never gone before the final name holds it.

    When a step raises, the staged file is still there (the rename route: the
    temp is renamed back): the temp, complete or partial, is removed and the
    destination was never touched. Only when the staged file is gone too is a
    complete temp put in place (it is the only copy left). A destination
    volume that is simply FULL also has to stop the run rather than produce
    one MOVE FAILED line per remaining file, which is what the disk-full
    abort exists for.
    """
    try:
        size = write_path.stat().st_size
    except OSError:
        size = 0
    tmp = final_path.parent / f"{uuid.uuid4().hex}_{final_path.name}.tmp"
    # Step 3's rule: an output that was not there when the move began is never
    # replaced, whatever appears there meanwhile (_swap_into_place's rule for
    # an output planned as absent; it holds without a checker too).
    # Round 123 (the checker's N-2): an output name that cannot be looked at
    # is neither "there" nor "not there": the move does not begin.
    _final_state = _path_state(final_path)
    if _final_state == PATH_UNREADABLE:
        g.logger.error(f"  MOVE FAILED, kept in staging | {write_path.name} -> "
                       f"{final_path} | the output path cannot be looked at (access "
                       f"denied, a drive not ready?); nothing was overwritten")
        return False
    existed = _final_state == PATH_PRESENT
    renamed = False          # the temp IS the staged file (one volume)
    placed = False           # the final name holds the output (step 3 done)
    compare = False

    def _undo(why):
        g.logger.error(f"  MOVE FAILED, kept in staging | {write_path.name} -> "
                       f"{final_path} | {why} — nothing was overwritten")
        if renamed:
            try:
                os.rename(str(tmp), str(write_path))
            except OSError as e2:
                g.logger.error(f"    The output is at {tmp} ({e2}): move it back into "
                               f"staging or out of that folder — a run that writes "
                               f"{final_path.name} removes it once it is older than "
                               f"{g._STAGING_MIN_AGE_SECONDS} s.")
        else:
            try:
                tmp.unlink()
            except OSError:
                pass
        return False

    try:
        final_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.rename(str(write_path), str(tmp))
            renamed = True
        except OSError:
            if _path_state(write_path) != PATH_PRESENT:
                raise
            # rc8 (Fable's L4) and R3 (#12): a move to another volume is a
            # copy; the copy is compared with the staged file BEFORE the
            # staged file goes and before the copy replaces anything.
            compare = bool(g.DELETE_SOURCE) or bool(g.VERIFY_STAGING_COPY)
            shutil.copy2(str(write_path), str(tmp))
            if compare and not _same_file_bytes(write_path, tmp):
                g.logger.error(f"  MOVE FAILED, kept in staging | {write_path.name} -> "
                               f"{final_path} | the copy in the destination folder is not "
                               f"the staged file byte for byte (a damaged copy)")
                try:
                    tmp.unlink()
                except OSError:
                    pass
                return False
        why = changed(final_path) if changed is not None else None
        if why:
            return _undo(why)
        # What was there may have been set aside just now (the checker's doing):
        # the place is then an empty one, and nothing is replaced there.
        existed = existed and _path_state(final_path) != PATH_ABSENT
        try:
            _rename_into_place(tmp, final_path, existed)
        except FileExistsError:
            return _undo("a file appeared at the output path while the file was moved "
                         "(another run writing the same folder?)")
        placed = True
        if not renamed:
            try:
                write_path.unlink()
            except OSError as e2:
                g.logger.warning(f"  The staged copy {write_path.name} could not be removed "
                                 f"({e2}); the output is in place at {final_path}")
        return True
    except OSError as e:
        g.logger.error(f"  MOVE FAILED, kept in staging | {write_path.name} -> "
                       f"{final_path} | {e}")
        if renamed:
            try:
                os.rename(str(tmp), str(write_path))
            except OSError as e2:
                g.logger.error(f"    The COMPLETE output is at {tmp} ({e2}): move it back "
                               f"into staging or rename it to {final_path.name} — a run "
                               f"that writes {final_path.name} removes it once it is "
                               f"older than {g._STAGING_MIN_AGE_SECONDS} s.")
            g._abort_if_disk_full(final_path.parent, size)
            return False
        try:
            landed = tmp.stat().st_size
        except OSError:
            landed = None
        # Round 123 (the checker's N-2): a staged file that cannot be looked
        # at is not "gone": both copies stay where they are.
        _staged = _path_state(write_path)
        if landed is not None and _staged == PATH_UNREADABLE:
            g.logger.error(f"    The staged file {write_path} cannot be looked at, and "
                           f"the copy at {tmp} is left as it is: neither is removed nor "
                           f"put in place.")
        elif landed is not None:
            if _staged == PATH_PRESENT:
                try:
                    tmp.unlink()
                    g.logger.error("    Removed the copy in the destination folder; the "
                                   "destination was never touched and the complete "
                                   "output is still in staging.")
                except OSError as e2:
                    g.logger.error(f"    Could NOT remove the copy {tmp} ({e2}); the "
                                   f"destination itself was never touched.")
            elif size > 0 and landed == size:
                # The staged file is gone: this temp is the only copy left.
                why = changed(final_path) if changed is not None else None
                if why:
                    g.logger.error(f"    The COMPLETE output is at {tmp}: the output name "
                                   f"changed meanwhile ({why}) — move it where it belongs.")
                else:
                    try:
                        _rename_into_place(tmp, final_path, existed)
                        g.logger.error("    The copy itself finished — the destination "
                                       "now holds the COMPLETE output.")
                    except OSError as e2:
                        g.logger.error(f"    The COMPLETE output is at {tmp}: rename it to "
                                       f"{final_path.name} once the problem is fixed ({e2}) "
                                       f"— a run that writes {final_path.name} removes it "
                                       f"once it is older than "
                                       f"{g._STAGING_MIN_AGE_SECONDS} s.")
            else:
                g.logger.error(f"    The staged file is gone and the copy at {tmp} is "
                               f"incomplete ({landed} of {size} bytes).")
        g._abort_if_disk_full(final_path.parent, size)
        return False
    except BaseException:
        # R3-S5 (2.31.1-dev11): anything else — a checker that raised, a
        # KeyboardInterrupt — before the final name holds the output undoes
        # the move like a refusal does (the temp back into staging, or the
        # copy removed and the staged file kept), then goes on as it came. A
        # temp left with the output's name in the destination folder is what
        # this prevents.
        if not placed:
            if renamed:
                try:
                    os.rename(str(tmp), str(write_path))
                except OSError as e2:
                    try:
                        g.logger.error(f"    The COMPLETE output is at {tmp} ({e2}): move "
                                       f"it back into staging.")
                    except Exception:
                        pass
            else:
                try:
                    tmp.unlink()
                except OSError:
                    pass
        raise


def _clean_staging(g, staging_dir):
    """Delete leftovers that have been idle long enough to be nobody's.

    Deliberately runs BEFORE the batch, not after: sweeping at the end would
    delete this run's own failures, which are the evidence the KEEP path exists
    to preserve. Sweeping first clears the previous runs' orphans instead.
    """
    if not staging_dir:
        return 0, 0
    if g._staging_used_by_another_run(staging_dir):
        g.logger.warning(f"Staging: another run is using {staging_dir} — nothing swept "
                       f"(its outputs may be waiting there for their folder to finish)")
        return 0, 0
    found, _ = g._staging_leftovers(staging_dir)
    if not found:
        return 0, 0
    cutoff = time.time() - g._STAGING_MIN_AGE_SECONDS
    removed, freed = 0, 0
    for f in found:
        try:
            st = f.stat()
            # Its NEWEST date (A-089): a copy2 made now has an old mtime.
            if _newest_file_time(st) > cutoff:
                continue        # young enough that a live run may own it
            size = st.st_size
            f.unlink()
        except OSError as e:
            g.logger.warning(f"  Could not remove staging leftover {f.name}: {e}")
            continue
        removed += 1
        freed += size
    if removed:
        g.logger.info(f"Staging: removed {removed} leftover file(s), freed {g._fmt_size(freed)}")
    return removed, freed


def _sweep_orphan_temps(g, finals):
    """Remove the leftover temps of these output paths (name or stem form:
    '<uuid>_photo.jxl.tmp', '<uuid>_photo.tmp', a temp of a temp). Returns how
    many were removed; a folder or file that cannot be read is skipped.

    Only a temp older than the script's _STAGING_MIN_AGE_SECONDS by its
    NEWEST date (_newest_file_time; A-097, 2.31.1-dev11): the name alone took
    the live temp of another tool's run (the decoder swept the recompressor's
    in-place re-encode, 2 s old). A younger one stays, with one INFO line per
    folder; a later run removes it."""
    names = {}
    for f in finals:
        if f is None:
            continue
        f = Path(f)
        names.setdefault(f.parent, set()).update((f.name, f.stem))
    removed = 0
    cutoff = time.time() - g._STAGING_MIN_AGE_SECONDS
    for folder, wanted in names.items():
        try:
            entries = list(os.scandir(folder))
        except OSError:
            continue
        young = 0
        for e in entries:
            m = g._ORPHAN_TEMP_RE.match(e.name)
            if not m or m.group(1) not in wanted:
                continue
            try:
                if not e.is_file(follow_symlinks=False):
                    continue
                if _newest_file_time(os.stat(e.path)) > cutoff:
                    young += 1
                    continue
                os.unlink(e.path)
            except OSError as exc:
                g.logger.warning(f"Could not remove a leftover temp: {e.path} ({exc})")
                continue
            removed += 1
            g.logger.info(f"Removed a leftover temp from an interrupted run: {e.path}")
        if young:
            g.logger.info(f"{young} temp(s) of these outputs in {folder} left: younger than "
                          f"{g._STAGING_MIN_AGE_SECONDS} s, they may belong to a run in "
                          f"progress; a later run removes them")
    return removed


def _recorded_originals_of(folders) -> list:
    """Round M2 (m3 of the M1 check): the paths the record of sent originals
    of each of these folders names (SENT_LEDGER_FILE), for the orphan sweep
    (_sweep_orphan_temps): a copy a kill cut short stays a temp
    `<uuid>_<stem>.tmp` beside its JXL, and once its source has moved no run
    plans that photo's output any more. A folder without a record gives
    nothing; one whose record cannot be read is skipped."""
    out, seen = [], set()
    for folder in folders:
        if folder is None:
            continue
        key = os.path.normcase(os.path.abspath(str(folder)))
        if key in seen:
            continue
        seen.add(key)
        if _path_state(os.path.join(str(folder), SENT_LEDGER_FILE)) != PATH_PRESENT:
            continue
        out.extend(Path(str(folder)) / e["name"] for e in _ledger_read(folder).values())
    return out


def _report_staging_leftovers(g, staging_dir):
    """Say what is still sitting in staging, so the leak cannot stay invisible."""
    if not staging_dir:
        return
    found, total = g._staging_leftovers(staging_dir)
    if not found:
        return
    g.logger.warning(f"Staging holds {len(found)} leftover file(s) ({g._fmt_size(total)}) "
                   f"in {staging_dir}")
    for f in sorted(found)[:5]:
        g.logger.warning(f"    {f.name}")
    if len(found) > 5:
        g.logger.warning(f"    ... and {len(found) - 5} more")
    if g._staging_used_by_another_run(staging_dir):
        # rc8 (Fable's C6): a live run's outputs wait there for their folder.
        g.logger.warning("  Another run is using this staging folder: some of these are "
                         "its outputs, waiting for their folder to finish; the others are "
                         "outputs whose conversion failed, kept for inspection. Pass "
                         "--clean-staging on a later run to sweep the older ones.")
    else:
        g.logger.warning("  These are outputs whose conversion failed, kept for inspection. "
                         "Pass --clean-staging on a later run to sweep the older ones.")


def _holds_staging(g, fn):
    """Run `fn` holding TEMP2_DIR (read at call time) as in use (#578): its
    outputs wait in staging until their destination folder is complete."""
    def wrapper(*args, **kwargs):
        with g._staging_hold(g.TEMP2_DIR):
            return fn(*args, **kwargs)
    wrapper.__name__ = fn.__name__
    wrapper.__doc__ = fn.__doc__
    wrapper.__wrapped__ = fn
    return wrapper


def _flush_to_disk(g, path) -> bool:
    """Force `path`'s data to the disk (#617). False when it cannot be done:
    the delete gates then keep the source — a file that only exists in the
    OS cache does not justify an irreversible delete. The flush needs write
    access: a read-only output (an archive the owner protected) keeps its
    source too, and the reason is logged."""
    try:
        fd = os.open(str(path), os.O_RDWR | getattr(os, "O_BINARY", 0))
    except OSError as e:
        g.logger.warning(f"  could not open {Path(path).name} to flush it to disk "
                       f"(read-only or in use?): {e}")
        return False
    try:
        os.fsync(fd)
        return True
    except OSError as e:
        g.logger.warning(f"  could not flush {Path(path).name} to disk: {e}")
        return False
    finally:
        os.close(fd)


def _abort_if_disk_full(g, write_dir, needed):
    """Latch an abort when `write_dir` can no longer take a `needed`-byte file.

    Only ever called from a failure path, so a healthy run never pays for the
    stat. A volume that cannot be queried returns False: "cannot tell" must
    never be reported to the user as "disk full".
    """
    try:
        free = shutil.disk_usage(write_dir).free
    except OSError:
        return False
    required = max(int(needed or 0), g._MIN_FREE_BYTES)
    if free >= required:
        return False
    g._signal_abort(f"no space left on {write_dir} "
                  f"({free // (1024 * 1024)} MB free, "
                  f"needs at least {required // (1024 * 1024)} MB)")
    return True


# === The log ===


def _utf8_console():
    """stdout and stderr in UTF-8 (an unencodable character becomes '?'),
    from the first line of a script's main(): redirected to a file or read
    through a pipe (the wizard's), they are the Windows code page, and
    argparse's --help or error, or a message printed before setup_logger,
    that held a character outside it — a Japanese folder name in a setting
    or a path — ended in a UnicodeEncodeError traceback (#661). setup_logger
    does the same for stdout."""
    for stream in (sys.stdout, sys.stderr):
        try:
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def setup_logger(g):
    """The script's logger (named g._LOGGER_NAME): a new log file in g.LOG_DIR
    and the console. Sets g.logger and returns the log file's path; the last
    line names the file (g._LOG_SAVED_LABEL, "Log saved to" by default).

    The logger and the file are at DEBUG, the console at INFO (#651: at INFO
    the logger dropped every debug line before the file could see it). A
    second call in the same process (tests, a script driving another)
    replaces the handlers instead of doubling every line. No delete summary
    here: this runs before anything is deleted, and a line of zeros reads
    like a result.

    A --serve process (g._SERVE_LOG set) keeps ONE log for all its jobs: each
    job's main() gets that file back and the handlers stay as they are."""
    serve_log = _script_get(g, "_SERVE_LOG")
    if serve_log:
        return serve_log
    g.LOG_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    # PID suffix: two children of the same script started in the same second
    # (two manifest entries) would otherwise open the SAME file in append;
    # the counter covers a same-process repeat inside that second.
    n = 0
    while True:
        log_file = g.LOG_DIR / f"{timestamp}_{os.getpid()}{('_' + str(n)) if n else ''}.log"
        if not log_file.exists():
            break
        n += 1

    log = logging.getLogger(g._LOGGER_NAME)
    g.logger = log
    log.setLevel(logging.DEBUG)

    for handler in log.handlers[:]:
        log.removeHandler(handler)

    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    # stdout in UTF-8, or a Japanese folder name turns into mojibake on the
    # Windows console.
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)

    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s", "%H:%M:%S")
    fh.setFormatter(fmt)
    ch.setFormatter(fmt)

    log.addHandler(fh)
    log.addHandler(ch)
    log.info(f"{g.TOOLKIT_NAME} {g.TOOLKIT_VERSION} | {Path(g.__file__).name}")
    g._log_settings_overlay()
    _log_programs(g)
    log.info(f"{_script_get(g, '_LOG_SAVED_LABEL', 'Log saved to')}: {log_file}")
    return log_file


# How many failed files the end-of-run recap names (the rest: a count).
_RECAP_MAX = 10


def _log_failure_recap(g, failures) -> None:
    """The files that failed, once more at the end of the run, for whoever
    reads only the last lines (a console, a scheduled task's window, a log's
    tail): `Errors (N):` and `  -> name: reason` for the first _RECAP_MAX.
    WARNING, not ERROR: each failure already logged its own ERROR line, and
    photo-backup counts the lines that start with ERROR. Not with
    --summary-json (each emit_summary_json calls this only then): the
    wizard prints its own list from the summary."""
    failures = list(failures or [])
    if not failures:
        return
    g.logger.warning(f"Errors ({len(failures)}):")
    for item in failures[:_RECAP_MAX]:
        name, reason = (item if isinstance(item, (tuple, list)) and len(item) == 2
                        else (item, ""))
        reason = " ".join(str(reason).split())
        # The file as the run recorded it (its path, where it has one): two
        # files of one name in two event folders (modes 6/7) must not look alike.
        # A long reason keeps its start and its end, where the cause is.
        g.logger.warning(f"  -> {name}: {_cut_middle(reason, 300)}")
    if len(failures) > _RECAP_MAX:
        g.logger.warning(f"  ... and {len(failures) - _RECAP_MAX} more (each one above)")


# === The list of every photo that did not become a perfect output (round 126) ===
#
# The owner's decision of 2026-12-18 (AI_tools 261218_imperfect_jxl_decision,
# section 9, "Rodada 1"): every source whose output is not a perfect copy --
# picture or metadata left out, an error, a source a gate kept -- is named,
# with a class, a reason, its output and what was done, in five places: a
# block at the end of the run (WARNING, never ERROR: photo-backup reads the
# lines that start with ERROR), the `not_perfect` key of --summary-json and
# of a serve answer, the wizard's summary, a file in the destination folder
# (NOT_PERFECT_FILE) and, for classes A and B, a mark in the JXL itself
# (jxlphoto-leftout:, LEFTOUT_PREFIX). Nothing here deletes, keeps or
# refuses anything: it only says what the run already did. Exit codes do not
# change. Run state in each script: _NOT_PERFECT (filled by
# _note_not_perfect), _NOT_PERFECT_HANDLED (the sources this run planned, by
# _note_handled) and _NOT_PERFECT_LAST (the entries of the run that ended,
# for a serve answer), all three in _SERVE_FILE_CACHES and reset per run
# (_reset_not_perfect).

# The classes: fixed English names in the JSON, in this order on screen.
NP_PICTURE = "picture_left_out"         # B: layers, pages, SubIFD, gain map
NP_METADATA = "metadata_left_out"       # A: only metadata, the picture whole
NP_UNEXPECTED = "metadata_unexpected"   # C: the metadata check's error
NP_PIXELS = "pixels"                    # D: round trip, PSNR, not comparable
NP_DAMAGED = "damaged"                  # E: a damaged or cut source
NP_UNSUPPORTED = "unsupported"          # F: a kind of file not supported
NP_ENVIRONMENT = "environment"          # G: a tool, the disk, Ctrl+C
NP_SAFETY = "safety_gate"               # H: a safety rule kept or refused it
NP_POLICY = "policy"                    # I: a rule chosen, or no gain
NP_UNVERIFIED = "not_verified"          # J: nobody compared the pixels
# class -> (title on screen, what it means, retry?)
_NP_CLASSES = {
    NP_PICTURE: ("picture content left out",
                 "the output is written, but part of the picture is not in it; the "
                 "source is kept", "no: this route cannot carry it"),
    NP_METADATA: ("only metadata left out",
                  "the output is written and its picture is whole; a piece of metadata "
                  "is not in it; the source is kept", "no: this route cannot carry it"),
    NP_UNEXPECTED: ("unexpected metadata difference",
                    "no output: the metadata check found a difference no rule expects "
                    "(a bug of the toolkit: please report it)", "report it"),
    NP_PIXELS: ("pixels",
                "the pixel check failed, or could not be made; the source is kept",
                "yes: the next run tries again"),
    NP_DAMAGED: ("damaged or cut source", "not converted: the source is damaged or cut "
                 "short", "not with this version"),
    NP_UNSUPPORTED: ("not supported", "not converted: this kind of file is not supported",
                     "not with this version"),
    NP_ENVIRONMENT: ("environment", "a tool, the disk or the system failed, or the run "
                     "was stopped", "yes: run again"),
    NP_SAFETY: ("kept or refused by a safety rule", "the photo is fine; a safety rule "
                "kept it or refused to write (the reason says what to do)",
                "with another option"),
    NP_POLICY: ("policy or no gain", "a rule chosen for this run, or no gain",
                "with another option"),
    # Round 127 (m3 of round 126's last check): what this class lists since
    # round 126's fix pass 2 -- an up-to-date JXL whose marks could not be
    # read, never "nobody compared its pixels".
    NP_UNVERIFIED: ("not verified", "an up-to-date JXL whose marks could not be read (a "
                    "damaged box): whether it left something out is not known",
                    "check the JXL"),
}
# The mark in a JXL of class A or B: jxlphoto-leftout:<picture|metadata>:<what>
# (<what>: short words joined by '-', no spaces). photo-backup will keep the
# TIFF too for "picture" (round 3 of the plan, JP-25), not for "metadata".
LEFTOUT_PREFIX = "jxlphoto-leftout:"
LEFTOUT_KINDS = {"picture": NP_PICTURE, "metadata": NP_METADATA}
# The file in a destination folder that names its imperfect photos. Never a
# source of any finder (no image extension), never a temp (_ORPHAN_TEMP_RE).
NOT_PERFECT_FILE = "jxlphoto_not_perfect.txt"
_NOT_PERFECT_HEADER = "# jxl-photo: photos of this folder that did not become a perfect copy"
# The metadata check's groups that are picture, not metadata (a reported
# difference of these is class B on the list), and the keys that are
# picture in a group that is not (round 126 fix pass, m1: a TIFF's
# Photoshop layers, tag 37724, were listed twice, once as "only metadata").
_NP_PICTURE_GROUPS = frozenset({"pages"})
_NP_PICTURE_KEYS = frozenset({("IFD0", "37724"), ("tifftag", "37724")})
# How many names of each class the block at the end of a run shows.
_NP_BLOCK_MAX = 10
# How many entries --summary-json and a serve answer carry.
_NP_JSON_MAX = 200
_NOT_PERFECT_LOCK = threading.Lock()


def _np_key(path) -> str:
    return os.path.normcase(os.path.abspath(str(path)))


def _np_is_picture_diff(d) -> bool:
    """Is a reported difference (path, group, key, kind, why) picture, not
    metadata?"""
    return d[1] in _NP_PICTURE_GROUPS or (str(d[1]), str(d[2])) in _NP_PICTURE_KEYS


def _reset_not_perfect(g) -> None:
    """Empty the run's list (each script's main() calls it with its other
    run-state resets)."""
    with _NOT_PERFECT_LOCK:
        g._NOT_PERFECT.clear()
        g._NOT_PERFECT_HANDLED.clear()
        g._NOT_PERFECT_LAST.clear()


def _note_not_perfect(g, source, cls, reason, output=None, action=None) -> None:
    """Record that `source` did not become a perfect output: its class
    (NP_*), the reason (the text the log already says), its output (written
    or planned; None when there is none) and what was done ("JXL written,
    source kept", "not converted", ...). One entry per (source, class): the
    first reason stays, a later call fills in the output and the action.
    Thread-safe; never raises (a list must never stop a run)."""
    try:
        if cls not in _NP_CLASSES or source is None:
            return
        key = (_np_key(source), cls)
        reason = " ".join(str(reason or "").split())
        with _NOT_PERFECT_LOCK:
            e = g._NOT_PERFECT.get(key)
            if e is None:
                g._NOT_PERFECT[key] = {"file": str(source), "class": cls,
                                       "reason": reason,
                                       "output": "" if output is None else str(output),
                                       "action": action or ""}
                return
            if output is not None and (not e["output"] or _np_is_temp(g, e["output"])):
                e["output"] = str(output)
            if action:
                e["action"] = action
    except Exception:
        pass


def _np_is_temp(g, path) -> bool:
    """A run's own temp (`<uuid>_<name>.tmp`, _ORPHAN_TEMP_RE): never the
    output an entry names (the metadata check reads the temp before the
    swap)."""
    rx = _script_get(g, "_ORPHAN_TEMP_RE")
    return bool(rx is not None and path and rx.match(Path(str(path)).name))


def _np_has_class(g, source, classes) -> bool:
    """Has `source` an entry of one of `classes` on the run's list?"""
    key = _np_key(source)
    with _NOT_PERFECT_LOCK:
        return any(k == key and c in classes for (k, c) in g._NOT_PERFECT)


def _note_kept(g, source, cls, reason, output=None) -> None:
    """A delete gate's KEEP: the source's entry of class `cls` with action
    "source kept". `cls` None: the source already has its entries (a
    finding said before, _record_unarchived): their action becomes "source
    kept" -- every gate names the photo it kept."""
    _aside_note_stay(g, source, reason, cls)
    if cls is not None:
        _note_not_perfect(g, source, cls, reason, output=output, action="source kept")
        return
    try:
        key = _np_key(source)
        with _NOT_PERFECT_LOCK:
            found = [e for (k, _c), e in g._NOT_PERFECT.items() if k == key]
            for e in found:
                e["action"] = "source kept"
        if not found:
            _note_not_perfect(g, source, NP_METADATA, reason, output=output,
                              action="source kept")
    except Exception:
        pass


# What a delete gate's KEEP line says about the class (_keep_class), read from
# words. Round 127 fix pass 2 (B1 of its check): words never give a class
# that sends an original (A to F): a photo named "damaged.tif" or a page
# output "damaged_page1.jxl" turned a safety refusal into "damaged", which
# is sent. A class that sends comes only from where the finding is made
# (_note_not_perfect with its class, _NPFailure); words give G (the
# environment) or H (a safety rule), never anything else.
_NP_KEEP_RULES = (
    (NP_ENVIRONMENT, re.compile(r"\b(?:interrupted|could not delete|flushed|cannot be looked "
                                r"at|never left staging|final output missing|integrity check|"
                                r"source changed|could not be read|check itself failed|"
                                r"marks could not be read)\b", re.I)),
    (NP_SAFETY, re.compile(r"\b(?:refus\w*|belongs to another|another source|provenance|"
                           r"MASTER_MAX_DISTANCE|overwrite guard)\b", re.I)),
)


def _keep_words_class(reason):
    """G or H when a KEEP reason's words say so, else None -- pure. Never a
    class that sends (B1 of round 127's second check)."""
    text = str(reason or "")
    for cls, rx in _NP_KEEP_RULES:
        if rx.search(text):
            return cls
    return None


def _keep_class(reason) -> str:
    """The class of a delete gate's KEEP reason read from its words: G or H
    only (a gate kept a sound photo: H unless the words say the environment)
    -- pure."""
    return _keep_words_class(reason) or NP_SAFETY


def _np_reason_words(reason, *paths) -> str:
    """A reason without the paths and file names it quotes (round 127 fix
    pass, B3 of its check): a folder named "Damaged negatives" or a file
    named "truncated.tif" made a guard's refusal (H) read as a damaged
    source (E), and E is sent. Every given path, each of its parent folders
    (whole paths: _without_paths) and its file name with its extension (a
    whole token, never a stem: "a" is a word) are taken out before the class
    is read -- pure."""
    text = str(reason or "")
    whole, names = [], []
    for p in paths:
        if not p:
            continue
        try:
            q = Path(os.path.abspath(str(p)))
        except (OSError, ValueError):
            continue
        whole.append(str(p))
        whole += [str(a) for a in [q] + list(q.parents) if len(str(a)) > 3]
        names.append(q.name)        # with its extension: never a bare word

    text = _without_paths(text, *whole)
    for n in sorted({n for n in names if n and "." in n}, key=len, reverse=True):
        text = re.sub(r"(?<![\w.])" + re.escape(n) + r"(?![\w])", " ", text, flags=re.I)
    return text


def _note_kept_line(g, source, line, output=None) -> None:
    """A delete gate's KEEP line (" KEEP (<reason>) | <name>"), as the line
    the log already says: the reason taken from it and its class read from
    it (_keep_class). Every KEEP of the transcoder, the recompressor and the
    decoder calls it right after its line; never raises."""
    try:
        text = " ".join(str(line).split())
        i = text.find("KEEP (")
        if i >= 0:
            inner = text[i + len("KEEP ("):]
            cut = inner.rfind(") |")
            text = inner[:cut] if cut >= 0 else inner.rstrip(")")
        elif "KEPT" in text:
            # The decoder's "KEPT <n> source(s) | <name> | <reason>".
            parts = text.split(" | ")
            text = " | ".join(parts[2:]) if len(parts) > 2 else parts[-1]
        # B3 of the round 127 check: the class from the reason's own words,
        # without the paths; fix pass 2 (B1): words give only G or H. A source
        # the run has already classed (its finding recorded where it was
        # made) keeps its classes and is marked kept; words add G or H only
        # when they say so (they may only hold an original back).
        words = _np_reason_words(text, source, output)
        key = _np_key(source)
        with _NOT_PERFECT_LOCK:
            known = any(k == key for (k, _c) in g._NOT_PERFECT)
        cls = _keep_words_class(words)
        if known:
            _note_kept(g, source, None, text, output=output)
            if cls is not None:
                _note_kept(g, source, cls, text, output=output)
        else:
            _note_kept(g, source, cls or NP_SAFETY, text, output=output)
    except Exception:
        pass


def _note_handled(g, pairs) -> None:
    """The (source, output) pairs this run planned: the output folder an
    entry without an output goes to (an error's planned output), and the
    sources whose old lines in a NOT_PERFECT_FILE this run replaces."""
    try:
        # Round 127: the source's own spelling, for the originals a run
        # sends (a script that sends has _SEND_STATE).
        names = _script_get(g, "_SEND_STATE")
        with _NOT_PERFECT_LOCK:
            for src, out in pairs:
                if src is not None and out is not None:
                    g._NOT_PERFECT_HANDLED[_np_key(src)] = str(out)
                    if names is not None:
                        names.setdefault("sources", {})[_np_key(src)] = str(src)
    except Exception:
        pass


# What an error's reason says about its class (_failure_class), read from
# words: since round 127's fix pass 2 (B1 of its check) only H (a safety
# rule refused it) or G (anything else: a tool, the disk). A class that sends
# an original (C to F) comes only from where the error is raised:
# _NPFailure(cls, message) or _note_not_perfect with its class (the
# encoder's and the transcoder's unsupported, damaged, pixel and metadata
# errors, _note_failure_class).
_NP_FAILURE_RULES = (
    (NP_SAFETY, re.compile(r"\b(?:refus\w*|belongs to another|another source|provenance|"
                           r"MASTER_MAX_DISTANCE|overwrite guard)\b", re.I)),
)


def _failure_class(reason) -> str:
    """The class of an error the run counted that was not classed where it
    was raised: H when its words say a safety rule refused it, else G --
    pure. Never a class that sends."""
    text = str(reason or "")
    for cls, rx in _NP_FAILURE_RULES:
        if rx.search(text):
            return cls
    return NP_ENVIRONMENT


class _ClassedText(str):
    """A reason with the list's class it was decided with (round 127 fix
    pass 3, B3 of its check): a reason quotes the photo's name, so its words
    never decide the class."""

    def __new__(cls, text, np_class):
        obj = str.__new__(cls, text)
        obj.np_class = np_class
        return obj


class _NPFailure(RuntimeError):
    """An error raised with the class of the list it belongs to (round 127
    fix pass 2): the class where the finding is made, never read from the
    words of a message that quotes a path."""

    def __init__(self, np_class, message):
        super().__init__(message)
        self.np_class = np_class


class _NPValueFailure(ValueError):
    """_NPFailure for a check that raised ValueError (its callers catch it)."""

    def __init__(self, np_class, message):
        super().__init__(message)
        self.np_class = np_class


def _note_failure_class(g, source, exc, output=None) -> None:
    """The error `exc` a conversion of `source` raised, on the list with the
    class it was raised with (_NPFailure, _NPValueFailure; a metadata
    mismatch is C). An exception without one is left to _np_entries (G or H
    from its words). Never raises."""
    try:
        cls = getattr(exc, "np_class", None)
        if cls is None and isinstance(exc, _MetadataMismatch):
            cls = NP_UNEXPECTED
        if cls in _NP_CLASSES:
            _note_not_perfect(g, source, cls, str(exc), output=output,
                              action="not converted (error)")
    except Exception:
        pass


# The classes a finding of the run (not a word) gives a source whose
# failure is then not classed again from its words.
_NP_CODED = frozenset({NP_UNEXPECTED, NP_PIXELS, NP_DAMAGED, NP_UNSUPPORTED,
                       NP_ENVIRONMENT, NP_SAFETY})


def _np_entries(g, failures=(), unreadable=()) -> list:
    """Every entry of the run, the errors and the unreadable files included
    (each failure that has no entry of its own class), sorted by class then
    file -- the same list however the run was started (threads finish in any
    order)."""
    with _NOT_PERFECT_LOCK:
        items = {k: dict(v) for k, v in g._NOT_PERFECT.items()}
        handled = dict(g._NOT_PERFECT_HANDLED)

    def _add(cls, name, reason, action):
        key = (_np_key(name), cls)
        if key in items:
            return
        items[key] = {"file": str(name), "class": cls,
                      "reason": " ".join(str(reason or "").split()),
                      "output": "", "action": action}

    # Round 126 fix pass (m4): a source whose conversion failed or was
    # refused has no output this run: an A or B entry the planning (or the
    # metadata check of an output then set aside) made for it would say "the
    # output is written". Only an up-to-date output's own marks stay.
    failed = set()
    for item in list(unreadable or ()) + list(failures or ()):
        name = item[0] if isinstance(item, (tuple, list)) and len(item) == 2 else item
        failed.add(_np_key(name))
    # Fix pass 2 (m5): a policy that writes nothing for the source (the
    # encoder's --multipage-mode skip, a recompressor skip) is the same: no
    # output is written.
    # Round 127 (m1 of round 126's last check): so is an entry of a class
    # that writes nothing -- a dry run's "not converted" of a TIFF it would
    # refuse (CMYK with layers listed "picture content left out ... the
    # output is written" next to it).
    failed |= {k[0] for k, e in items.items()
               if k[1] in (NP_POLICY, NP_UNSUPPORTED, NP_DAMAGED, NP_PIXELS, NP_UNEXPECTED)
               and e["action"].startswith(("not converted", "no output"))}
    for key in [k for k, e in items.items()
                if k[0] in failed and k[1] in (NP_PICTURE, NP_METADATA)
                and not e["action"].startswith("up to date")]:
        del items[key]
    for name, reason in (unreadable or ()):
        # Fix pass 3 (m1 of its check): a file that could not be READ is the
        # environment, by the answer's own start (READ_ERROR_PREFIX).
        _add(NP_ENVIRONMENT if str(reason).startswith(READ_ERROR_PREFIX) else NP_DAMAGED,
             name, reason, "not converted")
    for item in (failures or ()):
        name, reason = (item if isinstance(item, (tuple, list)) and len(item) == 2
                        else (item, ""))
        # B3 of the round 127 check: never a word of the source's or the
        # output's path ("Damaged negatives") for the class; fix pass 2 (B1):
        # an error already classed where it was raised is not classed again,
        # and words give only G or H.
        if any(k[0] == _np_key(name) and k[1] in _NP_CODED for k in items):
            continue
        words = _np_reason_words(reason, name, handled.get(_np_key(name)))
        _add(_failure_class(words), name, reason, "not converted (error)")
    order = {c: i for i, c in enumerate(_NP_CLASSES)}
    out = []
    for e in items.values():
        final = handled.get(_np_key(e["file"]), "")
        if not e["output"] or _np_is_temp(g, e["output"]):
            e["output"] = final
        elif final and os.path.normcase(os.path.dirname(os.path.abspath(e["output"]))) != \
                os.path.normcase(os.path.dirname(os.path.abspath(final))):
            # Round 127 fix pass (B2 of its check): an entry recorded with
            # the STAGED write path (a staging folder) names the planned
            # final output: the original and the list file go to the JXL's
            # folder, never to the staging folder.
            e["output"] = final
        e["retry"] = _NP_CLASSES[e["class"]][2]
        out.append(e)
    out.sort(key=lambda e: (order[e["class"]], os.path.normcase(e["file"])))
    return out


def _log_not_perfect(g, entries) -> None:
    """The block at the end of a run: per class, its title, what it means,
    and the first _NP_BLOCK_MAX names with their reasons. WARNING, never
    ERROR (photo-backup counts the lines that start with ERROR)."""
    if not entries:
        return
    what = _script_get(g, "_NOT_PERFECT_WHAT", "copy")
    g.logger.warning(f"Not a perfect {what} ({len(entries)}):")
    by_class = {}
    for e in entries:
        by_class.setdefault(e["class"], []).append(e)
    for cls, (title, meaning, _retry) in _NP_CLASSES.items():
        group = by_class.get(cls)
        if not group:
            continue
        # Round M2 (m4 of the M1 check): a photo whose source --move-originals
        # deleted is filed under its own meaning, never under "the source is
        # kept".
        kept = [e for e in group if not _np_moved(e)]
        moved = [e for e in group if _np_moved(e)]
        for part, head in ((kept, f"{title} ({len(kept)}): {meaning}"),
                           (moved, f"{title}, original moved ({len(moved)}): "
                                   f"{_np_moved_meaning(meaning)}")):
            if not part:
                continue
            g.logger.warning(f"  {head}")
            for e in part[:_NP_BLOCK_MAX]:
                g.logger.warning(f"    -> {e['file']}: {_cut_middle(e['reason'], 300)}")
            if len(part) > _NP_BLOCK_MAX:
                g.logger.warning(f"    ... and {len(part) - _NP_BLOCK_MAX} more (each one above)")


def _np_moved(e) -> bool:
    """Did --move-originals move this entry's original (its source deleted)?
    The list's action says so (_send_originals)."""
    return "original moved to" in (e.get("action") or "")


def _np_moved_meaning(meaning) -> str:
    """A class meaning said of a photo whose original moved: its "the source
    is kept" is no longer true (round M2, m4 of the M1 check)."""
    moved = ("its original was moved into its JXL's folder (copied, checked, then the "
             "source deleted)")
    if "; the source is kept" in meaning:
        return meaning.replace("; the source is kept", "; " + moved)
    return f"{meaning}; {moved}"


def _np_file_line(e) -> str:
    out = Path(e["output"]).name if e["output"] else "-"
    return " | ".join((e["class"], e["file"], out, e["action"] or "-", e["reason"]))


def _np_parse_line(line):
    """An entry of a NOT_PERFECT_FILE line, or None (a comment, another
    format). A path never holds '|' on Windows."""
    parts = line.rstrip("\r\n").split(" | ", 4)
    if len(parts) != 5 or parts[0] not in _NP_CLASSES:
        return None
    return {"class": parts[0], "file": parts[1], "output": parts[2], "action": parts[3],
            "reason": parts[4], "line": line.rstrip("\r\n")}


def _write_not_perfect_files(g, entries) -> None:
    """One NOT_PERFECT_FILE per destination folder of this run: this run's
    entries for that folder, plus the old lines of the file that still hold
    (_np_old_line_holds). A folder left with nothing removes the file --
    only a file that starts with this toolkit's header (another program's
    file of that name is never touched). Written through a temp and
    os.replace, like every output, and only when its text changes (a re-run
    that changes nothing leaves the folder as it was). Never in a dry run
    nor a serve job (its answer carries the list). A failure is a WARNING,
    never the run's error."""
    try:
        with _NOT_PERFECT_LOCK:
            handled = dict(g._NOT_PERFECT_HANDLED)
        folders = {}
        for e in entries:
            if e["output"]:
                folders.setdefault(os.path.normcase(os.path.dirname(
                    os.path.abspath(e["output"]))), [os.path.dirname(
                        os.path.abspath(e["output"])), []])[1].append(e)
        for out in handled.values():
            d = os.path.dirname(os.path.abspath(out))
            folders.setdefault(os.path.normcase(d), [d, []])
        for _key, (folder, new) in sorted(folders.items()):
            _write_not_perfect_file(g, folder, new, handled)
    except Exception as e:
        g.logger.warning(f"{NOT_PERFECT_FILE}: could not be written ({e})")


def _np_old_line_holds(ent, folder, new_sources, handled, listed_at) -> bool:
    """Does an old line of a NOT_PERFECT_FILE still hold? Not when this run
    listed that source again (its new lines replace it) or the source is
    gone. For a source this run planned but did not list: only while its
    output is there and unchanged since the file was written (a run that
    found it up to date judged nothing; one that wrote it again, or a
    source whose output is missing, is no longer on the list)."""
    k = _np_key(ent["file"])
    if k in new_sources:
        return False
    if _path_state(ent["file"]) == PATH_ABSENT:
        return False                        # the photo is gone: so is its line
    if k not in handled:
        return True                         # this run did not look at it
    out = handled.get(k) or (os.path.join(folder, ent["output"])
                             if ent["output"] not in ("", "-") else "")
    if not out or listed_at is None:
        return False
    try:
        return os.stat(out).st_mtime_ns <= listed_at
    except OSError:
        return False


def _write_not_perfect_file(g, folder, new, handled) -> None:
    path = os.path.join(folder, NOT_PERFECT_FILE)
    state = _path_state(path)
    kept_lines = []
    if state == PATH_UNREADABLE:
        g.logger.warning(f"{NOT_PERFECT_FILE}: {path} cannot be looked at; left as it is")
        return
    if state == PATH_PRESENT:
        try:
            with open(path, encoding="utf-8") as f:
                old = f.read().splitlines()
        except (OSError, UnicodeDecodeError) as e:
            g.logger.warning(f"{NOT_PERFECT_FILE}: {path} cannot be read ({e}); left as it is")
            return
        if not old or old[0] != _NOT_PERFECT_HEADER:
            g.logger.warning(f"{NOT_PERFECT_FILE}: {path} was not written by this toolkit; "
                             f"left as it is")
            return
        new_sources = {_np_key(e["file"]) for e in new}
        try:
            listed_at = os.stat(path).st_mtime_ns
        except OSError:
            listed_at = None
        for line in old[1:]:
            ent = _np_parse_line(line)
            if ent is None:
                continue
            if _np_old_line_holds(ent, folder, new_sources, handled, listed_at):
                kept_lines.append(ent["line"])
    lines = kept_lines + [_np_file_line(e) for e in new]
    if not lines:
        if state == PATH_PRESENT:
            try:
                os.unlink(path)
            except OSError as e:
                g.logger.warning(f"{NOT_PERFECT_FILE}: {path} could not be removed ({e})")
        return
    if state == PATH_ABSENT and not os.path.isdir(folder):
        # Never a folder of its own: a run that wrote nothing there (an
        # error, a refusal) leaves the destination as it was; the list is in
        # the log and the summary.
        return
    text = "\n".join([_NOT_PERFECT_HEADER,
                      "# One line per photo: class | source | output | what was done | "
                      "reason",
                      *lines]) + "\n"
    if state == PATH_PRESENT and "\n".join(old) + "\n" == text:
        return                              # nothing changed: the file stays as it is
    tmp = os.path.join(folder, f"{uuid.uuid4().hex}_{NOT_PERFECT_FILE}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8", newline="\r\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except OSError as e:
        g.logger.warning(f"{NOT_PERFECT_FILE}: {path} could not be written ({e})")
        try:
            os.unlink(tmp)
        except OSError:
            pass


def _finish_not_perfect(g, failures=(), unreadable=(), dry_run=False, summary=False) -> dict:
    """The end of a run's list (each emit_summary_json calls it first): the
    entries, the block on screen and in the log (without --summary-json,
    like _log_failure_recap: the wizard prints its own), the destination
    files (not in a dry run, not in a serve job), and the two keys for
    --summary-json: `not_perfect` (at most _NP_JSON_MAX entries) and
    `not_perfect_truncated`."""
    try:
        entries = _np_entries(g, failures, unreadable)
    except Exception as e:
        g.logger.warning(f"The list of imperfect outputs could not be made ({e})")
        entries = []
    # Round 127: the originals this run sends to their destination folder
    # (--on-imperfect), before the list is said and written: each entry's
    # action says what was done.
    try:
        sent = _send_originals(g, entries, dry_run)
    except Exception as e:      # never stop the end of a run
        g.logger.warning(f"The originals could not be sent ({e})")
        sent = {}
    with _NOT_PERFECT_LOCK:
        g._NOT_PERFECT_LAST.clear()
        g._NOT_PERFECT_LAST.extend(entries)
    if not summary:
        _log_not_perfect(g, entries)
    if not dry_run and _script_get(g, "_SERVE_LOG") is None:
        _write_not_perfect_files(g, entries)
    return {"not_perfect": entries[:_NP_JSON_MAX],
            "not_perfect_truncated": len(entries) > _NP_JSON_MAX,
            **sent}


def _leftout_token(kind, what) -> str:
    """jxlphoto-leftout:<kind>:<what> -- `what` in short words joined by '-'
    (lower case, letters, digits and '-' only) -- pure."""
    slug = re.sub(r"[^a-z0-9]+", "-", str(what).lower()).strip("-") or "content"
    return f"{LEFTOUT_PREFIX}{kind}:{slug[:60]}"


def _leftout_entries(tokens):
    """[(class, what)] of the jxlphoto-leftout tokens in `tokens` -- pure."""
    out = []
    for t in tokens or ():
        t = str(t)
        if not t.startswith(LEFTOUT_PREFIX):
            continue
        kind, _sep, what = t[len(LEFTOUT_PREFIX):].partition(":")
        if kind in LEFTOUT_KINDS:
            out.append((LEFTOUT_KINDS[kind], what.replace("-", " ") or "content"))
    return out


def _xmp_leftout_marks(path):
    """The marks of _read_leftout_marks, or None (cannot tell)."""
    return _read_leftout_marks(path)[0]


class _MarksUnreadable(Exception):
    """A JXL whose boxes cannot be read (round 127, m2 of round 126's last
    check): its marks are not known, and the caller lists it."""


def _read_leftout_marks(path):
    """(marks, why): _xmp_leftout_marks_walk's answer, and None for `why`;
    or (None, why) when the boxes cannot be read (round 126 fix pass 2, m2
    of its check: a damaged box header raised struct.error or ValueError,
    and one up-to-date master stopped a whole --sync run; round 127, m2 of
    round 126's last check: a box past the end of the file, a short read, a
    file of zero bytes or that is not a container, a read error). `why` is
    plain words for the list (m3: never the Python error's text). The
    caller lists such an output as not verified and goes on. A compressed XMP box stays (None, None): cannot tell."""
    try:
        return _xmp_leftout_marks_walk(path), None
    except _MarksUnreadable as e:
        return None, str(e)
    except Exception:           # never stop a run: any failure is "cannot tell"
        return None, "a box of the file is damaged"


def _xmp_leftout_marks_walk(path):
    """The jxlphoto-leftout tokens of a JXL's plain XMP box, read in Python
    (no ExifTool: an up-to-date file of a --sync run costs one open and a
    few reads); [] when there are none, None when the box is compressed
    (cannot tell: nothing is listed). A file whose boxes cannot be read
    raises _MarksUnreadable (round 127, m2)."""
    return _leftout_marks_in(_jxl_plain_xmp(path))


def _leftout_marks_in(xmp):
    """_xmp_leftout_marks_walk's answer for the packet `xmp` -- pure."""
    if xmp is None:
        return None
    return sorted(set(m.decode("utf-8", "replace") for m in re.findall(
        rb"jxlphoto-leftout:[a-z]+:[a-z0-9-]*", xmp)))


def _jxl_plain_xmp(path):
    """The bytes of a JXL's first plain XMP box, read in Python; b"" when it
    has none (a bare codestream too), None when that box is compressed or
    over 16 MB (cannot tell). A file whose boxes cannot be read raises
    _MarksUnreadable."""
    _exif, xmp, why = _jxl_plain_boxes(path, exif=False)
    if why:
        raise _MarksUnreadable(why)
    return xmp


def _jxl_plain_boxes(path, exif=True):
    """(the first Exif box's payload, the first XMP box's bytes, why) of a
    JXL, read in Python in one open. The payload is None without `exif`, when
    there is no such box and when it is compressed or over 16 MB; the XMP is
    _jxl_plain_xmp's answer. `why`: plain words when the boxes cannot be read
    up to the XMP (it is None then); damage behind it only ends the look for
    the EXIF."""
    want = (b"xml ", b"Exif") if exif else (b"xml ",)
    found = {}
    try:
        _jxl_plain_boxes_walk(path, want, found)
    except _MarksUnreadable as e:
        if b"xml " not in found:
            return found.get(b"Exif"), None, str(e)
    return found.get(b"Exif"), found.get(b"xml ", b""), None


def _jxl_plain_boxes_walk(path, want, found):
    """_jxl_plain_boxes' reading: fills `found` {type: bytes, or None for a
    box that is compressed or too large} until every type of `want` is there
    or the file ends."""
    try:
        with open(path, "rb") as f:
            total = os.fstat(f.fileno()).st_size
            head = f.read(12)
            if not head:
                raise _MarksUnreadable("the file is empty")
            if head[:2] == b"\xff\x0a":
                return                      # a bare codestream: no box holds a mark
            if head[:4] != b"\x00\x00\x00\x0c" or head[4:8] != b"JXL ":
                raise _MarksUnreadable("the file is not a JXL (no JXL signature)")
            f.seek(0)
            while any(w not in found for w in want):
                at = f.tell()
                if at == total:
                    return
                hdr = f.read(8)
                if len(hdr) < 8:
                    raise _MarksUnreadable("a box of the file is cut short")
                size, typ = struct.unpack(">I", hdr[:4])[0], hdr[4:8]
                hlen = 8
                if size == 1:
                    big = f.read(8)
                    if len(big) < 8:
                        raise _MarksUnreadable("a box of the file is cut short")
                    size = struct.unpack(">Q", big)[0]
                    hlen = 16
                if size and size < hlen + (4 if typ == b"brob" else 0):
                    raise _MarksUnreadable("a box of the file is damaged")
                if size and at + size > total:
                    raise _MarksUnreadable("a box of the file runs past its end (the file "
                                           "is cut short, or a box size is damaged)")
                if typ in want and typ not in found:
                    # size 0: the last box, to the end of the file (ISO BMFF).
                    found[typ] = None
                    if size - hlen <= 16 * 1024 * 1024:
                        data = (f.read(16 * 1024 * 1024 + 1) if size == 0
                                else f.read(size - hlen))
                        if size and len(data) < size - hlen:
                            del found[typ]
                            raise _MarksUnreadable("a box of the file is cut short")
                        if len(data) <= 16 * 1024 * 1024:
                            found[typ] = data
                elif typ == b"brob":
                    inner = f.read(4)
                    if len(inner) < 4:
                        raise _MarksUnreadable("a box of the file is cut short")
                    if inner in want:
                        found.setdefault(inner, None)
                if size == 0:
                    return                      # the last box, to the end of the file
                f.seek(at + size)
    except OSError as e:
        raise _MarksUnreadable(f"the file cannot be read ({e.strerror or e})")


# === Is this output this photo's? (round 130) ===
#
# A name and a date say nothing about the photo: rolls that start again at
# 0001, a second camera body, a counter past 9999. Until round 130 a run took
# the file that carries the output's name for this photo's: "up to date", or,
# with a newer date, written over -- after a run that deletes, the only copy
# of the other photo. Two witnesses are cheap, both read in Python: the moment
# the picture was taken (EXIF, raw) and the output's own record (jxlphoto-src).
# Two different moments are another photo or a clock that was corrected; the
# same moment proves nothing, and what cannot be read is no witness, never a
# verdict. What each script does with the answers is its
# _refuse_another_photo.

_MOMENT_RE = re.compile(r"(?!0000)\d{4}:\d\d:\d\d \d\d:\d\d:\d\d")
# What an output says of itself (_jxl_says): its moment, the ids of its
# jxlphoto-src, its jxlphoto-leftout marks and why they could not be read
# (_read_leftout_marks' two answers), and the ids of its jxlphoto-srcsum.
_JxlSays = collections.namedtuple("_JxlSays", "moment srcs marks why sums", defaults=((),))


def _moment_in(exif_ifd):
    """(DateTimeOriginal, SubSecTimeOriginal or None) of an ExifIFD
    {code: _RawTag}, or None: none, blank, or not a date."""
    def text(code):
        t = exif_ifd.get(code)
        if t is None or t.value is None:
            return ""
        return bytes(t.value).split(b"\0")[0].decode("ascii", "replace").strip()
    when, sub = text(36867), text(37521)
    if not _MOMENT_RE.fullmatch(when):
        return None
    return when, (sub if re.fullmatch(r"[0-9]+", sub) else None)


def _picture_moments(path) -> list:
    """Every moment (_moment_in) a TIFF (each page's), JPEG, PNG or JXL
    names, read raw; [] when it names none (a scan) or cannot be read here.
    Every page of a TIFF: older versions gave the JXL of one page the EXIF of
    another."""
    try:
        if _file_kind(path) != "tiff":
            dirs = [_exif_dirs(str(path), 0, None)[1]["ExifIFD"]]
        else:
            raw = _raw_tiff(path)
            at = []
            for page in raw.pages:
                t = page.tags.get(34665)
                where = _raw_numbers(t, raw.byteorder) if t is not None else None
                if where and int(where[0]) not in at:
                    at.append(int(where[0]))
            if not at:
                return []
            with open(path, "rb") as f:
                dirs = [_raw_ifd(f, raw.byteorder, raw.bigtiff, a, 0, raw.file_size,
                                 check_next=False, allow_empty=True).tags for a in at]
        return [m for m in map(_moment_in, dirs) if m is not None]
    except Exception:           # no witness, whatever the reason
        return []


def _other_moment(mine, theirs) -> bool:
    """Was the picture of moment `theirs` (or None) taken at none of the
    moments `mine` ([] = not known)? Only a clear yes: both sides name one;
    the fraction of a second counts only when both have it (14 is 140)."""
    def differ(a, b):
        if a[0] != b[0]:
            return True
        return bool(a[1] and b[1]) and float("0." + a[1]) != float("0." + b[1])
    return bool(mine) and theirs is not None and all(differ(m, theirs) for m in mine)


def _image_says(path):
    """The _JxlSays of a TIFF, JPEG or PNG an output is: its first moment, and
    for a TIFF the ids of the jxlphoto-src in its XMP."""
    m, srcs = _picture_moments(path), ()
    try:
        if _file_kind(path) == "tiff":
            t = _raw_tiff(path).pages[0].tags.get(700)
            srcs = tuple(x.decode("ascii") for x in re.findall(
                rb"jxlphoto-src:([0-9a-f]{16})", bytes(t.value) if t is not None else b""))
    except Exception:           # no witness
        srcs = ()
    return _JxlSays(m[0] if m else None, srcs, None, None)


def _made_by_this_decoder(path) -> bool:
    """Does the TIFF's XMP carry a mark of this toolkit (every decode does, a
    --none one too)? True as well when it cannot be read: no verdict."""
    try:
        t = _raw_tiff(path).pages[0].tags.get(700)
        xmp = bytes(t.value) if t is not None else b""
    except Exception:
        return True
    return b"jxlphoto-" in xmp


def _moment_words(m) -> str:
    return m[0] + (f".{m[1]}" if m[1] else "")


def _jxl_says(path):
    """The _JxlSays of a JXL, from its plain Exif and XMP boxes in one open;
    nothing for a box that is not there or is compressed."""
    try:
        exif, xmp, why = _jxl_plain_boxes(path)
    except Exception:           # as _read_leftout_marks: never stop a run
        exif, xmp, why = None, None, "a box of the file is damaged"
    moment = None
    if exif is not None and len(exif) >= 4:
        try:
            moment = _moment_in(_exif_blob_dirs(
                exif[4 + struct.unpack(">I", exif[:4])[0]:])[1]["ExifIFD"])
        except Exception:
            moment = None
    srcs = tuple(m.decode("ascii")
                 for m in re.findall(rb"jxlphoto-src:([0-9a-f]{16})", xmp or b""))
    sums = tuple(m.decode("ascii")
                 for m in re.findall(rb"jxlphoto-srcsum:([0-9a-f]{16})", xmp or b""))
    return _JxlSays(moment, srcs, _leftout_marks_in(xmp), why, sums)


def _record_names_path(ids, path) -> bool:
    """Do the recorded ids name this path, or the same path on another drive
    letter (a disk that got another letter)?"""
    norm = os.path.normcase(os.path.abspath(str(path)))
    if _norm_path_id(norm) in ids:
        return True
    return (len(norm) > 2 and norm[1] == ":"
            and any(_norm_path_id(c + norm[1:]) in ids for c in "abcdefghijklmnopqrstuvwxyz"))


def _record_names_twin(ids, path, endings):
    """The ending of `endings` with which the recorded ids name this very
    path (foto.jpg for foto.tif), or None."""
    for e in endings:
        if _record_names_path(ids, Path(path).with_suffix(e)):
            return e
    return None


_SCENE_SIDE = 192               # _scene_correlation's small copies, in points
# Below it two pictures do not show the same scene. Measured (round 130, 114
# real TIFFs): the same photo with a hard contrast 0.52, with other tones,
# in black and white or at half the size 0.70 and more; 1,252 pairs of
# different photos 0.19 at most, but for the same frame twice (0.87 and more).
_SAME_SCENE_MIN = 0.30
# The detail a small copy needs to say anything (rms against its
# neighbourhood, at 16 bits): of 114 real TIFFs one holds 381, all others
# 1,408 and more; an empty frame with grain, or a flat one, stays below.
_SCENE_MIN_DETAIL = 300.0


def _scene_copy(x):
    """The small grey copy _scene_correlation compares: at 16 bits, its longer
    side _SCENE_SIDE to twice that many points."""
    import numpy as np
    x = np.asarray(x)
    if x.ndim == 3:
        x = x[..., :3] if x.shape[-1] >= 3 else x[..., :1]
    else:
        x = x[..., None]
    h, w = x.shape[:2]
    k = max(1, max(h, w) // _SCENE_SIDE)
    out = np.zeros((h // k, w // k))
    for i in range(h // k):
        r = x[i * k:(i + 1) * k, :w // k * k].astype(np.float64).mean(axis=(0, 2))
        out[i] = r.reshape(w // k, k).mean(axis=1)
    return out * (257.0 if x.dtype == np.uint8 else 1.0)


def _near_mean(x, r=4):
    """Each point's mean over the 2r+1 points around it, both ways."""
    import numpy as np
    p = np.pad(x, r + 1, mode="edge").cumsum(0).cumsum(1)
    n = 2 * r + 1
    return (p[n:, n:] - p[:-n, n:] - p[n:, :-n] + p[:-n, :-n])[:x.shape[0], :x.shape[1]] / n ** 2


def _holds_a_scene(x) -> bool:
    """Is there anything in a _scene_copy to tell it by? Not in a flat frame,
    nor in one that is grain alone."""
    return bool(x.size) and float(((x - _near_mean(x)) ** 2).mean()) ** 0.5 >= _SCENE_MIN_DETAIL


def _scene_correlation(a, b):
    """Do two pictures (their _scene_copy) show the same scene in the same
    place, whatever was done to their tones and colours? Each point against
    its neighbourhood, then the correlation: -1 to 1, or None when their
    shapes differ (cropped or turned, or another photo)."""
    import numpy as np
    box = _near_mean

    def detail(x):
        d = x - box(x)
        d = d / (np.sqrt(np.maximum(box(d * d), 0)) + 131.0)
        return d - d.mean()

    if 0 in a.shape or 0 in b.shape:
        return None                         # a strip narrower than one point
    if a.shape != b.shape:
        if abs(a.shape[1] / a.shape[0] / (b.shape[1] / b.shape[0]) - 1) > 0.02:
            return None
        yi = np.minimum((np.arange(a.shape[0]) + .5) * b.shape[0] / a.shape[0],
                        b.shape[0] - 1).astype(int)
        xi = np.minimum((np.arange(a.shape[1]) + .5) * b.shape[1] / a.shape[1],
                        b.shape[1] - 1).astype(int)
        b = b[yi][:, xi]
    x, y = detail(a), detail(b)
    return float((x * y).sum() / max(1e-9, np.sqrt((x * x).sum() * (y * y).sum())))


def _jxl_picture(g, path):
    """The pixels of a JXL, for _other_scene_why (whatever colour space djxl
    gives them in)."""
    with tempfile.TemporaryDirectory(prefix="jxl_verify_", dir=g.TEMP_DIR) as tmp:
        return g._decode_jxl_for_verify(path, Path(tmp))


def _other_scene_why(read_mine, read_theirs):
    """(why the pictures two functions read are not the same scene, or None;
    whether that is certain). Pictures that cannot be read, or that both hold
    nothing to tell them by, are a reason too, not a certain one: nothing then
    shows that the file about to be written over is this photo's."""
    try:
        mine = _scene_copy(read_mine())         # one whole picture in memory at a time
        theirs = _scene_copy(read_theirs())
        like = _scene_correlation(mine, theirs)
        something = _holds_a_scene(mine) or _holds_a_scene(theirs)
    except Exception as e:
        return f"their pictures could not be compared ({e})", False
    if like is None:
        return "their pictures have another shape", True
    if like >= _SAME_SCENE_MIN:
        return None, True
    return (("their pictures show another scene", True) if something else
            ("their pictures hold too little to compare", False))


_NOT_PROVEN = "neither its bytes nor its picture are what that file was made from"


def _same_picture(a, b, lossless) -> bool:
    """Are these pixels, read alike, one picture? Equal; or, against a lossy
    one, apart by no more than a thousandth of the picture's own contrast (30 dB
    below it: more than a master at 0.05 to 0.2 loses). By its contrast, not by
    a fixed floor: two blank or two dark frames are always near each other."""
    import numpy as np
    if a.shape != b.shape or not a.size:
        return False
    if np.array_equal(a, b):
        return True
    if lossless:
        return False
    apart = own = 0.0
    mean = float(a.mean(dtype=np.float64))
    for i in range(0, a.shape[0], 256):             # a few rows at a time: a scan is large
        x, y = a[i:i + 256].astype(np.float64), b[i:i + 256].astype(np.float64)
        apart += float(((x - y) ** 2).sum())
        own += float(((x - mean) ** 2).sum())
    return apart * 1000 <= own


# One output that is there: `key` its source as the caller counts it (a TIFF
# of three pages gives three cases of one key), `src`, `out`, `skip` whether
# the run would call it up to date, `data` the caller's own.
_OutputCase = collections.namedtuple("_OutputCase", "key src out skip data")
# An output that holds another photo: `undated` = told by the pictures alone,
# one of the two files names no capture time (UNDATED_OTHER_SCENE decides).
# `more`: the other outputs of the same source, all undated too (the pages of
# a TIFF): "replace" writes over every one of them.
_OtherPhoto = collections.namedtuple("_OtherPhoto", "out why undated more", defaults=((),))
_SCENE_THREADS = 4
_CLOCK_WORDS = "the time of one of the two was changed since"
# Why the output of a source may be the only copy of an older photo, though this
# run deletes nothing (_aside_left): code -> words for the log.
_LEFT_WORDS = {"left": "the original that lay here was set aside or deleted since, and the file "
                       "that is there can be the only copy of its photo",
               "unread": "whether an original that lay here was set aside or deleted cannot be read"}


def _find_other_photos(g, cases, moments, says, scene=None, twin=None, restamped=(),
                       workers=1, deleting=False, names=None, left=None, proof=None):
    """Which existing outputs hold ANOTHER photo than the source the run
    pairs them with (round 130). Returns ({key: _OtherPhoto}, how many sources
    have an up-to-date output that records another path).

    1. Two different moments (`moments(case)`, a list, against
       `says(case).moment`) and the run would skip it: another photo of the
       same name, or a time that was changed since, in one of the two: which
       one, nothing here can tell.
    2. Two different moments and the run would write over it: refused only
       when the pictures show another scene (`scene(case)`, an
       _other_scene_why); a corrected clock is no other photo. No `scene`: not
       asked. In a run that deletes its sources (`deleting`) the same where
       one of the two names no time, or both (scans): the output can be the
       only copy of the older one. There only a certain answer counts
       (`undated`: UNDATED_OTHER_SCENE says what comes of it,
       _say_other_photos), and only an output whose record names this very
       source, or none, is asked (`names(case, says)`): the overwrite guard
       refuses the others.
       The same in EVERY run where an original left this place (`left(case,
       says)`, _aside_left: "left", "unread" or ""): set aside, or deleted for
       good since, it freed its name, and a scanner counts from 0001 again.
       There a skip is asked too, for a scan with an older date is no photo of
       that output either, and one of another moment as well. And there no
       likeness counts, for the loss is on one side: scans that show the same
       film edge or white border are alike whatever they show (0.3 to 0.9 on
       _scene_correlation). `proof(case)`: None where the file is PROVEN to be
       what the output was made from, by its bytes or its picture, else why
       not. What is not proven is refused.
    3. A skip that is certainly made from another file (`twin(case, says)` ->
       why or None). Never where the source is this toolkit's own product (its
       mark names a JXL): foto.jpg exported from the foto.jxl of foto.tif lies
       beside its master (#1138).
    Everything else stays as it was: what cannot be told is no verdict. A skip
    whose record names another path (a renamed folder, or another photo) is
    only counted; `restamped`: outputs whose record this run has mended."""
    names = names or (lambda c, s: not s.srcs or _record_names_path(s.srcs, c.src))
    left = left if left and proof else (lambda c, s: "")
    ours = lambda c, s: names(c, s) or _record_names_kind(s.srcs, c.src)
    proven = lambda c: (proof(c), True)
    other, todo, elsewhere, mine = {}, [], set(), {}
    for c in cases:
        if c.key in other:
            continue
        s = says(c)
        if c.key not in mine:
            mine[c.key] = moments(c)
        if _other_moment(mine[c.key], s.moment):
            when = (f"it was taken {_moment_words(mine[c.key][0])}, the photo in "
                    f"{Path(c.out).name} {_moment_words(s.moment)}")
            if c.skip:
                other[c.key] = _OtherPhoto(
                    c.out, f"{when}: another photo of the same name, or {_CLOCK_WORDS}", False)
            elif (gone := left(c, s)) and ours(c, s):
                todo.append((c, f"{when}; {_LEFT_WORDS[gone]}", False, False, proven))
            elif scene is not None:
                todo.append((c, when, False, False, scene))
            continue
        why = twin(c, s) if c.skip and c.out not in restamped and twin is not None else None
        if why:
            other[c.key] = _OtherPhoto(c.out, why, False)
            continue
        undated = not mine[c.key] or s.moment is None
        gone = left(c, s) if undated and not (c.skip and c.out in restamped) else ""
        if undated and (deleting and scene and not c.skip or gone) and (
                ours(c, s) if gone else names(c, s)):
            theirs = f"the photo in {Path(c.out).name}"
            # A skip is never "replace"'s: this run would not write over it.
            todo.append((c, (
                f"it was taken {_moment_words(mine[c.key][0])}, {theirs} names no capture time"
                if mine[c.key] else
                f"it names no capture time, {theirs} was taken {_moment_words(s.moment)}"
                if s.moment is not None else "neither names a capture time")
                + (f"; {_LEFT_WORDS[gone]}" if gone else ""),
                not c.skip, not gone, proven if gone else scene))
            continue
        if not c.skip or c.out in restamped:
            continue
        if s.srcs and not _record_names_path(s.srcs, c.src):
            elsewhere.add(c.key)

    todo = [t for t in todo if t[0].key not in other]
    if todo:
        g.logger.info(f"{len(todo)} file(s) name another capture time than the output they would "
                      f"replace{', or one of the two names none' if any(t[2] or t[0].skip for t in todo) else ''}"
                      f": comparing the pictures...")
        prog = g._batch_read_state("Same picture?", len(todo))
        with g.ThreadPoolExecutor(max(1, min(_SCENE_THREADS, workers, len(todo)))) as pool:
            futures = {pool.submit(t[4], t[0]): t for t in todo}
            try:
                for done, fut in enumerate(_as_completed(futures), 1):
                    c, when, undated, only_certain, _ask = futures[fut]
                    why, certain = fut.result()
                    certain = certain or not only_certain
                    # Pages of one TIFF: two different times come first, no
                    # choice of the user's writes over that one.
                    had = other.get(c.key)
                    if why and certain and undated and had and had.undated:
                        first, *more = sorted((had.out, *had.more, c.out), key=str)
                        other[c.key] = had._replace(out=first, more=tuple(more))
                    elif why and certain and (
                            had is None or had.undated and not undated):
                        other[c.key] = _OtherPhoto(
                            c.out, f"{when}, and {why}: another photo of the same name, or this "
                                   f"one {'edited, ' if _ask is proven else ''}cropped, turned, "
                                   f"corrected for the lens or scanned again since",
                            undated)
                    g._batch_read_tick(prog, done)
            except BaseException:       # a Ctrl+C in the planning stops at once
                pool.shutdown(wait=False, cancel_futures=True)
                raise
    return other, len(elsewhere - set(other))


def _say_other_photos(g, other, head, advice, clock_advice) -> dict:
    """The lines of a run whose _find_other_photos found `other`, and what it
    refuses of them. UNDATED_OTHER_SCENE = "replace" lets the `undated` ones
    through: each is named, all of them, for its output's older photo is gone
    afterwards. The refused ones are on the run's list of imperfect outputs
    under the safety rules (never sent anywhere by --on-imperfect).
    `clock_advice`: the line for a changed time, said only where that can be
    the reason. The run counts them under a name of their own
    (SUMMARY_OTHER_PHOTO), not among its errors, and ends with 1: each stays
    so until one of the two files is moved or renamed."""
    if g.UNDATED_OTHER_SCENE == "replace":
        gone = {k: o for k, o in other.items() if o.undated}
        other = {k: o for k, o in other.items() if not o.undated}
        if gone:
            g.logger.warning(f"TO BE WRITTEN OVER (--undated-other-scene replace): "
                             f"{sum(1 + len(o.more) for o in gone.values())} "
                             f"existing output(s) that hold another scene. One whose file is "
                             f"refused or fails below stays as it is.")
        for key in sorted(gone):
            for out in (gone[key].out, *gone[key].more):
                g.logger.warning(f"    written over: {out}")
                g.logger.warning(f"      <- {key} ({gone[key].why})")
    if not other:
        return other
    g.logger.error(head.format(n=len(other)))
    for key in sorted(other)[:10]:
        g.logger.error(f"    {key}")
        g.logger.error(f"      -> {other[key].out} ({other[key].why})")
    if len(other) > 10:
        g.logger.error(f"    ... and {len(other) - 10} more")
    g.logger.error(f"  {advice}")
    if any(o.why.endswith(_CLOCK_WORDS) for o in other.values()):
        g.logger.error(f"  {clock_advice}")
    if any(o.undated for o in other.values()):
        g.logger.error("  Only if the photo that is there may go: --undated-other-scene replace "
                       "writes over it (where one of the two files names no capture time).")
    for key in sorted(other):
        _note_not_perfect(g, key, NP_SAFETY,
                          f"refused: {other[key].out} is there, and {other[key].why}. {advice}",
                          action="not converted")
    return other


UNDATED_CHOICES = ("refuse", "replace")


def _set_undated(g, parser, args) -> None:
    """The run's UNDATED_OTHER_SCENE: the flag, else the script's own value,
    which must be one of the two words (exit 2)."""
    if args.undated_other_scene is not None:
        g.UNDATED_OTHER_SCENE = args.undated_other_scene
    if g.UNDATED_OTHER_SCENE not in UNDATED_CHOICES:
        parser.error(f"UNDATED_OTHER_SCENE = {g.UNDATED_OTHER_SCENE!r}: use 'refuse' or "
                     f"'replace'")


def _log_undated(g) -> None:
    """One line at the start of a run where "replace" can write over a photo."""
    if g.UNDATED_OTHER_SCENE == "replace" and g.DELETE_SOURCE:
        g.logger.warning("Undated photos: an existing output that shows another scene is written "
                         "over (and named), not refused, where it or its source names no "
                         "capture time.")


# === Sending the original to the destination (round 127) ===
#
# The owner's decision of 2026-12-18 (AI_tools 261218_imperfect_jxl_decision,
# section 9 "Rodada 2", section 11): a photo that did not become a perfect JXL
# can have its ORIGINAL sent to the JXL's folder -- same name, its own
# extension -- so the destination holds every photo. Always COPIED (the
# owner's decision of 2026-12-19, round 127 fix pass 5: this version never
# moves an original; a move gets a round of its own): the source of an
# imperfect photo is never deleted -- the delete gates keep classes A and B,
# and C to F have no JXL -- so the copy is redundant when it is made, in a
# run that deletes as in one that does not. Per class: `--on-imperfect list|complete|all` and
# `--on-left-out` (A), `--on-content-out` (B), `--on-failed` (C, D, E, F),
# each `list|send`. G, H, I and J are never sent: the photo is fine (G, H),
# or a rule chose it (I). Default `list` (photo-backup passes nothing, and its
# serve process refuses the option): a run that does not ask sends nothing.
# Only a JPEG/PNG/TIFF whose output is a JXL is sent (the encoder, the
# transcoder's encode direction): the decoder and the recompressor never send.
# Never over a file: one of another content at the name is "not sent". A
# place where a copy would be taken again as a photo and converted somewhere
# else (modes 3 and 4) is "not sent" (_send_place_problem). Every finder
# leaves out a file the ledger names while its photo is there, and while a
# file is at its output once its photo is gone (round 127R:
# _drop_sent_originals, from `stat` alone), and a copy whose photo now has a perfect JXL
# goes, only while its source is there with the same bytes
# (_drop_redundant_copies). Run state in a script that sends: _SEND_STATE
# (set by _configure_sending in each run, in _SERVE_FILE_CACHES).

ON_IMPERFECT_CHOICES = ("list", "complete", "all")
SEND_CHOICES = ("list", "send")
# The groups of classes a run may send, and the flag of each.
SEND_GROUPS = {
    "left_out": (NP_METADATA,),
    "content_out": (NP_PICTURE,),
    "failed": (NP_UNEXPECTED, NP_PIXELS, NP_DAMAGED, NP_UNSUPPORTED),
}
SEND_GROUP_FLAGS = {"left_out": "--on-left-out", "content_out": "--on-content-out",
                    "failed": "--on-failed"}
# What each --on-imperfect choice sends (the owner's decision 2: "only
# metadata" sends its original only when everything matters).
_ON_IMPERFECT_GROUPS = {"list": (), "complete": ("content_out", "failed"),
                        "all": ("left_out", "content_out", "failed")}
# Never sent, whatever is asked (the owner's small decisions).
_NEVER_SEND = frozenset({NP_ENVIRONMENT, NP_SAFETY, NP_POLICY, NP_UNVERIFIED})
# The words of a send, per status, for the summary line.
_SEND_STATUSES = ("copied", "there", "not_sent", "removed")


def _send_classes(on_imperfect, left_out=None, content_out=None, failed=None) -> frozenset:
    """The classes a run sends, from --on-imperfect and the three per-class
    flags (None: the choice decides; "list"/"send": that group) -- pure."""
    groups = set(_ON_IMPERFECT_GROUPS.get(on_imperfect, ()))
    for name, v in (("left_out", left_out), ("content_out", content_out),
                    ("failed", failed)):
        if v == "send":
            groups.add(name)
        elif v == "list":
            groups.discard(name)
    return frozenset(c for name in groups for c in SEND_GROUPS[name])


def _configure_sending(g, parser, args, derivative=False) -> frozenset:
    """Round 127: the classes this run sends (_SEND_STATE, run state of the
    script), and its refusals, exit 2 like every refusal of a command line:
    with the overwrite guard off (a run that sends must not also overwrite
    outputs made from another path); with a derivative (a resized or
    converted copy is not a destination of originals); a value of the
    script's ON_IMPERFECT that is not a choice. Called after DELETE_SOURCE,
    DELETE_SKIPPED and OVERWRITE_GUARD are final."""
    st = g._SEND_STATE
    st.clear()
    choice = args.on_imperfect if getattr(args, "on_imperfect", None) else g.ON_IMPERFECT
    if choice not in ON_IMPERFECT_CHOICES:
        parser.error(f"ON_IMPERFECT = {choice!r} (the script's setting): use one of "
                     f"{', '.join(ON_IMPERFECT_CHOICES)}")
    classes = _send_classes(choice, getattr(args, "on_left_out", None),
                            getattr(args, "on_content_out", None),
                            getattr(args, "on_failed", None))
    st.update(choice=choice, classes=classes, args=args, sources={},
              counts={k: 0 for k in _SEND_STATUSES})
    if not classes:
        return classes
    if not g.OVERWRITE_GUARD:
        parser.error("--on-imperfect (or a per-class flag) sends originals: it cannot be "
                     "combined with --no-overwrite-guard (or OVERWRITE_GUARD = False)")
    if derivative:
        parser.error("--on-imperfect (or a per-class flag) sends originals: it cannot be "
                     "combined with a derivative (a resized, sharpened or colour-converted "
                     "copy is not an archive)")
    return classes


def _log_sending(g) -> None:
    """One INFO line at the start of a run that sends (after setup_logger)."""
    st = _script_get(g, "_SEND_STATE") or {}
    classes = st.get("classes") or frozenset()
    if not classes:
        return
    titles = [_NP_CLASSES[c][0] for c in _NP_CLASSES if c in classes]
    if st.get("move"):
        # Round M1 (the plan's 4.3): the truth of a run that moves.
        g.logger.info(f"Imperfect photos: --on-imperfect {st.get('choice')} "
                      f"--move-originals -- the original is MOVED into its JXL's folder "
                      f"(same name) when: {'; '.join(titles)}: copied, compared byte for "
                      f"byte and recorded, then its source is deleted. Never over a file, "
                      f"never for a safety rule, a policy or a failure of the environment.")
        return
    g.logger.info(f"Imperfect photos: --on-imperfect {st.get('choice')} -- the original is "
                  f"COPIED into its JXL's folder (same name) when: {'; '.join(titles)}; "
                  f"its source is never deleted. Never over a file, never for a safety "
                  f"rule, a policy or a failure of the environment.")


def _sending(g) -> frozenset:
    """The classes this run sends (empty: none, or a script that never
    sends)."""
    st = _script_get(g, "_SEND_STATE")
    return (st or {}).get("classes") or frozenset()


def _sends_this_kind(source, output) -> bool:
    """Only a JPEG/PNG/TIFF whose output is a JXL is sent: the original of a
    JXL (a decode, a recompression) never is -- pure."""
    return (bool(source) and bool(output)
            and Path(str(output)).suffix.lower() == ".jxl"
            and Path(str(source)).suffix.lower() != ".jxl")


def _sent_place(source, output) -> Path:
    """Where the original of `source` goes: its output's folder, its own name."""
    return Path(str(output)).parent / Path(str(source)).name


def _send_place_problem(g, source, output, dest):
    """Why `dest` is no place for the original (None: it is). A copy there must
    not be taken again by this run's finders as a photo of ANOTHER output --
    modes 3 and 4 (and the transcoder's --output-suffix) would convert it
    into a folder inside the destination, again at every run. Asked of the
    script's own _planned_output with this run's arguments: a place outside
    the input tree, outside the flat modes' one folder, or left out by the
    mode is never taken; else it must plan the same output."""
    st = _script_get(g, "_SEND_STATE") or {}
    args = st.get("args")
    plan = _script_get(g, "_planned_output")
    if args is None or plan is None:
        return "where a copy there would go cannot be told"
    try:
        inp = Path(os.path.abspath(str(args.input)))
        dest_abs = Path(os.path.abspath(str(dest)))
        want = output
        probe = args
        if inp.is_file():
            # Fix pass 2 (m1 of its check): a single-file run follows the rule
            # of a run over the file's folder in the same mode -- that later
            # run must map the copy and the source to one output (mode 2: yes;
            # modes 3 and 4: a folder inside the destination, never sent).
            # Modes 4 and 5 write beside the file's folder: the run over the
            # folder that holds both.
            import copy as _copy
            probe = _copy.copy(args)
            probe.input = inp.parent.parent if args.mode in (4, 5) else inp.parent
            root = probe.input
        else:
            root = inp
        if not _is_relative_to(dest_abs, root):
            return None                      # outside the tree: never a source
        if (args.mode in (0, 1)
                and os.path.normcase(str(dest_abs.parent)) != os.path.normcase(str(root))):
            return None                      # the flat modes look at one folder
        with _logger_quiet(g):
            # The resolver's own warnings (mode 4's missing token) are about
            # this probe, not about a photo of the run.
            other = plan(dest_abs, probe)
            if probe is not args:
                want = plan(Path(os.path.abspath(str(source))), probe)
    except Exception as e:
        return f"where a copy there would go cannot be told ({e})"
    if other is None or (want is not None and _np_key(other) == _np_key(want)):
        return None
    return (f"in mode {args.mode} a copy in {dest_abs.parent} would be taken again as a "
            f"photo and converted into {Path(str(other)).parent} (modes 2, 5, 6 and 7 can "
            f"send originals)")


def _same_file(a, b):
    """True when `a` and `b` are one file under two spellings (a junction, a
    symlink, a subst drive, a share of a local folder, a short name), False
    when they are two files, None when it cannot be told (either cannot be
    looked at, or the file system gives no identity). Round 127 fix pass, B1
    of its check: a sent place that is the source itself was taken for its
    copy, and the source was deleted."""
    try:
        sa, sb = os.stat(str(a)), os.stat(str(b))
    except OSError:
        return None
    # Fix pass 2 (B2 of its check): a spelling with no file id (0) or no
    # volume cannot be told apart from another file: "cannot tell", never
    # "two files" (os.path.samefile compared the zeros, and the source was
    # deleted next to itself).
    if not (sa.st_ino and sb.st_ino and sa.st_dev and sb.st_dev):
        return None
    return (sa.st_dev, sa.st_ino) == (sb.st_dev, sb.st_ino)


@contextlib.contextmanager
def _logger_quiet(g):
    """Nothing the script's logger is given in the block is said (a probe
    at the end of a run, in the main thread)."""
    class _Drop(logging.Filter):
        def filter(self, record):
            return False
    f = _Drop()
    lg = g.logger
    lg.addFilter(f)
    try:
        yield
    finally:
        lg.removeFilter(f)


def _copy_flushed(source, tmp) -> None:
    """Copy `source` into `tmp` and flush it to the disk, then give it the
    source's dates and attributes (a read-only original stays read-only)."""
    with open(source, "rb") as fsrc, open(tmp, "wb") as fdst:
        shutil.copyfileobj(fsrc, fdst, 1 << 20)
        fdst.flush()
        os.fsync(fdst.fileno())
    shutil.copystat(str(source), str(tmp))


def _unlink_own_temp(tmp) -> None:
    """Remove a temp this run made, a read-only one too."""
    try:
        os.chmod(str(tmp), 0o600)           # clears Windows' read-only flag
    except OSError:
        pass
    try:
        Path(str(tmp)).unlink(missing_ok=True)
    except OSError:
        pass


# Round 127 fix pass 3 (B1 of its check): the ledger of the originals this
# toolkit sent into a folder. The owner's option 2 (an older original is left
# out of the run) applies ONLY to a file recorded here with its size and MD5:
# any other file at such a place behaves as before (the duplicate stop, the
# conversion, --sync). One line per sent file:
#   name | size | md5 | copied | source | location id | content id
# the source as a path RELATIVE to the ledger's folder where one exists (fix
# pass 4, m3 of its check: a tree moved or copied elsewhere keeps its
# records), else absolute; the location id is the photo's jxlphoto-src as its
# JXL writes it (_source_path_id at the send: fix pass 5, m4 of its check --
# the JXL keeps naming the photo's place of THEN after the tree is moved, or
# reached through a junction or a subst drive) and the content id its
# jxlphoto-srcsum (_file_content_id: which bytes a JXL there was made from).
# Written through a temp and os.replace under a lock file beside it (m5: two
# runs at once into one folder), and the lock is held from the line's write
# to the sent file's final name (fix pass 5, m2 of its check: another run's
# write in between dropped the line of a file not there yet). A ledger that
# is missing, unreadable or not this toolkit's means "nothing was sent here"
# -- and one that is not this toolkit's is never written over: nothing is
# sent into its folder (m4). The ledger holds no verdict of its own (fix pass
# 4): what a recorded file is, is decided at every run from its line and the
# files as they are then (_recorded_original_verdict). Lines of an older
# build (fix pass 3's sixth column 0|1, fix pass 4's five columns, the kind
# "moved" of the builds that moved: fix pass 5, decision of 2026-12-19) are
# read; only a "copied" line counts, any other is "nothing was sent here".
SENT_LEDGER_FILE = "jxlphoto_sent_originals.txt"
_SENT_LEDGER_HEADER = "# jxl-photo: originals this toolkit sent into this folder"
_SENT_LEDGER_COLUMNS = "# name | size | md5 | how | source | location id | content id"
_SENT_LEDGER_LOCK = threading.Lock()
# How long a writer waits for another run's lock on a folder's ledger before
# it sends nothing there (fail closed). Internal, not a setting.
_SENT_LEDGER_LOCK_TIMEOUT_S = 30.0
# How many times in a row a lock that cannot be opened is tried again (a lock
# another run is deleting gives an access error for an instant) before the
# real error is said (fix pass 5, m3 of its check: a folder or a read-only
# file at its name made each send wait 30 s, twice, "held by another run").
_SENT_LEDGER_OPEN_TRIES = 25
_HEX16 = re.compile(r"[0-9a-f]{16}")


def _ledger_source_text(folder, source) -> str:
    """The recorded form of a source: relative to the ledger's folder, or
    absolute when no relative path exists (another drive)."""
    a = os.path.abspath(str(source))
    try:
        return os.path.relpath(a, os.path.abspath(str(folder)))
    except ValueError:
        return a


def _ledger_source_path(folder, text):
    """The absolute path a recorded source names ("" or None: none)."""
    if not text:
        return None
    p = text if os.path.isabs(text) else os.path.join(os.path.abspath(str(folder)), text)
    return os.path.normpath(p)


def _ledger_lines(text) -> list:
    """The lines of a ledger: split on "\\n" only, a "\\r" before it dropped
    (fix pass 5, B1 of its check: str.splitlines() also cut a name holding
    U+0085, U+2028 or U+2029, legal in a Windows file name) -- pure."""
    return [ln[:-1] if ln.endswith("\r") else ln for ln in text.split("\n")]


def _ledger_load(folder):
    """(entries, ours): {normcase(name): entry} of a folder's ledger, and
    whether a writer may write it -- True when there is no ledger or it is
    this toolkit's, False when a file of that name cannot be read or is not
    this toolkit's (another program's file is never written over, m4). Each
    entry's "source" is an absolute path. Only the header and the exact
    column line are skipped: a data line is never skipped for its first
    character (fix pass 5, B1 of its check: a photo named "#7 [1] 50%.tif"
    was read as a comment, never recorded, and every later run stopped)."""
    path = os.path.join(str(folder), SENT_LEDGER_FILE)
    state = _path_state(path)
    if state == PATH_ABSENT:
        return {}, True
    if state != PATH_PRESENT:
        return {}, False
    try:
        with open(path, encoding="utf-8", newline="") as f:
            lines = _ledger_lines(f.read())
    except (OSError, UnicodeDecodeError):
        return {}, False
    if not lines or lines[0] != _SENT_LEDGER_HEADER:
        return {}, False
    out = {}
    for ln in lines[1:]:
        if ln == _SENT_LEDGER_COLUMNS:
            continue
        parts = ln.split(" | ")
        if len(parts) not in (5, 6, 7):
            continue                    # 6: fix pass 3's 0|1 column, ignored
        try:
            size = int(parts[1])        # an older build's column line fails here
        except ValueError:
            continue
        loc = parts[5] if len(parts) == 7 and _HEX16.fullmatch(parts[5]) else None
        csum = parts[6] if len(parts) == 7 and _HEX16.fullmatch(parts[6]) else None
        out[os.path.normcase(parts[0])] = {
            "name": parts[0], "size": size, "md5": parts[2], "how": parts[3],
            "source": _ledger_source_path(folder, parts[4]), "id": loc, "sum": csum}
    return out, True


def _ledger_read(folder) -> dict:
    """{normcase(name): entry} of a folder's ledger; {} when there is none,
    it cannot be read, or it is not this toolkit's -- pure but for the read."""
    return _ledger_load(folder)[0]


def _ledger_write(folder, entries) -> None:
    """Write a folder's ledger (raises OSError): only lines whose file is
    still there, or one being written now (`entries` holds it); none left
    removes the ledger. The caller holds _ledger_locked and has read it as
    this toolkit's."""
    path = os.path.join(str(folder), SENT_LEDGER_FILE)
    lines = [" | ".join((e["name"], str(e["size"]), e["md5"], e["how"],
                         _ledger_source_text(folder, e["source"]),
                         e.get("id") or "-", e.get("sum") or "-"))
             for _k, e in sorted(entries.items())]
    if not lines:
        if os.path.exists(path):
            os.unlink(path)
        return
    text = "\n".join([_SENT_LEDGER_HEADER, _SENT_LEDGER_COLUMNS, *lines]) + "\n"
    try:
        with open(path, encoding="utf-8", newline="") as f:
            if "\n".join(_ledger_lines(f.read())) == text:
                return              # nothing changed: the file stays as it is
    except (OSError, UnicodeDecodeError):
        pass
    tmp = os.path.join(str(folder), f"{uuid.uuid4().hex}_{SENT_LEDGER_FILE}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8", newline="\r\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _ledger_lock_taken(fd) -> bool:
    """Take the lock of the open lock file `fd` without waiting: a byte-range
    lock on Windows (it belongs to this handle and ends with it, however its
    process ends), flock elsewhere. False when another handle holds it."""
    try:
        if os.name == "nt":
            import msvcrt
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


@contextlib.contextmanager
def _ledger_locked(folder):
    """Hold a folder's ledger, across threads and PROCESSES (m5 of the round
    127 fix-pass-3 check: two runs at once into one folder each wrote the
    ledger they had read, and one line was lost -- a sent copy without its
    line stops every later run). The lock is `<ledger>.lock` beside it, held
    by an open handle; one a killed run left is free and taken. Raises
    OSError -- the send that asked sends nothing -- when another run holds
    it for _SENT_LEDGER_LOCK_TIMEOUT_S, or at once with the real error when
    the lock cannot be made at all: a folder at its name, or an access error
    that stays for _SENT_LEDGER_OPEN_TRIES tries (a read-only file there, a
    folder where files cannot be created). Only that brief access error is
    waited for: the one a lock being deleted by another run gives (fix pass
    5, m3 of its check)."""
    lock = os.path.join(str(folder), SENT_LEDGER_FILE + ".lock")
    with _SENT_LEDGER_LOCK:
        deadline = time.monotonic() + _SENT_LEDGER_LOCK_TIMEOUT_S
        fd = None
        denied = 0
        while True:
            try:
                fd = os.open(lock, os.O_CREAT | os.O_RDWR | getattr(os, "O_BINARY", 0))
            except PermissionError as e:
                fd = None
                if os.path.isdir(lock):
                    raise OSError(f"the lock {lock} cannot be made: a folder has its name")
                denied += 1
                if denied >= _SENT_LEDGER_OPEN_TRIES:
                    raise OSError(f"the lock {lock} cannot be made or opened ({e})")
            if fd is not None:
                denied = 0
                if _ledger_lock_taken(fd):
                    break
                os.close(fd)
                fd = None
            if time.monotonic() >= deadline:
                raise OSError(f"{SENT_LEDGER_FILE} in {folder} is held by another run "
                              f"(waited {_SENT_LEDGER_LOCK_TIMEOUT_S:.0f} s)")
            time.sleep(0.02)
        try:
            yield
        finally:
            try:
                if os.name == "nt":
                    import msvcrt
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
            os.close(fd)
            if os.name == "nt":
                # Windows refuses the delete while another run holds it open
                # (it is waiting for it): that run takes it, and removes it.
                try:
                    os.unlink(lock)
                except OSError:
                    pass


def _ledger_change(folder, name, entry=None, drop=False) -> None:
    """Read, change one line, prune lines whose file is gone, write (raises
    OSError) -- never over another program's file of that name (m4). The
    caller holds _ledger_locked(folder)."""
    entries, ours = _ledger_load(folder)
    if not ours:
        raise OSError(f"{os.path.join(str(folder), SENT_LEDGER_FILE)} is not this "
                      f"toolkit's record of sent originals, or cannot be read (left as "
                      f"it is)")
    key = os.path.normcase(str(name))
    if drop:
        entries.pop(key, None)
    elif entry is not None:
        entries[key] = entry
    entries = {k: e for k, e in entries.items()
               if k == key and not drop or os.path.exists(os.path.join(str(folder),
                                                                       e["name"]))}
    _ledger_write(folder, entries)


def _ledger_update(folder, name, entry=None, drop=False) -> None:
    """_ledger_change under the folder's lock (raises OSError)."""
    with _ledger_locked(folder):
        _ledger_change(folder, name, entry=entry, drop=drop)


def _ledger_entry_of(path, read=True):
    """The ledger entry of the file at `path` when the file is the one this
    toolkit sent there -- a "copied" line with its name, size and, with
    `read`, MD5 as recorded -- else None (nothing was sent: dev2's
    behaviour; a "moved" line of an older build is no proof, fix pass 5)."""
    p = Path(str(path))
    e = _ledger_read(p.parent).get(os.path.normcase(p.name))
    if e is None or e.get("how") != "copied":
        return None
    try:
        if os.path.getsize(p) != e["size"]:
            return None
        if read and md5_of_file(p) != e["md5"]:
            return None
    except OSError:
        return None
    return e


def _sent_original_words(path, cache=None):
    """Round 127 fix pass 6 (m2 of fix-check 5): why a decode must never write
    over the file at `path` -- its folder's ledger names it, as an original
    this toolkit sent there (any line: a copy edited since, or a "moved" line
    of an earlier build, may be the only copy of its version) -- else None.
    Read by the decoder and the transcoder's decode before they write over an
    existing output, with --overwrite, --no-overwrite-guard and
    --force-convert too. `cache` (a dict) keeps each folder's ledger for a
    run's many outputs."""
    p = Path(str(path))
    folder = os.path.normcase(str(p.parent))
    if cache is not None and folder in cache:
        ledger = cache[folder]
    else:
        ledger = (_ledger_read(p.parent)
                  if _path_state(p.parent / SENT_LEDGER_FILE) != PATH_ABSENT else {})
        if cache is not None:
            cache[folder] = ledger
    if not ledger or ledger.get(os.path.normcase(p.name)) is None:
        return None
    try:
        if not p.is_file():
            return None
    except OSError:
        return None
    return (f"{p.name} is an original this toolkit sent there ({SENT_LEDGER_FILE} records "
            f"it): it is never written over, also with --overwrite; decode into another "
            f"folder")


def _other_version_words(copy, source) -> str:
    """How the toolkit names a recorded copy of other bytes than its photo
    (m6 of the round 127 fix-pass-3 check: "older" only when it is): "an
    older original" while the photo's file is newer than the copy (a copy
    keeps the date of the file it was sent from), else "another version"."""
    try:
        if os.stat(str(source)).st_mtime_ns > os.stat(str(copy)).st_mtime_ns:
            return "an older original"
    except OSError:
        pass
    return "another version"


def _send_original(g, source, dest):
    """Copy one original to `dest` (round 127): (status, words), status one
    of copied, there, not_sent, in_place. Never over a file: a file of the
    same content at `dest` is "there", one of another content is "not sent".
    The source is never deleted nor moved (fix pass 5, the owner's decision
    of 2026-12-19).

    A temp in the destination folder named like an output's stem temp
    (`<uuid>_<stem>.tmp`, _ORPHAN_TEMP_RE: the orphan sweep of a later run
    that plans that output removes one a kill left), flushed to the disk,
    compared with the source (size + MD5) and with the source's own date and
    size from before the copy, then -- under the ledger's lock, its line
    written first -- renamed in without replacing anything
    (_rename_into_place)."""
    source, dest = Path(str(source)), Path(str(dest))
    try:
        st0 = os.stat(source)
    except OSError as e:
        return "not_sent", f"the source cannot be read ({e})"
    state = _path_state(dest)
    if state == PATH_UNREADABLE:
        return "not_sent", f"{dest} cannot be looked at (access denied?)"
    if state == PATH_PRESENT:
        same = _same_file(source, dest)
        if same is None:
            return "not_sent", (f"whether {dest} is the source itself cannot be told "
                                f"(never deleted, never written over)")
        if same:
            return "in_place", "the original is already in the destination folder"
        if not _same_file_bytes(source, dest):
            rec = _ledger_entry_of(dest)
            if rec is not None and rec.get("source") and \
                    _np_key(rec["source"]) == _np_key(source):
                # The owner's m1 decision (round 127), a file this toolkit
                # sent there from this photo (fix pass 3: the ledger proves
                # it; fix pass 4, m6: "older" only when it is).
                return "not_sent", (f"{_other_version_words(dest, source)} is already there "
                                    f"({dest}; never overwritten nor removed)")
            return "not_sent", (f"another file named {dest.name} is already in "
                                f"{dest.parent} (never overwritten)")
        line = _ledger_read(dest.parent).get(os.path.normcase(dest.name))
        if (line is None or line.get("how") == "copied") and _ledger_entry_of(dest) is None:
            # The same bytes, not recorded (a ledger lost): recorded now, so
            # the next runs know it for the original it is. A line of an
            # older build for it (the kind "moved") is left as it is.
            try:
                _ledger_update(dest.parent, dest.name,
                               entry=_ledger_entry(g, dest.name, source, os.path.getsize(dest),
                                                   md5_of_file(dest)))
            except OSError as e:
                g.logger.warning(f"{SENT_LEDGER_FILE}: {dest.parent} could not be written "
                                 f"({e})")
        return "there", f"the original is already in {dest.parent}"
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        return "not_sent", f"the destination folder cannot be made ({e})"
    try:
        src_md5 = md5_of_file(source)
    except OSError as e:
        return "not_sent", f"the source cannot be read ({e})"
    tmp = dest.parent / f"{uuid.uuid4().hex}_{dest.stem}.tmp"
    try:
        _copy_flushed(source, tmp)
        if _changed_since(source, st0):
            raise _SendRefused("the source changed while it was copied")
        if not _same_file_bytes(source, tmp):
            raise _SendRefused("the copy is not the source byte for byte")
        if os.name != "nt" and os.path.lexists(dest):
            raise FileExistsError(str(dest))
        entry = _ledger_entry(g, dest.name, source, st0.st_size, src_md5)
        try:
            lock = _ledger_locked(dest.parent)
            lock.__enter__()
        except OSError as e:
            raise _SendRefused(f"the record of sent originals could not be written ({e})")
        try:
            # Fix pass 3 (B1): the line BEFORE the file takes its name; fix
            # pass 5 (m2): both under one hold of the lock.
            try:
                _ledger_change(dest.parent, dest.name, entry=entry)
            except OSError as e:
                raise _SendRefused(f"the record of sent originals could not be written ({e})")
            try:
                _rename_into_place(tmp, dest, False)
            except BaseException:
                try:
                    if _path_state(dest) == PATH_ABSENT:
                        _ledger_change(dest.parent, dest.name, drop=True)
                except OSError:
                    pass                # a line without its file is pruned later
                raise
        finally:
            lock.__exit__(None, None, None)
    except BaseException as e:
        # A Ctrl+C or any failure: the temp goes, the source was never
        # touched (only a temp a kill leaves stays, for the orphan sweep).
        _unlink_own_temp(tmp)
        if not isinstance(e, (OSError, _SendRefused)):
            raise
        if isinstance(e, FileExistsError):
            return "not_sent", f"a file appeared at {dest} (never overwritten)"
        if isinstance(e, _SendRefused):
            return "not_sent", str(e)
        return "not_sent", f"the copy failed ({e})"
    return "copied", f"original copied to {dest}"


def _ledger_entry(g, name, source, size, md5) -> dict:
    """The ledger line of an original sent from `source`: its photo's
    location id as its JXL writes it, and its content id (None when it
    cannot be read: the line then holds "-").

    m6 of the round 127R check: since round 127R no decision of this build
    reads these two columns (R1/R2 are decided by `stat`), and the content
    id costs a whole read of the source at each send. They are still
    computed and written on purpose: the ledger's format stays as it is
    (the re-plan), and v2.31.2-dev3 reads them. The move of originals
    (round M1) reads neither."""
    try:
        csum = _file_content_id(g, source)
    except (OSError, AttributeError):
        csum = None
    return {"name": name, "size": size, "md5": md5, "how": "copied",
            "source": str(source), "id": _source_path_id(source), "sum": csum}


class _SendRefused(Exception):
    """A copy that must not take the final name (_send_original)."""


def _send_originals(g, entries, dry_run=False) -> dict:
    """Round 127, at the end of a run (_finish_not_perfect): for each source
    of the list with a class this run sends, its original goes to the JXL's
    folder (_send_original); each of its entries' action says what was done.
    Then the copies an earlier run sent whose photo now has a perfect JXL
    (_drop_redundant_copies). Returns the summary keys (none when the run
    sends nothing)."""
    classes = _sending(g)
    if not classes:
        return {}
    st = _script_get(g, "_SEND_STATE")
    counts = st.setdefault("counts", {k: 0 for k in _SEND_STATUSES})
    moving = _moving(g)
    marks = dict(st.get("release") or {})
    with _NOT_PERFECT_LOCK:
        handled = dict(g._NOT_PERFECT_HANDLED)
        names = dict(st.get("sources") or {})
    by_src = {}
    for e in entries:
        by_src.setdefault(_np_key(e["file"]), []).append(e)
    for key in sorted(by_src):
        group = by_src[key]
        cls = {e["class"] for e in group}
        wanted = cls & classes
        if not wanted:
            continue
        source = names.get(key) or group[0]["file"]
        # B2 of the round 127 check: the planned FINAL output first (an
        # entry may hold a staged write path).
        output = handled.get(key, "") or next((e["output"] for e in group if e["output"]), "")
        if not _sends_this_kind(source, output):
            continue
        status, words = _send_decide(g, source, output, cls, group, dry_run)
        if status is None:
            continue
        if status != "in_place":
            counts[status] = counts.get(status, 0) + 1
        # Round M1: with --move-originals, the source of an original now at
        # its place goes (_release_source); the words say which.
        moved, kept = False, None
        if moving and status in ("copied", "there", "would"):
            dest = _sent_place(source, output)
            if dry_run:
                words = (f"would move the original to {dest.parent} (copied, checked, then "
                         f"the source deleted)" if status == "would" else
                         f"{words}; its source would be deleted once checked "
                         f"(--move-originals)")
            else:
                kept = _release_source(g, source, dest, cls, marks.get(key), output)
                if kept is None:
                    moved = True
                    counts["moved"] = counts.get("moved", 0) + 1
                    words = (f"original moved to {dest.parent} (copied, checked, then the "
                             f"source deleted)")
                else:
                    words = f"{words}; source kept: {kept}"
        for e in group:
            act = e.get("action") or ""
            if moved:
                # "source kept" (a delete gate's word) is no longer true.
                act = re.sub(r"^source kept(?:, |; |$)", "", act)
            e["action"] = (act + "; " if act else "") + words
        name = Path(str(source)).name
        if moved:
            g.logger.info(f"ORIGINAL MOVED | {name} | {words}")
        elif kept is not None:
            g.logger.warning(f"ORIGINAL COPIED, SOURCE KEPT | {name} | {words}")
        elif status in ("copied", "there"):
            g.logger.info(f"ORIGINAL {status.upper() if status != 'there' else 'ALREADY THERE'}"
                          f" | {name} | {words}")
        elif status == "would":
            g.logger.info(f"DRY | {name} | {words}")
        elif status == "in_place":
            pass
        else:
            g.logger.warning(f"ORIGINAL NOT SENT | {name} | {words}")
    _drop_redundant_copies(g, None, dry_run=dry_run, entries=entries)
    said = {k: counts.get(k, 0) for k in _SEND_STATUSES}
    if counts.get("would"):
        g.logger.info(f"Dry run: {counts['would']} original(s) would be "
                      f"{'moved' if moving else 'sent'} to their destination folder (each "
                      f"named above)")
    if any(said.values()):
        g.logger.info(
            f"Originals sent to the destination: {said['copied']} copied, {said['there']} "
            f"already there, {said['not_sent']} not sent"
            + (f"; {said['removed']} earlier copies removed (their photo now has a perfect "
               f"JXL)" if said["removed"] else "")
            + (f"; {counts.get('moved', 0)} moved (their source deleted)"
               if moving and not dry_run else ""))
    if moving and not dry_run and (any(said.values()) or counts.get("moved")):
        # Round M2 (m4 of the M1 check): next to the gate's "Sources DELETED",
        # which does not count them (they were kept by a gate, then moved).
        g.logger.info(f"Sources MOVED: {counts.get('moved', 0)} (each original copied into "
                      f"its JXL's folder, checked, then its source deleted; counted among "
                      f"the kept by a gate above)")
    out = {"originals_" + k: v for k, v in said.items()}
    if moving:
        # Round M1: only in a run with --move-originals (without it the keys
        # are those of before).
        out["originals_moved"] = counts.get("moved", 0)
    if dry_run:
        out["originals_would"] = counts.get("would", 0)
    return out


def _send_decide(g, source, output, cls, group, dry_run):
    """(status, words) for one source of _send_originals; (None, None) when
    nothing is to be said."""
    dest = _sent_place(source, output)
    if _np_key(dest) == _np_key(source) or _same_file(source, dest) is True:
        # In place (mode 8, mode 0 without an output folder): nothing to
        # send, nothing to count.
        return "in_place", "the original is already in the destination folder"
    # Fix pass 6 (m3 of fix-check 5): the copy is looked at first. One
    # already there with the source's bytes is "already there" (INFO),
    # whatever else keeps the source: every later deleting run said "ORIGINAL
    # NOT SENT" for an original that was there. Copying deletes nothing.
    # A place no copy may go (modes 3 and 4) is said as before.
    # Round 127R (item 3 of the re-plan): a copy its record names, sent from
    # this source, with the size recorded and the source's date (and the
    # source of that size) is "already there" from `stat` alone -- every run
    # read the copy and its photo whole up to four times. Any difference
    # takes the byte path below, as before; nothing here deletes.
    if (_path_state(dest) == PATH_PRESENT and _same_file(source, dest) is False
            and _recorded_twin(source, dest)
            and not _send_place_problem(g, source, output, dest)):
        return "there", f"the original is already in {dest.parent}"
    if (_path_state(dest) == PATH_PRESENT and _same_file(source, dest) is False
            and _same_file_bytes(source, dest)
            and not _send_place_problem(g, source, output, dest)):
        if dry_run:
            return "there", f"the original is already in {dest.parent}"
        status, words = _send_original(g, source, dest)
        if status == "not_sent":
            words = "original not sent: " + words
        return status, words
    never = cls & _NEVER_SEND
    if never:
        c = sorted(never, key=list(_NP_CLASSES).index)[0]
        return "not_sent", (f"original not sent ({_NP_CLASSES[c][0]}: "
                            f"{_NP_CLASSES[c][2]})")
    why = _send_place_problem(g, source, output, dest)
    if why:
        return "not_sent", f"original not sent: {why}"
    if _interrupted(g) or _aborted(g):
        return "not_sent", "original not sent: the run was stopped"
    if dry_run:
        return "would", f"would copy the original to {dest.parent}"
    # m4 of the round 127 check: a temp a killed send left at this place goes
    # once it is old enough, even when no later run plans this output.
    _sweep_orphan_temps(g, [dest])
    status, words = _send_original(g, source, dest)
    if status == "not_sent":
        words = "original not sent: " + words
    return status, words


def _recorded_twin(source, dest) -> bool:
    """The file at `dest` is the copy this toolkit sent there from `source`,
    as it was sent, by `stat` alone (round 127R): its folder's record names
    it ("copied", from `source`), and the copy and the source both have the
    size recorded and the same date (_untouched_copy). Never a read; False
    = look at the bytes."""
    e = _ledger_read(Path(str(dest)).parent).get(os.path.normcase(Path(str(dest)).name))
    if e is None or e.get("how") != "copied" or not e.get("source"):
        return False
    if _np_key(e["source"]) != _np_key(source):
        return False
    try:
        if os.path.getsize(source) != e["size"]:
            return False
    except OSError:
        return False
    return _untouched_copy(dest, source, e["size"])


# === Moving the original (round M1, 261219_move_original_plan_v2) ===
#
# The owner's answers of 2026-12-19: in a run that deletes and asks
# --move-originals (the encoder only), once the original is at its place in
# the JXL's folder, compared and recorded (_send_original, status "copied" or
# "there"), its source is deleted: copy, check, delete. Never a rename, no
# write to the JXL nor to the ledger (its "copied" line is what makes R1 and
# R2 hold for the copy at every later run), no new verdict, no change to a
# finder: every interruption leaves a state of round 127R's table (1: the
# source and its copy; 5 or 6: the copy alone, beside its JXL or not).

def _moving(g) -> bool:
    """Does this run move the originals it sends (--move-originals)?"""
    return bool((_script_get(g, "_SEND_STATE") or {}).get("move"))


def _release_ledger_problem(source, dest):
    """Why the ledger of `dest`'s folder does not name `dest` as the copy
    sent from `source` ("copied", that source), or None; and the line."""
    e = _ledger_read(Path(str(dest)).parent).get(os.path.normcase(Path(str(dest)).name))
    if e is None or e.get("how") != "copied" or not e.get("source"):
        return (f"{SENT_LEDGER_FILE} does not record {Path(str(dest)).name} as an original "
                f"this toolkit copied there"), None
    if _np_key(e["source"]) != _np_key(source):
        return (f"{SENT_LEDGER_FILE} records {Path(str(dest)).name} as sent from another "
                f"path ({e['source']})"), None
    return None, e


def _release_source(g, source, dest, cls, mark, output=None):
    """Round M1 (the plan's 4.2): delete `source` now that its original is
    at `dest`. None when the source was deleted, else the words of why it
    stays (nothing is deleted then). Never on `stat` alone: the source and
    the copy are read whole at that moment, under the ledger's lock, and
    compared with each other and with the ledger's line. In this order:
    1. a stop asked (Ctrl+C, an abort) keeps it;
    2. a class that is never sent (_NEVER_SEND) keeps it -- the "already
       there" shortcut of _send_decide answers before that question -- and
       so does class D, a pixel check that failed (round M2);
    3. a source changed since this run read it;
    4. a photo with class A or B, or with a JXL at one of its outputs, needs
       the encoder's mark (`mark`: this run's delete gate proved its JXLs,
       _release_mark) -- else "its JXL was not proven" (V4, V9, V10);
    5. a photo of class A or B needs its main JXL (`output`) at its place,
       so the copy is left out once its source is gone (R2) (V16);
    6. the source and the copy must be two files (_same_file is False);
    7. the ledger names `dest` as copied from `source` (V13, V14);
    8. the copy is flushed to the disk (V11);
    9. under the ledger's lock (another run's R4 takes it too): the stat of
       both, the source against the mark, the size and MD5 of both against
       the ledger line (the copy read first, the source last, each held so
       that no other program can change it, round M2), their file id, size
       and date again, the stop again, the one-file question again, then the
       delete through the source's own handle (_release_locked)."""
    source, dest = Path(str(source)), Path(str(dest))
    st = _script_get(g, "_SEND_STATE") or {}
    key = _np_key(source)
    if _interrupted(g) or _aborted(g):
        return "the run was stopped"
    never = cls & _NEVER_SEND
    if never:
        c = sorted(never, key=list(_NP_CLASSES).index)[0]
        return f"{_NP_CLASSES[c][0]}: {_NP_CLASSES[c][2]}"
    if NP_PIXELS in cls:
        # Round M2 (m2 of the M1 check): a pixel check that failed, or could
        # not be made, keeps the source -- the next run tries again where
        # the photo is.
        return ("its JXL failed the pixel check, or it could not be made: the next run "
                "tries again where the photo is")
    if _source_changed_since_read(g, source):
        return "the photo changed since this run read it"
    imperfect_jxl = bool(cls & {NP_PICTURE, NP_METADATA})
    finals = list((st.get("finals") or {}).get(key) or ())
    if output and str(output) not in finals:
        finals.append(str(output))
    jxl_there = [f for f in finals if _path_state(f) != PATH_ABSENT]
    if (imperfect_jxl or jxl_there) and mark is None:
        why = (st.get("unproven") or {}).get(key)
        return ("its JXL was not proven by this run's delete checks"
                + (f" ({why})" if why else ""))
    if imperfect_jxl and (not output or _path_state(output) != PATH_PRESENT):
        name = Path(str(output)).name if output else "of its main name"
        return (f"its JXL {name} is not at its place: without it, the copy would be taken "
                f"for the photo")
    same = _same_file(source, dest)
    if same is not False:
        return ("the copy is the source itself" if same else
                "whether the copy is the source itself cannot be told")
    why, _line = _release_ledger_problem(source, dest)
    if why:
        return why
    if not _flush_to_disk(g, dest):
        return "the copy could not be flushed to the disk (read-only or in use?)"
    try:
        lock = _ledger_locked(dest.parent)
        lock.__enter__()
    except OSError as e:
        return f"the lock of {SENT_LEDGER_FILE} could not be taken ({e})"
    try:
        return _release_locked(g, source, dest, mark)
    finally:
        lock.__exit__(None, None, None)


def _release_identity(st, posix=os.name != "nt"):
    """What the release compares of a file before and after it reads it
    (round M2, m1 of the M1 check): its volume and file id with its size and
    date -- a file renamed over it, or put back with its old size and date,
    has another id. Round dev8 (N2 of the M2 check): elsewhere than on
    Windows nothing holds the files during the compare, so their change time
    is compared too -- every write and every date put back moves it, and no
    program can set it back."""
    if posix:
        return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)


def _release_locked(g, source, dest, mark):
    """Step 9 of _release_source, the caller holding the ledger's lock.
    Round M2 (m1 of the M1 check): the copy is read first and the source
    last, each through a handle held until the source is deleted
    (_HeldFile: on Windows no other program can write, rename over or delete
    either meanwhile, and the source is deleted through its own handle); the
    file ids are compared with the sizes and dates, before and after."""
    why, line = _release_ledger_problem(source, dest)
    if why:
        return why
    try:
        s0, d0 = os.stat(source), os.stat(dest)
    except OSError as e:
        return f"the photo or its copy cannot be looked at ({e})"
    if mark is not None and (s0.st_size, s0.st_mtime_ns) != tuple(mark):
        return "the photo changed since this run's delete checks"
    if not s0.st_size == d0.st_size == line["size"]:
        return "the copy is not the photo byte for byte, or not as recorded (the sizes differ)"
    changed = "the photo or its copy changed while they were compared"
    try:
        held_d = _HeldFile(dest)
    except OSError as e:
        return f"the copy cannot be held for the compare (open in another program?) ({e})"
    try:
        try:
            if _release_identity(held_d.stat()) != _release_identity(d0):
                return changed
            md5_d = md5_of_file(held_d)
        except OSError as e:
            return f"the photo or its copy cannot be read ({e})"
        try:
            held_s = _HeldFile(source, delete=True)
        except OSError as e:
            return f"the photo cannot be held for the compare (open in another program?) ({e})"
        try:
            try:
                if _release_identity(held_s.stat()) != _release_identity(s0):
                    return changed
                md5_s = md5_of_file(held_s)
            except OSError as e:
                return f"the photo or its copy cannot be read ({e})"
            if not md5_s == md5_d == line["md5"]:
                return "the copy is not the photo byte for byte, or not as recorded"
            try:
                now_s = (os.stat(source), held_s.stat())
                now_d = (os.stat(dest), held_d.stat())
            except OSError as e:
                return f"the photo or its copy cannot be looked at ({e})"
            if (any(_release_identity(x) != _release_identity(s0) for x in now_s)
                    or any(_release_identity(x) != _release_identity(d0) for x in now_d)):
                return changed
            if _interrupted(g) or _aborted(g):
                return "the run was stopped"
            if _same_file(source, dest) is not False:
                return "whether the copy is the source itself cannot be told"
            try:
                held_s.delete()
            except OSError as e:
                return f"the source could not be deleted ({e})"
            return None
        finally:
            held_s.close()
    finally:
        held_d.close()


def _drop_redundant_copies(g, sources=None, dry_run=False, entries=None) -> int:
    """A copy an earlier run sent (`<the JXL's folder>\\<the source's name>`)
    whose photo now has a perfect JXL goes -- only while the source is there
    with the same bytes (size + MD5), so its removal loses nothing whatever
    happens next; never the source itself, never when the source is on the
    list (not perfect), never without a JXL at the output. Called before a
    deleting run's gate for the sources it is about to judge (`sources`,
    the gate may delete them next), and at the end of every run that sends.
    Returns how many went."""
    if not _sending(g):
        return 0
    st = _script_get(g, "_SEND_STATE")
    with _NOT_PERFECT_LOCK:
        handled = dict(g._NOT_PERFECT_HANDLED)
        names = dict(st.get("sources") or {})
        listed = {k for (k, _c) in g._NOT_PERFECT}
    if entries is not None:
        listed |= {_np_key(e["file"]) for e in entries}
    wanted = None if sources is None else {_np_key(s) for s in sources}
    removed = 0
    for key, output in sorted(handled.items()):
        if (wanted is not None and key not in wanted) or key in listed:
            continue
        source = names.get(key) or key
        if not _sends_this_kind(source, output):
            continue
        dest = _sent_place(source, output)
        if _np_key(dest) == key:
            continue
        if (_path_state(dest) != PATH_PRESENT or _path_state(output) != PATH_PRESENT
                or _path_state(source) != PATH_PRESENT):
            continue
        if _same_file(source, dest) is not False:
            continue                # B1 of the round 127 check: one file, or cannot tell
        if _ledger_entry_of(dest) is None:
            continue                # fix pass 3: only a file this toolkit sent
        if dry_run:
            if not _same_file_bytes(source, dest):
                continue
            g.logger.info(f"DRY | would remove {dest}: the original sent earlier "
                          f"(its photo now has a perfect JXL; the source is there)")
            continue
        if _interrupted(g):
            continue
        # Round M1 (the move plan's 4.2, V21): the byte compare and the unlink
        # under the ledger's lock, which the release of a source takes too --
        # two runs at once can never delete both the copy and its source.
        try:
            lock = _ledger_locked(dest.parent)
            lock.__enter__()
        except OSError as e:
            g.logger.warning(f"The original sent earlier could not be removed: {dest} ({e})")
            continue
        try:
            if not _same_file_bytes(source, dest) or _interrupted(g):
                continue
            try:
                os.unlink(str(dest))
            except OSError as e:
                g.logger.warning(f"The original sent earlier could not be removed: {dest} "
                                 f"({e})")
                continue
            try:
                _ledger_change(dest.parent, dest.name, drop=True)
            except OSError:
                pass                # a line without its file is pruned later
        finally:
            lock.__exit__(None, None, None)
        removed += 1
        g.logger.info(f"Removed {dest}: the original sent earlier (its photo now has a "
                      f"perfect JXL, and {Path(str(source)).name} is there with the same "
                      f"bytes)")
    if removed:
        counts = st.setdefault("counts", {k: 0 for k in _SEND_STATUSES})
        counts["removed"] = counts.get("removed", 0) + removed
    return removed


def _recorded_original_verdict(g, r, e, keys, where, read=True):
    """Round 127R ("a recorded copy is never a photo", the re-plan of
    2026-12-19, section 3.1): whether a source `r` that its folder's ledger
    names (entry `e`) is a photo of this run, from `stat` alone -- never its
    bytes, never the marks of a JXL, whatever this run's layout. None = a
    photo of the run like any other (v2.31.2-dev2's behaviour); else (kind,
    the photo it was sent from, the output to list it with):
    - R1: its photo is there -- it is left out of every run, in every job,
      whatever its bytes and wherever this run writes ("copy" when it has
      the recorded size and its photo's date, _untouched_copy, else
      "other": the words only);
    - R2: its photo is gone -- it is left out while a file is at the output
      this run plans for it ("gone" when it has the recorded size, else
      "gone_other": the words only); with nothing there it IS the photo now.
    Only a doubt of identity stays v2.31.2-dev2's: a line of another kind
    than "copied" (an older build's "moved"), a photo that is this very file
    under another name or cannot be told apart from it, a photo or an output
    that cannot be looked at. `read` no longer changes the answer (the
    wizard's plan and the run decide alike): it only says whether the run
    says so (_sent_original_verdicts)."""
    if e.get("how") != "copied":
        return None
    src = e.get("source")
    if not src:
        return None
    state = _path_state(src)
    if state == PATH_PRESENT:
        if _same_file(r, src) is not False:
            return None                 # the file itself, or cannot tell
        s = keys.get(_np_key(src))
        o_s = where(s) if s is not None else None
        kind = "copy" if _untouched_copy(r, src, e.get("size")) else "other"
        return kind, (s if s is not None else src), (o_s or where(r))
    if state != PATH_ABSENT:
        return None
    o_r = where(r)
    if o_r is None or _path_state(o_r) != PATH_PRESENT:
        return None                     # nothing at its output: it is the photo now
    try:
        recorded = os.path.getsize(r) == e["size"]
    except OSError:
        return None
    return ("gone" if recorded else "gone_other"), src, o_r


def _untouched_copy(copy, photo, size) -> bool:
    """A recorded copy nobody touched, from `stat` alone (round 127R): the
    size its ledger line records, and its photo's date (a copy keeps the
    date of the file it was sent from, _copy_flushed), 2 s apart at most --
    exFAT, FAT and many NAS keep a date to 2 s, so a copy on such a volume
    is born with its date rounded. Never the bytes: an edit that keeps the
    size and the date is not seen (the words only)."""
    try:
        sc, sp = os.stat(str(copy)), os.stat(str(photo))
    except OSError:
        return False
    return sc.st_size == size and abs(sc.st_mtime_ns - sp.st_mtime_ns) <= 2_000_000_000


def _sent_original_verdicts(g, sources, output_of, read=True, single=False) -> dict:
    """{key of a source: (that source, kind, its photo, output)} for every
    source of the run that an original's ledger (SENT_LEDGER_FILE) records
    and _recorded_original_verdict leaves out. One ledger read per folder;
    only the recorded files and their photos are placed by `output_of` (the
    script's own resolver; an error = not placed), never every file of a
    large tree (#665). With `read`, each one is said
    (_note_recorded_original: INFO, or a WARNING and the list). `single`:
    the run was given one file (a one-file run, a serve job)."""
    keys = {}
    for s in sources:
        keys.setdefault(_np_key(s), s)
    ledgers, recorded = {}, []
    for s in sources:
        folder = os.path.dirname(os.path.abspath(str(s)))
        fk = os.path.normcase(folder)
        if fk not in ledgers:
            ledgers[fk] = (_ledger_read(folder)
                           if os.path.isfile(os.path.join(folder, SENT_LEDGER_FILE)) else {})
        e = ledgers[fk].get(os.path.normcase(Path(str(s)).name))
        if e is not None:
            recorded.append((s, e))
    if not recorded:
        return {}
    outs = {}

    def where(s):
        k = _np_key(s)
        if k not in outs:
            try:
                outs[k] = output_of(s)
            except Exception:
                outs[k] = None
        return outs[k]

    found = {}
    for r, e in recorded:
        v = _recorded_original_verdict(g, r, e, keys, where, read)
        if v is not None:
            found[_np_key(r)] = (r,) + tuple(v)
    if read:
        for _k, (r, kind, original, output) in sorted(found.items()):
            # m1 of the round 127R check: "the photo the run converts" only
            # when the photo is a source of this run.
            _note_recorded_original(g, r, original, kind, output,
                                    taken=_np_key(original) in keys,
                                    single=single and len(sources) == 1)
    return found


# The one advice for a file left out by R1 or R2 (the re-plan of 2026-12-19,
# section 4; m1-m3 of round 127's fix-check 6): the only one every check
# found safe in every case. Never "delete", "move it out", "remove the JXL"
# nor "keep the one you want" (tests/test_r127r_recorded_copy.py).
_RECORDED_ADVICE = "to have this file treated as a photo, give it another name"


# The list's "what was done" of a file R1 or R2 leaves out (and of the one
# file of a one-file run or a serve job left out so: m2 of the round 127R
# check). A caller reads it in a serve answer's `not_perfect` (class
# safety_gate, `file` = the job's input) to tell "left out on purpose" from
# "failed": keep the words.
_RECORDED_ACTION = "left out of the run"
# What a one-file run (a serve job too) adds to the line and the list.
_RECORDED_SINGLE = ("it is the one file this run was given: no output is written for it, "
                    "on purpose (not a failure)")


def _note_recorded_original(g, copy, original, kind, output=None, taken=True,
                            single=False) -> None:
    """Say a recorded file that R1 or R2 leaves out of the run (round 127R).
    "copy" (its photo there, _untouched_copy): INFO, the copy as it was
    sent; its photo is listed with its own class. "gone" (its photo gone,
    the size recorded, a file at its output): INFO. "other" (its photo
    there, another size than recorded or another date than the photo's) and
    "gone_other" (its photo gone, another size than recorded): a WARNING
    that says the facts `stat` gives -- this toolkit copied an original to
    that name; its size or date differ from the record; the photo there or
    not, and "the photo the run converts" only when it is a source of this
    run (`taken`, m1 of the round 127R check) -- and the one advice. No text
    says which bytes a file or a JXL holds: nothing is read. Every kind but
    "copy" is on the list (a safety rule: nothing to do, never sent) with
    its photo's output, so the list file of that folder names it too: once
    its photo is gone it may hold what no JXL holds. `single` (the one file
    of a one-file run or a serve job, m2 of that check): every kind, "copy"
    too, is a WARNING and on the list, and says that no output is written
    for it on purpose -- the run's answer was "exit 0, nothing written,
    nothing said", which a caller (photo-backup) took for a failed
    conversion. The words never decide anything."""
    name = Path(str(original)).name
    if kind == "copy" and not single:
        # m6 of the round 127R check: the record holds the size; the date
        # compared is the photo's (_untouched_copy).
        g.logger.info(f"Left out: {copy} -- the original of {original} that this toolkit "
                      f"copied there earlier (the size recorded, and the date of {name}): not "
                      f"a photo of its own")
        return
    sent = f"this toolkit copied the original of {original} to this name"
    warn = kind in ("other", "gone_other") or single
    if kind == "copy":
        facts = (f"the size recorded, and the date of {name}, which is still there: this "
                 f"file is not a photo of its own (never converted, overwritten nor removed)")
    elif kind == "gone":
        facts = (f"{name} is no longer there and {output} is at its output: this file is "
                 f"never converted over it, overwritten nor removed")
    elif kind == "other":
        there = (f"{name} is still there and is the photo the run converts" if taken
                 else f"{name} is still there")
        facts = (f"its size or date differ from the record (the photo saved again, this "
                 f"copy changed since, or another file put at its name). {there}: this file "
                 f"is never converted, overwritten nor removed")
    else:
        facts = (f"its size differs from the record (this copy changed since, or another "
                 f"file put at its name). {name} is no longer there and {output} is at its "
                 f"output: this file is never converted over it, overwritten nor removed")
    if single:
        facts = f"{facts}; {_RECORDED_SINGLE}"
    text = f"{sent}; {facts}; {_RECORDED_ADVICE}"
    (g.logger.warning if warn else g.logger.info)(f"Left out: {copy} -- {text}")
    # An untouched copy given alone names no output: the run's list, its
    # --summary-json and a serve answer carry it, but no folder's list file
    # (its line would stay there, for a file no later run lists).
    _note_not_perfect(g, copy, NP_SAFETY, text,
                      output=None if kind == "copy" else output, action=_RECORDED_ACTION)


def _drop_sent_originals(g, sources, output_of, read=True, single=False) -> list:
    """The list of sources without the files a ledger names that
    _sent_original_verdicts leaves out (R1 and R2, round 127R), and without
    the twin of a lost record (R6, _drop_lost_record_twins). `single`: the
    run was given one file (the input is a file: a one-file run, a serve
    job), which is then said as left out on purpose (m2 of the round 127R
    check). R6 needs two sources: never in such a run."""
    sources = list(sources)
    found = _sent_original_verdicts(g, sources, output_of, read, single=single)
    if found:
        sources = [s for s in sources if _np_key(s) not in found]
        # Round M2 (m3 of the M1 check): where the encoder sweeps the
        # leftover temps of recorded originals (_recorded_originals_of).
        seen = _script_get(g, "_RECORDED_COPY_FOLDERS")
        if seen is not None:
            seen.update(os.path.dirname(k) for k in found)
    return _drop_lost_record_twins(g, sources, output_of, read)


def _drop_lost_record_twins(g, sources, output_of, read=True) -> list:
    """R6 of round 127R (the re-plan of 2026-12-19, the owner's yes to its
    question 3: the design's own rule, as a fallback for a record deleted by
    hand or a restore without it). A source that no record names, in the
    folder of its own output, the same bytes as the ONE other source of this
    run that maps to that output, is left out: converting it could only
    give that output again, and leaving out a byte-for-byte twin loses
    nothing. Without it the run stops with "Duplicate output destination"
    (exit 2) at every run, as v2.31.2-dev2 does -- and still does for every
    other shape: three or more sources of one output, none of them in its
    folder, two in it, a file a record names, one file under two names. The
    only change for a run that does not send: a file put by hand beside its
    JXL that is the same bytes as its photo. Only names held by two sources
    or more are placed by `output_of` (#665). `read` False (the wizard's
    plan): the sizes only, so a same-size file of other bytes is left out by
    the plan and stops the run (accepted)."""
    by_name = {}
    for s in sources:
        by_name.setdefault(os.path.normcase(Path(str(s)).name), []).append(s)
    groups = [grp for grp in by_name.values() if len(grp) > 1]
    if not groups:
        return sources
    ledgers = {}

    def recorded(s):
        folder = os.path.dirname(os.path.abspath(str(s)))
        fk = os.path.normcase(folder)
        if fk not in ledgers:
            st = _path_state(os.path.join(folder, SENT_LEDGER_FILE))
            ledgers[fk] = None if st == PATH_UNREADABLE else (
                _ledger_read(folder) if st == PATH_PRESENT else {})
        led = ledgers[fk]
        return led is None or os.path.normcase(Path(str(s)).name) in led

    drop = {}
    for grp in groups:
        by_out = {}
        for s in grp:
            try:
                o = output_of(s)
            except Exception:
                o = None
            if o is not None and _sends_this_kind(s, o):
                by_out.setdefault(_np_key(o), []).append((s, o))
        for pairs in by_out.values():
            if len(pairs) != 2:
                continue
            inside = [(s, o) for s, o in pairs
                      if os.path.normcase(os.path.dirname(os.path.abspath(str(s))))
                      == os.path.normcase(os.path.dirname(os.path.abspath(str(o))))]
            if len(inside) != 1:
                continue
            s, o = inside[0]
            twin = next(x for x, _o in pairs if x is not s)
            if recorded(s) or _same_file(s, twin) is not False:
                continue
            try:
                same = os.path.getsize(s) == os.path.getsize(twin)
            except OSError:
                continue
            if same and read:
                same = _same_file_bytes(s, twin)
            if same:
                drop[_np_key(s)] = (s, twin, o)
    if not drop:
        return sources
    if read:
        for _k, (s, twin, o) in sorted(drop.items()):
            g.logger.info(f"Left out: {s} -- the same bytes as {twin}, in the folder of their "
                          f"JXL {Path(str(o)).name}, and no record of sent originals names it: "
                          f"not a photo of its own (never converted, overwritten nor removed)")
    return [s for s in sources if _np_key(s) not in drop]


def _serve_send_refusal(ns, g):
    """A serve process sends nothing (photo-backup's contract: a job's
    output folder holds what a single call writes, and the owner's round 3
    lets photo-backup copy the TIFF itself)."""
    if getattr(ns, "on_imperfect", None) not in (None, "list"):
        return f"--on-imperfect {ns.on_imperfect} (it sends originals)"
    for name, flag in SEND_GROUP_FLAGS.items():
        if getattr(ns, "on_" + name, None) == "send":
            return f"{flag} send (it sends originals)"
    if _script_get(g, "ON_IMPERFECT", "list") not in (None, "list"):
        return f"ON_IMPERFECT = {_script_get(g, 'ON_IMPERFECT')!r} (the script's setting)"
    return None


def _log_edited_replaced(g, what: str) -> None:
    """The edited outputs an --overwrite run replaced (the script's
    _EDITED_REPLACED: the transcoder's exports since 2.31.1-dev2, Q1; the
    decoder's TIFFs since dev7, A-059), once more at the end of the run as
    "Edited <what> replaced (N):" — WARNING, never ERROR (each was said when
    it was replaced), the first _RECAP_MAX names, like _log_failure_recap."""
    names = list(g._EDITED_REPLACED)
    if not names:
        return
    g.logger.warning(f"Edited {what} replaced ({len(names)}):")
    for name in names[:_RECAP_MAX]:
        g.logger.warning(f"  -> {name}")
    if len(names) > _RECAP_MAX:
        g.logger.warning(f"  ... and {len(names) - _RECAP_MAX} more (each one above)")


# === JXL finders of the decoder and the recompressor ===


# The name suffix of a JXL whose pixel check failed in a deleting run (#701,
# the owner's call 2026-11-22): `<name>_jxlphoto-error.jxl` keeps the file for
# a look without letting it pass for the archive — the next run encodes the
# photo again, and no script's folder scan takes it as a source.
ERROR_SUFFIX = "_jxlphoto-error"


def _is_error_output(path) -> bool:
    """A JXL renamed after a failed round-trip check (ERROR_SUFFIX)."""
    return Path(path).stem.lower().endswith(ERROR_SUFFIX)


def _set_failed_output_aside(g, bad, final=None) -> str:
    """#701: a JXL this run wrote that failed its pixel check never keeps its
    final name — the next --sync would take it as up to date. Renamed
    <stem>_jxlphoto-error.jxl; when that fails (the previous error file open
    in a viewer: the targeted review's O4), <stem> (2)_jxlphoto-error.jxl and
    on, never over another file; when no rename works, the failed JXL is
    deleted (this run wrote it, and its source is kept). Returns the words for
    the ERROR line. `final` (round 126, the transcoder's pixel check before
    the swap): the name the error name is made from when `bad` is the run's
    temp (`<uuid>_<name>.jxl.tmp`)."""
    bad = Path(bad)
    base = Path(final) if final is not None else bad
    first = None
    names = [base.with_name(base.stem + ERROR_SUFFIX + base.suffix)]
    names += [base.with_name(f"{base.stem} ({n}){ERROR_SUFFIX}{base.suffix}")
              for n in range(2, 10)]
    if final is not None and os.path.normcase(str(bad.parent)) != os.path.normcase(
            str(base.parent)):
        # Round 126 fix pass (m3): a staged JXL goes to the destination too
        # (its folder made, as an output's would be); another volume is a
        # copy through a temp beside the target, then the staged file goes.
        try:
            base.parent.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            first = e
    for i, target in enumerate(names):
        # Round 122 (U-31): a name that cannot be looked at is not free.
        if i and g._path_state(target) != PATH_ABSENT:
            continue
        try:
            os.replace(bad, target)
            return f"its JXL was renamed {target.name}"
        except OSError as e:
            first = first or e
            if g._path_state(bad) == PATH_ABSENT:
                return f"its JXL is gone ({e})"
            if final is not None and target.parent.is_dir():
                # Named as the final output's temp (fix pass 2, m3): a kill
                # here leaves what the next run's orphan sweep removes.
                tmp = target.with_name(f"{uuid.uuid4().hex}_{base.name}.tmp")
                try:
                    shutil.copy2(bad, tmp)
                    os.replace(tmp, target)
                    bad.unlink(missing_ok=True)
                    return f"its JXL was moved to {target.name}"
                except OSError as e2:
                    first = first or e2
                    try:
                        tmp.unlink(missing_ok=True)
                    except OSError:
                        pass
    try:
        bad.unlink()
        return (f"its JXL could not be renamed ({first}), so it was deleted (it failed, "
                f"and this run wrote it)")
    except OSError as e:
        return (f"its JXL could not be renamed ({first}) or deleted ({e}): delete "
                f"{bad.name} by hand, or the next run takes it as up to date")


def _iter_jxls(g, paths, root=None):
    """The .jxl files among `paths` (each real file once, sorted), with the scan
    progress. A script that has EXCLUDE_FOLDERS (the decoder) leaves out the
    files below those folders and says how many; one without it (the
    recompressor) filters nothing. A JXL named *_jxlphoto-error (#701) is
    never a source, and the count of those is said."""
    exclude = _script_get(g, "EXCLUDE_FOLDERS", None)
    seen = set()
    files = []
    excluded = 0
    error_named = 0
    sieve = _AsideSieve()
    _scan = g._scan_state(root)
    for f in paths:
        g._scan_tick(_scan, len(files), f)
        if f.suffix.lower() not in g.JXL_EXTS:
            continue
        if _is_error_output(f):
            error_named += 1
            continue
        try:
            if not f.is_file():
                continue
            key = f.resolve()
        except OSError:
            continue
        if sieve.passes_over(os.path.dirname(f), file=key):
            continue
        if exclude is not None and _path_excluded_below_root(f, root, exclude):
            excluded += 1
            continue
        if key not in seen:
            seen.add(key)
            files.append(f)
    g._scan_done(_scan, len(files))
    sieve.say(g)
    if excluded > 0:
        g.logger.info(f"Excluded {excluded} file(s) under: {', '.join(exclude)}")
    if error_named:
        g.logger.info(f"Left out {error_named} JXL(s) named *{ERROR_SUFFIX}: an encode "
                      f"whose round-trip check failed, kept for a look, never a source")
    return sorted(files)


def find_jxls_mode6(g, input_path):
    """Mode 6: only JXLs inside folders containing EXPORT_MARKER (any subfolder).
    The recursive walk is the script's own (the recompressor skips its own
    output folders there)."""
    all_jxls = g.find_jxls_recursive(input_path)
    filtered = []
    marker_lower = g.EXPORT_MARKER.lower()
    skipped_other = 0
    for j in all_jxls:
        # Match only directory parts; the filename itself is not an anchor.
        # The absolute path's parts (A-060): a relative input held no marker.
        parts_str = list(Path(os.path.abspath(j)).parts[:-1])
        export_idx = _marker_anchor_index(parts_str, input_path, marker_lower)
        if export_idx is not None:
            below = [p.lower() for p in parts_str[export_idx + 1:]]
            if g._skip_other_tool_output(below, honor_requested_subfolder=False):
                skipped_other += 1
                continue
            filtered.append(j)
    g._log_other_tool_skips(skipped_other)
    return sorted(filtered)


def find_jxls_mode7(g, input_path):
    """Mode 7: only JXLs inside EXPORT_MARKER/EXPORT_JXL_SUBFOLDER."""
    all_jxls = g.find_jxls_recursive(input_path)
    filtered = []
    marker_lower = g.EXPORT_MARKER.lower()
    subfolder_lower = g.EXPORT_JXL_SUBFOLDER.lower()
    skipped_other = 0
    for j in all_jxls:
        # Match only directory parts; the filename itself is not an anchor.
        # The absolute path's parts (A-060): a relative input held no marker.
        parts_str = list(Path(os.path.abspath(j)).parts[:-1])
        export_idx = _marker_anchor_index(parts_str, input_path, marker_lower)
        if export_idx is None:
            continue
        if g._skip_other_tool_output([p.lower() for p in parts_str[export_idx + 1:]]):
            skipped_other += 1
            continue
        if g.EXPORT_JXL_SUBFOLDER:
            if export_idx + 1 < len(parts_str) and parts_str[export_idx + 1].lower() == subfolder_lower:
                filtered.append(j)
        else:
            filtered.append(j)
    g._log_other_tool_skips(skipped_other)
    return sorted(filtered)


# === Setting originals aside (3.0.0) ===
#
# An original whose JXL was proven is RENAMED, on the same volume, into
#   <base>\jxl-photo set aside\<date hour-minute>\<its path below base>
# with base the volume's root, or the user's own Windows folder for a photo in
# there. Four words, for a program (jxl-photo's window), hidden from --help
# (AGENTS.md says why). The first three delete no photo:
#   --set-aside-look OUT    plans as --sync does and writes what may go, and
#                           why the rest stays, into OUT (JSON);
#   --set-aside LIST        only the photos of LIST, only while they are what
#                           the look saw, and only after the delete gate as it
#                           is: then the held rename. Never converts;
#   --set-aside-back FOLDER renames them back, never over a file;
#   --set-aside-delete FOLDER deletes them for good, see "Deleting for good".
# The journal in the folder is written BEFORE the rename ("going", flushed),
# so whatever stops a run, a photo is whole in one of its two places and the
# journal names both. People will delete that folder by hand: whatever enters
# it has been proven at that moment.
ASIDE_FOLDER = "jxl-photo set aside"
ASIDE_JOURNAL = "jxlphoto_set_aside.jsonl"
ASIDE_LOCK = "jxlphoto_set_aside.lock"
ASIDE_LIST_KIND = "jxl-photo set aside look"
ASIDE_FORMAT = 1
# What a dated folder holds: said by every "start" line of its journal, never
# by the folder's name (somebody may rename it). "originals": proven against
# their JXLs, all of a press. "older_jxls": what --new-export replaced, each
# the ONLY file that gives an older JPEG back -- never to be deleted for good
# by a program. One folder never holds both (_aside_only).
ASIDE_ORIGINALS, ASIDE_OLDER = "originals", "older_jxls"
ASIDE_OLDER_NAME = " older JXLs, keep"      # behind the date and time
# A preset or an expert flag that holds one of them is refused.
ASIDE_OPTIONS = ("--set-aside-look", "--set-aside", "--set-aside-back", "--set-aside-delete")
# Explorer's own limit, in UTF-16 units: people must be able to open, move and
# delete what lies in the folder.
_ASIDE_PATH_MAX = 259

# code -> words. The code is for the program that asks, the words for the log.
ASIDE_WHY = {
    "not_converted": "it has no JXL yet, or not for every page",
    "changed_since": "it changed after its JXL was made: convert (sync) first",
    "exported_again": "its JXL holds an earlier JPEG of this name, which a sync never replaces: "
                      "give it another name, or move that JXL to another folder, then convert (sync)",
    "above_limit": "its JXL is a smaller copy, not an archive of it",
    "distance_unknown": "its JXL does not say how it was encoded",
    "no_marks": "its JXL does not say which photo it came from",
    "no_record": "its JXL has no integrity record: this master was made before v2.31.1 and can't be "
                 "proven; made again, it can",
    "other_place": "its JXL names a file of another folder or name",
    "other_photo": "the JXL's name is another photo's",
    "reduced_copy": "it holds less than its JXL",
    "two_for_one": "two photos would share one JXL name, so the whole folder is refused",
    "left_out": "its JXL leaves something out",
    "not_lossless": "its JXL is no exact copy of the JPEG",
    "made_from_master": "it is a copy made from a master",
    "unreadable": "the photo is damaged or cannot be read",
    "cannot_tell": "its JXL could not be read",
    "jxl_damaged": "its JXL is damaged",
    "cloud": "it is in a folder a cloud program keeps: taking it out would delete it there too",
    "name_too_long": "its name would be too long in the other folder",
    "name_not_openable": "a folder or file name in its path ends in a dot or a space",
    "link": "it is a link to a file that lies elsewhere",
    "second_name": "the same file has a second name (hard link) elsewhere",
    "other_volume": "it lies on another volume than the folder for it",
    "in_aside_folder": "it lies in a set-aside folder already",
    # only at the press
    "not_offered": "the look did not offer it",
    "not_in_plan": "this folder's run does not take it",
    "gone": "it is no longer there",
    "changed_since_look": "it changed since the look",
    "jxl_changed": "its JXL is gone or changed since the look",
    "open_elsewhere": "it is open in another program",
    "jxl_open_elsewhere": "its JXL is open in another program",
    "not_proven": "its JXL did not prove itself",
    "place_taken": "a file already lies at its place",
    "rename_failed": "Windows refused the rename",
    "stopped": "the run was stopped before it",
    # only when they are to be deleted for good
    "unknown_file": "no line of the journal names it",
    "no_line": "its line in the journal is not whole",
    "other_script": "the other script deletes this kind of photo",
    "changed_in_folder": "it was changed since it was set aside",
    "read_only": "it is write-protected",
    "jxl_gone": "its JXL is not where it was",
    "jxl_other": "the JXL at that place was not made from this photo",
    "data_differs": "the data in its JXL was not found equal to the original's (a rating given to "
                    "the JXL is enough), so the original stays",
    "jxl_in_aside": "its JXL lies in a set-aside folder itself",
    "delete_refused": "Windows refused to delete it",
}


def _long_path(path) -> str:
    """`path` with Windows' long-path prefix (the length limit does not
    count then); as it is elsewhere, or with the prefix already."""
    s = str(path)
    if os.name != "nt" or s.startswith("\\\\?\\"):
        return s
    s = os.path.abspath(s)
    return "\\\\?\\UNC\\" + s[2:] if s.startswith("\\\\") else "\\\\?\\" + s


def _plain_path(path):
    """`path` absolute and without that prefix; None when it would then name
    another file or none (a folder whose name ends in a dot, a volume id)."""
    s = str(path)
    if os.name == "nt" and s.startswith("\\\\?\\"):
        s = "\\\\" + s[8:] if s[4:8].upper() == "UNC\\" else s[4:]
        full = os.path.abspath(s)
        return full if os.path.normcase(full).rstrip("\\") == os.path.normcase(s).rstrip("\\") \
            else None
    return os.path.abspath(s)


def _under(path, folder) -> bool:
    """Does the plain path `path` lie in `folder`, or is it `folder`?"""
    a = os.path.normcase(str(path)).rstrip("\\/")
    b = os.path.normcase(str(folder)).rstrip("\\/")
    return a == b or a.startswith(b + os.sep)


def _utf16_units(text) -> int:
    return len(str(text).encode("utf-16-le", "surrogatepass")) // 2


def _is_aside_folder(folder) -> bool:
    """Does `folder` hold the journal? "Cannot look" counts as yes: a photo in
    there is not taken for a source of the library."""
    return _path_state(_long_path(os.path.join(str(folder), ASIDE_JOURNAL))) != PATH_ABSENT


class _AsideSieve:
    """What every search for photos asks of each folder it met: does it lie in
    a folder of originals set aside -- <ASIDE_FOLDER>\\<date>, or ASIDE_FOLDER
    itself, with the journal in it? A folder beside it without a journal is
    somebody's own and is searched, whatever its parent is called. By the path
    as walked and as it really is (a junction with another name). Asked once
    per folder, never per photo."""

    def __init__(self):
        self.count = 0
        self._tops, self._folders = {}, {}

    def _holds(self, folder) -> bool:
        if ASIDE_FOLDER not in str(folder).lower():
            return False
        parts = Path(str(folder)).parts
        for i, part in enumerate(parts):
            if part.lower() != ASIDE_FOLDER:
                continue
            for end in (i + 1, i + 2)[:len(parts) - i]:
                top = os.path.join(*parts[:end])
                key = os.path.normcase(top)
                if key not in self._tops:
                    self._tops[key] = _is_aside_folder(top)
                if self._tops[key]:
                    return True
        return False

    def passes_over(self, folder, real=None, file=None) -> bool:
        """`folder`, or its real path: `real`, or where `file`, the real path
        of a file in it, lies; asked here when neither is given."""
        key = str(folder)
        hit = self._folders.get(key)
        if hit is None:
            hit = self._holds(folder)
            if not hit:
                if file is not None:
                    real = os.path.dirname(str(file))
                elif real is None:
                    try:
                        real = os.path.realpath(key)
                    except (OSError, ValueError):
                        real = key
                hit = str(real) != key and self._holds(real)
            self._folders[key] = hit
        self.count += hit
        return hit

    def say(self, g) -> None:
        if self.count:
            g.logger.info(f"Passed over {self.count} file(s) in '{ASIDE_FOLDER}': originals set "
                          f"aside by jxl-photo")
            aside = _script_get(g, "_ASIDE")
            if aside:
                aside["passed_over"] = aside.get("passed_over", 0) + self.count


_NO_RUN_WRITES_THERE = "originals set aside by jxl-photo lie there, and no run writes there"


def _aside_input_problem(source, deletes, replaces=False, output=None):
    """Why a run may not take the file `source`, named by hand, or None. A
    search passes over the originals set aside; a file somebody names is taken
    -- but not by a run that deletes it, or puts another file in its place:
    only the journal knows where it lay, and it could never go back. Nor does
    any run write into such a folder (`output`; `_refuse_into_aside` asks of
    every planned output): the way back and --set-aside-delete are the only ways
    out of it."""
    if output and _AsideSieve().passes_over(os.path.abspath(str(output))):
        return f"{output}: {_NO_RUN_WRITES_THERE}. Choose another output folder"
    if not (deletes or replaces) or not os.path.isfile(str(source)) or not (
            _AsideSieve().passes_over(os.path.dirname(os.path.abspath(str(source))))):
        return None
    return (f"{source} is an original set aside by jxl-photo: a run that deletes its sources, or "
            f"replaces them, never takes one. Copy it to another folder first")


# --- cloud folders -------------------------------------------------------------

# As the programs name their folders; Google's two in English, Portuguese
# (Brazil, Portugal), German, Spanish, French, Italian and Japanese.
_CLOUD_NAMES = frozenset({
    "onedrive", "dropbox", "google drive", "googledrive", "iclouddrive", "icloud drive",
    "my drive", "meu drive", "o meu disco", "meine ablage", "mi unidad", "mon drive",
    "il mio drive", "マイドライブ",
    "shared drives", "drives compartilhados", "discos partilhados", "geteilte ablagen",
    "unidades compartidas", "drive partagés", "drives partagés", "drive condivisi", "共有ドライブ"})


def _cloud_folders() -> list:
    """The folders a cloud program of this user keeps, as Windows and Dropbox
    name them (the window's work.py has the same list)."""
    out = [os.environ.get(k) for k in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial")]
    for base in ("APPDATA", "LOCALAPPDATA"):
        if not os.environ.get(base):
            continue
        try:
            d = json.loads((Path(os.environ[base]) / "Dropbox" / "info.json").read_text("utf-8"))
            out += [v.get("path") for v in d.values() if isinstance(v, dict)]
        except (OSError, ValueError, AttributeError):
            pass
    try:
        import winreg
        top = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\SyncRootManager"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, top) as k:
            for i in range(winreg.QueryInfoKey(k)[0]):
                try:
                    with winreg.OpenKey(k, winreg.EnumKey(k, i) + r"\UserSyncRoots") as u:
                        out += [winreg.EnumValue(u, n)[1] for n in range(winreg.QueryInfoKey(u)[1])]
                except OSError:
                    pass
    except (ImportError, OSError):
        pass
    return [p for p in out if isinstance(p, str) and os.path.isabs(p)]


def _in_cloud(folder, roots=None) -> bool:
    """Does a cloud program keep `folder`? By its list, by the folder's own
    name (a share, another user's), by the volume's name (Google Drive is a
    drive of its own) and by Windows' mark of a file that waits in the cloud."""
    roots = _cloud_folders() if roots is None else roots
    seen = {str(folder)}
    try:
        real = _real_key(folder)
        if any(_in_folder(real, _real_key(r)) for r in roots):
            return True
        seen.add(real)
    except (OSError, ValueError):
        pass
    for p in seen:
        if any(_under(p, r) for r in roots):
            return True
        for part in Path(p).parts[1:]:
            low = unicodedata.normalize("NFC", part).lower()
            if low in _CLOUD_NAMES or low.startswith(("onedrive - ", "dropbox (")):
                return True
        if os.name == "nt":
            try:
                import ctypes
                k = ctypes.WinDLL("kernel32", use_last_error=True)
                name = ctypes.create_unicode_buffer(261)
                k.GetVolumeInformationW(os.path.splitdrive(p)[0] + "\\", name, 261, None, None,
                                        None, None, 0)
                at = k.GetFileAttributesW(_long_path(p)) & 0xFFFFFFFF
            except (AttributeError, OSError):
                continue
            # RECALL_ON_DATA_ACCESS, RECALL_ON_OPEN
            if "google drive" in name.value.lower() or (at != 0xFFFFFFFF and at & 0x440000):
                return True
    return False


# --- the place -----------------------------------------------------------------

def _aside_base(folder) -> str:
    """The folder that gets ASIDE_FOLDER for the photos below `folder` (a
    plain path): the user's own Windows folder for what lies in there, else
    the top of the volume `folder` is on -- of the volume the FILES are on: one
    mounted as a folder ends at that folder. Raises OSError."""
    dev = os.stat(folder).st_dev
    try:
        home = _plain_path(Path.home())
        if home and _under(folder, home) and os.stat(home).st_dev == dev:
            return home
    except (OSError, RuntimeError):
        pass
    top = folder
    while True:
        up = os.path.dirname(top)
        try:
            if up == top or os.stat(up).st_dev != dev:
                return top
        except OSError:
            return top
        top = up


def _aside_place_problem(folder, args):
    """(why, words) when the originals of a run with these arguments may not go
    into `folder` (<base>\\ASIDE_FOLDER\\<name>), or None. Asked at the look and
    again at the press, whose list is only a file."""
    source = _plain_path(args.input)
    plain = _plain_path(folder)
    if source is None or plain is None or os.path.normcase(plain) != os.path.normcase(
            str(folder).rstrip("\\/")):
        return "place", f"not a plain folder path: {folder}"
    top = args.input if Path(args.input).is_dir() else Path(args.input).parent
    try:
        base = _aside_base(_plain_path(top))
    except OSError as e:
        return "place", f"the input folder cannot be looked at ({e})"
    where = os.path.dirname(plain)
    parent = os.path.dirname(where)
    try:
        other = os.stat(parent).st_dev != os.stat(source).st_dev
    except OSError as e:
        return "place", f"the folder {parent} cannot be looked at ({e})"
    if other:
        return "other_volume", (f"{folder} is on another volume than the photos: they would be "
                                f"copied, not renamed")
    if _in_cloud(source) or _in_cloud(parent):
        return "cloud", (f"{source} is in a folder a cloud program keeps (OneDrive, Dropbox, "
                         f"Google Drive): taking photos out of it would delete them in the "
                         f"cloud and on every other device")
    if (os.path.normcase(parent) != os.path.normcase(base)
            or os.path.basename(where).lower() != ASIDE_FOLDER
            or not os.path.basename(plain)):
        return "place", (f"originals of {source} go into a folder of "
                         f"{os.path.join(base, ASIDE_FOLDER)}, not into {folder}")
    if _AsideSieve().passes_over(top):
        return "in_aside_folder", f"{source} is itself a folder of originals set aside"
    for d in (top, getattr(args, "output", None)):
        if d and _in_folder(_real_key(where), _real_key(d)):
            return "inside_run", (f"{where} would lie inside {d}, a folder of this very run: "
                                  f"choose the folders below it instead")
    return None


def _aside_outer_why(src, folder, cloud, devs):
    """(why, place below the base) of one photo by its place and kind alone;
    why "" = nothing against it. No photo is opened. `cloud` and `devs`
    remember the answer per folder."""
    base = os.path.dirname(os.path.dirname(folder))
    plain = _plain_path(src)
    if plain is None or any(p[-1:] in (" ", ".") for p in Path(plain).parts[1:]):
        return "name_not_openable", None
    if not _under(plain, base):
        return "other_volume", None
    rel = os.path.relpath(plain, base)
    parent = os.path.dirname(plain)
    if parent not in cloud:
        cloud[parent] = _in_cloud(parent, devs.setdefault("cloud", _cloud_folders()))
    if cloud[parent]:
        return "cloud", rel
    try:
        st = os.lstat(_long_path(plain))
        if "base" not in devs:
            devs["base"] = os.stat(base).st_dev
    except FileNotFoundError:
        return "gone", rel
    except OSError:
        return "unreadable", rel
    # A link: what Windows calls a name surrogate, never a mere mark of a
    # file (deduplication, compression).
    if S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) & 0x20000000:
        return "link", rel
    if getattr(st, "st_file_attributes", 0) & 0x440000:
        return "cloud", rel
    if st.st_nlink > 1:
        return "second_name", rel
    if st.st_dev != devs["base"]:
        return "other_volume", rel
    if _utf16_units(os.path.join(folder, rel)) > _ASIDE_PATH_MAX:
        return "name_too_long", rel
    return "", rel


# --- the command line ----------------------------------------------------------

def _aside_command(argv):
    """("set-aside" | "set-aside-back" | "set-aside-delete", path or None,
    options) when this command line is one of the three, else None. The whole
    shape of the first two is the word and one path: what the run does stands
    in the list, so that no word typed beside it can change it. The third:
    _aside_delete_words."""
    words = {"--set-aside", "--set-aside-back", "--set-aside-delete"}
    hit = next((a for a in argv if a.split("=", 1)[0] in words), None)
    if hit is None:
        return None
    word = hit.split("=", 1)[0]
    rest = list(argv)
    at = rest.index(hit)
    if "=" in hit:
        value, rest = hit.split("=", 1)[1], rest[:at] + rest[at + 1:]
    else:
        value, rest = (rest[at + 1] if at + 1 < len(rest) else None), rest[:at] + rest[at + 2:]
    return word[2:], value, rest


# What may not stand beside a look, by the parser's names: it deletes,
# overwrites, moves or converts something, or writes into a file.
_ASIDE_REFUSED = ("delete_source", "delete_skipped", "delete_confirm_off", "overwrite",
                  "no_overwrite_guard", "move_originals", "restamp_moved", "clear_icc_cache",
                  "clean_staging", "serve", "repair_jbrd", "auto_repair_jbrd", "decode",
                  "from_jxl", "force_convert", "format", "bit_depth", "icc_profile", "to_srgb",
                  "resize_long", "resize_short", "resize_percent", "strip")
# Of these, what a saved job may say all the same, and the wizard leaves out of
# its look (_aside_job_command): without it the look is the stricter one. The
# overwrite guard counts as on, a JXL that lacks metadata keeps its photo, no
# archive is repaired and no staging folder cleaned. `--provenance adopt` too:
# a JXL without a record of its photo is no proof. The press gets the look's own
# command line, so it is judged the same way. Typed by hand they are refused.
_ASIDE_LEFT_OUT = ("no_overwrite_guard", "strip", "clean_staging", "auto_repair_jbrd")
# Said by a preset for its conversions: they change nothing here.
_ASIDE_IDLE = {"restamp_then_sync": False, "on_imperfect": None, "on_left_out": None,
               "on_content_out": None, "on_failed": None, "staging": None,
               "summary_json": False, "new_export": None}


def _aside_line_problem(args):
    """The option that may not stand beside a look, or None."""
    for dest in _ASIDE_REFUSED:
        if getattr(args, dest, None) not in (None, False):
            return "--" + dest.replace("_", "-")
    if (getattr(args, "sharpen", None) or "none") != "none":
        return "--sharpen"
    if getattr(args, "provenance", None) == "adopt":
        return "--provenance adopt"
    return None


def _aside_job_command(parser, argv) -> tuple:
    """(the arguments of a saved job's run, as a look may have them; the words
    left out; why no look can be made with the rest, or None). The wizard asks,
    for --run-preset NAME --set-aside-look."""
    away = {s for a in parser._actions if a.dest in _ASIDE_LEFT_OUT for s in a.option_strings}
    kept, left, words = [], [], [str(a) for a in argv]
    while words:
        t = words.pop(0)
        if t in away:
            left.append(t)
        elif t == "--provenance=adopt" or t == "--provenance" and words[:1] == ["adopt"]:
            left.append("--provenance adopt")
            words = words if "=" in t else words[1:]
        else:
            kept.append(t)
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err):
            bad = _aside_line_problem(parser.parse_args(kept))
    except SystemExit:
        said = [x for x in err.getvalue().splitlines() if x.strip()]
        return kept, left, said[-1].split("error: ", 1)[-1] if said else "its command line is refused"
    return kept, left, bad and (f"this job runs with {bad}: its JXLs are not what proves an "
                                f"original, or it would write them anew")


def _aside_argv(parser, args) -> list:
    """The command line that says what `args` says, without the words of the
    look: the list carries it, and the press plans with it again."""
    # The two folders first: argparse of Python 3.12 and older loses the second
    # one behind an option.
    out, seen = [], set()
    for a in sorted(parser._actions, key=lambda a: bool(a.option_strings)):
        value = getattr(args, a.dest, None)
        if a.dest in ("set_aside_look", "dry_run", "help", "version") or a.dest in _ASIDE_IDLE:
            continue
        if not a.option_strings:
            if value is not None:
                out.append(str(value))
        elif a.nargs == 0:                  # a flag; two may share one name (--ram, --no-ram)
            if a.const is not None and value == a.const and a.default != a.const:
                out.append(a.option_strings[0])
        elif value is not None and value != a.default and a.dest not in seen:
            out.append(f"{a.option_strings[0]}={value}")
            seen.add(a.dest)
    return out


def _aside_begin(g, parser, args) -> None:
    """Right after the command line is read: turn this run into a look or a
    press (g._ASIDE), or into neither. It plans as a dry run of --sync."""
    armed = g._ASIDE.pop("armed", False)
    if not armed:
        g._ASIDE.clear()
    out = getattr(args, "set_aside_look", None)
    if out is None and not g._ASIDE:
        return
    bad = _aside_line_problem(args)
    if bad:
        parser.error(f"{bad} cannot stand beside --set-aside-look or in its list: setting "
                     f"originals aside converts, overwrites and deletes nothing")
    if out is not None:
        if g._ASIDE:
            parser.error("a list cannot hold a look")
        if args.input is None:
            parser.error("--set-aside-look needs an input folder")
        out = os.path.abspath(str(out))
        why = _aside_out_problem(out)
        if why:
            parser.error(f"--set-aside-look: {why}")
        g._ASIDE.update(look=out, argv=_aside_argv(parser, args))
    for dest, value in _ASIDE_IDLE.items():
        if hasattr(args, dest):
            setattr(args, dest, value)
    args.sync, args.dry_run = True, True


def _aside_settings(g) -> None:
    """After the per-run reset: the script's own settings that delete, overwrite
    or judge a JXL more mildly say nothing here."""
    if not g._ASIDE:
        return
    for name, value in (("DELETE_SOURCE", False), ("DELETE_SKIPPED", False),
                        ("OVERWRITE", "smart"), ("ON_IMPERFECT", "list"),
                        ("OVERWRITE_GUARD", True)):
        if name in g._g:
            setattr(g, name, value)
    if g._g.get("PROVENANCE_CHECK") == "adopt":
        g.PROVENANCE_CHECK = "path"


def _aside_out_problem(out, kind=ASIDE_LIST_KIND):
    """Why the look may not write its answer to `out`, or None. An answer of
    an earlier look goes at once: a look that fails must not leave it to be
    read as its own. Any other file there stays."""
    if not out.lower().endswith(".json"):
        return f"its file must end in .json: {out}"
    state = _path_state(out)
    if state == PATH_ABSENT:
        return None if os.path.isdir(os.path.dirname(out)) else f"no such folder: {out}"
    try:
        with open(out, encoding="utf-8") as f:
            ours = json.load(f).get("kind") == kind
    except (OSError, ValueError, AttributeError, RecursionError):
        ours = False
    if not ours:
        return f"a file that is no earlier look is there: {out}"
    try:
        os.unlink(out)
    except OSError as e:
        return f"the earlier look cannot be replaced ({e})"
    return None


def _aside_write_list(out, runs) -> None:
    """The look's answer. Raises OSError."""
    _aside_write_json(out, {
        "kind": ASIDE_LIST_KIND, "format": ASIDE_FORMAT, "version": TOOLKIT_VERSION,
        "made": datetime.now().isoformat(timespec="seconds"), "runs": runs})


def _aside_write_json(out, data) -> None:
    """Whole or not at all. Raises OSError."""
    tmp = f"{out}.{uuid.uuid4().hex}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)
        os.rename(tmp, out)
    except BaseException:
        _unlink_own_temp(tmp)
        raise


def _aside_read_list(path) -> list:
    """The runs of a list, every field of them checked, without the ones the
    look refused as a whole. Raises ValueError with the words, OSError."""
    with open(path, encoding="utf-8-sig") as f:
        try:
            d = json.load(f)
        except (ValueError, RecursionError) as e:
            raise ValueError(f"it is not JSON ({e})") from None
    if not isinstance(d, dict) or d.get("kind") != ASIDE_LIST_KIND:
        raise ValueError("it was not written by --set-aside-look")
    if type(d.get("format")) is not int or d["format"] != ASIDE_FORMAT:
        raise ValueError("another version of jxl-photo wrote it")
    runs = d.get("runs")
    if not isinstance(runs, list) or not runs:
        raise ValueError("it holds no run")

    def whole(v):
        return type(v) is int and v >= 0
    runs = [r for r in runs if not (isinstance(r, dict) and r.get("refused"))]
    if not runs:
        raise ValueError("the look refused every folder of it")
    for r in runs:
        ok = (isinstance(r, dict) and isinstance(r.get("script"), str)
              and isinstance(r.get("args"), list) and r["args"]
              and all(isinstance(a, str) for a in r["args"])
              and isinstance(r.get("photos"), list))
        ok = ok and isinstance(r.get("folder"), str) and r["folder"]
        for p in r["photos"] if ok else ():
            ok = ok and (isinstance(p, dict) and isinstance(p.get("source"), str)
                         and os.path.isabs(p["source"]) and isinstance(p.get("why"), str)
                         and whole(p.get("size")) and whole(p.get("mtime_ns"))
                         and isinstance(p.get("outputs"), list)
                         and all(isinstance(o, dict) and isinstance(o.get("path"), str)
                                 and whole(o.get("size")) and whole(o.get("mtime_ns"))
                                 for o in p["outputs"]))
        if not ok:
            raise ValueError("a run or a photo in it is not whole")
    return runs


# --- the journal ---------------------------------------------------------------

class _AsideStays(OSError):
    """One photo stays: its code (ASIDE_WHY) and the words."""

    def __init__(self, why, words=""):
        super().__init__(words or ASIDE_WHY.get(why, why))
        self.why = why
        self.words = words or ASIDE_WHY.get(why, why)

    def __str__(self):
        return self.words


class _AsideJournal:
    """The folder's journal, one JSON object per line. A line that cannot be
    written and flushed raises OSError: then no photo moves, that one or any
    later one (`dead`)."""

    def __init__(self, folder):
        self.dead = False
        self._lock = threading.Lock()
        self.path = os.path.join(str(folder), ASIDE_JOURNAL)
        self._f = open(_long_path(self.path), "ab")
        try:
            # A line cut short by a kill: the next one starts on its own.
            if self._f.tell():
                with open(_long_path(self.path), "rb") as f:
                    f.seek(-1, os.SEEK_END)
                    if f.read(1) != b"\n":
                        self._f.write(b"\n")
        except BaseException:
            self._f.close()
            raise

    def write(self, at, **fields) -> None:
        line = json.dumps({"at": at, **fields}, ensure_ascii=False)
        with self._lock:
            if self.dead:
                raise OSError("an earlier line of the journal could not be written")
            try:
                self._f.write(line.encode("utf-8", "surrogatepass") + b"\n")
                self._f.flush()
                os.fsync(self._f.fileno())
            except OSError:
                self.dead = True
                raise

    def close(self) -> None:
        with contextlib.suppress(OSError):
            self._f.close()


def _aside_journal_lines(folder) -> list:
    """The journal's lines as objects; one that cannot be read (cut short by a
    kill, damaged) is left out. Raises OSError."""
    return _aside_journal_read(os.path.join(str(folder), ASIDE_JOURNAL))[0]


def _aside_journal_read(path) -> tuple:
    """(the lines of the journal `path` that can be read, how many cannot).
    Raises OSError."""
    out, bad = [], 0
    with open(_long_path(path), "rb") as f:
        for raw in f:
            try:
                e = json.loads(raw.removeprefix(b"\xef\xbb\xbf").decode("utf-8", "surrogatepass"))
            except (ValueError, RecursionError):
                bad += bool(raw.strip())
                continue
            if isinstance(e, dict) and isinstance(e.get("at"), str):
                out.append(e)
            else:
                bad += 1
    return out, bad


def _aside_only(folder, holds) -> None:
    """Raises OSError when the journal that lies in `folder` already is one of
    the other kind, or does not say of which. The caller holds the lock."""
    if _path_state(_long_path(os.path.join(str(folder), ASIDE_JOURNAL))) == PATH_ABSENT:
        return
    lines = _aside_journal_lines(folder)
    kinds = {e.get("holds") for e in lines if e["at"] == "start"} or ({None} if lines else set())
    if kinds - {holds}:
        words = {ASIDE_ORIGINALS: "originals set aside", ASIDE_OLDER: "older JXLs to keep"}
        raise OSError(f"{folder} is a folder of " + " and ".join(sorted(
            words.get(k, "another kind") if isinstance(k, str) else "another kind"
            for k in kinds - {holds})) + ", and the two are never mixed")


def _aside_plain_rel(rel) -> bool:
    """Is it a plain path below a folder, as this code writes them?"""
    return (isinstance(rel, str) and bool(rel) and not os.path.isabs(rel)
            and not os.path.splitdrive(rel)[0] and rel == os.path.normpath(rel)
            and not rel.startswith("..") and ":" not in rel and min(rel) >= " ")


def _aside_ledger(folder) -> tuple:
    """What the journal of `folder` says: ({key: its lines that say the file of
    this path LEFT the library, in order}, the keys that it says did not come
    back). Key: normcase(path below the base). A help, never the truth: which
    file lies in the folder is asked of the folder (_aside_lying), and a "kept"
    of a later press takes no line back of a photo that went (B1 of the check
    of 3.0.0-dev3). Raises OSError."""
    left, out, erased = {}, {}, {}
    for e in _aside_journal_lines(folder):
        rel, at = e.get("source"), e["at"]
        if not _aside_plain_rel(rel):
            continue
        key = os.path.normcase(rel)
        if at in ("going", "done", "replaced"):
            left.setdefault(key, []).append(e)
            if at != "going" or key not in out:
                out[key] = at != "going"        # True: it did leave
        elif at == "deleting":              # written before the delete: gone, or it lies there
            erased[key] = out.pop(key, None)
        elif at == "delete_kept":
            if erased.get(key) is not None:
                out[key] = erased.pop(key)
        elif at in ("back", "deleted") or at == "kept" and out.get(key) is False:
            out.pop(key, None)
    return left, set(out)


# --- where an original lay that left ------------------------------------------------

# The folder where a program that starts the scripts keeps a copy of each
# journal, receipt-*.jsonl (jxl-photo's window, gui/paths.py): people delete the
# dated folder by hand, and its journal goes with it.
ASIDE_RECEIPTS_ENV = "JXLPHOTO_ASIDE_RECEIPTS"
_ASIDE_DATED = re.compile(r"\d{4}-\d\d-\d\d \d\d-\d\d")
# foto.tif and foto.tiff are one name for the JXL made from them.
_ASIDE_SAME_KIND = {".tiff": ".tif", ".jpeg": ".jpg", ".jpe": ".jpg", ".jfif": ".jpg"}


def _aside_kind_key(path) -> str:
    stem, end = os.path.splitext(os.path.normcase(str(path)))
    return stem + _ASIDE_SAME_KIND.get(end, end)


def _record_names_kind(ids, path) -> bool:
    """_record_names_path, whichever way the ending of `path` is written."""
    end = Path(path).suffix.lower()
    kind = _ASIDE_SAME_KIND.get(end, end)
    return any(_record_names_path(ids, Path(path).with_suffix(e))
               for e in (kind, *(k for k, v in _ASIDE_SAME_KIND.items() if v == kind)) if e)


def _aside_went(path) -> tuple:
    """({path below the base: {(size, date, the jxlphoto-srcsum of a JXL made
    from it, the sizes and dates of its JXLs that day)}}, why the journal `path` does not tell everything, or "", its last
    "start" line) of what left by its lines, set aside or deleted since, and was
    not put back. Raises OSError."""
    lines, bad = _aside_journal_read(path)
    went, sure = {}, set()
    for e in lines:
        rel, at = e.get("source"), e["at"]
        if at not in ("going", "done", "deleting", "deleted", "delete_kept", "back", "kept"):
            continue
        if not _aside_plain_rel(rel):
            bad += at not in ("back", "kept")
            continue
        key = os.path.normcase(rel)
        if at == "back" or at == "kept" and key not in sure and e.get("why") != "gone":
            went.pop(key, None)
            sure.discard(key)
        elif at != "kept":
            if at != "going":                   # "going" alone: stopped in that moment
                sure.add(key)
            was = went.setdefault(key, set())
            if e.get("size") is not None:       # ("done" and "deleted" hold only the name)
                try:
                    of = hashlib.sha256(bytes.fromhex(e["sha256"])).hexdigest()[:16]
                except (KeyError, TypeError, ValueError):
                    of = None
                outs = e.get("outputs")
                was.add((e.get("size"), e.get("mtime_ns"), of, frozenset(
                    (str(o.get("size")), str(o.get("mtime_ns")))
                    for o in (outs if isinstance(outs, list) else ()) if isinstance(o, dict))))
    starts = [e for e in lines if e["at"] == "start"]
    why = (f"{bad} line(s) of it cannot be read" if bad else
           "it has no first line" if not starts else
           "a later version of jxl-photo wrote it"
           if any(e.get("format") != ASIDE_FORMAT for e in starts) else "")
    return went, why, starts[-1] if starts else {}


def _aside_receipts() -> list:
    """[(what left, why it does not tell everything, its "start" line, path)] of
    the copies in ASIDE_RECEIPTS_ENV."""
    top, out = os.environ.get(ASIDE_RECEIPTS_ENV), []
    if not top:
        return out
    try:
        with os.scandir(_long_path(top)) as it:
            files = sorted(os.path.join(top, e.name) for e in it
                           if re.fullmatch(r"receipt-.*\.jsonl", e.name, re.I))
    except (FileNotFoundError, NotADirectoryError):
        return out
    except OSError as x:
        return [({}, str(x), {}, top)]
    for f in files:
        try:
            out.append((*_aside_went(f), f))
        except FileNotFoundError:
            continue
        except OSError as x:
            out.append(({}, str(x), {}, f))
    return out


def _aside_receipt_of(start, top, st) -> bool:
    """Is `top` (its os.stat, or None) the base of the journal with this "start"
    line? By the disk and the folder's number, or by its path there: the letter
    may be another one."""
    was = start.get("base")
    if not isinstance(was, str) or not was:
        return True                             # nobody knows whose it is
    if os.path.normcase(was).rstrip("\\/") == os.path.normcase(top).rstrip("\\/"):
        return True
    if st is None:
        return False
    vol, ident = start.get("volume"), start.get("base_id")
    if type(vol) is int and vol and st.st_dev and (vol ^ st.st_dev) & 0xFFFFFFFF:
        return False
    return type(ident) is int and ident != 0 and ident == st.st_ino or (
        os.path.normcase(os.path.splitdrive(was)[1].strip("\\/"))
        == os.path.normcase(os.path.splitdrive(top)[1].strip("\\/")))


def _aside_went_below(top, receipts) -> tuple:
    """({path below `top`: what left, as _aside_went}, [(path, why)] of what
    cannot be read) by the journals in `top`\\ASIDE_FOLDER and by the copies of those
    that are not there any more."""
    went, unread, there = {}, [], set()
    where = os.path.join(top, ASIDE_FOLDER)

    def add(more):
        for key, was in more.items():
            went.setdefault(key, set()).update(was)
    nameless = []
    try:
        with os.scandir(_long_path(where)) as it:
            names = [e.name for e in it if e.is_dir() or e.name.lower() == ASIDE_JOURNAL]
    except (FileNotFoundError, NotADirectoryError):
        names = []
    except OSError as x:
        names = []
        unread.append((where, str(x)))
    for name in names:
        folder = os.path.join(where, name) if name.lower() != ASIDE_JOURNAL else where
        journal = os.path.join(folder, ASIDE_JOURNAL)
        try:
            more, why, _start = _aside_went(journal)
        except (FileNotFoundError, NotADirectoryError):
            nameless.append((name, folder))
            continue
        except OSError as x:
            more, why = {}, str(x)
        add(more)
        there.add(name.lower())
        if why:
            unread.append((journal, why))
    told, st = set(), None
    if receipts:
        with contextlib.suppress(OSError):
            st = os.stat(_long_path(top))
    for more, why, start, path in receipts:
        name = start.get("folder")
        name = name.lower() if isinstance(name, str) else None
        if name in there or not _aside_receipt_of(start, top, st):
            continue
        told.add(name)
        add(more)
        if why:
            unread.append((path, why))
    for name, folder in nameless:
        # Without its journal a folder is somebody's own, or an empty one is like
        # one that was deleted; but one of our names that holds something was ours.
        if name.lower() in told or not _ASIDE_DATED.match(name):
            continue
        files, shut = _aside_lying(folder)
        if files or shut:
            unread.append((folder, f"it holds no {ASIDE_JOURNAL}"))
    return went, unread


def _aside_left(g, paths):
    """Which of these files stand where an original lay that was set aside, or
    deleted for good, and did not come back? The output of that name can be the
    only copy of it. Returns the question `ask(path, skip, says)`: "left", ""
    or "unread": nobody can say it, for a journal below that folder cannot be
    read ("could not read" is not "nothing left"); that is said in the log.
    Where the run would only skip (`skip`) it saves the reading of pictures: the
    very file that left (its size and date, moved back by hand), or an output
    whose record (`says`) names other bytes than those that left, so that it was
    made since, is "". An output that would be written over is always "left".

    The journals lie at the top of the volume, or of the user's folder, or of a
    `subst` letter or share the photos were reached by that day: every folder
    above a photo is asked, by the path as it is and as it really is. A library
    without such a folder costs one question a folder."""
    if not paths or "erase" in (_script_get(g, "_ASIDE") or {}):
        return lambda *_: ""            # planned from the journal itself, and proven anew
    of, lost = _aside_places(paths)

    def answer(path, skip, says):
        was, unread = of(path)
        if was is None:
            return "unread" if unread else ""
        if skip:
            if _aside_came_home(path, was):
                return ""
            made = {w[2] for w in was}
            if says.sums and made and None not in made and not made & set(says.sums):
                return ""
        return "left"
    for path, why in lost:
        g.logger.warning(f"Which originals were set aside cannot be told whole: {path} ({why}). "
                         f"So every file there that names no capture time is compared with what its "
                         f"JXL was made from, in every run: that takes time")
    return answer


def _aside_came_home(path, was) -> bool:
    """Has the file `path` the size and the date of one that left (`was`)?"""
    try:
        st = os.stat(_long_path(path))
    except OSError:
        return False
    return (st.st_size, st.st_mtime_ns) in {w[:2] for w in was}


def _aside_not_by_date(pairs) -> set:
    """For a look by names and dates alone: the sources of these (source, its
    JXL) that stand where an original left, are not that one, and have still the
    JXL of that day. Its date says nothing of them."""
    of, out = _aside_places([s for s, _j in pairs])[0], set()
    for source, jxl in pairs:
        was = of(source)[0]
        if was is None or _aside_came_home(source, was):
            continue
        with contextlib.suppress(OSError):
            st = os.stat(_long_path(jxl))
            if any((str(st.st_size), str(st.st_mtime_ns)) in w[3] for w in was):
                out.add(source)
    return out


def _aside_places(paths) -> tuple:
    """(a function of one of `paths`: (what left at its place, as _aside_went
    has it, or None; could something above it not be read), [(what could not be
    read, why)])."""
    folders, tops, left, lost, receipts = {}, {}, {}, {}, _aside_receipts()

    def real(folder):
        try:
            return os.path.realpath(folder)
        except (OSError, ValueError):
            return folder

    def ask(folder):
        """The folders `folder` is known by, and those tops above it that say something."""
        names, said = {os.path.normcase(p): p for p in (real(folder), folder)}, False
        for up in names.values():
            while True:
                key = os.path.normcase(up)
                if key not in tops:
                    went, unread = _aside_went_below(up, receipts)
                    tops[key] = bool(unread)
                    dirs = {}
                    for rel, was in went.items():
                        d, f = os.path.split(rel)
                        if d not in dirs:
                            at = os.path.join(up, d)
                            dirs[d] = {os.path.normcase(os.path.normpath(p)) for p in (at, real(at))}
                        for at in dirs[d]:
                            left.setdefault(_aside_kind_key(os.path.join(at, f)), set()).update(was)
                    for path, why in unread:
                        lost.setdefault(os.path.normcase(real(path)), (path, why))
                said = said or tops[key]
                if os.path.dirname(up) == up:
                    break
                up = os.path.dirname(up)
        return tuple(names), said
    plain = {str(p): _plain_path(p) for p in paths}
    for folder in {os.path.dirname(p) for p in plain.values() if p}:
        folders[folder] = ask(folder)

    def of(path):
        p = plain.get(str(path))
        if not p:
            return None, False
        names, unread = folders[os.path.dirname(p)]
        was = [left[k] for n in names
               if (k := _aside_kind_key(os.path.join(n, os.path.basename(p)))) in left]
        return (set().union(*was) if was else None), unread
    return of, list(lost.values())


# What lies in a dated folder and is no photo: ours, and Windows' own.
_ASIDE_NO_PHOTO = frozenset({"checksums.md5", "checksums.md5.lock", "thumbs.db", "desktop.ini",
                             ".ds_store"})
_ASIDE_HALF_LINES = re.compile(r"[0-9a-f]{32}_[^.]*\.tmp")     # checksums.md5, being written


def _aside_lying(folder) -> tuple:
    """(the path below `folder` of every file that lies in it, [(a folder that
    could not be looked into, the error)]). A link is named like a file and
    never entered."""
    files, shut, todo, root = [], [], [""], _long_path(folder)
    while todo:
        d = todo.pop()
        try:
            with os.scandir(os.path.join(root, d)) as it:
                entries = sorted(it, key=lambda e: e.name)
        except OSError as x:
            shut.append((d, x))
            continue
        for e in entries:
            rel = os.path.join(d, e.name)
            try:
                st = e.stat(follow_symlinks=False)
                inner = S_ISDIR(st.st_mode) and not getattr(st, "st_reparse_tag", 0) & 0x20000000
            except OSError:
                inner = False
            if inner:
                todo.append(rel)
            elif rel != ASIDE_JOURNAL and e.name.lower() not in _ASIDE_NO_PHOTO and (
                    not _ASIDE_HALF_LINES.fullmatch(e.name)):
                files.append(rel)
    return files, shut


@contextlib.contextmanager
def _aside_locked(top):
    """One run at a time renames in or out of a volume's ASIDE_FOLDER. Never
    waits: OSError when another one is at it."""
    lock = os.path.join(str(top), ASIDE_LOCK)
    fd = os.open(_long_path(lock), os.O_CREAT | os.O_RDWR | getattr(os, "O_BINARY", 0))
    try:
        if not _ledger_lock_taken(fd):
            raise OSError(f"another run is setting originals aside, putting them back or deleting "
                          f"them, in {top}")
        yield
    finally:
        os.close(fd)            # ends the lock
        if os.name == "nt":     # refused while another run has it open
            with contextlib.suppress(OSError):
                os.unlink(_long_path(lock))


def _aside_hold(path, delete=False):
    """_HeldFile of `path`, tried a few times: a virus scanner or Explorer has
    a file open for an instant."""
    for left in (2, 1, 0):
        try:
            return _HeldFile(_long_path(path), delete=delete)
        except OSError as e:
            if not left or getattr(e, "winerror", None) != 32:
                raise
            time.sleep(0.25)


def _aside_sha256(held):
    h = hashlib.sha256()
    f = held.held_reader()
    f.seek(0)
    for chunk in iter(lambda: f.read(1 << 20), b""):
        h.update(chunk)
    return h


def _aside_open_words(e, jxl=False):
    """_AsideStays of a file that could not be held."""
    code = getattr(e, "winerror", None)
    if code == 32:
        return _AsideStays("jxl_open_elsewhere" if jxl else "open_elsewhere")
    if isinstance(e, FileNotFoundError):
        return _AsideStays("jxl_changed" if jxl else "gone")
    if code == 5 and not jxl:
        return _AsideStays("rename_failed", f"Windows does not let it be taken away ({e})")
    return _AsideStays("cannot_tell" if jxl else "unreadable",
                       f"{ASIDE_WHY['cannot_tell' if jxl else 'unreadable']} ({e})")


# --- how a source leaves -------------------------------------------------------

def _let_source_go(g, source, finals) -> str:
    """The one place where a delete gate lets a proven source go. How was
    chosen once, at the start of the run (g._LET_GO): "delete" by a run that
    deletes, "aside" by --set-aside, "erase" by --set-aside-delete. Nothing
    chosen = nothing goes, loudly.
    Returns the word for the log; raises OSError when the source stays."""
    how = g._LET_GO.get("how")
    if how == "delete":
        Path(source).unlink()
        return "DELETED"
    if how == "aside":
        _run_with_ctrl_c_held(lambda: _aside_move(g, source, finals))
        return "SET ASIDE"
    if how == "erase":
        _run_with_ctrl_c_held(lambda: _aside_erase(g, source, finals))
        return "DELETED FOR GOOD"
    raise RuntimeError(f"nothing was chosen for the sources of this run: {source} stays")


def _aside_rename(held, rel, folder, journal, stat_, **line) -> None:
    """The step itself, for a file that is held and proven: its line in the
    journal, on the disk; the rename through the handle; the second line.
    Raises _AsideStays, or OSError of the journal."""
    place = os.path.join(folder, rel)
    if os.path.lexists(_long_path(place)):
        raise _AsideStays("place_taken")
    try:
        os.makedirs(_long_path(os.path.dirname(place)), exist_ok=True)
    except OSError as e:
        raise _AsideStays("rename_failed", f"its folder could not be made ({e})") from e
    journal.write("going", source=rel, size=stat_.st_size, mtime_ns=stat_.st_mtime_ns, **line)
    try:
        held.rename_to(place)
    except OSError as e:
        code = getattr(e, "winerror", None) or getattr(e, "errno", None)
        if code == 17 or getattr(e, "errno", None) == 18:
            raise _AsideStays("other_volume") from e
        if isinstance(e, FileExistsError):
            raise _AsideStays("place_taken") from e
        raise _AsideStays("rename_failed", f"{ASIDE_WHY['rename_failed']} ({e})") from e
    # It left, and its first line says where to: when this one cannot be
    # written the next start looks at the disk (and nothing else moves).
    with contextlib.suppress(OSError):
        journal.write("done", source=rel)


def _aside_move(g, source, finals) -> None:
    """Set one proven source aside."""
    def go(a, e, src, st, digest, jxls):
        _aside_rename(src, e["rel"], a["folder"], a["journal"], st, sha256=digest.hexdigest(),
                      full=str(source), kind=e["kind"], proof=e["proof"],
                      distance=e.get("distance"), outputs=jxls)
    _aside_step(g, source, finals, go)


def _aside_step(g, source, finals, go) -> None:
    """One proven source leaves, by `go(run, entry, held source, its stat, its
    SHA-256, its JXLs)`. The gate has just compared it with its JXLs; now the
    JXLs are held and must be byte for byte the ones the gate looked at, and
    the source is held, must be the photo of the list, and must hold the bytes
    that were proven (`bytes_proven`)."""
    a = g._ASIDE
    e = a["press"][_np_key(source)]
    held = []
    try:
        if a["journal"].dead:
            raise _AsideStays("stopped")
        if {os.path.normcase(str(f)) for f in finals} != set(e["sums"]):
            raise _AsideStays("not_proven", "not every page of it was proven")
        jxls = []
        for f in sorted(str(x) for x in finals):
            try:
                h = _aside_hold(f)
            except OSError as x:
                raise _aside_open_words(x, jxl=True) from x
            held.append(h)
            st = h.stat()
            digest = _aside_sha256(h).hexdigest()
            if digest != e["sums"][os.path.normcase(f)]:
                raise _AsideStays("jxl_changed", "its JXL changed while it was checked")
            jxls.append({"path": _aside_shown(f, a["base"]), "size": st.st_size,
                         "mtime_ns": st.st_mtime_ns, "sha256": digest})
        try:
            src = _aside_hold(source, delete=True)
        except OSError as x:
            raise _aside_open_words(x) from x
        held.append(src)
        st = src.stat()
        if (st.st_size, st.st_mtime_ns) != (e["size"], e["mtime_ns"]):
            raise _AsideStays("changed_since_look")
        if st.st_nlink > 1:
            raise _AsideStays("second_name")
        digest = _aside_sha256(src)
        if not a["bytes_proven"](e, digest):
            raise _AsideStays("changed_since_look",
                              "it does not hold the bytes its JXL was made from")
        go(a, e, src, st, digest, jxls)
        a["away"][_np_key(source)] = st.st_size
    except _AsideStays as x:
        a["stay"][_np_key(source)] = (x.why, x.words)
        raise
    except OSError as x:
        a["stay"][_np_key(source)] = (
            ("stopped", f"the journal could not be written ({x})") if a["journal"].dead
            else ("cannot_tell", f"it or its JXL could not be read to the end ({x})"))
        raise
    finally:
        for h in held:
            h.close()


def _aside_shown(path, base) -> str:
    """A path as the journal keeps it: below the base, so that another drive
    letter does no harm; whole when it lies elsewhere."""
    plain = _plain_path(path) or str(path)
    return os.path.relpath(plain, base) if _under(plain, base) else plain


# --- look and press ------------------------------------------------------------

def _aside_refused_whole(g, args, why, words, photos=()) -> None:
    """A folder that is refused as a whole: the look names every photo of it
    all the same. A press moves nothing (the caller exits 2)."""
    if "erase" in g._ASIDE:             # said by --set-aside-delete itself
        g._ASIDE["erase"]["refused"] = why, words
        return
    if g._ASIDE.get("look"):
        _aside_write_list(g._ASIDE["look"], [{
            "script": Path(g.__file__).name, "args": g._ASIDE["argv"], "input": str(args.input),
            "folder": "", "refused": {"why": why, "words": words},
            "passed_over": g._ASIDE.get("passed_over", 0),
            "photos": [{"source": str(s), "size": 0, "mtime_ns": 0, "kind": "", "why": why,
                        "words": ASIDE_WHY.get(why, words), "outputs": [str(o)]}
                       for s, o in photos]}])
    g.logger.error(f"Setting originals aside is refused for {args.input}: {words}. Nothing was "
                   f"moved.")


def _aside_duplicates(g, args, pairs) -> None:
    """_abort_on_duplicate_outputs of a look or a press: the look's answer
    names the photos before the run ends (exit 2). A photo that lies in the
    folder already (named by hand) is refused as that, not as a pair. Photos
    to be deleted for good are planned from the journal, not by name: each one
    has to be what its own JXL was made from."""
    if "erase" in g._ASIDE:
        return
    if g._ASIDE and _lands_in_aside(pairs):
        _aside_refused_whole(g, args, "in_aside_folder", ASIDE_WHY["in_aside_folder"], pairs)
        sys.exit(2)
    try:
        g._abort_on_duplicate_outputs(pairs)
    except SystemExit:
        if g._ASIDE:
            _aside_refused_whole(g, args, "two_for_one", ASIDE_WHY["two_for_one"], pairs)
        raise


def _aside_new_folder(args) -> str:
    top = args.input if Path(args.input).is_dir() else Path(args.input).parent
    base = _aside_base(_plain_path(top) or str(top))
    return os.path.join(base, ASIDE_FOLDER, datetime.now().strftime("%Y-%m-%d %H-%M"))


def _aside_finish(g, args, entries, prove) -> int:
    """The end of a look or a press, once the script has judged each source:
    `entries` = [{"source", "kind", "outputs", "why", "words", "distance",
    "proof"}], one for EVERY source found (a press: for those of its list).
    `prove(entries)` runs the script's own delete gate over some of them; the
    ones it lets go leave through _let_source_go. Returns the exit code."""
    if "erase" in g._ASIDE:
        return _aside_erase_judged(g, args, entries, prove)
    folder = g._ASIDE.get("folder") or _aside_new_folder(args)
    problem = _aside_place_problem(folder, args)
    if problem:
        _aside_refused_whole(g, args, *problem, photos=[
            (e["source"], (e["outputs"] or [""])[0]) for e in entries])
        return 2
    cloud, devs = {}, {}
    for e in entries:
        why, e["rel"] = _aside_outer_why(e["source"], folder, cloud, devs)
        if why:
            e["why"], e["words"] = why, ""
    return (_aside_look if g._ASIDE.get("look") else _aside_press)(g, args, entries, folder, prove)


def _aside_stat(path):
    st = os.stat(_long_path(path))
    return {"path": str(path), "size": st.st_size, "mtime_ns": st.st_mtime_ns}


def _aside_look(g, args, entries, folder, _prove) -> int:
    photos = []
    for e in entries:
        p = {"source": str(e["source"]), "size": 0, "mtime_ns": 0, "kind": e["kind"],
             "why": e["why"], "words": e.get("words") or ASIDE_WHY.get(e["why"], ""),
             "distance": e.get("distance"), "proof": e.get("proof", ""), "outputs": []}
        try:
            st = _aside_stat(e["source"])
            p["size"], p["mtime_ns"] = st["size"], st["mtime_ns"]
        except OSError:
            p["why"], p["words"] = "gone", ASIDE_WHY["gone"]
        for o in e["outputs"]:
            try:
                p["outputs"].append(_aside_stat(o))
            except OSError:
                p["outputs"].append({"path": str(o), "size": 0, "mtime_ns": 0})
                p["why"] = p["why"] or "not_converted"
                p["words"] = p["words"] or ASIDE_WHY["not_converted"]
        photos.append(p)
    _aside_write_list(g._ASIDE["look"], [{
        "script": Path(g.__file__).name, "args": g._ASIDE["argv"], "input": str(args.input),
        "folder": folder, "refused": None, "passed_over": g._ASIDE.get("passed_over", 0),
        "photos": photos}])
    may = [p for p in photos if not p["why"]]
    g.logger.info(f"May be set aside: {len(may)} of {len(photos)} original(s), "
                  f"{_fmt_size(sum(p['size'] for p in may))}. Each one is checked against its JXL "
                  f"before it leaves; nothing was moved.")
    stay = collections.Counter(p["why"] for p in photos if p["why"])
    for why, n in stay.most_common():
        g.logger.info(f"  {n} stay(s): {ASIDE_WHY.get(why, why)}")
    return 0


def _aside_make_folder(folder, base) -> None:
    """Make the folder and look where it really is: its parent may be a
    junction somebody made to another disk or into a cloud folder. OSError."""
    os.makedirs(_long_path(folder), exist_ok=True)
    if os.stat(_long_path(folder)).st_dev != os.stat(base).st_dev:
        raise OSError(f"{folder} leads to another volume")
    if _in_cloud(folder):
        raise OSError(f"{folder} leads into a cloud folder")


def _aside_press(g, args, entries, folder, prove) -> int:
    a = g._ASIDE
    top, base = os.path.dirname(folder), os.path.dirname(os.path.dirname(folder))
    try:
        _aside_make_folder(folder, base)
        with _aside_locked(top):
            _aside_only(folder, ASIDE_ORIGINALS)
            journal = _AsideJournal(folder)
            try:
                st = os.stat(base)
                journal.write("start", format=ASIDE_FORMAT, holds=ASIDE_ORIGINALS,
                              version=TOOLKIT_VERSION,
                              script=Path(g.__file__).name, base=base, volume=st.st_dev,
                              folder=os.path.basename(folder),
                              base_id=st.st_ino, input=str(args.input), listed=len(a["listed"]),
                              when=datetime.now().isoformat(timespec="seconds"))
                a.update(folder=folder, base=base, journal=journal, press={}, stay={}, away={})
                return _aside_press_locked(g, args, entries, prove)
            finally:
                journal.close()
    except OSError as e:
        away = len(a.get("away") or ())
        g.logger.error(f"Setting originals aside could not start or go on: {e}. "
                       + (f"{away} original(s) had left and are in {folder}, everything else is "
                          f"where it was." if away else "Nothing was moved."))
        return 2


def _aside_press_locked(g, args, entries, prove) -> int:
    a, journal = g._ASIDE, g._ASIDE["journal"]
    found = {_np_key(e["source"]): e for e in entries}
    total, answered, kept, already, go = len(a["listed"]), 0, 0, 0, []

    def answer(key, name, why="", words=""):
        nonlocal answered, kept, already
        answered += 1
        if not why:
            g.logger.info(f"[{answered}/{total}] SET ASIDE | {name}")
            return
        words = words or ASIDE_WHY.get(why, why)
        # A photo an earlier press of this list took out: never written, nor
        # counted, as one that stayed.
        there = why == "in_aside_folder"
        already += there
        kept += not there
        g.logger.warning(f"[{answered}/{total}] {'ALREADY THERE' if there else 'STAYS'} ({words}) "
                         f"| {name}")
        if not journal.dead:
            e = found.get(key) or {}
            journal.write("already" if there else "kept",
                          source=e.get("rel") or _aside_shown(name, a["base"]), why=why,
                          words=words)

    for key, want in a["listed"].items():
        e, name = found.get(key), want["source"]
        state = _path_state(name)
        if want["why"]:
            answer(key, name, "not_offered")
        elif state == PATH_ABSENT:
            there = os.path.join(a["folder"], _aside_shown(name, a["base"]))
            answer(key, name, "in_aside_folder" if _path_state(_long_path(there)) == PATH_PRESENT
                   else "gone")
        elif e is None:
            answer(key, name, "not_in_plan")
        elif e["why"]:
            answer(key, name, e["why"], e.get("words"))
        else:
            try:
                now = _aside_stat(name)
                jxls = [_aside_stat(o) for o in e["outputs"]]
            except OSError:
                answer(key, name, "jxl_changed")
                continue
            if (now["size"], now["mtime_ns"]) != (want["size"], want["mtime_ns"]):
                answer(key, name, "changed_since_look")
            elif (sorted((os.path.normcase(o["path"]), o["size"], o["mtime_ns"]) for o in jxls)
                  != sorted((os.path.normcase(o["path"]), o["size"], o["mtime_ns"])
                            for o in want["outputs"])):
                answer(key, name, "jxl_changed")
            else:
                e.update(size=want["size"], mtime_ns=want["mtime_ns"])
                go.append((key, e))
    _aside_prove_and_go(g, args, go, answer, prove, "aside")
    size = sum(a["away"].values())
    if not journal.dead:
        journal.write("end", away=len(a["away"]), kept=kept, already=already,
                      stopped=bool(g._interrupted()), size=size)
    g.logger.info(f"Set aside: {len(a['away'])} original(s), {_fmt_size(size)}, in {a['folder']} | "
                  f"{kept} stayed"
                  + (f" | {already} were in that folder already" if already else "")
                  + ". The space is free only when that folder is deleted.")
    if journal.dead:
        g.logger.error("The journal could not be written any more: no photo moves without its "
                       "line, so the run stopped there.")
        return 2
    return 1 if kept else 0


def _aside_prove_and_go(g, args, go, answer, prove, how) -> None:
    """Prove the photos `go` = [(key, entry)] and let each proven one leave by
    `how` (_let_source_go). `answer(key, name, why, words)` gets one answer
    for each. Few at a time: what has been proven leaves at once, so a stop
    loses little work and no proof grows old."""
    a, journal = g._ASIDE, g._ASIDE["journal"]
    step = max(1, int(a.get("workers") or args.workers)) * 2
    before = g._LET_GO.get("how")
    g._LET_GO["how"] = how
    try:
        for i in range(0, len(go), step):
            part = []
            for key, e in go[i:i + step]:
                if g._interrupted() or journal.dead:
                    answer(key, str(e["source"]), "stopped")
                    continue
                try:
                    # Open elsewhere is said as such, before the checks fail
                    # on it with other words.
                    _aside_hold(e["source"], delete=True).close()
                    e["sums"] = {}
                    for o in e["outputs"]:
                        try:
                            h = _aside_hold(o)
                        except OSError as x:
                            raise _aside_open_words(x, jxl=True) from x
                        with h:
                            e["sums"][os.path.normcase(str(o))] = _aside_sha256(h).hexdigest()
                except _AsideStays as x:
                    answer(key, str(e["source"]), x.why, x.words)
                    continue
                except OSError as x:
                    x = _aside_open_words(x)
                    answer(key, str(e["source"]), x.why, x.words)
                    continue
                a["press"][key] = e
                part.append((key, e))
            if part:
                prove([e for _k, e in part])
            for key, e in part:
                if key in a["away"]:
                    answer(key, str(e["source"]))
                    continue
                why, words = a["stay"].get(key) or ("not_proven", "")
                if g._interrupted() and key not in a["stay"]:
                    why, words = "stopped", ""
                answer(key, str(e["source"]), why, words)
    finally:
        g._LET_GO["how"] = before


# What a delete gate advises: an option, a setting, or to run or make something
# again. Right in a run that deletes, wrong here (a press has no such options).
_ASIDE_ADVICE = re.compile(r"(?:^|\W)--[a-z]|\b[A-Z]{2,}(?:_[A-Z0-9]+)+\b"
                           r"|(?i:\b(?:re-?run|run (?:it |this )?again|re-?encode|convert it|move it)\b)")


def _aside_finding(reason) -> str:
    """What a delete gate found, without what it advises; "" when nothing else
    is in its words."""
    text = " ".join(str(reason or "").split())
    text = re.sub(r"\s*\([^()]*\)", lambda m: "" if _ASIDE_ADVICE.search(m[0]) else m[0], text)
    parts, out = re.split(r"( \| | — | -- |; |\. )", text), ""
    for i in range(0, len(parts), 2):
        if _ASIDE_ADVICE.search(parts[i]):
            break
        out += (parts[i - 1] if i else "") + parts[i]
    return out.strip()


def _aside_differs(g, jxls, finding) -> tuple:
    """(why, words) for a photo whose JXLs' data was not found equal to its own
    (`finding`), one of the JXLs being another file than on the day it was set
    aside. It does not say what somebody did to the JXL, nor whether that is
    harmless: a star, a lost capture date and a file that could not be read
    all end here, and the finding is named. Only a picture that its integrity
    record does not vouch for has a word of its own."""
    marks = g._read_source_markers_batch(list(jxls))
    for j in jxls:
        other = _codesum_refusal(g, Path(j), _codesum_tokens_of(marks.get(str(j))))
        if other:
            return "jxl_damaged", f"its JXL was damaged or its picture was changed: {other}"
    return "data_differs", f"{ASIDE_WHY['data_differs']} ({finding})"


def _aside_note_stay(g, source, reason, cls=None) -> None:
    """The delete gate's own words for a photo it kept, from its KEEP."""
    a = _script_get(g, "_ASIDE")
    if a and "stay" in a and "erase" in a and cls in (NP_METADATA, NP_UNEXPECTED) and not (
            _interrupted(g) or "could not run" in str(reason)):
        # Its data was equal on the day it was set aside. Another JXL since:
        # somebody rated it, or worse.
        key = _np_key(source)
        was = a["erase"]["photos"][key]["jxls"]
        if any(was.get(f, {}).get("sha256") != d for f, d in a["press"][key]["sums"].items()):
            a["stay"].setdefault(key, _aside_differs(g, list(a["press"][key]["sums"]),
                                                     _aside_finding(reason)))
    if a and "stay" in a:
        a["stay"].setdefault(_np_key(source), ("stopped", "") if _interrupted(g) else (
            "left_out" if cls in (NP_PICTURE, NP_METADATA) else "not_proven",
            _aside_finding(reason)))


# --- an old JXL that makes room for a new one (the transcoder's --new-export) -------

class _AsideForRun:
    """The folder of a converting run for the older JXLs that made room, opened
    at its first need and held (the volume's lock) until close(): the journal
    of what it took out. Its own, never a press's: those originals can be
    deleted, these JXLs cannot."""

    def __init__(self, g, near):
        base = _aside_base(_plain_path(near) or str(near))
        self.g, self.base = g, base
        name = datetime.now().strftime("%Y-%m-%d %H-%M") + ASIDE_OLDER_NAME
        # A folder of its own: an export can be made twice within a minute.
        self.folder = next(f for n in range(1, 1000) for f in [os.path.join(
            base, ASIDE_FOLDER, name + (f" ({n})" if n > 1 else ""))]
            if not os.path.lexists(_long_path(f)))
        self.journal = self._lock = None
        self.asked = ({}, {})           # _aside_outer_why's answers for this volume

    def open(self) -> None:
        """Raises OSError: then nothing is taken out."""
        if self.journal is not None:
            return
        _aside_make_folder(self.folder, self.base)
        lock = _aside_locked(os.path.dirname(self.folder))
        lock.__enter__()
        journal = None
        try:
            _aside_only(self.folder, ASIDE_OLDER)
            journal = _AsideJournal(self.folder)
            st = os.stat(self.base)
            journal.write("start", format=ASIDE_FORMAT, holds=ASIDE_OLDER,
                          version=TOOLKIT_VERSION,
                          script=Path(self.g.__file__).name, base=self.base, volume=st.st_dev,
                          base_id=st.st_ino, when=datetime.now().isoformat(timespec="seconds"))
        except BaseException:
            if journal is not None:
                journal.close()
            lock.__exit__(None, None, None)
            raise
        self._lock, self.journal = lock, journal

    def close(self) -> None:
        if self.journal is not None:
            self.journal.close()
            self._lock.__exit__(None, None, None)
            self.journal = self._lock = None


def _aside_waiting(base) -> tuple:
    """({normcase(path below base): (folder, path)} of the JXLs that made room
    for a new one which never came (the run was stopped between the two
    steps), [the folders that could not be asked]). By what lies there, not by
    what the journal still says of it."""
    out, shut, top = {}, [], os.path.join(base, ASIDE_FOLDER)
    try:
        with os.scandir(_long_path(top)) as it:
            folders = sorted(os.path.join(top, e.name) for e in it if e.is_dir())
    except FileNotFoundError:
        return out, shut
    except OSError:
        return out, [top]
    for folder in folders:
        try:
            lines = _aside_journal_lines(folder)
        except FileNotFoundError:
            continue                    # somebody's own, or nothing moved yet
        except OSError:
            shut.append(folder)
            continue
        if lines and all(e.get("holds") == ASIDE_ORIGINALS for e in lines if e["at"] == "start") \
                and any(e["at"] == "start" for e in lines):
            continue
        done = {os.path.normcase(e["source"]) for e in lines
                if e["at"] == "replaced" and isinstance(e.get("source"), str)}
        files, closed = _aside_lying(folder)
        shut += [os.path.join(folder, d) for d, _x in closed]
        out.update({os.path.normcase(f): (folder, f) for f in files
                    if f.lower().endswith(".jxl") and os.path.normcase(f) not in done})
    return out, shut


# --- the commands without a conversion's command line -----------------------------

def _aside_main(g, main, command) -> int:
    """--set-aside LIST, --set-aside-back FOLDER and --set-aside-delete FOLDER
    (_aside_delete: "deleted" for "went"). Returns the exit code:
    0 every photo went (or came back), 1 some stayed, 2 refused or stopped by
    an error, 130 stopped with Ctrl+C."""
    word, value, rest = command
    if word == "set-aside-delete":
        return _aside_delete(g, main, value, rest)
    if rest:
        print(f"ERROR: nothing else may stand beside --{word}: {rest[0]}", file=sys.stderr)
        return 2
    if not value:
        print(f"ERROR: --{word} needs a path", file=sys.stderr)
        return 2
    g._ASIDE.clear()
    if word == "set-aside-back":
        g.setup_logger()
        try:
            return _aside_back(g, value)
        except OSError as e:
            g.logger.error(f"Putting back could not start or go on: {e}. What has not come back "
                           f"still lies in {value}")
            return 2
    try:
        runs = _aside_read_list(value)
        other = sorted({r["script"] for r in runs} - {Path(g.__file__).name})
        if other:
            raise ValueError(f"it is for {', '.join(other)}")
    except (OSError, ValueError) as e:
        print(f"ERROR: the list cannot be used: {value}: {e}. Nothing was moved.",
              file=sys.stderr)
        return 2
    argv, code = sys.argv, 0
    try:
        for r in runs:
            listed = {}
            for p in r["photos"]:
                listed.setdefault(_np_key(p["source"]), p)
            g._ASIDE.clear()
            g._ASIDE.update(armed=True, listed=listed, folder=r["folder"].rstrip("\\/"))
            sys.argv = [argv[0], *r["args"]]
            try:
                main()
                one = 0
            except SystemExit as e:
                one = e.code if isinstance(e.code, int) else (0 if e.code is None else 2)
            code = max(code, one)
            if one == 130 or g._interrupted():
                return 130
    finally:
        sys.argv = argv
        g._ASIDE.clear()
    return code


def _aside_back(g, folder) -> int:
    """Rename every photo that lies in `folder` back to where it was, never
    over a file. The folder is asked what is in it, the journal only where each
    one lay: a file no line speaks of stays and is NAMED, whatever the journal
    is (pressed twice, cut, foreign, a later version's, gone). "0 stayed" is
    said of a folder that holds none. 0: all came back; 1: some stayed, came
    back changed or are nowhere, each one named; 2: refused; 130: Ctrl+C."""
    given, folder = folder, _plain_path(folder)
    if folder is None or not os.path.isdir(_long_path(folder)):
        g.logger.error(f"No such folder, or not a plain path: {given}. Nothing was moved.")
        return 2
    top, base = os.path.dirname(folder), os.path.dirname(os.path.dirname(folder))
    journal_is = _path_state(_long_path(os.path.join(folder, ASIDE_JOURNAL)))
    if journal_is == PATH_ABSENT and os.path.basename(top).lower() != ASIDE_FOLDER:
        g.logger.error(f"This is no folder of photos set aside, it holds no {ASIDE_JOURNAL}: "
                       f"{folder}. Nothing was moved." + (
                           " Name one of the dated folders in it."
                           if os.path.basename(folder).lower() == ASIDE_FOLDER else ""))
        return 2
    lines = [] if journal_is == PATH_ABSENT else _aside_journal_lines(folder)
    code, why, was = _aside_not_from_here(lines, base, top)
    if why:
        why = why if journal_is != PATH_ABSENT else f"it holds no {ASIDE_JOURNAL}"
        files, shut = _aside_lying(folder)
        for f in files:
            g.logger.warning(f"STAYS IN THE FOLDER (nothing says safely where it was) | "
                             f"{os.path.join(folder, f)}")
        _aside_say_shut(g, folder, shut)
        g.logger.error(f"Nothing here can be put back by itself: {why}. Nothing was moved."
                       + (f" The path of each file below this folder is the one it had below "
                          f"{was or 'the folder this one was made in'}: they can be moved back "
                          f"by hand." if files else ""))
        g.logger.info(f"Put back: 0 file(s) | {_aside_stayed(files, shut)} in {folder}")
        return code if code == 2 or files or shut else 0
    back = changed = gone = 0
    named = set()
    with g._ctrl_c_finishes_the_run(), _aside_locked(top):
        left, out = _aside_ledger(folder)
        files, _shut = _aside_lying(folder)
        # Photos come back also when their journal can't be written: a later
        # way back asks the folder again.
        try:
            journal = _AsideJournal(folder)
        except OSError as x:
            journal = None
            g.logger.warning(f"The journal cannot be written ({x}): the files come back all the "
                             f"same, it only does not say so")
        try:
            for f in files:
                says = left.get(os.path.normcase(f))
                new = False
                if g._interrupted():
                    why = "the run was stopped before it"
                elif not says:
                    why = "no line of the journal says where it was"
                else:
                    why, new = _run_with_ctrl_c_held(
                        lambda f=f, says=says: _aside_one_back(g, folder, base, f, says, journal))
                if why is None:
                    back += 1
                    changed += new
                    g.logger.info(f"BACK | {os.path.join(base, f)}")
                    if new:
                        g.logger.warning(f"CHANGED while it lay in the folder: it is not, byte for "
                                         f"byte, the file that was set aside | "
                                         f"{os.path.join(base, f)}")
                else:
                    named.add(f)
                    g.logger.warning(f"STAYS IN THE FOLDER ({why}) | {os.path.join(folder, f)}")
            there = {os.path.normcase(f) for f in files}
            gone = _aside_nowhere(g, folder, base, {k: left[k][-1]["source"] for k in out}, there)
            untold = _aside_erased(folder, base, there, _shut)[1]
            _aside_say_untold(g, base, untold)
            # The last word is the folder's: what still lies in it now.
            files_now, shut = _aside_lying(folder)
            for f in files_now:
                if f not in named:
                    g.logger.warning(f"STAYS IN THE FOLDER (it came in meanwhile) | "
                                     f"{os.path.join(folder, f)}")
            _aside_say_shut(g, folder, shut)
            if journal is not None:
                with contextlib.suppress(OSError):
                    journal.write("back_end", back=back, stayed=len(files_now), gone=gone,
                                  untold=len(untold))
        finally:
            if journal is not None:
                journal.close()
        _aside_empty_folders(folder, [*files, *(left[k][-1]["source"] for k in left)])
    g.logger.info(f"Put back: {back} file(s) | {_aside_stayed(files_now, shut)} in {folder}"
                  + (f" | {gone} not found" if gone else "")
                  + (f" | {len(untold)} could not be told" if untold else "")
                  + (f" | {changed} came back changed" if changed else ""))
    if g._interrupted():
        return 130
    return 1 if files_now or shut or gone or untold or changed else 0


def _aside_not_from_here(lines, base, top) -> tuple:
    """(exit code, why, the base its journal names) when nothing in a dated
    folder may be put back below `base`; (0, "", base) else."""
    start = next((e for e in reversed(lines) if e["at"] == "start"), None)
    if start is None or not isinstance(start.get("base"), str) or not start["base"]:
        return 1, "its journal has no first line that says where it was made", ""
    vol, ident, was = start.get("volume"), start.get("base_id"), start["base"]
    st = os.stat(base)
    here = os.path.splitdrive(base)[1].strip("\\/")
    # Another drive letter or a share is the same folder; a copy on another
    # disk, or the folder moved elsewhere, is not: its photos would come back
    # into a tree that was never theirs.
    if type(vol) is int and vol and st.st_dev and (vol ^ st.st_dev) & 0xFFFFFFFF:
        return 2, f"it was made on another disk ({was})", was
    if not (type(ident) is int and ident and ident == st.st_ino) and os.path.normcase(
            os.path.splitdrive(was)[1].strip("\\/")) != os.path.normcase(here):
        return 2, f"it was moved from {os.path.join(was, ASIDE_FOLDER)}", was
    if os.path.basename(top).lower() != ASIDE_FOLDER:
        return 2, f"it is not in a folder named '{ASIDE_FOLDER}'", was
    return 0, "", was


def _aside_stayed(files, shut) -> str:
    """"0 stayed" is a promise: never where something could not be looked into."""
    return f"{len(files)} {'and what could not be looked into ' if shut else ''}stayed"


def _aside_say_shut(g, folder, shut) -> None:
    for d, x in shut:
        g.logger.warning(f"STAYS IN THE FOLDER, whatever lies in there (it cannot be looked into: "
                         f"{x}) | {os.path.join(folder, d)}")


def _aside_other_folders(folder) -> list:
    """The other dated folders beside `folder`; [] when they cannot be listed."""
    top = os.path.dirname(folder)
    try:
        with os.scandir(_long_path(top)) as it:
            return [os.path.join(top, e.name) for e in it if e.is_dir()
                    and os.path.normcase(e.name) != os.path.normcase(os.path.basename(folder))]
    except OSError:
        return []


def _aside_erased(folder, base, there, shut) -> tuple:
    """({key: path} of the photos of `folder` that were deleted for good, the
    same of those that nobody can tell). Deleted is what has its "deleted"
    line. A "deleting" without one: the run was stopped right before the delete
    or right after it, so the disk is asked. The photo itself, by size and
    SHA-256, in the folder (`there`: keys), at its old place (somebody took it
    home by hand) or in another dated folder: it is there. Found nowhere, it
    may have been deleted by us or moved by a person. One whose folder could
    not be looked into (`shut`, of _aside_lying) is in neither."""
    closed = _aside_closed(shut)
    last, gone, untold, others = {}, {}, {}, None
    for x in _aside_journal_lines(folder):
        if x["at"] in ("going", "back", "deleting", "deleted", "delete_kept") and (
                _aside_plain_rel(x.get("source"))):
            last[os.path.normcase(x["source"])] = x
    for key, x in last.items():
        if key in there or x["at"] not in ("deleting", "deleted"):
            continue
        if x["at"] == "deleted":
            gone[key] = x["source"]
            continue
        if key.startswith(closed):
            continue
        if others is None:
            others = _aside_other_folders(folder)
        if not any(_aside_is_it(os.path.join(d, x["source"]), x) for d in (base, *others)):
            untold[key] = x["source"]
    return gone, untold


def _aside_closed(shut) -> tuple:
    """What the key of a photo in a folder that could not be looked into begins with."""
    return tuple(os.path.normcase(os.path.join(d, "")) for d, _x in shut)


def _aside_is_it(path, line) -> bool:
    """Is the file at `path` the photo of this journal line, byte for byte? One
    that cannot be read is not found."""
    try:
        if os.stat(_long_path(path)).st_size != line.get("size"):
            return False
        with _aside_hold(path) as held:
            return _aside_sha256(held).hexdigest() == line.get("sha256")
    except OSError:
        return False


def _aside_say_untold(g, base, untold) -> None:
    for rel in sorted(untold.values()):
        g.logger.warning(f"COULD NOT BE TOLD: a run that was deleting it for good was stopped in "
                         f"that moment, and it was not found under its name, whole and readable, in "
                         f"the folder, at its old place or in another dated folder | "
                         f"{os.path.join(base, rel)}")


def _aside_nowhere(g, folder, base, out, there) -> int:
    """Name what the journal says left and is neither in the folder (`there`)
    nor at its old place; how many. One that never came in, because the run was
    stopped right before its rename, lies in a later dated folder: said, not
    counted."""
    gone, others = 0, None
    for key, rel in sorted(out.items()):
        if key in there or _path_state(_long_path(os.path.join(base, rel))) == PATH_PRESENT:
            continue
        if others is None:
            others = _aside_other_folders(folder)
        other = next((p for o in others for p in [os.path.join(o, rel)]
                      if os.path.lexists(_long_path(p))), None)
        if other:
            g.logger.info(f"NOT IN THIS FOLDER, it lies in another one | {other}")
        else:
            gone += 1
            g.logger.warning(f"NOT FOUND, neither in the folder nor at its old place (moved or "
                             f"deleted by hand?) | {os.path.join(base, rel)}")
    return gone


def _aside_one_back(g, folder, base, rel, says, journal) -> tuple:
    """(None when the file at `rel` in the folder came back, else the words of
    why it stays; whether it is another one than its lines `says` name)."""
    place, home = os.path.join(folder, rel), os.path.join(base, rel)
    there = _path_state(_long_path(home))
    if there == PATH_PRESENT:
        return "a file lies at its old place already", False
    if there == PATH_UNREADABLE:
        return "its old place cannot be looked at", False
    try:
        held = _aside_hold(place, delete=True)
    except OSError as x:
        return str(_aside_open_words(x)), False
    with held:
        try:
            says, jxl = _aside_lines_of_this(held, says), any(e.get("kind") == "jxl" for e in says)
        except OSError as x:
            return f"it cannot be read to the end ({x})", False
        try:
            os.makedirs(_long_path(os.path.dirname(home)), exist_ok=True)
        except OSError as x:
            return f"its old folder cannot be made ({x})", False
        undo = None
        if jxl:
            # Before the file: it never stands under another JXL's checksum.
            lines = next((e["lines"] for e in reversed(says) if isinstance(e.get("lines"), list)),
                         None if says else [])
            why, undo = _aside_lines_home(g, place, home, lines)
            if why:
                return why, False
        try:
            held.rename_to(home)
        except OSError as x:
            if undo:
                undo()
            return ("a file lies at its old place already" if isinstance(x, FileExistsError)
                    else f"{ASIDE_WHY['rename_failed']} ({x})"), False
    if jxl:
        _aside_lines_leave(g, place)
    if journal is not None:
        with contextlib.suppress(OSError):          # the folder has the word, not the journal
            journal.write("back", source=rel)
    return None, not says


def _aside_lines_of_this(held, says) -> list:
    """Those of the journal's lines `says` that speak of the very file `held`;
    [] = it was changed, or another file took its name. An original with the
    size and date of its line is not read again (a way back is a rename, also
    of a whole library); a JXL always is, its checksum line goes with it. A
    line without a word on the content (the first one is lost) agrees."""
    st = held.stat()
    if not any(e.get("kind") == "jxl" for e in says):
        same = [e for e in says if (e.get("size"), e.get("mtime_ns")) == (
            st.st_size, st.st_mtime_ns)]
        if same:
            return same
    known = [e for e in says if isinstance(e.get("sha256"), str)]
    if not known:
        return says
    digest = _aside_sha256(held).hexdigest()
    return [e for e in known if e["sha256"] == digest]


def _aside_transcoder(g):
    """The transcoder's module (its code for checksums.md5), whichever script
    was asked to put back."""
    if "_edit_checksum_lines" in g._g:
        return g
    import importlib
    sys.path.insert(0, str(Path(g.__file__).resolve().parent))
    try:
        return importlib.import_module("jxl_jpeg_transcoder")
    finally:
        sys.path.pop(0)


def _aside_lines_home(g, place, home, lines) -> tuple:
    """Make checksums.md5 beside `home` say `lines` of that name and nothing
    else, before the old JXL at `place` goes back there (None: the lines that
    lie beside it). (why it may not go, how to undo it): it may not under a
    line of ANOTHER JXL that can't be taken out; without any line it may (then
    its JPEG is its proof)."""
    home, there = Path(home), None
    try:
        tra = _aside_transcoder(g)
        there = tra._checksum_lines_of(home)
        if lines is None:
            lines = tra._checksum_lines_of(Path(place))
        lines = [x for x in lines if isinstance(x, str)]
        if there == lines:
            return None, None
        tra._edit_checksum_lines(home, add=lines, drop=bool(there))
    except Exception as x:
        if there is None or there:
            return f"checksums.md5 at its old place cannot be changed now ({x})", None
        g.logger.warning(f"  the checksum line of {home.name} stayed behind ({x})")
        return None, None

    def undo():
        with contextlib.suppress(Exception):
            tra._edit_checksum_lines(home, add=there, drop=True)
    return None, undo


def _aside_lines_leave(g, place) -> None:
    """The JXL has gone back: its lines in the folder go too, when they can."""
    with contextlib.suppress(Exception):
        tra = _aside_transcoder(g)
        if tra._checksum_lines_of(Path(place)):
            tra._edit_checksum_lines(Path(place), drop=True)


def _aside_empty_folders(folder, files) -> None:
    """Remove the folders below `folder` that are empty now, only those its
    `files` lay in; the journal itself stays, as the receipt."""
    todo = set()
    for f in files:
        d = os.path.dirname(f)
        while d:
            todo.add(d)
            d = os.path.dirname(d)
    for d in sorted(todo, key=len, reverse=True):
        path = _long_path(os.path.join(folder, d))
        try:
            if not getattr(os.lstat(path), "st_reparse_tag", 0):
                os.rmdir(path)              # refuses a folder that holds anything
        except OSError:
            pass


# --- deleting for good (--set-aside-delete) ----------------------------------------
#
# The one place where originals that a person set aside are deleted. A look,
#   --set-aside-delete FOLDER --set-aside-look OUT
# and then, once a person has seen it and typed how many photos,
#   --set-aside-delete FOLDER --only LIST --photos N
# FOLDER is ONE dated folder, LIST the look's answer (a program may take photos
# out of it), N the number of photos on it that may go. Each photo is proven
# anew by the script's own delete gate against its JXL where that stands now
# (TIFF: decoded and compared; JPEG: rebuilt and compared), then both are held,
# read whole again, and it is deleted through that handle. The journal only
# says which JXLs to look at and what the photo's bytes were; it proves
# nothing. What cannot be told stays, and is named. Never the Recycle Bin: on a
# share, and with a long path, Windows deletes for good and says "done".

ASIDE_ERASE_KIND = "jxl-photo set aside delete look"
# script -> (the kind of photo it deletes, the command line it plans with)
_ASIDE_ERASE_AS = {
    "jxl_tiff_encoder.py": ("tiff", ["--mode", "0", "--multipage-mode", "split_all"]),
    "jxl_jpeg_transcoder.py": ("jpeg", ["--mode", "3", "--force-transcode"])}
# What a line of this journal can be; another one is a later version's.
_ASIDE_LINES = frozenset({"start", "going", "done", "kept", "already", "end", "back", "back_end",
                          "replaced", "delete_begin", "deleting", "deleted", "delete_kept",
                          "delete_end"})
# The gate and the plan speak to a run that converts; here the same finding
# means something else.
_ASIDE_ERASE_WHY = {"not_converted": "jxl_gone", "changed_since": "jxl_other",
                    "exported_again": "jxl_other",
                    "other_place": "jxl_other", "other_photo": "jxl_other",
                    "reduced_copy": "jxl_other"}
_ASIDE_ERASE_WORDS = {"no_record": "its JXL has no integrity record: nothing proves how it was "
                                   "encoded"}


def _aside_delete_words(rest):
    """{word: value} of what stands beside --set-aside-delete FOLDER: a look,
    or a list and a number, nothing else. Raises ValueError with the words."""
    got, rest = {}, list(rest)
    while rest:
        word, eq, value = rest.pop(0).partition("=")
        if word not in ("--set-aside-look", "--only", "--photos") or word in got:
            raise ValueError(f"nothing else may stand beside --set-aside-delete: {word}")
        if not eq:
            value = rest.pop(0) if rest else ""
        if not value:
            raise ValueError(f"{word} needs a value")
        got[word] = value
    if set(got) not in ({"--set-aside-look"}, {"--only", "--photos"}):
        raise ValueError("--set-aside-delete FOLDER takes --set-aside-look OUT, and after a "
                         "person has seen it --only LIST --photos N")
    if "--photos" in got and not re.fullmatch(r"[0-9]{1,9}", got["--photos"]):
        raise ValueError("--photos takes the number of photos that a person typed")
    return got


def _aside_delete(g, main, folder, rest) -> int:
    """--set-aside-delete. The exit code: 0 (look: done; press: every photo of
    the list was deleted, or was already), 1 some stayed, 2 refused or stopped
    by an error, 130 Ctrl+C."""
    try:
        if not folder:
            raise ValueError("--set-aside-delete needs the path of one dated folder")
        words = _aside_delete_words(rest)
        look = words.get("--set-aside-look")
        plain = _plain_path(folder)
        if look:
            look = os.path.abspath(look)
            why = ("it may not lie in that folder" if plain and _under(look, plain)
                   else _aside_out_problem(look, ASIDE_ERASE_KIND))
            if why:
                raise ValueError(f"--set-aside-look: {why}")
    except ValueError as e:
        print(f"ERROR: {e}. Nothing was deleted.", file=sys.stderr)
        return 2
    argv, run = sys.argv, {"judged": False, "away": {}}
    try:
        try:
            if look:
                return _aside_erase_look(g, main, folder, plain, look, run)
            wanted = _aside_erase_list(g, words["--only"], plain, int(words["--photos"]))
            _aside_erasable(folder, plain)          # before a lock is made there
            with _aside_locked(os.path.dirname(plain)):
                return _aside_erase_press(g, main, folder, plain, wanted, run)
        except (_AsideStays, OSError) as e:
            if not run["judged"]:
                g.setup_logger()
            if look and isinstance(e, _AsideStays):
                _aside_erase_answer(g, look, plain or folder, refused=e)
            gone = len(run["away"])
            g.logger.error((f"Deleting could not go on: {e}. {gone} original(s) had been deleted, "
                            f"everything else is where it was." if gone else
                            f"Nothing was deleted: {e}.") + f" | {folder}")
            return 2
    finally:
        sys.argv = argv
        g._ASIDE.clear()


def _aside_erasable(given, folder) -> tuple:
    """(journal lines, base) of a folder whose originals may be asked for.
    Raises _AsideStays when it is refused as a whole: unless EVERY start line
    of its journal says "originals", nothing in there is touched, and what
    cannot be told is a no."""
    def no(why, words):
        raise _AsideStays(why, words)
    if folder is None or not os.path.isdir(_long_path(folder)):
        no("place", f"no such folder, or not a plain path: {given}")
    top, base = os.path.dirname(folder), os.path.dirname(os.path.dirname(folder))
    if os.path.basename(folder).lower() == ASIDE_FOLDER:
        no("place", "it holds the dated folders; name one of them")
    journal = os.path.join(folder, ASIDE_JOURNAL)
    if _path_state(_long_path(journal)) == PATH_ABSENT:
        no("no_journal", f"it holds no {ASIDE_JOURNAL}")
    if getattr(os.lstat(_long_path(folder)), "st_reparse_tag", 0) & 0x20000000:
        no("link", "it is a link to another folder")
    if os.stat(_long_path(folder)).st_dev != os.stat(base).st_dev:
        no("other_volume", "it lies on another volume than its parent folder")
    if _in_cloud(folder):
        no("cloud", "it is in a folder a cloud program keeps: deleting there deletes in the "
                    "cloud too")
    with open(_long_path(journal), "rb") as f:
        raw = f.read()
    if b"\0" in raw:                    # they can have swallowed whole lines
        no("journal_damaged", "its journal has a hole (zeros), so nothing says what the folder "
                              "holds")
    lines = []
    for n, b in enumerate(raw.removeprefix(b"\xef\xbb\xbf").split(b"\n"), 1):
        if not b.strip():
            continue
        try:
            e = json.loads(b.decode("utf-8", "surrogatepass"))
        except (ValueError, RecursionError):
            # A line cut short by a kill is no harm when it shows that it was
            # not a start line: that one says what the folder holds.
            m = re.match(rb'\{"at": "([a-z_]+)', b)
            if (not m or b"start".startswith(m[1]) or b.count(b'"at"') > 1
                    or b'"holds"' in b):
                no("journal_damaged", f"line {n} of its journal cannot be read, so nothing says "
                                      f"what the folder holds")
            continue
        if not isinstance(e, dict) or e.get("at") not in _ASIDE_LINES:
            no("newer", f"line {n} of its journal is none that this version writes")
        lines.append(e)
    starts = [e for e in lines if e["at"] == "start"]
    if not starts:
        no("no_start", "its journal has no first line that says what the folder holds")
    for e in starts:
        if e.get("holds") != ASIDE_ORIGINALS:
            no("not_originals", "it holds older JXLs, each the only file that gives an older "
                                "JPEG back" if e.get("holds") == ASIDE_OLDER else
                                "its journal does not say that it holds originals")
        wrote = _toolkit_version_key(e.get("version") if isinstance(e.get("version"), str) else "")
        if type(e.get("format")) is not int or e["format"] != ASIDE_FORMAT or not wrote or (
                wrote > _toolkit_version_key(TOOLKIT_VERSION)):
            no("newer", "another version of jxl-photo wrote its journal")
        _code, why, _was = _aside_not_from_here([e], base, top)
        if why:
            no("moved", why)
    if len({str(e.get("folder")) for e in starts}) > 1:
        no("merged", "its journal is that of several folders")
    for f in _aside_lying(folder)[0]:
        name = os.path.basename(f).lower()
        if name.startswith("jxlphoto_set_aside") and name.endswith(".jsonl"):
            no("merged", f"a second journal lies in it ({f}): several folders were put together")
        if name.rstrip(" .").endswith(".jxl"):
            no("merged", f"a JXL lies in it ({f}). No original is one, so it was put there from "
                         f"elsewhere, and it may be the only file that gives an older JPEG back")
    return lines, base


def _aside_erase_photos(g, folder, base) -> tuple:
    """([an entry for every file that lies in the folder], [(folder that could
    not be looked into, error)], the two answers of _aside_erased). `why` "" =
    its JXLs may be asked."""
    kind = _ASIDE_ERASE_AS[Path(g.__file__).name][0]
    left, _out = _aside_ledger(folder)
    files, shut = _aside_lying(folder)
    photos = []
    for f in files:
        place = os.path.join(folder, f)
        e = {"file": f, "source": place, "size": 0, "mtime_ns": 0, "kind": "", "why": "",
             "words": "", "distance": None, "proof": "", "outputs": []}
        photos.append(e)
        try:
            _aside_erase_first(e, left.get(os.path.normcase(f)), base, kind)
        except _AsideStays as x:
            e["why"], e["words"] = x.why, x.words
        except OSError as x:
            e["why"], e["words"] = "unreadable", f"it cannot be looked at ({x})"
    return photos, shut, *_aside_erased(folder, base, {os.path.normcase(f) for f in files},
                                       shut)


def _aside_erase_first(e, says, base, kind) -> None:
    """What the place, the journal and the file's own entry say against one
    file of the folder, before any JXL is opened. Raises _AsideStays."""
    st = os.lstat(_long_path(e["source"]))
    e["size"], e["mtime_ns"] = st.st_size, st.st_mtime_ns
    if not says:
        raise _AsideStays("unknown_file")
    line = next((x for x in reversed(says) if x["at"] == "going"), {})
    e["kind"] = line.get("kind") if isinstance(line.get("kind"), str) else ""
    jxls = line.get("outputs")
    if not (e["kind"] and isinstance(line.get("full"), str) and isinstance(line.get("sha256"), str)
            and re.fullmatch(r"[0-9a-f]{64}", line["sha256"]) and isinstance(jxls, list) and jxls
            and all(isinstance(j, dict) and isinstance(j.get("path"), str) and j["path"]
                    for j in jxls)):
        raise _AsideStays("no_line")
    if e["kind"] != kind:
        raise _AsideStays("other_script")
    if S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) & 0x20000000:
        raise _AsideStays("link")
    if st.st_nlink > 1:
        raise _AsideStays("second_name")
    if getattr(st, "st_file_attributes", 0) & 1:
        raise _AsideStays("read_only")
    e["sha256"] = line["sha256"]
    if st.st_size != line.get("size"):
        raise _AsideStays("changed_in_folder")
    if st.st_mtime_ns != line.get("mtime_ns"):          # else the press reads it whole
        with _aside_hold(e["source"]) as held:
            if _aside_sha256(held).hexdigest() != e["sha256"]:
                raise _AsideStays("changed_in_folder")
    # Where it was converted: the marks of its JXLs name that place.
    e["homes"] = [line["full"], os.path.join(base, e["file"])]
    e["jxls"] = {os.path.normcase(os.path.join(base, j["path"])): j for j in jxls}
    for j in jxls:
        path = os.path.join(base, j["path"])            # as it is, when it is whole
        state = _path_state(_long_path(path))
        e["outputs"].append(path)
        if state != PATH_PRESENT:
            raise _AsideStays("jxl_gone" if state == PATH_ABSENT else "cannot_tell")
        for p in (path, os.path.realpath(path)):
            if ASIDE_FOLDER in [x.lower() for x in Path(p).parts]:
                raise _AsideStays("jxl_in_aside")


def _aside_jxl_touched(photo, jxl) -> bool:
    """Is this JXL of a photo that is to be deleted another file, by size or
    date, than on the day it was set aside?"""
    was = photo["jxls"].get(os.path.normcase(str(jxl))) or {}
    st = os.stat(_long_path(jxl))
    return (st.st_size, st.st_mtime_ns) != (was.get("size"), was.get("mtime_ns"))


def _aside_erase_judge(g, main, dated, photos, run, **more) -> bool:
    """The script's own plan and judgement of these photos (main(), as for a
    look at the library), which ends in _aside_erase_judged. False when there
    is none to judge; OSError when it could not come that far."""
    todo = {_np_key(e["source"]): e for e in photos if not e["why"]}
    if not todo:
        g.setup_logger()
        run["judged"] = True
        return False
    g._ASIDE.clear()
    g._ASIDE.update(armed=True, erase=run, homes={k: e["homes"] for k, e in todo.items()}, **more)
    run["photos"] = todo
    sys.argv = [sys.argv[0], dated, *_ASIDE_ERASE_AS[Path(g.__file__).name][1]]
    with contextlib.suppress(SystemExit):
        main()
    if not run["judged"]:
        why, words = run.get("refused") or (
            "not_judged", "the script ended before it had judged them (see above)")
        raise _AsideStays(why, words)
    return True


def _aside_erase_judged(g, args, entries, prove) -> int:
    """_aside_finish of these photos."""
    run = g._ASIDE["erase"]
    for e in entries:
        mine = run["photos"][_np_key(e["source"])]
        why = _ASIDE_ERASE_WHY.get(e["why"], e["why"])
        words = _ASIDE_ERASE_WORDS.get(why) or (e.get("words") if why == e["why"] else "") or (
            ASIDE_WHY.get(why, ""))
        mine.update(why=why, words=words, distance=e.get("distance"), proof=e.get("proof", ""),
                    found=e, judged=True, outputs=[str(o) for o in e["outputs"]])
    for mine in run["photos"].values():
        if not mine.pop("judged", False):
            mine["why"], mine["words"] = "cannot_tell", "the script gave no answer for it"
    run["judged"] = True
    return run["press"](args, prove) if "press" in run else 0


def _aside_erase_look(g, main, given, folder, out, run) -> int:
    _lines, base = _aside_erasable(given, folder)
    photos, shut, gone, untold = _aside_erase_photos(g, folder, base)
    _aside_erase_judge(g, main, folder, photos, run)
    _aside_erase_answer(g, out, folder, photos, shut, gone, untold)
    may = [e for e in photos if not e["why"]]
    g.logger.info(f"May be deleted: {len(may)} of {len(photos)} file(s) in {folder}, "
                  f"{_fmt_size(sum(e['size'] for e in may))}. FOR GOOD: the Recycle Bin is never "
                  f"used, on any drive. Each one is compared with its JXL again right before; "
                  f"nothing was deleted now.")
    for why, n in collections.Counter(e["why"] for e in photos if e["why"]).most_common():
        g.logger.info(f"  {n} stay(s): {_ASIDE_ERASE_WORDS.get(why) or ASIDE_WHY.get(why, why)}")
    if gone:
        g.logger.info(f"  {len(gone)} original(s) of this folder were deleted for good before")
    _aside_say_untold(g, base, untold)
    _aside_say_shut(g, folder, shut)
    return 0


def _aside_erase_answer(g, out, folder, photos=(), shut=(), gone=(), untold=(),
                        refused=None) -> None:
    """The look's answer. A folder that is refused names every file in it."""
    shown = []
    if refused is not None and os.path.isdir(_long_path(folder)):
        files, shut = _aside_lying(folder)
        photos = [{"file": f, "size": 0, "mtime_ns": 0, "kind": "", "why": refused.why,
                   "words": refused.words, "distance": None, "proof": "", "outputs": []}
                  for f in files]
    for e in photos:
        e = {k: e[k] for k in ("file", "size", "mtime_ns", "kind", "why", "words", "distance",
                               "proof", "outputs")}
        try:
            e["outputs"] = [_aside_stat(o) for o in e["outputs"]]
        except OSError:
            e["outputs"] = []
            e["why"] = e["why"] or "jxl_gone"
        e["words"] = e["words"] or ASIDE_WHY.get(e["why"], "")
        shown.append(e)
    _aside_write_json(out, {
        "kind": ASIDE_ERASE_KIND, "format": ASIDE_FORMAT, "version": TOOLKIT_VERSION,
        "made": datetime.now().isoformat(timespec="seconds"), "script": Path(g.__file__).name,
        "folder": folder, "refused": refused and {"why": refused.why, "words": refused.words},
        "recycle_bin": False, "deleted": len(gone), "untold": len(untold),
        "not_looked_into": [os.path.join(folder, d) for d, _x in shut], "photos": shown})


def _aside_erase_list(g, path, folder, number) -> dict:
    """{key: the photo as the look showed it} of those that may go by a look's
    answer, for this folder and this script, when there are `number` of them.
    Raises _AsideStays with the words, OSError."""
    def no(words):
        raise _AsideStays("list", f"the list cannot be used: {path}: {words}")
    with open(path, encoding="utf-8-sig") as f:
        try:
            d = json.load(f)
        except (ValueError, RecursionError) as e:
            no(f"it is not JSON ({e})")
    if not isinstance(d, dict) or d.get("kind") != ASIDE_ERASE_KIND:
        no("it was not written by --set-aside-delete FOLDER --set-aside-look")
    if type(d.get("format")) is not int or d["format"] != ASIDE_FORMAT:
        no("another version of jxl-photo wrote it")
    if d.get("refused") is not None:
        no("the look refused this folder")
    if d.get("script") != Path(g.__file__).name:
        no(f"it is for {d.get('script')}")
    if not isinstance(d.get("folder"), str) or folder is None or (
            os.path.normcase(d["folder"]) != os.path.normcase(folder)):
        no("it is the look at another folder")

    def whole(v):
        return type(v) is int and v >= 0
    out = {}
    for p in d["photos"] if isinstance(d.get("photos"), list) else [None]:
        if not (isinstance(p, dict) and _aside_plain_rel(p.get("file"))
                and isinstance(p.get("why"), str) and whole(p.get("size"))
                and whole(p.get("mtime_ns")) and isinstance(p.get("outputs"), list)
                and all(isinstance(o, dict) and isinstance(o.get("path"), str)
                        and whole(o.get("size")) and whole(o.get("mtime_ns"))
                        for o in p["outputs"])):
            no("a photo in it is not whole")
        if out.setdefault(_np_key(os.path.join(folder, p["file"])), p) is not p:
            no(f"a photo stands in it twice: {p['file']}")
    may = {k: p for k, p in out.items() if not p["why"]}
    if not may:
        no("no photo on it may be deleted")
    if len(may) != number:
        no(f"{len(may)} photo(s) on it may be deleted, and {number} was typed")
    return may


def _aside_erase_press(g, main, given, folder, wanted, run) -> int:
    """The lock is held. Everything the look asked is asked again."""
    _lines, base = _aside_erasable(given, folder)
    photos, shut, gone, untold = _aside_erase_photos(g, folder, base)
    mine = {_np_key(e["source"]): e for e in photos}
    for key, e in mine.items():
        if key not in wanted:
            e["why"] = "not_offered"                        # neither planned nor opened
    journal = _AsideJournal(folder)
    try:
        journal.write("delete_begin", version=TOOLKIT_VERSION, script=Path(g.__file__).name,
                      listed=len(wanted), when=datetime.now().isoformat(timespec="seconds"))
        a = {"folder": folder, "base": base, "journal": journal, "press": {}, "stay": {},
             "away": run["away"]}
        count = collections.Counter()
        run["press"] = lambda args, prove: _aside_erase_go(g, args, prove, mine, wanted,
                                                           (gone, untold, _aside_closed(shut)),
                                                           count)
        if not _aside_erase_judge(g, main, folder, photos, run, listed=wanted, **a):
            g._ASIDE.update(a)
            run["press"](None, None)
        size = sum(a["away"].values())
        stopped = bool(g._interrupted())
        if not journal.dead:
            journal.write("delete_end", deleted=len(a["away"]), kept=count["kept"],
                          already=count["already"], untold=count["untold"], stopped=stopped,
                          size=size)
        # Only the folders that held what is gone from them, now or before.
        rels = [mine[k]["file"] for k in a["away"]] + [*gone.values(), *untold.values()]
        _aside_empty_folders(folder, rels)
        others = len(set(mine) - set(wanted))
        g.logger.info(
            f"Deleted for good: {len(a['away'])} original(s), {_fmt_size(size)}, from {folder} | "
            f"{count['kept']} stayed"
            + (f" | {count['already']} were deleted before" if count["already"] else "")
            + (f" | {count['untold']} could not be told" if count["untold"] else "")
            + (f" | {others} more file(s) lie there, nobody asked for them" if others else ""))
        if journal.dead:
            g.logger.error("The journal could not be written any more: no photo is deleted "
                           "without its line, so the run stopped there.")
            return 2
        return 130 if stopped else 1 if count["kept"] or count["untold"] else 0
    finally:
        journal.close()


def _aside_erase_go(g, args, prove, mine, wanted, absent, count) -> int:
    """One answer for each photo of the list; the ones that are still what the
    look showed are proven and deleted. `absent`: what _aside_erased says, and
    the folders that could not be looked into."""
    a, total, go = g._ASIDE, len(wanted), []
    gone, untold, shut = absent

    def answer(key, name, why="", words=""):
        count["n"] += 1
        if not why:
            g.logger.info(f"[{count['n']}/{total}] DELETED FOR GOOD | {name}")
            return
        words = words or ASIDE_WHY.get(why, why)
        if why == "already":
            count["already"] += 1
            g.logger.info(f"[{count['n']}/{total}] DELETED BEFORE | {name}")
            return
        if why == "untold":             # no line: "deleting" stays the last word on it
            count["untold"] += 1
            g.logger.warning(f"[{count['n']}/{total}] COULD NOT BE TOLD (a run that was deleting "
                             f"it was stopped in that moment, and it was not found under its name, "
                             f"whole and readable) | {name}")
            return
        count["kept"] += 1
        g.logger.warning(f"[{count['n']}/{total}] STAYS ({words}) | {name}")
        if not a["journal"].dead:
            a["journal"].write("delete_kept", source=wanted[key]["file"], why=why, words=words)

    for key, want in wanted.items():
        e, name = mine.get(key), os.path.join(a["folder"], want["file"])
        rel = os.path.normcase(want["file"])
        if e is None and rel.startswith(shut):
            answer(key, name, "unreadable", "its folder cannot be looked into")
        elif e is None:
            answer(key, name, "already" if rel in gone else "untold" if rel in untold else "gone")
        elif e["why"]:
            answer(key, name, e["why"], e["words"])
        else:
            try:
                jxls = [_aside_stat(o) for o in e["outputs"]]
            except OSError:
                answer(key, name, "jxl_gone")
                continue

            def shown(outputs):
                return sorted((os.path.normcase(o["path"]), o["size"], o["mtime_ns"])
                              for o in outputs)
            if (e["size"], e["mtime_ns"]) != (want["size"], want["mtime_ns"]):
                answer(key, name, "changed_since_look")
            elif shown(jxls) != shown(want["outputs"]):
                answer(key, name, "jxl_changed")
            else:
                e["found"].update(size=want["size"], mtime_ns=want["mtime_ns"], rel=e["file"],
                                  sha256=e["sha256"])
                go.append((key, e["found"]))
    if go:
        _aside_prove_and_go(g, args, go, answer, prove, "erase")
    return 0


def _aside_erase(g, source, finals) -> None:
    """Delete one original that was proven just now. Its line in the journal
    is on the disk first; its JXLs are held until its name is gone."""
    def go(a, e, src, st, digest, jxls):
        if digest.hexdigest() != e["sha256"]:
            raise _AsideStays("changed_in_folder")
        a["journal"].write("deleting", source=e["rel"], size=st.st_size, mtime_ns=st.st_mtime_ns,
                           sha256=digest.hexdigest(), kind=e["kind"], proof=e["proof"],
                           distance=e.get("distance"), outputs=jxls)
        try:
            src.delete()
        except OSError as x:
            raise _AsideStays("delete_refused", f"{ASIDE_WHY['delete_refused']} ({x})") from x
        src.close()
        with contextlib.suppress(OSError):
            a["journal"].write("deleted", source=e["rel"])
    _aside_step(g, source, finals, go)


def _refuse_into_aside(g, pairs) -> None:
    """Exit 2 before anything is written when an output of the planned `pairs`
    (source, output) would land in a folder of originals set aside: below the
    output folder, or beside a source in there that was named by hand (no
    search finds one) -- its folder, or any other of ASIDE_FOLDER."""
    hit = _lands_in_aside(pairs)
    if hit:
        g.logger.error(f"NOT STARTED: {hit[1]} (from {hit[0]}): {_NO_RUN_WRITES_THERE}. Choose "
                       f"another output folder.")
        sys.exit(2)


def _lands_in_aside(pairs):
    """The first of these pairs whose output would land there, or None."""
    sieve, sources = _AsideSieve(), {str(src) for src, _out in pairs}
    top = _aside_top(sources.pop()) if len(sources) == 1 else None
    for src, out in pairs:
        folder = os.path.dirname(os.path.abspath(str(out)))
        if sieve.passes_over(folder) or top and _in_folder(_real_key(folder), top):
            return src, out
    return None


def _aside_top(source):
    """The _real_key of the ASIDE_FOLDER `source` lies in, or None."""
    folder = os.path.dirname(os.path.abspath(str(source)))
    if not _AsideSieve().passes_over(folder):
        return None
    for p in (Path(folder), Path(os.path.realpath(folder))):
        for q in (p, *p.parents):
            if q.name.lower() == ASIDE_FOLDER:
                return _real_key(q)
    return None


# === Several exiftool commands in one process ===


def _split_by_marker(text, tag, n):
    """[(status, text)] of `n` commands from one stream of
    _exiftool_one_process: what a command printed is what came before its
    marker and after the previous one. A command without its marker keeps
    (-1, "")."""
    parts = [(-1, "") for _ in range(n)]
    rx = re.compile(re.escape(tag) + r" (\d+) (-?\d+)\}")
    pending = []
    for line in (text or "").split("\n"):
        m = rx.fullmatch(line.strip())
        if m and int(m.group(1)) < n:
            parts[int(m.group(1))] = (int(m.group(2)), "".join(pending))
            pending = []
        else:
            pending.append(line + "\n")
    return parts


def _argfile_command(g, path):
    """The argument lines of an argfile written for one exiftool call (the
    charset lines it starts with are added again per command)."""
    text = Path(path).read_text(encoding="utf-8")
    if text.startswith(g._ARGFILE_CHARSET):
        text = text[len(g._ARGFILE_CHARSET):]
    return [ln for ln in text.split("\n") if ln != ""]


def _exiftool_one_process(g, commands, timeout):
    """Run the commands in ONE exiftool process (`-execute` between them):
    [CompletedProcess] in command order, each with its own exit status
    (`-echo3`/`-echo4` markers carrying `${status}`, exiftool 12.15 or later),
    stdout and stderr. FAIL-CLOSED: a command whose marker is missing or
    carries no number has status -1. Each command starts with the charset
    lines (and -m where the script has EXIFTOOL_IGNORE_MINOR on), like a
    _run_exiftool_argfile call of its own."""
    tag = "{jxlphoto" + uuid.uuid4().hex[:12]
    head = g._ARGFILE_CHARSET.rstrip("\n").split("\n")
    if _script_get(g, "EXIFTOOL_IGNORE_MINOR"):
        head = head + ["-m"]
    lines = []
    for i, cmd in enumerate(commands):
        if i:
            lines.append("-execute")
        marker = f"{tag} {i} " + "${status}}"
        lines += head + [str(a) for a in cmd] + ["-echo3", marker, "-echo4", marker]
    argfile = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False,
                                         dir=g.TEMP_DIR, encoding="utf-8", newline="\n") as af:
            argfile = af.name
            af.write("\n".join(lines) + "\n")
        r = g._run_captured([g._get_exiftool_cmd(), "-@", argfile], timeout, text=True)
    finally:
        if argfile:
            try:
                os.unlink(argfile)
            except OSError:
                pass
    outs = _split_by_marker(r.stdout, tag, len(commands))
    errs = _split_by_marker(r.stderr, tag, len(commands))
    results = []
    for cmd, (s_out, t_out), (s_err, t_err) in zip(commands, outs, errs):
        status = s_out if s_out == s_err else -1
        results.append(subprocess.CompletedProcess(cmd, status, t_out, t_err))
    return results


def _exiftool_batch_ok(g) -> bool:
    """True when several exiftool commands may share one process: the
    script's own runners are in place (a test that replaces
    _run_exiftool_argfile or _run_captured sees every command on its own,
    as before) and this exiftool reports the status of each command
    (`${status}`, 12.15 or later). Asked once per run and per exiftool:
    one start, in g._EXIFTOOL_BATCH."""
    own = _script_get(g, "__name__")
    for name in ("_run_exiftool_argfile", "_run_captured"):
        if getattr(_script_get(g, name), "__module__", None) != own:
            return False
    state = _script_get(g, "_EXIFTOOL_BATCH")
    if state is None:
        return False
    exe = g._get_exiftool_cmd()
    if exe not in state:
        # Workers that ask at once wait for the first one's answer: six
        # workers of the recompressor each started a -ver process of their
        # own at the start of a run (measured 2026-11-21).
        with _EXIFTOOL_PROBE_LOCK:
            if exe not in state:
                version = ""
                try:
                    r = _exiftool_one_process(g, [["-ver"]], g.EXIFTOOL_TIMEOUT)[0]
                    version = (r.stdout or "").strip()
                    state[exe] = r.returncode == 0 and bool(version)
                except Exception:
                    state[exe] = False
                _note_exiftool_version(g, exe, version)
                # One line in the log file: a run that falls back to one
                # process per command is only slower, and nothing else would
                # tell (review V4).
                g.logger.debug(f"exiftool {version or '(version unknown)'}: "
                               + ("a file's commands share one process" if state[exe]
                                  else "one process per command (no status per command)"))
    return state[exe]


# Round 124 (D-12): the oldest ExifTool the toolkit is tested with. Below it
# `-api NoMandatory=1` does not exist, so ExifTool adds the tags it calls
# mandatory to every EXIF block it writes (ExifVersion, ColorSpace, the
# resolution...): an output then holds tags its source did not have. A run
# with an older one is said once (WARNING, never refused: the owner's call),
# and the metadata check reports those added tags per file -- the source is
# kept -- instead of failing the file (_REPORTED's "if_old_exiftool").
_EXIFTOOL_MINIMUM = (12, 71)
# The tags ExifTool adds below that version (its "mandatory" EXIF tags), by
# the directory of _exif_dirs that holds them.
_EXIFTOOL_MANDATORY_TAGS = {"IFD0": (282, 283, 296, 531),
                            "ExifIFD": (36864, 37121, 40960, 40961, 40962, 40963),
                            "Interop": (1, 2), "GPS": (0,)}


def _version_tuple(text):
    """(major, minor) of an ExifTool version ("13.59"), or None."""
    m = re.match(r"\s*(\d+)\.(\d+)", str(text or ""))
    return (int(m.group(1)), int(m.group(2))) if m else None


def _note_exiftool_version(g, exe, version):
    """Remember the version _exiftool_batch_ok's probe read (in the script's
    _EXIFTOOL_BATCH, a tool fact) and say once when it is older than
    _EXIFTOOL_MINIMUM."""
    state = _script_get(g, "_EXIFTOOL_BATCH")
    if state is not None:
        state[("version", exe)] = version
    vt = _version_tuple(version)
    if vt is not None and vt < _EXIFTOOL_MINIMUM:
        g.logger.warning(
            f"ExifTool {version} is older than {'.'.join(map(str, _EXIFTOOL_MINIMUM))}: it "
            f"adds the EXIF tags it calls mandatory to every EXIF block it writes (it has no "
            f"NoMandatory option), so an output may hold tags its source did not have. The "
            f"metadata check names them per file and keeps those sources. Update ExifTool "
            f"(jxl_photo.py setup).")


def _exiftool_below_minimum(g) -> bool:
    """True when this run's ExifTool is KNOWN to be older than
    _EXIFTOOL_MINIMUM (a version not read: False, the strict verdict)."""
    state = _script_get(g, "_EXIFTOOL_BATCH") or {}
    for key, version in list(state.items()):
        if isinstance(key, tuple) and key[0] == "version":
            vt = _version_tuple(version)
            if vt is not None and vt < _EXIFTOOL_MINIMUM:
                return True
    return False


# Orders the probes of _exiftool_batch_ok (a lock, not state: the answers stay
# in each script's _EXIFTOOL_BATCH).
_EXIFTOOL_PROBE_LOCK = threading.Lock()


def _exiftool_commands(g, commands, timeout=60, stop_at_failure=True):
    """Run exiftool commands in order: [CompletedProcess], each with its own
    exit status, stdout and stderr. A command is a list of argument lines
    (run like _run_exiftool_argfile) or the Path of an argfile written for
    one call (run like `exiftool -@ <file>`).

    ONE process when _exiftool_batch_ok (a kept-open one when
    _exiftool_via_server has one): every command runs, even after one
    that failed (a caller that raises at the first failure drops the file,
    so what the later ones did is never kept). Otherwise one process per
    command, exactly as before: stopping at the first that fails, or
    running them all with stop_at_failure=False (a caller whose old calls
    never stopped, the decoder's copy_metadata)."""
    if len(commands) > 1 and _exiftool_batch_ok(g):
        lines = [_argfile_command(g, c) if isinstance(c, Path) else list(c) for c in commands]
        results = _exiftool_via_server(g, lines, timeout * len(commands))
        if results is None:
            results = _exiftool_one_process(g, lines, timeout * len(commands))
        return [_unread_source_failed(g, cmd, r) for cmd, r in zip(lines, results)]
    results = []
    for cmd in commands:
        if isinstance(cmd, Path):
            r = _run_exiftool_file(g, cmd, timeout)
        else:
            r = g._run_exiftool_argfile(cmd, timeout=timeout)
        results.append(r)
        if r.returncode != 0 and stop_at_failure:
            break
    return results


def _prefetched_result(g, args_lines):
    """The kept result of exactly this command for this thread (used once),
    or None."""
    local = _script_get(g, "_EXIFTOOL_PREFETCH")
    kept = getattr(local, "results", None)
    if not kept:
        return None
    return kept.pop(tuple(str(a) for a in args_lines), None)


def _prefetch_exiftool_reads(g, commands, timeout):
    """Run READ-ONLY exiftool commands now, in one process (when
    _exiftool_batch_ok), and keep their results for this thread: each
    reader's own _run_exiftool_argfile call with the same arguments is then
    answered without starting exiftool. A reader whose arguments differ runs
    as before, so this can only change the speed. Never a command that
    writes (an `-o` extraction run twice fails); the files read must not
    change before the readers run. _clear_exiftool_prefetch drops what is
    left."""
    local = _script_get(g, "_EXIFTOOL_PREFETCH")
    if local is None:
        return
    local.results = {}
    if len(commands) < 2 or not _exiftool_batch_ok(g):
        return
    lines = [list(c) for c in commands]
    results = _exiftool_via_server(g, lines, timeout * len(commands))
    if results is None:
        results = _exiftool_one_process(g, lines, timeout * len(commands))
    local.results = {tuple(str(a) for a in c): r for c, r in zip(commands, results)}


def _clear_exiftool_prefetch(g):
    """Drop this thread's kept results (_prefetch_exiftool_reads)."""
    local = _script_get(g, "_EXIFTOOL_PREFETCH")
    if local is not None:
        local.results = {}


def _run_exiftool_writes(g, writes, timeout):
    """Run the writes, (command, what its failure says, how many characters
    of the output it quotes), in order (_exiftool_commands), and raise
    RuntimeError at the first that failed with the message its own call
    always raised."""
    results = _exiftool_commands(g, [w[0] for w in writes], timeout)
    for (_cmd, prefix, n), r in zip(writes, results):
        if r.returncode != 0:
            raise RuntimeError(f"{prefix}{g._stderr_tail(r.stderr or r.stdout or 'no output', n)}")


# === ExifTool kept open (EXIFTOOL_STAY_OPEN) ===
#
# Starting ExifTool costs ~0.2 s on Windows (197 ms a command, measured
# 2026-11-21), and a 45 MP two-page TIFF started nine of them: 3.7 of its
# 8.6 s. One kept open (-stay_open True -@ -) answers the same read in ~15 ms.
# Each script has its own pool (its _EXIFTOOL_POOL, state of the script); a
# thread takes a process for one call and gives it back. Windows only: each
# process goes in a Job Object of its own, because a kept-open ExifTool does
# not end when its stdin closes (measured) and must never outlive the Python
# that started it.

_EXIFTOOL_SERVER_ARGS = ("-stay_open", "True", "-@", "-")
# An idle process older than this is closed at the next call; a process is
# replaced after this many commands; idle ones are kept up to the most ever
# busy at once, at least the first number and at most the second (~50 MB
# each after a large TIFF, measured 2026-11-21, outside the memory budget:
# review S4), the most recently used taken first so the others age out.
_EXIFTOOL_SERVER_IDLE_SECONDS = 120.0
_EXIFTOOL_SERVER_MAX_COMMANDS = 1000
_EXIFTOOL_SERVER_KEEP_IDLE = 4
_EXIFTOOL_SERVER_MAX_IDLE = 8
_JOB_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
_JOB_EXTENDED_LIMIT_INFORMATION = 9
# Captured at import, like the scripts' own _DEVNULL: a test may replace a
# script's `subprocess` (and the conftest mirror then this module's).
_SUBPROCESS_TIMEOUT = subprocess.TimeoutExpired
# The real ones, to tell a test double of them (_exiftool_server_ok).
_REAL_SUBPROCESS = subprocess
_REAL_POPEN = subprocess.Popen
_REAL_RUN = subprocess.run
_SERVER_GONE_TEXT = ("the kept-open ExifTool ended{code} before it answered this command; "
                     "nothing proves whether it ran, so it is not sent again")
# A command that WRITES XMP fields it copied from a file: a field copy
# (-tagsfromfile ... -xmp:all, -all:all, -xmp-<ns>:...) or a dump into another
# file (-o ... -all:all, _exiftool_source's MIE container). Never -XMP, the
# block copied as it is, and never an assignment (=, +=, <).
_XMP_FIELD_SPEC = re.compile(r"-(?:all|xmp(?:-[^:<>=+]*)?)(?::[^<>=+]*)?#?", re.I)
# A struct value written (-TAG={...} or -TAG+={...}); group 1 is the tag.
_STRUCT_WRITE = re.compile(r"-([^=<>+{]*?)\+?=\{")
# A tag written from a FILE (-TAG<=FILE): ExifTool answers one it cannot open
# with "Error opening file" and exit status 0 (_unread_source_failed).
_FILE_SOURCE_LINE = re.compile(r"-[\w:#-]+<=")
# ExifTool's answer to a -TAG<=FILE whose content it refused (A-044): exit
# status 0, nothing written (_unread_source_failed).
_REFUSED_SOURCE_DATA = re.compile(r"Invalid XMP data|Warning: Invalid [^\r\n]* data for", re.I)


class _ExiftoolGone(Exception):
    """The kept-open ExifTool closed its pipes. `written`: whether the
    command had been handed to it (then it may have run)."""

    def __init__(self, written: bool):
        super().__init__("the kept-open ExifTool ended")
        self.written = written


class _JobRefused(OSError):
    """The process could not be put in the pool's Job Object."""


def _spawn_exiftool_server(exe):
    """One ExifTool kept open (`-stay_open True -@ -`), its three streams on
    pipes that _ExiftoolServer reads in the calling thread — no reader thread
    (communicate() is never called; see _run_captured)."""
    return _start_tool([exe, *_EXIFTOOL_SERVER_ARGS], stdin=subprocess.PIPE,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0,
                       **_OWN_CONSOLE)


class _Processes:
    """What Windows says of the processes there are, each asked by a handle."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self.ct, self.types = ctypes, wintypes
        k32 = self.k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.query = ctypes.WinDLL("ntdll").NtQueryInformationProcess
        self.query.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.ULONG,
                               ctypes.c_void_p]
        k32.CreateToolhelp32Snapshot.restype = k32.OpenProcess.restype = wintypes.HANDLE
        k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
        k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        k32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4

    def everybody(self) -> list:
        """(number, parent's number) of each process there is now."""
        ctypes, wintypes = self.ct, self.types

        class _Entry(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("pid", wintypes.DWORD),
                        ("heap", ctypes.c_size_t), ("module", wintypes.DWORD),
                        ("threads", wintypes.DWORD), ("parent", wintypes.DWORD),
                        ("priority", wintypes.LONG), ("flags", wintypes.DWORD),
                        ("exe", wintypes.WCHAR * 260)]
        snap = self.k32.CreateToolhelp32Snapshot(0x2, 0)
        if snap is None or snap == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            entry, found = _Entry(size=ctypes.sizeof(_Entry)), []
            snap = wintypes.HANDLE(snap)
            more = self.k32.Process32FirstW(snap, ctypes.byref(entry))
            while more:
                found.append((entry.pid, entry.parent))
                more = self.k32.Process32NextW(snap, ctypes.byref(entry))
            return found
        finally:
            self.k32.CloseHandle(snap)

    def hold(self, pid: int):
        """A handle that may end the process and wait for it, or None."""
        return self.k32.OpenProcess(0x0001 | 0x1000 | 0x00100000, False, pid)

    def began(self, handle) -> int:
        t = [self.types.FILETIME() for _ in range(4)]
        if not self.k32.GetProcessTimes(handle, *map(self.ct.byref, t)):
            raise self.ct.WinError(self.ct.get_last_error())
        return t[0].dwHighDateTime << 32 | t[0].dwLowDateTime

    def parent(self, handle) -> int:
        """PROCESS_BASIC_INFORMATION: six fields of a pointer's size, the last one."""
        b = (self.ct.c_size_t * 6)()
        if self.query(handle, 0, b, self.ct.sizeof(b), None):
            raise OSError("no parent told")
        return b[5]

    def end(self, handle) -> None:
        self.k32.TerminateProcess(handle, 1)

    def ended(self, handle, seconds: float = 0) -> bool:
        return self.k32.WaitForSingleObject(handle, max(0, int(seconds * 1000))) == 0

    def let_go(self, handle) -> None:
        self.k32.CloseHandle(handle)


def _end_process_tree(process) -> None:
    """End a program this one started (a Popen) and everything it started, each
    through a handle of its own. Never by number alone, as `taskkill /T` does:
    Windows gives the number of a process that ended to the next one, and a
    stranger could carry it, or name as its parent a number that is ours today.

    The Popen holds its process, and each one found is held before it is ended,
    so none of these numbers is given again until the last line here. Whoever
    names a held process as its parent and began after it is its child: nobody
    else had the number since. The parent ends first, so it starts no more; the
    search goes on until it finds nobody new. A program whose own parent had
    ended before this began is not found (taskkill did not find it either).
    OSError: Windows did not answer; the caller still has process.kill()."""
    look, root = _Processes(), int(process._handle)
    ours, held = {process.pid: look.began(root)}, []        # number -> when it began
    try:
        look.end(root)
        new = True
        while new:
            new = False
            for pid, parent in look.everybody():
                if parent not in ours or pid in ours or pid == os.getpid():
                    continue
                h = look.hold(pid)
                if not h:
                    continue                    # it ended meanwhile, or is not ours to end
                held.append(h)
                try:
                    # Asked of the process that is held, no more of its number.
                    parent, began = look.parent(h), look.began(h)
                except OSError:
                    continue
                if parent in ours and began >= ours[parent]:
                    ours[pid] = began
                    look.end(h)
                    new = True
                else:
                    look.let_go(held.pop())
        until = time.monotonic() + 5            # for them to let go of their files
        for h in (root, *held):
            look.ended(h, until - time.monotonic())
    finally:
        for h in held:
            look.let_go(h)


def _kill_on_close_job():
    """A Windows Job Object that ends every process in it when its last
    handle closes — when this Python process ends, however it ends (the
    wizard's idle timeout, photo-backup, Task Manager). The handle is never
    closed on purpose. None when one cannot be made (then no process is kept
    open)."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class _Basic(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64),
                        ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wintypes.DWORD),
                        ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t),
                        ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t),
                        ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class _Extended(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", _Basic),
                        ("IoInfo", ctypes.c_uint64 * 6),
                        ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t),
                        ("PeakJobMemoryUsed", ctypes.c_size_t)]

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateJobObjectW.restype = wintypes.HANDLE
        k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int,
                                                ctypes.c_void_p, wintypes.DWORD]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        job = k32.CreateJobObjectW(None, None)
        if not job:
            return None
        info = _Extended()
        info.BasicLimitInformation.LimitFlags = _JOB_LIMIT_KILL_ON_JOB_CLOSE
        if not k32.SetInformationJobObject(job, _JOB_EXTENDED_LIMIT_INFORMATION,
                                           ctypes.byref(info), ctypes.sizeof(info)):
            k32.CloseHandle(job)
            return None
        return job
    except Exception:
        return None


def _put_in_job(job, proc) -> bool:
    """Put the process of the Popen `proc` in the Job Object `job`."""
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        return bool(k32.AssignProcessToJobObject(job, int(proc._handle)))
    except Exception:
        return False


def _end_job(job) -> None:
    """End every process in the Job Object `job` — a launcher's child too
    (an ExifTool that runs as a launcher and a child: the PAR-packed
    exiftool.exe before 12.88, a Chocolatey shim; review S6) — and close it."""
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        k32.TerminateJobObject(job, 1)
        k32.CloseHandle(job)
    except Exception:
        pass


def _taints_xmp_prefixes(lines) -> bool:
    """Would this ExifTool command change how LATER commands of the same
    process write or read XMP? Two kinds were measured (2026-11-21):

    - writing XMP fields copied from a file (_XMP_FIELD_SPEC): afterwards a
      re-written XMP names Google's container item namespace `GItem:` where
      the file and a fresh process keep `Item:` (same URI, same values;
      review S2);
    - writing a struct value other than xmpMM:History (_STRUCT_WRITE):
      afterwards ExifTool names that struct's flattened tags differently —
      after `-XMP-xmp:Thumbnails={Width=7}` a read of `ThumbnailWidth` came
      back EMPTY with status 0 (Fable's review, S1). The History append the
      scripts make, then their reads of `HistoryParameters`, answer exactly as
      in a fresh process (test_the_history_append_then_its_reads_match_a_fresh_process).

    Reads, deletions and plain edits change nothing measured. Such a command
    never goes to a kept-open process: it runs in a process of its own, as
    before v2.31.0, so every kept-open process answers as a fresh one would
    and an output never depends on what ran before it."""
    low = [str(a).strip().lower() for a in lines]
    for a in low:
        m = _STRUCT_WRITE.match(a)
        if m and not m.group(1).endswith("history"):
            return True
    if "-tagsfromfile" not in low and "-o" not in low:
        return False
    return any(a != "-xmp" and _XMP_FIELD_SPEC.fullmatch(a) for a in low)


def _unread_source_failed(g, lines, r):
    """`r`, or a copy of it with status 1 when ExifTool could not open the
    FILE of a `-TAG<=FILE` line: it answers that with "Error opening file"
    and exit status 0, and the output then lacks all that file held — the
    #550 class (Fable's review, M1: a decoded TIFF without its XMP and its
    jxlphoto-src marker reported OK; the encoder's -XMP<= and -Exif<=
    preloads got the same answer).

    The same for a FILE it opened and refused (A-044, decision #11): "Invalid
    XMP data for XMP:XMP" (or "Invalid ... data for" another tag), also exit
    0 with nothing written — a TIFF whose XMP packet was cut short gave a
    master "OK" without any of it, and the TIFF was deleted."""
    if getattr(r, "returncode", 1) != 0:
        return r
    raw = r.stderr if isinstance(r.stderr, str) else (r.stderr or b"").decode("utf-8", "replace")
    if not ("Error opening file" in raw or _REFUSED_SOURCE_DATA.search(raw)):
        return r            # nothing to judge (taking paths out never adds a phrase)
    # Judged without the command's paths (A-1): every argument that is not an
    # option and can be a path (a separator or a dot in it: an option's value
    # such as "cg" or "utf8" taken out of the text could cut a real message),
    # and the FILE of each -TAG<=FILE line.
    paths = [str(a) for a in lines if not str(a).startswith("-")
             and re.search(r"[\\/.]", str(a))]
    for a in lines:
        m = _FILE_SOURCE_LINE.match(str(a).strip())
        if m:
            paths.append(str(a).strip()[m.end():])
    err = _without_paths(r.stderr, *paths)
    if not ("Error opening file" in err or _REFUSED_SOURCE_DATA.search(err)) or not any(
            _FILE_SOURCE_LINE.match(str(a).strip()) for a in lines):
        return r
    return g._CompletedProcess(r.args, 1, r.stdout, r.stderr)


def _server_answer(buf, head: bytes, ready, start=0):
    """(status, where the command's own output ends) once `buf` holds a whole
    answer: the marker `head<status>}` and its line end — then `ready` and its
    line end, when given (stdout) — else None. A marker line that does not end
    in a number gives -1 (fail closed, as _split_by_marker). The marker is
    looked for from `start` (_AnswerScan)."""
    i = buf.find(head, start)
    if i < 0:
        return None
    nl = buf.find(b"\n", i)
    if nl < 0:
        return None
    m = re.fullmatch(rb"(-?\d+)\}\r?", bytes(buf[i + len(head):nl]))
    status = int(m.group(1)) if m else -1
    if ready is not None:
        r = buf.find(ready, nl)
        if r < 0 or buf.find(b"\n", r) < 0:
            return None
    return status, i


class _AnswerScan:
    """The end of ONE command's answer in a stream read piece by piece.
    feed() takes the whole buffer after each read and looks at each byte
    about once: searching for the marker from the start after every read of
    a pipe (4 KB) made a 32 MB answer take 9.6 s instead of 1.4 s (review
    S3)."""

    def __init__(self, head: bytes, ready):
        self.head, self.ready = head, ready
        self.pos = 0        # where the next search for the marker starts
        self.at = -1        # where the marker is, once seen
        self.rpos = 0       # where the next search for a lone ready line starts

    def feed(self, buf):
        """_server_answer's verdict on `buf`, the stream so far — or (-1,
        where the ready line starts) when the ready line came with no marker
        before it (`at` stays -1: the caller tells that case apart)."""
        if self.at < 0:
            i = buf.find(self.head, self.pos)
            if i < 0:
                # The marker may be cut by the end of this read: look again
                # from where its beginning could be.
                self.pos = max(0, len(buf) - len(self.head) + 1)
                if self.ready is not None:
                    r = buf.find(self.ready, self.rpos)
                    if r >= 0:
                        if buf.find(b"\n", r) >= 0:
                            return -1, r
                        self.rpos = r        # its line end is still to come
                    else:
                        self.rpos = max(0, len(buf) - len(self.ready) + 1)
                return None
            self.at = i
        return _server_answer(buf, self.head, self.ready, self.at)


class _ExiftoolServer:
    """One ExifTool kept open, used by one thread at a time (_ExiftoolPool).

    run() hands it ONE command — its argument lines, the -echo3/-echo4 markers
    of _exiftool_one_process and -execute — and reads the answer back from the
    stdout and stderr pipes in the calling thread (PeekNamedPipe; no reader
    thread). Never two commands at once: a long command could fill stdin while
    the answer to the one before it fills stdout, and both sides would wait.

    The process is in a Job Object of its own (kill on close): kill() ends the
    whole job, a launcher's child included, and Python's end closes it. Not
    closed (Fable's review, S4): a launcher that started its child before
    _put_in_job ran would leave that child outside; ExifTool 13.59 has no
    child process (its perl DLL runs in the process itself)."""

    def __init__(self, exe):
        self.exe = exe
        self.cwd = os.getcwd()
        self.commands = 0
        self.last_used = time.monotonic()
        self.dead = False
        self.proc = None
        self._job_lock = threading.Lock()
        self.job = _kill_on_close_job()
        if not self.job:
            self.job = None
            raise _JobRefused("no job object could be made")
        try:
            self.proc = _spawn_exiftool_server(exe)
        except BaseException:
            self._end_job()
            raise
        if not _put_in_job(self.job, self.proc):
            self.kill()
            raise _JobRefused("ExifTool could not be put in its job object")
        import msvcrt
        self._pipes = ((self.proc.stdout.fileno(), msvcrt.get_osfhandle(self.proc.stdout.fileno())),
                       (self.proc.stderr.fileno(), msvcrt.get_osfhandle(self.proc.stderr.fileno())))

    def alive(self) -> bool:
        return not self.dead and self.proc.poll() is None

    def _end_job(self) -> None:
        with self._job_lock:            # never the same handle closed twice
            job, self.job = self.job, None
        if job:
            _end_job(job)

    def kill(self) -> None:
        self.dead = True
        self._end_job()
        if self.proc is None:
            return
        try:
            self.proc.kill()
        except OSError:
            pass
        try:
            self.proc.wait(timeout=10)
        except Exception:
            pass
        for stream in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
            try:
                stream.close()
            except Exception:
                pass

    def close(self) -> None:
        """Ask ExifTool to stop (-stay_open False), then make sure it has."""
        if self.alive():
            try:
                self.proc.stdin.write(b"-stay_open\nFalse\n")
                self.proc.stdin.flush()
                self.proc.stdin.close()
                self.proc.wait(timeout=5)
            except Exception:
                pass
        self.kill()

    @staticmethod
    def _read_some(fd, handle, buf) -> bool:
        """Append what the pipe holds to `buf`; True when something came.
        _ExiftoolGone(True) when ExifTool has closed it."""
        import _winapi
        try:
            ready = _winapi.PeekNamedPipe(handle, 0)[0]
        except OSError:
            raise _ExiftoolGone(True) from None
        if not ready:
            return False
        chunk = os.read(fd, ready)
        if not chunk:
            raise _ExiftoolGone(True)
        buf += chunk
        return True

    def run(self, lines, deadline: float, timeout):
        """(status, stdout bytes, stderr bytes) of ONE command; `lines` are its
        argument lines, the charset lines included. Raises
        subprocess.TimeoutExpired once `deadline` (a time.monotonic() value)
        has passed, _ExiftoolGone when ExifTool ended; either way the process
        is killed first."""
        tag = "{jxlphoto" + uuid.uuid4().hex[:12]
        marker = f"{tag} 0 " + "${status}}"
        # -execute<N>: ExifTool ends the answer with {ready<N>}, a line no
        # value of this command can be (measured 2026-11-21).
        num = uuid.uuid4().int % 10 ** 12
        data = ("\n".join([str(a) for a in lines]
                          + ["-echo3", marker, "-echo4", marker, f"-execute{num}"])
                + "\n").encode("utf-8")
        try:
            self.proc.stdin.write(data)
            self.proc.stdin.flush()
        except OSError:
            self.kill()
            raise _ExiftoolGone(False) from None
        self.commands += 1
        head = (tag + " 0 ").encode("ascii")
        ready = f"{{ready{num}}}".encode("ascii")
        out, err = bytearray(), bytearray()
        scan_out, scan_err = _AnswerScan(head, ready), _AnswerScan(head, None)
        (fo, ho), (fe, he) = self._pipes
        pause = 0.0002
        try:
            while True:
                got = self._read_some(fo, ho, out)
                got = self._read_some(fe, he, err) or got
                done_out = scan_out.feed(out)
                done_err = scan_err.feed(err)
                if done_out is not None and scan_out.at < 0:
                    # {ready<N>} with no marker before it: ExifTool refused
                    # the command before running it (an option took the
                    # -echo3 line as its value) — a whole answer, status -1,
                    # at once instead of after the timeout, with ExifTool's
                    # own words (Fable's review, S2). Its stderr is written;
                    # the process is retired all the same (dead: release()
                    # closes it), so nothing of this answer can reach the next.
                    self._read_some(fe, he, err)
                    done_err = scan_err.feed(err) or (-1, len(err))
                    self.dead = True
                if done_out is not None and done_err is not None:
                    break
                # Every round, data or not: an answer that keeps trickling in
                # without its marker must time out too.
                if time.monotonic() >= deadline:
                    raise _SUBPROCESS_TIMEOUT([self.exe, *_EXIFTOOL_SERVER_ARGS], timeout)
                if got:
                    pause = 0.0002
                    continue
                time.sleep(pause)
                pause = min(pause * 2, 0.005)
        except BaseException:
            self.kill()
            raise
        (s_out, end_out), (s_err, end_err) = done_out, done_err
        return (s_out if s_out == s_err else -1), bytes(out[:end_out]), bytes(err[:end_err])


class _ExiftoolPool:
    """The kept-open ExifTool processes of ONE script (its _EXIFTOOL_POOL):
    acquire() hands a thread a process for one call, release() takes it
    back. Processes are told apart by ExifTool command and by the working
    directory they started in (a relative path resolves there). Each is in a
    Job Object of its own; all are closed at exit."""

    def __init__(self):
        self.lock = threading.Lock()
        self.idle = []
        self.live = []
        self.busy = 0
        self.peak = 0
        self.started = 0
        self.disabled = False
        self._at_exit = False

    def acquire(self, exe):
        """A kept-open ExifTool `exe` started in the current working directory,
        or None when none can be had (the caller then runs its command in a
        process of its own, as before). The most recently used idle one comes
        first: the others then age out (_EXIFTOOL_SERVER_IDLE_SECONDS)."""
        cwd = os.getcwd()
        now = time.monotonic()
        stale, found = [], None
        with self.lock:
            if not self.disabled:
                keep = []
                for s in self.idle:
                    if not s.alive() or now - s.last_used > _EXIFTOOL_SERVER_IDLE_SECONDS:
                        stale.append(s)
                    else:
                        keep.append(s)
                for j in range(len(keep) - 1, -1, -1):
                    if keep[j].exe == exe and keep[j].cwd == cwd:
                        found = keep.pop(j)
                        break
                self.idle = keep
                self.busy += 1
                self.peak = max(self.peak, self.busy)
            disabled = self.disabled
        for s in stale:
            self._forget(s)
            s.close()
        if disabled:
            return None
        if found is not None:
            return found
        try:
            srv = _ExiftoolServer(exe)
        except _JobRefused:
            with self.lock:
                self.busy -= 1
                self.disabled = True
            return None
        except Exception:
            with self.lock:
                self.busy -= 1
            return None
        with self.lock:
            self.live.append(srv)
            self.started += 1
            if not self._at_exit:
                atexit.register(self.close_all)
                self._at_exit = True
        return srv

    def release(self, srv) -> None:
        """Take back a process after a call that answered."""
        srv.last_used = time.monotonic()
        with self.lock:
            self.busy -= 1
            keep = min(max(_EXIFTOOL_SERVER_KEEP_IDLE, self.peak), _EXIFTOOL_SERVER_MAX_IDLE)
            if (srv.alive() and srv.commands < _EXIFTOOL_SERVER_MAX_COMMANDS
                    and len(self.idle) < keep):
                self.idle.append(srv)
                return
        self._forget(srv)
        srv.close()

    def drop(self, srv) -> None:
        """Take back a process that failed (killed, never used again)."""
        with self.lock:
            self.busy -= 1
        self._forget(srv)
        srv.kill()

    def _forget(self, srv) -> None:
        with self.lock:
            try:
                self.live.remove(srv)
            except ValueError:
                pass

    def close_all(self) -> None:
        """Close every process of the pool (at exit, or a test)."""
        with self.lock:
            live, self.live, self.idle = list(self.live), [], []
        for s in live:
            s.close()


def _exiftool_server_ok(g) -> bool:
    """May this script's ExifTool commands go to a kept-open process? Windows,
    EXIFTOOL_STAY_OPEN on, the script has a pool, and _exiftool_batch_ok: the
    script's own runners are in place (a test double sees every command, as
    before) and this ExifTool reports each command's status."""
    if os.name != "nt" or not _script_get(g, "EXIFTOOL_STAY_OPEN", False):
        return False
    pool = _script_get(g, "_EXIFTOOL_POOL")
    if pool is None or pool.disabled:
        return False
    # A test double of the script's subprocess (the module, or its run or
    # Popen) sees every command too: a process kept open since an earlier
    # real call would answer behind its back.
    sp = _script_get(g, "subprocess")
    if (sp is not _REAL_SUBPROCESS or getattr(sp, "Popen", None) is not _REAL_POPEN
            or getattr(sp, "run", None) is not _REAL_RUN):
        return False
    return _exiftool_batch_ok(g)


def _exiftool_via_server(g, commands, timeout, binary=False):
    """[CompletedProcess] of `commands` (lists of argument lines, without the
    charset lines) run in order on a kept-open ExifTool, each answered like a
    _run_exiftool_argfile call of its own: its status (the -echo markers of
    _exiftool_one_process), stdout and stderr — text decoded as _run_captured
    decodes it, or bytes with `binary`. All within `timeout` seconds. None
    when no kept-open process can be had: the caller runs them as before.

    Fail closed: a command written to an ExifTool that then ended without
    answering gets status -1 — a write is never sent twice, even when it may
    have died just before reading it; one that could not be written at all
    (its pipe already closed) goes, once, to a fresh process. A timeout or
    Ctrl+C kills the process and raises, as _run_captured did. A command that
    changes the XMP prefixes of the commands after it (_taints_xmp_prefixes)
    is never sent: None, and the caller runs the call as before. After a press
    that stops at once nothing is sent (_tools_stopped, A-092)."""
    _tools_stopped(g)
    if not commands or any(_taints_xmp_prefixes(c) for c in commands):
        return None
    if not _exiftool_server_ok(g):
        return None
    pool = g._EXIFTOOL_POOL
    exe = g._get_exiftool_cmd()
    head = g._ARGFILE_CHARSET.rstrip("\n").split("\n")
    if _script_get(g, "EXIFTOOL_IGNORE_MINOR"):
        head = head + ["-m"]
    empty = b"" if binary else ""
    deadline = time.monotonic() + timeout
    srv = pool.acquire(exe)
    if srv is None:
        return None
    results, retried, i = [], False, 0
    try:
        while i < len(commands):
            cmd = [str(a) for a in commands[i]]
            try:
                status, out, err = srv.run(head + cmd, deadline, timeout)
            except _ExiftoolGone as gone:
                pool.drop(srv)
                code = srv.proc.returncode
                srv = None
                if not gone.written and not retried:
                    retried = True
                    srv = pool.acquire(exe)
                    if srv is not None:
                        continue
                    if not results:
                        return None
                gone_text = _SERVER_GONE_TEXT.format(
                    code="" if code is None else f" (exit code {code})")
                gone_text = gone_text.encode() if binary else gone_text
                for c in commands[i:]:
                    results.append(g._CompletedProcess([exe] + [str(a) for a in c], -1,
                                                       empty, gone_text))
                return results
            if not binary:
                out = out.decode("utf-8", "replace").replace("\r\n", "\n")
                err = err.decode("utf-8", "replace").replace("\r\n", "\n")
            results.append(g._CompletedProcess([exe] + cmd, status, out, err))
            i += 1
    except BaseException:
        if srv is not None:
            pool.drop(srv)
            srv = None
        raise
    finally:
        if srv is not None:
            pool.release(srv)
    return results


def _run_exiftool_file(g, path, timeout, text=True):
    """`exiftool -@ <path>` for an argfile written for one call: on a
    kept-open ExifTool when _exiftool_via_server has one (the argfile's lines
    sent as they are), else exactly the call it always was."""
    lines = _argfile_command(g, path)
    via = _exiftool_via_server(g, [lines], timeout, binary=not text)
    if via is not None:
        return _unread_source_failed(g, lines, via[0])
    return _unread_source_failed(g, lines, g._run_captured(
        [g._get_exiftool_cmd(), "-@", str(path)], timeout, text=text))


# === The programs chosen in jxl-photo (round 131) ===
#
# `jxl_photo.py setup` keeps which copy of libjxl, ExifTool and ImageMagick
# jxl-photo runs in .jxl_photo_programs.json: a list of the versions the
# person registered and, under "use", the folder in use for up to four names:
# "masters" (libjxl for TIFF to JXL), "libjxl" (for everything else, and for
# masters when that one is not there), "exiftool" and "magick". A name that is
# not there runs as it comes: from the PATH, or the Windows program's own
# tools. No file: nothing here changes anything.
#
# _use_chosen_programs decides, once per process, before anything is written:
# every place that starts a tool passes the chosen file as `executable`
# (_chosen_exe). The PATH would be no proof: Windows looks beside python.exe
# and in the current folder first, and when a folder is gone the next copy on
# the PATH runs without a word. The chosen folders also go LAST in this
# process's own PATH, so that every "is it there?" (shutil.which) says yes:
# last, because first another tool that lies in a chosen folder would run
# instead of the PATH's. A choice that cannot be obeyed stops the run: never
# another version in its place.

_PROGRAMS_FILE = ".jxl_photo_programs.json"
_PROGRAMS_ENV = "JXLPHOTO_PROGRAMS"             # another file; empty = no choice
_PROGRAMS_SCHEMA = 1
# What a process that chose tells the ones it starts: the folders it put at
# the end of the PATH, and the MAGICK_HOME it took out. A choice taken back while
# the wizard is open must not live on in its children.
_PROGRAMS_ADDED_ENV = "JXLPHOTO_PROGRAMS_ADDED"
_PROGRAMS_MAGICK_HOME_ENV = "JXLPHOTO_PROGRAMS_MAGICK_HOME"
# The programs of each tool. ExifTool is one program under three names.
_PROGRAM_NAMES = {"libjxl": ("cjxl", "djxl", "jxlinfo"),
                  "exiftool": ("exiftool", "exiftool-k", "exiftool(-k)"),
                  "magick": ("magick",)}
_PROGRAM_LABELS = {"libjxl": "libjxl", "exiftool": "ExifTool", "magick": "ImageMagick"}
# The names under "use" -> the tool each one is.
_PROGRAM_SLOTS = {"masters": "libjxl", "libjxl": "libjxl", "exiftool": "exiftool",
                  "magick": "magick"}
# libjxl 0.11 turns a smaller copy of a photo that has an orientation on its
# side, exit 0 (measured, round 131), and its djxl cannot prove a JPEG
# archive: such a version is for masters only.
_LIBJXL_FOR_EVERYTHING = (0, 12, 0)
_LIBJXL_FOR_MASTERS = (0, 11, 2)
_PROGRAM_WAIT = 60          # seconds: a tool that says no version by then does not run
# Windows' "a DLL it needs is not there" (STATUS_DLL_NOT_FOUND).
_EXIT_DLL_NOT_FOUND = 0xC0000135
_VCREDIST_COMMAND = "winget install Microsoft.VCRedist.2015+.x64"

_CHOSEN = {}                # the name a script starts -> the file that runs
# "role": who asked ("masters", "other", "wizard"; None = not decided yet);
# "why": why this process may not run; "said": one (label, version, folder, for
# masters, note) per chosen tool; "masters": the masters' cjxl, wizard only.
_CHOICE = {"role": None, "why": None, "said": [], "masters": None}


def _setup_command() -> str:
    """How the person opens the setup of this copy."""
    return "jxl-photo.exe setup" if getattr(sys, "frozen", False) else "jxl_photo.py setup"


def _programs_file(folder):
    """The file that says which programs jxl-photo runs (it may not exist), or
    None: JXLPHOTO_PROGRAMS is set and empty, or this account has no user
    folder (or one that is empty or names no drive), where nothing can have
    been chosen. The settings files' places and
    order: `folder` (the scripts') first, then the user folder. Never the
    current folder: a relative JXLPHOTO_PROGRAMS is refused by the reader."""
    env = os.environ.get(_PROGRAMS_ENV)
    if env is not None:
        env = env.strip().strip('"')
        return Path(env) if env else None
    beside = Path(folder) / _PROGRAMS_FILE
    if _path_state(beside) != PATH_ABSENT:
        return beside
    home = os.environ.get("USERPROFILE") if os.name == "nt" else None
    try:
        home = Path(home or Path.home())
    except RuntimeError:
        return None
    return home / _PROGRAMS_FILE if home.is_absolute() else None


def _read_programs_file(folder):
    """(path, its bytes): the bytes None when there is no file. OSError or
    ValueError when there is one that cannot be read, or when
    JXLPHOTO_PROGRAMS names one that is not there: "cannot tell" is never
    "nothing chosen"."""
    path = _programs_file(folder)
    if path is None:
        return None, None
    named = os.environ.get(_PROGRAMS_ENV) is not None
    if not path.is_absolute():
        raise ValueError(f"{_PROGRAMS_ENV} must name a file with its whole path")
    if not named and _path_state(path) == PATH_ABSENT:
        return path, None
    return path, path.read_bytes()


def _whole_folder(text) -> bool:
    """A folder with its drive or share: never read from the current one."""
    return (isinstance(text, str) and os.path.isabs(text)
            and (os.name != "nt" or bool(os.path.splitdrive(text)[0])))


def _folder_key(folder) -> str:
    return os.path.normcase(os.path.normpath(str(folder)))


def _programs_data(raw):
    """The content of the file: {"schema", "programs": [entry], "use": {name:
    folder}}, checked; an empty one for None. ValueError when it is not what
    this version writes."""
    if raw is None:
        return {"schema": _PROGRAMS_SCHEMA, "programs": [], "use": {}}
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except RecursionError:
        raise ValueError("not JSON") from None
    if not isinstance(data, dict) or data.get("schema") != _PROGRAMS_SCHEMA:
        raise ValueError("not a list of programs this version can read")
    known, use = data.get("programs"), data.get("use")
    if not isinstance(known, list) or not isinstance(use, dict):
        raise ValueError("its list of programs is missing")
    seen = {}
    for e in known:
        if (not isinstance(e, dict) or not isinstance(e.get("program"), str)
                or e["program"] not in _PROGRAM_NAMES
                or not _whole_folder(e.get("folder")) or not isinstance(e.get("version"), str)):
            raise ValueError("an entry without its program, version or whole folder")
        if seen.setdefault((e["program"], _folder_key(e["folder"])), e["version"]) != e["version"]:
            raise ValueError(f"{e['folder']} is there twice, with two versions")
    for slot, folder in use.items():
        if slot not in _PROGRAM_SLOTS:
            raise ValueError(f"it chooses something for {slot!r}, which this version does not know")
        if _program_entry(data, _PROGRAM_SLOTS[slot], folder) is None:
            raise ValueError(f"what it uses for {slot} ({folder}) is not in its own list")
    return data


def _program_entry(data, unit, folder):
    """The entry of `unit` in `folder` in the list, or None."""
    if not isinstance(folder, str):
        return None
    return next((e for e in data["programs"]
                 if e["program"] == unit and _folder_key(e["folder"]) == _folder_key(folder)), None)


def _libjxl_tuple(version):
    m = re.match(r"(\d+)\.(\d+)(?:\.(\d+))?", str(version or ""))
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)) if m else None


def _program_files(unit, folder):
    """{name: file} of what `folder` holds of `unit`. ExifTool's three names
    all lead to the one file found: the first name on the PATH must not win
    over the chosen copy."""
    ext = ".exe" if os.name == "nt" else ""
    found = {}
    for n in _PROGRAM_NAMES[unit]:
        exe = os.path.join(folder, n + ext)
        if os.path.isfile(exe):
            found[n] = exe
    if unit == "exiftool" and found:
        exe = next(iter(found.values()))
        found = {n: exe for n in _PROGRAM_NAMES[unit]}
    return found


@contextlib.contextmanager
def _no_error_window():
    """Windows opens a window for a program that cannot start (a DLL that is
    missing), and a run nobody watches would wait on it. The switch is this
    process's and what it starts inherits it: on for the start alone."""
    if os.name != "nt":
        yield
        return
    import ctypes
    k32 = ctypes.windll.kernel32
    before = k32.SetErrorMode(0x8003)   # FAILCRITICALERRORS | NOGPFAULT | NOOPENFILE
    try:
        yield
    finally:
        k32.SetErrorMode(before)


def _exit_code_text(rc) -> str:
    """An exit code in words: what a missing Visual C++ looks like."""
    if rc is not None and (rc & 0xFFFFFFFF) == _EXIT_DLL_NOT_FOUND:
        return ("a library it needs is missing on this PC, most often the Microsoft Visual "
                f"C++ Redistributable (x64); to install it: {_VCREDIST_COMMAND}")
    return f"exit code {rc}"


def _program_answers(want):
    """{key: (its answer or None, why not)} of [(key, first word, file,
    arguments)], all asked at the same time (ExifTool alone takes 0.3 s)."""
    live, out = [], {}
    for key, name, exe, args in want:
        f = tempfile.TemporaryFile()
        try:
            with _no_error_window():
                p = _REAL_POPEN([name, *args], executable=exe, stdin=_VERSION_STDIN,
                                stdout=f, stderr=_REAL_SUBPROCESS.STDOUT, **_OWN_CONSOLE)
        except (OSError, ValueError) as e:
            f.close()
            out[key] = (None, str(e))
            continue
        live.append((key, f, p))
    deadline = time.monotonic() + _PROGRAM_WAIT
    try:
        for key, f, p in live:
            try:
                rc = p.wait(max(0.1, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                out[key] = (None, f"no answer in {_PROGRAM_WAIT} s")
                continue
            f.seek(0)
            text = f.read().decode("utf-8", "replace")
            out[key] = (text, "") if rc == 0 else (None, _exit_code_text(rc))
    finally:
        for _key, f, p in live:
            if p.poll() is None:
                p.kill()
                p.wait()
            f.close()
    return out


def _version_in(unit, text):
    """The version a program of `unit` names in its answer, or None."""
    rx = {"libjxl": r"v?(\d+\.\d+\.\d+)", "exiftool": r"(\d+\.\d+)",
          "magick": r"ImageMagick\s+(\d+\.\d+\.\d+(?:-\d+)?)"}[unit]
    m = re.search(rx, text or "")
    return m.group(1) if m else None


def _path_without_chosen(environ=None):
    """(PATH, MAGICK_HOME) as they were before a choice was added."""
    environ = os.environ if environ is None else environ
    entries = environ.get("PATH", "").split(os.pathsep)
    for d in reversed(environ.get(_PROGRAMS_ADDED_ENV, "").split(os.pathsep)):
        if d and d in entries:          # its last one: the person's own stays in its place
            del entries[len(entries) - 1 - entries[::-1].index(d)]
    return (os.pathsep.join(entries),
            environ.get("MAGICK_HOME", environ.get(_PROGRAMS_MAGICK_HOME_ENV)))


def _forget_chosen() -> None:
    """This process as if nothing had been chosen (yet, or any more)."""
    if _PROGRAMS_ADDED_ENV in os.environ:
        path, home = _path_without_chosen()
        os.environ["PATH"] = path
        if home is not None:
            os.environ["MAGICK_HOME"] = home
        os.environ.pop(_PROGRAMS_ADDED_ENV, None)
    os.environ.pop(_PROGRAMS_MAGICK_HOME_ENV, None)
    if _CHOSEN:
        _tool_version.cache_clear()
    _CHOSEN.clear()
    _CHOICE.update(role=None, why=None, said=[], masters=None)


def _use_chosen_programs(folder, script, again=False):
    """Decide which programs this process runs, from the file beside `folder`
    or in the user folder: once per process, asked again only for another kind
    of script or with `again` (the wizard after its setup). Returns why the
    run may not start, or None. Called before anything is written."""
    stem = Path(script).stem
    role = {"jxl_tiff_encoder": "masters", "jxl_photo": "wizard"}.get(stem, "other")
    if _CHOICE["role"] == role and not again:
        return _CHOICE["why"]
    _forget_chosen()
    why = _choose_programs(folder, role)
    if why:
        _CHOSEN.clear()
        _tool_version.cache_clear()
        _CHOICE["masters"] = None
        why = f"{why} Nothing was started. To choose again: {_setup_command()}"
    _CHOICE.update(role=role, why=why)
    return why


def _choose_programs(folder, role):
    path = None
    try:
        path, raw = _read_programs_file(folder)
        data = _programs_data(raw)
    except (OSError, ValueError, RuntimeError) as e:
        where = path or os.environ.get(_PROGRAMS_ENV) or _PROGRAMS_FILE
        return (f"{where}, the file that says which programs jxl-photo runs, cannot be used "
                f"({e}).")
    use = {slot: _program_entry(data, _PROGRAM_SLOTS[slot], f) for slot, f in data["use"].items()}
    # The encoder makes the masters: it runs the masters' libjxl when there is
    # one, and never looks at the other. The wizard makes nothing: it looks at
    # both, for its menus. The other three never look at the masters' one.
    if role == "masters" and "masters" in use:
        use.pop("libjxl", None)
    elif role == "other":
        use.pop("masters", None)
    want, dirs, files = [], [], {}
    for slot, entry in use.items():
        unit, d = _PROGRAM_SLOTS[slot], entry["folder"]
        who = (f"{_PROGRAM_LABELS[unit]} {entry['version']}, chosen in jxl-photo"
               + (" for masters" if slot == "masters" else ""))
        if unit == "libjxl":
            vt = _libjxl_tuple(entry["version"])
            low = _LIBJXL_FOR_MASTERS if slot == "masters" else _LIBJXL_FOR_EVERYTHING
            if vt is None:
                return f"{who}: that is no version of libjxl."
            if vt < low:
                return (f"{who}, is too old: 0.11.2 is the oldest that can be used."
                        if vt < _LIBJXL_FOR_MASTERS else
                        f"{who} for everything, can be used for masters only (TIFF to JXL).")
        if os.pathsep in d:
            return f"{who}, lies in {d}: a folder with {os.pathsep!r} in its name cannot be used."
        found = _program_files(unit, d)
        missing = ([n for n in _PROGRAM_NAMES[unit] if n not in found] if unit == "libjxl"
                   else [] if found else [_PROGRAM_NAMES[unit][0]])
        if missing:
            return (f"{who}, is not in {d} any more ({', '.join(missing)} not found"
                    + ("" if os.path.isdir(d) else
                       "; a drive that is not connected looks the same") + ").")
        files[slot] = found
        for n in (_PROGRAM_NAMES[unit] if unit == "libjxl" else _PROGRAM_NAMES[unit][:1]):
            args = (("-h",) if n == "jxlinfo" else ("-ver",) if unit == "exiftool"
                    else ("--version",))
            want.append(((slot, n), n, found[n], args))
        if not (role == "wizard" and slot == "masters"):
            dirs.append(d)
    answers = _program_answers(want) if want else {}
    said = []
    for slot, entry in use.items():
        unit, d = _PROGRAM_SLOTS[slot], entry["folder"]
        label, masters = _PROGRAM_LABELS[unit], slot == "masters"
        mine = [(n, answers[s, n]) for (s, n), _w, _e, _a in want if s == slot]
        for n, (text, why) in mine:
            if text is None:
                return (f"{n} of the {label} {entry['version']} chosen in jxl-photo ({d}) does "
                        f"not run: {why}.")
        versions = {_version_in(unit, text) for n, (text, _why) in mine if n != "jxlinfo"}
        if unit == "libjxl" and versions != {entry["version"]}:
            return (f"{d} was chosen as libjxl {entry['version']}, and holds "
                    f"{' and '.join(sorted(str(v or '?') for v in versions))} now.")
        version = versions.pop()
        if version is None:
            return f"{files[slot][_PROGRAM_NAMES[unit][0]]} runs but names no version."
        said.append((label, version, d, masters,
                     "" if version == entry["version"] else entry["version"]))
        if role == "wizard" and masters:
            _CHOICE["masters"] = files[slot]["cjxl"]
            continue
        _CHOSEN.update(files[slot])
        if unit == "libjxl":
            # Asked just now: not once more by the first who needs it.
            for n in ("cjxl", "djxl"):
                _tool_version._found[n] = _libjxl_tuple(version)
    _CHOICE["said"] = said
    if dirs:
        added = os.pathsep.join(dirs)
        os.environ[_PROGRAMS_ADDED_ENV] = added
        os.environ["PATH"] = os.pathsep.join(filter(None, (os.environ.get("PATH"), added)))
    if "magick" in _CHOSEN and "MAGICK_HOME" in os.environ:
        # A magick reads the settings of the folder it names as well, before
        # its own; a portable one finds its own files.
        os.environ[_PROGRAMS_MAGICK_HOME_ENV] = os.environ.pop("MAGICK_HOME")
    return None


def _chosen_exe(cmd) -> dict:
    """{"executable": the chosen file} for a command whose program was
    chosen, else {}. The command keeps its first word, which the messages and
    _own_group_for read."""
    if not _CHOSEN or not cmd:
        return {}
    first = str(cmd[0])
    if first == _CHOICE["masters"]:
        return {}
    exe = _CHOSEN.get(os.path.splitext(os.path.basename(first))[0].lower())
    return {"executable": exe} if exe else {}


def _start_tool(cmd, **kw):
    """subprocess.Popen of a tool: the chosen copy when one was chosen. A
    chosen copy that cannot be started any more (its folder went away during
    the run) is that file's error, with the program's path in it."""
    chosen = _chosen_exe(cmd)
    try:
        return subprocess.Popen(cmd, **kw, **chosen)
    except OSError as e:
        if not chosen or e.filename:
            raise
        raise type(e)(e.errno, f"{e.strerror}: the program chosen in jxl-photo",
                      chosen["executable"], getattr(e, "winerror", None)) from None


def _log_programs(g) -> None:
    """Which copy runs, and why: a chosen one on the console too, the PATH's
    in the log file only."""
    for label, version, folder, masters, other in _CHOICE["said"]:
        text = (f"Program: {label} {version}, chosen in jxl-photo"
                f"{' for masters' if masters else ''}: {folder}")
        if other:
            g.logger.warning(f"{text} (it was {other} when it was chosen)")
        else:
            g.logger.info(text)
    for name in ("cjxl", "exiftool", "magick"):
        if name not in _CHOSEN:
            g.logger.debug(f"Program: {name} from the PATH: {shutil.which(name) or 'not found'}")


# === Settings overlay ===


def _apply_settings_overlay(g, namespace: dict, module: str, specs: dict,
                            derived: dict) -> dict:
    """Apply `module`'s section of the overlay file to `namespace` (this
    script's globals(), right after the settings block): only the names in
    `specs`, each checked by _overlay_value. A `derived` setting
    ({"EXIFTOOL_TIMEOUT": "CJXL_TIMEOUT"}) follows its source when the
    overlay changes the source and the script had it equal. Returns
    {"path", "applied", "warnings"} for _log_settings_overlay, plus "script":
    the values the namespace held before (the script's own), from which the
    wizard applies the file again after its menu S changed it
    (_refresh_child_overlays, rc6 D5). Never raises: an overlay that cannot
    be read changes nothing."""
    result = {"path": None, "applied": [], "warnings": [],
              "script": {name: namespace[name] for name in specs if name in namespace}}
    try:
        result["path"] = g._settings_overlay_path()
        if ((os.environ.get(g._SETTINGS_OVERLAY_ENV) or "").strip()
                and not result["path"].is_file()):
            # #632: a mistyped JXLPHOTO_SETTINGS ran with the script's own
            # settings and not one line in the log.
            result["warnings"].append(
                f"{g._SETTINGS_OVERLAY_ENV} names a file that does not exist "
                f"({result['path']}); no setting changed")
            return result
        section = g._settings_overlay_section(result["path"], module)
    except Exception as e:
        result["warnings"].append(f"{result['path']}: not read ({e}); no setting changed")
        return result
    if not section:
        return result
    before = {name: namespace.get(name) for name in specs}
    for name, value in section.items():
        if name in g._OVERLAY_SAFETY_SETTINGS:
            result["warnings"].append(
                f"{name} is a safety setting: it is chosen per run (or in the "
                f"script itself), never by the overlay; ignored")
            continue
        spec = specs.get(name)
        if spec is None:
            result["warnings"].append(f"{name} is not a setting the overlay can "
                                      f"change in {module}; ignored")
            continue
        ok, checked = g._overlay_value(spec, value)
        if not ok:
            result["warnings"].append(f"{name} = {json.dumps(value)} is not "
                                      f"{checked}; the script's value is kept")
            continue
        namespace[name] = checked
        result["applied"].append(name)
    for name, source in derived.items():
        if (source in result["applied"] and name not in section
                and before.get(name) == before.get(source)):
            namespace[name] = namespace[source]
    return result


def _settings_overlay_path(g):
    """The overlay file to read (it may not exist), or None when
    JXLPHOTO_SETTINGS is set but empty. Same places as the wrapper's own
    config (ConfigManager._get_config_path): next to the scripts first."""
    env = os.environ.get(g._SETTINGS_OVERLAY_ENV)
    if env is not None:
        return Path(env) if env.strip() else None
    portable = Path(g.__file__).resolve().parent / g._SETTINGS_OVERLAY_FILE
    if portable.exists():
        return portable
    if os.name == "nt":
        home = Path(os.environ.get("USERPROFILE") or Path.home())
    else:
        home = Path.home()
    return home / g._SETTINGS_OVERLAY_FILE


# === Memory ===


def _available_memory_bytes(g):
    """(bytes, "commit"|"physical") the worker cap budgets from, per
    WORKER_MEMORY_LIMIT: the smaller of the two ("both"), or just one. A reading
    that fails is left out; (None, None) when nothing could be read. An unknown
    setting counts as "both", the stricter budget."""
    limit = g.WORKER_MEMORY_LIMIT if g.WORKER_MEMORY_LIMIT in g._MEMORY_LIMITS else "both"
    readings = []
    if limit in ("both", "commit"):
        readings.append((g._available_commit_bytes(), "commit"))
    if limit in ("both", "physical"):
        readings.append((g._available_physical_bytes(), "physical"))
    readings = [r for r in readings if r[0] is not None]
    if not readings:
        return None, None
    return min(readings, key=lambda r: r[0])


def _available_commit_bytes():
    """Memory the system can still commit, in bytes, or None if unknown.
    Windows: ullAvailPageFile (RAM + pagefile not yet committed — the limit
    WinError 1455 reports). Linux: MemAvailable."""
    try:
        if sys.platform == "win32":
            st = _windows_memory_status()
            return st[1] if st else None
        return _linux_mem_available()
    except Exception:
        return None


def _available_physical_bytes():
    """Physical RAM still available (free + standby cache), in bytes, or None
    if unknown. Windows: ullAvailPhys. Linux: MemAvailable (no commit limit by
    default there, so both readings are the same)."""
    try:
        if sys.platform == "win32":
            st = _windows_memory_status()
            return st[0] if st else None
        return _linux_mem_available()
    except Exception:
        return None


def _windows_memory_status():
    """GlobalMemoryStatusEx as (ullAvailPhys, ullAvailPageFile), or None."""
    import ctypes

    class _MemoryStatusEx(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

    st = _MemoryStatusEx()
    st.dwLength = ctypes.sizeof(_MemoryStatusEx)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
        return None
    return int(st.ullAvailPhys), int(st.ullAvailPageFile)


# === Explorer thumbnail box ===

# A small sRGB JPEG of the image in a box of the JXL container, for jxl-thumb
# (0.2.0+), which shows it in Windows Explorer instead of decoding the photo.
# The box is an ISO BMFF `uuid` box — the format's own way to carry a
# program's private data: decoders and editors that do not know it skip it
# (djxl, exiftool and this toolkit's box reorder keep it in place; exiftool's
# -tagsfromfile does not copy it, so a re-encode never inherits the source's).
# Not EXIF: a 768 px JPEG does not fit a JPEG's 64 KB EXIF segment, and
# djxl, which copies a JXL's EXIF into the JPEG it writes, then fails.
# Payload: the UUID, then b"jxlphoto-thumbnail:v1:<codestream bytes>:<FNV-1a
# 64 of its first 64 KiB>\n", then the JPEG. jxl-thumb shows it only while
# that fingerprint still names the file's codestream: a program that
# re-encodes the pixels and keeps the box would leave a stale one, ignored.
THUMB_BOX_MARKER = b"jxlphoto-thumbnail:v1:"

THUMB_BOX_UUID = bytes.fromhex("4e0b4016f51c473d9669bc35aebe3c16")


def _write_thumbnail_box(jxl_path, jpeg, fingerprint) -> None:
    """Rewrite `jxl_path` with its thumbnail box replaced: `jpeg` (bytes)
    goes in a fresh box right before the codestream, where a reader finds it
    without crossing the image data; None removes it. Every other box keeps
    its bytes and order. Through a temp file beside it and os.replace (of
    the same length when `jxl_path` is a temp itself: _box_temp_path)."""
    jxl_path = Path(jxl_path)
    tmp = _box_temp_path(jxl_path)
    try:
        with open(jxl_path, "rb") as f:
            end = f.seek(0, 2)
            if end >= 2:
                f.seek(0)
                if f.read(2) == b"\xff\x0a":
                    raise ValueError("a bare codestream has no container for the box")
            boxes = _jxl_boxes(f, end)
            if not boxes or boxes[-1][1] + boxes[-1][3] != end:
                raise ValueError("unreadable container")
            new_box = b""
            if jpeg is not None:
                payload = (THUMB_BOX_UUID + THUMB_BOX_MARKER
                           + fingerprint.encode("ascii") + b"\n" + jpeg)
                new_box = struct.pack(">I4s", 8 + len(payload), b"uuid") + payload
            with open(tmp, "wb") as out:
                placed = False
                for typ, pos, hdr, size in boxes:
                    if typ == b"uuid":
                        f.seek(pos + hdr)
                        if f.read(16) == THUMB_BOX_UUID:
                            continue              # the old thumbnail
                    if not placed and typ in (b"jxlc", b"jxlp"):
                        out.write(new_box)
                        placed = True
                    f.seek(pos)
                    left = size
                    while left:
                        chunk = f.read(min(left, 1 << 22))
                        if not chunk:
                            raise OSError("short read")
                        out.write(chunk)
                        left -= len(chunk)
                if not placed:
                    out.write(new_box)
        os.replace(str(tmp), str(jxl_path))
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def _thumbnail_box_fingerprint(jxl_path):
    """The fingerprint recorded in the file's thumbnail box, '' when it has
    none, None when the file cannot be read."""
    try:
        with open(jxl_path, "rb") as f:
            end = f.seek(0, 2)
            for typ, pos, hdr, size in _jxl_boxes(f, end):
                if typ == b"uuid" and size - hdr >= 16 + len(THUMB_BOX_MARKER):
                    f.seek(pos + hdr)
                    head = f.read(min(size - hdr, 16 + len(THUMB_BOX_MARKER) + 64))
                    if (head[:16] == THUMB_BOX_UUID
                            and head[16:16 + len(THUMB_BOX_MARKER)] == THUMB_BOX_MARKER):
                        rest = head[16 + len(THUMB_BOX_MARKER):]
                        return rest.split(b"\n", 1)[0].decode("ascii", "replace")
    except (OSError, struct.error):
        return None
    return ""


# The raw ImageMagick format for each PAM tuple type (and its DEPTH). magick
# copies an image it reads from stdin to a temp file before decoding it when
# the format has a header — PAM, PNG and MIFF alike, whatever -limit says
# (measured: 260 MB written for a 45 MP page, 2026-11-14) — and reads raw
# samples as they come.
_PAM_RAW_FORMATS = {(b"GRAYSCALE", 1): "gray", (b"GRAYSCALE_ALPHA", 2): "graya",
                    (b"RGB", 3): "rgb", (b"RGB_ALPHA", 4): "rgba"}


def _pam_header(data):
    """(width, height, depth, maxval, tupltype, payload start) of the one
    8- or 16-bit PAM image in `data` (djxl's output), or None when it is not
    exactly that: not a P7 header followed by exactly its payload (a second
    frame, a short read), a MAXVAL other than 255 or 65535 (a 12-bit 4095
    read as the full range comes out sixteen times too dark), more than one
    TUPLTYPE line. The callers then take the route through a file, as
    before #671."""
    view = memoryview(data)
    head = bytes(view[:1024])
    end = head.find(b"\nENDHDR\n")
    if not head.startswith(b"P7\n") or end < 0:
        return None
    fields, tupltypes = {}, []
    for line in head[3:end].split(b"\n"):
        line = line.strip()
        if not line or line.startswith(b"#"):
            continue
        key, _, value = line.partition(b" ")
        if key == b"TUPLTYPE":
            tupltypes.append(value.strip())
        else:
            fields[key] = value.strip()
    try:
        w, h = int(fields[b"WIDTH"]), int(fields[b"HEIGHT"])
        depth, maxval = int(fields[b"DEPTH"]), int(fields[b"MAXVAL"])
    except (KeyError, ValueError):
        return None
    if len(tupltypes) != 1 or maxval not in (255, 65535) or w <= 0 or h <= 0 or depth <= 0:
        return None
    start = end + len(b"\nENDHDR\n")
    if len(view) - start != w * h * depth * (1 if maxval == 255 else 2):
        return None
    return w, h, depth, maxval, tupltypes[0], start


def _pam_raw_input(data):
    """(magick input arguments, pixel bytes) for the one PAM image in `data`
    (djxl's output), or None when raw samples cannot carry it exactly
    (_pam_header's cases, or a tuple type with no raw format). The caller
    then hands magick the PAM itself, as before #671.

    The settings of the raw read are reset right after it (+size +depth
    +endian): -depth 16 stays in force otherwise and the JPEG came out with
    other bytes. With the reset, the JPEG is byte for byte the one made from
    the PAM file."""
    head = _pam_header(data)
    if head is None:
        return None
    w, h, depth, maxval, tupltype, start = head
    fmt = _PAM_RAW_FORMATS.get((tupltype, depth))
    if fmt is None:
        return None
    return (["-size", f"{w}x{h}", "-depth", "8" if maxval == 255 else "16", "-endian", "MSB",
             f"{fmt}:-", "+size", "+depth", "+endian"], memoryview(data)[start:])


def _pam_array(data):
    """The one PAM image in `data` as the array imagecodecs.png_decode gives
    for the PNG djxl writes of the same file — (H, W) for one channel, else
    (H, W, C); uint8 for MAXVAL 255, native uint16 for 65535; a writable copy
    — or None for what _pam_header refuses (the caller decodes to a PNG, as
    before #673)."""
    head = _pam_header(data)
    if head is None:
        return None
    w, h, depth, maxval, _tupltype, start = head
    import numpy as np
    a = np.frombuffer(data, dtype=np.uint8 if maxval == 255 else ">u2",
                      count=w * h * depth, offset=start)
    a = a.astype(np.uint8 if maxval == 255 else np.uint16)   # native, writable
    return a.reshape(h, w) if depth == 1 else a.reshape(h, w, depth)


# Rows filtered and compressed at a time by make_png_bytes (#569).
_PNG_BLOCK_ROWS = 256
# cjxl refuses a PNG with an IDAT chunk of 1 GiB or more ("Getting pixel data
# failed"): 16-bit RGB from some 178 megapixels on. What reaches that is
# written as several chunks, which every PNG reader takes for one stream.
_PNG_IDAT_LIMIT = 1 << 30


def make_png_bytes(img, icc_bytes=None):
    """Encodes a 16-bit numpy array as PNG in memory (pure Python, no temp file)."""
    import numpy as np

    if img.dtype.kind == 'f':
        raise ValueError(f"Unsupported TIFF dtype: {img.dtype}. Float TIFFs are not supported by make_png_bytes.")
    if img.dtype not in (np.uint8, np.uint16):
        raise ValueError(f"Unsupported TIFF dtype: {img.dtype}. Expected uint8 or uint16.")

    if img.ndim == 2:
        img = img[:, :, np.newaxis]
    if img.ndim != 3:
        raise ValueError(f"Unsupported image shape: {img.shape}. Expected 2D or 3D array.")

    h, w, c = img.shape
    if c == 1:
        color_type = 0
    elif c == 2:
        color_type = 4  # gray + alpha (LA)
    elif c == 3:
        color_type = 2
    elif c == 4:
        color_type = 6
    else:
        raise ValueError(f"Unsupported channel count: {c}. Expected 1, 2 (LA), 3, or 4.")

    def chunk(name, data):
        p = name + data
        return struct.pack(">I", len(data)) + p + struct.pack(">I", zlib.crc32(p) & 0xFFFFFFFF)

    # Write PNG at the input bit depth. The main encode path passes uint16 data;
    # the cautious ICC test passes uint8 data and needs a true 8-bit PNG to test
    # the 8-bit path.
    bit_depth = 8 if img.dtype == np.uint8 else 16

    # Streamed (#569): rows go through ONE zlib stream block by block, so
    # neither the big-endian copy of the image nor the raw filtered buffer
    # ever exists whole, and the file is assembled with a single join. The
    # bytes are identical to zlib.compress(raw, 0) over the whole buffer —
    # 45 MP used to cost ~1-1.4 GB of transient Python memory per worker.
    # One compress() call per block, the filter byte (0) and the big-endian
    # samples laid out by numpy: a Python loop per row held the GIL and made
    # four parallel workers 2.5x slower than one (measured on 45 MP).
    # Level 0 (stored), not 1: the PNG only carries the pixels to cjxl, and
    # 16-bit photo data barely compresses (5.93 vs 6.00 bytes per pixel on a
    # 43 MP Z8 export) while level 1 cost 6.55 s of Python per file against
    # 0.40 s; peak memory 11.97 vs 12.12 B/px, inside _PYTHON_BYTES_PER_PIXEL
    # (a page of 4 channels peaks higher: _python_bytes_per_pixel)
    # (refactor B2, measured 2026-11-13).
    comp = zlib.compressobj(0)
    idat = []
    row_bytes = w * c * (2 if bit_depth == 16 else 1)
    for y in range(0, h, _PNG_BLOCK_ROWS):
        block = img[y:y + _PNG_BLOCK_ROWS]
        n = block.shape[0]
        filtered = np.empty((n, row_bytes + 1), dtype=np.uint8)
        filtered[:, 0] = 0
        samples = block.astype(">u2") if bit_depth == 16 else block
        filtered[:, 1:] = np.ascontiguousarray(samples).reshape(n, -1).view(np.uint8)
        piece = comp.compress(filtered)
        if piece:
            idat.append(piece)
    idat.append(comp.flush())
    idat_len = sum(len(p) for p in idat)
    idat_crc = zlib.crc32(b"IDAT")
    for piece in idat:
        idat_crc = zlib.crc32(piece, idat_crc)

    parts = [b"\x89PNG\r\n\x1a\n",
             chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, bit_depth, color_type, 0, 0, 0))]
    if icc_bytes:
        parts.append(chunk(b"iCCP", b"ICC Profile\x00\x00" + zlib.compress(icc_bytes)))
    if idat_len < _PNG_IDAT_LIMIT:
        parts.append(struct.pack(">I", idat_len) + b"IDAT")
        parts.extend(idat)
        parts.append(struct.pack(">I", idat_crc & 0xFFFFFFFF))
    else:
        step = max(1, _PNG_IDAT_LIMIT // 4)
        for piece in idat:
            for at in range(0, len(piece), step):
                parts.append(chunk(b"IDAT", piece[at:at + step]))
    parts.append(chunk(b"IEND", b""))
    return b"".join(parts)


# ── Matrix/shaper colour conversion (plan 261120 srgb-fast) ──────────────────
# The recompressor's --output-icc conversion without ImageMagick, for two RGB
# display profiles made of a 3x3 matrix and analytic tone curves (Pillow's
# sRGB, the toolkit's AdobeRGB, ProPhoto/Elle working spaces). The math is
# littleCMS's for such a pair -- what ImageMagick runs for
# `-intent Relative -black-point-compensation` -- each curve evaluated as
# cmsgamma.c does. Measured 2026-11-20 against ImageMagick 7.1.2 Q16-HDRI on
# real masters: never more than 1 apart in 65535. Anything this code does not
# reproduce returns None and the caller keeps ImageMagick: a table curve, a
# LUT tag, another curve form, a curve that does not start at black
# (black-point compensation would move it). Never widen what is accepted
# without the same proof against ImageMagick.

_ICC_LUT_TAGS = frozenset(("A2B0", "A2B1", "A2B2", "B2A0", "B2A1", "B2A2",
                           "D2B0", "D2B1", "D2B2", "D2B3",
                           "B2D0", "B2D1", "B2D2", "B2D3"))

# Pixels converted at a time by _convert_matrix_shaper (measured with 24
# threads converting at once: smaller chunks made them wait on the GIL,
# larger ones missed the CPU cache).
_CONVERT_CHUNK_PIXELS = 65536

# The target curve is read from a table of 2**_INVERSE_TABLE_BITS entries
# indexed by sqrt(linear): pow() per sample cost ~4x the CPU and made the
# workers wait on each other (plan 261120 srgb-fast, measured).
_INVERSE_TABLE_BITS = 20


def _icc_tag_table(icc: bytes):
    """{signature: tag bytes} of an ICC profile, or None when the tag table
    or a tag does not fit inside it."""
    if len(icc) < 132:
        return None
    count = struct.unpack(">I", icc[128:132])[0]
    if count > 1000 or 132 + 12 * count > len(icc):
        return None
    tags = {}
    for i in range(count):
        sig, off, size = struct.unpack(">4sII", icc[132 + 12 * i:144 + 12 * i])
        if size < 8 or off + size > len(icc):
            return None
        tags[sig.decode("latin-1")] = icc[off:off + size]
    return tags


def _icc_s15(raw: bytes) -> float:
    return struct.unpack(">i", raw)[0] / 65536.0


def _icc_analytic_curve(tag: bytes):
    """(littleCMS curve type, parameters) of a tone-curve tag this code
    reproduces, or None. A curv with no entry is the identity and with one
    entry a gamma (u8Fixed8): littleCMS type 1. A para of ICC function type 0
    is a gamma (type 1), of type 3 the sRGB form (type 4: (aX+b)^g for X >= d,
    cX below). Tables and the other para forms: None."""
    kind = tag[:4]
    if kind == b"curv" and len(tag) >= 12:
        n = struct.unpack(">I", tag[8:12])[0]
        if n == 0:
            return 1, (1.0,)
        if n == 1 and len(tag) >= 14:
            return 1, (struct.unpack(">H", tag[12:14])[0] / 256.0,)
        return None
    if kind == b"para" and len(tag) >= 12:
        ftype = struct.unpack(">H", tag[8:10])[0]
        count = {0: 1, 3: 5}.get(ftype)
        if count is None or len(tag) < 12 + 4 * count:
            return None
        params = tuple(_icc_s15(tag[12 + 4 * i:16 + 4 * i]) for i in range(count))
        return (1 if ftype == 0 else 4), params
    return None


def _lcms_curve_forward(kind, p, x):
    """A tone curve from encoded to linear, as cmsgamma.c evaluates its
    types 1 and 4 (x: a float array in [0, 1])."""
    import numpy as np
    if kind == 1:
        return np.power(x, p[0])
    e = p[1] * x + p[2]
    return np.where(x >= p[4], np.power(np.maximum(e, 0.0), p[0]), x * p[3])


def _lcms_curve_inverse(kind, p, y):
    """The inverse of _lcms_curve_forward, as cmsgamma.c evaluates its types
    -1 and -4 (y: a float array already clipped to [0, 1])."""
    import numpy as np
    if kind == 1:
        return np.power(y, 1.0 / p[0])
    e = p[1] * p[4] + p[2]
    disc = 0.0 if e < 0 else e ** p[0]
    return np.where(y >= disc, (np.power(y, 1.0 / p[0]) - p[2]) / p[1], y / p[3])


def _matrix_shaper_profile(icc: bytes):
    """(RGB->XYZ matrix, three (kind, params) curves) of an RGB display
    profile made of colorants and analytic tone curves only, or None (see the
    block comment above). Never raises."""
    import numpy as np
    try:
        if (len(icc) < 132 or icc[36:40] != b"acsp" or icc[16:20] != b"RGB "
                or icc[20:24] != b"XYZ "):
            return None
        tags = _icc_tag_table(icc)
        if tags is None or _ICC_LUT_TAGS & set(tags):
            return None
        cols = []
        for sig in ("rXYZ", "gXYZ", "bXYZ"):
            tag = tags.get(sig)
            if tag is None or tag[:4] != b"XYZ " or len(tag) < 20:
                return None
            cols.append([_icc_s15(tag[8 + 4 * i:12 + 4 * i]) for i in range(3)])
        curves = []
        for sig in ("rTRC", "gTRC", "bTRC"):
            tag = tags.get(sig)
            curve = _icc_analytic_curve(tag) if tag is not None else None
            if curve is None:
                return None
            kind, p = curve
            if not np.isfinite(p).all() or p[0] <= 0:
                return None
            if kind == 4 and (p[1] <= 0 or p[3] <= 0 or p[4] < 0):
                return None
            if float(_lcms_curve_forward(kind, p, np.zeros(1))[0]) != 0.0:
                return None
            curves.append(curve)
        matrix = np.array(cols, dtype=np.float64).T
        if not np.isfinite(matrix).all() or abs(np.linalg.det(matrix)) < 1e-6:
            return None
        return matrix, curves
    except (struct.error, ValueError, IndexError, OverflowError, ZeroDivisionError):
        return None


def _lcms_inverse_table(kind, p):
    """The target curve as a uint16 table: entry i is the 16-bit level of the
    linear value (i / (N - 1))**2, N = 2**_INVERSE_TABLE_BITS, rounded half up
    like ImageMagick's 16-bit export. Read at int(sqrt(linear) * (N - 1) + 0.5)
    (_convert_matrix_shaper): measured on real masters, never more than 1 apart
    from ImageMagick's own result."""
    import numpy as np
    n = 1 << _INVERSE_TABLE_BITS
    s = np.arange(n, dtype=np.float64) / (n - 1)
    x = _lcms_curve_inverse(kind, p, s * s)
    return np.clip(np.floor(x * 65535.0 + 0.5), 0, 65535).astype(np.uint16)


def _matrix_shaper_transform(src_icc: bytes, dst_icc: bytes):
    """What _convert_matrix_shaper needs to take 16-bit samples from the
    profile src_icc into dst_icc -- (float32 matrix already multiplied by the
    square of the target tables' index scale, float32 tables of the source
    curves, uint16 tables of the target curves) -- or None when either profile
    is not one _matrix_shaper_profile accepts. A curve shared by the three
    channels is tabulated once. Build it once per run and share it (the
    recompressor's _colour_transform): ~2.3 MB of tables that every worker
    reads, which must stay in the CPU cache."""
    import numpy as np
    src, dst = _matrix_shaper_profile(src_icc), _matrix_shaper_profile(dst_icc)
    if src is None or dst is None:
        return None
    top = float((1 << _INVERSE_TABLE_BITS) - 1)
    matrix = (np.linalg.inv(dst[0]) @ src[0] * (top * top)).astype(np.float32)
    x = np.arange(65536, dtype=np.float64) / 65535.0
    forward, inverse = {}, {}
    for curve in src[1]:
        if curve not in forward:
            forward[curve] = _lcms_curve_forward(curve[0], curve[1], x).astype(np.float32)
    for curve in dst[1]:
        if curve not in inverse:
            inverse[curve] = _lcms_inverse_table(curve[0], curve[1])
    return (matrix, [forward[c] for c in src[1]], [inverse[c] for c in dst[1]])


def _convert_matrix_shaper(pixels, width: int, height: int, channels: int, transform):
    """The image (height, width, channels) uint16 of `pixels` -- big-endian
    16-bit samples of RGB or RGBA, as in a PAM payload -- converted with
    `transform` (_matrix_shaper_transform). A 4th channel (alpha) is copied.
    Each colour channel: source table, matrix, clipped, square root (the
    matrix carries the table's scale), target table. In chunks of
    _CONVERT_CHUNK_PIXELS with every buffer allocated once: each step is one
    numpy call that releases the GIL."""
    import numpy as np
    matrix, forward, inverse = transform
    top = float((1 << _INVERSE_TABLE_BITS) - 1)
    limit = np.float32(top * top)
    half = np.float32(0.5)
    count = width * height
    chunk = _CONVERT_CHUNK_PIXELS
    src = np.frombuffer(pixels, dtype=">u2", count=count * channels).reshape(count, channels)
    out = np.empty((count, channels), dtype=np.uint16)
    block = np.empty((chunk, channels), dtype=np.uint16)
    lin = [np.empty(chunk, dtype=np.float32) for _ in range(3)]
    acc = np.empty(chunk, dtype=np.float32)
    tmp = np.empty(chunk, dtype=np.float32)
    idx = np.empty(chunk, dtype=np.int32)
    res = np.empty(chunk, dtype=np.uint16)
    for start in range(0, count, chunk):
        n = min(count, start + chunk) - start
        b = block[:n]
        np.copyto(b, src[start:start + n])
        for i in range(3):
            np.take(forward[i], b[:, i], out=lin[i][:n], mode="clip")
        for i in range(3):
            a, t = acc[:n], tmp[:n]
            np.multiply(lin[0][:n], matrix[i, 0], out=a)
            np.multiply(lin[1][:n], matrix[i, 1], out=t)
            a += t
            np.multiply(lin[2][:n], matrix[i, 2], out=t)
            a += t
            np.clip(a, 0.0, limit, out=a)
            np.sqrt(a, out=a)
            a += half
            np.copyto(idx[:n], a, casting="unsafe")
            np.take(inverse[i], idx[:n], out=res[:n], mode="clip")
            out[start:start + n, i] = res[:n]
        if channels == 4:
            out[start:start + n, 3] = b[:, 3]
    return out.reshape(height, width, channels)


_EXTRASAMPLES_TOKEN = "jxlphoto-extrasamples:"
_MPG_TOKEN = "jxlphoto-mpg:"
_PAGES_TOKEN = "jxlphoto-pages:"


def _split_page_tokens(tokens) -> bool:
    """Do these dc:Relation tokens say the JXL is one page of a split
    multi-page TIFF — a jxlphoto-mpg group id, or jxlphoto-pages above 1?
    The decision #5 of the owner's audit: a 16-bit PNG of one page is not the
    TIFF's archive (only the decoder puts the pages back together). An
    unreadable count is not "one page" (True). Pure."""
    for token in tokens or []:
        token = str(token).strip()
        if token.startswith(_MPG_TOKEN):
            return True
        if token.startswith(_PAGES_TOKEN):
            try:
                if int(token[len(_PAGES_TOKEN):]) > 1:
                    return True
            except ValueError:
                return True
    return False


def _extrasamples_not_alpha(tokens) -> bool:
    """Do these dc:Relation tokens carry a jxlphoto-extrasamples marker that
    says the extra channel is NOT alpha (TIFF ExtraSamples 0, unspecified: a
    scanner's IR)? JPEG XL stores such a channel as alpha and keeps no other
    role for it (#695, #700). No marker: False (treated as alpha)."""
    for token in tokens or []:
        token = str(token).strip()
        if token.startswith(_EXTRASAMPLES_TOKEN):
            values = [v.strip() for v in token[len(_EXTRASAMPLES_TOKEN):].split(",")]
            return "0" in values
    return False


def _extra_channel_is_not_alpha(g, path) -> bool:
    """_extrasamples_not_alpha of this file's dc:Relation (one exiftool read).
    False when it cannot be read: the channel is then treated as alpha, as
    before."""
    try:
        r = g._run_exiftool_argfile(["-j", "-XMP-dc:Relation", str(path)],
                                    timeout=g.EXIFTOOL_TIMEOUT)
        entry = (json.loads(r.stdout or "[]") or [{}])[0]
    except Exception:
        return False
    rel = entry.get("Relation")
    return _extrasamples_not_alpha(rel if isinstance(rel, list) else [rel] if rel else [])


def _make_explorer_thumbnail(g, jxl_path, tmp_dir, marker_source=None):
    """An EXPLORER_THUMBNAIL_SIZE px sRGB JPEG of the file (bytes), or None
    with a warning: a thumbnail is never worth failing an archive file.
    djxl decodes WITHOUT a target colour space — asked for one it converts a
    lossless file too while --icc_out still names the original profile (a
    double conversion). Left alone, --icc_out names exactly what the pixels
    are in (the file's own profile, or linear sRGB for a lossy ICC blob) and
    ImageMagick converts from it to sRGB, after the resize.

    The full-size decode never touches the disk (#671): djxl writes the PAM
    to stdout, read into memory (_run_to_memory), and magick reads its
    samples raw from stdin (_pam_raw_input). magick starts only once djxl has
    exited: djxl writes the --icc_out profile AFTER the image, and the
    command names the profile only when it exists. A PAM the raw read cannot
    carry still goes through thumb.pam, the route before #671.

    Pixels decoded in the file's own space (--icc_out == --orig_icc_out) are
    in the profile the master carries in XMP (jxlphoto-iccprofile), when it
    has one that fits their channels: a master whose encode left the profile
    out of the codestream (the encoder's and the recompressor's 'skip') has
    its pixels tagged sRGB there, and its thumbnail came out in the wrong
    colours (rc6, Fable's second sweep D12; the transcoder's direct decode
    relabels the same way, _relabel_with_carried_icc, #568)."""
    tmp_dir = Path(tmp_dir)
    pam, icc = tmp_dir / "thumb.pam", tmp_dir / "thumb_src.icc"
    carried = tmp_dir / "thumb_carried.icc"
    # The encoder's page check of the same file (its _KEPT_DECODE, asked for
    # while --verify-roundtrip checks every page): this decode is kept for it,
    # with the original profile too, so the page is decoded once.
    keep = _script_get(g, "_KEPT_DECODE")
    keep = keep if keep is not None and getattr(keep, "wanted", False) else None
    orig = tmp_dir / "thumb_orig.icc"
    try:
        if shutil.which("djxl") is None or shutil.which("magick") is None:
            raise RuntimeError("needs djxl and ImageMagick (magick) on PATH")
        r = g._run_to_memory(["djxl", str(jxl_path), "-", "--output_format=pam",
                              f"--icc_out={icc}", f"--orig_icc_out={orig}"],
                             g.CJXL_TIMEOUT)
        if r.returncode != 0 or not r.stdout:
            raise RuntimeError(f"djxl: {g._stderr_tail(r.stderr)}")
        if keep is not None:
            keep.kept = (_codestream_digest(jxl_path), r.stdout, icc, orig)
        raw = g._pam_raw_input(r.stdout)
        if raw is None:
            pam.write_bytes(r.stdout)
            source, pixels = [str(pam)], None
        else:
            source, pixels = raw
        # #700: a 4th (or 2nd) channel that is NOT alpha — a scanner's IR,
        # stored as alpha by JPEG XL — must not be composited: the thumbnail
        # of an RGB+IR scan came out mixed with white. Read only for an image
        # with such a channel (its jxlphoto-extrasamples marker), from
        # `marker_source` when the file has no metadata yet (the encoder's
        # one-pass assembly: the stub holds it).
        _head = _pam_header(r.stdout)
        drop_alpha = (_head is not None and _head[2] in (2, 4)
                      and _extra_channel_is_not_alpha(g, marker_source or jxl_path))
        src_icc = icc
        if _head is not None and _decoded_in_original_space(icc, orig) is True:
            prof = _carried_profile_of(g, marker_source or jxl_path, grey=_head[2] in (1, 2))
            if prof:
                carried.write_bytes(prof)
                src_icc = carried
        return _thumbnail_jpeg(g, source, pixels, src_icc, drop_alpha, tmp_dir)
    except Exception as e:
        g.logger.warning(f"  >Explorer thumbnail skipped ({e}) | {Path(jxl_path).name}")
        return None
    finally:
        for _f in (pam, carried):
            try:
                _f.unlink()
            except OSError:
                pass


def _carried_profile_of(g, path, grey):
    """The ICC profile the file carries in XMP (_carried_icc: the
    jxlphoto-iccprofile token, else a v2.18.x CreatorTool blob) when it fits
    pixels of that kind (a GRAY profile for grey ones, an RGB one otherwise),
    else None — also when the metadata cannot be read: the thumbnail then
    keeps djxl's own profile, as before."""
    try:
        prof = _carried_icc(*_read_creator_and_relation(g, path))
    except Exception:
        return None
    if not prof or len(prof) < 20 or prof[16:20] != (b"GRAY" if grey else b"RGB "):
        return None
    return prof


def _thumbnail_jpeg(g, source, pixels, icc, drop_alpha, tmp_dir) -> bytes:
    """The thumbnail JPEG ImageMagick makes of `source` (its input arguments;
    `pixels` its stdin): an extra channel that is not alpha dropped (#700),
    resized to EXPLORER_THUMBNAIL_SIZE, the profile in the file `icc` (None,
    absent or empty: none) assigned and converted to sRGB, flattened on
    white. The one command of both routes: the finished file decoded
    (_make_explorer_thumbnail) and the pixels a script holds
    (_thumbnail_from_array). Raises when it fails."""
    tmp_dir = Path(tmp_dir)
    jpg, srgb = tmp_dir / "thumb.jpg", tmp_dir / "thumb_srgb.icc"
    from PIL import ImageCms
    srgb.write_bytes(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    size = int(g.EXPLORER_THUMBNAIL_SIZE)
    cmd = (["magick", *source] + (["-alpha", "off"] if drop_alpha else [])
           + ["-resize", f"{size}x{size}>"])
    if icc is not None and icc.exists() and icc.stat().st_size:
        cmd += ["-profile", str(icc)]
    cmd += ["-profile", str(srgb), "-background", "white", "-flatten", "-strip",
            "-quality", "85", "-sampling-factor", "2x2", "-interlace", "none",
            "jpeg:" + g._magick_out_path(jpg)]
    try:
        r = g._run_captured(cmd, g.CJXL_TIMEOUT, input=pixels)
        if r.returncode != 0 or not jpg.exists():
            raise RuntimeError(f"magick: {g._stderr_tail(r.stderr)}")
        return jpg.read_bytes()
    finally:
        try:
            jpg.unlink()
        except OSError:
            pass


def _array_raw_input(img):
    """(magick input arguments, pixel bytes) of an (H, W) or (H, W, C)
    uint8/uint16 array a script holds (C 1-4: gray, gray+alpha, RGB, RGBA) —
    the raw read _pam_raw_input makes of djxl's PAM, in the array's own byte
    order, without a copy of a contiguous array. None for anything else."""
    import numpy as np
    if img.ndim == 2:
        (h, w), c = img.shape, 1
    elif img.ndim == 3:
        h, w, c = img.shape
    else:
        return None
    fmt = {1: "gray", 2: "graya", 3: "rgb", 4: "rgba"}.get(c)
    if fmt is None or img.dtype not in (np.uint8, np.uint16) or not h or not w:
        return None
    a = np.ascontiguousarray(img)
    order = a.dtype.byteorder
    little = order == "<" or (order in ("=", "|") and sys.byteorder == "little")
    return (["-size", f"{w}x{h}", "-depth", "8" if a.dtype == np.uint8 else "16",
             "-endian", "LSB" if little else "MSB", f"{fmt}:-",
             "+size", "+depth", "+endian"], memoryview(a).cast("B"))


def _thumbnail_from_array(g, img, icc_bytes, tmp_dir, name, extra_is_alpha=True):
    """The Explorer thumbnail (JPEG bytes) of pixels the script already
    holds — the encoder's TIFF page, before cjxl — in the profile
    `icc_bytes` (None: taken as sRGB) — instead of a decode of the finished
    file (Fable's sweep V2, approved 2026-11-22: djxl decoded the whole new
    master again only to make 768 px). `extra_is_alpha`: False for a 2nd/4th
    channel that is not alpha (a scanner's IR, #700). None (logged) when it
    cannot be made: the caller makes it from the file, as before."""
    tmp_dir = Path(tmp_dir)
    icc = tmp_dir / "thumb_page.icc"
    try:
        if shutil.which("magick") is None:
            raise RuntimeError("needs ImageMagick (magick) on PATH")
        raw = _array_raw_input(img)
        if raw is None:
            raise RuntimeError(f"no raw form for an array {getattr(img, 'shape', '?')} "
                               f"{getattr(img, 'dtype', '?')}")
        channels = 1 if img.ndim == 2 else img.shape[2]
        if icc_bytes:
            icc.write_bytes(bytes(icc_bytes))
        return _thumbnail_jpeg(g, raw[0], raw[1], icc if icc_bytes else None,
                               channels in (2, 4) and not extra_is_alpha, tmp_dir)
    except Exception as e:
        g.logger.debug(f"  >Explorer thumbnail from the image in memory not made ({e}): "
                       f"made from the file | {name}")
        return None
    finally:
        try:
            icc.unlink()
        except OSError:
            pass


def _add_explorer_thumbnail(g, jxl_path, tmp_dir, jpeg=None) -> str:
    """Make the thumbnail of a finished output and put it in its box.
    Returns "written", "small" (not worth it: the image is no larger than the
    thumbnail, or the thumbnail would be more than EXPLORER_THUMBNAIL_MAX_SHARE
    of the file — such a file decodes fast anyway) or "failed" (warned).
    `jpeg`: the thumbnail already made from the image in memory (V2), else
    it is made from the file. The fingerprint is re-read afterwards: the box
    rewrite copies the codestream byte for byte, and a thumbnail must never
    name the wrong pixels."""
    fp = g._codestream_fingerprint(jxl_path)
    if fp is None:
        g.logger.warning(f"  >Explorer thumbnail skipped (not a JPEG XL container) "
                       f"| {Path(jxl_path).name}")
        return "failed"
    if jpeg is None:
        jpeg = g._make_explorer_thumbnail(jxl_path, tmp_dir)
    if jpeg is None:
        return "failed"
    import io
    from PIL import Image
    with Image.open(io.BytesIO(jpeg)) as im:
        long_side = max(im.size)
    if (long_side < int(g.EXPLORER_THUMBNAIL_SIZE)
            or len(jpeg) > float(g.EXPLORER_THUMBNAIL_MAX_SHARE) * Path(jxl_path).stat().st_size):
        return "small"
    g._write_thumbnail_box(jxl_path, jpeg, fp)
    if g._codestream_fingerprint(jxl_path) != fp or g._thumbnail_box_fingerprint(jxl_path) != fp:
        raise RuntimeError("the codestream changed while the Explorer thumbnail was written")
    return "written"


def _explorer_thumbnail_wanted(g, lossless: bool) -> bool:
    """auto: every output when jxl-thumb is installed (it shows them), else
    lossless outputs only (they have no preview of their own)."""
    if g.EXPLORER_THUMBNAIL == "on":
        return True
    return g.EXPLORER_THUMBNAIL == "auto" and (lossless or g._jxl_thumb_installed())


# === Provenance ===


def _file_content_id(g, paths) -> str:
    """Stable id for a source's BYTES (one path, or a group of them in order).

    Hashing the file rather than the decoded image on purpose: recomputing this
    at check time must not cost a full decode. Read in 1 MB blocks so a 700 MB
    source is never held in memory.
    """
    if isinstance(paths, (str, Path)):
        paths = [paths]
    outer = hashlib.sha256()
    for p in paths:
        outer.update(g._file_digest_cached(p))
    return outer.hexdigest()[:16]


def _provenance_ok(g, info: dict, src_paths, mode_check: str) -> bool:
    """Did `src_paths` make the output these markers came from?

    `path` compares the recorded LOCATION: free, and it survives re-converting a
    file in place. `content` also accepts a matching set of source BYTES, so it
    survives a MOVED folder — deliberately a superset, because content alone
    would refuse a legitimately re-exported file and break the sync workflow.
    """
    first = src_paths[0] if isinstance(src_paths, (list, tuple)) else src_paths
    # A photo that lies in a set-aside folder is asked for where it was
    # converted, or by its bytes: its library can have been renamed before.
    homes = (_script_get(g, "_ASIDE") or {}).get("homes", {}).get(_np_key(first))
    places, mode_check = homes or (first,), "content" if homes else mode_check
    if info.get("src") and info["src"] in [g._source_path_id(p) for p in places]:
        return True
    if mode_check == "content" and info.get("srcsum"):
        try:
            return info["srcsum"] == g._file_content_id(src_paths)
        except OSError:
            return False
    return False


def _provenance_proves_archive(g, info: dict, src_paths, mode_check: str) -> bool:
    """The DELETE-side proof for a source whose conversion was SKIPPED: the
    existing output must be an archive of the source's CURRENT bytes.

    `_provenance_ok` answers "may this run overwrite that output?", where the
    recorded location is enough. Deleting a source on the strength of an output
    this run never wrote needs more: a source replaced in place by a different
    file with an older date (a restored backup, a copy that kept its
    timestamps) still matches the recorded path, smart sync skips it, and the
    gate deleted the only copy of the new version. So the recorded `srcsum`
    must also match the source as it is now; an output without one proves
    nothing. Fail closed: an unreadable source keeps it.
    """
    if not g._provenance_ok(info, src_paths, mode_check):
        return False
    if not info.get("srcsum"):
        return False
    try:
        return info["srcsum"] == g._file_content_id(src_paths)
    except OSError:
        return False


def _provenance_marker_args(g, src_paths, srcsum=None):
    """exiftool argfile lines recording WHICH source made an output.
    `srcsum`: the content id the caller computed BEFORE it judged the pair
    (the adopt stamp, A-016) — written as it is instead of hashing the
    source again now."""
    first = src_paths[0] if isinstance(src_paths, (list, tuple)) else src_paths
    lines = ["-XMP-dc:Relation+=" + g.SRC_PREFIX + g._source_path_id(first)]
    if srcsum is not None:
        lines.append("-XMP-dc:Relation+=" + g.SRCSUM_PREFIX + srcsum)
        return lines
    try:
        lines.append("-XMP-dc:Relation+=" + g.SRCSUM_PREFIX + g._file_content_id(src_paths))
    except OSError:
        pass        # never fail a conversion over a marker
    return lines


# === xmpMM:History and the visible record ===


def _history_args(g, action: str, src_path, dst_path, record: str = "",
                  codec: str = "") -> list:
    """The one exiftool line appending this run's entry to xmpMM:History:
    which toolkit version wrote the file, when, and from what. Write-only:
    nothing in the toolkit reads it back. Callers never use it for a jbrd
    container or a verbatim copy.

    `codec` names the cjxl or djxl that made the file (the caller's own
    command name). Since v2.30.0 its libjxl version ends the SoftwareAgent —
    "jxl-photo 2.30.0 (URL) with libjxl 0.12.0" — because the same encode
    record means different files in two libjxl versions (0.12 clamps every
    distance below 0.05 to 0.05; 0.11 did not). The version comes from
    _tool_version's cache: one `--version` per codec and run, never one per
    file. Left out when the version cannot be read."""
    when = datetime.now().astimezone().isoformat(timespec="seconds")
    agent = f"{g.TOOLKIT_NAME} {g.TOOLKIT_VERSION} ({g.TOOLKIT_URL})"
    libjxl = _tool_version(codec) if codec else None
    if libjxl:
        agent += f" with libjxl {'.'.join(map(str, libjxl))}"
    params = Path(g.__file__).stem
    src_mime, dst_mime = g._history_mime(src_path), g._history_mime(dst_path)
    if src_mime and dst_mime:
        params += f": from {src_mime} to {dst_mime}"
    # Since v2.24.0 the encode record ("gen=1 | cjxl d=0.05 e=9", or
    # _NO_RECORD_SEGMENT for --encode-tag off) ends the entry's parameters:
    # the History is where the toolkit keeps it (_history_record reads it).
    if record:
        params += f" | {record}"
    fields = [f"Action={g._struct_escape(action)}", f"When={when}",
              f"SoftwareAgent={g._struct_escape(agent)}",
              f"Parameters={g._struct_escape(params)}"]
    return ["-XMP-xmpMM:History+={" + ",".join(fields) + "}"]


def _visible_record_args(g, mode, record, desc, software, comment, label="a file") -> list:
    """exiftool lines for the encode record's VISIBLE copies (v2.24.0).

    The record itself lives in the History entry; this only writes it where
    `mode` shows it — "title" in dc:Description, "software" in Software,
    "comment" in XMP exif:UserComment (Explorer's Comments) — after any user
    text, and removes the machine block from every OTHER field that holds one
    (user text kept). A field is written only when its value changes.
    "history" and "off" show it nowhere. Pure apart from the orphan-token
    warnings."""
    lines = []
    for tag, name, value, shown_in in (
            ("-XMP-dc:Description=", "dc:Description", desc, "title"),
            ("-Software=", "Software", software, "software"),
            ("-XMP-exif:UserComment=", "exif:UserComment", comment, "comment")):
        value = str(value or "")
        new, orphans = _record_field_value(g, mode, record, value, shown_in)
        if orphans:
            g.logger.warning(f"Stripped {orphans} orphaned gen= token(s) from {name} "
                           f"of {label} — the field was written badly earlier")
        if new != value:
            lines.append(tag + g._argfile_safe(new))
    return lines


def _record_field_value(g, mode, record, value, shown_in):
    """(new value, orphans) of ONE field that may show the encode record
    (_visible_record_args): its user text with the machine block taken out,
    plus the record when `mode` shows it there. Also the recompressor's
    Software edit made on the raw EXIF block (round 120's check, N-3)."""
    mode = "history" if mode == "xmp" else mode
    value = str(value or "")
    user, orphans = g._strip_encode_params(value)
    # The user's text keeps the spaces it ended with before " | <record>"
    # (round 120's re-check, N-6: a firmware's padded Software lost them at
    # the second --encode-tag software); _strip_encode_params trims them.
    rest = value[len(user):] if user and value.startswith(user) else ""
    pad = len(rest) - len(rest.lstrip(" "))
    if pad > 1 and rest[pad:pad + 1] == "|":
        user = value[:len(user) + pad - 1]
    if mode == shown_in and record:
        return (f"{user} | {record}" if user else record), orphans
    return user, orphans


def _encode_tag_mode(g) -> str:
    """ENCODE_TAG_MODE with its old name resolved: "xmp" (the default before
    v2.24.0) means "history" — the record IS in the XMP; the Title copy is
    "title". Read at use time, so a value set without main() (the wrapper,
    a test) means the same."""
    mode = str(g.ENCODE_TAG_MODE or "history").strip().lower()
    return "history" if mode == "xmp" else mode


# === Other tools' folders, orientation and distance ===

# cjxl >= 0.12 clamps every lossy distance below this to the same value:
# --distance 0.005 ... 0.05 were measured producing BYTE-IDENTICAL output
# (VarDCT and lossy modular alike). libjxl PR #4238 set the floor so the DC
# coefficients stay inside int16 — below it the bitstream leaves Level 5 of
# the JPEG XL spec.
_MIN_EFFECTIVE_DISTANCE = 0.05

# cjxl 0.11.2 (measured, 2026-09-24): only 0.005 and 0.01 were identical;
# 0.02/0.03/0.04 were real steps above 0.05 (d=0.01: +8.7 dB PSNR at 1.75x
# the size of d=0.05). Older builds share the pre-#4238 code.
_MIN_EFFECTIVE_DISTANCE_PRE_012 = 0.01

# Round 126 (the owner's call, 2026-12-18): the floor is KNOWN only for the
# libjxl versions it was measured on (major, minor) -> floor. Measured again
# in round 126 on the three builds of the owner's machine (a real PNG at
# 0.001 ... 0.1, codestreams compared): 0.11.2 gives one file for 0.001,
# 0.005 and 0.01 and real steps from 0.02 on; 0.12.0 and 0.13.0 give one file
# for every distance from 0.001 to 0.05, another at 0.06
# (tests/test_crossfix_r126_not_perfect.py,
# test_the_measured_floors_hold_on_the_installed_builds, pins it when those
# builds are present).
# Any other version -- older, or a newer one that may encode below 0.05 -- is
# "not tested" and treated like an unknown version: the record keeps the
# distance asked, every judgement takes the cautious 0.05.
_TESTED_DISTANCE_FLOORS = {(0, 11): _MIN_EFFECTIVE_DISTANCE_PRE_012,
                           (0, 12): _MIN_EFFECTIVE_DISTANCE,
                           (0, 13): _MIN_EFFECTIVE_DISTANCE}


def _sibling_str_settings(g, script_name: str, names) -> dict:
    """{name: value} of the plain string settings `names` at the top of the
    sibling script `script_name` (next to this one), read with `ast` —
    nothing is imported or executed. Missing or unreadable -> {}."""
    out = {}
    try:
        import ast
        src = (Path(g.__file__).resolve().parent / script_name).read_text(
            encoding="utf-8")
        for node in ast.parse(src).body:
            if (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name)
                    and node.targets[0].id in names
                    and isinstance(node.value, ast.Constant)
                    and isinstance(node.value.value, str)):
                out[node.targets[0].id] = node.value.value.strip()
    except Exception:
        pass
    # The script settings overlay changes the sibling's value too: what it
    # sets for that script is the setting its run uses.
    try:
        section = g._settings_overlay_section(g._settings_overlay_path(),
                                            Path(script_name).stem) or {}
        for name in names:
            ok, value = g._overlay_value(("name",), section.get(name))
            if ok:
                out[name] = value
    except Exception:
        pass
    return out


def _skip_other_tool_output(g, parts_below_marker, honor_requested_subfolder: bool = True) -> bool:
    """True if a folder below the export marker is another tool's JXL output
    folder (_other_tool_output_folders) — never a folder the encoder writes
    masters into, and, in mode 7, never the EXPORT_JXL_SUBFOLDER explicitly requested (an
    explicit request wins over this heuristic; mode 6 has none and passes
    honor_requested_subfolder=False). Without it a derivative or a JPEG
    archive next to the master resolved to the master's output: the run
    aborted on the duplicate, or decoded/recompressed the derivative as a
    master."""
    names, suffixes, masters = g._other_tool_output_folders()
    requested = g.EXPORT_JXL_SUBFOLDER.lower() if honor_requested_subfolder else ""
    return any(p != requested and p not in masters
               and (p in names or any(p.endswith(s) for s in suffixes))
               for p in parts_below_marker)


def _log_other_tool_skips(g, count: int) -> None:
    if count:
        names, suffixes, _masters = g._other_tool_output_folders()
        g.logger.info(f"Ignored {count} JXL(s) in other tools' output folders "
                    f"({', '.join(sorted(names))}"
                    + (f", or any folder ending in {', '.join(sorted(suffixes))}"
                       if suffixes else "")
                    + ") — derivatives and JPEG archives, not masters; use another "
                      "mode to process them")


def _orientation_reset_args(g, jxl_path, upright: bool = True) -> list:
    """exiftool arguments that set the copied EXIF Orientation to 1 when the
    JXL's CODESTREAM carries one (#623): djxl, and cjxl reading a JXL, have
    already turned the pixels, so the tag copied from the Exif box would turn
    them a second time. A JXL made from a TIFF has codestream orientation 1
    and keeps its tag.

    A-036: the output is upright, so what the copied EXIF says about the
    stored pixels goes too — the IFD1 thumbnail (still in the stored, turned
    order: it showed lying down) and, for the quarter turns (5-8),
    ExifImageWidth/Height swapped to the upright image's. They ride in the
    same `-tagsfromfile` command (the copy of the source comes first; the
    later assignments win, measured with ExifTool 13.59). A TIFF has no IFD1
    thumbnail (its IFD1 is the next page): the decoder drops "-IFD1:all=".
    `upright` False: the caller turns the pixels back into their stored order
    (the transcoder's JPEG_ORIENTATION "original") and writes the tag back —
    the thumbnail and the dimensions are right as they are."""
    o = g._jxl_orientation(jxl_path)
    if o in (None, 1):
        return []
    # The XMP mirror of the tag goes too (#634): a reader that prefers the
    # XMP would turn the upright pixels again.
    args = ["-IFD0:Orientation#=1", "-XMP-tiff:Orientation="]
    if upright:
        args.append(_IFD1_CLEAR)
        if o >= 5:
            args += ["-ExifImageWidth<ExifImageHeight", "-ExifImageHeight<ExifImageWidth"]
    return args


# The thumbnail of an upright output's copied EXIF (_orientation_reset_args).
_IFD1_CLEAR = "-IFD1:all="


def _jxl_orientation(g, jxl_path):
    """The orientation (1-8) a JXL's codestream carries: jxlinfo's answer,
    else the header read in Python (#636: without jxlinfo the copied EXIF
    tag turned the picture a second time). None when neither can tell."""
    o = g._codestream_orientation(g._jxlinfo_text(jxl_path))
    return o if o is not None else g._header_orientation(jxl_path)


def _warn_distance_clamp(g, distance, floor: float = _MIN_EFFECTIVE_DISTANCE,
                         known=True) -> None:
    """Say so when a requested distance buys nothing.

    `floor` is the installed cjxl's lossy floor (_min_effective_distance):
    0.05 from libjxl 0.12 on, 0.01 before it. `known` False: the cjxl's
    version could not be read (the floor is then the cautious 0.05 and the
    encode record keeps the distance asked, _effective_distance).

    Call AFTER setup_logger(): on the module-level logger a warning falls
    through to logging.lastResort — unformatted on stderr, never in the log
    file (bug #238).
    """
    try:
        d = float(distance)
    except (TypeError, ValueError):
        return
    if 0 < d < floor:
        g.logger.warning(_distance_clamp_text(f"--distance {d}", d, floor, known)
                         + " Use --distance 0 for true lossless.")


def _distance_clamp_text(what: str, d, floor: float, known=True) -> str:
    """The sentence of a clamp warning (`what` = "--distance 0.01",
    "SCAN_DISTANCE 0.01", ...) — pure. `known`: True when the floor of this
    cjxl is known (_floor_known); otherwise False (its version could not be
    read) or the words of why it is not known (round 126: a version whose
    floor was not tested). Then it says what is not known, and that the
    record keeps the distance asked."""
    if known is True:
        return (f"{what} behaves exactly like {floor}: this cjxl clamps every lossy "
                f"distance below that to the same output, and the file's encode record "
                f"says {floor}.")
    if isinstance(known, str) and known:
        return (f"{what} may behave like {floor}: the floor of this cjxl was not tested "
                f"({known}); libjxl 0.12 and 0.13 clamp every lossy distance below "
                f"{floor} to the same output. The file's encode record keeps {d:g}, the "
                f"distance asked, and a delete judges it as {floor:g}.")
    return (f"{what} behaves exactly like {floor} if this cjxl is libjxl 0.12 or newer "
            f"(its version could not be read): such a cjxl clamps every lossy distance "
            f"below that to the same output. The file's encode record keeps {d:g}, the "
            f"distance asked.")


def _min_effective_distance(exe: str) -> float:
    """The lossy distance floor of the cjxl that `exe` names, for a
    JUDGEMENT: 0.05 from libjxl 0.12 on, 0.01 before it.

    An unknown version reads as 0.05, the cautious floor, wherever a
    judgement takes it: the clamp warnings, the preflight estimate, the
    recompressor's classification, and MASTER_MAX_DISTANCE (a distance
    judged 0.05 is kept under a lower limit: a TIFF is never deleted on a
    guess). Never for the encode RECORD: _effective_distance writes the
    distance asked when the version is unknown (round 125's check, m1: a
    cjxl 0.11 run at 0.01 recorded d=0.05).
    """
    floor = _known_distance_floor(exe)
    return _MIN_EFFECTIVE_DISTANCE if floor is None else floor


def _known_distance_floor(exe: str):
    """The floor of the cjxl that `exe` names when it is KNOWN: its version
    read and measured (_TESTED_DISTANCE_FLOORS: 0.01 for libjxl 0.11, 0.05
    for 0.12 and 0.13), else None: cannot tell -- an unknown version, and
    since round 126 any version whose floor was not tested (older, or a
    newer one that may really encode below 0.05)."""
    v = _tool_version(exe)
    if v is None:
        return None
    return _TESTED_DISTANCE_FLOORS.get(tuple(v[:2]))


def _floor_known(exe: str):
    """True when the floor of the cjxl that `exe` names is known
    (_known_distance_floor), else why not, in words: False for a version
    that could not be read, or "libjxl X.Y.Z: only 0.11, 0.12 and 0.13 were
    measured" for an untested one (round 126) -- the `known` of the clamp
    warnings (_distance_clamp_text) and of MASTER_MAX_DISTANCE's KEEP text."""
    v = _tool_version(exe)
    if v is None:
        return False
    if tuple(v[:2]) in _TESTED_DISTANCE_FLOORS:
        return True
    tested = ", ".join(f"{a}.{b}" for a, b in sorted(_TESTED_DISTANCE_FLOORS))
    return f"libjxl {'.'.join(str(x) for x in v)}: only {tested} were measured"


# cjxl prints its version in the banner of every encode ("JPEG XL encoder
# v0.13.0 ..." on stderr, without --quiet): round 125's check, m2.
_CJXL_BANNER_RE = re.compile(r"JPEG XL encoder v(\d+)\.(\d+)\.(\d+)")


def _learn_version_from_banner(exe, text) -> None:
    """Round 126 (m2 of round 125's fix-pass check): when `exe --version`
    could not be read (_tool_version found nothing), the banner cjxl prints
    at every encode names its version: remembered as _tool_version's answer
    for `exe`, so the record of this very encode and every later one says
    the distance cjxl really encoded at. Nothing when the version is known
    already or the text holds no banner. Never raises."""
    try:
        if exe is None or _tool_version._found.get(exe) is not None:
            return
        if isinstance(text, bytes):
            text = text.decode("utf-8", "replace")
        m = _CJXL_BANNER_RE.search(str(text or ""))
        if m:
            _tool_version._found[exe] = tuple(int(x) for x in m.groups())
    except Exception:
        pass


def _effective_distance(exe: str, distance):
    """The distance the cjxl that `exe` names really encodes at, for the
    encode record (round 125, the owner's note of 2026-12-14): a lossy
    distance below its floor (0.05 from libjxl 0.12 on, 0.01 before) is that
    floor -- cjxl clamps it to the same output, and a record saying `d=0.01`
    was read by another cjxl's floor as a master it is not. 0 (lossless) and
    every distance at or above the floor come back as they were given (the
    same text in the record); anything that is not a number too. A cjxl
    whose version cannot be read gives the distance asked: the record never
    holds a guessed floor (round 125's check, m1). Only the entry this encode
    appends: an older entry of a chain is never rewritten."""
    try:
        d = float(distance)
    except (TypeError, ValueError):
        return distance
    if d > 0:
        floor = _known_distance_floor(exe)
        if floor is not None and d < floor:
            return floor
    return distance


def _judged_distance(exe: str, distance) -> float:
    """A distance as MASTER_MAX_DISTANCE compares it (round 125's check, B1):
    a lossy one below the cjxl's floor -- the CAUTIOUS floor,
    _min_effective_distance: an unknown version is 0.05 -- is that floor, so
    a record of the same encode gives the same answer whether it names the
    distance asked (`d=0.01`, v2.31.1 and earlier, or a cjxl of unknown
    version) or the one encoded (`d=0.05`). 0 stays 0. Pure but for the
    version probe; `distance` must be a number."""
    d = float(distance)
    if d > 0:
        floor = _min_effective_distance(exe)
        if d < floor:
            return floor
    return d


def _tool_at_least(exe: str, major: int, minor: int) -> bool:
    v = _tool_version(exe)
    return v is not None and v[:2] >= (major, minor)


def _keep_alpha_flags(exe: str) -> list:
    """--strip_alpha=0 for the cjxl that `exe` names when it is libjxl 0.13 or
    newer (the flag does not exist before), else nothing.

    cjxl 0.13 drops, by default, an alpha channel with nothing in it (every
    sample opaque) from a LOSSY encode (libjxl #4981): the lossy master of a
    16-bit RGBA TIFF (a Luminar export) came back as an RGB TIFF, one channel
    short (#670). The toolkit keeps every channel its source has, as cjxl 0.12
    did; a 4th channel of an RGB+IR scan also reaches cjxl as alpha. Lossless
    encodes keep alpha by default; passing the flag there changes nothing."""
    return ["--strip_alpha=0"] if _tool_at_least(exe, 0, 13) else []


# === Subprocess and exiftool ===


# A tool is started in a process group of its own (C4): Windows then starts it
# with Ctrl+C disabled, so a press in the console reaches the script alone and
# the files in progress finish (#702). The script kills its tools itself when
# it must stop at once (_kill_live_children). The flag is inherited by what
# the tool starts. Empty off Windows: nothing changes there.
_OWN_GROUP = ({"creationflags": _REAL_SUBPROCESS.CREATE_NEW_PROCESS_GROUP}
              if os.name == "nt" else {})
# ExifTool (Perl) dies of the press all the same in a group of its own — at
# its next command, exit 1 (measured 2026-11-27, ExifTool 13.59: plain and
# CREATE_NEW_PROCESS_GROUP die, CREATE_NO_WINDOW and DETACHED_PROCESS live).
# So it also gets a console of its own, without a window: the press never
# reaches it. ~10 ms per start (a conhost), on a ~130 ms process; the
# kept-open ExifTool starts a few times per run. Not DETACHED_PROCESS: a
# launcher-type exiftool.exe (an old PAR one, a package manager's shim)
# would hand its child a NEW, visible console window.
_OWN_CONSOLE = ({"creationflags": _REAL_SUBPROCESS.CREATE_NEW_PROCESS_GROUP
                 | _REAL_SUBPROCESS.CREATE_NO_WINDOW}
                if os.name == "nt" else {})


def _own_group_for(cmd) -> dict:
    """The creation flags of a tool (C4): _OWN_CONSOLE for ExifTool (any of
    its names), _OWN_GROUP for the others."""
    try:
        name = os.path.basename(str(cmd[0])).lower()
    except (IndexError, TypeError):
        return _OWN_GROUP
    return _OWN_CONSOLE if name.startswith("exiftool") else _OWN_GROUP


@contextlib.contextmanager
def _tracked_child(g, p):
    """While the Popen `p` runs, it is one of the script's live children
    (g._LIVE_CHILDREN): _kill_live_children can stop it. No lock: a dict
    item set and popped (see _kill_live_children)."""
    live = _script_get(g, "_LIVE_CHILDREN")
    if live is not None:
        live[id(p)] = p
    try:
        yield p
    finally:
        if live is not None:
            live.pop(id(p), None)


def _kill_live_children(g) -> None:
    """Kill every tool this script has running now: the children of
    _run_captured and _run_to_memory, and the kept-open ExifTools (their
    process only; the thread using one sees it gone, and its pool closes its
    job). For a Ctrl+C that stops at once (C4): the tools no longer get the
    press themselves. Called from a signal handler, in the main thread, which
    may hold any lock: no lock, no log line, nothing that can raise.

    It also latches the script's _STOP_TOOLS (A-092, 2.31.1-dev11): a worker
    that was between two tools (its Python part) started the next one after
    this, nobody killed it, and the pool waited for it — no tool starts
    after the latch (_tools_stopped)."""
    try:
        stop = _script_get(g, "_STOP_TOOLS")
        if stop is not None:
            stop.add(True)
    except Exception:
        pass
    live = _script_get(g, "_LIVE_CHILDREN")
    children = []
    if live is not None:
        for _ in range(3):
            try:
                children = list(live.values())
                break
            except RuntimeError:        # resized by a worker thread meanwhile
                continue
    pool = _script_get(g, "_EXIFTOOL_POOL")
    servers = []
    if pool is not None:
        try:
            servers = [s.proc for s in list(pool.live) if s.proc is not None]
        except Exception:
            servers = []
    for p in children + servers:
        try:
            p.kill()
        except Exception:
            pass


def _tools_stopped(g) -> None:
    """Raise OSError when a press that stops at once has been heard
    (_STOP_TOOLS, A-092): the error every caller already takes as "the tool
    did not start" (the file's error). Called first by _run_captured,
    _run_to_memory and the kept-open ExifTool."""
    if _script_get(g, "_STOP_TOOLS"):
        raise OSError("stopped by Ctrl+C: no tool is started")


def _ctrl_c_stops_children(g) -> None:
    """The script's Ctrl+C handler outside a conversion (its planning, a
    maintenance mode): what Python's own does — KeyboardInterrupt in the main
    thread — after killing the tools a worker thread has running, which no
    longer die of the press themselves (C4). Installed by each backend's
    `__main__`; _ctrl_c_finishes_the_run puts it back when the pool is done.
    Only in the main thread; elsewhere nothing changes."""
    import signal

    def stop_now(signum, frame):
        _kill_live_children(g)
        raise KeyboardInterrupt

    try:
        signal.signal(signal.SIGINT, stop_now)
    except (ValueError, OSError):
        pass


def _run_captured(g, cmd, timeout, text=False, input=None, stall=None):
    """subprocess.run with stdout/stderr captured through temp FILES. The
    child is started in a process group of its own (_own_group_for: a console
    Ctrl+C does not reach it, C4) and is one of the script's live children
    while it runs (_tracked_child); a test's stand-in for subprocess.run is
    called exactly as before, with no new keyword.

    capture_output=True makes communicate() start two reader threads per call
    on Windows. Under memory exhaustion a thread can fail in its bootstrap
    (MemoryError) before it signals "started", and Thread.start() then waits
    forever — before the timeout is even armed. The 2026-10-04 scheduled run
    lost a manifest that way (one worker hung 60 min until the wrapper killed
    the child). With files there is no thread: a failed spawn raises OSError,
    which the callers already handle.

    `input` (bytes) goes to the child's stdin, written from THIS thread
    (_write_stdin), then the child is waited for with Popen.wait(timeout),
    which starts no thread either. Never subprocess.run(input=...): since
    Python 3.13 its communicate() on Windows writes `input` from a thread of
    its own (#766) — every full-size cjxl of the encoder started one.

    `stall` (seconds) is for the planning-time exiftool BATCH reads (#537):
    the child is stopped only when its stdout has not grown for `stall`
    seconds, or after `timeout` seconds in all — a slow disk keeps printing
    and is left to finish, a hung exiftool prints nothing. Polled with
    Popen.wait(timeout=1), which starts no thread. Not combinable with
    `input`.

    After a press that stops at once no tool starts (_tools_stopped, A-092).
    """
    _tools_stopped(g)
    cmd = g._long_codec_paths(cmd)
    if stall is not None and input is not None:
        raise ValueError("_run_captured: stall cannot be combined with input")
    # An exiftool argfile whose path the ANSI code page cannot carry goes in
    # on stdin (_argfile_via_stdin) — in a stall run too: exiftool reads its
    # whole -@ list before it opens the first file.
    cmd, _argfile_bytes = g._argfile_via_stdin(cmd)
    if _argfile_bytes is not None:
        input = _argfile_bytes
    with tempfile.TemporaryFile(dir=g.TEMP_DIR) as out, \
            tempfile.TemporaryFile(dir=g.TEMP_DIR) as err:
        if stall is None and input is None and subprocess.run is not _REAL_RUN:
            # A test's stand-in for subprocess.run sees the call it always saw.
            r = subprocess.run(cmd, stdout=out, stderr=err, timeout=timeout,
                               stdin=g._DEVNULL)
            rc, o, e = r.returncode, r.stdout, r.stderr
        elif stall is None:
            # What subprocess.run did (up to Python 3.12 for an input): the
            # whole input written from this thread, then the wait, the timeout
            # counted from the start.
            deadline = time.monotonic() + timeout
            p = _start_tool(cmd, stdout=out, stderr=err,
                            stdin=g._DEVNULL if input is None else subprocess.PIPE,
                            bufsize=0, **_own_group_for(cmd))
            with _tracked_child(g, p):
                try:
                    if input is not None:
                        _write_stdin(p, input)
                    # In waits of _WAIT_TICK: the main thread running a tool
                    # hears a Ctrl+C at once (C4, see _as_completed).
                    while True:
                        left = deadline - time.monotonic()
                        try:
                            rc = p.wait(timeout=max(0.0, min(_WAIT_TICK, left)))
                            break
                        except subprocess.TimeoutExpired:
                            if left <= _WAIT_TICK:
                                raise
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
                    raise subprocess.TimeoutExpired(cmd, timeout) from None
                except BaseException:
                    # Like subprocess.run: a Ctrl+C never leaves the child running.
                    p.kill()
                    p.wait()
                    raise
            o = e = None
        else:
            p = _start_tool(cmd, stdout=out, stderr=err,
                            stdin=g._DEVNULL if input is None else subprocess.PIPE,
                            **_own_group_for(cmd))
            with _tracked_child(g, p):
                try:
                    if input is not None:
                        p.stdin.write(input)
                        p.stdin.close()
                    started = grew = time.monotonic()
                    size = 0
                    while True:
                        try:
                            rc = p.wait(timeout=1)
                            break
                        except subprocess.TimeoutExpired:
                            pass
                        now = time.monotonic()
                        cur = os.fstat(out.fileno()).st_size
                        if cur != size:
                            size, grew = cur, now
                        if now - grew >= stall or now - started >= timeout:
                            raise subprocess.TimeoutExpired(
                                cmd, stall if now - grew >= stall else timeout)
                except BaseException:
                    # Like subprocess.run: a timeout, a Ctrl+C or an fstat error
                    # never leaves the child running.
                    p.kill()
                    p.wait()
                    raise
            o = e = None
        out.seek(0)
        err.seek(0)
        o = o if o is not None else out.read()
        e = e if e is not None else err.read()
    if text:
        if isinstance(o, bytes):
            o = o.decode("utf-8", "replace").replace("\r\n", "\n")
        if isinstance(e, bytes):
            e = e.decode("utf-8", "replace").replace("\r\n", "\n")
    # Round 126 (m2): a cjxl whose --version could not be read names its
    # version in the banner of the encode it just ran.
    if rc == 0 and cmd and Path(str(cmd[0])).stem.lower() == "cjxl":
        _learn_version_from_banner(str(cmd[0]), e)
    return g._CompletedProcess(cmd, rc, o, e)


def _write_stdin(p, data):
    """Writes all of `data` to the stdin of `p` (a Popen with stdin=PIPE,
    bufsize=0) from THIS thread, then closes it. A child that stops reading
    (it failed) ends the write quietly: its exit code and stderr say why."""
    try:
        # A raw write may take less than all of it (one write is capped at
        # 2 GiB - 1): write until everything is written (Fable's review, S5).
        view = memoryview(data).cast("B")
        while view:
            n = p.stdin.write(view)
            if not n:
                break
            view = view[n:]
    except OSError:
        pass
    finally:
        try:
            p.stdin.close()
        except OSError:
            pass


_PIPE_CHUNK = 1 << 23


def _read_pipe_until_eof(fd, deadline):
    """Everything readable from the pipe `fd` until its writer closes it, as
    bytes, or None when `deadline` (a time.monotonic() value) passes first.

    Only what is ready is read, so a child that is still computing never
    holds this thread past the deadline: on Windows PeekNamedPipe says how
    much is waiting (an empty pipe whose writer is gone raises
    BrokenPipeError: the end), elsewhere select() does. No thread is started
    (see _run_captured). The pieces are joined once at the end: a bytearray
    grown piece by piece copied a 272 MB image some forty times over."""
    chunks = []
    if os.name == "nt":
        import _winapi
        import msvcrt
        handle = msvcrt.get_osfhandle(fd)
        pause = 0.0005
        while True:
            try:
                ready = _winapi.PeekNamedPipe(handle, 0)[0]
            except OSError as exc:
                if isinstance(exc, BrokenPipeError) or getattr(exc, "winerror", None) in (109, 232):
                    break
                raise
            if ready:
                chunk = os.read(fd, min(ready, _PIPE_CHUNK))
                if not chunk:
                    break
                chunks.append(chunk)
                pause = 0.0005
                continue
            if time.monotonic() >= deadline:
                return None
            time.sleep(pause)
            pause = min(pause * 2, 0.05)
        return b"".join(chunks)
    import select
    while True:
        left = deadline - time.monotonic()
        if left <= 0:
            return None
        if not select.select([fd], [], [], left)[0]:
            return None
        chunk = os.read(fd, _PIPE_CHUNK)
        if not chunk:
            return b"".join(chunks)
        chunks.append(chunk)


def _run_to_memory(g, cmd, timeout, input=None):
    """`cmd` run like _run_captured, but its stdout is read into MEMORY in this
    thread and never touches the disk (#671). Returns a CompletedProcess with
    stdout and stderr as bytes.

    `input` (bytes) goes to the child's stdin first, written from this thread,
    and stdin is closed before stdout is read — for a program that reads its
    WHOLE input before it writes anything: ImageMagick reads an image whole
    before the first operator runs (the recompressor's derivative PNG, v2.31.0).
    A child that wrote first would wait on a full pipe while this thread waits
    to write; stderr goes to a file, never in the way.

    For a decode that is only an intermediate: the Explorer thumbnail's
    full-size PAM (272 MB for a 45 MP 16-bit page) used to go to TEMP_DIR once
    per output, and on a slow staging disk those writes set the pace of the
    whole run (7 files a minute instead of 34, 2026-11-14). _run_captured
    cannot carry it: its stdout is a temp FILE, by design.

    The rules of _run_captured hold: no thread (stdout read here,
    _read_pipe_until_eof; stderr to a temp file), long codec paths get their
    prefix, `timeout` holds while the child computes, and a timeout or a
    Ctrl+C never leaves the child running. After a press that stops at
    once no tool starts (_tools_stopped, A-092)."""
    _tools_stopped(g)
    cmd = g._long_codec_paths(cmd)
    deadline = time.monotonic() + timeout
    with tempfile.TemporaryFile(dir=g.TEMP_DIR) as err:
        rfd, wfd = _output_pipe()
        try:
            p = _start_tool(cmd, stdin=g._DEVNULL if input is None else subprocess.PIPE,
                            stdout=wfd, stderr=err, bufsize=0, **_own_group_for(cmd))
        except BaseException:
            os.close(rfd)
            os.close(wfd)
            raise
        os.close(wfd)       # the child's copy is its own: EOF comes when it closes it
        with _tracked_child(g, p):
            try:
                if input is not None:
                    _write_stdin(p, input)
                out = _read_pipe_until_eof(rfd, deadline)
                if out is None:
                    raise subprocess.TimeoutExpired(cmd, timeout)
                # The child closed its stdout: it is exiting. A few seconds of
                # grace even when the deadline came at that very moment.
                rc = p.wait(timeout=max(5.0, deadline - time.monotonic()))
            except BaseException:
                p.kill()
                p.wait()
                raise
            finally:
                os.close(rfd)
        err.seek(0)
        return g._CompletedProcess(cmd, rc, out, err.read())


# The pipe a child writes its output into for _run_to_memory: 1 MB on
# Windows, not the system's default. ImageMagick writes a PNG in small
# pieces; each time the pipe was full it waited for the reading thread, which
# sleeps while the pipe is empty (_read_pipe_until_eof): a 13 MB PNG of a
# 2048 px derivative took 2.0 s instead of the 1.0 s of a file on disk
# (measured 2026-11-21). djxl writes in large blocks and was never slowed.
_PIPE_BUFFER = 1 << 20


def _output_pipe():
    """(read fd, write fd) of a new pipe for a child's stdout: on Windows
    with a _PIPE_BUFFER buffer (neither end inheritable: Popen hands the
    child a copy of the write end), elsewhere os.pipe()."""
    if os.name != "nt":
        return os.pipe()
    import _winapi
    import msvcrt
    r, w = _winapi.CreatePipe(None, _PIPE_BUFFER)
    return msvcrt.open_osfhandle(r, os.O_RDONLY), msvcrt.open_osfhandle(w, os.O_WRONLY)


# exiftool's "unsafe" EXIF tags: a copy of -exif:all leaves them out and gets
# them only by name (#637, A-031). One list for every copy that names them —
# the transcoder's JPEG/PNG copy, the encoder's master, the decoder's TIFF.
_EXIF_UNSAFE_TAGS = ("InteropIFD:InteropIndex", "InteropIFD:InteropVersion")
# A TIFF's copies (the encoder's master, the decoder's TIFF) also name
# CompressedBitsPerPixel (A-031: SilverFast and some cameras write it).
_EXIF_UNSAFE_TIFF_TAGS = _EXIF_UNSAFE_TAGS + ("ExifIFD:CompressedBitsPerPixel",)


# === IPTC fields into the XMP (#640) ===

# IPTC field -> XMP field, in exiftool's names. At encode, each is copied into
# the master's XMP ONLY IF the XMP does not already hold it (-wm cg:
# _fill_xmp_from_iptc), so the capture date and the descriptive fields of a
# file that kept them in the IPTC alone (SilverFast scans) are not lost. Not a
# user setting: a mapping. Urgency, CodedCharacterSet, ApplicationRecordVersion,
# DigitalCreation* and TimeCreated are left out on purpose (editor/camera
# noise; the exact block comes back from the token).
IPTC_TO_XMP_FILL = (
    ("Keywords", "XMP-dc:Subject"),
    ("Caption-Abstract", "XMP-dc:Description"),
    ("By-line", "XMP-dc:Creator"),
    ("ObjectName", "XMP-dc:Title"),
    ("CopyrightNotice", "XMP-dc:Rights"),
    ("Headline", "XMP-photoshop:Headline"),
    ("City", "XMP-photoshop:City"),
    ("Province-State", "XMP-photoshop:State"),
    ("Country-PrimaryLocationName", "XMP-photoshop:Country"),
    ("Country-PrimaryLocationCode", "XMP-iptcCore:CountryCode"),
    ("Sub-location", "XMP-iptcCore:Location"),
    ("Credit", "XMP-photoshop:Credit"),
    ("Source", "XMP-photoshop:Source"),
    ("SpecialInstructions", "XMP-photoshop:Instructions"),
    ("DateCreated", "XMP-photoshop:DateCreated"),
)


def _iptc_fill_args(source, write_path):
    """The exiftool command of the IPTC -> XMP fill: from `source` (a file
    exiftool may name as it is), the IPTC_TO_XMP_FILL fields the XMP of
    `write_path` does not hold yet — pure. The caller picks the source (a
    name with '%' cannot be one, #550) and runs it as a command of its own
    (`-wm cg` is global to a call)."""
    args = ["-overwrite_original", "-wm", "cg", "-tagsfromfile", source]
    args += [f"-{xmp}<IPTC:{iptc}" for iptc, xmp in IPTC_TO_XMP_FILL]
    args.append(str(write_path))
    return args


def _exif_page_copy_args(layout, page=0) -> list:
    """The -tagsFromFile lines that copy the EXIF of page `page` of a TIFF of
    MORE than one page (A-029), in place of `-exif:all#`, which reads every
    IFD of such a TIFF and gave each master tags of other pages: the ExifIFD
    (with its InteropIFD), the GPS IFD and the unsafe tags by name
    (_EXIF_UNSAFE_TIFF_TAGS), each by VALUE ('#', #684). The page's own IFD
    line (#696/#713) is the caller's.

    `layout`: {'exif': [pages with an ExifIFD pointer], 'gps': [pages with a
    GPS pointer]}. One page or none with such a pointer: the group as it is
    (the common case, only page 0 has one: every page gets it, as before).
    More than one: the page's OWN, addressed by ExifTool's metadata path
    (family 5, `TIFF-IFD<n>-ExifIFD`, read with `-api SavePath=1`; family 4's
    copy numbers follow duplicates, not pages — measured 2026-11-30), and a
    page without one gets none."""
    page = int(page)
    lines, per_page = [], False
    for group, key in (("ExifIFD", "exif"), ("GPS", "gps")):
        pages = sorted({int(p) for p in (layout or {}).get(key) or ()})
        if len(pages) > 1:
            per_page = True
            if page not in pages:
                continue
            path = f"TIFF-IFD{page}-{group}"
            lines.append(f"-{group}:all#<{path}:all#")
            if group == "ExifIFD":
                lines.append(f"-InteropIFD:all#<{path}-InteropIFD:all#")
                for t in _EXIF_UNSAFE_TIFF_TAGS:
                    grp, name = t.split(":", 1)
                    src = path if grp == "ExifIFD" else f"{path}-{grp}"
                    lines.append(f"-{t}#<{src}:{name}#")
        else:
            lines.append(f"-{group}:all#")
            if group == "ExifIFD":
                lines.append("-InteropIFD:all#")
                lines += [f"-{t}#" for t in _EXIF_UNSAFE_TIFF_TAGS]
    return (["-api", "SavePath=1"] if per_page else []) + lines


def _exiftool_source(g, path, tmp_dir, ifd=0, layout=None) -> str:
    """The path to give exiftool as a -tagsFromFile source.

    exiftool format-expands that argument ('%d', '%f', '%e', with modifiers):
    'photo 5%.tif' opened a different, missing file — a warning, exit 0 — and
    the output silently got none of the source's metadata (#550). Doubling the
    '%' does not escape it. A path with a '%' is dumped to a MIE container in
    tmp_dir (the SOURCE operand is not expanded) and that is copied from
    instead; any other path is returned unchanged, at no cost. Raises when the
    dump fails: an output must not go out without the metadata it should
    carry.
    """
    p = str(path)
    if "%" not in p:
        return p
    mie = os.path.join(str(tmp_dir), "metadata_source.mie")
    try:
        os.unlink(mie)
    except OSError:
        pass
    # -unsafe: exiftool leaves its "unsafe" tags (InteropIndex, ...) out of
    # -all:all, and a caller that names one (#637) would find it missing.
    # -exif:all# after it: the EXIF goes into the container with its VALUES,
    # not their printed form (#684: MaxApertureValue f/2.83 came out f/2.8 of
    # a '%' path even with the callers' own -exif:all#); measured 2026-11-21,
    # nothing else in the container changes. -ifd0:all# last (#696): a
    # multi-page TIFF's later pages must not overwrite the first page's tags
    # in the container either (the callers copy IFD0 last for the same reason).
    # `ifd`: the TIFF page the caller copies (review N1). Its values are
    # forced into the container's IFD0 — page 0's with `-ifd0:all#`, a later
    # page's with `-IFD0:all#<IFDn:all#` — since a MIE container holds a
    # TIFF's IFD0 and IFD1 only, and the encoder's last copy from a container
    # is its IFD0: without both, page 2 and after took other pages' values in
    # a '%' folder (rc6's reviews, S5 and second S2; `#` on both sides, #713).
    # `layout` (a TIFF of more than one page, A-029): the container holds no
    # EXIF but the page's own — _exif_page_copy_args and the page's IFD — so
    # the caller's group copies find that page only.
    #
    # A-034: the IFD copy must not write a name the source's ExifIFD also has
    # (Adobe Camera Raw's 65000 OwnerName, 65102 WhiteBalance... in IFD0, the
    # camera's OwnerName in the ExifIFD): the container wrote the IFD0 value
    # over the camera's. Those names are read first and left out of the IFD
    # copy (`--IFD<n>:<name>`; the private tag itself travels as a
    # jxlphoto-tifftag token). A read that fails is "cannot tell": raised.
    rn = g._run_exiftool_argfile(["-s", "-s", "-a", "-ExifIFD:all", p],
                                 timeout=g.EXIFTOOL_TIMEOUT)
    if rn.returncode != 0:
        raise RuntimeError(f"exiftool could not read the EXIF of {os.path.basename(p)} "
                           f"(a '%' in its path): "
                           f"{g._stderr_tail(rn.stderr or rn.stdout) or f'exit {rn.returncode}, no message'}")
    _names = []
    for line in (rn.stdout or "").splitlines():
        name = line.split(":", 1)[0].strip()
        if re.fullmatch(r"[A-Za-z0-9_-]+", name) and name not in _names:
            _names.append(name)
    _ifd_groups = ["IFD0"] + ([f"IFD{int(ifd)}"] if ifd else [])
    _exclusions = [f"--{grp}:{n}" for n in _names for grp in _ifd_groups]
    _ifd_line = (["-ifd0:all#"] if not ifd else [f"-IFD0:all#<IFD{int(ifd)}:all#"])
    if layout:
        # Not `-all:all --EXIF:all`: an exclusion also drops the plain group
        # copies after it (measured). The encoder takes the EXIF and the XMP
        # from the container, nothing else (the IPTC: _iptc_only_source).
        _cmd = (["-o", mie, "-xmp:all"]
                + _exif_page_copy_args(layout, ifd) + _ifd_line)
    else:
        _cmd = ["-o", mie, "-all:all", "-exif:all#"] + _ifd_line + ["-unsafe"]
    # Round 118 (B-2a): the container holds the EXIF the file has, no tag
    # ExifTool calls mandatory (ColorSpace 65535...) added on the way.
    _cmd = ["-api", "NoMandatory=1"] + _cmd
    r = g._run_exiftool_argfile(_cmd + _exclusions + [p], timeout=g.EXIFTOOL_TIMEOUT)
    if os.path.exists(mie):
        return mie
    # The paths out first (A-1): a folder named "Nothing to write" is no answer.
    if "Nothing to write" in _without_paths(f"{r.stderr or ''}\n{r.stdout or ''}", p, mie):
        return p        # no metadata at all: there is nothing to lose
    raise RuntimeError(f"exiftool could not read the metadata of {os.path.basename(p)} "
                       f"or write its copy in the temp folder (a '%' in its path "
                       f"sends it through that copy): "
                       f"{g._stderr_tail(r.stderr or r.stdout) or f'exit {r.returncode}, no message'}")


# What ExifTool says when it could not parse a file's XMP packet or one of
# its boxes/segments (the owner's decision #11, R2 of the 2026-11-30 audit):
# it then answers exit 0 with the tags of that part MISSING, which a reader
# took for "the file has none". Lower case, matched in a message; a
# "[minor]" message never counts (ExifTool's own word for "harmless").
# Surveyed on every fixture (R2): no intact photo gives one of these; an
# EXIF oddity of an intact JPEG ("Invalid PrintIM header", "Bad offset for
# IFD1 ...") stays out, and so does "JPEG format error" (a JPEG cut in its
# image data: the metadata before the cut was read, and a damaged export is
# replaced with a warning under --overwrite, review 261127 S1). "Invalid XMP
# data" only, never any "invalid xmp": a UTF-16 packet gives "Invalid XMP
# encoding marker" and is read in full (F3-1/p12's control). The two
# "Missing ... terminator" are the XMP parser's other ways of giving up
# (XMP.pm, next to "XMP format error": a packet cut inside a CDATA section or
# a comment).
# "Corrupted PNG image" (2.31.1-dev11, the second review of R2): a PNG cut
# INSIDE a metadata chunk before its image data — its XMP was not read and the
# file was "answered, no mark". Surveyed again on every fixture (R8a): no
# intact PNG or JPEG gives it.
_EXIFTOOL_UNREADABLE = ("xmp format error", "empty xmp", "invalid xmp data", "truncated",
                        "error reading", "missing cdata terminator",
                        "missing comment terminator", "corrupted png image")
# "Truncated PNG image" (or "... IEND chunk") is "JPEG format error"'s twin:
# a PNG cut in its IMAGE data, its metadata chunks before the cut read in
# full. Left out like it (the review of R2): with "truncated" alone a cut PNG
# export was "unread" and refused, where the 261127 decision replaces a
# damaged export with a WARNING under --overwrite, as it still did a JPEG.
_EXIFTOOL_IMAGE_CUT = re.compile(r"truncated png (?:image|iend chunk)")


def _without_paths(text, *paths) -> str:
    """`text` (bytes are read as UTF-8) without any spelling of `paths`
    (A-1, 2.31.1-dev11): a tool's message names the file, and a file or a
    folder called "truncated scan" or "[minor] scans" was judged as the
    message. ExifTool writes a path with "/" where the caller gave "\\", so
    each path is taken out as given AND as its absolute path, each with and
    without the "\\\\?\\" (or "\\\\?\\UNC\\") prefix, every run of separators
    matching either kind, letters in any case, the longest first. Only whole
    paths: never a file name or a folder alone — a folder named "xmp" would
    take out part of a real message. Pure."""
    if isinstance(text, (bytes, bytearray)):
        text = bytes(text).decode("utf-8", "replace")
    text = "" if text is None else str(text)
    if not text:
        return text
    spellings = set()
    for p in paths:
        if p is None:
            continue
        s = str(p)
        if not s:
            continue
        forms = {s}
        try:
            forms.add(os.path.abspath(s))
        except (OSError, ValueError):
            pass
        for f in list(forms):
            if f.startswith("\\\\?\\UNC\\"):
                forms.add("\\\\" + f[len("\\\\?\\UNC\\"):])
            elif f.startswith("\\\\?\\"):
                forms.add(f[len("\\\\?\\"):])
            elif f.startswith("\\\\"):
                forms.add("\\\\?\\UNC\\" + f[2:])
            else:
                forms.add("\\\\?\\" + f)
        spellings.update(f for f in forms if f.strip("\\/ "))
    for s in sorted(spellings, key=len, reverse=True):
        parts = re.split(r"[\\/]+", s)
        pattern = r"[\\/]+".join(re.escape(x) for x in parts)
        text = re.sub(pattern, "", text, flags=re.IGNORECASE)
    return text


# ExifTool's own word for "harmless", at the START of a message only (after
# an optional "Warning:" / "Error:"): "[minor]" anywhere in a line was also a
# folder named "[minor] scans" (A-1, 2.31.1-dev11).
_EXIFTOOL_MINOR = re.compile(r"^\s*(?:(?:warning|error)\s*:\s*)?\[minor\]", re.IGNORECASE)


def _exiftool_unreadable(text):
    """The ExifTool message in `text` (a stderr text, a JSON Warning value or
    a list of them) that says the XMP or a box/segment of the file could not
    be parsed (_EXIFTOOL_UNREADABLE), or None. One copy for every reader
    (decision #11): such an answer is "cannot tell", never "no tag". A
    "[minor]" message never matches (_EXIFTOOL_MINOR: the word at the start
    of the message), nor a PNG cut in its image data (_EXIFTOOL_IMAGE_CUT).
    A caller with a stderr text that may name a file takes the paths out
    first (_without_paths)."""
    if not text:
        return None
    for item in (text if isinstance(text, (list, tuple)) else [text]):
        for line in str(item).splitlines():
            low = line.lower()
            if _EXIFTOOL_MINOR.match(line) or _EXIFTOOL_IMAGE_CUT.search(low):
                continue
            if any(p in low for p in _EXIFTOOL_UNREADABLE):
                return line.strip()
    return None


# The options that put EVERY warning and error of a file into its JSON entry
# (_plain_entry reads them back). -Warning alone gives the FIRST warning
# only: a harmless one of the EXIF ("Invalid PrintIM header", "[minor]
# Unrecognized MakerNotes" — the Exif box comes before the XMP box) hid the
# "XMP format error" behind it, and such a file was "answered, no marker"
# again (the review of R2; measured on ExifTool 13.59). -G4 names the copies
# of a tag ("Copy1:Warning", ...) and so keeps them all.
_ALL_WARNINGS_ARGS = ("-G4", "-Warning", "-Error")
_G4_KEY = re.compile(r"(?:Copy(\d+))?:(.+)", re.S)


def _plain_entry(entry):
    """In place, and returned: one file's JSON entry asked with
    _ALL_WARNINGS_ARGS under the tag names an entry has without -G4. The
    first copy of a tag (":Relation", else the lowest "CopyN:Relation") takes
    the plain name — the one ExifTool gives without -G4; "Warning" and
    "Error" become the list of ALL the file's messages, in order (absent
    when there is none). An entry that already has plain names (a test's
    stand-in, a second call) stays as it is."""
    if not isinstance(entry, dict):
        return entry
    copies = []
    for key in list(entry):
        m = _G4_KEY.fullmatch(key) if isinstance(key, str) else None
        if m:
            copies.append((int(m.group(1) or 0), m.group(2), entry.pop(key)))
    said = {}
    for name in ("Warning", "Error"):
        if name in entry:
            value = entry.pop(name)
            said[name] = list(value) if isinstance(value, (list, tuple)) else [value]
    for _n, name, value in sorted(copies, key=lambda c: c[0]):
        if name in ("Warning", "Error"):
            said.setdefault(name, []).extend(
                value if isinstance(value, (list, tuple)) else [value])
        else:
            entry.setdefault(name, value)
    for name, values in said.items():
        values = [v for v in values if v not in (None, "")]
        if values:
            entry[name] = values
    return entry


def _batch_entry_unreadable(entry):
    """Why a batch entry (one file's JSON from a head with _ALL_WARNINGS_ARGS,
    through _plain_entry) is not an answer: its Error, or a Warning
    _exiftool_unreadable knows; None for a clean answer."""
    if not isinstance(entry, dict):
        return None
    err = entry.get("Error")
    if err:
        return " | ".join(str(e) for e in err) if isinstance(err, (list, tuple)) else str(err)
    return _exiftool_unreadable(entry.get("Warning"))


_SOURCE_TAG_ARGS = ["-j", "-s", "-s", "-XMP-xmp:CreatorTool", "-XMP-dc:Relation",
                    "-IFD0:ResolutionUnit#", "-IFD0:XResolution#", "-IFD0:YResolution#",
                    "-XMP-exif:PixelXDimension", "-XMP-exif:PixelYDimension",
                    # R2 (A-012): ExifTool prints a file's warnings on stderr
                    # only when it found NONE of the tags asked; with the EXIF
                    # resolution there, an XMP it could not parse said
                    # nothing. Asked, the warnings are in the JSON (measured)
                    # — all of them with -G4 (_ALL_WARNINGS_ARGS; -Error is
                    # left out: a non-zero exit already raises).
                    "-G4", "-Warning"]
# Files changed less than this long ago are never answered from the cache: a
# same-size rewrite inside a coarse clock tick (2 s on FAT) keeps the key.
_SOURCE_TAGS_SETTLED = 5.0


def _source_tags(g, jxl_path) -> dict:
    """exiftool's JSON entry of one file for _SOURCE_TAG_ARGS (the XMP
    CreatorTool and Relation the colour and provenance code reads, the EXIF
    resolution a JPEG derivative carries over, the XMP pixel dimensions a
    resized one rewrites). Raises on failure: no answer, a non-zero exit, or
    a message that the XMP or a box could not be parsed (A-012,
    _exiftool_unreadable) — and then nothing is cached.

    One process answers all of them, and the entry is kept for the run in
    the script's _SOURCE_TAGS_CACHE (when it has one) while the file keeps its
    path, size and modification time and has not just been written (#680): a
    derivative asked its master the same question up to three times, an
    exiftool process each."""
    p = Path(jxl_path)
    cache = getattr(g, "_SOURCE_TAGS_CACHE", None)
    key = None
    if cache is not None:
        try:
            st = p.stat()
            if time.time() - st.st_mtime > _SOURCE_TAGS_SETTLED:
                key = (os.path.normcase(os.path.abspath(str(p))), st.st_size, st.st_mtime_ns)
        except OSError:
            key = None
        if key is not None:
            hit = cache.get(key)
            if hit is not None:
                return hit
    r = g._run_exiftool_argfile(_SOURCE_TAG_ARGS + [str(p)], timeout=g.EXIFTOOL_TIMEOUT)
    if not r.stdout or r.returncode != 0:
        raise RuntimeError(f"exiftool could not read {p.name} (rc={r.returncode})"
                           + (f": {g._stderr_tail(r.stderr)}" if r.stderr else ""))
    # A-012 (decision #11): an XMP ExifTool could not parse answers exit 0
    # with the tags missing — "cannot tell", never "no token". The warning is
    # in the entry (-Warning) or on stderr (the file's own name taken out of
    # ExifTool's " - <path>" first).
    entry = _plain_entry(json.loads(r.stdout)[0])
    _why = (_exiftool_unreadable(entry.pop("Warning", None))
            or _exiftool_unreadable(_without_paths(r.stderr, p)))
    if _why:
        raise RuntimeError(f"exiftool could not read the metadata of {p.name}: {_why}")
    if key is not None:
        if len(cache) >= 512:
            cache.clear()
        cache[key] = entry
    return entry


def _resized_dimension_lines(g, jxl_path, size) -> list:
    """exiftool lines a resized derivative of `jxl_path` writes for its new
    size (w, h): the EXIF ones always, the XMP ones only where the master
    carries them. The master's answer comes from _source_tags — its one read
    for the run (#680); this was an exiftool process of its own per
    derivative. A read that fails leaves the XMP ones out, as before."""
    nw, nh = size
    lines = [f"-ExifImageWidth={nw}", f"-ExifImageHeight={nh}"]
    try:
        entry = _source_tags(g, jxl_path)
    except Exception:
        entry = {}
    if entry.get("PixelXDimension") is not None:
        lines.append(f"-XMP-exif:PixelXDimension={nw}")
    if entry.get("PixelYDimension") is not None:
        lines.append(f"-XMP-exif:PixelYDimension={nh}")
    return lines


def _exif_resolution(g, jxl_path):
    """(ResolutionUnit, XResolution, YResolution) of the file's EXIF IFD0 as
    numbers, None for each one it does not have. Raises when the file cannot
    be read (_source_tags)."""
    entry = _source_tags(g, jxl_path)
    return (entry.get("ResolutionUnit"), entry.get("XResolution"), entry.get("YResolution"))


def _read_creator_and_relation(g, jxl_path: Path):
    """(creator_tool str, [relation tokens]) of one file. Raises on failure:
    a derivative whose source profile cannot be read must not be produced.
    Read with _source_tags (one process, kept for the run, #680)."""
    entry = _source_tags(g, jxl_path)
    rel = entry.get("Relation")
    tokens = [] if rel is None else [str(t).strip() for t in (rel if isinstance(rel, list) else [rel])]
    return str(entry.get("CreatorTool") or ""), tokens


def _xmp_block_args(g, path, tmp_dir) -> list:
    """exiftool lines copying `path`'s XMP into the target as one BLOCK.

    ["-tagsfromfile", path, "-XMP"] — unless the path has a '%', which
    exiftool would expand (#550, _exiftool_source). A MIE container does not
    carry the XMP as a block, so the raw packet is read (the source operand is
    not expanded) into tmp_dir and written back with -XMP<=. [] when the file
    has no XMP.
    """
    p = str(path)
    if "%" not in p:
        return ["-tagsfromfile", p, "-XMP"]
    r = g._run_exiftool_argfile(["-b", "-XMP", p], timeout=g.EXIFTOOL_TIMEOUT)
    if r.returncode != 0:
        raise RuntimeError(f"exiftool could not read the XMP of {os.path.basename(p)} "
                           f"(a '%' in its path): {g._stderr_tail(r.stderr)}")
    if not (r.stdout or "").strip():
        return []
    xmp = os.path.join(str(tmp_dir), "metadata_source.xmp")
    with open(xmp, "w", encoding="utf-8", newline="") as f:
        f.write(r.stdout)
    return [f"-XMP<={xmp}"]


def _origin_read_args(path):
    """The exiftool command _read_origin_inputs runs (and a prefetch may run
    for it)."""
    return ["-j", "-XMP-dc:Relation", "-XMP-dc:Description", "-EXIF:Software",
            "-XMP-xmpMM:HistoryParameters", "-G4", "-Warning", str(path)]


def _origin_unread(g, path):
    """The marks of an input could not be read (rc8, Fable's W3): its output
    gets no jxlphoto-origin — written only from a clean input, never guessed,
    and never again once that input is gone. The file is named in
    g._ORIGIN_UNREAD (state of the script, emptied per run), so a run that
    deletes keeps it (_origin_unread_of in each gate). Returns
    _read_origin_inputs' "cannot tell"."""
    g._ORIGIN_UNREAD.add(os.path.normcase(os.path.abspath(str(path))))
    g.logger.warning(f"  The marks of {Path(path).name} could not be read: its output gets no "
                     f"jxlphoto-origin" + (", and the file is kept" if g.DELETE_SOURCE else ""))
    return None, False


def _origin_unread_of(g, path) -> bool:
    """Was this input's origin read a failure this run (_origin_unread)?"""
    return os.path.normcase(os.path.abspath(str(path))) in g._ORIGIN_UNREAD


def _read_origin_inputs(g, path):
    """(dc:Relation tokens, has_record) of an INPUT file, for
    _origin_for_output. tokens is None when exiftool could not read the file
    (no answer, no entry for it, or an XMP it could not parse): the caller
    then writes no origin
    (unknown is never guessed) and a run that deletes keeps it
    (_origin_unread)."""
    try:
        r = g._run_exiftool_argfile(_origin_read_args(path), timeout=g.EXIFTOOL_TIMEOUT)
        if r.returncode != 0 or not r.stdout:
            return _origin_unread(g, path)
        data = json.loads(r.stdout)
        if not data:
            return _origin_unread(g, path)
        entry = _plain_entry(data[0])
    except Exception:
        return _origin_unread(g, path)
    # An XMP ExifTool could not parse (R2, A-090): "cannot tell", never a
    # clean input. -G4 -Warning is asked (every warning, _plain_entry): on
    # stderr they come only when none of the tags asked was found.
    if _batch_entry_unreadable(entry):
        return _origin_unread(g, path)
    rel = entry.get("Relation")
    values = [] if rel is None else (rel if isinstance(rel, list) else [rel])
    tokens = [str(v).strip() for v in values if str(v).strip()]
    hist = entry.get("HistoryParameters")
    hist = "\n".join(str(v) for v in (hist if isinstance(hist, list) else [hist or ""]))
    text = f"{entry.get('Description') or ''}\n{entry.get('Software') or ''}\n{hist}"
    return tokens, bool(g._ORIGIN_RECORD_RE.search(text))


# === The planning-time batch reads ===


def _exiftool_batch(g, paths, head, label, on_data, on_no_output=None, on_error=None,
                    on_done=None, strict=False, batch=400, progress=True):
    """The engine of the planning-time batch readers (refactor F7): `paths` in
    chunks of `batch`, ONE exiftool call per chunk (an argfile: the `head`
    lines, then the paths), EXIFTOOL_BATCH_TIMEOUT in all and stopped after
    EXIFTOOL_BATCH_STALL without new output (#537), progress under `label`
    (_batch_read_state / _batch_read_tick, #566). Nothing runs for no paths.

    Each reader keeps its own rules in callbacks, run where its code ran:
    on_data(chunk, r, entries) with the parsed JSON, inside the same try, so
    a surprise in it is handled like a failed batch; on_no_output(chunk, r)
    when exiftool printed nothing (or, with `strict`, also exited non-zero:
    a reader that reads a partial batch as unread); on_error(chunk, e) on any
    exception (a stall, a timeout, JSON cut short); on_done(chunk) after each
    chunk, whatever happened. progress=False: the reader reports its own
    progress (in on_done), and the engine's lines stay out.

    A JXL container is read from a metadata stub (#676, _batch_on_stubs):
    exiftool reads the whole JXL to answer any question (50 MB for a 48 MB
    master, -fast or not), so a run with nothing to do read the library in
    full (86 GB for one year of masters) before its first file.

    Every head also asks -G4 -Warning -Error (_batch_head; decision #11):
    with a list of tags ExifTool puts the warning that it could not parse a
    file's XMP into the JSON only when asked — and only the file's FIRST
    warning without -G4 — and the entry otherwise came back with the tag
    missing: "answered, no marker". Before on_data, each entry gets its plain
    tag names back (_plain_entry), each one that is not an answer
    (_batch_entry_unreadable) is reduced to its SourceFile and an Error
    naming why, and the Warning is taken out of every entry: each reader
    then writes ITS "cannot tell" for an Error entry, and none reads Warning
    or Error as data."""
    if not paths:
        return
    head = _batch_head(head)
    _prog = g._batch_read_state(label, len(paths)) if progress else None
    for i in range(0, len(paths), batch):
        chunk = paths[i:i + batch]
        if progress:
            g._batch_read_tick(_prog, i)
        try:
            stubbed = _batch_on_stubs(g, head, chunk)
            if stubbed is not None:
                r, data = stubbed
            else:
                r = _batch_exiftool(g, head, [str(p) for p in chunk])
                if not r.stdout or (strict and r.returncode != 0):
                    if on_no_output is not None:
                        on_no_output(chunk, r)
                    continue
                data = json.loads(r.stdout)
            _mark_unreadable_entries(data)
            on_data(chunk, r, data)
        except Exception as e:
            if on_error is not None:
                on_error(chunk, e)
        finally:
            if on_done is not None:
                on_done(chunk)


# Asked by every planning-time batch (_batch_head): see _exiftool_batch.
_BATCH_UNREADABLE_TAGS = _ALL_WARNINGS_ARGS


def _batch_head(head) -> tuple:
    """`head` with -G4, -Warning and -Error added (once)."""
    head = tuple(head)
    low = {str(a).lower() for a in head}
    return head + tuple(t for t in _BATCH_UNREADABLE_TAGS if t.lower() not in low)


def _mark_unreadable_entries(data) -> None:
    """In place, for _exiftool_batch: every entry gets its plain tag names
    (_plain_entry); one that is not an answer (_batch_entry_unreadable)
    becomes {SourceFile, Error: why}; the Warning key leaves every entry (no
    reader reads it as data)."""
    if not isinstance(data, list):
        return
    for entry in data:
        if not isinstance(entry, dict):
            continue
        why = _batch_entry_unreadable(_plain_entry(entry))
        entry.pop("Warning", None)
        if why:
            src = entry.get("SourceFile")
            entry.clear()
            if src is not None:
                entry["SourceFile"] = src
            entry["Error"] = why


def _batch_exiftool(g, head, names):
    """One exiftool call of _exiftool_batch over `names` (an argfile: the
    `head` lines, then the names), EXIFTOOL_BATCH_TIMEOUT in all and stopped
    after EXIFTOOL_BATCH_STALL without new output."""
    argfile = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False,
                                         dir=g.TEMP_DIR, encoding="utf-8",
                                         newline=chr(10)) as af:
            af.write(chr(10).join(list(head) + list(names)))
            af.write(chr(10))
            argfile = af.name
        return g._run_captured([g._get_exiftool_cmd(), "-@", argfile],
                               g.EXIFTOOL_BATCH_TIMEOUT, text=True,
                               stall=g.EXIFTOOL_BATCH_STALL)
    finally:
        if argfile:
            try:
                os.unlink(argfile)
            except OSError:
                pass


def _batch_on_stubs(g, head, chunk):
    """(r, entries) of one chunk of _exiftool_batch read from metadata stubs
    (#676), each entry's SourceFile the file the reader asked about; None
    when the chunk is read from its files exactly as before.

    Each JXL container gets a stub in a folder of TEMP_DIR, named by its
    place in the chunk (never after the file: a '%' or '[ ]' stays out of
    it): every box but the Explorer thumbnail, the codestream cut to its
    first bytes (_write_metadata_stub) — a few tens of KB. The batch readers
    ask only for metadata boxes and the codestream's header (ImageWidth/
    ImageHeight), never a file-system tag, and got the same answers from the
    stubs (117 real masters, five question sets, 2 929 MB read -> 10 MB). A
    file that cannot have one (not a well-formed container) is read itself in
    the same call. Anything less than a clean answer for every stub — a
    non-zero exit, an Error entry, a missing entry, a stall — returns None:
    the readers' "cannot tell" stays about the files, never about a stub. A
    stub's warning that its XMP or a box could not be parsed is not a clean
    answer either (R2; measured on every fixture JXL: a stub warns exactly
    when its file does)."""
    stub_dir = None
    try:
        names, stub_of = [], {}
        for k, p in enumerate(chunk):
            s = str(p)
            if s.lower().endswith(".jxl"):
                if stub_dir is None:
                    stub_dir = _new_folder_in(g.TEMP_DIR or tempfile.gettempdir(), "jxlstub_")
                stub = stub_dir / f"{k}.jxl"
                try:
                    _write_metadata_stub(s, stub, drop_thumbnail=True)
                except Exception:
                    names.append(s)
                    continue
                names.append(str(stub))
                stub_of[os.path.normcase(str(stub))] = s
            else:
                names.append(s)
        if not stub_of:
            return None
        try:
            r = _batch_exiftool(g, head, names)
            data = json.loads(r.stdout) if r.returncode == 0 and r.stdout else None
        except Exception:
            return None
        if not isinstance(data, list):
            return None
        seen = set()
        for entry in data:
            source = _plain_entry(entry).get("SourceFile") if isinstance(entry, dict) else None
            key = os.path.normcase(str(Path(source))) if source else None
            if key in stub_of:
                # An Error, or a warning that the XMP or a box could not be
                # parsed (R2): not a clean answer — the chunk is read from
                # its files, so "cannot tell" is about the file, never a stub.
                if _batch_entry_unreadable(entry):
                    return None
                entry["SourceFile"] = stub_of[key]
                seen.add(key)
        if len(seen) != len(stub_of):
            return None
        return r, data
    finally:
        if stub_dir is not None:
            shutil.rmtree(stub_dir, ignore_errors=True)


# The head of the batches that read dc:Relation (and the charset lines the
# readers always put after it).
_RELATION_BATCH_HEAD = ("-j", "-s", "-s", "-XMP-dc:Relation",
                        "-charset", "FileName=UTF8", "-charset", "UTF8")


def _read_source_markers_batch(g, outputs: list) -> dict:
    """{output path: {'src': id|None, 'srcsum': id|None}} in as few exiftool
    calls as possible — one per file would be minutes on a large library.
    A file that carries jxlphoto-codesum tokens also gets 'codesum': [the
    whole tokens] (round 115; _codesum_tokens_of reads it). In the same way,
    only for a file that carries the mark (round 128): 'depth' (the recorded
    BitsPerSample), 'icc' (True: its profile is recorded) and 'derived' (the
    recipe of the derivative it is, or was made from); round 129: 'origin'
    (jxlphoto-origin) and 'png_depth' (the bit depth of the PNG it was made
    from, its jxlphoto-pngchunks: such a JXL records no BitsPerSample).

    A file whose markers cannot be read comes back with both None, which the
    caller treats as "cannot prove anything": fail closed. It ALSO carries
    'unread': True — "cannot tell" is not "no marker" (X-A of the 2026-11-03
    audit): an overwrite guard that took a failed batch for a legacy,
    markerless archive let the overwrite through. Unread = the batch failed
    or stalled, or exiftool returned no entry (or an Error) for that file —
    an Error includes an XMP ExifTool could not parse (A-011: such a master
    read as "no marker", and every overwrite guard let it be written over).
    """
    markers = {str(o): {"src": None, "srcsum": None} for o in outputs}
    # normcase -> the exact key the caller will look up by.
    index = {os.path.normcase(str(o)): str(o) for o in outputs}
    answered = set()

    def on_data(chunk, r, data):
        # exiftool exits non-zero when it fails on ANY file of the batch but
        # still prints valid JSON for the rest — use what came back.
        for entry in data:
            src = entry.get("SourceFile")
            if src is not None and not entry.get("Error"):
                # Answered, with or without a Relation: a file with no
                # Relation at all is a real "no marker", not an unread one.
                answered.add(os.path.normcase(str(Path(src))))
            rel = entry.get("Relation")
            if src is None or rel is None:
                continue
            values = rel if isinstance(rel, list) else [str(rel)]
            info = {"src": None, "srcsum": None}
            for token in values:
                token = str(token).strip()
                if token.startswith(g.SRC_PREFIX):
                    info["src"] = token[len(g.SRC_PREFIX):]
                elif token.startswith(g.SRCSUM_PREFIX):
                    info["srcsum"] = token[len(g.SRCSUM_PREFIX):]
                elif token.startswith(DEPTH_MARK_PREFIX):
                    try:
                        info["depth"] = int(token[len(DEPTH_MARK_PREFIX):])
                    except ValueError:
                        pass
                elif token.startswith(ICC_PROFILE_PREFIX):
                    info["icc"] = True
                elif token.startswith(DERIVED_MARK_PREFIX):
                    info["derived"] = token[len(DERIVED_MARK_PREFIX):]
                elif token.startswith(ORIGIN_PREFIX):
                    info["origin"] = token[len(ORIGIN_PREFIX):]
                elif token.startswith(PNGCHUNKS_PREFIX):
                    _m = re.match(r"d(\d+)c", token[len(PNGCHUNKS_PREFIX):])
                    if _m:
                        info["png_depth"] = int(_m.group(1))
                elif token.startswith(CODESUM_PREFIX):
                    # Round 115: the integrity record, for _codesum_problem
                    # (a key only a file that carries one has).
                    info.setdefault("codesum", []).append(token)
            # normcase, like every other path comparison in the provenance
            # layer: exiftool can hand back a differently-cased drive letter
            # or flipped separators, and a lookup miss left the file with
            # both markers None. That reads downstream as "no marker at
            # all", so a file whose provenance is perfectly recorded was
            # refused with "written by an older version" — a reason that
            # sends the user looking for the wrong problem.
            key = os.path.normcase(str(Path(src)))
            if key in index:
                markers[index[key]] = info
            else:
                g.logger.warning(f"Provenance: marker read came back for a path "
                                 f"this run did not ask about, so it cannot be "
                                 f"matched | {src}")

    def on_no_output(chunk, r):
        g.logger.warning(f"Provenance: could not read markers for a batch of "
                         f"{len(chunk)} file(s) (rc={r.returncode})")

    def on_error(chunk, e):
        g.logger.warning(f"Provenance: marker batch failed ({e}); "
                         f"{len(chunk)} file(s) cannot be verified")

    def on_done(chunk):
        for o in chunk:
            if os.path.normcase(str(o)) not in answered:
                markers[str(o)]["unread"] = True
        answered.clear()

    _exiftool_batch(g, outputs, _RELATION_BATCH_HEAD, "Provenance markers", on_data,
                    on_no_output=on_no_output, on_error=on_error, on_done=on_done)
    return markers


def _read_derived_markers_batch(g, paths: list) -> dict:
    """{path str: label | None | False}: the jxlphoto-derived label, None when
    the file has no such token (NOT a derivative), False when it could not be
    read at all (unknown -> the caller must fail closed).

    Same batch engine as _read_source_markers_batch (_exiftool_batch): one
    exiftool call per 400 files instead of one per file.
    """
    markers = {str(o): False for o in paths}
    # normcase -> the exact key the caller will look up by.
    index = {os.path.normcase(str(o)): str(o) for o in paths}

    def on_data(chunk, r, data):
        for entry in data:
            src = entry.get("SourceFile")
            if src is None or entry.get("Error"):
                continue        # not an answer (R2): stays False, "cannot tell"
            key = os.path.normcase(str(Path(src)))
            if key not in index:
                continue
            rel = entry.get("Relation")
            label = None
            if rel is not None:
                values = rel if isinstance(rel, list) else [str(rel)]
                for token in values:
                    token = str(token).strip()
                    if token.startswith(g.DERIVED_XMP_PREFIX):
                        label = token[len(g.DERIVED_XMP_PREFIX):]
                        break
            markers[index[key]] = label

    def on_no_output(chunk, r):
        g.logger.warning(f"Derivative check: could not read markers for a batch "
                         f"of {len(chunk)} file(s) (rc={r.returncode})")

    def on_error(chunk, e):
        g.logger.warning(f"Derivative check: marker batch failed ({e}); "
                         f"{len(chunk)} file(s) cannot be verified")

    _exiftool_batch(g, paths, _RELATION_BATCH_HEAD, "Derivative markers", on_data,
                    on_no_output=on_no_output, on_error=on_error)
    return markers


def _verify_jxl_integrity(g, jxl_path: Path) -> bool:
    """Verify JXL file integrity before deleting source.

    Checks:
    1. File exists and size > 0
    2. File has valid JXL signature (0xFF 0x0A for bare JXL or ISOBMFF box)
    3. For container files: the box chain is walked and must be well-formed
       and end exactly at EOF — catches truncated/short-written files, which
       a signature-only check would accept.
    """
    if not jxl_path.exists():
        return False

    try:
        stat = jxl_path.stat()
        if stat.st_size == 0:
            return False

        # Check JXL signature (first 2 bytes for bare JXL, or first 12 for container)
        with open(jxl_path, 'rb') as f:
            header = f.read(12)

        if len(header) < 2:
            return False

        # Bare JXL starts with 0xFF 0x0A. Every output this toolkit produces
        # is a CONTAINER (exiftool always injects metadata boxes), so a bare
        # codestream at the delete gate means something went wrong mid-write —
        # and a bare file gets no structural validation at all, so a 2-byte
        # stub would pass. Refuse deletion: the source stays.
        if header[0:2] == b'\xff\x0a':
            g.logger.warning(f"Integrity check: bare codestream (no container boxes) — refusing | {jxl_path.name}")
            return False

        # Container format starts with 0x00 0x00 0x00 0x0C 0x4A 0x58 0x4C 0x20 0x0D 0x0A 0x87 0x0A
        if header != b'\x00\x00\x00\x0cJXL \r\n\x87\n':
            return False

        # Walk the ISOBMFF box chain; every box must be well-formed and the
        # chain must end exactly at EOF. A codestream box (jxlc/jxlp) must be
        # present — a metadata-only file must never pass the delete gate.
        #
        # A codestream split into jxlp boxes must also be WHOLE: each jxlp
        # starts with a 4-byte index counting up from 0, and the LAST one has
        # the high bit set (ISO/IEC 18181-2). A file cut exactly at a box
        # boundary is a well-formed chain that ends at EOF — only the missing
        # "last" bit tells it from a complete one. jxlc and jxlp never mix.
        file_size = stat.st_size
        i = 12
        has_codestream = False
        has_jxlc = False
        jxlp_next = 0
        jxlp_ended = False
        with open(jxl_path, 'rb') as f:
            while i < file_size:
                if i + 8 > file_size:
                    return False
                f.seek(i)
                box_header = f.read(8)
                size = int.from_bytes(box_header[0:4], "big")
                box_type = box_header[4:8]
                if box_type in (b"jxlc", b"jxlp"):
                    has_codestream = True
                head = 8
                if size == 1:
                    # Extended 64-bit size
                    if i + 16 > file_size:
                        return False
                    ext = f.read(8)
                    size = int.from_bytes(ext, "big")
                    if size < 16:
                        return False
                    head = 16
                elif size != 0 and size < 8:
                    return False
                if size != 0 and i + size > file_size:
                    return False
                if box_type == b"jxlc":
                    has_jxlc = True
                elif box_type == b"jxlp":
                    end = file_size if size == 0 else i + size
                    if jxlp_ended or end - (i + head) < 4:
                        return False
                    f.seek(i + head)
                    index = int.from_bytes(f.read(4), "big")
                    if (index & 0x7FFFFFFF) != jxlp_next:
                        return False
                    jxlp_next += 1
                    jxlp_ended = bool(index & 0x80000000)
                if size == 0:
                    # Box extends to end of file; must be the last one
                    i = file_size
                    break
                i += size
        if jxlp_next and (has_jxlc or not jxlp_ended):
            return False
        return has_codestream and i == file_size
    except (OSError, IOError):
        return False


# === Disk-full abort ===


# --- Ctrl+C (#702) ---------------------------------------------------------
_CTRL_C_REASON = "interrupted (Ctrl+C)"


# How long the main thread waits at most before it runs Python again (C4). On
# Windows Python runs a signal handler only when the main thread executes
# bytecode, and a wait of concurrent.futures (as_completed, wait, result, the
# pool's map) or a Popen.wait holds it until it returns: the Ctrl+C handler
# then ran only when a file completed, and the presses in between arrived as
# ONE call (measured 2026-11-27, Python 3.12 and 3.13) — a second press did
# not stop the run, and a file could start after the first. Before C4 the
# tools died of the press, which ended the wait. Every wait of the main
# thread while tools run goes through the two helpers below.
_WAIT_TICK = 0.25


def _as_completed(futures):
    """concurrent.futures.as_completed, read in waits of _WAIT_TICK: the
    calling thread runs Python between them, so a Ctrl+C handler runs within
    that time. Each future is yielded once, in the order they finish. One
    callback per future and a queue: a wait that walks the pending futures
    at every wake-up (concurrent.futures.wait in a loop) made a re-run of
    20 000 up-to-date files take 126 s instead of 8 (measured 2026-11-27)."""
    import queue
    done = queue.SimpleQueue()
    pending = set(futures)
    for fut in pending:
        fut.add_done_callback(done.put)
    left = len(pending)
    while left:
        try:
            fut = done.get(timeout=_WAIT_TICK)
        except queue.Empty:
            continue
        left -= 1
        yield fut


def _future_result(fut):
    """fut.result(), waited for in steps of _WAIT_TICK (see _as_completed)."""
    import concurrent.futures as cf
    while not fut.done():
        cf.wait((fut,), timeout=_WAIT_TICK)
    return fut.result()


@contextlib.contextmanager
def _ctrl_c_finishes_the_run(g, armed=True):
    """While a run converts, Ctrl+C latches the run's abort switch instead of
    raising (#702): no queued file starts — each comes back untouched, "not
    attempted", as after a full disk —, the files in progress finish, no
    source is deleted after it (every delete gate reads _interrupted), and
    the run prints its summary; main() then ends as an interrupt
    (_end_if_interrupted: the script exits 130). The pool's `with` used to
    wait for EVERY queued file and the run ended without a summary. Its
    cjxl/djxl/magick/ExifTool are started in a process group of their own
    (_own_group_for: ExifTool also in a hidden console of its own) and do
    not get the press: the files in progress finish. A
    second Ctrl+C stops at once: the handler kills them (_kill_live_children),
    and each file whose tool was killed is an error, its partial output
    removed, as always. That second press stops at once also after another
    abort was latched (a full disk): the press is its own flag,
    g._ctrl_c_seen, not the abort reason.
    Enter it after the run's _reset_abort, which clears that flag — or, to
    cover a planning that resets the latch itself (the transcoder's commands),
    enter it unarmed: until the run's _reset_abort arms it, a Ctrl+C stops at
    once, as in the planning of the other scripts. No lock in the handler: it
    runs in the main thread, which may hold _abort_lock. Only in the main
    thread (where handlers live); elsewhere the old behaviour stays."""
    import signal

    def on_ctrl_c(signum, frame):
        if g._ctrl_c_seen or not g._ctrl_c_armed:
            _kill_live_children(g)          # C4: they no longer get the press
            raise KeyboardInterrupt
        g._ctrl_c_seen = True
        if g._abort_reason is None:
            g._abort_reason = _CTRL_C_REASON
        g.logger.error("Interrupted (Ctrl+C): no new file starts and no source is deleted "
                       "from now on; the files in progress finish — an in-place "
                       "replacement in progress completes its swap — then the summary. "
                       "Ctrl+C again stops at once.")
    on_ctrl_c._jxlphoto_script = g._g     # _ctrl_c_handler_active

    # A run starts with no press: a flag left by an earlier run in the same
    # process (a test, a serve job) must not stop this one.
    g._ctrl_c_seen = False
    _stop = _script_get(g, "_STOP_TOOLS")
    if _stop is not None:
        _stop.clear()           # A-092: the latch of a press before this run
    g._ctrl_c_armed = bool(armed)
    installed, previous = False, None
    try:
        previous = signal.signal(signal.SIGINT, on_ctrl_c)
        installed = True
    except (ValueError, OSError):
        pass
    try:
        yield
    finally:
        if installed:
            try:
                signal.signal(signal.SIGINT, previous)
            except (ValueError, OSError):
                pass


def _ctrl_c_handler_active(g) -> bool:
    """Is this script's Ctrl+C handler (_ctrl_c_finishes_the_run) the one in
    place now? False off the main thread or when the signal cannot be read."""
    import signal
    try:
        handler = signal.getsignal(signal.SIGINT)
    except (ValueError, OSError, AttributeError):
        return False
    return getattr(handler, "_jxlphoto_script", None) is g._g


def _run_with_ctrl_c_held(fn, on_deferred=None):
    """Run fn() with Ctrl+C held: a press meanwhile waits until fn is done,
    then each press goes, in order, to the handler that was in place — the
    run's own (_ctrl_c_finishes_the_run: a first press latches the abort, a
    second one raises) or Python's (it raises). For a step that must never be
    cut in the middle: a multi-page group's deletes (rc8, #751, #762) and its
    in-place swap (#752). `on_deferred` runs before the presses are handed
    on (a line saying the press waited). Only in the main thread, where
    handlers live; elsewhere fn() runs as it is. Returns fn()'s result."""
    import signal
    pressed = []
    try:
        previous = signal.signal(signal.SIGINT, lambda s, f: pressed.append(s))
    except (ValueError, OSError):
        return fn()
    try:
        return fn()
    finally:
        try:
            signal.signal(signal.SIGINT, previous)
        except (ValueError, OSError):
            pass
        if pressed and on_deferred is not None:
            on_deferred()
        for _ in pressed:
            if callable(previous):
                previous(signal.SIGINT, None)
            elif previous != signal.SIG_IGN:
                raise KeyboardInterrupt


def _interrupted(g) -> bool:
    """Ctrl+C was pressed during this run (#702): the delete gates keep every
    source they have not deleted yet."""
    return bool(g._ctrl_c_seen)


def _end_if_interrupted(g) -> None:
    """After the summary of a run Ctrl+C stopped (#702): end it as the
    interrupt it was — the script's __main__ exits 130; a --serve process
    ends with 130 without answering that job (_serve_job re-raises it), as it
    did before, when the interrupt came after the job's whole queue."""
    if g._ctrl_c_seen:
        raise KeyboardInterrupt


def _interrupted_exit(g, where="outside the conversion (planning or the end-of-run steps)") -> int:
    """130, after one log line when a Ctrl+C ended the script outside the
    run's own handling (A-150, 2.31.1-dev12): a press during the planning —
    before the pool, where _ctrl_c_finishes_the_run is not in place or not
    armed yet — or while a serve process waits for its next job ended with
    no line at all, the log stopping at "Files found: 2". A run the handler
    finished (#702) already said it and printed its summary: nothing more.
    Only when the script's logger has a handler (setup_logger ran): before
    it, a line would go to stderr by logging's last resort. Each backend's
    __main__ and _serve call it; the exit code and the order of the handlers
    do not change."""
    if not getattr(g, "_ctrl_c_seen", False) and g.logger.handlers:
        try:
            g.logger.warning(f"Interrupted (Ctrl+C) {where}")
        except Exception:
            pass
    return 130


def _signal_abort(g, reason):
    """Latch the FIRST reason and announce it once.

    Racing workers all fail within milliseconds of each other, so the latch has
    to be first-wins: the earliest failure is the one that explains the run.
    """
    with g._abort_lock:
        if g._abort_reason is not None:
            return
        g._abort_reason = reason
    g.logger.error(f"ABORTING RUN: {reason}")
    # NOT "nothing was deleted": the delete gate runs after the pool drains,
    # so sources whose output was already written and verified BEFORE this
    # latched are still removed. That is safe — each one passed every gate —
    # but the old wording contradicted the very next line of the log.
    g.logger.error("  Queued files were NOT attempted. Sources already converted and "
                 "verified in this run may still be deleted below; nothing that was "
                 "not attempted is touched.")
    g.logger.error("  Free space, then re-run: sync mode resumes where this stopped.")


def _reset_abort(g):
    """Clear the latch. Called when a run starts (and by the tests).

    Also clears the per-run delete counters: they are run state exactly like the
    latch, and a second run in the SAME process (the test suite, or anything
    importing this module) inherited the first one's totals — so the summary
    reported deletions that this run never made.
    """
    # A Ctrl+C already pressed while this script's handler is in place stays
    # (#702, review M1): the transcoder enters the handler before its
    # planning and resets after it — a press during the scan or at the
    # confirmation used to be forgotten there, and the run converted (and
    # deleted) everything. Anywhere else (a run's start, a serve job, a test
    # calling a command directly) the reset clears it.
    active = _ctrl_c_handler_active(g)
    keep = bool(g._ctrl_c_seen) and active
    with g._abort_lock:
        g._abort_reason = _CTRL_C_REASON if keep else None
    if not keep:
        g._ctrl_c_seen = False
    if active:
        g._ctrl_c_armed = True          # the run's work starts here
    for _k in g._delete_stats:
        g._delete_stats[_k] = 0


def _aborted(g):
    """The reason the run gave up, or None while it is healthy."""
    return g._abort_reason


# === Staging holds ===


@contextlib.contextmanager
def _staging_hold(g, staging_dir):
    """Mark `staging_dir` as in use by this run while the block runs (#578).
    Reentrant; a no-op without a staging folder."""
    if not staging_dir:
        yield
        return
    key = os.path.normcase(os.path.abspath(str(staging_dir)))
    entry = g._STAGING_HOLDS.get(key)
    if entry is None:
        path = Path(staging_dir) / f"{g._STAGING_LIVE_PREFIX}{uuid.uuid4().hex}"
        fh = None
        try:
            Path(staging_dir).mkdir(parents=True, exist_ok=True)
            fh = open(path, "w+b")
            fh.write(str(os.getpid()).encode("ascii"))
            fh.flush()
            if not g._try_lock_nb(fh):
                raise OSError("the lock could not be taken")
            entry = [path, fh, 0]
        except OSError as e:
            g.logger.warning(f"Staging: could not mark {staging_dir} as in use ({e}) "
                           f"— a --clean-staging run started meanwhile may sweep "
                           f"this run's waiting outputs")
            if fh is not None:
                fh.close()
                try:
                    path.unlink()
                except OSError:
                    pass
            entry = [None, None, 0]
        g._STAGING_HOLDS[key] = entry
    entry[2] += 1
    try:
        yield
    finally:
        entry[2] -= 1
        if entry[2] <= 0:
            g._STAGING_HOLDS.pop(key, None)
            if entry[1] is not None:
                g._unlock_nb(entry[1])
                entry[1].close()
                try:
                    entry[0].unlink()
                except OSError:
                    pass


def _staging_used_by_another_run(g, staging_dir) -> bool:
    """True while another live process holds a `.jxlphoto-live-*` file in
    `staging_dir`. One nobody holds is from a run that died: it is removed."""
    own = {os.path.normcase(str(e[0])) for e in g._STAGING_HOLDS.values()
           if e[0] is not None}
    try:
        marks = [f for f in Path(staging_dir).iterdir()
                 if f.name.startswith(g._STAGING_LIVE_PREFIX)]
    except OSError:
        return False
    busy = False
    for f in marks:
        if os.path.normcase(str(f)) in own:
            continue
        try:
            fresh = time.time() - f.stat().st_mtime < g._STAGING_LIVE_GRACE_SECONDS
        except FileNotFoundError:
            continue
        except OSError:
            busy = True
            continue
        if fresh:
            busy = True             # just created: maybe not locked yet
            continue
        try:
            fh = open(f, "r+b")
        except FileNotFoundError:
            continue
        except OSError:
            busy = True             # cannot even open it: a live holder (fail closed)
            continue
        try:
            if not g._try_lock_nb(fh):
                busy = True
                continue
            g._unlock_nb(fh)
        finally:
            fh.close()
        try:
            f.unlink()
        except OSError:
            pass
    return busy


# === Source identity and planned outputs ===


PATH_ABSENT, PATH_PRESENT, PATH_UNREADABLE = "absent", "present", "unreadable"


def _path_state(path) -> str:
    """Round 122 (U-31): what is at `path`, in three words, for every check
    that decides to WRITE OVER or DELETE a file: "absent" (nothing there:
    FileNotFoundError, or a component of the path is a file), "present"
    (os.stat answered; a link whose target is gone counts too: something is
    there), "unreadable" (any other OSError -- access denied, a drive not
    ready, a name the system refuses -- or a ValueError such as a NUL in the
    name). `Path.exists()` and `os.path.exists` answer False for the last
    case (the first raises on some errors, the second never), and a
    "nothing there" that is really "cannot look" let a run write over a file
    it could not see or say a source was gone. A caller treats "unreadable"
    as the file's error or a KEEP, never as "absent"."""
    try:
        os.stat(path)
        return PATH_PRESENT
    except (FileNotFoundError, NotADirectoryError):
        try:
            os.lstat(path)          # a link whose target is gone: still a name
            return PATH_PRESENT
        except (FileNotFoundError, NotADirectoryError):
            return PATH_ABSENT
        except (OSError, ValueError):
            return PATH_UNREADABLE
    except (OSError, ValueError):
        return PATH_UNREADABLE


def _record_source_identity(g, path) -> None:
    """Remember a source's (size, mtime_ns) before this run reads it. The
    first record wins: a multi-page file is read page by page. Round 122
    (U-31): a stat that fails records None, "not read", which
    _source_changed_since_read answers as changed (it used to record nothing,
    the answer of a source this run never read: not changed)."""
    key = os.path.normcase(os.path.abspath(str(path)))
    if key in g._source_identity:
        return
    try:
        st = os.stat(path)
    except (OSError, ValueError):
        g._source_identity[key] = None
        return
    g._source_identity[key] = (st.st_size, st.st_mtime_ns)


def _source_changed_since_read(g, path) -> bool:
    """Is the file at `path` no longer the one this run recorded before
    reading it (rewritten, re-exported or replaced since)? A vanished file
    counts as changed, and so does one whose record could not be made
    (round 122, U-31: its stat failed). A source this run never recorded (an
    already-archived one admitted by --delete-skipped, which was never read)
    returns False: its own proof lives elsewhere in the gate."""
    key = os.path.normcase(os.path.abspath(str(path)))
    if key not in g._source_identity:
        return False
    rec = g._source_identity[key]
    if rec is None:
        return True
    try:
        st = os.stat(path)
    except (OSError, ValueError):
        return True
    return (st.st_size, st.st_mtime_ns) != rec


def _record_planned_outputs(g, pairs) -> None:
    """Remember the state of every output of `pairs` ((source, output)).
    The first record of a path wins."""
    for _src, out in pairs:
        key = os.path.normcase(os.path.abspath(str(out)))
        if key in g._planned_outputs:
            continue
        try:
            st = os.stat(out)
        except FileNotFoundError:
            g._planned_outputs[key] = None
        except OSError:
            g._planned_outputs[key] = False
        else:
            g._planned_outputs[key] = (st.st_size, st.st_mtime_ns)


def _output_changed_since_planned(g, final_path):
    """Why `final_path` must not be written now, or None. Not None when a
    file is there that is not the one this run planned over: one that
    appeared, one that changed, or one whose state could not be read at
    planning or cannot be read now (fail closed)."""
    key = os.path.normcase(os.path.abspath(str(final_path)))
    if key not in g._planned_outputs:
        return None
    rec = g._planned_outputs[key]
    try:
        st = os.stat(final_path)
    except FileNotFoundError:
        return None
    except OSError as e:
        return f"the output path could not be checked before the swap ({e})"
    if rec is None:
        return ("a file appeared at the output path after this run planned it "
                "(another run writing the same folder?)")
    if rec is False:
        return "the output path could not be read when this run planned it"
    if (st.st_size, st.st_mtime_ns) != rec:
        return ("the existing output changed after this run judged it "
                "(another run rewrote it?)")
    return None


def _swap_into_place(g, tmp_path, final_path) -> None:
    """Rename a verified temp over its final name — unless the final path is
    no longer what this run planned (#615). Raises RuntimeError on a refusal;
    the caller's handler removes the temp and reports the file as an error.
    An output planned as ABSENT is renamed without replacing on Windows
    (os.rename refuses an existing target there), so a file that appears
    between the check and the rename is not replaced either."""
    why = g._output_changed_since_planned(final_path)
    if why:
        raise RuntimeError(f"REFUSED to write {Path(final_path).name}: {why} — "
                           f"nothing was overwritten and the source is kept")
    key = os.path.normcase(os.path.abspath(str(final_path)))
    planned_absent = key in g._planned_outputs and g._planned_outputs[key] is None
    try:
        _rename_into_place(tmp_path, final_path, may_replace=not planned_absent)
    except FileExistsError:
        raise RuntimeError(
            f"REFUSED to write {Path(final_path).name}: a file appeared at the "
            f"output path after this run planned it (another run writing the "
            f"same folder?) — nothing was overwritten and the source is kept"
        ) from None


def _file_digest_cached(g, path) -> bytes:
    """sha256 of one file's bytes, remembered for this run."""
    try:
        st = os.stat(path)
        key = (os.path.normcase(str(path)), st.st_size, st.st_mtime_ns)
    except OSError:
        key = None
    if key is not None:
        hit = g._content_id_cache.get(key)
        if hit is not None:
            return hit
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    digest = h.digest()
    if key is not None:
        g._content_id_cache[key] = digest
    return digest


# === Tool commands and exiftool argfiles ===


def _get_exiftool_cmd(g):
    if g._exiftool_cmd is None:
        candidates = ["exiftool", "exiftool-k", "exiftool(-k)"]
        for cmd in candidates:
            if shutil.which(cmd) is not None:
                g._exiftool_cmd = cmd
                break
        else:
            g._exiftool_cmd = "exiftool"  # defer and let subprocess fail naturally
    return g._exiftool_cmd


def _get_cjxl_cmd(g):
    if g._cjxl_cmd is None:
        candidates = ["cjxl", "cjxl.exe"]
        for cmd in candidates:
            if shutil.which(cmd) is not None:
                g._cjxl_cmd = cmd
                break
    return g._cjxl_cmd


def _run_exiftool_argfile(g, args_lines, timeout=60):
    """Run exiftool with an argfile (UTF-8 + FileName charset). A read this
    thread prefetched with exactly these arguments (_prefetch_exiftool_reads)
    is answered from there, without starting exiftool.

    Using an argfile instead of raw argv avoids two Windows pitfalls:
    paths containing [ ] being treated as wildcards, and non-ASCII paths
    being decoded with the wrong codepage.
    Returns the CompletedProcess (stdout/stderr decoded as UTF-8, captured
    through temp files — see _run_captured).
    """
    kept = _prefetched_result(g, args_lines)
    if kept is not None:
        return kept
    # A kept-open ExifTool when there is one (EXIFTOOL_STAY_OPEN): the same
    # lines, the same answer, no process started.
    via = _exiftool_via_server(g, [list(args_lines)], timeout)
    if via is not None:
        return _unread_source_failed(g, args_lines, via[0])
    argfile = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False,
                                         dir=g.TEMP_DIR, encoding="utf-8", newline="\n") as af:
            argfile = af.name
            af.write(g._ARGFILE_CHARSET)
            if _script_get(g, "EXIFTOOL_IGNORE_MINOR"):
                # Only the decoder has this setting: -m makes exiftool write
                # past an error it calls minor (maker notes it cannot parse).
                af.write("-m\n")
            af.write("\n".join(str(a) for a in args_lines))
            af.write("\n")
        return _unread_source_failed(g, args_lines, g._run_captured(
            [g._get_exiftool_cmd(), "-@", argfile], timeout, text=True))
    finally:
        if argfile:
            try:
                os.unlink(argfile)
            except OSError:
                pass


def _jxlinfo_text(g, jxl_path):
    """`jxlinfo -v` output of a JXL (a header read, no decode), or None when
    jxlinfo is not installed, fails or times out. An answer is remembered
    while the file keeps its size and mtime."""
    exe = shutil.which("jxlinfo")
    if not exe:
        if "missing" not in g._JXLINFO_NOTES:
            g._JXLINFO_NOTES.add("missing")
            g.logger.warning("jxlinfo not found (it ships with libjxl, next to djxl): "
                           "before a delete, what a JXL holds (float, animated, "
                           "extra channels) is read from its header in Python; "
                           "when that cannot be read, the JXL is kept")
        return None
    try:
        _st = os.stat(jxl_path)
        key = (os.path.normcase(str(jxl_path)), _st.st_size, _st.st_mtime_ns)
    except OSError:
        key = None
    if key is not None:
        with g._JXLINFO_CACHE_LOCK:
            if key in g._JXLINFO_CACHE:
                return g._JXLINFO_CACHE[key]
    try:
        r = g._run_captured([exe, "-v", str(jxl_path)], g.EXIFTOOL_TIMEOUT, text=True)
    except Exception:
        return None
    text = (r.stdout or "") if r.returncode == 0 else None
    if key is not None and text is not None:
        with g._JXLINFO_CACHE_LOCK:
            if len(g._JXLINFO_CACHE) >= g._JXLINFO_CACHE_MAX:
                g._JXLINFO_CACHE.clear()
            g._JXLINFO_CACHE[key] = text
    return text


# === Run state and logs ===

# The run summary the jxl_photo.py wrapper reads (--summary-json): ONE line,
# this prefix + JSON, printed by each script's emit_summary_json. The wrapper
# totals a manifest's entries from it and pops these `extras` keys BY NAME for
# its "SOURCES DELETED" block, so each spelling lives here, once: a label
# changed on one side only dropped the deletions from that block silently
# (the recompressor's "deleted sources" once did).
SUMMARY_PREFIX = "##JXLSUM## "
SUMMARY_NEW_EXPORT = "Replaced by a new export (the old JXL set aside)"
SUMMARY_DELETED = "Sources deleted"
SUMMARY_DELETED_ARCHIVED = "Sources deleted (already archived)"
SUMMARY_KEPT = "Sources KEPT by a delete gate"
SUMMARY_REFUSED = "Refused (output belongs to another source)"
# Round 128 (#1111): not one of the keys popped by name; the wizard shows it
# in its general line.
SUMMARY_REFUSED_COPY = "Refused (a reduced copy of its own JXL)"
# Round 130: the same.
SUMMARY_OTHER_PHOTO = "Refused (the output name is another photo's)"

# MIME types named in the xmpMM:History entry (_history_args).
_HISTORY_MIME = {".tif": "image/tiff", ".tiff": "image/tiff",
                 ".jxl": "image/jxl", ".jpg": "image/jpeg",
                 ".jpeg": "image/jpeg", ".png": "image/png"}


def _memory_capped_workers(g, requested, max_pixels, distance, effort,
                           buffering=None, modular=False,
                           extra_bytes_per_pixel=0):
    """--workers lowered so `requested` parallel cjxl processes fit in memory.
    Logs the estimate; warns when it had to lower the count.

    extra_bytes_per_pixel: what each worker holds on the CALLER's side on top
    of its cjxl (the encoder's page array and PNG, #569)."""
    if g.WORKER_MEMORY_FRACTION <= 0:
        return requested
    if g.WORKER_MEMORY_LIMIT not in g._MEMORY_LIMITS:
        g.logger.warning(f"WORKER_MEMORY_LIMIT = {g.WORKER_MEMORY_LIMIT!r} is not one of "
                       f"{', '.join(g._MEMORY_LIMITS)} — using 'both'")
    pixels = max_pixels if max_pixels > 0 else g._UNKNOWN_IMAGE_PIXELS
    per_job = pixels * (g._cjxl_bytes_per_pixel(distance, effort, buffering, modular)
                        + extra_bytes_per_pixel)
    avail, budget = g._available_memory_bytes()
    if avail is None:
        g.logger.info("Memory: could not read the available memory — "
                    "--workers not capped")
        return requested
    cap = max(1, int(avail * g.WORKER_MEMORY_FRACTION // per_job))
    workers = min(requested, cap)
    if modular and distance > 0:
        kind = "modular"
    elif g._cjxl_whole_image(distance, effort, buffering):
        kind = "whole-image"
    else:
        kind = "streaming"
    _extra = (f", incl. ~{pixels * extra_bytes_per_pixel / 2**30:.1f} GB in Python"
              if extra_bytes_per_pixel > 0 else "")
    g.logger.info(f"Memory: ~{per_job / 2**30:.1f} GB per worker ({kind} encode, "
                f"{pixels / 1e6:.0f} MP, d={distance} e={effort}{_extra}) | "
                f"{avail / 2**30:.1f} GB available ({budget}) | workers {workers}")
    if cap < requested:
        hint = ""
        if kind == "whole-image" and effort >= 8:
            # Measured (cjxl 0.12, docs/README_jxl_recompressor.md, "Streaming
            # vs whole-image"): streaming skips the extra effort-9 work.
            hint = (" This distance/effort makes cjxl encode the whole image at "
                    "once. --buffering 1 would stream it, but a streamed effort "
                    "8+ encode is effort 7's file (~8% larger): for a light run "
                    "use effort 7 instead.")
        elif kind == "whole-image":
            hint = (" This distance/effort makes cjxl encode the whole image at "
                    "once; --buffering 1 keeps it streaming (~3x less memory, "
                    "files ~1.5% larger, same quality).")
        g.logger.warning(f"--workers {requested} reduced to {cap}: {requested} cjxl "
                       f"processes at ~{per_job / 2**30:.1f} GB each would not "
                       f"fit in the {avail / 2**30:.1f} GB "
                       f"{g._MEMORY_BUDGET_TEXT[budget]} (WORKER_MEMORY_FRACTION="
                       f"{g.WORKER_MEMORY_FRACTION}, WORKER_MEMORY_LIMIT="
                       f"{g.WORKER_MEMORY_LIMIT}).{hint}")
    return workers


def _jxl_thumb_installed(g) -> bool:
    """True when jxl-thumb is Explorer's thumbnail handler for .jxl for this
    Windows user (one registry read per run). JXLPHOTO_JXL_THUMB=1/0
    overrides the check — for the test suite, and for a run whose thumbnails
    are meant for another user or PC."""
    env = os.environ.get("JXLPHOTO_JXL_THUMB")
    if env in ("0", "1"):
        return env == "1"
    if not g._jxl_thumb_seen:
        found = False
        if os.name == "nt":
            try:
                import winreg
                for sub in g._JXL_THUMB_HANDLER_KEYS:
                    try:
                        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, sub) as key:
                            value = str(winreg.QueryValue(key, None) or "").strip()
                    except OSError:
                        continue
                    if value:
                        found = value.upper() == g._JXL_THUMB_CLSID
                        break
            except Exception:
                found = False
        g._jxl_thumb_seen.append(found)
    return g._jxl_thumb_seen[0]


def _history_mime(path):
    """MIME type of a path for the History entry, or None. A staging temp
    '<uuid>_<name>.tmp' is named by the extension before '.tmp'."""
    p = Path(str(path))
    if p.suffix.lower() == ".tmp":
        p = Path(p.stem)
    return _HISTORY_MIME.get(p.suffix.lower())


def _sharpen_args(g, preset, sigma=None, gain=None, threshold=None, grey=False):
    """ImageMagick args for output sharpening, or [] for none. Colour images are
    sharpened on the Lab L channel only (no colour fringes); a grey image has a
    single channel and is sharpened directly. `-colorspace Lab ... -colorspace
    sRGB` DROPS the ICC profile — the caller must re-assign the output profile
    right after these args (verified: pixels stay identical)."""
    if not preset or preset == "none":
        return []
    p = dict(g.SHARPEN_PRESETS[preset])
    if sigma is not None:
        p["sigma"] = float(sigma)
    if gain is not None:
        p["gain"] = float(gain)
    if threshold is not None:
        p["threshold"] = float(threshold)
    op = f"0x{p['sigma']}+{p['gain']}+{p['threshold']}"
    if grey:
        return ["-unsharp", op]
    return ["-colorspace", "Lab", "-channel", "R", "-unsharp", op, "+channel",
            "-colorspace", "sRGB"]


def next_count(g):
    with g.counter_lock:
        g._counter["done"] += 1
        return g._counter["done"], g._counter["total"]


def _log_gen_notes_once(g, stored: int, counted: int) -> None:
    """Divergence between the stored gen= and the chain length is information,
    not an error (max() already kept the safer value) — log it once per run,
    not per file. Legacy files (no gen= token, stored == 0) are the normal
    case and never count as divergence.
    """
    if stored and stored != counted and not g._gen_divergence_logged:
        g._gen_divergence_logged = True
        g.logger.info("At least one file's stored gen= disagrees with its cjxl "
                    "chain length — kept the larger (safer) value; the field "
                    "was corrected on the restamp.")


def _log_settings_overlay(g) -> None:
    """The overlay's audit lines (setup_logger calls it): which file and which
    settings it changed, and every entry it refused."""
    result = _script_get(g, "_SETTINGS_OVERLAY") or {}
    if result.get("applied"):
        g.logger.info(f"Script settings overlay: {result['path']}: "
                    f"{len(result['applied'])} value(s): {', '.join(result['applied'])}")
    for warning in result.get("warnings", ()):
        g.logger.warning(f"Script settings overlay: {warning}")


def _other_tool_output_folders(g) -> tuple:
    """(names, suffixes, masters), lowercased: the JXL OUTPUT folders of the
    OTHER tools (_OTHER_TOOL_FOLDER_SOURCES, _OTHER_TOOL_FIXED_FOLDERS,
    _OTHER_TOOL_SUFFIX_SOURCES) — each configured value AND its shipped
    default — and the folders the encoder writes masters into
    (_MASTER_FOLDER_SOURCES, same rule), which are never among them: masters
    are what these modes are for, and a name both tools use (converted_jxl)
    must keep its masters. Read from the siblings' settings once (X-B of the
    2026-11-03 audit; the encoder's _decoder_output_folders is the mirror),
    then cached."""
    if g._other_tool_folders_cache is None:
        wanted = {}
        for script, setting, _default in (g._OTHER_TOOL_FOLDER_SOURCES
                                          + g._OTHER_TOOL_SUFFIX_SOURCES
                                          + g._MASTER_FOLDER_SOURCES):
            wanted.setdefault(script, set()).add(setting)
        read = {s: g._sibling_str_settings(s, n) for s, n in wanted.items()}

        def _values(script, setting, default):
            got = (read.get(script) or {}).get(setting) or ""
            return {v.strip().lower() for v in (got, default) if v.strip()}

        masters = set()
        for src in g._MASTER_FOLDER_SOURCES:
            masters |= _values(*src)
        names = {n.lower() for n in g._OTHER_TOOL_FIXED_FOLDERS}
        for src in g._OTHER_TOOL_FOLDER_SOURCES:
            names |= _values(*src)
        suffixes = set()
        for src in g._OTHER_TOOL_SUFFIX_SOURCES:
            suffixes |= {"_" + v for v in _values(*src)}
        names -= masters
        g._other_tool_folders_cache = (frozenset(names), frozenset(suffixes),
                                     frozenset(masters))
    return g._other_tool_folders_cache


def _log_rejected_file(g, file_path, reason):
    """Log rejected files to Logs/<script>/rejected_files.log for easy review."""
    try:
        rej_dir = g.LOG_DIR
        rej_dir.mkdir(parents=True, exist_ok=True)
        rej_file = rej_dir / "rejected_files.log"
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        # Locked: called from worker threads; concurrent appends would interleave.
        with g._rejected_log_lock:
            with open(rej_file, "a", encoding="utf-8") as f:
                f.write(f"{timestamp} | {reason} | {file_path}\n")
    except Exception:
        pass


# === Pixel verification ===


def _decode_jxl_for_verify(g, jxl_path: Path, tmp_dir: Path,
                           require_original_space=False):
    """Decode a JXL back to pixels. Raises on any failure — a verification that
    cannot run must never read as a verification that passed.

    require_original_space: also raise when djxl did not return the pixels in
    the file's own colour space (a lossy ICC blob decodes to linear sRGB), so
    a comparison against the SOURCE pixels says why it cannot run (#584).

    The pixels come from a PAM djxl writes to stdout, read into memory
    (#673): the same arrays as the PNG it used to write to tmp_dir (117 of
    117 real masters), without the PNG — 236 MB written and 8.7 s of libpng
    deflate inside djxl for a 45 MP page, most of a deleting run's time. A
    PAM _pam_array cannot carry (a 12-bit file: the PNG holds it scaled to 16
    bits) is decoded to the PNG, as before — and so is a file djxl writes no
    PAM for at all (32-bit float samples, #683): only the PNG decode's own
    failure raises, as it did before #673."""
    # The Explorer thumbnail's decode of this very codestream, when the encoder
    # kept it (one decode per page while --verify-roundtrip checks each page):
    # same pixels, same profiles — they come from the codestream only.
    kept = _take_kept_decode(g, jxl_path)
    if kept is not None:
        arr = g._pam_array(kept[0])
        if arr is not None:
            if (require_original_space
                    and g._decoded_in_original_space(kept[1], kept[2]) is False):
                raise RuntimeError(
                    "lossy ICC blob: djxl decodes it to linear sRGB, so the pixel check "
                    "cannot compare it with the source — source kept "
                    "(ICC_PNG_STRATEGY 'cautious' never writes such files)")
            return arr
    icc_args, out_icc, orig_icc = (g._djxl_icc_args(tmp_dir) if require_original_space
                                   else ([], None, None))
    # The encoder's and the recompressor's codec timeout; the transcoder's
    # (round 114: its delete gate decodes too) and the decoder's (round 130)
    # have other names.
    timeout = (_script_get(g, "CJXL_TIMEOUT") or _script_get(g, "CODEC_TIMEOUT")
               or _script_get(g, "DJXL_TIMEOUT"))
    r = g._run_to_memory(["djxl", str(jxl_path), "-", "--output_format=pam"] + icc_args,
                         timeout)
    arr = g._pam_array(r.stdout) if r.returncode == 0 and r.stdout else None
    if arr is None:
        png_path = tmp_dir / "verify.png"
        r = g._run_captured(["djxl", str(jxl_path), str(png_path)] + icc_args, timeout)
        if r.returncode != 0 or not png_path.exists():
            raise RuntimeError(f"djxl: {g._stderr_tail(r.stderr)}")
    if require_original_space and g._decoded_in_original_space(out_icc, orig_icc) is False:
        raise RuntimeError(
            "lossy ICC blob: djxl decodes it to linear sRGB, so the pixel check "
            "cannot compare it with the source — source kept "
            "(ICC_PNG_STRATEGY 'cautious' never writes such files)")
    if arr is not None:
        return arr
    # imagecodecs, never PIL: PIL silently quantises 16-bit RGB/RGBA PNGs to
    # 8-bit, which would make every lossless comparison fail for a reason that
    # has nothing to do with the encode. Checked up front in main().
    import imagecodecs
    return imagecodecs.png_decode(png_path.read_bytes())


def _canon_for_compare(g, a):
    """Both sides of the comparison in one shape/dtype convention.

    The encoder feeds cjxl a 3D array (2D pages get a trailing axis) and
    promotes 8-bit to 16-bit with *257; djxl gives back 2D for a grayscale JXL.
    Squeeze the single-channel axis away on both so a grayscale page compares
    as (H, W) either way.

    Only uint8 and uint16 are compared (U-32, round 113): any other dtype
    raises TypeError. A cast of a float page (0..1) or of signed samples to
    uint16 gave numbers that are not the picture — a float TIFF of values
    below 1 became all zeros and matched a black JXL "pixel-identical". The
    callers run this inside the try that turns a failure into "could not
    verify" (no verdict: the source is kept, the JXL is never renamed).
    """
    return _canon_pixels(a)


def _canon_pixels(a):
    """_canon_for_compare without the script (round 114: the transcoder, which
    imports numpy only for its delete gate, compares with it too)."""
    import numpy as np
    if a.dtype not in (np.uint8, np.uint16):
        raise TypeError(f"cannot compare {a.dtype} samples (uint8 or uint16 only)")
    if a.ndim == 3 and a.shape[2] == 1:
        a = a[:, :, 0]
    if a.dtype == np.uint8:
        return a.astype(np.uint16) * 257
    return a


# ---------------------------------------------------------------------------
# A TIFF read with the standard library only (round 113: U-01, U-05, U-11)
# ---------------------------------------------------------------------------
# Ported from tiff-workflow's tiff_workflow/tiffraw.py (read_structure,
# _read_ifd, numbers, _chunks, _inflated_size, check_deflate; its audit
# rounds 36-37). The two repositories do not import each other: a fix in one
# is ported to the other by hand.
#
# Why: tifffile pads a strip that is cut short or holds no bytes with zeros,
# and a chain of pages whose next IFD lies outside the file ends early — both
# only on tifffile's own logger, never as an exception. The encoder read such
# a TIFF, archived the black bands or fewer pages, compared the JXL with the
# SAME zeros read again ("pixel-identical") and deleted the TIFF; the decoder
# accepted a TIFF it wrote that tifffile "opens". This reader is the witness
# that is not the tool of the path: anything it does not understand is a
# _RawTiffError, and no other exception leaves it (fail closed).
#
# It never follows SubIFDs (330) nor the EXIF/GPS/Interop pointers: only the
# main chain of IFDs, one per page (_raw_ifd reads one of those on request).

_RAW_TIFF_MAX_VALUE = 64 * 1024 * 1024     # larger values keep offset + size only
_RAW_TIFF_MAX_PAGES = 65535
# Bytes per element of each TIFF field type (TIFF 6.0 + BigTIFF).
_RAW_TIFF_TYPE_SIZES = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8,
                        11: 4, 12: 8, 13: 4, 16: 8, 17: 8, 18: 8}
_RAW_TIFF_STRUCT = {1: "B", 3: "H", 4: "I", 6: "b", 8: "h", 9: "i", 11: "f", 12: "d",
                    13: "I", 16: "Q", 17: "q", 18: "Q"}
_RAW_TIFF_DEFLATE = (8, 32946)


class _RawTiffError(Exception):
    """The file is not a TIFF _raw_tiff can vouch for: damaged, cut short, or a
    structure it does not understand."""


# type, count, value (bytes as stored, None when larger than
# _RAW_TIFF_MAX_VALUE), offset (where the value starts), size (bytes).
_RawTag = collections.namedtuple("_RawTag", "type count value offset size")
# offset of the IFD, where the pointer to it is stored, {code: _RawTag}, the
# IFD's next pointer (0 at the end of the chain).
_RawPage = collections.namedtuple("_RawPage", "offset pointer_at tags next_offset")
# "<" (II) or ">" (MM), BigTIFF or not, [_RawPage] in chain order, file size.
_RawTiff = collections.namedtuple("_RawTiff", "byteorder bigtiff pages file_size")


def _raw_read_at(f, offset, size, file_size):
    if offset < 0 or size < 0 or offset + size > file_size:
        raise _RawTiffError(f"a value at byte {offset} (+{size}) lies outside the file "
                            f"({file_size} bytes)")
    f.seek(offset)
    data = f.read(size)
    if len(data) != size:
        raise _RawTiffError(f"short read at byte {offset}")
    return data


def _raw_tiff(path):
    """The main chain of IFDs of a TIFF (classic or BigTIFF) as a _RawTiff.
    _RawTiffError on anything it does not understand: a bad header, an IFD or a
    value outside the file, a loop in the chain, more than
    _RAW_TIFF_MAX_PAGES pages — and on any other failure of the read (no other
    exception escapes)."""
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            file_size = f.tell()
            head = _raw_read_at(f, 0, 8, file_size) if file_size >= 8 else b""
            if len(head) < 8 or head[:2] not in (b"II", b"MM"):
                raise _RawTiffError("not a TIFF (no II/MM header)")
            bo = "<" if head[:2] == b"II" else ">"
            magic = struct.unpack(bo + "H", head[2:4])[0]
            if magic == 42:
                bigtiff = False
                first = struct.unpack(bo + "I", head[4:8])[0]
                pointer_at = 4
            elif magic == 43:
                bigtiff = True
                more = _raw_read_at(f, 8, 8, file_size)
                if struct.unpack(bo + "H", head[4:6])[0] != 8:
                    raise _RawTiffError("BigTIFF with an offset size other than 8")
                first = struct.unpack(bo + "Q", more)[0]
                pointer_at = 8
            else:
                raise _RawTiffError(f"not a TIFF (magic {magic})")
            pages = []
            seen = set()
            offset = first
            while offset:
                if offset in seen:
                    raise _RawTiffError(f"the chain of pages loops (page {len(pages) + 1} "
                                        f"points back at byte {offset})")
                if len(pages) >= _RAW_TIFF_MAX_PAGES:
                    raise _RawTiffError(f"more than {_RAW_TIFF_MAX_PAGES} pages")
                seen.add(offset)
                try:
                    page = _raw_ifd(f, bo, bigtiff, offset, pointer_at, file_size)
                except _RawTiffError as e:
                    raise _RawTiffError(f"page {len(pages) + 1}: {e}") from e
                pages.append(page)
                pointer_at = page.offset + (8 + 20 * len(page.tags) if bigtiff
                                            else 2 + 12 * len(page.tags))
                offset = page.next_offset
            if not pages:
                raise _RawTiffError("no page (the first IFD offset is 0)")
            return _RawTiff(bo, bigtiff, pages, file_size)
    except (_RawTiffError, MemoryError):
        # Out of memory says nothing about the file: never "damaged".
        raise
    except OSError as e:
        # Fix pass 3 of round 127 (m1): READ_ERROR_PREFIX, the environment.
        raise _RawTiffError(f"{READ_ERROR_PREFIX} ({e})") from e
    except Exception as e:
        raise _RawTiffError(f"cannot parse the file ({type(e).__name__}: {e})") from e


def _raw_ifd(f, bo, bigtiff, offset, pointer_at, file_size, check_next=True,
             allow_empty=False):
    """One IFD at `offset` of the open file `f` as a _RawPage (also the reader
    of an ExifIFD, GPS or Interop IFD). _RawTiffError when it does not parse.
    `check_next` False: the next-IFD pointer is not checked (an EXIF block's
    IFD1, which the metadata verifier never reads); `allow_empty`: an IFD of
    no entry is an empty one, not an error (an ExifIFD a program left
    empty)."""
    if bigtiff:
        n = struct.unpack(bo + "Q", _raw_read_at(f, offset, 8, file_size))[0]
        entry_size, head_size, ptr_size = 20, 8, 8
    else:
        n = struct.unpack(bo + "H", _raw_read_at(f, offset, 2, file_size))[0]
        entry_size, head_size, ptr_size = 12, 2, 4
    if n == 0 and allow_empty:
        return _RawPage(offset, pointer_at, {}, 0)
    if n == 0 or n > 4096:
        raise _RawTiffError(f"the IFD at byte {offset} has {n} entries")
    raw = _raw_read_at(f, offset + head_size, n * entry_size + ptr_size, file_size)
    tags = {}
    for i in range(n):
        e = raw[i * entry_size:(i + 1) * entry_size]
        if bigtiff:
            code, typ, count = struct.unpack(bo + "HHQ", e[:12])
            field = e[12:20]
            inline_max = 8
        else:
            code, typ, count = struct.unpack(bo + "HHI", e[:8])
            field = e[8:12]
            inline_max = 4
        if typ not in _RAW_TIFF_TYPE_SIZES:
            raise _RawTiffError(f"tag {code} of the IFD at byte {offset} has an unknown "
                                f"type {typ}")
        size = count * _RAW_TIFF_TYPE_SIZES[typ]
        entry_at = offset + head_size + i * entry_size
        if size <= inline_max:
            value = field[:size]
            at = entry_at + (12 if bigtiff else 8)
        else:
            at = struct.unpack(bo + ("Q" if bigtiff else "I"), field)[0]
            if at + size > file_size:
                raise _RawTiffError(f"tag {code} points outside the file")
            value = (_raw_read_at(f, at, size, file_size)
                     if size <= _RAW_TIFF_MAX_VALUE else None)
        if code in tags:
            raise _RawTiffError(f"tag {code} twice in the IFD at byte {offset}")
        tags[code] = _RawTag(typ, count, value, at, size)
    nxt = struct.unpack(bo + ("Q" if bigtiff else "I"), raw[n * entry_size:])[0]
    if check_next and nxt and nxt + head_size > file_size:
        raise _RawTiffError(f"the next page's IFD offset ({nxt}) lies outside the file "
                            f"({file_size} bytes): the chain of pages is cut")
    return _RawPage(offset, pointer_at, tags, nxt)


def _raw_numbers(tag, byteorder):
    """The values of a numeric tag as Python numbers (a RATIONAL as a float);
    None for a type that is not a number (ASCII, UNDEFINED) or a value not
    loaded."""
    if tag.value is None:
        return None
    if tag.type in (5, 10):
        fmt = "I" if tag.type == 5 else "i"
        vals = struct.unpack(byteorder + fmt * (2 * tag.count), tag.value)
        out = []
        for i in range(0, len(vals), 2):
            num, den = vals[i], vals[i + 1]
            out.append(num / den if den else float("nan") if num else 0.0)
        return out
    code = _RAW_TIFF_STRUCT.get(tag.type)
    if code is None:
        return None
    return list(struct.unpack(byteorder + code * tag.count, tag.value))


def _raw_ints(page, code, byteorder, default=None):
    t = page.tags.get(code)
    if t is None:
        return default
    vals = _raw_numbers(t, byteorder)
    if vals is None:
        raise _RawTiffError(f"tag {code} is not a number")
    return [int(v) for v in vals]


def _raw_segments(page, bo, idx):
    """[(offset, byte count, decoded bytes the segment must give at least, or
    None when that cannot be said)] of a page's strips or tiles.
    _RawTiffError when their number is not what the page's size asks for."""
    width = _raw_ints(page, 256, bo)
    height = _raw_ints(page, 257, bo)
    if not width or not height:
        raise _RawTiffError(f"page {idx + 1} has no size")
    w, h = width[0], height[0]
    if w <= 0 or h <= 0:
        raise _RawTiffError(f"page {idx + 1} is {w}x{h}")
    spp = (_raw_ints(page, 277, bo, [1]) or [1])[0]
    bits = _raw_ints(page, 258, bo, [1]) or [1]
    if len(bits) == 1 and spp > 1:
        bits = bits * spp
    if len(bits) != spp:
        raise _RawTiffError(f"page {idx + 1}: {len(bits)} BitsPerSample values for "
                            f"{spp} samples")
    planar = (_raw_ints(page, 284, bo, [1]) or [1])[0]
    planes = spp if planar == 2 else 1
    # YCbCr with subsampling stores fewer bytes than width x height x samples:
    # the count is checked, the size is not.
    photometric = (_raw_ints(page, 262, bo, [2]) or [2])[0]
    sub = _raw_ints(page, 530, bo, [2, 2]) if photometric == 6 else [1, 1]
    sized = list(sub[:2]) == [1, 1]
    if 322 in page.tags or 323 in page.tags:
        tile_w = _raw_ints(page, 322, bo)
        tile_h = _raw_ints(page, 323, bo)
        if not tile_w or not tile_h or tile_w[0] <= 0 or tile_h[0] <= 0:
            raise _RawTiffError(f"page {idx + 1}: TileWidth/TileLength missing or not positive")
        tw_, tl = tile_w[0], tile_h[0]
        offsets = _raw_ints(page, 324, bo)
        counts = _raw_ints(page, 325, bo)
        if offsets is None or counts is None:
            raise _RawTiffError(f"page {idx + 1}: a tiled page without its tile offsets "
                                f"or byte counts")
        across = -(-w // tw_)
        down = -(-h // tl)
        if len(offsets) != across * down * planes or len(counts) != len(offsets):
            raise _RawTiffError(f"page {idx + 1}: {len(offsets)} tile offsets and "
                                f"{len(counts)} byte counts for "
                                f"{across}x{down}x{planes} tiles")
        out = []
        for i, (o, c) in enumerate(zip(offsets, counts)):
            plane_bits = bits[i // (across * down)] if planar == 2 else sum(bits)
            out.append((o, c, (-(-tw_ * plane_bits // 8) * tl) if sized else None))
        return out
    rps = (_raw_ints(page, 278, bo, [h]) or [h])[0]
    rps = min(max(rps, 1), h)
    offsets = _raw_ints(page, 273, bo)
    counts = _raw_ints(page, 279, bo)
    if offsets is None or counts is None:
        raise _RawTiffError(f"page {idx + 1}: no strip offsets or byte counts")
    per_plane = -(-h // rps)
    if len(offsets) != per_plane * planes or len(counts) != len(offsets):
        raise _RawTiffError(f"page {idx + 1}: {len(offsets)} strip offsets and "
                            f"{len(counts)} byte counts for {per_plane}x{planes} strips")
    out = []
    for i, (o, c) in enumerate(zip(offsets, counts)):
        plane_bits = bits[i // per_plane] if planar == 2 else sum(bits)
        row = -(-w * plane_bits // 8)
        rows = min(rps, h - (i % per_plane) * rps)
        out.append((o, c, row * rows if sized else None))
    return out


def _raw_inflated_size(f, at, count, chunk, idx, k):
    """The bytes the Deflate stream of `count` bytes at `at` inflates to; it
    must reach its end (zlib then checks its Adler-32)."""
    d = zlib.decompressobj()
    total = 0
    left = count
    f.seek(at)
    try:
        while left > 0 and not d.eof:
            data = f.read(min(chunk, left))
            if not data:
                raise _RawTiffError(f"page {idx + 1}: strip/tile {k} is cut short")
            left -= len(data)
            while data and not d.eof:
                total += len(d.decompress(data, chunk))
                data = d.unconsumed_tail
        while not d.eof:
            out = d.decompress(d.unconsumed_tail, chunk)
            if not out:
                break
            total += len(out)
        if not d.eof:
            total += len(d.flush())
    except zlib.error as e:
        raise _RawTiffError(f"page {idx + 1}: strip/tile {k} does not inflate ({e})") from e
    if not d.eof:
        raise _RawTiffError(f"page {idx + 1}: the Deflate stream of strip/tile {k} has no end")
    return total


def _raw_jpeg_cut(f, at, count, file_size):
    """A JPEG strip/tile (compression 7) is a whole JPEG stream, SOI ... EOI
    (abbreviated when JPEGTables holds the tables, still SOI ... EOI). libjpeg
    decodes a cut one with a grey fill and tifffile says nothing (round 113,
    B-2), so a missing start or end marker is damage. Zero bytes after the
    EOI (a writer's padding) are allowed. It finds a cut, not damage inside
    the stream."""
    head = _raw_read_at(f, at, min(2, count), file_size)
    n = min(_RAW_JPEG_TAIL, count)
    tail = _raw_read_at(f, at + count - n, n, file_size)
    return head != b"\xff\xd8" or not tail.rstrip(b"\0").endswith(b"\xff\xd9")


_RAW_JPEG_TAIL = 512    # bytes read at a JPEG strip's end (EOI after padding)


def _raw_page_problem(f, s, idx, page, inflate, chunk):
    bo = s.byteorder
    comp = (_raw_ints(page, 259, bo, [1]) or [1])[0]
    if comp == 6 and 273 not in page.tags and 324 not in page.tags:
        # Old-style JPEG with only JPEGInterchangeFormat: the stream is there.
        at = (_raw_ints(page, 513, bo) or [None])[0]
        n = (_raw_ints(page, 514, bo) or [None])[0]
        if at is None or not n or at + n > s.file_size:
            return f"page {idx + 1}: its old-style JPEG stream is missing or outside the file"
        return None
    for k, (at, count, need) in enumerate(_raw_segments(page, bo, idx)):
        if count <= 0:
            return f"page {idx + 1}: strip/tile {k} holds no bytes (byte count 0)"
        if at <= 0 or at + count > s.file_size:
            return (f"page {idx + 1}: strip/tile {k} lies outside the file (bytes {at} to "
                    f"{at + count}, the file has {s.file_size})")
        if comp == 7 and _raw_jpeg_cut(f, at, count, s.file_size):
            return (f"page {idx + 1}: JPEG strip/tile {k} is cut short (no start or "
                    f"end marker)")
        if comp == 1 and need is not None and count < need:
            return (f"page {idx + 1}: uncompressed strip/tile {k} holds {count} bytes, "
                    f"{need} expected")
        if inflate and comp in _RAW_TIFF_DEFLATE:
            got = _raw_inflated_size(f, at, count, chunk, idx, k)
            if need is not None and got < need:
                return (f"page {idx + 1}: strip/tile {k} inflates to {got} bytes, "
                        f"{need} expected")
    return None


# Round 127 fix pass 3 (m1 of its check): how every structure check begins
# its answer when the file could not be READ (an ACL, a share, EFS of another
# user): the environment (G, "run again"), never "damaged" (E, which a run
# that sends would move). Callers test the start of the answer only.
READ_ERROR_PREFIX = "the file could not be read"


def _tiff_structure_problem(path, inflate=True, chunk=1 << 20):
    """Why the TIFF at `path` is damaged or cut short, or None — read by
    _raw_tiff, never by tifffile (the reader that pads what is missing):

    a. the chain of pages reads to its end (each next IFD inside the file, no
       loop);
    b. on every page, as many strips/tiles as its size, RowsPerStrip/tile and
       planes ask for, each with a byte count above 0 and inside the file;
    c. uncompressed (1): each strip/tile holds at least the bytes of its rows
       (the last strip may be partial);
    d. Deflate (8, 32946), with `inflate`: each strip/tile inflates to its
       end (the Adler-32 checked) and to at least those bytes;
    e. JPEG (7): each strip/tile starts with SOI and ends with EOI (a cut
       one decodes with a grey fill and tifffile says nothing);
    f. other compressions (LZW, PackBits...): (a) and (b) only — the rest is
       tifffile's, read in _tifffile_strict.

    `inflate=False` is the cheap form (headers and strip tables, and the two
    ends of each JPEG strip; no Deflate stream read). A file that cannot be read at all is a sentence too (fail
    closed); MemoryError is raised (out of memory is not a damaged file —
    every caller then fails closed with its own error). Nothing is kept in
    memory but one chunk."""
    try:
        s = _raw_tiff(path)
        with open(path, "rb") as f:
            for idx, page in enumerate(s.pages):
                problem = _raw_page_problem(f, s, idx, page, inflate, chunk)
                if problem:
                    return problem
        return None
    except _RawTiffError as e:
        return str(e)
    except MemoryError:
        raise           # says nothing about the file; every caller fails closed
    except OSError as e:
        return f"{READ_ERROR_PREFIX} ({e})"
    except Exception as e:
        return f"the TIFF could not be parsed ({type(e).__name__}: {e})"


# What tifffile logs about a page's TEXT, not its pixels: a text tag
# (ImageDescription, Software...) whose bytes are neither UTF-8 nor cp1252 —
# Shift-JIS, for one (U+677E starts with 0x8F) — is kept as bytes with this line
# (tifffile 2026.11.26: TiffTag and read_tags). A sound file; every other
# record still counts (fail closed: the list stays short and explicit).
# So is an Orientation of 0: "none" to the program that wrote it (phones'
# screenshots, a camera's JPEG), no value TIFF knows, and the page is whole.
# Any other number there stays a damage.
_TIFFFILE_BENIGN = ("coercing invalid ASCII to bytes",
                    "raised ValueError('0 is not a valid ORIENTATION')")


# tifffile's own logger, watched (round 113). tifffile says "truncated strip",
# "segments with zero byte count", "invalid page offset", "corrupted tag list"
# ONLY there, and decodes the segments of a page in a thread pool of its own:
# a record can be tied to a file only when the page is decoded in the thread
# that asked (asarray(maxworkers=1), measured with tifffile 2026.11.26). The
# handler is on the logger only while some thread is inside _tifffile_strict;
# a record of WARNING or above from a thread that is not inside one is
# counted in _TIFFFILE_WATCH.unattributed (the encoder says so at the end).
# A record in _TIFFFILE_BENIGN is dropped before either.
class _TifffileWatch(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.WARNING)
        self.boxes = {}             # thread ident -> [lists of messages]
        self.unattributed = 0
        self.users = 0
        self.guard = threading.Lock()

    def emit(self, record):
        try:
            msg = re.sub(r"^<[^>]*>\s*", "", record.getMessage())
        except Exception:
            msg = str(record.msg)
        if msg.startswith(_TIFFFILE_BENIGN):
            return
        with self.guard:
            boxes = self.boxes.get(record.thread)
            if boxes:
                for box in boxes:
                    box.append(msg)
            else:
                self.unattributed += 1


_TIFFFILE_WATCH = _TifffileWatch()


@contextlib.contextmanager
def _tifffile_strict():
    """Collect what tifffile logs (WARNING or above) in THIS thread while the
    block runs; yields the list. The caller decides what a message means
    (every caller of the toolkit: the file is damaged)."""
    me = threading.get_ident()
    box = []
    w = _TIFFFILE_WATCH
    with w.guard:
        w.boxes.setdefault(me, []).append(box)
        w.users += 1
        if w.users == 1:
            logging.getLogger("tifffile").addHandler(w)
    try:
        yield box
    finally:
        with w.guard:
            mine = w.boxes.get(me) or []
            # By identity: two nested blocks with the same messages are
            # equal lists, and list.remove would take the outer one.
            mine[:] = [b for b in mine if b is not box]
            if not mine:
                w.boxes.pop(me, None)
            w.users -= 1
            if w.users == 0:
                logging.getLogger("tifffile").removeHandler(w)


def _tifffile_unattributed(reset=False):
    """How many tifffile records no _tifffile_strict block could claim (since
    the last reset)."""
    w = _TIFFFILE_WATCH
    with w.guard:
        n = w.unattributed
        if reset:
            w.unattributed = 0
    return n


class _TifffileLogged(RuntimeError):
    """tifffile logged a problem (WARNING or above) while it read a page: the
    file is damaged (a strip padded with zeros, a chain of pages cut)."""


def _page_array_strict(tif, page_idx, compression=None):
    """tif.pages[page_idx].asarray(), where what tifffile only LOGS is an error.

    Compression 1, 8 or 32946: the plain read — _tiff_structure_problem
    already proved every strip there (and the pool decode is faster). Any
    other compression: decoded in this thread (maxworkers=1) inside
    _tifffile_strict, and a record raises _TifffileLogged("tifffile: ...")."""
    page = tif.pages[page_idx]
    if compression is None:
        try:
            compression = int(page.compression)
        except (TypeError, ValueError):
            compression = -1
    if compression in (1,) + _RAW_TIFF_DEFLATE:
        return page.asarray()
    with _tifffile_strict() as said:
        arr = page.asarray(maxworkers=1)
    if said:
        raise _TifffileLogged(f"tifffile: {said[0]}")
    return arr


# ---------------------------------------------------------------------------
# A JPEG or PNG proven whole before a pixel encode (round 114: U-02, U-03, U-06)
# ---------------------------------------------------------------------------
# cjxl reads a damaged JPEG or PNG for a pixel encode and says nothing, or
# only warns (measured with cjxl 0.13.0 on the cross-review's files): a JPEG
# cut at 60 %, one with 64 KB of zeros in its scan, one with 200 KB cut out of
# it -- exit 0, not a word on stderr; a PNG whose IDAT fails its Adler-32 --
# exit 0 and "libpng warning: IDAT: ADLER32 checksum mismatch". The picture is
# then grey or garbled from the damage on, and --force-convert --delete-source
# deleted the source. A PNG is proven by its own checksums, read here (every
# chunk's CRC-32, the image data inflated whole, Adler-32 included, to exactly
# the bytes its header asks for). A JPEG has no checksum: a decoder that
# REFUSES damage decides -- cjxl's lossless JPEG transcode, which rebuilds the
# JPEG bit for bit and stops at the first broken Huffman code or missing
# marker (4 of the 5 damaged JPEGs; the 70 JPEGs of the owner's JPEG_varied,
# MPOs, Ultra HDR, progressive, restart markers and broken EXIF included, all
# pass it, at about 0.1 s for 24 MP). The kinds it cannot rebuild (arithmetic
# coding, 12 bits, 4 components) are decoded by ImageMagick, and any word it
# prints is damage. A bit flipped in a JPEG's scan that every decoder accepts
# cannot be found: a JPEG has no checksum (the fifth file).


def _jpeg_main_eoi_end(file_path: Path):
    """Where the EOI of this JPEG's MAIN image ends (the offset just after it),
    or None when the file does not reach it (rc8: _jpeg_trailer_reason reads
    what follows; _jpeg_main_eoi is the yes/no).

    Walks the marker chain from the SOI: segments with a length (APPn -- where
    an EXIF thumbnail with its own SOI/EOI lives --, DQT, DHT, SOFn, COM, ...)
    are skipped by that length; after each SOS the entropy-coded data is
    scanned for the next real marker (FF00 stuffing, RSTn and fill bytes are
    part of the data). An offset only on reaching EOI; a file that ends first, or
    whose structure breaks, is truncated or broken. Bytes after the EOI
    (Motion Photo payloads, appended data) are fine: they are never read.
    Moved here from the transcoder in round 114 (the JPEG check uses it)."""
    import mmap
    try:
        if Path(file_path).stat().st_size < 4:
            return None
        with open(file_path, "rb") as f, \
                mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
            n = len(m)
            if m[0:2] != b"\xff\xd8":
                return None
            i = 2
            while True:
                if i >= n:
                    return None
                if m[i] != 0xFF:
                    # Extraneous bytes between segments: decoders skip them
                    # to the next 0xFF ("Corrupt JPEG data: N extraneous
                    # bytes before marker"), and a bit-exact reconstruction
                    # carries them over -- resync instead of refusing.
                    i = m.find(b"\xff", i)
                    if i < 0:
                        return None
                while i < n and m[i] == 0xFF:      # fill bytes before a marker
                    i += 1
                if i >= n:
                    return None
                marker = m[i]
                i += 1
                if marker == 0x00:                 # not a marker: keep resyncing
                    continue
                if marker == 0xD9:                 # EOI of the main image
                    return i
                if marker == 0x01 or 0xD0 <= marker <= 0xD7:
                    continue                       # TEM / RSTn: no length
                if i + 2 > n:
                    return None
                seglen = (m[i] << 8) | m[i + 1]
                if seglen < 2:
                    return None
                i += seglen
                if i > n:
                    return None
                if marker != 0xDA:                 # not SOS: next segment
                    continue
                while True:                        # entropy-coded data
                    j = m.find(b"\xff", i)
                    if j < 0 or j + 1 >= n:
                        return None
                    nxt = m[j + 1]
                    if nxt == 0x00 or 0xD0 <= nxt <= 0xD7:
                        i = j + 2                  # stuffing / restart marker
                        continue
                    if nxt == 0xFF:
                        i = j + 1                  # fill byte: look again
                        continue
                    i = j                          # a real marker ends the scan
                    break
    except (OSError, ValueError):
        return None


def _irb_resources(data: bytes, with_end=False):
    """[(id, payload)] of a Photoshop image resource block ("8BIM" records,
    big-endian whatever the file's byte order): a TIFF's tag 34377 (the
    encoder) or a JPEG's APP13 "Photoshop 3.0" segment (the transcoder's
    inventory, round 116). Stops at the first record that does not parse:
    what was read so far is returned. with_end: (records, the offset where
    the reading stopped) -- less than len(data) when a record did not parse."""
    out, pos = [], 0
    while pos + 12 <= len(data) and data[pos:pos + 4] == b"8BIM":
        start = pos
        rid = struct.unpack(">H", data[pos + 4:pos + 6])[0]
        name_len = data[pos + 6]
        pos += 6 + 1 + name_len + ((name_len + 1) % 2)       # the name is padded to even
        if pos + 4 > len(data):
            pos = start
            break
        size = struct.unpack(">I", data[pos:pos + 4])[0]
        if pos + 4 + size > len(data):
            pos = start
            break
        out.append((rid, data[pos + 4:pos + 4 + size]))
        pos += 4 + size + (size % 2)
    return (out, min(pos, len(data))) if with_end else out


def _jpeg_main_eoi(file_path: Path) -> bool:
    """Does this JPEG reach the EOI of its MAIN image? (_jpeg_main_eoi_end)"""
    return _jpeg_main_eoi_end(file_path) is not None


# Start-of-frame markers (ITU T.81 B.1.1.3): baseline, extended, progressive,
# lossless, their differential forms, and the arithmetic-coded ones.
_JPEG_SOF_MARKERS = frozenset((0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                               0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF))


def _jpeg_frame(path):
    """(SOF marker, sample precision, number of components) of a JPEG's main
    image -- the first frame header before its first scan --, or None when
    there is none (a file cut before it, or not a JPEG). Raises OSError when
    the file cannot be read."""
    head = _jpeg_frame_header(path)
    return None if head is None else (head[0], head[1][0], head[1][5])


def _jpeg_size(path):
    """(width, height) of that image as it is stored, or None."""
    head = _jpeg_frame_header(path)
    return None if head is None else struct.unpack(">HH", head[1][1:5])[::-1]


def _jpeg_frame_header(path):
    with open(path, "rb") as f:
        if f.read(2) != b"\xff\xd8":
            return None
        while True:
            seg = f.read(4)
            if len(seg) < 4 or seg[0] != 0xFF:
                return None
            marker = seg[1]
            if marker == 0xFF:                      # a fill byte
                f.seek(-3, 1)
                continue
            if marker == 0x01 or 0xD0 <= marker <= 0xD8:
                f.seek(-2, 1)
                continue
            if marker in (0xD9, 0xDA):
                return None
            size = struct.unpack(">H", seg[2:4])[0]
            if size < 2:
                return None
            if marker in _JPEG_SOF_MARKERS:
                data = f.read(size - 2)
                if len(data) < 6:
                    return None
                return marker, data
            f.seek(size - 2, 1)


# What a codec prints, with exit 0, when the image it read was damaged: libpng
# through cjxl ("IDAT: ADLER32 checksum mismatch", "CRC error") and libjpeg
# ("Premature end of JPEG file", "Corrupt JPEG data: ..."). Never "iCCP: known
# incorrect sRGB profile", which libpng prints for a sound file.
_CODEC_DAMAGE_WARNINGS = tuple(re.compile(p, re.IGNORECASE) for p in (
    r"ADLER32", r"CRC error", r"Premature end of JPEG", r"Corrupt JPEG data"))


def _codec_damage_warning(stderr):
    """The first line of a codec's stderr that says its input was damaged
    (_CODEC_DAMAGE_WARNINGS), or None."""
    if not stderr:
        return None
    text = (stderr.decode("utf-8", "replace") if isinstance(stderr, (bytes, bytearray))
            else str(stderr))
    for line in text.splitlines():
        if any(p.search(line) for p in _CODEC_DAMAGE_WARNINGS):
            return line.strip()[:300]
    return None


_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
# Channels and the bit depths the PNG specification allows, by colour type.
_PNG_CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
_PNG_DEPTHS = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
# Adam7 passes: (first column, first row, column step, row step).
_PNG_ADAM7 = ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
              (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))
_PNG_PIECE = 1 << 20


def _png_image_bytes(width, height, depth, ctype, interlace) -> int:
    """The bytes a PNG's IDAT stream inflates to: every row of every pass,
    with its filter byte (a pass with no column or no row has none)."""
    ch = _PNG_CHANNELS[ctype]

    def rows(w, h):
        return h * (1 + (w * ch * depth + 7) // 8) if w and h else 0

    if not interlace:
        return rows(width, height)
    total = 0
    for x0, y0, dx, dy in _PNG_ADAM7:
        pw = (width - x0 + dx - 1) // dx if width > x0 else 0
        ph = (height - y0 + dy - 1) // dy if height > y0 else 0
        total += rows(pw, ph)
    return total


class _PngProblem(Exception):
    """A PNG that is damaged: the message is the phrase."""


def _png_head_chunks(path) -> dict:
    """{chunk type: data} of the chunks of a PNG before its first IDAT (only
    the first of each type), read with the standard library; {} for a file
    that is not a PNG or cannot be walked. For the comparison of round 114:
    sBIT (significant bits) and acTL (an animation)."""
    out = {}
    try:
        with open(path, "rb") as f:
            if f.read(8) != _PNG_SIGNATURE:
                return {}
            while True:
                head = f.read(8)
                if len(head) < 8:
                    return out
                size, kind = struct.unpack(">I4s", head)
                if kind in (b"IDAT", b"IEND") or size > (1 << 24):
                    return out
                data = f.read(size)
                f.seek(4, 1)
                out.setdefault(kind.decode("latin-1"), data)
    except OSError:
        return out


def _png_structure_problem(path):
    """None when the PNG at `path` is whole, else a phrase that says what is
    wrong (round 114, U-03/U-06). Read in Python, in pieces, without libpng:
    the signature; every chunk inside the file with its CRC-32; IHDR first
    and valid, a PLTE before the image data of a palette image, the IDAT
    chunks in one run, IEND after them (bytes after IEND are not read); the
    IDAT stream inflated to its end -- zlib checks its Adler-32 -- giving
    exactly the bytes IHDR asks for, Adam7 passes included. Fails closed:
    a file that cannot be read is a phrase too, never None."""
    try:
        return _png_structure_walk(Path(path))
    except _PngProblem as e:
        return str(e)
    except MemoryError:
        return "the PNG could not be checked (out of memory)"
    except OSError as e:
        return f"{READ_ERROR_PREFIX} ({e})"
    except Exception as e:
        return f"the PNG could not be read ({type(e).__name__}: {e})"


def _png_structure_walk(path: Path):
    size = path.stat().st_size
    with open(path, "rb") as f:
        if f.read(8) != _PNG_SIGNATURE:
            return "not a PNG (no PNG signature)"
        pos = 8
        ihdr = None
        expected = None
        have_plte = False
        idat_state = 0          # 0 none yet, 1 in the run of IDATs, 2 after it
        inflater = zlib.decompressobj()
        out_len = 0

        def feed(data):
            # In pieces of at most _PNG_PIECE bytes out: a small IDAT may
            # inflate to a great deal. Bytes after the end of the zlib stream
            # are not image data (libpng only warns) and are not counted.
            nonlocal out_len
            buf = data
            while not inflater.eof:
                try:
                    got = inflater.decompress(buf, _PNG_PIECE)
                except zlib.error as e:
                    raise _PngProblem(f"the PNG's image data does not inflate "
                                      f"({e}): it is damaged") from None
                out_len += len(got)
                if out_len > expected:
                    raise _PngProblem(f"the PNG's image data inflates to more than the "
                                      f"{expected} bytes its header asks for")
                buf = inflater.unconsumed_tail
                if not buf and len(got) < _PNG_PIECE:
                    break               # all in, nothing left waiting inside zlib

        while True:
            head = f.read(8)
            if not head:
                return "the PNG is cut short (it ends without an IEND chunk)"
            if len(head) < 8:
                return f"the PNG is cut short (a chunk header at byte {pos} is incomplete)"
            n, kind = struct.unpack(">I4s", head)
            if not all(65 <= c <= 90 or 97 <= c <= 122 for c in kind):
                return f"the PNG is broken (no valid chunk at byte {pos})"
            if n > 0x7FFFFFFF or pos + 12 + n > size:
                return (f"the PNG is cut short (its {kind.decode('ascii')} chunk at byte "
                        f"{pos} runs past the end of the file)")
            if ihdr is None and kind != b"IHDR":
                return "the PNG is broken (its first chunk is not IHDR)"
            if kind == b"IDAT":
                if idat_state == 2:
                    return "the PNG is broken (its IDAT chunks are not in one run)"
                if ihdr[3] == 3 and not have_plte:
                    return "the PNG is broken (a palette image without a PLTE chunk)"
                idat_state = 1
            elif idat_state == 1:
                idat_state = 2
            crc = zlib.crc32(kind)
            keep = kind in (b"IHDR",)
            kept = b""
            left = n
            while left:
                block = f.read(min(left, _PNG_PIECE))
                if not block:
                    return (f"the PNG is cut short (its {kind.decode('ascii')} chunk at "
                            f"byte {pos} runs past the end of the file)")
                crc = zlib.crc32(block, crc)
                if keep:
                    kept += block
                if kind == b"IDAT":
                    feed(block)
                left -= len(block)
            stored = f.read(4)
            if len(stored) < 4:
                return (f"the PNG is cut short (its {kind.decode('ascii')} chunk at byte "
                        f"{pos} has no CRC)")
            if struct.unpack(">I", stored)[0] != (crc & 0xFFFFFFFF):
                return (f"the PNG is damaged (its {kind.decode('ascii')} chunk at byte "
                        f"{pos} fails its CRC-32)")
            if kind == b"IHDR":
                if ihdr is not None:
                    return "the PNG is broken (it has two IHDR chunks)"
                if n != 13:
                    return "the PNG is broken (its IHDR chunk is not 13 bytes)"
                width, height, depth, ctype, comp, filt, inter = struct.unpack(
                    ">IIBBBBB", kept)
                if (not width or not height or ctype not in _PNG_DEPTHS
                        or depth not in _PNG_DEPTHS[ctype] or comp or filt
                        or inter not in (0, 1)):
                    return "the PNG is broken (its IHDR chunk is not valid)"
                ihdr = (width, height, depth, ctype, inter)
                expected = _png_image_bytes(width, height, depth, ctype, inter)
            elif kind == b"PLTE":
                have_plte = True
            elif kind == b"IEND":
                break
            pos += 12 + n
    if idat_state == 0:
        return "the PNG is broken (it has no image data)"
    if not inflater.eof:
        return (f"the PNG's image data is cut short ({out_len} of the {expected} "
                f"bytes its header asks for, and the compressed stream does not end)")
    if out_len != expected:
        return (f"the PNG's image data is cut short ({out_len} of the {expected} "
                f"bytes its header asks for)")
    return None


def _jpeg_kind_words(marker, precision, comps) -> str:
    """'an arithmetic-coded JPEG', 'a 12-bit JPEG', ... for a message."""
    if marker in (0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
        return "an arithmetic-coded JPEG"
    if marker in (0xC3, 0xC7, 0xCB, 0xCF):
        return "a lossless JPEG"
    if precision != 8:
        return f"a {precision}-bit JPEG"
    if comps == 4:
        return "a 4-component (CMYK) JPEG"
    if marker in (0xC5, 0xC6, 0xC7):
        return "a hierarchical JPEG"
    return f"a JPEG of {comps} components"


def _jpeg_odd_sampling(path) -> bool:
    """Does the main frame of this JPEG use a sampling factor other than 1 or
    2 (4:1:1, 4:1:0)? cjxl decodes such a JPEG but cannot rebuild it bit for
    bit, so its lossless transcode is no judge of it (checker B-4)."""
    with open(path, "rb") as f:
        if f.read(2) != b"\xff\xd8":
            return False
        while True:
            seg = f.read(4)
            if len(seg) < 4 or seg[0] != 0xFF:
                return False
            marker = seg[1]
            if marker == 0xFF:
                f.seek(-3, 1)
                continue
            if marker == 0x01 or 0xD0 <= marker <= 0xD8:
                f.seek(-2, 1)
                continue
            if marker in (0xD9, 0xDA):
                return False
            size = struct.unpack(">H", seg[2:4])[0]
            if size < 2:
                return False
            if marker in _JPEG_SOF_MARKERS:
                data = f.read(size - 2)
                n = data[5] if len(data) >= 6 else 0
                return any((data[7 + 3 * c] >> 4) not in (1, 2)
                           or (data[7 + 3 * c] & 15) not in (1, 2)
                           for c in range(n) if 7 + 3 * c < len(data))
            f.seek(size - 2, 1)


# What libjpeg prints, through ImageMagick, for a JPEG whose picture is whole:
# a scan header naming a spectral range a sequential JPEG does not use (many
# phone cameras write it; checker B-3). Matched per line; any other line is
# damage. NOT here: "Corrupt JPEG data: N extraneous bytes before marker",
# which zeros inside the scan also give (a sound JPEG with zero padding
# before its EOI is refused too: a documented limit).
_LIBJPEG_BENIGN = (re.compile(r"Invalid SOS parameters for sequential JPEG"),)


def _magick_jpeg_words(g, p):
    """What `magick <jpeg> null:` says -- its exit code and the stderr lines
    that are not benign. A path Windows' MAX_PATH would cut is fed through
    stdin: ImageMagick cannot open it and takes no extended-length prefix
    (checker B-2)."""
    if os.name == "nt" and len(os.path.abspath(str(p))) >= _LONG_PATH_THRESHOLD:
        r = g._run_captured(["magick", "jpeg:-", "null:"], g.CODEC_TIMEOUT,
                            input=Path(p).read_bytes())
    else:
        r = g._run_captured(["magick", str(p), "null:"], g.CODEC_TIMEOUT)
    err = r.stderr.decode("utf-8", "replace") if isinstance(r.stderr, bytes) else (r.stderr or "")
    lines = [ln.strip() for ln in err.splitlines()
             if ln.strip() and not any(b.search(ln) for b in _LIBJPEG_BENIGN)]
    return r.returncode, lines


# The start of the phrase for a JPEG cjxl's strict reader refuses: damaged,
# or a sound JPEG cjxl cannot rebuild bit for bit (a progressive JPEG with a
# restart marker every row, checker B-4) -- the two give the same words, so
# the file cannot be proven whole. The transcoder's error says so.
_JPEG_UNPROVEN = "cjxl's strict JPEG reader refuses it"


def _jpeg_structure_problem(g, path):
    """None when the JPEG at `path` decodes whole, else a phrase (round 114,
    U-02). The end of its main image must be there (_jpeg_main_eoi, read
    through g so a test double reaches it); then a decoder that refuses
    damage reads it: cjxl's lossless JPEG transcode (--lossless_jpeg=1,
    effort 1, into a temporary folder under TEMP_DIR) for an 8-bit
    baseline/extended/progressive JPEG of 1 or 3 components -- a non-zero
    exit, or a damage warning (_CODEC_DAMAGE_WARNINGS), is damage --, and
    ImageMagick for every other kind, where any text on stderr is damage;
    without magick such a JPEG "cannot be checked". A sampling factor other
    than 1 or 2 (4:1:1) counts as another kind: cjxl cannot rebuild it. The
    probe stores no reconstruction data (--allow_jpeg_reconstruction=0): a
    Motion Photo's 5 MB tail is "too much tail data" for a jbrd (checker
    B-1). A refusal by cjxl starts with _JPEG_UNPROVEN: a sound
    progressive JPEG with a restart marker every row is refused too (the
    documented limit). The 8-bit kind passes ImageMagick too when it is in
    PATH (libjpeg's benign lines, _LIBJPEG_BENIGN, aside): cjxl keeps a scan's bytes as they
    are, so 8 KB zeroed in the middle of the scan parse and encode without
    a word, and only libjpeg says "Corrupt JPEG data: N extraneous bytes"
    (measured; 0.02-0.5 s a file). Without magick that damage is not seen
    (the documented limit, like a flipped bit). Fails closed: a check that
    cannot run is a phrase, never None."""
    p = Path(path)
    try:
        if not g._jpeg_main_eoi(p):
            return "the JPEG is cut short or broken (the end of its main image is missing)"
        frame = _jpeg_frame(p)
    except MemoryError:
        return "the JPEG could not be checked (out of memory)"
    except OSError as e:
        return f"{READ_ERROR_PREFIX} ({e})"
    except Exception as e:
        return f"the JPEG could not be read ({type(e).__name__}: {e})"
    if frame is None:
        return "the JPEG is broken (no frame header before its image data)"
    marker, precision, comps = frame
    try:
        if (marker in (0xC0, 0xC1, 0xC2) and precision == 8 and comps in (1, 3)
                and not _jpeg_odd_sampling(p)):
            with tempfile.TemporaryDirectory(prefix="jxl_jpegcheck_", dir=g.TEMP_DIR) as tmp:
                r = g._run_captured(["cjxl", str(p), str(Path(tmp) / "check.jxl"),
                                     "--lossless_jpeg=1", "--allow_jpeg_reconstruction=0",
                                     "--effort", "1"],
                                    g.CODEC_TIMEOUT)
            if r.returncode != 0:
                return (f"{_JPEG_UNPROVEN} ({g._stderr_tail(r.stderr)}): the JPEG is "
                        f"damaged, or is a sound JPEG cjxl cannot rebuild bit for bit "
                        f"(a progressive JPEG with a restart marker every row is one)")
            said = _codec_damage_warning(r.stderr)
            if said:
                return f"the JPEG does not decode cleanly ({said})"
            if not g.MAGICK_AVAILABLE:
                return None
            what = "the JPEG"
        else:
            what = _jpeg_kind_words(marker, precision, comps)
            if not g.MAGICK_AVAILABLE:
                return (f"{what} cannot be checked for damage without ImageMagick "
                        f"(magick), which is not in PATH")
        code, lines = _magick_jpeg_words(g, p)
        if code != 0 or lines:
            return f"{what} does not decode cleanly ({' | '.join(lines)[:400] or code})"
        return None
    except MemoryError:
        return "the JPEG could not be checked (out of memory)"
    except Exception as e:
        return f"the JPEG could not be checked ({type(e).__name__}: {e})"


def _image_damage(g, path):
    """_jpeg_structure_problem or _png_structure_problem, chosen by the
    file's CONTENT (a JPEG named .png is a JPEG); None for anything else (the
    codec decides). A file that cannot be read is a phrase."""
    try:
        with open(path, "rb") as f:
            head = f.read(8)
    except OSError as e:
        return f"{READ_ERROR_PREFIX} ({e})"
    if head[:2] == b"\xff\xd8":
        return _jpeg_structure_problem(g, path)
    if head == _PNG_SIGNATURE:
        return _png_structure_problem(path)
    return None


def _orient_upright(a, orientation):
    """The array of a picture stored in EXIF `orientation` order (1-8), turned
    the way a viewer shows it -- what djxl returns for a JXL whose codestream
    carries that orientation (measured: 6 and 8 swap width and height)."""
    import numpy as np
    if orientation == 2:
        return a[:, ::-1]
    if orientation == 3:
        return a[::-1, ::-1]
    if orientation == 4:
        return a[::-1]
    if orientation == 5:
        return np.swapaxes(a, 0, 1)
    if orientation == 6:
        return np.rot90(a, -1)
    if orientation == 7:
        return np.swapaxes(a[::-1, ::-1], 0, 1)
    if orientation == 8:
        return np.rot90(a, 1)
    return a


# Round 122 (U-30, the owner's D-7 of 2026-12-09, "more margin"): the PSNR a
# lossy round trip must reach, by the distance it was encoded at -- one table
# for the masters: the encoder's and the recompressor's checks (the
# transcoder's JPEG/PNG conversions keep VERIFY_LOSSY_MIN_PSNR). Measured on 107 real
# pages (the battery's TIFF fixtures, cjxl 0.13): the lowest PSNR was 39.9 dB
# at d=0.1 (an 8-bit grainy film scan), 32.8 at 0.25, 29.4 at 0.5 and 27.9 at
# 1.0. Each bound is "at most this distance". Above the last one, and for a
# distance that is not known, the script's VERIFY_LOSSY_MIN_PSNR alone; the
# floor is never below that setting.
_LOSSY_PSNR_FLOORS = ((0.1, 32.0), (0.25, 25.0), (0.5, 22.0), (1.0, 20.0))


# Round 130 (#1131): the same for the worst 64 x 64 tile, so that a small wrong
# part cannot hide in a good average (a grey 1 % of a photo leaves 45 dB of the
# whole). Measured on 138 real pages at effort 7, the lowest tile: 38.0 dB at
# d=0.05, 34.2 at 0.1, 29.8 at 0.25; a part that is missing, grey, shifted or
# from another place: 0 to 19.3. No floor above 0.25: an honest part full of
# pixel-sized colour detail (an LED wall, a halftone) gives 18 to 22 dB there,
# and no number tells the two apart.
_LOSSY_TILE_FLOORS = ((0.1, 23.0), (0.25, 21.0))
_TILE = 64


def _wrong_part(worst, distance, way_out="--distance 0"):
    """Words when the worst tile's error `worst` (_pixel_stats) is below the
    floor of `distance`, else None: also above the last bound and for a
    distance that is not known. A picture can be right and still fail, on
    every run: the words say the way out. Never asked where a "no" lets a file
    go over another one (_decode_over_master_why, the adopt scan)."""
    try:
        d = float(distance)
    except (TypeError, ValueError):
        return None
    floor = next((db for bound, db in _LOSSY_TILE_FLOORS if d <= bound + 1e-9), None)
    db = float("inf") if worst <= 0 else 10.0 * math.log10((65535.0 ** 2) / worst)
    if floor is None or db >= floor:
        return None
    return (f"a part of the picture is not the same (its worst part {db:.1f} dB, below the "
            f"{floor} dB floor of a part); if the picture is right, encode this file with "
            f"{way_out}")


def _lossy_psnr_floor(g, distance) -> float:
    """The dB floor of a lossy round trip at `distance` (_LOSSY_PSNR_FLOORS,
    never below g.VERIFY_LOSSY_MIN_PSNR)."""
    setting = float(g.VERIFY_LOSSY_MIN_PSNR)
    try:
        d = float(distance)
    except (TypeError, ValueError):
        return setting
    if d != d:                                   # NaN: not known
        return setting
    for bound, db in _LOSSY_PSNR_FLOORS:
        if d <= bound + 1e-9:
            return max(setting, db)
    return setting


def _compare_stats(g, src, dec):
    """(source mean, decoded mean, MSE, MSE of the worst tile), accumulated
    over row blocks."""
    return _pixel_stats(src, dec, g._VERIFY_CHUNK_ROWS)


def _pixel_stats(src, dec, rows=512):
    """_compare_stats without the script (round 114, the transcoder's gate).
    A tile is _TILE x _TILE pixels, all channels together; the last row and
    column of tiles take the rest of the picture (64 to 127 pixels), and a
    picture under 64 is one tile."""
    import numpy as np
    total = src.size
    s_sum = d_sum = sq = worst = 0.0
    if src.ndim == 4:                       # an animation: its frames, one after the other
        src, dec = (x.reshape((-1,) + x.shape[2:]) for x in (src, dec))
    h, w = src.shape[:2]
    ch = total // (h * w)
    cols = np.arange(0, max(1, w // _TILE) * _TILE, _TILE)
    widths = np.diff(np.append(cols, w))
    rows = max(_TILE, rows // _TILE * _TILE)
    y = 0
    while y < h:
        # A rest of its own would be a tile of a few pixels.
        end = h if h - (y + rows) < _TILE else y + rows
        a = src[y:end].astype(np.float64)
        b = dec[y:end].astype(np.float64)
        s_sum += float(a.sum())
        d_sum += float(b.sum())
        a -= b
        np.square(a, out=a)
        n = end - y
        line = a.reshape(n, w, ch).sum(axis=2) if ch > 1 else a.reshape(n, w)
        tops = np.arange(0, max(1, n // _TILE) * _TILE, _TILE)
        tiles = np.add.reduceat(np.add.reduceat(line, tops, axis=0), cols, axis=1)
        sq += float(tiles.sum())
        area = np.outer(np.diff(np.append(tops, n)), widths) * ch
        worst = max(worst, float((tiles / area).max()))
        y = end
    return s_sum / total, d_sum / total, sq / total, worst


# === The metadata verifier (round 117, U-29; report mode) ===
#
# What went into a conversion against what came out, tag by tag, on every
# route, read by readers that are not the writer (the lesson of the
# tiff-workflow's round 36-39 comparator, ported here):
#
# a. the EXIF directories RAW, in Python (_exif_dirs: a TIFF page, a JXL's
#    Exif box, a JPEG's APP1, a PNG's eXIf or raw-profile text): every tag of
#    the source in IFD0, ExifIFD, GPS and Interop is in the output with the
#    same type, count and bytes (in a canonical byte order), and NO tag in
#    the output that the source lacks (the tags a writer invents); the
#    pointers are not compared; the maker note (37500) is the same bytes OR
#    the same reading (b);
# b. ONE ExifTool reading of both files (-j -n -G0:1 -a -struct) for the
#    groups _DIFF_GROUPS: XMP field by field (structs field by field, numbers
#    of a real type to _VERIFY_TOLERANCE), IPTC, Photoshop, and the maker
#    notes when their bytes differ (the file offsets of _MAKER_NOTE_OFFSETS by
#    presence); the History is the source's entries, then entries of this
#    toolkit only;
# c. an inventory: the number of pages, the private TIFF tags and the IPTC
#    and Photoshop blocks the toolkit carries as jxlphoto-tifftag tokens (the
#    same bytes), the ICC profile (bytes), and on a JPEG/PNG route the
#    segments/chunks round 116's tables leave out.
#
# d. the toolkit's own structure tokens (jxlphoto-depth, -grayscale, ...):
#    against the TIFF page they describe (tiff->jxl, jxl->tiff), and kept with
#    their values from one JXL to the next (jxl->jxl).
#
# A difference is (group, key, kind, detail) with kind "lost", "changed",
# "added", "bytes" (a maker note whose bytes differ, said next to what
# ExifTool reads of it) or "unread" (a file one of the readers could not
# read: never "the same", fail closed). _MAY_CHANGE says, per route, what a
# conversion changes on purpose and why. Round 117 changes no verdict:
# _metadata_check logs ONE INFO line per output and the differences at DEBUG;
# _METADATA_ENFORCE turns a route into a verdict (round 124).

# The TIFF tags that describe the image's layout, never metadata: never
# compared in IFD0. The value names the jxlphoto-* token a master carries for
# it when it has one.
_TIFF_STRUCTURAL_TAGS = {
    254: "jxlphoto-subfiletype", 255: None, 256: None, 257: None,
    258: "jxlphoto-depth", 259: None, 262: None, 266: None, 273: None,
    277: None, 278: None, 279: None, 284: None, 317: None, 320: None,
    322: None, 323: None, 324: None, 325: None,
    338: "jxlphoto-extrasamples", 339: None, 347: None,
}
# The pointers of IFD0/ExifIFD to the EXIF directories, and the other
# pointer tags (SubIFDs; the JPEG thumbnail of IFD1): never compared.
_VERIFY_EXIF_POINTERS = {34665: "ExifIFD", 34853: "GPS", 40965: "Interop"}
_VERIFY_OTHER_POINTERS = frozenset({330, 513, 514})
# Tags of a TIFF page compared elsewhere: the XMP packet (b), the profile,
# the IPTC and Photoshop blocks (c).
_VERIFY_TIFF_ELSEWHERE = {700: "XMP", 34675: "ICC", 33723: "IPTC", 34377: "Photoshop"}
_VERIFY_MAKER_NOTE = 37500
_VERIFY_TIFFTAG = "jxlphoto-tifftag:"
_VERIFY_PAGES = "jxlphoto-pages:"
_VERIFY_DROPPED = "jxlphoto-droppedpage:"
_VERIFY_ICC_INHERITED = "jxlphoto-icc:inherited"

# The groups of ExifTool's reading the verifier holds the output to (b).
_DIFF_GROUPS = ("XMP-", "IPTC:", "Photoshop:", "MakerNotes:")
# Every unit the verifier compares, each with its own test that changes only
# that unit in an output and wants a difference in that group
# (tests/test_crossfix_r117_metadata_verifier.py): a unit that stops being
# compared fails its test (the tiff-workflow's B-1: a comparator blind to
# IPTC and Photoshop for a whole round). The XMP families are the ones the
# fixtures use; any other family is compared the same way.
_VERIFIER_UNITS = (
    "IFD0", "ExifIFD", "GPS", "Interop", "MakerNotes",
    "XMP-dc", "XMP-xmp", "XMP-crs", "XMP-photoshop", "XMP-exif", "XMP-tiff",
    "XMP-aux", "XMP-xmpMM", "XMP-iptcCore", "XMP-unknown",
    "IPTC", "Photoshop", "ICC", "tifftag", "tag box", "pages", "tokens",
    "JPEG segment", "PNG chunk", "EXIF",
)

# What the toolkit itself writes (docs/metadata_written.md: a field that page
# lists is here, tests/test_crossfix_r117_metadata_verifier.py): how the
# verifier reads it. "tokens": the jxlphoto-* items of a list are left out;
# "history": the source's entries, then this toolkit's; "ignored": never
# compared; "icc": compared without an old ICC:<base64> copy; "record":
# compared without the toolkit's encode record (_strip_encode_params);
# "route": a change only the route's _MAY_CHANGE allows (a derivative's size,
# a quarter turn). The code reads the handling by the exact key of a reading
# (and _OWN_RAW for a raw tag): "jxlphoto-", "IFD1", "EXIF:Software" and the
# "route" names document what the toolkit writes (the doc's table is checked
# against them) and decide nothing by themselves.
_OWN_KEYS = {
    "jxlphoto-": "tokens",
    "XMP-dc:Relation": "tokens",
    "XMP-xmpMM:History": "history",
    "XMP-x:XMPToolkit": "ignored",
    "XMP-xmp:CreatorTool": "icc",
    "XMP-dc:Description": "record",
    "XMP-exif:UserComment": "record",
    "EXIF:Software": "record",
    "ExifImageWidth": "route",
    "ExifImageHeight": "route",
    "XMP-exif:PixelXDimension": "route",
    "XMP-exif:PixelYDimension": "route",
    # The same two as ExifTool reads them (R-1, _XMP_READING_NAMES): the
    # names above are the properties the doc's table lists.
    "XMP-exif:ExifImageWidth": "route",
    "XMP-exif:ExifImageHeight": "route",
    "IFD1": "ignored",
}
_OWN_RAW = {(0, 305): "EXIF:Software", ("ExifIFD", 40962): "ExifImageWidth",
            ("ExifIFD", 40963): "ExifImageHeight"}

# A quarter-turned JXL made from a JPEG (#623): every output made from it is
# upright, its Orientation reset to 1 and its EXIF sizes swapped. Allowed
# only when the source's codestream orientation is not 1 ("if_turned").
_TURN_MAY_CHANGE = {
    ("IFD0", "274"): ("the pixels were turned upright: Orientation reset to 1 (#623)",
                      "if_turned"),
    ("XMP-tiff", "XMP-tiff:Orientation"): ("the pixels were turned upright (#623)",
                                           "if_turned"),
    ("ExifIFD", "40962"): ("the sizes swapped for a quarter turn (A-036)", "if_turned"),
    ("ExifIFD", "40963"): ("the sizes swapped for a quarter turn (A-036)", "if_turned"),
}
# A derivative (resize, sharpen, colour conversion): its own size and profile.
_DERIVED_MAY_CHANGE = {
    ("ExifIFD", "40962"): ("a resized derivative writes its own size", None),
    ("ExifIFD", "40963"): ("a resized derivative writes its own size", None),
    # exif:PixelXDimension/PixelYDimension, as ExifTool names them (R-1).
    ("XMP-exif", "XMP-exif:ExifImageWidth"): ("a resized derivative writes its own size",
                                             None),
    ("XMP-exif", "XMP-exif:ExifImageHeight"): ("a resized derivative writes its own size",
                                              None),
    ("ICC", "profile"): ("a colour derivative carries its target profile", None),
    ("Interop", "1"): ("a converted colour space clears the source's DCF index (#637)",
                       None),
    ("Interop", "2"): ("a converted colour space clears the source's DCF index (#637)",
                       None),
}
# A JPEG/PNG holds no TIFF tag (#646): the IPTC fields go into its XMP.
_EXPORT_MAY_CHANGE = {
    ("tifftag", "*"): ("a JPEG/PNG holds no private TIFF tag (#646)", None),
    ("IPTC", "33723"): ("a JPEG/PNG export carries the IPTC fields in its XMP (#646)",
                        None),
    ("Photoshop", "34377"): ("a JPEG/PNG holds no TIFF Photoshop block (#646)", None),
}
# Round 124: the transcoder's convert path takes out of every output the XMP
# that announces what it does not hold (_GAIN_MAP_XMP_REMOVAL, #645: an HDR
# gain map; _MOTION_PHOTO_XMP_REMOVAL, rc8: a Motion Photo's video) -- also
# from a master whose TIFF came from a phone and still says so. Lost only.
_CONVERT_XMP_MAY_CHANGE = {
    ("XMP-hdrgm", "*"): ("the output holds no HDR gain map: the XMP that announces one is "
                         "removed (#645)", "if_lost"),
    ("XMP-GContainer", "*"): ("the output holds no HDR gain map: the XMP that announces one "
                              "is removed (#645)", "if_lost"),
}
_CONVERT_XMP_MAY_CHANGE.update({
    ("XMP-GCamera", f"XMP-GCamera:{t}"): ("the output holds no Motion Photo video: the XMP "
                                          "that announces one is removed (rc8)", "if_lost")
    for t in ("MotionPhoto", "MotionPhotoVersion", "MotionPhotoPresentationTimestampUs",
              "MicroVideo", "MicroVideoVersion", "MicroVideoOffset",
              "MicroVideoPresentationTimestampUs")})
# The decoder's JPEG preview: one more page, a reduced image, after page 0.
_PREVIEW_MAY_CHANGE = {
    ("pages", "preview"): ("the decoder's JPEG preview page (ADD_JPEG_PREVIEW)", None),
}
# A JXL written from a JXL names its own codestream (round 115).
_RECODE_MAY_CHANGE = {
    ("tokens", "jxlphoto-codesum"): ("the output's own integrity record (round 115)", None),
}
# A derivative drops what would make it pass for the master
# (_derivative_metadata_args).
_DERIVED_TOKENS_MAY_CHANGE = {
    ("tokens", "jxlphoto-src"): ("a derivative never proves the master archived (A7)", None),
    ("tokens", "jxlphoto-srcsum"): ("a derivative never proves the master archived (A7)",
                                    None),
    ("tokens", "jxlphoto-derived"): ("the derivative's own recipe", None),
    ("tokens", "jxlphoto-icc"): ("a page-level icc:inherited flag is not a derivative's",
                                 None),
    ("tokens", "jxlphoto-exif"): ("a page-level exif:inherited flag is not a derivative's "
                                  "(round 118)", None),
    ("tokens", "jxlphoto-extrasamples"): ("a derivative leaves a scanner's IR channel out "
                                          "(#695)", "if_ir"),
    # Round 123 (U-17, the owner's D-9 b): a derivative never carries the
    # master's tag box (_carry_source_boxes); only a tag that came from that
    # box -- a tag whose TOKEN is lost still shows.
    ("tifftag", "*"): ("a derivative does not carry the master's tag box (round 123)",
                       "if_lost_tag_box"),
    ("tokens", "jxlphoto-tagbox"): ("the mark of the master's tag box, which a derivative "
                                    "does not carry (round 123)", None),
}

# Per route: (group, key) -> (reason, condition). A key "*" covers the group.
_MAY_CHANGE = {
    "tiff->jxl": {
        # Round 118: IFD0's Padding (Microsoft's 0xEA1C, Windows Photos) is
        # zeros reserved for edits in place, never carried (the encoder's
        # _PRIVATE_TAG_SKIP): its loss only. Padding in the ExifIFD is in the
        # raw block like any tag.
        ("tifftag", "59932"): ("zeros Windows Photos reserves for edits in place (its "
                               "1C EA header and zeros only: _windows_padding)",
                               "if_lost_padding"),
        # Round 124: a reduced JPEG-compressed or YCbCr thumbnail page --
        # the decoder's own preview of a TIFF decoded and archived again --
        # is neither archived nor recorded (_record_dropped_pages); counted
        # apart (_unrecorded_thumbnail_pages). The test: a real page lost
        # still changes the count.
        ("pages", "preview"): ("a reduced JPEG or YCbCr thumbnail page (the decoder's own "
                               "preview) is never archived nor recorded (A-026)", "if_lost"),
        # Round 124: a private tag that is a pointer (decision #22): its
        # value is an offset into the TIFF, left out with an INFO line. The
        # test: another private tag lost is still a difference.
        ("tifftag", "*"): ("a private tag that points to another place of the TIFF is left "
                           "out (decision #22)", "if_lost_pointer"),
    },
    "tiff->tiff": {},
    "jxl->tiff": {**_TURN_MAY_CHANGE, **_PREVIEW_MAY_CHANGE},
    "jxl->jxl": {**_TURN_MAY_CHANGE, **_RECODE_MAY_CHANGE},
    "jxl->jxl:derived": {**_TURN_MAY_CHANGE, **_DERIVED_MAY_CHANGE, **_RECODE_MAY_CHANGE,
                         **_DERIVED_TOKENS_MAY_CHANGE},
    "jpeg->jxl": {**_CONVERT_XMP_MAY_CHANGE},
    "png->jxl": {**_CONVERT_XMP_MAY_CHANGE},
    "jxl->jpeg": {**_TURN_MAY_CHANGE, **_EXPORT_MAY_CHANGE, **_CONVERT_XMP_MAY_CHANGE},
    "jxl->png": {**_TURN_MAY_CHANGE, **_EXPORT_MAY_CHANGE, **_CONVERT_XMP_MAY_CHANGE},
    "jxl->jpeg:derived": {**_TURN_MAY_CHANGE, **_EXPORT_MAY_CHANGE, **_DERIVED_MAY_CHANGE,
                          **_CONVERT_XMP_MAY_CHANGE},
    "jxl->png:derived": {**_TURN_MAY_CHANGE, **_EXPORT_MAY_CHANGE, **_DERIVED_MAY_CHANGE,
                         **_CONVERT_XMP_MAY_CHANGE},
    # Two files of one kind: no script takes these routes; the tests compare
    # a file with a changed copy of it (one unit at a time).
    "jpeg->jpeg": {},
}
# Round 124: a decoded TIFF holds ONE XMP packet, on page 0 (the decoder's
# layout); a later page of it is compared with that packet (_metadata_diff's
# xmp_from0). Its History is page 0's chain: the later page's own entry (its
# encode record) has no place there. The test: the same History changed on
# page 0, or on a later page with an XMP packet of its own, still shows.
# Round 124: a REDUCED decode (--depth 8, --matrix, --basic with another
# profile, an approximated scanner profile, --target-icc) says so in the TIFF
# (jxlphoto-reduced:<what>, _mark_reduced) and never deletes its JXL, in this
# run or a later one (#801): its profile is the reduction itself. The test:
# the same profile change on a TIFF without the mark is unexpected.
# Round 124: a group whose page JXL is gone is decoded without it only under
# --allow-incomplete-groups (the decoder names it INCOMPLETE, "cannot be
# recovered"): the user's choice. The test: the same missing page without the
# flag is unexpected.
_MAY_CHANGE["jxl->tiff"][("pages", "missing")] = (
    "--allow-incomplete-groups: a page whose JXL is gone is left out, said INCOMPLETE",
    "if_incomplete_allowed")
_MAY_CHANGE["jxl->tiff"][("ICC", "profile")] = (
    "a reduced decode (jxlphoto-reduced) writes another profile, or none, on purpose; "
    "its JXL is kept", "if_reduced")
_MAY_CHANGE["jxl->tiff"][("XMP-xmpMM", "XMP-xmpMM:History")] = (
    "a decoded TIFF holds one XMP packet, page 0's: a later page's own History "
    "entries (its encode record) have no place in it", "if_page0_xmp")
# IFD0 tags of a master's EXIF that describe the layout of ANOTHER kind of
# image (a JPEG's chroma subsampling, the old JPEG-in-TIFF tables, a TIFF's
# free space): never patched into the decoded TIFF, whose layout tifffile
# wrote (the decoder's _tiff_patch_page). ExifTool never wrote them into a
# TIFF either (dev19); patched raw, 530 made tifffile refuse the page and
# 519-521 ExifTool refuse the file (round 119's check, M-1). Not metadata:
# left out without a word, and their loss is declared on jxl->tiff (round
# 124: a JPEG's master decoded to TIFF). The test: the same tag lost on
# another route is unexpected.
_PATCH_FOREIGN_LAYOUT_TAGS = frozenset({288, 289, 512, 515, 517, 518, 519, 520, 521, 530})
for _code in _PATCH_FOREIGN_LAYOUT_TAGS:
    _MAY_CHANGE["jxl->tiff"][("IFD0", str(_code))] = (
        "a layout tag of another kind of image (a JPEG's subsampling, old JPEG "
        "tables, free space): the decoded TIFF's layout is its own (round 119, M-1)",
        "if_lost")
# Round 124 (the battery's JPEG archives decoded to TIFF): a camera's or a
# program's EXIF whose IFD0 holds TIFF layout tags (ImageWidth/Length, the
# samples, a SilverFast scan's whole IFD0 with its strip offsets) -- in a
# decoded TIFF those codes are the TIFF's OWN layout, which tifffile writes;
# the EXIF's values describe another image's storage and have no place
# there. SampleFormat (339) stays compared (round 119's rule).
for _code in set(_TIFF_STRUCTURAL_TAGS) - {339}:
    _MAY_CHANGE["jxl->tiff"].setdefault(("IFD0", str(_code)), (
        "a layout tag in the source's EXIF IFD0: in the decoded TIFF that code "
        "is the TIFF's own layout, written by tifffile", "if_lost"))
# ExifTool writes the record's version (2:00, mandatory in IIM) whenever it
# writes an IPTC record: a JXL whose EXIF holds a record without it gives a
# TIFF whose record has it (measured, ExifTool 13.59).
_MAY_CHANGE["jxl->tiff"][("IPTC", "IPTC:ApplicationRecordVersion")] = (
    "ExifTool adds the IPTC record's version when it writes the record",
    "if_added")
del _code
# A route name that is not a key here is an "unread" difference (N-9 of the
# round's check): it would run with no allowance and never be enforced.
#
# Round 124 (D-5, section 3.3 of plan 261207): the three verdicts of a
# difference, never silence.
# - declared (_MAY_CHANGE above): what the route changes on purpose; not a
#   difference at all, no line per file;
# - reported (_REPORTED): what the route cannot carry, said per file -- one
#   WARNING, the source neither deleted nor replaced (every delete gate and
#   the recompressor's in-place swap ask _metadata_keep_reason), counted in
#   the run's summary ("Metadata: N file(s) with something left out, ...");
# - unexpected: any other -- the file's error (_MetadataMismatch: the output
#   never takes its final name), or, for an output a run finds already there
#   (--delete-skipped), its source kept and the file counted.
# Per route: (group, key) -> (reason, condition), as _MAY_CHANGE; a key "*"
# covers the group. Each entry has its reason and a test that the SAME key
# still shows when it changes for another reason
# (tests/test_crossfix_r124_metadata_enforced.py).
# D-12: below _EXIFTOOL_MINIMUM, ExifTool adds the tags it calls mandatory to
# every EXIF block it writes; such a tag the source did not have is said and
# keeps the source (the test: the same tag added with a current ExifTool is
# unexpected).
_OLD_EXIFTOOL_REPORTED = {
    (d, str(code)): (f"ExifTool older than {'.'.join(map(str, _EXIFTOOL_MINIMUM))} adds the "
                     f"EXIF tags it calls mandatory (update ExifTool)", "if_old_exiftool")
    for d, codes in _EXIFTOOL_MANDATORY_TAGS.items() for code in codes}
_REPORTED = {route: dict(_OLD_EXIFTOOL_REPORTED) for route in _MAY_CHANGE}
# Round 124: a TIFF page with a private tag over PRIVATE_TAG_BOX_MAX_BYTES (a
# 230 MB tag 51169 of a scanner, measured) keeps none of its private tags in
# the master (round 123, U-17: "none of the private tags when one is over the
# box limit"); the encoder says it per file ("Not carried") and keeps the
# TIFF. The test: the same tag lost from a page with no tag over the limit
# is unexpected.
_OVER_BOX_LIMIT = "a private tag of the page is over the tag box's limit, none carried: "
_REPORTED["tiff->jxl"][("tifftag", "*")] = (
    "a private tag of the page is over the tag box's limit (PRIVATE_TAG_BOX_MAX_BYTES): "
    "none of its private tags are carried", ("if_over_box_limit", "if_not_carried"))
# Round 125 (m4 of the whole-series review): the tags the encoder names in its
# "Not carried" line for a reason of their own get that reason, not the
# group's "over the tag box's limit" (an exact rule is tried before the
# group's). The test: the same tag lost on a TIFF the encoder did not name is
# unexpected.
for _code, _why in (
        (37724, "the Photoshop layers (TIFF tag 37724) are never carried into the JXL "
                "(\"Not carried\"): the TIFF is kept"),
        (50740, "the DNG private data (TIFF tag 50740) holds offsets into the TIFF and is "
                "never carried (\"Not carried\"): the TIFF is kept"),
        (34377, "the Photoshop image resources are not carried as they are (stored in a "
                "type that is not bytes, or over PRIVATE_TAG_BOX_MAX_BYTES; \"Not "
                "carried\"): the TIFF is kept")):
    _REPORTED["tiff->jxl"][("tifftag", str(_code))] = (_why, "if_not_carried")
del _code, _why
# Round 124: what the encoder itself says it does not carry ("Not carried",
# _record_unarchived: Photoshop layers 37724, DNG private data 50740, a
# Photoshop block of another type or over the box's limit, EXIF tags of a
# type the block cannot hold, a maker note it could not write, a private tag
# that is a pointer) -- the TIFF already held by every delete gate. A loss on
# such a TIFF is said and keeps it; the same loss on a TIFF the encoder did
# not name is unexpected (the test).
for _group in ("IFD0", "ExifIFD", "GPS", "Interop", "MakerNotes", "Photoshop", "IPTC"):
    _REPORTED["tiff->jxl"].setdefault((_group, "*"), (
        "the encoder says it does not carry this TIFF's content as it is (\"Not "
        "carried\"): the TIFF is kept", "if_not_carried"))
del _group
# Round 121's N-3: an XMP packet ExifTool refuses as a block, cannot read back
# or will not edit (Canon DPP's: duplicate properties, exif: properties that
# are not in ExifTool's exif table) is copied BY NAME by the transcoder
# (_copy_metadata, its _XMP_BY_NAME): ExifTool then leaves out what it cannot
# write and writes some values in its own form. Never silent, never the
# file's error: said per file and the source kept. The test: the same XMP
# differences on an output whose XMP went as a block are unexpected.
for _route in ("jpeg->jxl", "png->jxl", "jxl->jpeg", "jxl->png", "jxl->jpeg:derived",
               "jxl->png:derived"):
    _REPORTED[_route][("XMP-*", "*")] = (
        "the source's XMP could not be copied as stored (ExifTool refused, could not read "
        "back or would not edit the packet): copied by name, ExifTool leaves out or "
        "rewrites what it cannot write as it is", "if_xmp_by_name")
    # Round 124: a source packet that is not XML (damaged: NULs, cut, a
    # wrong closing tag -- round 121's M-1) cannot be compared at all; the
    # transcoder copies what ExifTool reads of it by name. Said, the source
    # kept; the same unreadable packet on an output whose XMP went as a
    # block is unexpected (the test).
    _REPORTED[_route][("XMP", "source")] = (
        "the source's XMP packet is damaged (not XML): what ExifTool reads of it was "
        "copied by name, nothing can be compared", "if_xmp_by_name_unread")
# Round 116 (D-3): what a pixel re-encode of a JPEG or PNG does not carry
# (_JPEG_SEGMENT_POLICY, _PNG_CHUNK_POLICY: a comment, a phone's own APP
# segments, an MPF index of images that are not previews, a PNG's chunks over
# the token budget) -- the transcoder says it per file ("Not carried") and its
# gates keep the source. Lost only; the test: a segment or chunk ADDED is
# unexpected.
# Round 124: a source whose EXIF block the raw reader refuses (a camera's
# Orientation written twice in IFD0, measured on a real iPhone JPEG) cannot
# be compared tag by tag: the source and the output's "unread" are reported
# (the source kept), never "the same". The output's EXIF unread while the
# source's reads is NOT covered: that is the writer's fault, unexpected.
for _route in _REPORTED:
    for _key in ("source", "output"):
        _REPORTED[_route][("EXIF", _key)] = (
            "the source's EXIF is a block the raw reader refuses (a tag written twice in "
            "one directory): not compared tag by tag", "if_source_exif_unread")
del _route, _key
_REPORTED["jpeg->jxl"][("JPEG segment", "*")] = (
    "a JPEG segment a pixel re-encode does not carry", "if_lost")
_REPORTED["png->jxl"][("PNG chunk", "*")] = (
    "a PNG chunk a pixel re-encode does not carry (over the token budget)", "if_lost")
# Round 124: an output whose EXIF went TAG BY TAG (the transcoder's _ExifPlan
# fell back: the block refused, unreadable or too large for a JPEG): ExifTool's
# copy by name rebuilds some tags itself (YCbCrPositioning, ComponentsConfiguration
# are left out with NoMandatory) and converts others. Said, the source kept;
# the same EXIF difference on an output written as a block is unexpected (the
# test). An existing rule of the group keeps its own condition too.
for _route in ("jpeg->jxl", "png->jxl", "jxl->jpeg", "jxl->png",
               "jxl->jpeg:derived", "jxl->png:derived"):
    if _route not in _REPORTED:
        continue
    for _grp in ("IFD0", "ExifIFD", "GPS", "Interop"):
        _old = _REPORTED[_route].get((_grp, "*"))
        if _old is None:
            _REPORTED[_route][(_grp, "*")] = (
                "the source's EXIF block could not go as it is and was copied tag by tag: "
                "ExifTool rebuilds or leaves out some tags", "if_exif_by_tag")
        else:
            _conds = _old[1] if isinstance(_old[1], tuple) else (_old[1],)
            _REPORTED[_route][(_grp, "*")] = (_old[0], _conds + ("if_exif_by_tag",))
del _route, _grp, _old
# Round 124: an EXIF too large for a JPEG's APP1 (a PNG's eXIf of 70 KB) goes
# tag by tag and ExifTool cuts what does not fit: the JPEG's EXIF then points
# past its segment. Said, the source kept; an output EXIF that cannot be read
# after a BLOCK write is unexpected (the test).
for _route in ("jxl->jpeg", "jxl->jpeg:derived"):
    _old = _REPORTED[_route].get(("EXIF", "output"))
    if _old is None:
        _REPORTED[_route][("EXIF", "output")] = (
            "the source's EXIF does not fit a JPEG's APP1: copied tag by tag, what did not "
            "fit is cut", "if_exif_by_tag_unread")
    else:
        _conds = _old[1] if isinstance(_old[1], tuple) else (_old[1],)
        _REPORTED[_route][("EXIF", "output")] = (
            _old[0] + "; or the source's EXIF did not fit a JPEG's APP1 and was copied tag "
            "by tag, what did not fit cut", _conds + ("if_exif_by_tag_unread",))
del _route, _old
# Round 124: a 16-bit PNG export cannot put back every chunk of the PNG the JXL
# was made from (a bKGD that names a colour of an 8-bit PNG, round 123's U-16):
# its delete gate keeps the JXL with that reason. Said; a chunk ADDED or
# CHANGED by the export stays unexpected (the test).
# Round 124: --multipage-mode ignore archives page 0 only, on purpose: said,
# the TIFF kept (its gate says "pages were discarded" too). The test: the same
# missing pages in split mode are unexpected.
# Round 124: a group whose page JXL is gone (no --allow-incomplete-groups)
# is still decoded -- the refusal is about deleting (#271's INCOMPLETE line) --
# and its JXLs are kept: said, never the file's error. With the flag it is
# declared (_MAY_CHANGE). The test: a page ADDED or a count otherwise changed
# stays unexpected.
_REPORTED["jxl->tiff"][("ICC", "profile")] = (
    "the decoded TIFF is tagged with the profile its source's EXIF IFD0 held (tag "
    "34675), not with the codestream's colour encoding", "if_icc_from_exif")
_REPORTED["jxl->tiff"][("pages", "missing")] = (
    "a page of the group has no JXL any more (INCOMPLETE): the TIFF holds the pages "
    "that are left, the JXLs are kept", "if_lost")
# Round 124 (#753): an input whose marks could not be read gets no
# jxlphoto-origin (only that input could give it one); the run already keeps
# it (_ORIGIN_UNREAD). Said; an origin lost on an input read well is
# unexpected (the test).
for _route in ("tiff->jxl", "jpeg->jxl", "png->jxl", "jxl->jxl"):
    _REPORTED[_route][("tokens", "jxlphoto-origin")] = (
        "the input's marks could not be read: the output has no jxlphoto-origin and "
        "the input is kept", "if_origin_unread")
del _route
# Round 124 (M-3 of round 119's check, measured on a real Sony JPEG of
# JPEG_varied): a maker note ExifTool reads NOTHING of whose bytes changed on
# ExifTool's copy (it "fixed" the note's offsets and dropped its PrintIM)
# cannot be told from damage: said, the source kept. A note ExifTool reads
# whose values changed stays unexpected (the test).
for _route in _REPORTED:
    _old = _REPORTED[_route].get(("MakerNotes", "*"))
    if _old is None:
        _REPORTED[_route][("MakerNotes", "*")] = (
            "a maker note ExifTool reads nothing of was rewritten by ExifTool's copy: "
            "nothing tells a rebuild from damage", "if_note_unparsed")
    else:
        _conds = _old[1] if isinstance(_old[1], tuple) else (_old[1],)
        _REPORTED[_route][("MakerNotes", "*")] = (_old[0], _conds + ("if_note_unparsed",))
    # N-10 of round 124's check: a note ExifTool reads nothing of that
    # differs outside its PrintIM block, in its own words.
    _REPORTED[_route].setdefault(("MakerNotes", str(_VERIFY_MAKER_NOTE)), (
        "the output's maker note differs outside the PrintIM block ExifTool drops "
        "(zeroed or damaged), and ExifTool reads nothing of it: nothing tells what it "
        "held", "if_note_not_printim"))
del _route, _old
# Round 129 (#1120): what the decoder says it does not carry into a TIFF ("Not carried
# into the TIFF", _note_exif_left_out: a later page's maker note whose offsets
# cannot be proven to follow it, a type a classic TIFF does not hold, a
# pointer's code inside an EXIF directory): the JXL is kept and the TIFF is a
# reduced decode ("exif"), as before round 124 made every loss without a rule
# the group's error -- such a group could not be decoded at all. The same loss
# in a page the decoder did not name stays unexpected (the test).
for _group in ("IFD0", "ExifIFD", "GPS", "Interop", "MakerNotes"):
    _old = _REPORTED["jxl->tiff"].get((_group, "*"))
    _REPORTED["jxl->tiff"][(_group, "*")] = (
        "the decoder says it does not carry it into the TIFF (\"Not carried into the "
        "TIFF\"): the JXL is kept",
        "if_not_carried") if _old is None else (
        _old[0], (_old[1] if isinstance(_old[1], tuple) else (_old[1],)) + ("if_not_carried",))
del _group, _old
_REPORTED["tiff->jxl"][("pages", "ignored")] = (
    "--multipage-mode ignore archives the first page only: the TIFF's other pages are "
    "not in the JXL", "if_lost")
_REPORTED["jxl->png"][("PNG chunk", "*")] = (
    "a PNG chunk the JXL carries as a token that this export cannot hold (the JXL "
    "is kept)", "if_lost")
# Round 124: a page >= 1 of a decoded TIFF has no XMP packet of its own -- the
# TIFF's is page 0's. A JXL page whose XMP is not page 0's (its TIFF page had a
# packet of its own, A-032) loses it in the TIFF: said, and the JXL kept. The
# test: the same XMP difference on page 0 is unexpected.
_REPORTED["jxl->tiff"][("XMP-*", "*")] = (
    "a decoded TIFF holds one XMP packet, on page 0: a later page's own XMP has no "
    "place in it", "if_later_page")
# Per route: True = a difference that is neither declared nor reported is the
# file's error (round 124; round 117 to 123: report only).
_METADATA_ENFORCE = {route: True for route in _MAY_CHANGE}

# Maker-note tags whose value is a FILE OFFSET (a preview's start): ExifTool
# moves the data on any rewrite and corrects the offset, so they are compared
# by presence only (the tiff-workflow's decision 7 of round 39).
# Keys of a reading that describe how a container stores the metadata, not
# the photo: never a difference on their own. The IPTC datasets of the record
# itself; a JPEG's extended-XMP pointer (a JXL holds the XMP whole, so the
# pointer has no place there -- the fields it pointed to are compared).
_STRUCTURE_KEYS = frozenset({"IPTC:ApplicationRecordVersion", "IPTC:CodedCharacterSet",
                             "IPTC:EnvelopeRecordVersion", "XMP-xmpNote:HasExtendedXMP"})
_MAKER_NOTE_OFFSETS = frozenset({"PreviewImageStart", "ThumbnailOffset", "JpgFromRawStart",
                                 "OtherImageStart"})
# Maker note values ExifTool changes on purpose when it copies a note: the
# size of a preview the camera kept OUTSIDE the note (ExifTool does not
# carry it, and writes 0), next to its offset (_MAKER_NOTE_OFFSETS), and
# Olympus's flag saying that preview is there (Yes -> No, measured on an
# Olympus camera JPEG). The decoder's maker-note check (round 119).
_MAKER_NOTE_PREVIEW_SIZES = frozenset({"PreviewImageLength", "ThumbnailLength",
                                       "JpgFromRawLength", "OtherImageLength",
                                       "PreviewImageValid"})
# M-3 of round 119's check (round 124): what ExifTool's rebuild of a maker
# note drops -- measured on the 16 camera files of JPEG_varied and the TIFF
# masters with a note: a preview image it does not carry (Casio, Nikon,
# Olympus, Pentax) and Nikon's ContrastCurve -- and what it adds (Panasonic's
# DataDump). Any other value of the source's note that ExifTool no longer
# reads is a loss.
_MAKER_NOTE_REBUILD_DROPS = frozenset({"PreviewImage", "ThumbnailImage", "JpgFromRaw",
                                       "OtherImage", "ContrastCurve"})
_MAKER_NOTE_REBUILD_ADDS = frozenset({"DataDump"})


# The start of _maker_note_reading_problem's answer for a note ExifTool reads
# nothing of on the source's side (round 124: reported, never the file's
# error -- the decoder's landing check and _REPORTED's "if_note_unparsed").
_MN_NOTHING_READ = "ExifTool reads nothing of"
# N-10 of round 124's check: a note ExifTool reads nothing of whose bytes
# differ OUTSIDE the PrintIM block ExifTool's copy drops (a note zeroed or
# damaged) is not that drop -- said in its own words (_printim_drop_only).
_MN_NOT_PRINTIM = ("the output's maker note differs outside the PrintIM block ExifTool "
                   "drops (zeroed or damaged): what it held is gone")
_MN_PRINTIM_TAG = 0x0E00


def _printim_drop_only(va, vb):
    """True when two maker notes of the same size differ only inside the
    source's PrintIM block (from its "PrintIM" signature, the length its
    entry gives) and in that entry's offset word: ExifTool's copy of a note
    it cannot parse (a Sony note whose PrintIM offset is wrong: measured on
    two real JPEGs). Pure."""
    if va is None or vb is None or len(va) != len(vb) or va == vb:
        return False
    sig = va.find(b"PrintIM")
    if sig < 0:
        return False
    allowed = None
    for bo in "<>":
        for start in _MN_IFD_STARTS:
            if start + 2 > len(va):
                break
            count = struct.unpack(bo + "H", va[start:start + 2])[0]
            if not 1 <= count <= _MN_IFD_MAX_ENTRIES or start + 2 + 12 * count > len(va):
                continue
            for i in range(count):
                at = start + 2 + 12 * i
                tag, typ, n = struct.unpack(bo + "HHI", va[at:at + 8])
                if tag == _MN_PRINTIM_TAG and typ == 7:
                    allowed = set(range(at + 8, at + 12)) | set(range(sig, min(len(va), sig + n)))
                    break
            if allowed is not None:
                break
        if allowed is not None:
            break
    if allowed is None:
        return False
    return all(i in allowed for i in range(len(va)) if va[i] != vb[i])
# Round 124: the detail of a decoded TIFF tagged with the profile its source's
# EXIF IFD0 held (tag 34675), reported on jxl->tiff (if_icc_from_exif).
_ICC_FROM_EXIF = ("the TIFF holds the profile its source's EXIF IFD0 held (tag 34675), "
                  "not the codestream's colour encoding")


def _maker_note_reading_problem(sread, dread, src_name="the source's",
                                dst_name="the output's", same_bytes=False):
    """M-3 of round 119's check: None when ExifTool's reading of the output's
    maker note (`dread`, every key "MakerNotes:<maker>:<tag>") holds what it
    reads of the source's (`sread`) -- called when the two notes' BYTES
    differ (ExifTool rebuilt it, or a writer broke it) -- else what is wrong.
    A value of the source that the output lost is a problem, except what a
    rebuild drops (_MAKER_NOTE_REBUILD_DROPS) and the preview offsets and
    sizes; a value both read that differs is a problem except those; a
    source note ExifTool reads NOTHING of is a problem (its bytes differ and
    nothing tells a rebuild from damage: N-3/M-3). `same_bytes`: the two
    notes hold the same bytes (only their offsets could not be found: a
    SilverFast 'LSI1' blob ExifTool does not parse) -- nothing read on
    either side is then no problem (round 124, measured on 7 real scans:
    dev23 passed them the same way). Pure."""
    sm = {k: v for k, v in sread.items() if k.startswith("MakerNotes:")}
    dm = {k: v for k, v in dread.items() if k.startswith("MakerNotes:")}
    if not sm and not dm and same_bytes:
        return None
    if not sm:
        return (f"{_MN_NOTHING_READ} {src_name} maker note, and its bytes in "
                f"{dst_name} differ: nothing tells a rebuild from damage")
    if not dm:
        return f"ExifTool reads none of {src_name} maker note in {dst_name}"
    free = _MAKER_NOTE_OFFSETS | _MAKER_NOTE_PREVIEW_SIZES

    def name(key):
        return key.rsplit(":", 1)[-1]

    lost = [name(k) for k in sorted(set(sm) - set(dm))
            if name(k) not in free and name(k) not in _MAKER_NOTE_REBUILD_DROPS]
    if lost:
        return (f"ExifTool no longer reads {len(lost)} value(s) of the maker note in "
                f"{dst_name}: {', '.join(lost[:6])}" + (" ..." if len(lost) > 6 else ""))
    changed = [name(k) for k in sorted(set(sm) & set(dm))
               if name(k) not in free and not _same_reading(sm[k], dm[k])]
    if changed:
        return (f"ExifTool reads other values in {dst_name} maker note: "
                f"{', '.join(changed[:6])}" + (" ..." if len(changed) > 6 else ""))
    return None


_TOKENS_ELSEWHERE = ("jxlphoto-tifftag", "jxlphoto-iccprofile")
# Relative tolerance of a real number (RATIONAL, FLOAT) ExifTool reads back.
_VERIFY_TOLERANCE = 1e-6
_VERIFY_WHOLE = re.compile(r"[+-]?\d+$")
# Bytes per element when a value is put in the canonical (big-endian) order.
_RAW_SWAP_UNIT = {3: 2, 8: 2, 4: 4, 9: 4, 11: 4, 13: 4, 5: 4, 10: 4,
                  12: 8, 16: 8, 17: 8, 18: 8}
_VERIFY_DETAIL_MAX = 160


def _file_kind(path):
    """'tiff', 'jpeg', 'png' or 'jxl' by the file's first bytes, else None."""
    return _file_kind_why(path)[0]


def _file_kind_why(path):
    """(_file_kind's answer, None) or (None, why): the file cannot be opened
    (the OSError's words) or is none of the four (N-8 of round 117's
    check: a locked file was "not a TIFF, JPEG, PNG or JXL")."""
    try:
        with open(path, "rb") as f:
            head = f.read(12)
    except OSError as e:
        return None, f"cannot open the file ({type(e).__name__}: {e})"
    kind = _file_kind_of_head(head)
    return kind, (None if kind else "not a TIFF, JPEG, PNG or JXL")


def _file_kind_of_head(head):
    if head[:4] in (b"II*\x00", b"MM\x00*", b"II+\x00", b"MM\x00+"):
        return "tiff"
    if head[:2] == b"\xff\xd8":
        return "jpeg"
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if head[:2] == b"\xff\x0a" or head == b"\x00\x00\x00\x0cJXL \r\n\x87\n":
        return "jxl"
    return None


def _raw_canonical(typ, value, bo):
    """`value` (bytes of TIFF type `typ` in byte order `bo`) in big-endian
    order, element by element (a RATIONAL's two halves each)."""
    unit = _RAW_SWAP_UNIT.get(typ)
    if value is None or unit is None or bo == ">":
        return None if value is None else bytes(value)
    return b"".join(value[i:i + unit][::-1] for i in range(0, len(value), unit))


def _exif_subdirs(f, bo, bigtiff, ifd0_tags, size):
    """{'IFD0', 'ExifIFD', 'GPS', 'Interop'} -> {code: _RawTag} from IFD0's
    tags and the directories its pointers name. _RawTiffError when a pointer
    does not lead to a directory."""
    dirs = {"IFD0": dict(ifd0_tags), "ExifIFD": {}, "GPS": {}, "Interop": {}}

    def follow(tags, code):
        t = tags.get(code)
        if t is None:
            return {}
        vals = _raw_numbers(t, bo)
        if not vals:
            raise _RawTiffError(f"the pointer {code} is not a number")
        return _raw_ifd(f, bo, bigtiff, int(vals[0]), 0, size, check_next=False,
                        allow_empty=True).tags

    dirs["ExifIFD"] = follow(ifd0_tags, 34665)
    dirs["GPS"] = follow(ifd0_tags, 34853)
    dirs["Interop"] = follow(dirs["ExifIFD"], 40965)
    return dirs


def _exif_blob_dirs(blob):
    """(byte order, dirs) of an EXIF block (a TIFF header and its IFDs, as a
    JXL's Exif box, a JPEG's APP1 or a PNG's eXIf hold it). _RawTiffError
    when it does not parse."""
    try:
        blob = bytes(blob)
        if len(blob) < 8 or blob[:2] not in (b"II", b"MM"):
            raise _RawTiffError("the EXIF block has no TIFF header")
        bo = "<" if blob[:2] == b"II" else ">"
        if struct.unpack(bo + "H", blob[2:4])[0] != 42:
            raise _RawTiffError("the EXIF block's header is not a TIFF one")
        first = struct.unpack(bo + "I", blob[4:8])[0]
        f = io.BytesIO(blob)
        ifd0 = _raw_ifd(f, bo, False, first, 0, len(blob), check_next=False,
                        allow_empty=True)
        return bo, _exif_subdirs(f, bo, False, ifd0.tags, len(blob))
    except _RawTiffError:
        raise
    except Exception as e:
        raise _RawTiffError(f"cannot parse the EXIF block ({type(e).__name__}: {e})") from e


def _exif_block_edited(blob, orientation_one=False, drop_ifd1=False, swap_sizes=False,
                       sizes=None, software=False, orientation=None, interop_clear=False):
    """The EXIF block `blob` with the recompressor's and the transcoder's
    own edits made in it, raw (round 120's check, M-1/M-2/N-3; round 121 for
    the transcoder's exports): ExifTool rewrote the whole block for any of
    them, rebuilt maker notes it could parse and refused the files whose
    maker notes it could not.

    APPEND ONLY: every byte of the block stays where it is (a maker note and
    every offset in it with it); a value that grows, and a directory that
    gains or loses an entry, are written again after the block's end, and
    the one pointer to them changes. A block that then outgrows a JPEG's
    EXIF segment (_EXIF_BLOCK_JPEG_MAX) while the source's fitted -- djxl
    cannot write a JPEG of it: "Bogus marker length" -- is written over
    its unreferenced tail instead (_exif_block_free_tail: the dropped
    thumbnail, a camera's zero padding), else refused. What it does:
    - `orientation_one`: IFD0's Orientation (274) set to 1, in its own type;
      none added (no tag means 1);
    - `drop_ifd1`: IFD0's next-IFD pointer set to 0 (the thumbnail's bytes
      stay, unreferenced);
    - `swap_sizes`: ExifIFD's 40962/40963 exchanged whole (type, count,
      value: a LONG stays a LONG); one alone takes the other's code;
    - `sizes` (w, h): 40962/40963 set, each in its own type when SHORT or
      LONG and the value fits, else SHORT up to 65535, LONG above; added when
      absent (an ExifIFD made when there is none);
    - `software`: False = untouched; bytes = IFD0's Software (305) set to
      them (ASCII, a NUL added), added when absent; b"" = removed;
    - `orientation` (1-8, round 121): IFD0's Orientation set to it in its
      own type; added (a SHORT) when absent and not 1 -- the transcoder's
      JPEG turned back into its stored order (JPEG_ORIENTATION "original");
      1 is `orientation_one`;
    - `interop_clear` (round 121): InteropIndex and InteropVersion (1, 2)
      taken out of the Interop IFD (a colour-converted export, #637); an
      Interop IFD left empty goes with its pointer.
    _RawTiffError on a block whose directories do not parse, or that would
    not fit a JPEG's EXIF segment any more."""
    bo, _dirs = _exif_blob_dirs(blob)
    edits = dict(orientation_one=orientation_one, drop_ifd1=drop_ifd1,
                 swap_sizes=swap_sizes, sizes=sizes, software=software,
                 orientation=orientation, interop_clear=interop_clear)
    out = _exif_block_edits_at(blob, bo, len(blob), **edits)
    if len(out) > _EXIF_BLOCK_JPEG_MAX >= len(blob):
        free = _exif_block_free_tail(blob, bo, drop_ifd1)
        if free is not None:
            out = _exif_block_edits_at(blob, bo, free, **edits)
        if len(out) > _EXIF_BLOCK_JPEG_MAX:
            raise _RawTiffError(f"the edited block ({len(out)} bytes) would not fit a "
                                f"JPEG's EXIF segment ({_EXIF_BLOCK_JPEG_MAX})")
    return out


# The most an EXIF block can be inside a JPEG's APP1 (65535 less the
# segment's length field and its "Exif\0\0"): djxl copies a JXL's block
# into the JPEG it writes, and fails on a larger one ("Bogus marker
# length", measured, libjxl 0.13).
_EXIF_BLOCK_JPEG_MAX = 65535 - 2 - 6


def _exif_block_free_tail(blob, bo, drop_ifd1):
    """Where the EXIF block's unreferenced tail starts, or None: past the
    end of everything something in it points at -- the header, every
    directory of IFD0, ExifIFD, GPS and Interop and every value they hold,
    the maker note (each offset its own directory holds inside it:
    _maker_note_inner_pointers; a note whose directory is not found, or one
    such offset outside it = None, cannot tell; so is a SubIFD or another
    directory pointer) and, unless `drop_ifd1`, IFD1 and its values. What may
    be written over is ZEROS ONLY, or -- when IFD1 is dropped -- IFD1's
    directory, its values and its thumbnail (513/514): any other byte that
    is not zero (data a maker note points at that its own directory does not
    say, a camera's own) is kept, and the free tail starts after the last
    one (round 120's re-check, M-3: a Nikon preview past its note was
    written over, NEFBitDepth with it). None when nothing can be taken."""
    try:
        f = io.BytesIO(blob)
        size = len(blob)
        first = struct.unpack(bo + "I", blob[4:8])[0]
        ifd0 = _raw_ifd(f, bo, False, first, 0, size, check_next=False, allow_empty=True)
        ends = [8, first + 2 + 12 * len(ifd0.tags) + 4]
        dirs = _exif_subdirs(f, bo, False, ifd0.tags, size)
        for code, name in ((34665, "ExifIFD"), (34853, "GPS")):
            t = ifd0.tags.get(code)
            if t is not None:
                at = int(_raw_numbers(t, bo)[0])
                ends.append(at + 2 + 12 * len(dirs[name]) + 4)
        t = dirs["ExifIFD"].get(40965)
        if t is not None:
            at = int(_raw_numbers(t, bo)[0])
            ends.append(at + 2 + 12 * len(dirs["Interop"]) + 4)
        for tags in dirs.values():
            for code, t in tags.items():
                if code == 330 or (t.type == 13 and code not in (34665, 34853, 40965)):
                    return None                 # a directory this does not follow
                ends.append(t.offset + t.size)
        mn = dirs["ExifIFD"].get(37500)
        mn_targets = []
        if mn is not None:
            # Its own directory's offsets must all point inside it: one
            # outside, or a note whose directory is not found, is "cannot
            # tell". A note that counts from its own header may point past
            # its declared size (a camera's data): every value it points at,
            # with its size, is a structure the tail may not start inside
            # (round 124, N-10 of round 120's check: a "14 0 0 0" the note
            # points at, last in the block, ended in zeros taken for padding).
            if mn.value is None:
                return None
            ptrs = _maker_note_inner_pointers(mn.value, bo)
            if ptrs is None or any(not mn.offset <= v < mn.offset + mn.size for v in ptrs):
                return None
            layout = _maker_note_layout(mn.value, bo, mn.offset)
            if layout is None:
                return None
            for a, b in layout[0]:
                if 0 <= a < size:            # past the block: nothing here to keep
                    ends.append(min(b, size))
            mn_targets = [t for t in layout[1] if mn.offset + mn.size <= t < size]
        if ifd0.next_offset and not drop_ifd1:
            ifd1 = _raw_ifd(f, bo, False, ifd0.next_offset, 0, size, check_next=False)
            if ifd1.next_offset:
                return None
            ends.append(ifd0.next_offset + 2 + 12 * len(ifd1.tags) + 4)
            ends += [t.offset + t.size for t in ifd1.tags.values()]
            for code, length in ((513, 514),):
                if code in ifd1.tags and length in ifd1.tags:
                    ends.append(int(_raw_numbers(ifd1.tags[code], bo)[0])
                                + int(_raw_numbers(ifd1.tags[length], bo)[0]))
        # The dropped IFD1's own bytes: the only ones besides zeros that
        # may be written over.
        # (An IFD1 that does not parse, or is followed by another IFD,
        # gives none: its bytes are kept like any other.)
        ifd1_parts = []
        if ifd0.next_offset and drop_ifd1:
            try:
                ifd1 = _raw_ifd(f, bo, False, ifd0.next_offset, 0, size, check_next=False)
                parts = [(ifd0.next_offset, ifd0.next_offset + 2 + 12 * len(ifd1.tags) + 4)]
                parts += [(t.offset, t.offset + t.size) for t in ifd1.tags.values()]
                if 513 in ifd1.tags and 514 in ifd1.tags:
                    at = int(_raw_numbers(ifd1.tags[513], bo)[0])
                    parts.append((at, at + int(_raw_numbers(ifd1.tags[514], bo)[0])))
                if not ifd1.next_offset:
                    # N-10's variant: a part a maker-note offset points into
                    # is the note's data too (its preview may BE the
                    # thumbnail's bytes): kept like any other byte.
                    ifd1_parts = [(a, b) for a, b in parts
                                  if not any(a <= t < b for t in mn_targets)]
            except (_RawTiffError, TypeError, IndexError, struct.error):
                ifd1_parts = []
    except (_RawTiffError, TypeError, IndexError, struct.error):
        return None
    end = max(ends)
    # Past `end`, the last byte that is neither zero nor the dropped IFD1's.
    tail = bytearray(blob[end:]) if end < size else bytearray()
    for a, b in ifd1_parts:
        a, b = max(a, end), min(b, size)
        if a < b:
            tail[a - end:b - end] = bytes(b - a)
    kept = len(tail.rstrip(b"\x00"))
    end += kept
    end += end % 2
    if end >= size:
        return None
    return end


def _exif_block_edits_at(blob, bo, keep, orientation_one=False, drop_ifd1=False,
                         swap_sizes=False, sizes=None, software=False, orientation=None,
                         interop_clear=False):
    """_exif_block_edited's edits on the block's first `keep` bytes (what
    is appended goes after them)."""
    if orientation is None and orientation_one:
        orientation = 1
    if orientation is not None and (not isinstance(orientation, int)
                                    or not 1 <= orientation <= 8):
        raise _RawTiffError(f"an orientation of {orientation!r}")
    out = bytearray(blob[:keep])
    size_of = _RAW_TIFF_TYPE_SIZES

    def u16(at):
        return struct.unpack_from(bo + "H", out, at)[0]

    def u32(at):
        return struct.unpack_from(bo + "I", out, at)[0]

    def append(data):
        if len(out) % 2:
            out.append(0)
        at = len(out)
        out.extend(data)
        return at

    def load(at):
        n = u16(at)
        if at + 2 + 12 * n + 4 > keep:
            raise _RawTiffError(f"the IFD at byte {at} lies outside the EXIF block")
        ents = [[u16(at + 2 + 12 * i), u16(at + 4 + 12 * i), u32(at + 6 + 12 * i),
                 bytes(out[at + 10 + 12 * i:at + 14 + 12 * i])] for i in range(n)]
        return ents, u32(at + 2 + 12 * n)

    def field(typ, count, value):
        if count * size_of[typ] <= 4:
            return bytes(value).ljust(4, b"\x00")
        return struct.pack(bo + "I", append(value))

    def put(ents, code, typ, count, value):
        for e in ents:
            if e[0] == code:
                n = count * size_of[typ]
                if e[1] == typ and e[2] == count and n <= 4 and len(bytes(value)) == n:
                    # Round 121: a value of the same type and count written
                    # where it was; the field's unused bytes stay as stored
                    # (a firmware's SHORT Orientation `08 00 15 00`).
                    e[3] = bytes(value) + e[3][n:]
                else:
                    e[1:] = [typ, count, field(typ, count, value)]
                return False
        ents.append([code, typ, count, field(typ, count, value)])
        return True

    def store(at, ents, nxt, grown):
        """The IFD back in place, or written anew (its new offset) when its
        number of entries changed."""
        if grown:
            ents = sorted(ents, key=lambda e: e[0])
            data = struct.pack(bo + "H", len(ents))
            for code, typ, count, fld in ents:
                data += struct.pack(bo + "HHI", code, typ, count) + fld
            return append(data + struct.pack(bo + "I", nxt))
        for i, (code, typ, count, fld) in enumerate(ents):
            out[at + 2 + 12 * i:at + 14 + 12 * i] = struct.pack(bo + "HHI", code, typ,
                                                                 count) + fld
        struct.pack_into(bo + "I", out, at + 2 + 12 * len(ents), nxt)
        return at

    first = u32(4)
    ifd0, next0 = load(first)
    grown0 = False

    ptr = next((e for e in ifd0 if e[0] == 34665), None)
    want_exif = bool(swap_sizes or sizes or interop_clear)
    if ptr is not None and want_exif:
        if ptr[1] not in (4, 13) or ptr[2] != 1:
            raise _RawTiffError("the ExifIFD pointer is not one LONG")
        exif_at = struct.unpack(bo + "I", ptr[3])[0]
        if first <= exif_at < first + 2 + 12 * len(ifd0) + 4:
            # round 120's re-check, N-9: a loop back into IFD0
            raise _RawTiffError("the ExifIFD pointer points into IFD0")
        exif, next_e = load(exif_at)
    elif sizes:
        exif_at, exif, next_e = None, [], 0         # an ExifIFD made for them
    else:
        exif_at = None                              # nothing to swap
    if ptr is not None and want_exif or sizes:
        grown_e = exif_at is None
        if swap_sizes:
            w = next((e for e in exif if e[0] == 40962), None)
            h = next((e for e in exif if e[0] == 40963), None)
            if w is not None and h is not None:
                w[1:], h[1:] = h[1:], w[1:]
            elif w is not None or h is not None:
                # One alone takes the other's code (no code lies between the
                # two: the entries stay in their order).
                (w or h)[0] = 40963 if w is not None else 40962
        for code, value in zip((40962, 40963), sizes or ()):
            value = int(value)
            old = next((e for e in exif if e[0] == code), None)
            typ = old[1] if old is not None and old[1] in (3, 4) else 3
            if typ == 3 and value > 0xFFFF:
                typ = 4
            grown_e = put(exif, code, typ, 1,
                          struct.pack(bo + ("H" if typ == 3 else "I"), value)) or grown_e
        ip = next((e for e in exif if e[0] == 40965), None) if interop_clear else None
        if ip is not None:
            # Round 121: InteropIndex/InteropVersion out (a colour-converted
            # export, #637); the Interop IFD written again after the block,
            # or taken out with its pointer when nothing is left in it.
            if ip[1] not in (4, 13) or ip[2] != 1:
                raise _RawTiffError("the Interop pointer is not one LONG")
            ip_at = struct.unpack(bo + "I", ip[3])[0]
            if (first <= ip_at < first + 2 + 12 * len(ifd0) + 4 or exif_at is not None
                    and exif_at <= ip_at < exif_at + 2 + 12 * len(exif) + 4):
                raise _RawTiffError("the Interop pointer points into IFD0 or the ExifIFD")
            inter, next_i = load(ip_at)
            left = [e for e in inter if e[0] not in (1, 2)]
            if len(left) != len(inter):
                if left:
                    new_ip = store(ip_at, left, next_i, True)
                    put(exif, 40965, ip[1], 1, struct.pack(bo + "I", new_ip))
                else:
                    exif = [e for e in exif if e[0] != 40965]
                    grown_e = True
        new_at = store(exif_at, exif, next_e, grown_e)
        if new_at != exif_at:
            grown0 = put(ifd0, 34665, ptr[1] if ptr is not None else 4, 1,
                         struct.pack(bo + "I", new_at)) or grown0

    if orientation is not None:
        o = next((e for e in ifd0 if e[0] == 274), None)
        if o is not None:
            if o[1] not in (3, 4) or o[2] != 1:
                # round 120's re-check, N-9: not the one SHORT it should be
                raise _RawTiffError("the Orientation is not one SHORT or LONG")
            typ = o[1]
            put(ifd0, 274, typ, 1, struct.pack(bo + ("H" if typ == 3 else "I"), orientation))
        elif orientation != 1:
            # Round 121: none there (no tag means 1), and the export says
            # another one: added as a SHORT.
            grown0 = put(ifd0, 274, 3, 1, struct.pack(bo + "H", orientation)) or grown0
    if software is not False:
        if software:
            grown0 = put(ifd0, 305, 2, len(software) + 1, bytes(software) + b"\x00") or grown0
        elif any(e[0] == 305 for e in ifd0):
            ifd0 = [e for e in ifd0 if e[0] != 305]
            grown0 = True
    if drop_ifd1:
        next0 = 0
    new_first = store(first, ifd0, next0, grown0)
    if new_first != first:
        struct.pack_into(bo + "I", out, 4, new_first)
    out = bytes(out)
    _exif_blob_dirs(out)
    return out


# Round 120's check (M-1/M-2): the metadata command's EXIF edits that
# _exif_edits_of reads and _exif_block_edited makes on the block itself.
_SWAP_SIZE_ARGS = ("-ExifImageWidth<ExifImageHeight", "-ExifImageHeight<ExifImageWidth")
_SIZE_ARG_NAMES = {"-ExifImageWidth": "ExifImageWidth", "-ExifImageHeight": "ExifImageHeight",
                   "-ExifIFD:ExifImageWidth#": "ExifImageWidth",
                   "-ExifIFD:ExifImageHeight#": "ExifImageHeight"}
_INTEROP_CLEAR_ARGS = ("-InteropIFD:InteropIndex=", "-InteropIFD:InteropVersion=")


def _exif_arg_is_edit(a):
    """Is `a` (one exiftool argument, not an option's value) an EXIF edit?
    What is known NOT to touch the EXIF: the options, the IPTC copy (a JXL
    holds no IPTC; a JXL source none to copy) and every -XMP line."""
    return not (a in ("-overwrite_original", "-iptc:all") or a.lower().startswith("-xmp"))


# The options whose next argument is their value (never an edit).
_EXIFTOOL_VALUE_OPTIONS = ("-api", "-tagsfromfile", "-charset")


def _exif_edit_args(args):
    """(the arguments of `args` that are not EXIF edits, the EXIF edits), in
    their order. Round 121: the transcoder takes the edits out of its
    commands and makes them on the block (_exif_edits_of)."""
    kept, edits = [], []
    it = iter(args)
    for a in it:
        if a in _EXIFTOOL_VALUE_OPTIONS:
            kept.append(a)
            v = next(it, None)
            if v is not None:
                kept.append(v)
            continue
        (edits if _exif_arg_is_edit(a) else kept).append(a)
    return kept, edits


def _exif_edits_of(args):
    """({edit: value} for _exif_block_edited, [the command's other EXIF
    arguments]) of the metadata command `args` (its file last): the
    orientation reset (#623, A-036), a derivative's size and the record's
    visible Software (the recompressor, round 120); round 121 adds the
    transcoder's: an Orientation set to another value (a JPEG turned back
    into its stored order), the sizes it swaps back
    (`-ExifIFD:ExifImageWidth#=N`) and the Interop clear of a colour
    conversion (#637). What is known NOT to touch the EXIF is left out of
    both (_exif_arg_is_edit); anything else is in the second list (the block
    then goes before the command, as dev21 did, and the edit is never
    undone). The last of several Orientation values wins, as in ExifTool."""
    edits, other, swaps, orient, interop = {}, [], 0, None, 0
    it = iter(args[:-1])
    for a in it:
        if a in _EXIFTOOL_VALUE_OPTIONS:
            next(it, None)
            continue
        if not _exif_arg_is_edit(a):
            continue
        if a.startswith("-IFD0:Orientation#=") and a.split("=", 1)[1] in "12345678" \
                and len(a.split("=", 1)[1]) == 1:
            orient = int(a.split("=", 1)[1])
        elif a == _IFD1_CLEAR:
            edits["drop_ifd1"] = True
        elif a in _SWAP_SIZE_ARGS:
            swaps += 1
        elif "=" in a and a[:a.index("=")] in _SIZE_ARG_NAMES and \
                a.split("=", 1)[1].isdigit():
            edits.setdefault("_sizes", {})[_SIZE_ARG_NAMES[a[:a.index("=")]]] = \
                int(a.split("=", 1)[1])
        elif a.startswith("-Software="):
            edits["software"] = a.split("=", 1)[1]
        elif a in _INTEROP_CLEAR_ARGS:
            interop += 1
        else:
            other.append(a)
    if swaps == 2:
        edits["swap_sizes"] = True
    elif swaps:
        other += [a for a in args if a in _SWAP_SIZE_ARGS]
    if interop == 2:
        edits["interop_clear"] = True
    elif interop:
        other += [a for a in args if a in _INTEROP_CLEAR_ARGS]
    if orient == 1:
        edits["orientation_one"] = True
    elif orient is not None:
        edits["orientation"] = orient
    sizes = edits.pop("_sizes", None)
    if sizes is not None:
        if set(sizes) == {"ExifImageWidth", "ExifImageHeight"}:
            edits["sizes"] = (sizes["ExifImageWidth"], sizes["ExifImageHeight"])
        else:
            other += [a for a in args if "=" in a and a[:a.index("=")] in _SIZE_ARG_NAMES]
    return edits, other


def _drop_exif_boxes(path) -> list:
    """Round 120: take every Exif box (plain, or a brob holding one) out of
    the JXL cjxl just wrote -- its copy of the source's, which the source's
    own block replaces -- through a temp and os.replace (_write_box_parts).
    A bare codestream holds none; boxes that cannot be walked to the end of
    the file are the file's error. (The recompressor's convert_one; round
    121: the transcoder's lossy JPEG/PNG -> JXL.) Returns the boxes taken
    out, [(type, header, payload)], [] for none (round 129:
    _put_boxes_back)."""
    path = Path(path)
    with open(path, "rb") as f:
        end = f.seek(0, 2)
        f.seek(0)
        if f.read(2) == b"\xff\x0a":
            return []
        boxes = _jxl_boxes(f, end)
        if not boxes or boxes[-1][1] + boxes[-1][3] != end:
            raise RuntimeError("the new JXL's boxes could not be read to the end of the "
                               "file (to take cjxl's copy of the EXIF out)")
        parts, dropped = [], []
        for typ, pos, hdr, size in boxes:
            f.seek(pos)
            header = f.read(hdr)
            payload = f.read(size - hdr)
            if typ == b"Exif" or (typ == b"brob" and payload[:4] == b"Exif"):
                dropped.append((typ, header, payload))
                continue
            parts.append((typ, header, payload))
    if dropped:
        _write_box_parts(path, parts)
    return dropped


def _exif_boxes_of(path) -> list:
    """[(type, payload)] of every Exif box (plain, or a brob holding one) of a
    JXL, as stored; [] for none and for a bare codestream (round 129, #1122:
    a restamp compares them before and after). RuntimeError when the boxes
    cannot be walked to the end of the file."""
    with open(path, "rb") as f:
        end = f.seek(0, 2)
        f.seek(0)
        if f.read(2) == b"\xff\x0a":
            return []
        boxes = _jxl_boxes(f, end)
        if not boxes or boxes[-1][1] + boxes[-1][3] != end:
            raise RuntimeError("the JXL's boxes could not be read to the end of the file")
        out = []
        for typ, pos, hdr, size in boxes:
            if typ not in (b"Exif", b"brob"):
                continue
            f.seek(pos + hdr)
            payload = f.read(size - hdr)
            if typ == b"Exif" or payload[:4] == b"Exif":
                out.append((typ, payload))
        return out


def _put_boxes_back(path, taken) -> None:
    """Round 129 (#1122): the boxes _drop_exif_boxes took out, byte for byte,
    back in `path`, every box in the order every output gets
    (_ordered_box_parts, as reorder_jxl_boxes)."""
    _write_box_parts(path, _ordered_box_parts(
        _box_list(Path(path).read_bytes()) + list(taken)))


def _jpeg_app_segments(path):
    """[(marker, payload)] of a JPEG's segments up to its first SOS."""
    out = []
    with open(path, "rb") as f:
        if f.read(2) != b"\xff\xd8":
            raise _RawTiffError("not a JPEG")
        while True:
            b = f.read(1)
            if not b:
                raise _RawTiffError("the JPEG ends before its image")
            if b != b"\xff":
                raise _RawTiffError("a JPEG segment without its marker")
            m = f.read(1)
            while m == b"\xff":
                m = f.read(1)
            if not m:
                raise _RawTiffError("the JPEG ends before its image")
            marker = m[0]
            if marker in (0xD9, 0xDA):
                return out
            if marker == 0x01 or 0xD0 <= marker <= 0xD7:
                continue
            ln = f.read(2)
            if len(ln) < 2:
                raise _RawTiffError("a JPEG segment cut short")
            n = struct.unpack(">H", ln)[0] - 2
            payload = f.read(n)
            if n < 0 or len(payload) != n:
                raise _RawTiffError("a JPEG segment cut short")
            out.append((marker, payload))


def _png_chunks_of(path):
    """[(type, data)] of a PNG's chunks up to IEND."""
    out = []
    with open(path, "rb") as f:
        if f.read(8) != b"\x89PNG\r\n\x1a\n":
            raise _RawTiffError("not a PNG")
        while True:
            head = f.read(8)
            if len(head) < 8:
                raise _RawTiffError("the PNG ends before IEND")
            n, t = struct.unpack(">I4s", head)
            if t == b"IDAT":
                f.seek(n + 4, 1)
                out.append((t, b""))
                continue
            data = f.read(n)
            if len(data) != n or len(f.read(4)) != 4:
                raise _RawTiffError("a PNG chunk cut short")
            out.append((t, data))
            if t == b"IEND":
                return out


def _png_text_chunk(t, data):
    """(keyword, text bytes) of a tEXt/zTXt/iTXt chunk, or None."""
    try:
        key, rest = data.split(b"\x00", 1)
        if t == b"tEXt":
            return key, rest
        if t == b"zTXt":
            return key, zlib.decompress(rest[1:])
        if t == b"iTXt":
            flag, _method = rest[0], rest[1]
            _lang, rest = rest[2:].split(b"\x00", 1)
            _tkey, text = rest.split(b"\x00", 1)
            return key, (zlib.decompress(text) if flag else text)
    except (ValueError, IndexError, zlib.error):
        return None
    return None


def _raw_profile_bytes(text):
    """The bytes of an ImageMagick 'Raw profile type' text: "\\n<name>\\n
    <length>\\n<hex>"."""
    lines = text.decode("latin-1").strip().split("\n", 2)
    if len(lines) < 3:
        raise ValueError("a raw profile without its length")
    data = bytes.fromhex("".join(lines[2].split()))
    if len(data) != int(lines[1].strip()):
        raise ValueError("a raw profile of another length than it says")
    return data


def _exif_blob_of(g, path, kind):
    """The EXIF block (TIFF header first) a JXL, JPEG or PNG holds, None when
    it holds none. _RawTiffError when it cannot be read. A JXL's Brotli
    ('brob') Exif box is read through ExifTool (`-b -Exif`): no brotli module
    is shipped, and no reader = an error (fail closed)."""
    if kind == "jpeg":
        for marker, payload in _jpeg_app_segments(path):
            if marker == 0xE1 and payload[:6] == b"Exif\x00\x00":
                return payload[6:]
        return None
    if kind == "png":
        for t, data in _png_chunks_of(path):
            if t == b"eXIf":
                return data
            if t in (b"tEXt", b"zTXt", b"iTXt"):
                kt = _png_text_chunk(t, data)
                if kt and kt[0].lower() in (b"raw profile type exif",
                                            b"raw profile type app1"):
                    try:
                        blob = _raw_profile_bytes(kt[1])
                    except ValueError as e:
                        raise _RawTiffError(f"the PNG's EXIF text cannot be read ({e})")
                    return blob[6:] if blob[:6] == b"Exif\x00\x00" else blob
        return None
    if kind != "jxl":
        raise _RawTiffError("not a file with an EXIF block")
    with open(path, "rb") as f:
        end = f.seek(0, 2)
        f.seek(0)
        if f.read(2) == b"\xff\x0a":
            return None                          # a bare codestream holds none
        for typ, pos, hdr, size in _jxl_boxes(f, end):
            f.seek(pos + hdr)
            if typ == b"Exif":
                payload = f.read(size - hdr)
                if len(payload) < 4:
                    raise _RawTiffError("the Exif box is cut short")
                off = struct.unpack(">I", payload[:4])[0]
                if 4 + off > len(payload):
                    # an offset past the box's end: cannot tell what it
                    # held (one pointing AT the end holds nothing = no EXIF)
                    raise _RawTiffError("the Exif box's offset points past its end")
                # nothing after the offset = no EXIF (round 120's check, N-2,
                # and its re-check, N-7: the writer and the verifier agree)
                return payload[4 + off:] or None
            if typ == b"brob" and f.read(4) == b"Exif":
                return _exif_blob_via_exiftool(g, path)
    return None


def _exif_blob_via_exiftool(g, path, tag="Exif"):
    """A JXL's Brotli-compressed Exif (or XMP) box, through `exiftool -b
    -<tag>`."""
    if g is None:
        raise _RawTiffError(f"a Brotli {tag} box and no ExifTool to read it")
    fd, argfile = _new_file_in(g.TEMP_DIR or tempfile.gettempdir(), "tmp", ".args")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as af:
            af.write(g._ARGFILE_CHARSET)
            af.write(f"-b\n-{tag}\n" + str(path) + "\n")
        r = _run_exiftool_file(g, argfile, g.EXIFTOOL_TIMEOUT, text=False)
    finally:
        try:
            os.unlink(argfile)
        except OSError:
            pass
    data = r.stdout or b""
    if r.returncode != 0 or not data or (tag == "Exif" and data[:2] not in (b"II", b"MM")):
        raise _RawTiffError(f"the Brotli {tag} box could not be read by ExifTool")
    return data


def _exif_dirs(path, page=0, g=None):
    """(byte order, {'IFD0', 'ExifIFD', 'GPS', 'Interop'} -> {code:
    _RawTag}) of the file at `path`, read RAW: the page `page` of a TIFF
    (its IFD0 holds the structural tags too), the Exif box of a JXL, the
    APP1 of a JPEG, the eXIf (or raw-profile text) of a PNG. A file without
    EXIF: byte order None and four empty directories. _RawTiffError on
    anything that cannot be read (fail closed)."""
    empty = {"IFD0": {}, "ExifIFD": {}, "GPS": {}, "Interop": {}}
    try:
        kind, why = _file_kind_why(path)
        if kind == "tiff":
            raw = _raw_tiff(path)
            if page >= len(raw.pages):
                raise _RawTiffError(f"the TIFF has no page {page}")
            with open(path, "rb") as f:
                return raw.byteorder, _exif_subdirs(f, raw.byteorder, raw.bigtiff,
                                                    raw.pages[page].tags, raw.file_size)
        if kind is None:
            raise _RawTiffError(why)            # cannot be opened, or none of the four
        blob = _exif_blob_of(g, path, kind)
        if blob is None:
            return None, empty
        return _exif_blob_dirs(blob)
    except (_RawTiffError, MemoryError):
        raise
    except OSError as e:
        raise _RawTiffError(f"cannot read the file ({e})") from e
    except Exception as e:
        raise _RawTiffError(f"cannot read the EXIF ({type(e).__name__}: {e})") from e


def _pixel_sum(arrays) -> str:
    """`jxlphoto-pixsum:` value for pixel pages, in page order: "<pages>:<md5>".

    Hashes each page's shape, dtype and samples (little-endian), so the sum
    of the arrays the decoder writes equals the sum of the same pages read
    back with tifffile — and an edit to any sample changes it."""
    import numpy as np
    h = hashlib.md5()
    n = 0
    for a in arrays:
        a = np.ascontiguousarray(a)
        if a.dtype.byteorder == '>':
            a = np.ascontiguousarray(a.astype(a.dtype.newbyteorder('<')))
        h.update(f"{a.shape}|{a.dtype.str}|".encode("ascii"))
        h.update(memoryview(a).cast('B'))
        n += 1
    return f"{n}:{h.hexdigest()}"


def _tiff_page_tags(path, page):
    """{code: _RawTag} of page `page` of a TIFF, plus its byte order and the
    number of pages."""
    raw = _raw_tiff(path)
    if page >= len(raw.pages):
        raise _RawTiffError(f"the TIFF has no page {page}")
    return raw.pages[page].tags, raw.byteorder, len(raw.pages)


def _unrecorded_thumbnail_pages(path, n_pages, bo):
    """How many pages after the first of a TIFF are reduced images
    (SubfileType bit 1) that are JPEG-compressed (6, 7) or neither grey nor
    RGB: the thumbnail pages the encoder neither archives nor records
    (its _record_dropped_pages: the decoder's own JPEG preview, a program's
    JPEG or YCbCr thumbnail). 0 when a page cannot be read (round 124)."""
    def first(tags, code):
        t = tags.get(code)
        vals = _raw_numbers(t, bo) if t is not None else None
        return int(vals[0]) if vals else None

    n = 0
    for i in range(1, n_pages):
        try:
            tags = _tiff_page_tags(path, i)[0]
        except _RawTiffError:
            return 0
        if (first(tags, 254) or 0) & 1 and (first(tags, 259) in (6, 7)
                                            or first(tags, 262) not in (1, 2)):
            n += 1
    return n


# === The EXIF block of a TIFF page (round 118, U-13/U-19/U-20/U-22) ===
#
# The encoder writes a master's EXIF as ONE block built here from the TIFF
# page's own directories, raw: every tag with its type, count and bytes as
# stored, in the TIFF's byte order (`-Exif<=`, measured byte for byte:
# the plan's M1/M2). ExifTool's tag copy (-exif:all#) rewrote values
# (10/2500 -> 1/250), invented the tags it calls mandatory (ExifVersion,
# ColorSpace...), moved private IFD0 tags into the ExifIFD and left out the
# IFD0 tags it does not know (280, 281, 333...). What goes in is decided by
# the metadata verifier's own lists, so the two cannot disagree:
# - IFD0: the page's tags but the layout ones (_TIFF_STRUCTURAL_TAGS), the
#   pointers (_VERIFY_EXIF_POINTERS, _VERIFY_OTHER_POINTERS), the ones that
#   travel elsewhere (_VERIFY_TIFF_ELSEWHERE: XMP, ICC, IPTC, Photoshop) and
#   the private ones (>= 32768: their jxlphoto-tifftag token, or left out as
#   before) except _EXIF_BLOCK_PRIVATE_TAGS, the ones ExifTool always put in
#   the EXIF (Copyright, the Windows XP* tags, PrintIM);
# - ExifIFD (its Interop pointer rebuilt), GPS and Interop: every tag, the
#   maker note (37500) aside: the encoder copies it with ExifTool after the
#   block (`-MakerNotes`, which corrects the offsets inside it: M2/M3), or
#   puts it in the block raw when ExifTool cannot rebuild it (D-8);
# - a tag of a 64-bit or IFD type (13, 16, 17, 18: a BigTIFF's, or a
#   pointer) or one larger than _RAW_EXIF_TAG_MAX is left out and named.
# A BigTIFF page gives a classic block. The block has no IFD1.
_EXIF_BLOCK_PRIVATE_TAGS = frozenset({33432, 40091, 40092, 40093, 40094, 40095, 50341})
_RAW_EXIF_TAG_MAX = 1 << 20
_RAW_MN_PLACE_MAX = 60 * 1024   # a raw maker note at its own offset: the block stays a JPEG APP1's size
_EXIF_BLOCK_LEFT_OUT_TYPES = frozenset({13, 16, 17, 18})


def _exif_block_dirs(tiff_path, page_idx):
    """(byte order, {'IFD0', 'ExifIFD', 'GPS', 'Interop'} -> {code: _RawTag},
    info) of what the EXIF block of page `page_idx` of a TIFF is made from
    (_exif_blob_from_tiff_page), before the tags are filtered. A page after
    the first without an ExifIFD (or a GPS IFD) of its own takes page 0's
    (D-6): info['inherited'] says so, info['exif_from'] names the page whose
    ExifIFD (and Interop) is used, info['exif_pages'] how many pages have
    one. _RawTiffError when the TIFF cannot be read raw."""
    raw = _raw_tiff(tiff_path)
    if page_idx >= len(raw.pages):
        raise _RawTiffError(f"the TIFF has no page {page_idx}")
    with open(tiff_path, "rb") as f:
        dirs = _exif_subdirs(f, raw.byteorder, raw.bigtiff, raw.pages[page_idx].tags,
                             raw.file_size)
        info = {"inherited": False, "exif_from": page_idx if 34665 in
                raw.pages[page_idx].tags else None,
                "exif_pages": sum(1 for p in raw.pages if 34665 in p.tags)}
        if page_idx > 0:
            own = raw.pages[page_idx].tags
            first = None
            for ptr, names in ((34665, ("ExifIFD", "Interop")), (34853, ("GPS",))):
                if ptr in own or ptr not in raw.pages[0].tags:
                    continue
                if first is None:
                    first = _exif_subdirs(f, raw.byteorder, raw.bigtiff, raw.pages[0].tags,
                                          raw.file_size)
                for name in names:
                    dirs[name] = first[name]
                info["inherited"] = True
                if ptr == 34665:
                    info["exif_from"] = 0
    return raw.byteorder, dirs, info


def _exif_blob_from_tiff_page(tiff_path, page_idx, raw_maker_note=False, software=None):
    """The EXIF block of page `page_idx` of a TIFF, built raw (see above):
    (bytes, or None when the page has nothing for it; left_out, a list of
    (directory, code, why) of the tags that could not go in; info:
    _exif_block_dirs's, plus 'maker_note' True when the block's ExifIFD has a
    maker note and 'byteorder'). `raw_maker_note`: the maker note goes into
    the block as its raw bytes (D-8: ExifTool cannot rebuild it; round 129: it
    is plain bytes, _maker_note_plain); info['maker_note_placement'] says how:
    "original" (at its own offset), "anywhere", "plain", "dropped". `software`:
    None = IFD0 Software as stored; a string = the encoder's own value for it
    (the encode record's visible copy, or the stale record taken out), "" =
    no Software tag. Pure; _RawTiffError when the TIFF cannot be read raw."""
    bo, dirs, info = _exif_block_dirs(tiff_path, page_idx)
    info["byteorder"] = bo
    info["maker_note"] = _VERIFY_MAKER_NOTE in dirs["ExifIFD"]
    info["maker_note_tag"] = dirs["ExifIFD"].get(_VERIFY_MAKER_NOTE)
    left_out = []
    skip_ifd0 = (set(_TIFF_STRUCTURAL_TAGS) | set(_VERIFY_EXIF_POINTERS)
                 | set(_VERIFY_OTHER_POINTERS) | set(_VERIFY_TIFF_ELSEWHERE))

    def pick(name, tags):
        out = {}
        for code, t in tags.items():
            if name == "IFD0" and code == 339 and _sample_format_kept(t, bo):
                pass                        # round 119 (U-24): a SampleFormat that is not 1
            elif name == "IFD0" and (code in skip_ifd0 or (
                    code >= 32768 and code not in _EXIF_BLOCK_PRIVATE_TAGS)):
                continue
            if name == "ExifIFD" and code in _VERIFY_EXIF_POINTERS:
                continue
            if name == "ExifIFD" and code == _VERIFY_MAKER_NOTE and not raw_maker_note:
                continue
            if t.type in _EXIF_BLOCK_LEFT_OUT_TYPES:
                left_out.append((name, code, f"type {t.type}, which a classic EXIF "
                                             f"block cannot hold"))
            elif t.value is None or t.size > _RAW_EXIF_TAG_MAX:
                left_out.append((name, code, f"{t.size:,} bytes (limit "
                                             f"{_RAW_EXIF_TAG_MAX:,})"))
            else:
                out[code] = (t.type, t.count, bytes(t.value))
        return out

    d = {name: pick(name, dirs[name]) for name in ("IFD0", "ExifIFD", "GPS", "Interop")}
    # B-1 of round 118's check: a raw maker note sits where it sat in the TIFF
    # (its inner offsets count from the TIFF header), else anywhere only when
    # it provably holds no such offset, else it is left out (never written
    # with offsets that point outside it). A plain one (round 129) sits
    # anywhere from the start, without the zeros its own offset would need.
    mn_at = None
    info["maker_note_placement"] = None
    if raw_maker_note and _VERIFY_MAKER_NOTE in d["ExifIFD"]:
        t = dirs["ExifIFD"][_VERIFY_MAKER_NOTE]
        if _maker_note_plain(t):
            info["maker_note_placement"] = "plain"     # anywhere: nothing in it points
        elif t.offset is not None and 8 <= t.offset and t.offset + t.size <= _RAW_MN_PLACE_MAX:
            mn_at = int(t.offset)
            info["maker_note_placement"] = "original"
        elif t.offset is not None and _maker_note_pointers_outside(
                t, bo, t._replace(offset=-1 - t.size)) == 0:
            info["maker_note_placement"] = "anywhere"
        else:
            del d["ExifIFD"][_VERIFY_MAKER_NOTE]
            info["maker_note_placement"] = "dropped"
            left_out.append(("ExifIFD", _VERIFY_MAKER_NOTE,
                             f"the camera's maker note: its inner offsets count from the "
                             f"TIFF's start and it cannot sit where it sat (byte "
                             f"{t.offset}, {t.size:,} bytes)"))
    if software is not None:
        d["IFD0"].pop(305, None)
        if software:
            sw = str(software).encode("utf-8") + b"\x00"
            d["IFD0"][305] = (2, len(sw), sw)
    if not any(d.values()):
        return None, left_out, info
    buf = bytearray((b"II*\x00" if bo == "<" else b"MM\x00*") + struct.pack(bo + "I", 8))
    if mn_at is not None:
        # The maker note at its own offset, zeros before it, IFD0 after it.
        buf.extend(b"\x00" * (mn_at - len(buf)))
        buf.extend(d["ExifIFD"][_VERIFY_MAKER_NOTE][2])
        if len(buf) % 2:
            buf.extend(b"\x00")
        buf[4:8] = struct.pack(bo + "I", len(buf))

    def write_ifd(tags, pointers, fixed=None):
        """Append one IFD (its values right after it, each at an even
        offset; a code in `fixed` points at the offset given there instead):
        {pointer code: where its value field is}."""
        allt = dict(tags)
        allt.update({p: (4, 1, b"\x00\x00\x00\x00") for p in pointers})
        codes = sorted(allt)
        start = len(buf)
        data_at = start + 2 + 12 * len(codes) + 4
        entries, data, at = bytearray(), bytearray(), {}
        for i, code in enumerate(codes):
            typ, count, value = allt[code]
            if len(value) <= 4:
                field = value + b"\x00" * (4 - len(value))
            elif fixed and code in fixed:
                field = struct.pack(bo + "I", fixed[code])
            else:
                field = struct.pack(bo + "I", data_at + len(data))
                data += value
                if len(data) % 2:
                    data += b"\x00"
            entries += struct.pack(bo + "HHI", code, typ, count) + field
            at[code] = start + 2 + 12 * i + 8
        buf.extend(struct.pack(bo + "H", len(codes)) + entries + struct.pack(bo + "I", 0))
        buf.extend(data)
        return {p: at[p] for p in pointers}

    def point(field_at):
        buf[field_at:field_at + 4] = struct.pack(bo + "I", len(buf))

    ifd0_ptrs = ([34665] if d["ExifIFD"] or d["Interop"] else []) + ([34853] if d["GPS"]
                                                                       else [])
    at0 = write_ifd(d["IFD0"], ifd0_ptrs)
    if 34665 in at0:
        point(at0[34665])
        at_e = write_ifd(d["ExifIFD"], [40965] if d["Interop"] else [],
                         fixed=None if mn_at is None else {_VERIFY_MAKER_NOTE: mn_at})
        if d["Interop"]:
            point(at_e[40965])
            write_ifd(d["Interop"], [])
    if 34853 in at0:
        point(at0[34853])
        write_ifd(d["GPS"], [])
    return bytes(buf), left_out, info


def _sample_format_kept(tag, bo):
    """True when a page's SampleFormat (339) is one the master keeps in its
    EXIF block and the decoder writes back (round 119, U-24): every value 1
    or 4 (void, which every reader takes as unsigned integers) and at least
    one 4. A signed or float format is never kept: the encoder refuses such
    a TIFF, and a tag saying it over unsigned samples would change the
    pixels' meaning."""
    try:
        vals = _raw_numbers(tag, bo)
    except Exception:
        return False
    return bool(vals) and set(int(v) for v in vals) <= {1, 4} and 4 in vals


def _exif_dirs_inherited(dirs, bo, first, first_bo):
    """The EXIF directories ('ExifIFD', 'Interop', 'GPS') of a later page's
    EXIF that are page 0's (round 118's D-6: the encoder gives a page without
    an ExifIFD or GPS IFD of its own page 0's, and the master says
    jxlphoto-exif:inherited): those equal to page 0's (`first`, its byte
    order `first_bo`), tag by tag as stored -- the maker note equal or
    moved with its offsets (_maker_note_relocated). `first` None (no page 0
    to compare with): none -- the page's directories are written as dev19
    did (round 119's check, N-4: taking them all lost a page's OWN ExifIFD
    when only its GPS was inherited). The Interop IFD goes
    with its ExifIFD. Pure (round 119: the decoder writes none of them on the
    page; the verifier then compares the page with the output's page 0)."""
    if first is None:
        return set()

    def equal(a_tags, b_tags, skip=()):
        a = {c: t for c, t in a_tags.items() if c not in skip}
        b = {c: t for c, t in b_tags.items() if c not in skip}
        if not a or set(a) != set(b):
            return False
        for c, t in a.items():
            u = b[c]
            if t.value is None or u.value is None or (t.type, t.count) != (u.type, u.count):
                return False
            if c == _VERIFY_MAKER_NOTE:
                if bytes(t.value) == bytes(u.value) or _maker_note_relocated(t, u):
                    continue
                return False
            if _raw_canonical(t.type, t.value, bo) != _raw_canonical(u.type, u.value, first_bo):
                return False
        return True

    out = set()
    if equal(dirs["ExifIFD"], first["ExifIFD"], skip=(40965,)) and (
            not dirs["Interop"] and not first["Interop"]
            or equal(dirs["Interop"], first["Interop"])):
        out |= {"ExifIFD", "Interop"}
    if equal(dirs["GPS"], first["GPS"]):
        out.add("GPS")
    return out


# === Patching a TIFF page's tags in place (round 119, U-14/U-21/U-23/U-24) ===
#
# The decoder writes a page's pixels with tifffile, then gives the page the
# tags its master's EXIF block holds, AS STORED: _tiff_patch_page appends the
# new values, the new ExifIFD / GPS / Interop directories and a new IFD for
# the page at the end of the file, then points the page's pointer (the
# header's, or the page before's next pointer) at that IFD. Nothing already
# in the file moves: every entry the page keeps is copied as its 12 bytes,
# so its strips, tiles and values stay where they were. Ported from
# tiff-workflow's tiffraw.py (`append_tags` + `_verify_appended`) and
# extended: a tag replaced, a tag removed, the EXIF directories written with
# their pointers, a maker note moved with its inner offsets corrected.
# After the write the file is read again raw and compared with what was
# meant (_verify_patched); any difference, or any failure of the write, puts
# the old pointer back and cuts the file to its old size (_patch_undo).
# Classic TIFF only (a BigTIFF raises: its tags are "not carried"); every
# value at an even offset; the file must stay under _PATCH_SIZE_LIMIT.
_PATCH_POINTERS = {34665: "ExifIFD", 34853: "GPS"}
_PATCH_REFUSED_CODES = frozenset({34665, 34853, 40965, 330, 513, 514})
_PATCH_REFUSED_TYPES = frozenset({13, 16, 17, 18})
_PATCH_SIZE_LIMIT = 1 << 32          # a classic TIFF's offsets are 32-bit


def _raw_swapped(typ, value):
    """`value` (bytes of TIFF type `typ`) in the other byte order."""
    unit = _RAW_SWAP_UNIT.get(typ)
    if unit is None:
        return bytes(value)
    return b"".join(value[i:i + unit][::-1] for i in range(0, len(value), unit))


def _maker_note_pointer_fields(value, bo):
    """[(position, offset, byte order)] of the value fields inside a maker
    note that hold an offset (a value of more than 4 bytes) counted from the
    TIFF's start; [] for a note whose offsets count from itself
    (_maker_note_self_relative); None when no IFD is found at the usual
    places, or an entry is of a type that may hold a pointer (13): such a
    note cannot be moved safely."""
    value = bytes(value)
    if _maker_note_self_relative(value):
        return []
    n = len(value)
    for order in (bo, ">" if bo == "<" else "<"):
        for start in _MN_IFD_STARTS:
            if start + 2 > n:
                break
            count = struct.unpack(order + "H", value[start:start + 2])[0]
            if not 2 <= count <= _MN_IFD_MAX_ENTRIES or start + 2 + 12 * count > n:
                continue
            out, ok = [], True
            for i in range(count):
                at = start + 2 + 12 * i
                _code, typ, cnt = struct.unpack(order + "HHI", value[at:at + 8])
                size = _RAW_TIFF_TYPE_SIZES.get(typ)
                if size is None or typ > 13 or cnt > (1 << 28):
                    ok = False
                    break
                if typ == 13:
                    return None
                if size * cnt > 4:
                    out.append((at + 8, struct.unpack(order + "I", value[at + 8:at + 12])[0],
                                order))
            if ok:
                return out
    return None


def _maker_note_moved(value, bo, old_at, new_at):
    """The maker note `value`, which sat at byte `old_at`, with its inner
    offsets made right for byte `new_at`; None when it cannot be moved
    safely (no IFD found, an offset that points outside the note, or one
    that would not fit 32 bits), and when every offset would also make
    sense counted from the note's own start (past its entries, inside it):
    a note of that kind without a TIFF header (Pentax's, which starts
    "PENTAX", a space, a NUL byte and "II") is then as likely as one counted
    from the TIFF's start, and nothing tells them apart (round 119's check,
    M-2)."""
    value = bytes(value)
    fields = _maker_note_pointer_fields(value, bo)
    if fields is None:
        return None
    n = len(value)
    if fields and all(max(p for p, _v, _o in fields) + 4 <= v < n for _p, v, _o in fields):
        return None
    out = bytearray(value)
    for pos, v, order in fields:
        if not old_at <= v < old_at + n:
            return None
        nv = v - old_at + new_at
        if not 0 <= nv <= 0xFFFFFFFF:
            return None
        out[pos:pos + 4] = struct.pack(order + "I", nv)
    return bytes(out)


def _tiff_patch_page(path, page_idx, set_tags=None, remove=(), subdirs=None,
                     maker_note=None, src_bo=None):
    """Give page `page_idx` of the classic TIFF at `path` other tags, in
    place (see above). `set_tags` {code: (type, count, bytes)}: tags added or
    replaced in the page's IFD; `remove`: codes taken out; `subdirs` None =
    the page's ExifIFD and GPS pointers kept as they are, else {'ExifIFD',
    'GPS', 'Interop'} -> {code: (type, count, bytes)}: the page's new EXIF
    directories (an empty one is not written, and its pointer goes); its
    pointers (34665, 34853, 40965) are made here and may not be given.
    `maker_note` (type, count, bytes, offset it sat at in its source): the
    ExifIFD's 37500, moved with its inner offsets (_maker_note_moved).
    `src_bo`: the byte order of the values given ('<' or '>'), the file's by
    default; values of another order are swapped element by element.
    _RawTiffError when the page cannot be patched, nothing changed then;
    when the write or its read-back fails, the file is put back as it was
    (the old pointer, the old size) before the error is raised."""
    s = _raw_tiff(path)
    if s.bigtiff:
        raise _RawTiffError("a BigTIFF: its tags are not patched")
    if not 0 <= page_idx < len(s.pages):
        raise _RawTiffError(f"the TIFF has no page {page_idx}")
    bo = s.byteorder
    src_bo = src_bo or bo
    page = s.pages[page_idx]

    def norm(code, typ, count, value):
        if code in _PATCH_REFUSED_CODES:
            raise _RawTiffError(f"tag {code} is a pointer, never patched")
        if typ not in _RAW_TIFF_TYPE_SIZES or typ in _PATCH_REFUSED_TYPES:
            raise _RawTiffError(f"tag {code} has type {typ}, which is not written")
        value = bytes(value)
        if len(value) != count * _RAW_TIFF_TYPE_SIZES[typ]:
            raise _RawTiffError(f"tag {code}: {len(value)} bytes for {count} x type {typ}")
        return (typ, count, value if src_bo == bo else _raw_swapped(typ, value))

    new0 = {c: norm(c, *v) for c, v in (set_tags or {}).items()}
    dirs = None
    if subdirs is not None:
        dirs = {k: {c: norm(c, *v) for c, v in (subdirs.get(k) or {}).items()}
                for k in ("ExifIFD", "GPS", "Interop")}
        if 37500 in dirs["ExifIFD"]:
            raise _RawTiffError("the maker note goes through maker_note=, never as a tag")
        if maker_note is not None:
            if src_bo != bo:
                raise _RawTiffError("a maker note in another byte order is not moved")
            dirs["ExifIFD"][37500] = None
    elif maker_note is not None:
        raise _RawTiffError("a maker note without its ExifIFD")
    rm = set(remove)
    base = s.file_size
    blob = bytearray(b"\0" * (base & 1))

    def at():
        return base + len(blob)

    def place(value):
        if len(value) <= 4:
            return value + b"\0" * (4 - len(value))
        where = at()
        blob.extend(value)
        if at() & 1:                     # the next value at an even offset
            blob.extend(b"\0")
        return struct.pack(bo + "I", where)

    def write_ifd(entries, nxt):
        where = at()
        blob.extend(struct.pack(bo + "H", len(entries)))
        for code in sorted(entries):
            blob.extend(entries[code])
        blob.extend(struct.pack(bo + "I", nxt))
        return where

    def entry(code, typ, count, field):
        return struct.pack(bo + "HHI", code, typ, count) + field

    def write_dir(tags, ptrs):
        """The values first, then the IFD; `ptrs` {code: offset}."""
        ents, moved = {}, None
        for code in sorted(tags):
            if tags[code] is None:
                continue
            typ, count, value = tags[code]
            ents[code] = entry(code, typ, count, place(value))
        if tags.get(37500, 0) is None:
            typ, count, value, old_at = maker_note
            mn_at = at()
            moved = (bytes(value) if mn_at == old_at else
                     _maker_note_moved(value, bo, old_at, mn_at))
            if moved is None:
                raise _RawTiffError("the maker note's inner offsets cannot follow it")
            ents[37500] = entry(37500, typ, count, place(moved))
        for code, off in ptrs.items():
            ents[code] = entry(code, 4, 1, struct.pack(bo + "I", off))
        return write_ifd(ents, 0), moved

    want_mn = None
    ptr0 = {}
    if dirs is not None:
        if dirs["GPS"]:
            ptr0[34853], _ = write_dir(dirs["GPS"], {})
        if dirs["ExifIFD"] or dirs["Interop"]:
            iptr = {}
            if dirs["Interop"]:
                iptr[40965], _ = write_dir(dirs["Interop"], {})
            ptr0[34665], want_mn = write_dir(dirs["ExifIFD"], iptr)
    with open(path, "rb") as f:
        raw_old = _raw_read_at(f, page.offset + 2, len(page.tags) * 12, s.file_size)
    old = {struct.unpack(bo + "H", raw_old[i * 12:i * 12 + 2])[0]: raw_old[i * 12:(i + 1) * 12]
           for i in range(len(page.tags))}
    ents = {}
    for code, e in old.items():
        if code in rm or code in new0:
            continue
        if dirs is not None and code in _PATCH_POINTERS:
            continue
        ents[code] = e
    for code, (typ, count, value) in new0.items():
        ents[code] = entry(code, typ, count, place(value))
    for code, off in ptr0.items():
        ents[code] = entry(code, 4, 1, struct.pack(bo + "I", off))
    if not ents:
        raise _RawTiffError("the page would have no tag left")
    ifd_at = write_ifd(ents, page.next_offset)
    if base + len(blob) >= _PATCH_SIZE_LIMIT:
        raise _RawTiffError(f"the file would reach {_PATCH_SIZE_LIMIT:,} bytes, beyond what a "
                            f"classic TIFF's offsets can name")
    try:
        with open(path, "r+b") as f:
            f.seek(base)
            f.write(bytes(blob))
            f.flush()
            os.fsync(f.fileno())
            f.seek(page.pointer_at)
            f.write(struct.pack(bo + "I", ifd_at))
            f.flush()
            os.fsync(f.fileno())
    except OSError as e:
        _patch_undo(path, page, base, bo)
        raise _RawTiffError(f"cannot write the TIFF ({e})") from e
    want = {"tags": new0, "dirs": dirs, "mn": want_mn, "remove": rm}
    try:
        _verify_patched(path, s, page_idx, want)
    except Exception as e:
        _patch_undo(path, page, base, bo)
        if isinstance(e, _RawTiffError):
            raise
        raise _RawTiffError(f"read back failed ({type(e).__name__}: {e})") from e


def _patch_undo(path, page, base, bo):
    """Put the page's old pointer back and cut the file to its old size."""
    try:
        with open(path, "r+b") as f:
            f.seek(page.pointer_at)
            f.write(struct.pack(bo + "I", page.offset))
            f.truncate(base)
            f.flush()
            os.fsync(f.fileno())
    except OSError:
        pass


def _verify_patched(path, before, page_idx, want):
    """Read the patched TIFF again raw: the same byte order and pages, every
    other page untouched (its IFD, tags and values where they were; the page
    before the patched one points at its new IFD), the patched page holding
    exactly the tags kept (unchanged, values where they were), the tags
    written and the pointers, and its EXIF directories exactly what was
    written (the maker note as moved). _RawTiffError on any difference."""
    after = _raw_tiff(path)
    if (after.byteorder != before.byteorder or after.bigtiff != before.bigtiff
            or len(after.pages) != len(before.pages)):
        raise _RawTiffError("read back: the file's pages changed")
    bo = after.byteorder

    def same(a, b):
        return ((a.type, a.count, a.value, a.size) == (b.type, b.count, b.value, b.size)
                and (a.size <= 4 or a.offset == b.offset))

    new0, dirs = want["tags"], want["dirs"]
    for i, (old, now) in enumerate(zip(before.pages, after.pages)):
        if i != page_idx:
            nxt = after.pages[page_idx].offset if i == page_idx - 1 else old.next_offset
            if (now.offset != old.offset or now.next_offset != nxt
                    or set(now.tags) != set(old.tags)):
                raise _RawTiffError(f"read back: page {i} is not what it was")
            for code, t in old.tags.items():
                if not same(now.tags[code], t):
                    raise _RawTiffError(f"read back: tag {code} of page {i} changed")
            continue
        keep = {c for c in old.tags if c not in want["remove"] and c not in new0
                and not (dirs is not None and c in _PATCH_POINTERS)}
        ptrs = set()
        if dirs is not None:
            if dirs["GPS"]:
                ptrs.add(34853)
            if dirs["ExifIFD"] or dirs["Interop"]:
                ptrs.add(34665)
        if set(now.tags) != keep | set(new0) | ptrs or now.next_offset != old.next_offset:
            raise _RawTiffError(f"read back: page {i} does not hold the tags written")
        if now.offset & 1:
            raise _RawTiffError(f"read back: page {i}'s IFD is at an odd offset")
        for code in keep:
            if not same(now.tags[code], old.tags[code]):
                raise _RawTiffError(f"read back: tag {code} of page {i} changed")
        for code, (typ, count, value) in new0.items():
            t = now.tags[code]
            if (t.type, t.count, t.value) != (typ, count, value) or (t.size > 4 and t.offset & 1):
                raise _RawTiffError(f"read back: tag {code} of page {i} is not what was "
                                    f"written")
        if dirs is None:
            continue
        with open(path, "rb") as f:
            got = _exif_subdirs(f, bo, False, now.tags, after.file_size)
        for name in ("ExifIFD", "GPS", "Interop"):
            exp = dirs[name]
            have = {c: t for c, t in got[name].items() if c != 40965}
            if set(have) != set(exp):
                raise _RawTiffError(f"read back: the {name} of page {i} does not hold "
                                    f"the tags written")
            for code, v in exp.items():
                t = have[code]
                if v is None:
                    if t.value is None or bytes(t.value) != want["mn"]:
                        raise _RawTiffError("read back: the maker note is not what was "
                                            "written")
                elif (t.type, t.count, t.value) != v:
                    raise _RawTiffError(f"read back: {name} tag {code} of page {i} is "
                                        f"not what was written")
        if bool(dirs["Interop"]) != (40965 in got["ExifIFD"]):
            raise _RawTiffError(f"read back: the Interop pointer of page {i} is wrong")


def _tifftag_tokens(tokens):
    """{code: (type, canonical bytes)} of the jxlphoto-tifftag tokens in
    `tokens` (a byte type's bytes as they are; a numeric type's in the order
    its token names). A token that does not parse: code None -> its text."""
    out = {}
    for tok in tokens or ():
        tok = str(tok)
        if not tok.startswith(_VERIFY_TIFFTAG):
            continue
        try:
            parts = tok[len(_VERIFY_TIFFTAG):].split(":")
            code, typ = int(parts[0]), int(parts[1])
            raw = bytes.fromhex(parts[2])
            bo = ">" if len(parts) > 3 and parts[3] == "MM" else "<"
            out[code] = (typ, _raw_canonical(typ, raw, bo))
        except (ValueError, IndexError):
            out.setdefault(None, []).append(tok)
    return out


def _short_value(value, n=_VERIFY_DETAIL_MAX):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=True,
                                                           default=str)
    return text if len(text) <= n else text[:n - 3] + "..."


def _raw_tag_text(typ, value, bo):
    """A raw tag's value for a detail line: numbers, or the text/bytes."""
    if value is None:
        return "(not loaded)"
    value = bytes(value)
    if typ == 2:
        return _short_value(repr(value), 80)
    if typ in (5, 10):
        fmt = "I" if typ == 5 else "i"
        vals = struct.unpack(bo + fmt * (len(value) // 4), value[:len(value) // 4 * 4])
        return _short_value([f"{vals[i]}/{vals[i + 1]}"
                             for i in range(0, len(vals) - 1, 2)], 80)
    code = _RAW_TIFF_STRUCT.get(typ)
    if code is not None and typ not in (1, 6, 7):
        size = _RAW_TIFF_TYPE_SIZES[typ]
        return _short_value(list(struct.unpack(bo + code * (len(value) // size),
                                               value[:len(value) // size * size])), 80)
    return value[:24].hex() + ("..." if len(value) > 24 else "")


def _same_number(a, b):
    return a == b or abs(a - b) <= _VERIFY_TOLERANCE * max(abs(a), abs(b))


def _same_reading(a, b, exact=False):
    """ExifTool's reading of a value in the source (`a`) and the output
    (`b`): the same text, the same numbers (a real one to _VERIFY_TOLERANCE,
    also inside a space-separated list; two WHOLE numbers only when equal),
    and a struct or list with every field of `a` and the same value in each,
    and no field `a` lacks (a field whose value is empty carries nothing and
    may be missing on either side: N-3 of round 117's check). The
    tiff-workflow's _same_value. `exact`: the text only, never as numbers
    (an XMP value is text: "15.10" is not "15.1", M-4)."""
    if isinstance(a, dict):
        return isinstance(b, dict) and all(
            _same_reading(v, b[k], exact) if k in b else v in ("", [], {})
            for k, v in a.items()) and all(
            v in ("", [], {}) for k, v in b.items() if k not in a)
    if isinstance(a, list):
        return isinstance(b, list) and len(a) == len(b) and all(
            _same_reading(x, y, exact) for x, y in zip(a, b))
    if a == b:
        return True
    if exact:
        return str(a) == str(b) and type(a) is type(b)
    num = (int, float)
    if isinstance(a, num) and isinstance(b, num) and not isinstance(a, bool) \
            and not isinstance(b, bool):
        if isinstance(a, int) and isinstance(b, int):
            return False
        return _same_number(float(a), float(b))
    ta, tb = str(a).split(), str(b).split()
    if len(ta) != len(tb) or not ta or str(a) != " ".join(ta) or str(b) != " ".join(tb):
        return False
    try:        # numbers only: a text that differs, also in its spaces, is another text
        pairs = [(x, y, float(x), float(y)) for x, y in zip(ta, tb)]
    except ValueError:
        return False
    return all(int(x) == int(y) if _VERIFY_WHOLE.match(x) and _VERIFY_WHOLE.match(y)
               else _same_number(fx, fy) for x, y, fx, fy in pairs)


def _diff_keys(answer):
    """ExifTool's -G0:1 reading as the verifier names it: the family-1 group
    ("XMP-dc:...", "ExifIFD:..."), and a maker note's
    "MakerNotes:<maker>:<tag>" (its family-1 group is the maker's name, kept
    under its family 0). ExifTool writes ONE group when both families have
    the same name ("IPTC:Keywords", "Photoshop:XResolution", never
    "IPTC:IPTC:Keywords"): such a key is already the family-1 name and stays
    as it is -- cutting its first part left "Keywords", outside _DIFF_GROUPS,
    and made the tiff-workflow's gate blind to IPTC and Photoshop (its round
    39 checker, B-1). A second IPTC record ("IPTC:IPTC2:Keywords") keeps its
    family 0 the same way (N-4a of round 117's check)."""
    out = {}
    for key, value in (answer or {}).items():
        parts = key.split(":")
        whole = parts[0] in _DIFF_KEYS_WHOLE or len(parts) < 3
        out[key if whole else ":".join(parts[1:])] = value
    return out


_DIFF_KEYS_WHOLE = ("MakerNotes", "IPTC", "Photoshop")


def _as_list(value):
    if value is None:
        return []
    return list(value) if isinstance(value, list) else [value]


def _user_relation(value):
    """dc:Relation without the toolkit's jxlphoto-* tokens, sorted (a Bag)."""
    return sorted(str(v) for v in _as_list(value)
                  if not str(v).startswith(_TOOLKIT_MARKER_NAMESPACE))


def _without_record(value):
    """A text field without the toolkit's encode record block."""
    if isinstance(value, str):
        return _strip_encode_params(value)[0]
    return value


def _without_legacy_icc(value):
    """CreatorTool without an old ICC:<base64> copy (v2.18.x and older)."""
    if not isinstance(value, str) or "ICC:" not in value:
        return value
    kept = [s.strip() for s in value.split("|") if not s.strip().startswith("ICC:")]
    return " | ".join(s for s in kept if s)


def _side_icc(kind, path, page_tags, tokens, creator):
    """The ICC profile bytes of one side, None for none, or the string
    'codestream' for a JXL whose profile lives in its codestream only (no
    carried copy: not comparable byte for byte without a decode)."""
    if kind == "tiff":
        t = page_tags.get(34675)
        if t is not None and t.value is None:
            raise _RawTiffError(f"the page's profile ({t.size} bytes) is too large to read")
        return None if t is None else bytes(t.value)
    if kind == "jpeg":
        parts = []
        for marker, payload in _jpeg_app_segments(path):
            if marker == 0xE2 and payload[:12] == b"ICC_PROFILE\x00" and len(payload) >= 14:
                parts.append((payload[12], payload[14:]))
        return b"".join(p for _n, p in sorted(parts, key=lambda x: x[0])) if parts else None
    if kind == "png":
        for t, data in _png_chunks_of(path):
            if t == b"iCCP":
                sep = data.index(b"\x00")
                return zlib.decompress(data[sep + 2:])
        return None
    carried = _carried_icc(creator, tokens)
    return carried if carried is not None else "codestream"


# The namespaces whose ExifTool group is not the prefix a file gives them
# (ExifTool names a known namespace by ITS prefix): the XMP text pass (M-4)
# names a property as the reading does.
_XMP_GROUP_OF_URI = {
    "http://purl.org/dc/elements/1.1/": "dc",
    "http://ns.adobe.com/xap/1.0/": "xmp",
    "http://ns.adobe.com/xap/1.0/mm/": "xmpMM",
    "http://ns.adobe.com/xap/1.0/rights/": "xmpRights",
    "http://ns.adobe.com/exif/1.0/": "exif",
    "http://ns.adobe.com/exif/1.0/aux/": "aux",
    "http://cipa.jp/exif/1.0/": "exifEX",
    "http://ns.adobe.com/tiff/1.0/": "tiff",
    "http://ns.adobe.com/camera-raw-settings/1.0/": "crs",
    "http://ns.adobe.com/photoshop/1.0/": "photoshop",
    "http://ns.adobe.com/lightroom/1.0/": "lr",
    "http://iptc.org/std/Iptc4xmpCore/1.0/xmlns/": "iptcCore",
    "http://iptc.org/std/Iptc4xmpExt/2008-02-29/": "iptcExt",
    "http://ns.adobe.com/xmp/note/": "xmpNote",
}
_RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
_XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
_XMP_STD = b"http://ns.adobe.com/xap/1.0/\x00"
_XMP_EXT = b"http://ns.adobe.com/xmp/extension/\x00"


def _xmp_packets(g, kind, path, page_tags):
    """The XMP packets of one side, as stored: a TIFF page's tag 700, a
    JXL's `xml ` box (a Brotli one through `exiftool -b -XMP`), a JPEG's
    APP1 packet and its extended XMP put together, a PNG's
    XML:com.adobe.xmp text. [] for none; _RawTiffError when one cannot be
    read (a tag 700 too large to load: N-1)."""
    if kind == "tiff":
        t = page_tags.get(700)
        if t is None:
            return []
        if t.value is None:
            raise _RawTiffError(f"the page's XMP ({t.size} bytes) is too large to read")
        return [bytes(t.value)] if t.value else []
    if kind == "jpeg":
        out, ext = [], {}
        for marker, payload in _jpeg_app_segments(path):
            if marker != 0xE1:
                continue
            if payload.startswith(_XMP_STD):
                out.append(payload[len(_XMP_STD):])
            elif payload.startswith(_XMP_EXT) and len(payload) >= len(_XMP_EXT) + 40:
                head = payload[len(_XMP_EXT):len(_XMP_EXT) + 40]
                total, off = struct.unpack(">II", head[32:40])
                part = ext.setdefault(head[:32], [total, {}])
                part[1][off] = payload[len(_XMP_EXT) + 40:]
        for total, parts in ext.values():
            data = b"".join(parts[k] for k in sorted(parts))
            if len(data) != total:
                raise _RawTiffError("an extended XMP whose parts do not add up")
            out.append(data)
        return out
    if kind == "png":
        out = []
        for t, data in _png_chunks_of(path):
            if t in (b"tEXt", b"zTXt", b"iTXt"):
                kt = _png_text_chunk(t, data)
                if kt is None and data.startswith(b"XML:com.adobe.xmp\x00"):
                    raise _RawTiffError("the PNG's XMP chunk cannot be read")
                if kt and kt[0] == b"XML:com.adobe.xmp":
                    out.append(kt[1])
        return out
    with open(path, "rb") as f:
        end = f.seek(0, 2)
        f.seek(0)
        if f.read(2) == b"\xff\x0a":
            return []
        out = []
        for typ, pos, hdr, size in _jxl_boxes(f, end):
            f.seek(pos + hdr)
            if typ == b"xml ":
                out.append(f.read(size - hdr))
            elif typ == b"brob" and f.read(4) == b"xml ":
                out.append(_exif_blob_via_exiftool(g, path, "XMP"))
        return out


_DC_NS = "http://purl.org/dc/elements/1.1/"


_XMP_WIDE_ENCODINGS = ((b"\xff\xfe\x00\x00", "utf-32-le"), (b"\x00\x00\xfe\xff", "utf-32-be"),
                       (b"\xff\xfe", "utf-16-le"), (b"\xfe\xff", "utf-16-be"),
                       (b"<\x00\x00\x00", "utf-32-le"), (b"\x00\x00\x00<", "utf-32-be"),
                       (b"<\x00", "utf-16-le"), (b"\x00<", "utf-16-be"))


def _xmp_packet_utf8(data):
    """An XMP packet stored in UTF-16 or UTF-32 (the XMP standard allows
    both; by its BOM, else by its first character) as UTF-8 bytes without
    its XML declaration; any other packet as it is. Round 124: the readers
    stripped trailing NULs first, which cut a UTF-16LE packet's last
    character and read an intact packet as "not XML" (A-044's control)."""
    for head, enc in _XMP_WIDE_ENCODINGS:
        if data.startswith(head):
            body = data[len(head):] if head[0] in (0xFF, 0xFE) or head[:2] == b"\x00\x00" \
                and head[2:] == b"\xfe\xff" else data
            try:
                text = body.decode(enc)
            except UnicodeDecodeError:
                return data
            text = re.sub(r"^\s*<\?xml[^>]*\?>", "", text.lstrip("\ufeff"))
            return text.encode("utf-8")
    return data


def _xmp_text_map(packets):
    """{(namespace URI, property): its text as stored} of the XMP packets:
    a simple property as its text, an array as a tuple of its items (an
    rdf:Alt item as "lang=text"); a struct, or an array of structs, is left
    to the reading. The first packet wins, as in ExifTool's reading. Also
    {uri: prefix} as the packets write them. ValueError when a packet is
    not XML (an XMP that cannot be parsed: never "no XMP", M-1)."""
    import xml.etree.ElementTree as ET
    values, prefixes = {}, {}
    for packet in packets:
        data = _xmp_packet_utf8(bytes(packet)).rstrip(b"\x00 \t\r\n")
        if not data.strip():
            continue
        for m in re.finditer(rb'xmlns:([\w.-]+)\s*=\s*["\']([^"\']*)["\']', data):
            prefixes.setdefault(m.group(2).decode("utf-8", "replace"),
                                m.group(1).decode("ascii", "replace"))
        try:
            root = ET.fromstring(data)
        except ET.ParseError as e:
            raise ValueError(f"the XMP packet is not XML ({e})") from e
        rdfs = [root] if root.tag == _RDF + "RDF" else list(root.iter(_RDF + "RDF"))
        for rdf in rdfs:
            for desc in rdf.findall(_RDF + "Description"):
                for name, text in desc.attrib.items():
                    if name.startswith("{") and not name.startswith((_RDF, "{http://www.w3.org/XML/")):
                        values.setdefault(tuple(name[1:].split("}", 1)), text)
                for prop in desc:
                    if not prop.tag.startswith("{") or prop.tag.startswith(_RDF):
                        continue
                    key = tuple(prop.tag[1:].split("}", 1))
                    values.setdefault(key, _xmp_text_value(prop))
    return {k: v for k, v in values.items() if v is not None}, prefixes


def _xmp_doubled_values(packets) -> str:
    """'' when every property the XMP packets name twice has ONE value and can
    be kept once, else what the first other one is and what to do. A structure,
    or a field twice inside one, counts whatever its values (the metadata check
    reads the two as a list); the items of a list never. ValueError when a
    packet is not XML."""
    import itertools
    import xml.etree.ElementTree as ET
    lists = (_RDF + "Bag", _RDF + "Seq", _RDF + "Alt")

    def fields(nodes):
        """(name, value, element or None) of one structure's fields."""
        for node in nodes:
            for name, text in node.attrib.items():
                if name.startswith("{") and not name.startswith((_RDF, "{http://www.w3.org/XML/")):
                    yield name, text.strip(), None
            for child in node:
                yield child.tag, value_of(child), child

    def value_of(node):
        """A text, or ("list" or "struct", its items) however it is written."""
        first = next(iter(node), None)
        inner = first if first is not None and first.tag == _RDF + "Description" else node
        if first is not None and first.tag in lists:
            value = ("list", first.tag, tuple(value_of(li) for li in first))
        elif inner is not node or len(node) or node.get(_RDF + "parseType") == "Resource" or any(
                True for _f in fields([node])):
            value = ("struct", "", tuple(sorted(((n, v) for n, v, _e in fields([inner])), key=repr)))
        else:
            value = (node.text or "").strip() or node.get(_RDF + "resource") or ""
        lang = node.get(_XML_LANG)
        return value if lang is None else ("list", lang, (lang, value))

    def texts(value):
        if isinstance(value, str):
            return [value]
        kind, _more, items = value
        return [t for i in items for t in (texts(i) if kind == "list" else texts(i[1]))]

    def is_struct(value):
        return not isinstance(value, str) and (
            value[0] == "struct" or any(is_struct(i) for i in value[2]))

    def problem(nodes, inside=False):
        seen = {}
        for name, value, element in fields(nodes):
            same = seen.get(name) == value
            if name in seen and (inside or not same or is_struct(value)):
                uri, _, local = name[1:].partition("}")
                what = f"it holds {prefixes.get(uri, uri)}:{local} twice"
                if same:
                    return (f"{what}, with the same value: take one of the two out of the "
                            f"photo's XMP, nothing is lost by it")
                one, two = next(((x, y) for x, y in itertools.zip_longest(
                    texts(seen[name]), texts(value), fillvalue="") if x != y),
                    ("one way", "another way"))
                return (f"{what} ({_first_words(one)} and {_first_words(two)}), and programs "
                        f"differ in which one they show; take one out of the photo's XMP")
            seen[name] = value
            if element is not None:
                for part in ([element] if element.tag not in lists else element):
                    why = problem([part], True) if len(part) else ""
                    if why:
                        return why
        return ""

    for packet in packets:
        data = _xmp_packet_utf8(bytes(packet)).rstrip(b"\x00 \t\r\n")
        prefixes = _xmp_text_map([packet])[1]
        for rdf in ET.fromstring(data).iter(_RDF + "RDF"):
            why = problem(rdf.findall(_RDF + "Description"))
            if why:
                return why
    return ""


def _first_words(value) -> str:
    return repr(value if len(value) <= 40 else value[:40] + "...")


def _xmp_text_value(prop):
    """One property's text (see _xmp_text_map), None for a struct."""
    if prop.get(_RDF + "resource") is not None:
        return prop.get(_RDF + "resource")
    kids = list(prop)
    if prop.get(_RDF + "parseType") == "Resource" or (
            kids and kids[0].tag == _RDF + "Description"):
        return None
    if not kids:
        return prop.text or ""
    if kids[0].tag not in (_RDF + "Bag", _RDF + "Seq", _RDF + "Alt"):
        return None
    items = []
    for li in kids[0]:
        if len(li) or li.get(_RDF + "parseType") or li.get(_RDF + "resource") is not None:
            return None
        lang = li.get(_XML_LANG)
        items.append((li.text or "") if lang is None else f"{lang}={li.text or ''}")
    return tuple(items)


# Round 118 (R-1, R-2): the XMP properties ExifTool reads under ANOTHER tag
# name (its XMP tables, `exiftool -listx`, 13.59: the top-level properties of
# these namespaces; a struct's flattened fields are not compared as text). The
# text pass names a property like the reading, so one change is said once and
# a route's allowance written with the reading's key matches both.
_XMP_READING_NAMES = {
    ("exif", "ExposureBiasValue"): "ExposureCompensation",
    ("exif", "FocalLengthIn35mmFilm"): "FocalLengthIn35mmFormat",
    ("exif", "GPSTimeStamp"): "GPSDateTime",
    ("exif", "ISOSpeedRatings"): "ISO",
    ("exif", "OECF"): "Opto-ElectricConvFactor",
    ("exif", "PixelXDimension"): "ExifImageWidth",
    ("exif", "PixelYDimension"): "ExifImageHeight",
    ("exifEX", "BodySerialNumber"): "SerialNumber",
    ("exifEX", "CameraOwnerName"): "OwnerName",
    ("exifEX", "InteroperabilityIndex"): "InteropIndex",
    ("exifEX", "LensSpecification"): "LensInfo",
    ("exifEX", "Temperature"): "AmbientTemperature",
    ("tiff", "ImageLength"): "ImageHeight",
    ("photoshop", "ICCProfile"): "ICCProfileName",
}


def _xmp_text_key(uri, name, prefixes):
    """The reading's key of an XMP property ("XMP-exif:ExposureTime"; one
    ExifTool renames is read under its name, _XMP_READING_NAMES)."""
    group = _XMP_GROUP_OF_URI.get(uri) or prefixes.get(uri) or "unknown"
    name = _XMP_READING_NAMES.get((group, name), name)
    return f"XMP-{group}:{name[:1].upper()}{name[1:]}"


def _xmp_property_names(packets):
    """[(namespace URI, property)] of every property the XMP packets hold,
    simple ones, arrays and structs alike (_xmp_text_map leaves the structs
    out). ValueError when a packet is not XML."""
    import xml.etree.ElementTree as ET
    names = []
    for packet in packets:
        data = _xmp_packet_utf8(bytes(packet)).rstrip(b"\x00 \t\r\n")
        if not data.strip():
            continue
        try:
            root = ET.fromstring(data)
        except ET.ParseError as e:
            raise ValueError(f"the XMP packet is not XML ({e})") from e
        rdfs = [root] if root.tag == _RDF + "RDF" else list(root.iter(_RDF + "RDF"))
        for rdf in rdfs:
            for desc in rdf.findall(_RDF + "Description"):
                names += [a for a in desc.attrib if a.startswith("{") and not a.startswith(
                    (_RDF, "{http://www.w3.org/XML/"))]
                names += [c.tag for c in desc if c.tag.startswith("{")
                          and not c.tag.startswith(_RDF)]
    return [tuple(n[1:].split("}", 1)) for n in names]


def _xmp_property_count(packets):
    """How many properties the XMP packets hold, so a valid packet with none
    is "no XMP" and not a reading that failed (R-4). ValueError when a packet
    is not XML."""
    return len(_xmp_property_names(packets))


def _user_xmp_of(packets, iptc_filled: bool) -> list:
    """The names ("dc:title") of the XMP properties of a master that the
    toolkit did not put there itself (round 128, R6): not its marks, its
    History, its encode record or an old ICC copy (_OWN_KEYS); with
    `iptc_filled` not the fields the encoder fills from the IPTC of the TIFF
    either (IPTC_TO_XMP_FILL). ValueError when a packet is not XML."""
    values, prefixes = _xmp_text_map(packets)
    twins = {x for _i, x in IPTC_TO_XMP_FILL} if iptc_filled else set()
    out = []
    for uri, name in _xmp_property_names(packets):
        key = _xmp_text_key(uri, name, prefixes)
        handling = _OWN_KEYS.get(key)
        if handling in ("ignored", "history", "route") or key in twins:
            continue
        if (uri, name) in values:
            v = values[(uri, name)]
            if handling == "tokens":
                v = tuple(t for t in (v if isinstance(v, tuple) else (v,))
                          if not str(t).strip().startswith("jxlphoto-"))
            elif handling == "record":
                v = _xmp_map_text(v, _without_record)
            elif handling == "icc":
                v = _xmp_map_text(v, _without_legacy_icc)
            if not any(str(t).split("=", 1)[-1].strip()
                       for t in (v if isinstance(v, tuple) else (v,))):
                continue
        out.append(key[4:] if key.startswith("XMP-") else key)
    return sorted(set(out))


def _token_values(tokens):
    """{name: sorted tokens} of the toolkit's jxlphoto-* tokens; the name
    is the part before the first ":" (jxlphoto-icc:inherited ->
    jxlphoto-icc)."""
    out = {}
    for t in tokens or ():
        t = str(t)
        if t.startswith(_TOOLKIT_MARKER_NAMESPACE):
            out.setdefault(t.split(":", 1)[0], []).append(t)
    return {k: sorted(v) for k, v in out.items()}


def _token_numbers(values, name):
    """The comma-separated numbers after `name:` of a token list, or None."""
    for t in values or ():
        try:
            return tuple(int(x) for x in t[len(name) + 1:].split(":")[0].split(","))
        except ValueError:
            return None
    return None


def _st_nums(ctx, code):
    t = ctx["tags"].get(code)
    vals = _raw_numbers(t, ctx["bo"]) if t is not None else None
    return None if vals is None else [int(v) for v in vals]


def _st_depth(ctx):
    """A depth on every page: 8 for a page of 8 bits, else 16."""
    bits = _st_nums(ctx, 258)
    if not bits:
        return []
    want = 8 if bits[0] <= 8 else 16
    got = _token_numbers(ctx["tv"].get("jxlphoto-depth"), "jxlphoto-depth")
    if got is None:
        return [("jxlphoto-depth", "lost", f"BitsPerSample {bits[0]}, no token")]
    if got != (want,):
        return [("jxlphoto-depth", "changed", f"BitsPerSample {bits[0]} -> "
                                               f"{ctx['tv']['jxlphoto-depth']}")]
    return []


def _st_grayscale(ctx):
    """grayscale for a MINISWHITE/MINISBLACK page."""
    photometric = _st_nums(ctx, 262)
    grey = bool(photometric) and photometric[0] in (0, 1)
    if grey != ("jxlphoto-grayscale" in ctx["tv"]):
        return [("jxlphoto-grayscale", "lost" if grey else "added",
                 f"PhotometricInterpretation {photometric}")]
    return []


def _st_subfiletype(ctx):
    """The SubfileType when it is not 0. A 1 may go without when the page is
    marked a thumbnail (jxlphoto-thumb, restored as 1); a page of a group or
    page 0 with neither says nothing of it (R-6)."""
    sub = (_st_nums(ctx, 254) or [0])[0]
    tv = ctx["tv"]
    got = _token_numbers(tv.get("jxlphoto-subfiletype"), "jxlphoto-subfiletype")
    if got is not None and got != (sub,):
        return [("jxlphoto-subfiletype", "changed", f"SubfileType {sub} -> {got}")]
    if got is None and sub not in (0, 1):
        return [("jxlphoto-subfiletype", "lost", f"SubfileType {sub}, no token")]
    if (got is None and sub == 1 and "jxlphoto-thumb" not in tv
            and ("jxlphoto-mpg" in tv or ctx["page"] == 0)):
        return [("jxlphoto-subfiletype", "lost",
                 "SubfileType 1, neither its token nor jxlphoto-thumb")]
    return []


def _st_extrasamples(ctx):
    """The ExtraSamples of a 2nd/4th sample ("0" when the page has none,
    #729)."""
    spp = (_st_nums(ctx, 277) or [1])[0]
    extra = _st_nums(ctx, 338)
    want = tuple(extra) if extra else ((0,) if spp in (2, 4) else None)
    if spp not in (2, 4):
        want = None
    got = _token_numbers(ctx["tv"].get("jxlphoto-extrasamples"), "jxlphoto-extrasamples")
    if want != got:
        return [("jxlphoto-extrasamples",
                 "lost" if got is None else "added" if want is None else "changed",
                 f"ExtraSamples {extra} ({spp} samples) -> {got}")]
    return []


def _st_page(ctx):
    """The page index on a page after the first."""
    page = ctx["page"]
    got = _token_numbers(ctx["tv"].get("jxlphoto-page"), "jxlphoto-page")
    if (page > 0 or got is not None) and got != (page,):
        return [("jxlphoto-page", "lost" if got is None else "changed",
                 f"page {page} -> {got}")]
    return []


def _st_pages(ctx):
    """The page count on every page of a group."""
    if "jxlphoto-mpg" in ctx["tv"] and "jxlphoto-pages" not in ctx["tv"]:
        return [("jxlphoto-pages", "lost", "a page of a group without its count")]
    return []


def _st_mpg(ctx):
    """The group id on a page that says its group has more than one page
    (R-6). Not seen: a later page with neither the id nor the count."""
    n = _token_numbers(ctx["tv"].get("jxlphoto-pages"), "jxlphoto-pages")
    if n and n[0] > 1 and "jxlphoto-mpg" not in ctx["tv"]:
        return [("jxlphoto-mpg", "lost", f"a page of a group of {n[0]} without its id")]
    return []


def _st_scan(ctx):
    """jxlphoto-scan:<kind> for a page the encoder judged a film scan,
    jxlphoto-scan:no for one it judged a camera's (R-6): the encoder's own
    judgement of this run (g._scan_kind_for / _scan_reason_for), compared
    only when g has it for this file -- never guessed here."""
    g, src = ctx.get("g"), ctx.get("src")
    kind_for = getattr(g, "_scan_kind_for", None) if g is not None else None
    reason_for = getattr(g, "_scan_reason_for", None) if g is not None else None
    if src is None or kind_for is None or reason_for is None:
        return []
    kind, reason = kind_for(src), reason_for(src)
    if kind is None and reason is None:
        return []                                # not planned here: cannot tell
    want = [f"jxlphoto-scan:{kind}"] if kind else (
        ["jxlphoto-scan:no"] if reason == "camera" else [])
    got = ctx["tv"].get("jxlphoto-scan", [])
    if got != want:
        return [("jxlphoto-scan", "lost" if not got else "added" if not want else "changed",
                 f"{want or 'none'} -> {got or 'none'}")]
    return []


def _st_thumb(ctx):
    """jxlphoto-thumb is the encoder's judgement of a page; only a token
    without a group says something wrong (the flag is written in a group)."""
    tv = ctx["tv"]
    if "jxlphoto-thumb" in tv and "jxlphoto-mpg" not in tv:
        return [("jxlphoto-thumb", "added", "a thumbnail flag outside a group")]
    return []


def _st_provenance(ctx):
    """R-6: the provenance a master of a TIFF always carries: jxlphoto-src
    (its value when g can say it), jxlphoto-srcsum and jxlphoto-codesum by
    presence, jxlphoto-origin as the TIFF names it, else tiff8/tiff16 for a
    TIFF the toolkit never touched (no jxlphoto- token, no encode record) --
    a TIFF touched without an origin gives none (never guessed). Only when
    the caller says what the source is (tiff->jxl)."""
    if ctx.get("src") is None:
        return []
    tv, out = ctx["tv"], []
    for name in ("jxlphoto-src", "jxlphoto-srcsum", "jxlphoto-codesum"):
        if name not in tv:
            out.append((name, "lost", "a master of a TIFF always carries it"))
    path_id = getattr(ctx.get("g"), "_source_path_id", None)
    if "jxlphoto-src" in tv and path_id is not None:
        try:
            want = f"jxlphoto-src:{path_id(ctx['src'])}"
        except Exception:
            want = None
        if want is not None and tv["jxlphoto-src"] != [want]:
            out.append(("jxlphoto-src", "changed", f"{want} -> {tv['jxlphoto-src']}"))
    stv = _token_values(ctx.get("source_tokens") or ())
    if "jxlphoto-origin" in stv:
        want = stv["jxlphoto-origin"]
    elif stv or ctx.get("source_has_record"):
        want = None                              # touched, no origin: none written
    else:
        bits = _st_nums(ctx, 258)
        want = [f"jxlphoto-origin:tiff{8 if bits and bits[0] <= 8 else 16}"]
    got = tv.get("jxlphoto-origin")
    if want is not None and got != want:
        out.append(("jxlphoto-origin", "lost" if not got else "changed",
                    f"{want} -> {got}"))
    elif want is None and got and "jxlphoto-origin" not in stv:
        out.append(("jxlphoto-origin", "added", f"{got}, the TIFF names none"))
    return out


# The toolkit's tokens that describe the image's structure (d), each with its
# rule (round 118, R-5: this table IS what _structure_token_problems runs --
# a token added here without a rule cannot be written). Compared by name,
# all the values of a name together: tifftag and iccprofile are compared
# elsewhere (c). droppedpage is the page count's (_metadata_diff's pages).
# The provenance rule is the tiff->jxl route's only (it needs the source).
_STRUCTURE_TOKENS = {
    "jxlphoto-depth": _st_depth,
    "jxlphoto-grayscale": _st_grayscale,
    "jxlphoto-subfiletype": _st_subfiletype,
    "jxlphoto-thumb": _st_thumb,
    "jxlphoto-page": _st_page,
    "jxlphoto-pages": _st_pages,
    "jxlphoto-mpg": _st_mpg,
    "jxlphoto-scan": _st_scan,
    "jxlphoto-extrasamples": _st_extrasamples,
    "jxlphoto-droppedpage": None,
}
_PROVENANCE_TOKEN_RULES = (_st_provenance,)


def _structure_token_problems(tokens, tags, bo, page, src=None, g=None,
                              source_tokens=None, source_has_record=False):
    """What the structure tokens of a JXL page (`tokens`) say against the
    TIFF page they belong to (`tags`, byte order `bo`, page index `page`):
    a list of (token name, kind, detail), kind as the TIFF side sees it
    ("lost": the TIFF has it, the JXL says nothing; "added": the reverse).
    The rules are the encoder's (convert_one), one per token of
    _STRUCTURE_TOKENS. `src` (the TIFF's path), `g`, `source_tokens` (the
    TIFF's own jxlphoto- tokens) and `source_has_record` (an encode record
    in the TIFF) are given by the tiff->jxl route only: with them the scan
    judgement and the provenance (_PROVENANCE_TOKEN_RULES) are compared."""
    ctx = {"tv": _token_values(tokens), "tags": tags, "bo": bo, "page": page,
           "src": src, "g": g, "source_tokens": source_tokens,
           "source_has_record": source_has_record}
    out = []
    for rule in _STRUCTURE_TOKENS.values():
        if rule is not None:
            out += rule(ctx)
    if src is not None:
        for rule in _PROVENANCE_TOKEN_RULES:
            out += rule(ctx)
    return out


def _exiftool_readings(g, sides):
    """ONE ExifTool reading (-j -n -G0:1 -a -struct) of every file of
    `sides` (a list of lists of paths, one list per side); per side the
    answers merged in the order given. Every value comes as TEXT
    (StructFormat=JSONQ: "15.10" stays "15.10", M-4). RuntimeError when
    ExifTool does not answer for each file."""
    files = [p for paths in sides for p in paths]
    out = [{} for _ in sides]
    if not files:
        return out
    r = g._run_exiftool_argfile(["-j", "-n", "-G0:1", "-a", "-struct", "-q", "-q",
                                 "-api", "StructFormat=JSONQ"]
                                + [str(p) for p in files], timeout=g.EXIFTOOL_TIMEOUT)
    try:
        data = json.loads(r.stdout or "[]")
    except ValueError as e:
        raise RuntimeError(f"ExifTool's answer is not JSON ({e})")
    if not isinstance(data, list) or len(data) != len(files):
        raise RuntimeError(f"ExifTool answered for {len(data) if isinstance(data, list) else 0}"
                           f" of {len(files)} file(s) (rc={r.returncode}: "
                           f"{_stderr_tail(r.stderr or '')})")
    i = 0
    for n, paths in enumerate(sides):
        for p in paths:
            entry = data[i]
            i += 1
            if not isinstance(entry, dict):
                raise RuntimeError("ExifTool's answer for a file is not an object")
            err = entry.get("ExifTool:Error") or entry.get("Error")
            if err:
                raise RuntimeError(f"ExifTool cannot read {Path(p).name}: {err}")
            out[n][str(p)] = _diff_keys(entry)
    return out


def _xmp_map_text(value, f):
    """`f` on the text of an XMP value of _xmp_text_map (an rdf:Alt item's
    text after its "lang=")."""
    if isinstance(value, tuple):
        return tuple(_xmp_map_text(v, f) for v in value)
    if isinstance(value, str) and "=" in value[:12] and re.match(r"[\w-]+=", value):
        lang, text = value.split("=", 1)
        return f"{lang}={f(text)}"
    return f(value) if isinstance(value, str) else value


def _windows_padding(tag):
    """True when tag 59932 holds what Windows Photos writes there: its
    signature 1C EA, a 4-byte field and zeros, or zeros only (N-3 of round
    118's check: anything else in it is content)."""
    if tag is None or tag.value is None or tag.type not in (1, 7):
        return False
    v = bytes(tag.value)
    return not v.strip(b"\x00") or (v[:2] == b"\x1c\xea" and not v[6:].strip(b"\x00"))


def _maker_note_bytes_detail(a, b):
    """How two maker notes' bytes differ: their sizes, the first byte that
    differs."""
    va = None if a.value is None else bytes(a.value)
    vb = None if b.value is None else bytes(b.value)
    if va is None or vb is None:
        return f"{a.size} -> {b.size} bytes (too large to load)"
    first = next((i for i, (x, y) in enumerate(zip(va, vb)) if x != y), min(len(va), len(vb)))
    return f"{len(va)} -> {len(vb)} bytes, the first difference at byte {first}"


def _maker_note_relocated(a, b):
    """True when two maker notes of the same size differ ONLY in offsets that
    ExifTool corrected because the maker note moved (round 118): every byte
    that differs lies in a 4-byte word (either byte order) whose value grew by
    exactly how far the maker note moved (b.offset - a.offset, each counted
    from its TIFF header). ExifTool does that whenever it writes a maker note
    it knows at another place (the plan's M2); anything else in the bytes is
    still a `bytes` difference, and the reading is compared either way."""
    if (a.value is None or b.value is None or a.size != b.size or a.offset is None
            or b.offset is None):
        return False
    va, vb = bytes(a.value), bytes(b.value)
    delta = (b.offset - a.offset) & 0xFFFFFFFF
    if va == vb or not delta:
        return False
    i, n = 0, len(va)
    while i < n:
        if va[i] == vb[i]:
            i += 1
            continue
        end = None
        for start in range(max(0, i - 3), i + 1):
            if start + 4 > n:
                break
            for bo in ("<", ">"):
                wa = struct.unpack(bo + "I", va[start:start + 4])[0]
                wb = struct.unpack(bo + "I", vb[start:start + 4])[0]
                if (wa + delta) & 0xFFFFFFFF == wb:
                    end = start + 4
                    break
            if end is not None:
                break
        if end is None:
            return False
        i = end
    return True


def _maker_note_exiftool_copy(g, src_path, a, b):
    """True when the note `b` (same size as `a`, the source's) is ExifTool's
    own copy of it: the bytes ExifTool extracts from the source (`exiftool
    -b -MakerNotes`), as they are or with only the offsets it moved
    (_maker_note_relocated). ExifTool repairs a malformed note when it
    extracts or copies it, at the same size -- a Casio entry of count 0
    given its value, a Panasonic note whose tail another program wrote over
    -- so its copy can differ from the stored bytes in more than offsets;
    a note changed after the copy differs from ExifTool's extraction too.
    False when the extraction cannot be read or differs (fail closed)."""
    if a.value is None or b.value is None or a.size != b.size:
        return False
    try:
        x = _exif_blob_via_exiftool(g, src_path, tag="MakerNotes")
    except (_RawTiffError, OSError, subprocess.SubprocessError):
        return False
    vb = bytes(b.value)
    if len(x) != len(vb):
        return False
    if x == vb:
        return True
    return _maker_note_relocated(a._replace(value=x), b)


# A maker note's inner offsets (round 118's check, B-1). Most cameras write
# their maker note as an IFD whose values sit after it, pointed at by offsets
# counted from the TIFF header (Nikon's first kind, Canon, Olympus "OLYMP",
# Sony, Panasonic...): the same bytes at another place point elsewhere. A few
# carry their own TIFF header (Nikon "Nikon\0\x02", Olympus "OLYMPUS\0II",
# Pentax...) or count from the note's start (Fuji): those can go anywhere.
_MN_SELF_RELATIVE_SIGNATURES = (b"FUJIFILM",)
_MN_IFD_STARTS = (0, 4, 6, 8, 10, 12, 14, 18)
_MN_IFD_MAX_ENTRIES = 1000


# Round 129 (#1118, #1119): notes whose FORMAT holds no offset, so their bytes
# are the whole note wherever they sit, whatever Make the file names. Two
# kinds, no more: a new one needs the same proof.
# - SilverFast's: "LSI1", a NUL, the number of entries, 8 bytes per entry
#   (code, kind, a 32-bit VALUE: resolution x 10000, gamma x 10000...), "KIEL"
#   (9 real notes read byte by byte: no value points at anything; ExifTool too
#   takes "LSI1\0" as plain binary, MakerNoteUnknownBinary).
# - Text from end to end (ExifTool's MakerNoteUnknownText rule): a directory
#   of 2 to 1000 entries has a byte under 4 in its count, so text never holds
#   one.
# ExifTool never handles such a note: under a camera's Make it reads it as that
# camera's directory and then refuses every write of the file. The encoder puts
# it into the EXIF block itself (_exif_block_plan), the decoder into the TIFF
# after ExifTool's last write (_patch_plain_notes).
_MN_PLAIN_SIGNATURES = (b"LSI1\0",)
_MN_PLAIN_TEXT = re.compile(rb"[\t\r\n\x20-\x7e]+\x00*")
_MN_PLAIN_TYPES = frozenset({1, 2, 6, 7})


def _maker_note_plain(tag):
    """True when the maker note `tag` (a _RawTag) is plain bytes: no offset in
    it can break when it moves (_MN_PLAIN_SIGNATURES, _MN_PLAIN_TEXT)."""
    return (tag is not None and tag.value is not None and tag.type in _MN_PLAIN_TYPES
            and _maker_note_plain_bytes(tag.value))


def _maker_note_plain_bytes(value):
    """_maker_note_plain's rule on the note's bytes alone."""
    value = bytes(value)
    return (value.startswith(_MN_PLAIN_SIGNATURES)
            or _MN_PLAIN_TEXT.fullmatch(value) is not None)


def _maker_note_self_relative(value):
    """True when a maker note's offsets cannot depend on where it sits: it
    holds its own TIFF header in its first 24 bytes, or starts with the
    signature of a kind that counts from its own start, or its format holds
    no offset at all (_maker_note_plain_bytes)."""
    if _maker_note_plain_bytes(value):
        return True
    head = bytes(value[:24])
    return (head.startswith(_MN_SELF_RELATIVE_SIGNATURES)
            or b"II*\x00" in head or b"MM\x00*" in head)


def _maker_note_inner_pointers(value, bo):
    """The offsets a maker note's IFD holds for its values that do not fit
    in an entry, as written (counted from the TIFF header for most kinds):
    a list, [] for a self-relative note (_maker_note_self_relative), None
    when no IFD is found at the usual places (_MN_IFD_STARTS, in `bo` then
    the other order): every entry of a known type, at least two, the whole
    directory inside the note. A note of another kind is "cannot tell"."""
    value = bytes(value)
    if _maker_note_self_relative(value):
        return []
    n = len(value)
    for order in (bo, ">" if bo == "<" else "<"):
        for start in _MN_IFD_STARTS:
            if start + 2 > n:
                break
            count = struct.unpack(order + "H", value[start:start + 2])[0]
            if not 2 <= count <= _MN_IFD_MAX_ENTRIES or start + 2 + 12 * count > n:
                continue
            out, ok = [], True
            for i in range(count):
                at = start + 2 + 12 * i
                _code, typ, cnt = struct.unpack(order + "HHI", value[at:at + 8])
                size = _RAW_TIFF_TYPE_SIZES.get(typ)
                if size is None or typ > 13 or cnt > (1 << 28):
                    ok = False
                    break
                if size * cnt > 4:
                    out.append(struct.unpack(order + "I", value[at + 8:at + 12])[0])
            if ok:
                return out
    return None


def _maker_note_layout(value, bo, at):
    """Round 124 (N-10 of round 120's check): (extents, targets) of a maker
    note, in the coordinates of the block that holds it (the note starts at
    `at`), or None when its directory cannot be found
    (_maker_note_inner_pointers' rules); two empty lists for a plain note
    (round 129: it has no directory). `extents`: (start, end) of the
    note's own directory and of every value it holds outside its entries,
    the end excluded; `targets`: where each LONG or IFD entry of count 1
    would point if it is an offset (a camera's preview or sub-directory: its
    size is not known). A note with its own TIFF header (Nikon's) counts
    from that header; a FUJIFILM note from its own start; any other from the
    block's header. A value may end past the note's declared size (a
    camera's data the note points at): that range is the note's too, and
    the EXIF block's free tail may not start inside it."""
    value = bytes(value)
    if _maker_note_plain_bytes(value):
        return [], []                    # no directory, nothing it points at
    n = len(value)
    head = value[:24]
    candidates = []
    for sig in (b"II*\x00", b"MM\x00*"):
        h = head.find(sig)
        if h >= 0:
            order = "<" if sig[:2] == b"II" else ">"
            try:
                first = struct.unpack(order + "I", value[h + 4:h + 8])[0]
            except struct.error:
                return None
            candidates.append((order, h + first, at + h))
    if not candidates:
        if value.startswith(_MN_SELF_RELATIVE_SIGNATURES):
            if n < 12:
                return None
            candidates = [("<", struct.unpack("<I", value[8:12])[0], at)]
        else:
            candidates = [(o, s, 0) for o in (bo, ">" if bo == "<" else "<")
                          for s in _MN_IFD_STARTS]
    for order, start, base in candidates:
        if start + 2 > n:
            continue
        count = struct.unpack(order + "H", value[start:start + 2])[0]
        if not 2 <= count <= _MN_IFD_MAX_ENTRIES or start + 2 + 12 * count > n:
            continue
        out, targets, ok = [(at + start, at + start + 2 + 12 * count)], [], True
        for i in range(count):
            e = start + 2 + 12 * i
            _code, typ, cnt = struct.unpack(order + "HHI", value[e:e + 8])
            size = _RAW_TIFF_TYPE_SIZES.get(typ)
            if size is None or typ > 13 or cnt > (1 << 28):
                ok = False
                break
            ptr = struct.unpack(order + "I", value[e + 8:e + 12])[0]
            if size * cnt > 4:
                out.append((base + ptr, base + ptr + size * cnt))
            elif typ in (4, 13) and cnt == 1:
                targets.append(base + ptr)
        if ok:
            return out, targets
    return None


def _exif_space(g, path, kind):
    """read(at, n): the bytes the EXIF offsets of `path` count from -- the
    file of a TIFF, the EXIF block of any other file (_exif_blob_of)."""
    if kind == "tiff":
        def read(at, n):
            with open(path, "rb") as f:
                f.seek(at)
                return f.read(n)
        return read
    blob = _exif_blob_of(g, path, kind) or b""
    return lambda at, n: bytes(blob[at:at + n])


def _maker_note_outside_data(tag, bo, read):
    """[(offset from the note's start, bytes)] of what a self-relative maker
    note (its own TIFF header, or FUJIFILM's) points at past its declared
    size (_maker_note_layout); [] for any other note, or one whose directory
    is not found (its offsets are compared elsewhere:
    _maker_note_pointers_outside)."""
    if tag is None or tag.value is None or tag.offset is None:
        return []
    if not _maker_note_self_relative(tag.value):
        return []
    layout = _maker_note_layout(tag.value, bo, tag.offset)
    if layout is None:
        return []
    end = tag.offset + tag.size
    out = []
    for a, b in sorted(layout[0]):
        if b > end:
            a = max(a, end)
            out.append((a - tag.offset, read(a, b - a)))
    return out


def _maker_note_pointers_outside(a, abo, b):
    """How many of the maker note `a`'s inner offsets that pointed inside it
    (at its place in the source) point outside the note `b` -- the same bytes
    at b's place: 0 when it did not move or holds no such offset, None when
    its offsets cannot be found (_maker_note_inner_pointers)."""
    if a.value is None or a.offset is None or b.offset is None:
        return None
    if a.offset == b.offset:
        return 0
    ptrs = _maker_note_inner_pointers(a.value, abo)
    if ptrs is None:
        return None
    n = a.size
    return sum(1 for v in ptrs
               if a.offset <= v < a.offset + n and not b.offset <= v < b.offset + n)


# Round 124: libjxl writes a JXL's colour encoding as an ICC profile of its
# own (CMM "jxl ", djxl's PNG/JPEG export, a decoded TIFF) whose description
# NAMES that encoding (lib/jxl/cms: "sRGB", "Gra_D65_Rel_SRG", ...): such a
# profile is the same colour as the encoding it names, read back here. Only
# the enum values; a custom white point, custom primaries or a gamma = None
# (cannot tell: compared as bytes, as before).
_LIBJXL_SPACES = {"RGB": 0, "Gra": 1, "XYB": 2}
_LIBJXL_WHITES = {"D65": 1, "EER": 10, "DCI": 11}
_LIBJXL_PRIMARIES = {"SRG": 1, "202": 9, "DCI": 11}
_LIBJXL_TRANSFERS = {"709": 1, "Lin": 8, "SRG": 13, "PeQ": 16, "DCI": 17, "HLG": 18}
_LIBJXL_NAMED = {"sRGB": _JXL_SRGB_COLOUR, "DisplayP3": (0, 1, 11, ("tf", 13)),
                 "Rec2100PQ": (0, 1, 9, ("tf", 16)), "Rec2100HLG": (0, 1, 9, ("tf", 18))}


def _icc_description(icc):
    """The text of an ICC profile's 'desc' tag (v2 'desc' or v4 'mluc'), or
    None."""
    try:
        n = struct.unpack(">I", icc[128:132])[0]
        for i in range(min(n, 200)):
            sig, off, size = struct.unpack(">4sII", icc[132 + 12 * i:144 + 12 * i])
            if sig != b"desc":
                continue
            data = icc[off:off + size]
            if data[:4] == b"desc":
                count = struct.unpack(">I", data[8:12])[0]
                return data[12:12 + count].split(b"\0")[0].decode("latin-1")
            if data[:4] == b"mluc":
                _n, _rec = struct.unpack(">II", data[8:16])
                length, start = struct.unpack(">II", data[20:28])
                return data[start:start + length].decode("utf-16-be").rstrip("\0")
            return None
    except (struct.error, UnicodeDecodeError, ValueError):
        return None
    return None


def _libjxl_profile_colour(icc):
    """The colour encoding (as _header_fields' "colour") that a profile
    libjxl made from one names, or None (not libjxl's, or not an enum).
    Also the toolkit's own sRGB profile (_generated_srgb_icc: littleCMS's
    built-in, its date aside), which the transcoder's ImageMagick route
    assigns to a JXL whose colour is the sRGB encoding (measured: a JPEG
    turned back to its stored orientation)."""
    if not isinstance(icc, (bytes, bytearray)) or len(icc) < 132:
        return None
    if icc[4:8] == b"lcms":
        try:
            ours = _generated_srgb_icc()
        except ImportError:
            return None
        def bare(b):
            return bytes(b[:24]) + bytes(b[36:84]) + bytes(b[100:])
        return _JXL_SRGB_COLOUR if len(ours) == len(icc) and bare(ours) == bare(icc) else None
    if icc[4:8] != b"jxl ":
        return None
    desc = (_icc_description(bytes(icc)) or "").strip()
    if desc in _LIBJXL_NAMED:
        return _LIBJXL_NAMED[desc]
    parts = desc.split("_")
    space = _LIBJXL_SPACES.get(parts[0]) if parts else None
    if space is None or space == 2:
        return None
    want = 5 if space == 0 else 4               # space, white, [primaries,] intent, tf
    if len(parts) != want:
        return None
    white = _LIBJXL_WHITES.get(parts[1])
    primaries = _LIBJXL_PRIMARIES.get(parts[2]) if space == 0 else None
    if white is None or (space == 0 and primaries is None):
        return None
    if re.fullmatch(r"g\d\.\d+", parts[-1]):
        # A gamma, printed with 5 decimals (lib/jxl/cms): the header's value
        # is the gamma times 10^7 (_same_colour allows the rounding).
        return (space, white, primaries, ("gamma", round(float(parts[-1][1:]) * 10_000_000)))
    transfer = _LIBJXL_TRANSFERS.get(parts[-1])
    if transfer is None:
        return None
    return (space, white, primaries, ("tf", transfer))


def _same_colour(a, b):
    """Two colour encodings (as _header_fields' "colour") are the same: equal,
    or the same gamma within the 5 decimals libjxl prints it with."""
    if a == b:
        return True
    if (isinstance(a, tuple) and isinstance(b, tuple) and len(a) == len(b) == 4
            and a[:3] == b[:3] and a[3][0] == b[3][0] == "gamma"):
        return abs(int(a[3][1]) - int(b[3][1])) <= 50
    # Round 124: a gamma of 1.0 (a PNG's gAMA 100000) is the linear transfer
    # cjxl encodes as such (measured on the r121 test PNG "gama linear").
    if (isinstance(a, tuple) and isinstance(b, tuple) and len(a) == len(b) == 4
            and a[:3] == b[:3]):
        pair = {a[3][0], b[3][0]}
        if pair == {"gamma", "tf"}:
            g_ = a[3] if a[3][0] == "gamma" else b[3]
            tf = a[3] if a[3][0] == "tf" else b[3]
            return tf[1] == 8 and abs(int(g_[1]) - 10000000) <= 50
    return False


_PNG_IPTC_KEYWORDS = (b"Raw profile type iptc", b"Raw profile type APP13",
                      b"Raw profile type 8bim")


def _png_iptc_chunks(path):
    """Round 124: the text chunks of a PNG that hold its IPTC record for
    ExifTool (ImageMagick's "Raw profile type iptc", APP13, 8bim), as
    [(type, data)], or [] (none, another file, or one that cannot be read:
    the fields are then compared as before)."""
    found = []
    try:
        with open(path, "rb") as f:
            if f.read(8) != _PNG_SIGNATURE:
                return []
            while True:
                head = f.read(8)
                if len(head) < 8:
                    return []
                n, name = struct.unpack(">I", head[:4])[0], head[4:8]
                if name == b"IEND":
                    break
                if name in (b"tEXt", b"zTXt", b"iTXt"):
                    data = f.read(n)
                    if len(data) < n:
                        return []
                    if data.split(b"\x00", 1)[0] in _PNG_IPTC_KEYWORDS:
                        found.append((name.decode("ascii"), data))
                    f.seek(4, 1)
                else:
                    f.seek(n + 4, 1)
    except OSError:
        return []
    return found


def _png_named_colour_chunks(path):
    """The sRGB, cHRM and cICP chunks of a PNG without iCCP (their types, as
    a set), else an empty set (another file, or one that cannot be read)."""
    found = set()
    try:
        with open(path, "rb") as f:
            if f.read(8) != b"\x89PNG\r\n\x1a\n":
                return set()
            while True:
                head = f.read(8)
                if len(head) < 8:
                    return set()
                n, name = struct.unpack(">I", head[:4])[0], head[4:8]
                if name in (b"IDAT", b"IEND"):
                    break
                if name == b"iCCP":
                    return set()
                if name in (b"sRGB", b"cHRM", b"cICP"):
                    found.add(name.decode("ascii"))
                f.seek(n + 4, 1)
    except OSError:
        return set()
    return found


def _png_gamma_colour(path):
    """Round 124: the colour encoding a PNG with a gAMA chunk and no other
    colour chunk (no iCCP, sRGB, cHRM, cICP) describes -- the sRGB primaries
    and D65 with that gamma, as cjxl encodes it and djxl writes it back as
    gAMA (measured on a real palette PNG) -- or None (another PNG, or one
    that cannot be read: compared as before)."""
    try:
        with open(path, "rb") as f:
            if f.read(8) != b"\x89PNG\r\n\x1a\n":
                return None
            grey, gama = None, None
            while True:
                head = f.read(8)
                if len(head) < 8:
                    return None
                n, name = struct.unpack(">I", head[:4])[0], head[4:8]
                if name in (b"IDAT", b"IEND"):
                    break
                data = f.read(n)
                f.seek(4, 1)
                if name == b"IHDR" and len(data) >= 10:
                    grey = data[9] in (0, 4)
                elif name in (b"iCCP", b"sRGB", b"cHRM", b"cICP"):
                    return None
                elif name == b"gAMA" and len(data) == 4:
                    gama = struct.unpack(">I", data)[0]
    except OSError:
        return None
    if gama is None or grey is None or not gama:
        return None
    return (1, 1, None, ("gamma", gama * 100)) if grey else (0, 1, 1, ("gamma", gama * 100))


def _codestream_icc_blob(g, path):
    """Round 124: the ICC blob a JXL holds in its codestream (no carried
    copy), as djxl gives it back (--orig_icc_out: the profile as encoded,
    never the one a lossy decode is delivered in), or None when it cannot be
    read. A full decode into memory: only for such a file (cjxl keeps a
    blob for a profile it cannot name -- a scanner's, a display's)."""
    if g is None or shutil.which("djxl") is None:
        return None
    timeout = (_script_get(g, "CJXL_TIMEOUT") or _script_get(g, "CODEC_TIMEOUT")
               or _script_get(g, "EXIFTOOL_TIMEOUT") or 900)
    try:
        with tempfile.TemporaryDirectory(prefix="jxlverify_icc_",
                                         dir=_script_get(g, "TEMP_DIR") or None) as tmp:
            out = Path(tmp) / "orig.icc"
            r = g._run_to_memory(["djxl", str(path), "-", "--output_format=ppm",
                                  f"--orig_icc_out={out}"], timeout)
            if r.returncode != 0 or not out.is_file():
                return None
            data = out.read_bytes()
            return data or None
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None


def _codestream_icc_diff(src, dst, s_icc, d_icc, add, g=None):
    """The profile when one side is a JXL with its colour in the codestream
    only (_side_icc's "codestream"), M-3. Against bytes: an enum colour
    encoding is "changed" (the bytes are gone), an ICC blob "unread" (no
    copy to compare). Against no profile or another such JXL: the enum
    encodings compared (no profile = sRGB); an ICC blob, or a header that
    cannot be read, is "unread" -- never "the same"."""
    def colour(path):
        try:
            f = _header_fields(path) or {}
        except (OSError, ValueError):
            f = {}
        return f.get("icc"), f.get("colour")

    sides = [(s_icc, src), (d_icc, dst)]
    if any(v not in (None, "codestream") for v, _p in sides):
        jxl_side = dst if d_icc == "codestream" else src
        other = s_icc if d_icc == "codestream" else d_icc
        as_blob, col = colour(jxl_side)
        named = _libjxl_profile_colour(other)
        if as_blob is False and named is not None and _same_colour(col, named):
            return                               # libjxl's profile OF that encoding
        if as_blob is False:                     # an enum colour encoding
            add("ICC", "profile", "changed", "the profile's bytes -> a colour encoding "
                                             "in the JXL's codestream (no copy of them)")
        elif as_blob and isinstance(other, (bytes, bytearray)) and (
                blob := _codestream_icc_blob(g, jxl_side)) is not None:
            if blob != bytes(other):             # the blob compared byte for byte
                # N-12 of round 124's check: said so a user can tell what
                # happened (the M-2 TIFF held djxl's linear sRGB profile).
                add("ICC", "profile", "changed",
                    (f"the output holds another colour profile ({len(other)} bytes) than "
                     f"the JXL's own ({len(blob)} bytes): its colours are not the JXL's"
                     if jxl_side == src else
                     f"the JXL holds another colour profile ({len(blob)} bytes) than the "
                     f"source's ({len(other)} bytes): its colours are not the source's"))
        else:
            add("ICC", "profile", "unread", "a JXL's profile is in its codestream only "
                                            "(no carried copy to compare byte for byte)")
        return
    if all(v == "codestream" for v, _p in sides) and all(colour(p)[0] for _v, p in sides):
        # Round 124: both ICC blobs in their codestreams (a derivative of a
        # JXL made from a camera JPEG): compared byte for byte as djxl gives
        # them back; "unread" when either cannot be had.
        sb, db = _codestream_icc_blob(g, src), _codestream_icc_blob(g, dst)
        if sb is not None and db is not None:
            if sb != db:
                add("ICC", "profile", "changed",
                    f"{len(sb)} -> {len(db)} bytes (both in their codestreams)")
            return
    enc = []
    for v, path in sides:
        if v is None and _png_named_colour_chunks(path):
            # Round 124: a PNG whose colour is in sRGB/cHRM/cICP chunks (no
            # iCCP): the JXL holds that colour as its encoding and the chunks
            # themselves byte for byte as jxlphoto-pngchunk tokens (round
            # 123), which _png_chunk_round_trip_problems compares both ways.
            return
        if v is None:
            enc.append(_png_gamma_colour(path) or "none")
            continue
        blob, col = colour(path)
        if blob is not False or col is None:
            add("ICC", "profile", "unread",
                f"the {'source' if path is src else 'output'}'s profile is "
                + ("an ICC profile in its codestream only (no copy to compare)"
                   if blob else "in a codestream header that cannot be read"))
            return
        enc.append(col)
    a, b = enc
    if (_same_colour(a, b) or {a, b} <= {"none", _JXL_SRGB_COLOUR}
            or {a, b} <= {"none", _JXL_SRGB_GREY}):
        return
    add("ICC", "profile", "changed", f"{_colour_text(a)} -> {_colour_text(b)}")


def _colour_text(colour):
    if colour == "none":
        return "no profile"
    if colour in (_JXL_SRGB_COLOUR, _JXL_SRGB_GREY):
        return "sRGB (a colour encoding)"
    return f"a colour encoding {colour}"


def _metadata_diff(g, src, dst, route, src_page=0, dst_page=0):
    """What `dst` (the output of `route`, e.g. "tiff->jxl", "jxl->jpeg:derived")
    does not carry of `src`, and what it holds that `src` did not: a list of
    (group, key, kind, detail), kind "lost", "changed", "added" or "unread";
    [] when the output carries it all. `src_page`/`dst_page`: the TIFF page
    compared. What the route's _MAY_CHANGE allows is left out. Reads only,
    writes nothing (temp files in TEMP_DIR). Never raises for a file it
    cannot read: that is an "unread" difference (fail closed)."""
    diffs = []
    if route not in _MAY_CHANGE:                 # N-9: never a route with no rules
        return [("route", str(route), "unread", "a route the verifier does not know: "
                 "nothing would be allowed or ever enforced (spell it as _MAY_CHANGE)")]
    may = _MAY_CHANGE[route]
    (skind, swhy), (dkind, dwhy) = _file_kind_why(src), _file_kind_why(dst)
    if skind is None or dkind is None:
        return [("read", str(Path(src if skind is None else dst).name), "unread",
                 swhy if skind is None else dwhy)]

    # --- the TIFF pages (the structural tags, XMP, ICC, IPTC, Photoshop live
    # in their IFD), read once.
    pages = {}
    for side, path, kind, page in (("src", src, skind, src_page),
                                   ("dst", dst, dkind, dst_page)):
        if kind == "tiff":
            try:
                pages[side] = _tiff_page_tags(path, page)
            except _RawTiffError as e:
                return [("read", side, "unread", f"the TIFF page cannot be read ({e})")]
    # Round 124: a TIFF page >= 1 with no XMP packet of its own (none, empty,
    # or the same bytes as page 0's) reads as page 0's -- the encoder gives
    # such a page's master the file's XMP (_page_own_xmp: the design of a
    # thumbnail page), and the decoder writes the file's XMP on page 0 only.
    # A page's OWN packet is compared as it is.
    xmp_tags, xmp_from0 = {}, set()
    for side, path, kind, page in (("src", src, skind, src_page),
                                   ("dst", dst, dkind, dst_page)):
        if kind != "tiff":
            continue
        xmp_tags[side] = pages[side][0]
        own = pages[side][0].get(700)
        if not page or (own is not None and own.value is None):
            continue
        try:
            tags0 = _tiff_page_tags(path, 0)[0]
        except _RawTiffError as e:
            return [("read", side, "unread", f"the TIFF's page 0 cannot be read ({e})")]
        t0 = tags0.get(700)
        ownv = bytes(own.value) if own is not None and own.value else b""
        if t0 is not None and (not ownv.strip(b"\0 \t\r\n")
                               or (t0.value is not None and ownv == bytes(t0.value))):
            xmp_tags[side] = tags0
            xmp_from0.add(side)

    # The XMP packets as stored, read in Python (M-1, M-4): the text of each
    # property, and whether a side holds XMP at all.
    xmp_text, xmp_unread = {}, {}
    for side, path, kind in (("src", src, skind), ("dst", dst, dkind)):
        try:
            packets = _xmp_packets(g, kind, path, xmp_tags.get(side, {}))
            values, prefixes = _xmp_text_map(packets)
            xmp_text[side] = (values, prefixes, _xmp_property_count(packets) > 0)
        except (_RawTiffError, OSError, ValueError, zlib.error,
                subprocess.TimeoutExpired) as e:
            xmp_unread[side] = _short_value(str(e))

    # --- b. ONE ExifTool reading (and the tokens, from it).
    with tempfile.TemporaryDirectory(prefix="jxlverify_", dir=g.TEMP_DIR or None) as tmp:
        sides = []
        for side, path, kind, page in (("src", src, skind, src_page),
                                       ("dst", dst, dkind, dst_page)):
            paths = []
            if kind == "tiff":
                xmp = xmp_tags[side].get(700)
                if xmp is not None and xmp.value and side not in xmp_unread:
                    xp = Path(tmp) / f"{side}.xmp"
                    xp.write_bytes(bytes(xmp.value))
                    paths.append(xp)
                if page == 0 or (side == "src" and side in xmp_from0):
                    # its maker notes (page 0 only); a later page that takes
                    # page 0's XMP takes its IPTC fill too (the IPTC twins)
                    paths.append(Path(path))
            else:
                paths.append(Path(path))
            sides.append(paths)
        try:
            readings = _exiftool_readings(g, sides)
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            return [("read", "ExifTool", "unread", _short_value(str(e)))]
    reading = []
    siptc = {}                                   # a TIFF source's IPTC, as read
    tiff_iptc = {}                               # a TIFF output's own (round 124)
    for (side, path, kind), paths, answers in zip(
            (("src", src, skind), ("dst", dst, dkind)), sides, readings):
        merged = {}
        for p in paths:
            ans = answers.get(str(p), {})
            bad = _exiftool_unreadable(ans.get("ExifTool:Warning"))
            if bad and "xmp" in bad.lower():
                xmp_unread.setdefault(side, _short_value(bad))
            elif bad:
                diffs.append(("read", side, "unread", _short_value(bad)))
            if kind == "tiff" and p.suffix != ".xmp":
                if side == "src":                # the IPTC fill's twins only
                    siptc.update({k: v for k, v in ans.items() if k.startswith("IPTC:")})
                elif not dst_page:
                    tiff_iptc.update({k: v for k, v in ans.items() if k.startswith("IPTC:")})
                ans = ({k: v for k, v in ans.items() if k.startswith("MakerNotes:")}
                       if not (src_page if side == "src" else dst_page) else {})
            elif kind == "tiff":
                ans = {k: v for k, v in ans.items() if k.startswith("XMP-")}
            merged.update(ans)
        reading.append(merged)
    sread, dread = reading
    # Round 124: a JXL whose EXIF IFD0 holds an IPTC record (tag 33723: a
    # JPEG made from a TIFF, its archive) gives a TIFF whose own IPTC tag
    # holds it: the TIFF's reading of it is compared (it is the IPTC unit's
    # other side; for any other source the record rides in a token).
    if skind == "jxl" and dkind == "tiff" and any(k.startswith("IPTC:") for k in sread):
        dread.update(tiff_iptc)
    # Round 124: a file whose ONLY IPTC record is a second one (a JPEG
    # without APP13 whose EXIF IFD0 holds tag 33723: ExifTool names it
    # IPTC2 in a JPEG, IPTC in the JXL that carries the same EXIF block --
    # measured) is read as the file's record. So is a TIFF's record that
    # lives only in its Photoshop block (#643: IPTC2 too), for the IPTC
    # fill's twins.
    for read in (sread, dread, siptc):
        keys = [k for k in read if k.startswith("IPTC:")]
        if keys and all(k.startswith("IPTC:IPTC2:") for k in keys):
            for k in keys:
                read["IPTC:" + k[len("IPTC:IPTC2:"):]] = read.pop(k)
    for side, read in (("src", sread), ("dst", dread)):
        if side not in xmp_unread and xmp_text.get(side, ({}, {}, False))[2] \
                and not any(k.startswith("XMP-") for k in read):
            # M-1: a packet is there and ExifTool reads nothing of it.
            xmp_unread[side] = "ExifTool reads no XMP in the packet the file holds"
    stokens = [str(t) for t in _as_list(sread.get("XMP-dc:Relation"))]
    dtokens = [str(t) for t in _as_list(dread.get("XMP-dc:Relation"))]
    for side in sorted(xmp_unread):
        diffs.append(("XMP", {"src": "source", "dst": "output"}[side], "unread",
                      f"its XMP cannot be read ({xmp_unread[side]})"))

    def allowed(group, key, conditions=None):
        rule = may.get((group, str(key))) or may.get((group, "*"))
        if rule is None:
            return False
        cond = rule[1]
        return cond is None or bool((conditions or {}).get(cond))

    turned = False
    if skind == "jxl" and any(v[1] == "if_turned" for v in may.values()):
        orient = getattr(g, "_jxl_orientation", None)
        try:
            turned = orient is not None and orient(src) not in (None, 1)
        except Exception:
            turned = False
    stv = _token_values(stokens)
    if skind == "jxl" and not turned:
        # Round 124: a recompressed copy of a JXL made from a JPEG is upright
        # (codestream 1) and names the JPEG's stored orientation in its
        # jxlphoto-orientation token; the transcoder's JPEG puts that order
        # back (JPEG_ORIENTATION "original": Orientation and sizes, A-036).
        _on = _token_numbers(stv.get("jxlphoto-orientation"), "jxlphoto-orientation")
        turned = bool(_on) and _on[0] not in (0, 1)
    conds = {"if_turned": turned,
             "if_incomplete_allowed": bool(_script_get(g, "ALLOW_INCOMPLETE_GROUPS")),
             "if_reduced": any(t.startswith("jxlphoto-reduced:") for t in dtokens),
             "if_page0_xmp": "dst" in xmp_from0,
             "if_ir": 0 in (_token_numbers(stv.get("jxlphoto-extrasamples"),
                                           "jxlphoto-extrasamples") or ())}

    padding = False                          # set once the source's EXIF is read (N-3)
    # Round 124: a TIFF page with a private tag over the tag box's limit keeps
    # NONE of its private tags (_boxed_tiff_tags): such a loss is said as
    # that (_OVER_BOX_LIMIT), a reported verdict -- the encoder's own
    # "Not carried" line and its delete gate already keep that TIFF.
    over_box = False
    if skind == "tiff":
        limit = _script_get(g, "PRIVATE_TAG_BOX_MAX_BYTES")
        over_box = bool(limit) and any(
            code >= 32768 and code not in (33723, 34377) and t.size > limit
            for code, t in pages["src"][0].items())
    src_boxed = set()                        # codes of the source's tag box (round 123)
    # Round 124: the private tags the encoder leaves out because they point
    # to another place of the file (decision #22: _private_pointer_tags, an
    # INFO line, never a veto).
    pointer_codes = set()
    if skind == "tiff":
        _ptrs = _script_get(g, "_PRIVATE_TAG_POINTERS") or frozenset()
        _ptypes = _script_get(g, "_PRIVATE_POINTER_TYPES") or frozenset()
        for code, t in pages["src"][0].items():
            if code < 32768 or code in (34665, 34853, 40965):
                continue
            if code == 50740 and t.type not in (4, 13):
                continue
            if code in _ptrs or t.type in _ptypes:
                pointer_codes.add(str(code))

    def add(group, key, kind, detail):
        if kind != "unread" and allowed(group, key, dict(
                conds, if_lost=kind == "lost",
                if_lost_padding=kind == "lost" and padding and str(key) == "59932",
                if_lost_tag_box=kind == "lost" and str(key) in src_boxed,
                if_lost_pointer=kind == "lost" and str(key) in pointer_codes,
                if_added=kind == "added")):
            return
        diffs.append((group, str(key), kind, detail))

    # --- a. the EXIF directories, raw.
    mn_state, mn_bytes, mn_pair = "absent", "", None
    try:
        sbo, sdirs = _exif_dirs(src, src_page, g)
        s_err = None
    except _RawTiffError as e:
        sbo, sdirs, s_err = None, None, e
    if sdirs is not None:
        padding = _windows_padding(sdirs["IFD0"].get(59932))
    try:
        dbo, ddirs = _exif_dirs(dst, dst_page, g)
        d_err = None
    except _RawTiffError as e:
        dbo, ddirs, d_err = None, None, e
    same_block = False
    if s_err is not None and d_err is not None and "tiff" not in (skind, dkind):
        # Round 124: an EXIF block the raw reader refuses on both sides (a
        # camera's Orientation written twice, measured) is the same EXIF when
        # the output holds the source's block byte for byte -- the route
        # writes it as stored. Anything else stays "unread".
        try:
            sb, db = _exif_blob_of(g, src, skind), _exif_blob_of(g, dst, dkind)
            same_block = sb is not None and sb == db
        except (_RawTiffError, OSError, ValueError, subprocess.TimeoutExpired):
            same_block = False
    if s_err is not None and not same_block:
        add("EXIF", "source", "unread", f"the source's EXIF cannot be read ({s_err})")
    if d_err is not None and not same_block:
        add("EXIF", "output", "unread", f"the output's EXIF cannot be read ({d_err})")
    if (skind == "tiff" and dkind in ("jxl", "tiff") and sbo is not None
            and dbo is not None and sbo != dbo):
        # N-1 of round 118's check: the master's EXIF keeps the TIFF's byte
        # order (a block of the other order reads the same to ExifTool).
        add("EXIF", "byteorder", "changed",
            f"{'II' if sbo == '<' else 'MM'} -> {'II' if dbo == '<' else 'MM'}")
    if (skind == "tiff" and dkind == "jxl" and not src_page
            and EXIF_INHERITED_FLAG in dtokens):
        # N-2: page 0 never inherits.
        add("tokens", EXIF_INHERITED_FLAG, "added", "page 0 has no page to inherit from")
    if (skind == "tiff" and dkind == "jxl" and src_page and sdirs is not None
            and EXIF_INHERITED_FLAG in dtokens):
        # Round 118 (D-6): a later page without an ExifIFD (or a GPS IFD) of
        # its own carries page 0's, and says so: compared with those.
        try:
            _bo, bdirs, binfo = _exif_block_dirs(src, src_page)
        except _RawTiffError as e:
            add("EXIF", "source", "unread", f"page 0's EXIF cannot be read ({e})")
        else:
            if binfo["inherited"]:
                sdirs = dict(sdirs, ExifIFD=bdirs["ExifIFD"], GPS=bdirs["GPS"],
                             Interop=bdirs["Interop"])
            else:
                add("tokens", EXIF_INHERITED_FLAG, "added",
                    "the page has its own ExifIFD and GPS IFD, or page 0 has none")
    if (skind == "jxl" and dkind == "tiff" and dst_page and sdirs is not None
            and ddirs is not None and EXIF_INHERITED_FLAG in stokens):
        # Round 119: the decoder writes no inherited ExifIFD or GPS IFD on a
        # later page (it is page 0's, D-6). The page's are compared with the
        # output's page 0: the same there, and none on the page = carried.
        try:
            _b0, d0 = _exif_dirs(dst, 0, g)
        except _RawTiffError as e:
            add("EXIF", "output", "unread", f"the output's page 0 EXIF cannot be read ({e})")
        else:
            for name in _exif_dirs_inherited(sdirs, sbo, d0, _b0):
                if not ddirs[name]:
                    sdirs = dict(sdirs, **{name: {}})
    stt = _tifftag_tokens(stokens) if skind == "jxl" else {}
    dtt = _tifftag_tokens(dtokens) if dkind == "jxl" else {}
    for bad in (stt.pop(None, []) + dtt.pop(None, [])):
        add("tifftag", bad[:40], "unread", "a jxlphoto-tifftag token that does not parse")
    # Round 123 (U-17, D-9 b): the tags of the toolkit's tag box are compared
    # like the tokens (a tag of the TIFF page in neither is lost; one written
    # back with other bytes is changed). A box that cannot be read: unread.
    # A box and its jxlphoto-tagbox mark that do not agree (_tagbox_state:
    # one without the other, or other records than the mark names): changed.
    for label, kind, path, tt, toks in (("src", skind, src, stt, stokens),
                                        ("dst", dkind, dst, dtt, dtokens)):
        if kind != "jxl":
            continue
        try:
            _recs = _tagbox_records(path)
        except _TagBoxError as e:
            add("tag box", label, "unread", str(e))
            continue
        _why = _tagbox_state(path, toks)
        if _why:
            add("tag box", f"{label} mark", "changed", _why)
        for _code, _typ, _raw, _order in _recs or ():
            if _code in tt:
                add("tag box", _code, "changed", "the tag is in a token AND in the tag box")
            tt[_code] = (_typ, _raw_canonical(_typ, _raw, ">" if _order == "MM" else "<"))
            if label == "src":
                src_boxed.add(str(_code))

    def comparable_ifd0(dirs, kind, bo):
        out = {}
        for code, t in dirs["IFD0"].items():
            if code in _VERIFY_EXIF_POINTERS or code in _VERIFY_OTHER_POINTERS:
                continue
            if kind == "tiff" and code == 339 and _sample_format_kept(t, bo):
                pass        # round 119 (U-24): a SampleFormat the master keeps
            elif kind == "tiff" and (code in _TIFF_STRUCTURAL_TAGS
                                     or code in _VERIFY_TIFF_ELSEWHERE):
                continue
            out[code] = t
        return out

    def old_copy(name, code, kind, a, b):
        """M-3 of round 124's check: the mark of an older ExifTool copy's
        normalisation, else ""."""
        return (" " + _OLD_COPY_MARK
                if _old_copy_same_value(route, name, code, kind, a, sbo, b, dbo) else "")

    def same_raw(a, abo, b, bbo):
        return (a.type == b.type and a.count == b.count and a.value is not None
                and b.value is not None
                and _raw_canonical(a.type, a.value, abo) == _raw_canonical(b.type, b.value, bbo))

    def own_record_equal(group_key, a, abo, b, bbo):
        """Software with the toolkit's record (ENCODE_TAG_MODE software)."""
        if _OWN_KEYS.get(_OWN_RAW.get(group_key, ""), "") != "record":
            return False
        if a.type != 2 or b.type != 2 or a.value is None or b.value is None:
            return False
        ta = bytes(a.value).rstrip(b"\x00").decode("utf-8", "replace")
        tb = bytes(b.value).rstrip(b"\x00").decode("utf-8", "replace")
        ua, ub = _without_record(ta), _without_record(tb)
        if ua == ub:
            return True
        # Round 120's check (N-3): the record is joined with " | " after the
        # field's text AS STORED (a firmware's padding spaces kept), and the
        # reading of a field that holds the record strips the spaces before
        # the separator. Only then are trailing spaces not a difference: a
        # field without the record still compares exactly.
        return (ta != ua or tb != ub) and ua.rstrip(" ") == ub.rstrip(" ")

    if sdirs is not None and ddirs is not None:
        s_ifd0 = comparable_ifd0(sdirs, skind, sbo)
        d_ifd0 = comparable_ifd0(ddirs, dkind, dbo)
        if skind == "jxl" and dkind == "tiff":
            # Round 124: a code of a source EXIF's IFD0 that a TIFF keeps
            # elsewhere (ICC, IPTC, XMP, Photoshop) lands in the TIFF's own
            # tag of that code: the same bytes there = carried. The IPTC
            # record is compared by its reading (ExifTool rewrites it).
            tpage = pages.get("dst", ({},))[0]
            for code in _VERIFY_TIFF_ELSEWHERE:
                a, b = s_ifd0.get(code), tpage.get(code)
                if a is None or b is None:
                    continue
                if code == 33723 or (a.value is not None and b.value is not None
                                     and bytes(a.value) == bytes(b.value)):
                    s_ifd0.pop(code)
        for name in ("IFD0", "ExifIFD", "GPS", "Interop"):
            a_tags = s_ifd0 if name == "IFD0" else {
                c: t for c, t in sdirs[name].items() if c not in _VERIFY_EXIF_POINTERS}
            b_tags = d_ifd0 if name == "IFD0" else {
                c: t for c, t in ddirs[name].items() if c not in _VERIFY_EXIF_POINTERS}
            for code in sorted(a_tags):
                a = a_tags[code]
                b = b_tags.get(code)
                if name == "ExifIFD" and code == _VERIFY_MAKER_NOTE:
                    mn_pair = (a, b)
                    if b is None:
                        add("MakerNotes", code, "lost", "the maker note is not in the output")
                        mn_state = "lost"
                    elif same_raw(a, sbo, b, dbo):
                        mn_state = "equal"
                        # B-1 of round 118's check: the same bytes at another
                        # place are another maker note when its inner offsets
                        # count from the TIFF header.
                        outside = _maker_note_pointers_outside(a, sbo, b)
                        if outside:
                            add("MakerNotes", code, "changed",
                                f"same bytes at another place (byte {a.offset} -> "
                                f"{b.offset}): {outside} offset(s) inside it now point "
                                f"outside it")
                    elif _maker_note_plain(a):
                        # Round 129: no offset in it, never ExifTool's to
                        # rebuild: any other byte is a difference no rule
                        # excuses.
                        add("MakerNotes", code, "changed",
                            f"a note of plain bytes: {_maker_note_bytes_detail(a, b)}")
                    elif _maker_note_relocated(a, b):
                        mn_state = "relocated"         # its offsets follow it
                    else:
                        mn_state = "differ"
                        mn_bytes = _maker_note_bytes_detail(a, b)
                    continue
                if b is None:
                    tok = dtt.get(code) if name == "IFD0" else None
                    if tok is not None and tok == (a.type, _raw_canonical(a.type, a.value, sbo)):
                        continue                       # carried as a token
                    group = ("tifftag" if name == "IFD0" and code >= 32768 and skind == "tiff"
                             else name)
                    add(group, code, "lost", (_OVER_BOX_LIMIT if over_box and group == "tifftag"
                                              else "")
                        + f"{_raw_tag_text(a.type, a.value, sbo)} (type {a.type})"
                        + old_copy(name, code, "lost", a, None))
                elif not same_raw(a, sbo, b, dbo) and not own_record_equal(
                        (0 if name == "IFD0" else name, code), a, sbo, b, dbo):
                    add(name, code, "changed",
                        f"type {a.type} x{a.count} {_raw_tag_text(a.type, a.value, sbo)} -> "
                        f"type {b.type} x{b.count} {_raw_tag_text(b.type, b.value, dbo)}"
                        + old_copy(name, code, "changed", a, b))
            for code in sorted(set(b_tags) - set(a_tags)):
                b = b_tags[code]
                if name == "ExifIFD" and code == _VERIFY_MAKER_NOTE:
                    add("MakerNotes", code, "added", "a maker note the source did not have")
                    continue
                if name == "IFD0":
                    tok = stt.get(code)
                    if tok is not None and tok == (b.type, _raw_canonical(b.type, b.value, dbo)):
                        continue                       # a token written back as its tag
                    if (code == 305 and b.type == 2 and b.value is not None
                            and not _without_record(bytes(b.value).rstrip(b"\x00").decode(
                                "utf-8", "replace")).strip(" |")):
                        continue                       # the record alone (ENCODE_TAG_MODE)
                add(name, code, "added", f"{_raw_tag_text(b.type, b.value, dbo)} "
                                         f"(type {b.type})" + old_copy(name, code, "added", None, b))

    if mn_state in ("equal", "relocated") and mn_pair is not None:
        # Round 124 (N-10 of round 120's check): a note that counts from its
        # own header may point past its declared size (a camera's data):
        # those bytes are the note's too, compared at the same place from
        # the note's start. A side that cannot be read: unread.
        try:
            s_out = _maker_note_outside_data(mn_pair[0], sbo, _exif_space(g, src, skind))
            d_out = _maker_note_outside_data(mn_pair[1], dbo, _exif_space(g, dst, dkind))
        except (OSError, _RawTiffError, ValueError) as e:
            add("MakerNotes", _VERIFY_MAKER_NOTE, "unread",
                f"the data the maker note points at past its end cannot be read ({e})")
        else:
            if s_out != d_out:
                add("MakerNotes", _VERIFY_MAKER_NOTE, "changed",
                    "the data the maker note points at past its end differs")

    # --- c. the inventory: the blocks and tokens of a TIFF route.
    if skind == "tiff" and sdirs is not None:
        stags, sbo_t, _n = pages["src"]
        for code, group in ((33723, "IPTC"), (34377, "Photoshop")):
            a = stags.get(code)
            if a is None:
                continue
            # A block of bytes, whatever its type (a LONG IPTC is carried
            # as UNDEFINED): compared as stored.
            want = None if a.value is None else bytes(a.value)
            if dkind == "jxl":
                got = dtt.get(code)
                if got is None:
                    add(group, code, "lost", f"{a.size} bytes, no jxlphoto-tifftag token, not in the tag box")
                elif got[1] != want:
                    add(group, code, "changed", "the token holds other bytes")
            elif dkind == "tiff":
                b = pages["dst"][0].get(code)
                if b is None:
                    add(group, code, "lost", f"{a.size} bytes")
                elif b.value is None or bytes(b.value) != want:
                    add(group, code, "changed", "other bytes")
            else:
                add(group, code, "lost", f"{a.size} bytes")
        if dkind == "jxl":
            for code in sorted(set(dtt) - set(stags)):
                add("tifftag", code, "added", "a token for a tag the page does not have")
    if skind == "jxl":
        for code, (typ, val) in sorted(stt.items()):
            if dkind == "jxl":
                got = dtt.get(code)
                if got is None:
                    add("tifftag", code, "lost", "the token is not in the output")
                elif got != (typ, val):
                    add("tifftag", code, "changed", "the token holds other bytes")
            elif dkind == "tiff":
                b = pages["dst"][0].get(code)
                group = {33723: "IPTC", 34377: "Photoshop"}.get(code, "tifftag")
                if b is None:
                    add(group, code, "lost", "the token was not written back")
                elif group != "tifftag":
                    if b.value is None or bytes(b.value) != val:
                        add(group, code, "changed", "written back with other bytes")
                elif (b.type, _raw_canonical(b.type, b.value, pages["dst"][1])) != (typ, val):
                    add(group, code, "changed", "written back with other bytes")
            else:
                group = {33723: "IPTC", 34377: "Photoshop"}.get(code, "tifftag")
                add(group, code, "lost", "a JPEG/PNG holds no TIFF tag")
        if dkind == "jxl":
            for code in sorted(set(dtt) - set(stt)):
                add("tifftag", code, "added", "a token the source does not have")

    # --- d. the structure tokens.
    if skind == "jxl" and dkind == "jxl":
        # Every token of the source kept with its values (M-2), but the ones
        # the route rewrites (_MAY_CHANGE "tokens") and those compared above.
        dtv = _token_values(dtokens)
        for name in sorted(stv):
            if name in _TOKENS_ELSEWHERE:
                continue
            if name not in dtv:
                add("tokens", name, "lost", _short_value(stv[name]))
            elif stv[name] != dtv[name]:
                add("tokens", name, "changed",
                    f"{_short_value(stv[name])} -> {_short_value(dtv[name])}")
    elif skind == "tiff" and dkind == "jxl":
        _record = any("cjxl d=" in str(v) for k, v in sread.items()
                      if k in ("XMP-xmpMM:History", "XMP-dc:Description",
                               "XMP-exif:UserComment", "XMP-xmp:CreatorTool"))
        _sw = pages["src"][0].get(305)
        if _sw is not None and _sw.value is not None and b"cjxl d=" in bytes(_sw.value):
            _record = True
        _prov_tokens = stokens
        if src_page:
            # M-1 of round 118's check: the encoder reads the origin and the
            # record of the FILE (_read_origin_inputs: ExifTool on the TIFF,
            # its IFD0), never the page's own XMP: page 0's tokens and record.
            try:
                _p0 = _tiff_page_tags(src, 0)[0]
                _x0 = _p0.get(700)
                _x0 = bytes(_x0.value) if _x0 is not None and _x0.value else b""
                _rel = _xmp_text_map([_x0])[0].get((_DC_NS, "relation")) if _x0 else None
            except (_RawTiffError, ValueError) as e:
                add("tokens", "source", "unread",
                    f"page 0's XMP cannot be read for the provenance ({_short_value(str(e))})")
            else:
                _prov_tokens = ([] if _rel is None else
                                [str(t) for t in (_rel if isinstance(_rel, tuple) else (_rel,))])
                _sw0 = _p0.get(305)
                _record = b"cjxl d=" in _x0 or (
                    _sw0 is not None and _sw0.value is not None
                    and b"cjxl d=" in bytes(_sw0.value))
        for name, kind, detail in _structure_token_problems(
                dtokens, pages["src"][0], pages["src"][1], src_page, src=src, g=g,
                source_tokens=_prov_tokens, source_has_record=_record):
            add("tokens", name, kind, detail)
    elif skind == "jxl" and dkind == "tiff":
        # What a token of the JXL says and its TIFF page does not; the depth
        # (--depth-policy) and the page index (the decoder's own order) are
        # the decoder's to choose.
        for name, kind, detail in _structure_token_problems(
                stokens, pages["dst"][0], pages["dst"][1], dst_page):
            if name in ("jxlphoto-depth", "jxlphoto-page", "jxlphoto-pages") \
                    or kind == "lost":
                continue
            add("tokens", name, "lost" if kind == "added" else kind, detail)

    # The page count of a TIFF route.
    def count_of(tokens, prefix):
        for t in tokens:
            if t.startswith(prefix):
                try:
                    return int(t[len(prefix):].split(":")[0])
                except ValueError:
                    return None
        return None

    if skind == "tiff" and dkind == "jxl":
        n_src = pages["src"][2]
        n_pages = count_of(dtokens, _VERIFY_PAGES) or 1
        n_dropped = sum(1 for t in dtokens if t.startswith(_VERIFY_DROPPED))
        n_unrecorded = 0
        if src_page == 0 and n_pages + n_dropped != n_src:
            n_unrecorded = _unrecorded_thumbnail_pages(src, n_src, pages["src"][1])
        if src_page == 0 and n_pages + n_dropped + n_unrecorded == n_src and n_unrecorded:
            add("pages", "preview", "lost", f"{n_unrecorded} reduced JPEG or YCbCr "
                                            f"thumbnail page(s), never archived")
        elif (src_page == 0 and n_pages + n_dropped < n_src
                and _script_get(g, "MULTIPAGE_TIFF_MODE") == "ignore"):
            add("pages", "ignored", "lost", f"{n_src} page(s) in the TIFF -> {n_pages} "
                                            f"archived (--multipage-mode ignore)")
        elif src_page == 0 and n_pages + n_dropped != n_src:
            add("pages", "count", "changed", f"{n_src} page(s) in the TIFF -> {n_pages} "
                                             f"JXL page(s) + {n_dropped} recorded")
        elif src_page != 0 and n_pages > n_src:
            add("pages", "count", "changed", f"{n_src} page(s) in the TIFF -> {n_pages}")
    # Round 124: a page of a split written before jxlphoto-pages (a group mark,
    # no count) says nothing of how many pages its TIFF should hold ("cannot
    # tell" is not "incomplete", #271): the decoder decodes the pages there
    # are, and the count is not compared.
    legacy_group = (count_of(stokens, _VERIFY_PAGES) is None
                    and any(t.startswith(("jxlphoto-mpg:", "jxlphoto-page:")) for t in stokens))
    if skind == "jxl" and dkind == "tiff" and dst_page == 0 and not legacy_group:
        n_dst = pages["dst"][2]
        n_pages = count_of(stokens, _VERIFY_PAGES) or 1
        n_dropped = sum(1 for t in stokens if t.startswith(_VERIFY_DROPPED))
        want = n_pages + n_dropped
        if n_dst != want:
            extra_preview = False
            if n_dst == want + 1 and want == 1:
                try:
                    p1 = _tiff_page_tags(dst, 1)[0].get(254)
                    vals = _raw_numbers(p1, pages["dst"][1]) if p1 is not None else None
                    extra_preview = bool(vals) and int(vals[0]) & 1 == 1
                except _RawTiffError:
                    extra_preview = False
            if extra_preview:
                add("pages", "preview", "added", "a JPEG preview page")
            elif n_dst < want:
                add("pages", "missing", "lost", f"{want} page(s) recorded -> {n_dst} in "
                                                f"the TIFF")
            else:
                add("pages", "count", "changed", f"{want} page(s) recorded -> {n_dst} in "
                                                 f"the TIFF")
    if skind == "tiff" and dkind == "tiff":
        if pages["src"][2] != pages["dst"][2]:
            add("pages", "count", "changed", f"{pages['src'][2]} -> {pages['dst'][2]}")

    # The ICC profile, byte for byte.
    try:
        s_icc = _side_icc(skind, src, pages.get("src", ({},))[0], stokens,
                          sread.get("XMP-xmp:CreatorTool"))
        d_icc = _side_icc(dkind, dst, pages.get("dst", ({},))[0], dtokens,
                          dread.get("XMP-xmp:CreatorTool"))
    except (_RawTiffError, OSError, ValueError, zlib.error) as e:
        s_icc = d_icc = None
        add("ICC", "profile", "unread", f"a profile cannot be read ({e})")
    if skind == "tiff" and s_icc is None and _VERIFY_ICC_INHERITED in dtokens:
        try:                                    # the page's profile is page 0's
            s_icc = _side_icc("tiff", src, _tiff_page_tags(src, 0)[0], (), None)
        except _RawTiffError:
            pass
        # ... unless the page is grey and that profile is not: the encoder
        # applies no RGB profile to a grey page (its master has none, the
        # flag tells the decoder to write none back). Round 124, measured on
        # a SilverFast scan's IR page.
        if isinstance(s_icc, bytes) and s_icc[16:20] != b"GRAY":
            try:
                tags, bo = pages["src"][0], pages["src"][1]
                photometric = (_raw_numbers(tags[262], bo) or [2])[0] if 262 in tags else 2
                spp = (_raw_numbers(tags[277], bo) or [1])[0] if 277 in tags else 1
            except (KeyError, struct.error, _RawTiffError):
                photometric, spp = 2, 3
            if photometric in (0, 1) or spp in (1, 2):
                s_icc = None
    if skind == "jxl" and dkind == "tiff" and _VERIFY_ICC_INHERITED in stokens:
        if d_icc is None:
            s_icc = None                         # written back without one
    exif_icc = None
    if skind == "jxl" and dkind == "tiff" and sdirs is not None:
        _t = sdirs["IFD0"].get(34675)
        exif_icc = bytes(_t.value) if _t is not None and _t.value is not None else None
    if exif_icc is not None and isinstance(d_icc, bytes) and d_icc == exif_icc \
            and s_icc != d_icc:
        # Round 124: the decoder writes the source EXIF's IFD0 whole, and in a
        # TIFF its tag 34675 is the file's profile: a JPEG that kept its
        # profile only there (a SilverFast TIFF saved as JPEG) gives a TIFF
        # tagged with it, not with the codestream's colour encoding. Said
        # (reported), never silent: the colour tag changed.
        add("ICC", "profile", "changed", _ICC_FROM_EXIF)
    elif s_icc == "codestream" or d_icc == "codestream":
        _codestream_icc_diff(src, dst, s_icc, d_icc, add, g)
    elif s_icc != d_icc:
        if s_icc is None:
            add("ICC", "profile", "added", f"{len(d_icc)} bytes")
        elif d_icc is None:
            add("ICC", "profile", "lost", f"{len(s_icc)} bytes")
        else:
            add("ICC", "profile", "changed", f"{len(s_icc)} -> {len(d_icc)} bytes")

    # The JPEG segments / PNG chunks round 116 says a pixel re-encode leaves
    # out (the transcoder's tables), and the ones an export holds.
    for kind, path, lost in ((skind, src, True), (dkind, dst, False)):
        if kind not in ("jpeg", "png"):
            continue
        reader = getattr(g, "_jpeg_left_out" if kind == "jpeg" else "_png_left_out", None)
        if reader is None:
            continue
        group = "JPEG segment" if kind == "jpeg" else "PNG chunk"
        try:
            items = reader(Path(path))
        except Exception as e:
            add(group, "inventory", "unread", f"cannot be read ({type(e).__name__}: {e})")
            continue
        for item in items or ():
            add(group, str(item)[:60], "lost" if lost else "added", str(item))

    # Round 123 (U-16): a PNG's chunks ride as tokens. The JXL holds every
    # token its PNG gives (_png_chunk_plan), and a faithful PNG export holds
    # every chunk its JXL's tokens carry -- and no colour chunk its PNG did not
    # have (_png_chunk_round_trip_problems). The transcoder's helpers, read
    # through g like _png_left_out.
    _plan_of = getattr(g, "_png_chunk_plan", None)
    _tokens_of = getattr(g, "_png_chunk_tokens_of", None)
    _round_trip = getattr(g, "_png_chunk_round_trip_problems", None)
    if skind == "png" and dkind == "jxl" and _plan_of and _tokens_of:
        try:
            want, want_layout, _left = _plan_of(Path(src))
            have_layout, have = _tokens_of(dtokens)
        except Exception as e:
            add("PNG chunk", "tokens", "unread", f"cannot be read ({type(e).__name__}: {e})")
        else:
            have = list(have)
            for k, d in want:
                if (k, d) in have:
                    have.remove((k, d))
                else:
                    add("PNG chunk", k, "lost", f"{len(d)} bytes, not in the JXL's tokens")
            for k, d in have:
                add("PNG chunk", k, "added", f"{len(d)} bytes the PNG does not hold")
            if have_layout is None:
                add("PNG chunk", "layout", "lost", "no " + PNGCHUNKS_PREFIX + " token")
            elif want_layout != "d%dc%d:%s" % (have_layout[0], have_layout[1],
                                                 ",".join(have_layout[2])):
                add("PNG chunk", "layout", "changed", f"{want_layout} -> {have_layout}")
    elif (route == "jxl->png" and skind == "jxl" and dkind == "png"
            and _round_trip
            and any(t.startswith(PNGCHUNKS_PREFIX) for t in stokens)):
        try:
            problems = _round_trip(stokens, Path(src), Path(dst))
        except Exception as e:
            add("PNG chunk", "tokens", "unread", f"cannot be read ({type(e).__name__}: {e})")
        else:
            for k, kind, detail in problems:
                add("PNG chunk", k, kind, detail)

    # --- b. the readings, group by group: every key either side holds.
    def empty(v):
        return v is None or (not isinstance(v, (int, float)) and v in ("", [], {}))

    def twin_holds(sv, tv, source_tv=None):
        """The XMP twin `tv` holds the IPTC value `sv`: the same, or the
        source's OWN XMP value kept, of which the IPTC field held the start
        (IPTC fields have a size limit). A twin that only starts with the
        IPTC text is no copy of it (N-6)."""
        if sv is None or tv is None:
            return False
        if _same_reading(_as_list(sv), _as_list(tv)):
            return True
        return (source_tv is not None and _same_reading(_as_list(source_tv), _as_list(tv))
                and str(tv).startswith(str(sv)))

    fill = dict(IPTC_TO_XMP_FILL)
    xmp_twin_of = {x: "IPTC:" + i for i, x in IPTC_TO_XMP_FILL}
    # Round 124: a JPEG's IPTC record rides WHOLE into its JXL as the
    # jxlphoto-tifftag:33723 token (round 121, _iptc_token_lines): every
    # field of it is carried when the token holds the JPEG's IIM stream byte
    # for byte (measured: TimeCreated, DigitalCreationDate/Time, a second
    # record's fields -- none of them has an XMP twin).
    iim_carried = False
    if skind == "jpeg" and dkind == "jxl":
        try:
            head = b"Photoshop 3.0\x00"
            body = b"".join(pl[len(head):] for mk, pl in _jpeg_app_segments(str(src))
                            if mk == 0xED and pl.startswith(head))
            iim = b"".join(pl for rid, pl in _irb_resources(body) if rid == 0x0404)
            tok = _tifftag_tokens(dtokens).get(33723)
            iim_carried = bool(iim) and tok is not None and bytes(tok[1]) == iim
        except (_RawTiffError, OSError, ValueError):
            iim_carried = False
    if skind == "png" and dkind == "jxl":
        # Round 124 (the battery's ImageMagick PNG): a PNG's IPTC record in a
        # "Raw profile type iptc" text chunk rides WHOLE into its JXL as a
        # jxlphoto-pngchunk token (round 123), and a PNG export puts it back:
        # every field is carried when each such chunk is a token byte for byte.
        chunks = _png_iptc_chunks(src)
        held = []
        for t in dtokens:
            if t.startswith(PNGCHUNK_PREFIX):
                kind_, _, b64 = t[len(PNGCHUNK_PREFIX):].partition(":")
                try:
                    held.append((kind_, base64.b64decode(b64, validate=True)))
                except ValueError:
                    pass
        iim_carried = bool(chunks) and all(c in held for c in chunks)
    for key in sorted(set(sread) | set(dread)):
        if not key.startswith(_DIFF_GROUPS) or key in _STRUCTURE_KEYS:
            continue
        va, vb = sread.get(key), dread.get(key)
        group = key.split(":", 1)[0]
        if key.startswith("MakerNotes:"):
            group = "MakerNotes"
            if mn_state not in ("differ", "relocated", "equal"):
                continue
            if dkind == "tiff" and dst_page != 0 or skind == "tiff" and src_page != 0:
                continue
            if mn_state == "differ":
                continue                         # judged whole below (M-3)
            if key.rsplit(":", 1)[-1] in _MAKER_NOTE_OFFSETS:
                if va is not None and vb is None:
                    add(group, key, "lost", "")
                elif va is None and vb is not None:
                    add(group, key, "added", "")
                continue
        if group == "Photoshop" and skind in ("jpeg", "png") and dkind == "jxl":
            continue                             # round 116's IRB table judges it
        if group.startswith("XMP-") and xmp_unread:
            continue                             # said once above (M-1)
        handling = _OWN_KEYS.get(key)
        if handling in ("ignored", "history"):
            continue                             # the History: below
        if handling == "tokens":
            ua, ub = _user_relation(va), _user_relation(vb)
            if ua != ub:
                add(group, key, "lost" if not ub else "added" if not ua else "changed",
                    f"{_short_value(ua)} -> {_short_value(ub)}")
            continue
        if handling == "record":
            va, vb = _without_record(va), _without_record(vb)
        elif handling == "icc":
            va, vb = _without_legacy_icc(va), _without_legacy_icc(vb)
        if empty(va) and empty(vb):
            continue
        if key.startswith("IPTC:") and dkind == "jxl" and empty(vb):
            # A JXL has no IPTC: the field is carried when its XMP twin
            # (IPTC_TO_XMP_FILL) holds the same value, or the whole record
            # rides as the 33723 token.
            if iim_carried:
                continue
            twin = fill.get(key[5:])
            tb = dread.get(twin) if twin else None
            if twin_holds(va, tb, sread.get(twin) if twin else None):
                continue
            add("IPTC", key, "lost", _short_value(va) + (f" (its XMP twin {twin} holds "
                                                         f"{_short_value(tb)})"
                                                         if twin and tb is not None else ""))
            continue
        if empty(va):
            twin = xmp_twin_of.get(key)
            # Filled from the source's IPTC (#640): into a master, and so into
            # the TIFF decoded from it (round 119: "tiff->tiff" compares a
            # TIFF with the one its master decodes to).
            if (twin and (dkind == "jxl" or route == "tiff->tiff")
                    and twin_holds(sread.get(twin, siptc.get(twin)), vb)):
                continue
            add(group, key, "added", _short_value(vb))
        elif empty(vb):
            add(group, key, "lost", _short_value(va))
        elif not _same_reading(va, vb, exact=group.startswith("XMP-")):
            add(group, key, "changed", f"{_short_value(va)} -> {_short_value(vb)}")
    # The XMP as text (M-4): a value ExifTool converts on reading ("10/2500"
    # and "1/250" are both 0.004 to it) is compared as the file stores it.
    if not xmp_unread and "src" in xmp_text and "dst" in xmp_text:
        smap, spre, _ = xmp_text["src"]
        dmap, dpre, _ = xmp_text["dst"]
        seen = {(d[0], d[1]) for d in diffs}
        for uri, name in sorted(set(smap) & set(dmap)):
            key = _xmp_text_key(uri, name, {**dpre, **spre})
            group = key.split(":", 1)[0]
            handling = _OWN_KEYS.get(key)
            if handling in ("ignored", "history", "tokens") or (group, key) in seen \
                    or key in _STRUCTURE_KEYS:
                continue
            va, vb = smap[(uri, name)], dmap[(uri, name)]
            if handling == "record":
                va, vb = _xmp_map_text(va, _without_record), _xmp_map_text(vb, _without_record)
            elif handling == "icc":
                va, vb = (_xmp_map_text(va, _without_legacy_icc),
                          _xmp_map_text(vb, _without_legacy_icc))
            if va != vb:
                add(group, key, "changed", f"as stored: {_short_value(va)} -> "
                                           f"{_short_value(vb)}")
    ha = _as_list(sread.get("XMP-xmpMM:History"))
    hb = _as_list(dread.get("XMP-xmpMM:History"))
    if len(hb) < len(ha) or not all(map(_same_reading, ha, hb[:len(ha)])):
        add("XMP-xmpMM", "XMP-xmpMM:History", "changed", "the source's entries are not all kept")
    elif any(not (isinstance(e, dict) and str(e.get("SoftwareAgent", "")).startswith(
            str(g.TOOLKIT_NAME) + " ")) for e in hb[len(ha):]):
        add("XMP-xmpMM", "XMP-xmpMM:History", "added", "an entry that is not this toolkit's")
    if mn_state == "differ":
        # M-5: the bytes, as their own kind, next to what ExifTool reads of
        # them (it reads no unknown tag and only the size of a binary value).
        # ExifTool moves a maker note's data and corrects its offsets when it
        # rewrites a file, and rebuilds a note it can parse: the bytes of a
        # good copy may differ. Round 124 (M-3 of round 119's check): such a
        # note passes only when ExifTool reads every value of the source's
        # note in it (_maker_note_reading_problem: but what a rebuild drops
        # and the preview offsets and sizes); one it reads nothing of in the
        # source, or on a page whose note it does not read, stays a
        # difference.
        if (skind == "tiff" and src_page != 0) or (dkind == "tiff" and dst_page != 0):
            problem = "on a page whose maker note ExifTool does not read"
        else:
            problem = _maker_note_reading_problem(sread, dread)
        va = vb = None
        if mn_pair is not None:
            va = None if mn_pair[0].value is None else bytes(mn_pair[0].value)
            vb = None if mn_pair[1].value is None else bytes(mn_pair[1].value)
        if (problem and problem.startswith(_MN_NOTHING_READ) and va is not None
                and vb is not None and not _printim_drop_only(va, vb)):
            # N-10 of round 124's check: only the PrintIM ExifTool drops from
            # a note it cannot parse is that drop; a note zeroed or damaged
            # elsewhere is said in its own words.
            problem = _MN_NOT_PRINTIM
        elif (not (problem and problem.startswith(_MN_NOTHING_READ)) and va is not None
              and vb is not None and len(va) == len(vb)
              and not ((skind != "tiff" or src_page == 0)
                       and _maker_note_exiftool_copy(g, src, *mn_pair))):
            # M-1 of round 124's check (M-3 of round 119's): a note of the
            # source's size that ExifTool did not rebuild differs only in
            # the offsets it moved (_maker_note_relocated, which already
            # failed here), or is ExifTool's own copy of the source's note
            # (_maker_note_exiftool_copy: it repairs a malformed note at the
            # same size) -- any other byte is a difference WHATEVER ExifTool
            # reads (an offset out of range, a text it does not read). A
            # rebuilt note (another size) has no exact rule: its reading is
            # all there is (a known limit). What ExifTool reads differently,
            # when it does, stays the words.
            problem = problem or ("the note has the source's size but bytes other than "
                                  "its moved offsets differ: values changed in place")
        if problem:
            add("MakerNotes", _VERIFY_MAKER_NOTE, "bytes", f"{mn_bytes}; {problem}")
    return diffs


# --- What a decoded TIFF carries that the decoder did not write ------------

# The tags that say how a page's samples lie in the file. The pixel sum sees all
# they can change; what they MEAN (262, 254, 338) has a rule in _decode_additions.
_DECODED_LAYOUT_TAGS = frozenset({254, 256, 257, 258, 259, 262, 273, 277, 278, 279, 284, 317,
                                  338, 339})
# The only tags of the decoder's JPEG preview page (_preview_page_kwargs, tifffile).
_PREVIEW_PAGE_TAGS = frozenset({254, 256, 257, 258, 259, 262, 273, 277, 278, 279, 282, 283,
                                284, 296, 339, 530, 532})


def _decoder_pages(tokens, raw, recorded, asked):
    """{page: "preview" or "rebuilt"} of a decoded TIFF: the pages the decoder
    made itself, for which there is no JXL and no photo. `tokens`: the first
    JXL's; `raw`: the TIFF's _raw_tiff; `recorded`: how many pages its
    jxlphoto-pixsum counts; `asked`: how many JXLs. ValueError when the TIFF has
    another number of pages than the decoder wrote."""
    tv = _token_values(tokens)
    dropped = [int(t[len(DROPPEDPAGE_PREFIX):].split(":")[0]) for t in tv.get("jxlphoto-droppedpage", ())]
    group = (_token_numbers(tv.get("jxlphoto-pages"), "jxlphoto-pages") or (
        asked if "jxlphoto-mpg" in tv else 1,))[0]
    out = {}
    if dropped and recorded == group + len(dropped):
        out = {p: "rebuilt" for p in dropped}
    elif recorded != group:
        raise ValueError(f"{recorded} page(s) decoded, {group} JXL(s) recorded")
    if recorded == 1 and len(raw.pages) == 2 and _is_decoder_preview(raw.pages[1].tags, raw.byteorder):
        out[1] = "preview"
    elif len(raw.pages) != recorded:
        raise ValueError(f"{len(raw.pages)} page(s), {recorded} decoded")
    return out


def _is_decoder_preview(tags, bo) -> bool:
    """Is this page as the decoder's own JPEG preview page is: reduced,
    JPEG-compressed, and with no tag but the ones that page has?"""
    def first(code):
        return (_raw_numbers(tags[code], bo) or [None])[0] if code in tags else None
    return (set(tags) <= _PREVIEW_PAGE_TAGS and first(254) == 1 and first(259) == 7
            and first(262) in (1, 6) and first(282) in (None, 1) and first(283) in (None, 1)
            and first(296) in (None, 1))


def _iim_datasets(data):
    """How often each (record, dataset) stands in an IPTC record, without the
    versions and the character set, which ExifTool writes by itself. ValueError
    for bytes that are no such record."""
    out, at = {}, 0
    data = bytes(data)
    while at + 5 <= len(data) and data[at] == 0x1C:
        rec, ds, size = data[at + 1], data[at + 2], int.from_bytes(data[at + 3:at + 5], "big")
        at += 5
        if size & 0x8000:
            n = size & 0x7FFF
            size, at = int.from_bytes(data[at:at + n], "big"), at + n
        at += size
        if ds != 0 and (rec, ds) != (1, 90):
            out[rec, ds] = out.get((rec, ds), 0) + 1
    if at > len(data) or data[at:].strip(b"\0"):
        raise ValueError("the IPTC record cannot be read to its end")
    return out


def _decode_additions(g, tiff_path, jxls, without=()):
    """What the TIFF carries that the decoder did not write when it made it from
    `jxls` [(JXL, page of the TIFF)], page 0's first: a list of (page, group, key,
    detail), [] for nothing. The other half of _metadata_diff "jxl->tiff", which
    asks what of the JXL is in the TIFF and passes over the tags of a page that
    are no EXIF. Here the question goes from the TIFF: EVERY tag of every page is
    one that this function knows the decoder writes, with a value it writes, or it
    is on the list. A tag nobody has thought of is therefore an addition.

    Per tag (the raw IFDs, no program; "diff" = compared by _metadata_diff):
      layout (_DECODED_LAYOUT_TAGS)   the pixel sum, and here what they mean:
                                      262, 254, 338
      any other layout tag, 330, 513, 514, a pointer where none belongs: added
      33723, 34377                    added unless the JXL has one (its token,
                                      its tag box, its EXIF); then diff
      700, 34675                      diff; here XMP properties the JXL lacks
      34665, 34853 and all in them,
      every other tag                 diff, both ways
      274, 40962, 40963 of a turned   diff allows any change; here only the
      picture                         decoder's own values
    Pages the decoder made itself (_decoder_pages) have their layout and nothing
    else; a page more is an addition. A page of its own without a JXL in `jxls`
    (--multipage-mode ignore) is not asked; one of `without` (pages that a run
    planned and that have no JXL) must be one the decoder made. Not seen: another PICTURE in the
    preview page, and bytes outside every IFD.

    Asks nothing about the pixels, and not whether the TIFF was made from these
    JXLs: the caller's (the encoder's _own_decode; the window's own). Never raises:
    what cannot be read is on the list."""
    out = []
    try:
        raw = _raw_tiff(tiff_path)
        tag0 = raw.pages[0].tags.get(700)
        ours = _xmp_text_map([bytes(tag0.value)])[0].get((_DC_NS, "relation"), ()) if (
            tag0 is not None and tag0.value) else ()
        ours = [str(t).strip() for t in ((ours,) if isinstance(ours, str) else ours)]
        sums = [t for t in ours if t.startswith("jxlphoto-pixsum:")]
        if len(sums) != 1:
            return [(0, "tokens", "jxlphoto-pixsum", f"{len(sums)} records of the decoded pixels")]
        if any(t.startswith("jxlphoto-reduced") for t in ours):
            out.append((0, "ICC", "profile", "a reduced decode: a change of its profile cannot be told"))
        packets = {str(j): _xmp_packets(g, "jxl", str(j), {}) for j, _p in jxls}
        tokens = {}
        for j, _p in jxls:
            rel = _xmp_text_map(packets[str(j)])[0].get((_DC_NS, "relation"), ())
            tokens[str(j)] = [str(t).strip() for t in ((rel,) if isinstance(rel, str) else rel)]
        made = _decoder_pages(tokens[str(jxls[0][0])], raw, int(sums[0].split(":")[1]), len(jxls))
        out += [(p, "pages", p, "a page without its JXL") for p in without if p not in made]
        for page, what in sorted(made.items()):
            if what == "rebuilt":
                out += [(page, "IFD0", code, "a tag on a page the decoder rebuilt")
                        for code in sorted(set(raw.pages[page].tags) - _DECODED_LAYOUT_TAGS)]
        for j, page in jxls:
            out += [(page, *x) for x in _page_additions(
                g, tiff_path, raw, page, j, tokens[str(j)], packets[str(j)])]
    except Exception as e:
        out.append((0, "read", str(Path(tiff_path).name), f"cannot tell ({type(e).__name__}: {e})"))
    return out


def _page_additions(g, tiff_path, raw, page, jxl_path, tokens, packets):
    """_decode_additions of one page and its JXL: [(group, key, detail)]."""
    out, bo, tags = [], raw.byteorder, raw.pages[page].tags
    src_bo, src = _exif_dirs(jxl_path, 0, g)
    _bo, dst = _exif_dirs(tiff_path, page, g)
    carried = set(_tifftag_tokens(tokens)) | set(src["IFD0"]) | {
        code for code, *_ in _tagbox_records(jxl_path) or ()}
    ctx = {"tv": _token_values(tokens), "tags": tags, "bo": bo, "page": page}
    for code in sorted(tags):
        if code in _DECODED_LAYOUT_TAGS or code in (700, 34675, 34665, 34853):
            if code in (262, 700, 34675) and tags[code].value is None:
                out.append(("IFD0", code, "too large to read"))
        elif code in (33723, 34377):
            if code not in carried:
                out.append(({33723: "IPTC", 34377: "Photoshop"}[code], code,
                            f"{tags[code].size} bytes, the JXL has none"))
        elif code in _TIFF_STRUCTURAL_TAGS or code in _VERIFY_OTHER_POINTERS or code in _VERIFY_EXIF_POINTERS:
            out.append(("IFD0", code, "a tag the decoder does not write"))
    for name in ("ExifIFD", "GPS", "Interop"):
        for code in sorted(set(dst[name]) & (set(_VERIFY_EXIF_POINTERS) | _VERIFY_OTHER_POINTERS)):
            if (name, code) != ("ExifIFD", 40965):
                out.append((name, code, "a pointer the decoder does not write"))
    samples = (_st_nums(ctx, 277) or [1])[0]
    if _st_nums(ctx, 262) != [1 if samples < 3 else 2]:
        out.append(("IFD0", 262, f"PhotometricInterpretation {_st_nums(ctx, 262)} of {samples} sample(s)"))
    out += [("tokens", name, detail) for name, _kind, detail in _st_subfiletype(ctx)]
    if 338 in tags and samples not in (2, 4):
        out.append(("IFD0", 338, f"ExtraSamples on a page of {samples} sample(s)"))
    # Without a token (another program's JXL) the decoder says "unassociated alpha".
    out += [("tokens", name, detail) for name, kind, detail in _st_extrasamples(ctx)
            if not (kind == "lost" and _st_nums(ctx, 338) == [2])]
    # The IPTC of a JPEG's EXIF is compared by what ExifTool reads of it, and it
    # does not read a dataset it does not know.
    if 33723 in tags and 33723 in src["IFD0"] and 33723 not in _tifftag_tokens(tokens):
        was, now = (_iim_datasets(t.value) for t in (src["IFD0"][33723], tags[33723]))
        out += [("IPTC", f"{r}:{d}", "a dataset the JXL's record lacks")
                for (r, d), n in sorted(now.items()) if n > was.get((r, d), 0)]
    # What a quarter turn changes (_TURN_MAY_CHANGE), by its exact value.
    def swapped(other, layout):                 # the other side as recorded, or the page's own
        t = src["ExifIFD"].get(other)
        return {*((_raw_numbers(t, src_bo) or ()) if t is not None else ()), *(_st_nums(ctx, layout) or ())}
    for name, code, good in (("IFD0", 274, {1}), ("ExifIFD", 40962, swapped(40963, 256)),
                             ("ExifIFD", 40963, swapped(40962, 257))):
        a, b = src[name].get(code), dst[name].get(code)
        if a is None or b is None:
            continue                            # (one alone: the diff's)
        a, b = (_raw_numbers(t, o) for t, o in ((a, src_bo), (b, bo)))
        if b != a and (not b or len(b) != 1 or b[0] not in good):
            out.append((name, code, f"{a} -> {b}, not the decoder's"))
    own = tags.get(700)
    first = raw.pages[0].tags.get(700)
    if own is not None and own.value and (page == 0 or first is None or bytes(own.value) != bytes(first.value or b"")):
        mine = [bytes(own.value)]
        have, prefixes = _xmp_text_map(mine)
        was = _xmp_text_map(packets)[0]
        out += [("XMP-tiff", "Orientation", f"{v!r}, not the decoder's") for k, v in have.items()
                if k[1] == "Orientation" and v != was.get(k)]
        for uri, name in sorted(set(_xmp_property_names(mine)) - set(_xmp_property_names(packets))):
            key = _xmp_text_key(uri, name, prefixes)
            if _OWN_KEYS.get(key) is None and have.get((uri, name), "-") not in ("", ()):
                out.append((key.split(":")[0], key, "a property the JXL lacks"))
    return out


def _has_decoder_preview(tiff_path) -> bool:
    """Is page 1 of this TIFF the preview that the decoder made of page 0, its only
    photo? By the decoder's own record of one page. Never True on a doubt."""
    try:
        raw = _raw_tiff(tiff_path)
        tag = raw.pages[0].tags.get(700)
        return (len(raw.pages) == 2 and tag is not None and bool(tag.value)
                and re.search(rb"jxlphoto-pixsum:1:[0-9a-f]{32}", bytes(tag.value)) is not None
                and _is_decoder_preview(raw.pages[1].tags, raw.byteorder))
    except (_RawTiffError, OSError, ValueError, MemoryError):
        return False


class _MetadataMismatch(RuntimeError):
    """An output whose metadata differs from its source's in a way no rule
    of its route declares or reports (round 124, D-5): the file's error.
    Its text never says "round-trip verification": photo-backup reads that
    phrase as the page check of JP-20."""


def _metadata_verdicts(g, route, diffs, dst=None, src=None):
    """(reported, unexpected) of `diffs` ((page, group, key, kind, detail)
    each) on `route` for the output `dst`: _REPORTED's rule for the
    difference (with its condition), or unexpected. A rule is looked up as
    (group, key), then (group, "*"), then ("XMP-*", "*") for an XMP group.
    reported holds (page, group, key, kind, reason). `src`: the source,
    for "if_not_carried" (the encoder's _unarchived_content_sources: a TIFF
    whose content it said it does not carry, round 124; the decoder's for a
    group, round 129)."""
    rules = _REPORTED.get(route, {})
    # N-5 of round 124's check: only what the encoder NAMED in its "Not
    # carried" line (_unarchived_content_keys: (group, key), "*" = the
    # group) -- another loss on the same TIFF stays unexpected. The decoder
    # names the page too (round 129): (page, group, key).
    carried_not = ((_script_get(g, "_unarchived_content_keys") or {}).get(
        os.path.normcase(str(src)), set()) if src is not None else set())
    # _origin_unread_of's test, read through _script_get: the decoder has no
    # _ORIGIN_UNREAD (it writes no origin).
    origin_unread = (src is not None and os.path.normcase(os.path.abspath(str(src)))
                     in (_script_get(g, "_ORIGIN_UNREAD") or ()))
    old_exiftool = _exiftool_below_minimum(g)
    by_name = (dst is not None and os.path.normcase(str(dst))
               in (_script_get(g, "_XMP_BY_NAME") or ()))
    exif_by_tag = (dst is not None and os.path.normcase(str(dst))
                   in (_script_get(g, "_EXIF_BY_TAG") or ()))
    reported, unexpected = [], []
    source_exif_unread = any(gr == "EXIF" and str(k) == "source" and kd == "unread"
                             for _p, gr, k, kd, _d in diffs)
    for page, group, key, kind, detail in diffs:
        # Every rule that names the difference is asked, the exact key first:
        # a key with a rule of its own (D-12's mandatory tags) still falls
        # under its group's rule when that one's condition holds.
        found = [r for r in (rules.get((group, str(key))), rules.get((group, "*")),
                             rules.get(("XMP-*", "*")) if str(group).startswith("XMP-")
                             else None) if r is not None]
        ok, rule = False, None
        for rule in found:
            conds = rule[1] if isinstance(rule[1], tuple) else (rule[1],)
            ok = any(cond is None or {
                "if_lost": kind == "lost", "if_added": kind == "added",
                "if_unread": kind == "unread",
                "if_old_exiftool": old_exiftool and kind == "added",
                "if_xmp_by_name": by_name and kind in ("lost", "changed", "added"),
                "if_xmp_by_name_unread": by_name and kind == "unread",
                "if_later_page": bool(page),
                "if_over_box_limit": kind == "lost" and str(detail).startswith(_OVER_BOX_LIMIT),
                "if_source_exif_unread": kind == "unread" and source_exif_unread,
                "if_not_carried": kind in ("lost", "bytes") and bool(
                    {(group, str(key)), (group, "*"), (page, group, str(key))}
                    & carried_not),
                "if_exif_by_tag": exif_by_tag and kind in ("lost", "changed", "added"),
                "if_exif_by_tag_unread": exif_by_tag and kind == "unread",
                "if_origin_unread": origin_unread and kind == "lost",
                "if_note_unparsed": kind == "bytes" and _MN_NOTHING_READ in str(detail),
                "if_note_not_printim": kind == "bytes" and _MN_NOT_PRINTIM in str(detail),
                "if_icc_from_exif": kind == "changed" and _ICC_FROM_EXIF in str(detail),
            }.get(cond, False) for cond in conds)
            if ok:
                break
        if ok:
            reported.append((page, group, key, kind, rule[0]))
        else:
            unexpected.append((page, group, key, kind, detail))
    return reported, unexpected


def _diff_text(items, limit=4):
    """The first differences as one short phrase."""
    out = []
    for page, group, key, kind, detail in items[:limit]:
        where = f"page {page}: " if page else ""
        out.append(f"{where}{group} {_short_value(str(key), 40)} {kind}"
                   + (f" ({_short_value(str(detail), 80)})" if detail else ""))
    more = len(items) - limit
    return "; ".join(out) + (f" and {more} more" if more > 0 else "")


def _metadata_left_out(g, sources, dst, reported, label):
    """A reported verdict: one WARNING for the output, its sources held for
    every delete gate and in-place swap (_metadata_keep_reason), the output
    counted in the summary."""
    what = _diff_text([(p, gr, k, kd, why) for p, gr, k, kd, why in reported])
    g._METADATA_LEFT_OUT_FILES.add(os.path.normcase(str(dst)))
    for s in sources:
        g._METADATA_LEFT_OUT[os.path.normcase(os.path.abspath(str(s)))] = what
        # Round 126: on the list, with the output that left it out: class B
        # for what is picture (a page left out), A for the rest.
        if _script_get(g, "_NOT_PERFECT") is not None:
            _pics = [d for d in reported if _np_is_picture_diff(d)]
            _meta = [d for d in reported if not _np_is_picture_diff(d)]
            if _pics:
                _note_not_perfect(g, s, NP_PICTURE, _diff_text(_pics), output=dst,
                                  action="source kept")
            if _meta:
                _note_not_perfect(g, s, NP_METADATA, _diff_text(_meta), output=dst,
                                  action="source kept")
    _classes = ({NP_PICTURE} if any(_np_is_picture_diff(d) for d in reported) else set()) | (
        {NP_METADATA} if any(not _np_is_picture_diff(d) for d in reported) else set())
    if _moving(g) and _classes & _sending(g) and not any(
            _np_has_class(g, s, tuple(_NEVER_SEND)) for s in sources):
        # Round M2 (m4 of the M1 check): a run that moves this photo's
        # original says so; its WARNING, if the source stays, is the send's.
        g.logger.info(f"  >Metadata left out | {label} | {what} -- no gate deletes the "
                      f"source; --move-originals moves its original into the JXL's folder "
                      f"at the end of the run, once checked")
    else:
        g.logger.warning(f"  >Metadata left out | {label} | {what} -- the source is kept "
                         f"(neither deleted nor replaced)")
    return what


# M-3 of round 124's check (option A, the owner's call, 2026-12-10). An
# output a run did NOT write (a delete gate's existing output) that an older
# version wrote has its EXIF as that version's ExifTool copy (`-exif:all#`)
# left it, not as stored. What that copy changed WITHOUT changing a value is
# measured on real masters of v2.31.0 (E:\TESTE: 77 TIFFs, 91 masters, 70
# JPEGs, 10 PNGs, ExifTool 13.59) and listed here, each with its reason; it
# passes silently on such an output (_metadata_check(existing=True)), and on
# that output only: the same difference on an output this run writes, or
# one an as-stored version wrote, is what it always was. Any other
# difference, and every real loss (a later page's EXIF the old decoder never
# wrote, an XMP namespace moved, a profile turned into an enum, a PNG chunk,
# a thumbnail page without its record), still keeps the source.
# The first version that writes the EXIF AS STORED on each route (the
# encoder round 118, the decoder 119, the recompressor 120, the transcoder
# 121): an output whose own History entry names an older one is "legacy".
_EXIF_AS_STORED_SINCE = {"tiff->jxl": "2.31.1-dev19", "jxl->tiff": "2.31.1-dev20",
                         "jxl->jxl": "2.31.1-dev21", "jpeg->jxl": "2.31.1-dev22",
                         "png->jxl": "2.31.1-dev22", "jxl->jpeg": "2.31.1-dev22",
                         "jxl->png": "2.31.1-dev22"}
# The detail's last words of a difference that is one of those
# normalisations (_old_copy_same_value); dropped only on a legacy output.
_OLD_COPY_MARK = "(as an older version's ExifTool copy wrote it)"
# ExifTool's mandatory EXIF tags and the value it writes for each
# (WriteExif.pl %mandatory, 13.59): an older copy ADDED them to every
# output that lacked them (measured: 531 on 70 of 77 masters, 37121 and
# 40961 on 50, 36864 on 6, GPS 0 on 4 JPEGs). Only at that exact value.
_EXIFTOOL_MANDATORY_VALUES = {("IFD0", 531): (3, (1,)), ("ExifIFD", 36864): (7, b"0232"),
                              ("ExifIFD", 37121): (7, b"\x01\x02\x03\x00"),
                              ("ExifIFD", 40961): (3, (0xFFFF,)),
                              ("GPS", 0): (1, (2, 3, 0, 0)), ("Interop", 2): (7, b"0100")}
# jxl->tiff: the resolution tifffile writes on a TIFF page whose master has
# none (measured: 296 on 5 of 91 TIFFs, 282/283 on 2), and the
# YCbCrPositioning ExifTool added to the master and never wrote into a TIFF
# (531 lost on 77 of 91).
_OLD_DECODE_ADDED = {("IFD0", 282): (5, ((1, 1),)), ("IFD0", 283): (5, ((1, 1),)),
                     ("IFD0", 296): (3, (1,))}
_OLD_DECODE_LOST = {("IFD0", 531): (3, (1,))}
# A rational ExifTool rewrote from its number: Rationalize() (Writer.pl)
# stops at a relative error under 1e-8, from a value read to 10 digits.
_OLD_COPY_RATIONAL_TOLERANCE = 2e-8
# GPSLatitude/GPSLongitude: degrees and decimal minutes came back as
# degrees, minutes and seconds of the same angle (measured on 9 JPEGs and 4
# masters: 35/1 230895960/10000000 0/1 -> 35/1 23/1 13262/2467).
_GPS_ANGLE_CODES = (2, 4)
_GPS_SECONDS_TOLERANCE = 1e-6
# GPSProcessingMethod without a character code header came back with the
# ASCII one before the same text (measured on 2 JPEGs: "GPS").
_GPS_TEXT_CODES = (27,)
# UserComment's character code headers: a blank comment after one (or with
# none) came back as the ASCII header alone (measured on 8 JPEGs).
_USER_COMMENT_BLANK_HEADERS = (b"ASCII\x00\x00\x00", b"\x00" * 8)


def _raw_value_numbers(typ, value, bo):
    """A numeric tag's values (a rational as (num, den)), or None."""
    if value is None:
        return None
    v = bytes(value)
    if typ in (5, 10):
        n = len(v) // 8
        vals = struct.unpack(bo + ("I" if typ == 5 else "i") * (2 * n), v[:8 * n])
        return tuple((vals[i], vals[i + 1]) for i in range(0, 2 * n, 2))
    if typ in (1, 3, 4, 6, 8, 9):
        size = _RAW_TIFF_TYPE_SIZES[typ]
        return tuple(struct.unpack(bo + _RAW_TIFF_STRUCT[typ] * (len(v) // size),
                                   v[:len(v) // size * size]))
    return None


def _raw_is(tag, bo, want):
    """The tag holds exactly `want` ((type, numbers or bytes))."""
    typ, val = want
    if tag is None or tag.type != typ or tag.value is None:
        return False
    if isinstance(val, bytes):
        return bytes(tag.value) == val
    return _raw_value_numbers(tag.type, tag.value, bo) == val


def _same_rational(x, y):
    (na, da), (nb, db) = x, y
    if not da or not db:
        return (na, da) == (nb, db)
    va, vb = na / da, nb / db
    return va == vb or abs(va - vb) <= _OLD_COPY_RATIONAL_TOLERANCE * max(abs(va), abs(vb))


def _old_copy_same_value(route, name, code, kind, a, abo, b, bbo):
    """True when this raw EXIF difference is one an older version's
    ExifTool copy made without changing a value (the measured list above):
    a mandatory tag added at ExifTool's value, a rational rewritten to the
    same number, a SHORT for a LONG of the same value, an ASCII text without
    its trailing spaces or NULs, a blank UserComment as its header alone,
    CFAPattern's two SHORTs in the other byte order; on jxl->tiff,
    tifffile's 1/1 resolution and the mandatory 531 the TIFF never got.
    Pure."""
    key = (name, code)
    if kind == "added":
        return (_raw_is(b, bbo, _EXIFTOOL_MANDATORY_VALUES[key])
                if key in _EXIFTOOL_MANDATORY_VALUES else
                route == "jxl->tiff" and key in _OLD_DECODE_ADDED
                and _raw_is(b, bbo, _OLD_DECODE_ADDED[key]))
    if kind == "lost":
        return (route == "jxl->tiff" and key in _OLD_DECODE_LOST
                and _raw_is(a, abo, _OLD_DECODE_LOST[key]))
    if kind != "changed" or a is None or b is None or a.value is None or b.value is None:
        return False
    va, vb = bytes(a.value), bytes(b.value)
    if a.type in (3, 4) and b.type in (3, 4):
        na, nb = _raw_value_numbers(a.type, va, abo), _raw_value_numbers(b.type, vb, bbo)
        return na is not None and na == nb
    if a.type == b.type and a.type in (5, 10):
        na, nb = _raw_value_numbers(a.type, va, abo), _raw_value_numbers(b.type, vb, bbo)
        if (na is not None and nb is not None and len(na) == len(nb) and len(na) > 0
                and all(map(_same_rational, na, nb))):
            return True
        if name == "GPS" and code in _GPS_ANGLE_CODES and a.type == 5 and na and nb \
                and len(na) == len(nb) == 3 and all(d for _n, d in na + nb):
            # In seconds of arc: ExifTool's rational is within 1e-8 of a
            # seconds value under 60, so 1e-6 s (0.03 mm) is that rounding.
            sec = [sum(n / d * f for (n, d), f in zip(v, (3600, 60, 1))) for v in (na, nb)]
            return abs(sec[0] - sec[1]) <= _GPS_SECONDS_TOLERANCE
        return False
    if a.type == 2 and b.type == 2:
        return va.rstrip(b" \x00") == vb.rstrip(b" \x00")
    if name == "GPS" and code in _GPS_TEXT_CODES and a.type == 7 and b.type == 7 \
            and va[:8] not in _USER_COMMENT_BLANK_HEADERS + (b"UNICODE\x00", b"JIS\x00\x00\x00\x00\x00"):
        return vb == _USER_COMMENT_BLANK_HEADERS[0] + va
    if key == ("ExifIFD", 37510) and a.type == 7 and b.type == 7:
        body = va[8:] if va[:8] in _USER_COMMENT_BLANK_HEADERS else va
        return vb == _USER_COMMENT_BLANK_HEADERS[0] and not body.strip(b" \x00")
    if key == ("ExifIFD", 41730) and a.type == 7 and b.type == 7 and len(va) == len(vb) \
            and len(va) > 4 and va[4:] == vb[4:]:
        for oa in "<>":
            dims = struct.unpack(oa + "HH", va[:4])
            if dims[0] * dims[1] == len(va) - 4 and max(dims) <= 16 and any(
                    struct.unpack(ob + "HH", vb[:4]) == dims for ob in "<>"):
                return True
    return False


def _toolkit_version_key(text):
    """(major, minor, patch, stage, n) of "2.31.0", "2.31.1-dev19",
    "2.30.1-rc2", "3.0.0-beta1" ("2.22.0_beta1" until v2.30.0); stage
    dev < beta < rc < the release.
    None for anything else."""
    m = re.match(r"^v?(\d+)\.(\d+)\.(\d+)(?:(-dev|[_-]beta|-rc)(\d+))?$", (text or "").strip())
    if not m:
        return None
    stage = {"-dev": 0, "_beta": 1, "-beta": 1, "-rc": 2}.get(m.group(4), 3)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), stage, int(m.group(5) or 0))


def _output_writer_version(g, path):
    """The toolkit version that wrote `path`: its xmpMM:History's last
    entry of this toolkit (ExifTool's reading), or None (no such entry, a
    reading that fails: then nothing passes as an old copy's)."""
    try:
        side = _exiftool_readings(g, [[str(path)]])[0]
        reading = list(side.values())[0] if side else {}
    except Exception:
        return None
    hist = reading.get("XMP-xmpMM:History")
    hist = hist if isinstance(hist, list) else [hist] if isinstance(hist, dict) else []
    prefix = str(g.TOOLKIT_NAME) + " "
    for entry in reversed(hist):
        agent = str(entry.get("SoftwareAgent", "")) if isinstance(entry, dict) else ""
        if agent.startswith(prefix):
            return agent[len(prefix):].split(" ", 1)[0]
    return None


def _written_before_as_stored(g, dst, route):
    """True when `dst` was written by a version older than the first that
    writes the EXIF as stored on `route` (_EXIF_AS_STORED_SINCE)."""
    since = _toolkit_version_key(_EXIF_AS_STORED_SINCE.get(route))
    got = _toolkit_version_key(_output_writer_version(g, dst))
    return since is not None and got is not None and got < since


# Round 124: an output a run did NOT write (a delete gate's skipped output,
# _metadata_judge) is judged on what it holds of its source's metadata, not
# on the toolkit's own marks: its provenance (jxlphoto-src names the path it
# was written from: a renamed folder is the provenance check's to accept,
# --provenance content, the adopt stamp) and the marks an older version did
# not write yet (codesum since 2.31.1-dev16, origin since 2.10.0, depth).
# The test: the same tokens lost on an output the run writes are unexpected.
_EXISTING_OUTPUT_TOKENS = {("tokens", "jxlphoto-src"): ("changed", "lost"),
                           ("tokens", "jxlphoto-srcsum"): ("changed", "lost"),
                           ("tokens", "jxlphoto-codesum"): ("lost",),
                           ("tokens", "jxlphoto-origin"): ("lost",),
                           ("tokens", "jxlphoto-depth"): ("lost",)}


def _metadata_check(g, src, dst, route, pairs=None, name=None, existing=False):
    """Compare `src` with `dst` (or each (src, dst, src_page, dst_page) of
    `pairs`) with _metadata_diff: ONE INFO line "metadata check: N
    difference(s)" for the output, each difference at DEBUG. Round 124
    (D-5), when the route is enforced (_METADATA_ENFORCE): a difference
    _REPORTED names holds the sources (_metadata_left_out), any other --
    and a check that cannot run -- raises _MetadataMismatch, the file's
    error. `existing`: an output this run did not write
    (_EXISTING_OUTPUT_TOKENS are not its differences). Returns the
    differences."""
    label = name or Path(dst).name
    diffs = []
    try:
        for s, d, sp, dp in (pairs or [(src, dst, 0, 0)]):
            for diff in _metadata_diff(g, s, d, route, sp, dp):
                if existing and diff[2] in _EXISTING_OUTPUT_TOKENS.get(
                        (diff[0], str(diff[1])), ()):
                    continue
                diffs.append((dp,) + tuple(diff))
    except Exception as e:
        g.logger.info(f"  >metadata check: could not run ({type(e).__name__}: "
                      f"{_short_value(str(e), 120)}) ({route}) | {label}")
        if _METADATA_ENFORCE.get(route, True):
            g._METADATA_UNEXPECTED_FILES.add(os.path.normcase(str(dst)))
            raise _MetadataMismatch(f"the metadata check could not run ({type(e).__name__}: "
                                    f"{_short_value(str(e), 160)}) ({route})") from e
        return [("check", "run", "unread", str(e))]
    if existing and any(str(d[4]).endswith(_OLD_COPY_MARK) for d in diffs) \
            and _written_before_as_stored(g, dst, route):
        # M-3 of round 124's check: what an older version's ExifTool copy
        # changed without changing a value passes on the output it wrote.
        old = [d for d in diffs if str(d[4]).endswith(_OLD_COPY_MARK)]
        diffs = [d for d in diffs if not str(d[4]).endswith(_OLD_COPY_MARK)]
        g.logger.debug(f"  >metadata check: {len(old)} difference(s) an older version's "
                       f"ExifTool copy made without changing a value, passed | {label}")
    g.logger.info(f"  >metadata check: {len(diffs)} difference(s) ({route}) | {label}")
    for page, group, key, kind, detail in diffs:
        where = f"page {page} " if page else ""
        g.logger.debug(f"  >metadata {where}{kind}: {group} {key}"
                       + (f": {detail}" if detail else ""))
    if diffs and _METADATA_ENFORCE.get(route, True):
        reported, unexpected = _metadata_verdicts(g, route, diffs, dst, src=src)
        if unexpected:
            g._METADATA_UNEXPECTED_FILES.add(os.path.normcase(str(dst)))
            raise _MetadataMismatch(
                f"metadata check: {len(unexpected)} unexpected difference(s) from the "
                f"source ({route}): {_diff_text(unexpected)}")
        if reported:
            sources = [src] + [p[0] for p in (pairs or ())]
            _metadata_left_out(g, sources, dst, reported, label)
    return [d[1:] for d in diffs]


def _metadata_judge(g, src, dst, route, pairs=None, name=None):
    """The verdict on an output this run did NOT write (a delete gate's
    skipped output): None when it carries its source's metadata (or the
    route is not enforced), else (kind, text), kind "left out" or
    "unexpected" -- never raises (a check that cannot run is "unexpected").
    The output is counted in the summary like one this run wrote."""
    label = name or Path(dst).name
    if not _METADATA_ENFORCE.get(route, True):
        return None
    try:
        _metadata_check(g, src, dst, route, pairs=pairs, name=label, existing=True)
    except _MetadataMismatch as e:
        return "unexpected", str(e)
    except Exception as e:                       # never the gate's crash
        g._METADATA_UNEXPECTED_FILES.add(os.path.normcase(str(dst)))
        return "unexpected", f"the metadata check could not run ({type(e).__name__}: {e})"
    what = _metadata_keep_reason(g, src)
    return ("left out", what) if what else None


def _metadata_keep_reason(g, *paths):
    """Why a source must be kept because its output left metadata out (a
    reported verdict, _metadata_left_out), or None."""
    seen = _script_get(g, "_METADATA_LEFT_OUT") or {}
    for p in paths:
        if p is None:
            continue
        what = seen.get(os.path.normcase(os.path.abspath(str(p))))
        if what:
            return what
    return None


def _log_metadata_summary(g) -> None:
    """The run's summary line of the metadata verdicts (round 124): said
    only when a file had something left out or an unexpected difference.
    WARNING, never ERROR (each failure logged its own ERROR line)."""
    left = _script_get(g, "_METADATA_LEFT_OUT_FILES") or ()
    bad = _script_get(g, "_METADATA_UNEXPECTED_FILES") or ()
    if left or bad:
        g.logger.warning(f"Metadata: {len(left)} file(s) with something left out, "
                         f"{len(bad)} with an unexpected difference")


def _metadata_summary_keys(g) -> dict:
    """The two ##JXLSUM## keys of the metadata verdicts (round 124)."""
    return {"metadata_left_out": len(_script_get(g, "_METADATA_LEFT_OUT_FILES") or ()),
            "metadata_unexpected": len(_script_get(g, "_METADATA_UNEXPECTED_FILES") or ())}


# === Serve mode (--serve) ===
#
# photo-backup converts its photos one call at a time; each call paid Python's
# start, the imports, the tool probes and a log file of its own (0.47 s of a
# JPEG's 0.39 s of work, measured 2026-11-19). A serve process starts once and
# runs one job per line it reads, each exactly like a single call: main() with
# sys.argv set to the job's input, its output and the serve line's options.
# The protocol, one JSON object per line, ASCII:
#   -> {"serve": 1, "version": "<TOOLKIT_VERSION>", "script": "<name>.py"}
#   <- {"id": "...", "input": "<path>", "output": "<folder>"}      (one per job)
#   -> {"id": ..., "exit": N, "outputs": [names new in the folder], "error": ""}
#   -> {"end": true, "jobs": N, "failed": M}                       (at EOF)
# Plan 261119 part A with the Fable review's amendments; plan 261121, phase 2.

_SERVE_PROTOCOL = 1
# Options a serve process refuses (by their parsed value, so every spelling
# argparse accepts is caught): a serve process never deletes, never asks and
# never runs a maintenance mode. Each script adds its own (_SERVE_REFUSED).
_SERVE_REFUSED_ALWAYS = ("delete_source", "delete_skipped", "delete_confirm_off",
                         "clean_staging", "serve")
_SERVE_ERROR_MAX = 1000


class _JobErrors(logging.Handler):
    """Keeps the FIRST ERROR-level messages a job logged (its answer's
    `error`): the first one names the cause, and photo-backup reads the first
    two of a single call's output (the JP-20 round-trip failure is one)."""

    def __init__(self, keep=2):
        super().__init__(level=logging.ERROR)
        self.keep = keep
        self.messages = []

    def emit(self, record):
        if len(self.messages) < self.keep:
            try:
                self.messages.append(record.getMessage())
            except Exception:
                pass


class _PrintedErrors:
    """What a job PRINTS (sys.stdout while main() runs) in a serve process:
    the first `keep` lines that start with "ERROR" (A-120), nothing else —
    the memory it holds stays small. The transcoder refuses some command
    lines with print("ERROR: ...") (some before its logger exists), and in a
    serve process stdout is NUL: the answer said "see the log" and the log
    did not have the cause. Never the logger's lines: its console handler
    was made before (with the stream of that moment)."""

    encoding = "utf-8"
    errors = "replace"

    def __init__(self, keep=2):
        self.keep = keep
        self.lines = []
        self._part = ""

    def write(self, s):
        if len(self.lines) >= self.keep:
            return len(s) if isinstance(s, str) else 0
        text = self._part + (s if isinstance(s, str) else str(s))
        *whole, self._part = text.split("\n")
        if len(self._part) > 4096:          # no line end in sight: kept short
            self._part = self._part[:4096]
        for ln in whole:
            self._take(ln)
        return len(s) if isinstance(s, str) else 0

    def _take(self, ln):
        ln = ln.strip()
        if ln.startswith("ERROR") and len(self.lines) < self.keep:
            self.lines.append(ln)

    def flush(self):
        pass

    def done(self):
        """The last line printed without a line end."""
        if self._part:
            self._take(self._part)
            self._part = ""

    def isatty(self):
        return False

    def writable(self):
        return True


# At most this many lines a job printed on stderr are copied into the log.
_SERVE_STDERR_LINES = 50


def _serve_line(obj) -> str:
    return json.dumps(obj, ensure_ascii=True) + "\n"


def _serve_one_line(text) -> str:
    return " | ".join(ln.strip() for ln in str(text).splitlines()
                      if ln.strip())[:_SERVE_ERROR_MAX]


def _serve_refusal(g, options):
    """Why a serve process cannot run with these options, or None. Asked of
    the script's own parser and of its EFFECTIVE settings: DELETE_SOURCE =
    True edited at the top of the script deletes with no flag at all."""
    for tok in options:
        if tok in ("-h", "--help", "--version") or tok.startswith(("--help=", "--version=")):
            return f"{tok} (not a run)"
    parser = g.build_parser()
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err):
            ns = parser.parse_args(["<input>", "<output>"] + list(options))
    except SystemExit:
        last = [ln for ln in err.getvalue().strip().splitlines() if ln.strip()]
        return "these options: " + (last[-1].split("error: ", 1)[-1] if last else "invalid")
    # Round M1: named first, whatever else the job asks (a serve process never
    # deletes a source, so it never moves an original).
    if getattr(ns, "move_originals", False):
        return "--move-originals (a serve process never deletes a source)"
    refused = tuple(_SERVE_REFUSED_ALWAYS) + tuple(_script_get(g, "_SERVE_REFUSED", ()))
    for dest in refused:
        if getattr(ns, dest, None) not in (None, False):
            return "--" + dest.replace("_", "-")
    if getattr(ns, "provenance", None) == "adopt":
        return "--provenance adopt (it rewrites existing outputs)"
    # Round 127: a serve process sends no original (_serve_send_refusal).
    _why = _serve_send_refusal(ns, g)
    if _why:
        return _why
    # A script adds its own settings (_SERVE_REFUSED_SETTINGS: the
    # transcoder's AUTO_REPAIR_JBRD, the owner's decision #14).
    for name in (("DELETE_SOURCE", "DELETE_SKIPPED")
                 + tuple(_script_get(g, "_SERVE_REFUSED_SETTINGS", ()))):
        if _script_get(g, name):
            return f"{name} = True (the script's setting)"
    # The temp folder is the process's: every job would be refused for it.
    # A TMP of 261 characters or more would hang its first program (#689).
    why = _percent_temp_problem(_script_get(g, "TEMP_DIR")) or _long_temp_problem()
    return f"cannot start: {why}" if why else None


def _serve_put_self_in_job() -> bool:
    """Put this process in a kill-on-close Job Object of its own: however it
    ends (its caller killed it, a crash), its children — cjxl, djxl, magick,
    the kept-open ExifTools — end with it. False when it cannot."""
    job = _kill_on_close_job()
    if job is None:
        return False
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        return bool(k32.AssignProcessToJobObject(job, k32.GetCurrentProcess()))
    except Exception:
        return False


def _serve_job(g, main, raw, options, log_file):
    """(answer dict, fatal) of one job line. `fatal`: main() raised what a
    single call would have died of — the process stops after answering,
    whatever it left half done is not carried into the next job."""
    try:
        # utf-8-sig: PowerShell's Out-File and Set-Content start a file with a BOM.
        job = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError, RecursionError) as e:
        return {"id": None, "exit": 2, "outputs": [],
                "error": _serve_one_line(f"bad job: not JSON ({e})")}, False
    jid = job.get("id") if isinstance(job, dict) and isinstance(job.get("id"), str) else None
    if not isinstance(job, dict) or set(job) != {"id", "input", "output"} or not all(
            isinstance(job[k], str) for k in job):
        return {"id": jid, "exit": 2, "outputs": [],
                "error": "bad job: a JSON object with exactly the strings id, input, output"}, False
    # Absolute paths only: an empty string is the serve process's working
    # folder, which nobody chose ("" "" converted every JPEG found there).
    for key in ("input", "output"):
        if not job[key] or not Path(job[key]).is_absolute():
            return {"id": jid, "exit": 2, "outputs": [],
                    "error": f"bad job: {key} must be an absolute path"}, False
    inp, out = Path(job["input"]), Path(job["output"])
    if not inp.exists():
        return {"id": jid, "exit": 2, "outputs": [], "error": f"bad job: no input {inp}"}, False
    if not out.is_dir():
        return {"id": jid, "exit": 2, "outputs": [],
                "error": f"bad job: no output folder {out}"}, False
    try:
        before = set(os.listdir(out))
    except OSError as e:
        return {"id": jid, "exit": 2, "outputs": [], "error": f"bad job: {e}"}, False
    # What one run keeps about the files it saw (keyed by path, size and
    # date) starts empty for each job: a file rewritten between two jobs with
    # the same size and date must be read again.
    for name in _script_get(g, "_SERVE_FILE_CACHES", ()):
        obj = _script_get(g, name)
        if hasattr(obj, "cache_clear"):
            obj.cache_clear()
        elif hasattr(obj, "clear"):
            obj.clear()
    # The disk-full abort a job before latched is not this job's: a job that
    # returns early (no file to convert) was answered exit 2 after one.
    reset = _script_get(g, "_reset_abort")
    if callable(reset):
        reset()
    errors = _JobErrors()
    g.logger.addHandler(errors)
    g.logger.info(f"serve job {jid}: {inp} -> {out}")
    saved_argv = sys.argv
    sys.argv = [str(_script_get(g, "__file__")), str(inp), str(out), *options]
    # What the job prints on stderr (argparse's usage and error from a check
    # main() makes itself, tifffile's warnings through logging.lastResort, any
    # thread) is caught: it goes into the log and the answer, never to the
    # caller's stderr, which may be a pipe nobody reads (one usage text per
    # job filled it: the process stopped after 1 answer of 40).
    caught = io.StringIO()
    # And what it PRINTS with an "ERROR" (A-120): the transcoder's refusals of
    # a command line are print()s, which went to NUL.
    printed = _PrintedErrors()
    code, text, fatal = 0, "", False
    try:
        with contextlib.redirect_stderr(caught), contextlib.redirect_stdout(printed):
            main()
    except SystemExit as e:
        if e.code is None:
            code = 0
        elif isinstance(e.code, int):
            code = e.code
        else:
            code, text = 1, str(e.code)
    except KeyboardInterrupt:
        raise
    except Exception as e:
        code, text, fatal = 2, f"{type(e).__name__}: {e}", True
        g.logger.exception(f"serve job {jid}: unexpected error")
    finally:
        sys.argv = saved_argv
        g.logger.removeHandler(errors)
    printed.done()
    for ln in printed.lines:
        g.logger.warning(f"serve job {jid}: it printed: {ln}")
    said = [ln.rstrip() for ln in caught.getvalue().splitlines() if ln.strip()]
    if said:
        g.logger.warning(f"serve job {jid}: it printed on stderr:")
        if len(said) > _SERVE_STDERR_LINES:
            g.logger.warning(f"  ({len(said) - _SERVE_STDERR_LINES} earlier line(s) left out)")
        for ln in said[-_SERVE_STDERR_LINES:]:
            g.logger.warning(f"  {ln}")
    g.logger.info(f"serve job {jid}: exit {code}")
    try:
        # Never a leftover temp (rc8, Fable's C5: a killed ExifTool's
        # "<temp>_exiftool_tmp" was answered as an output of the job).
        outputs = sorted(n for n in set(os.listdir(out)) - before
                         if not g._ORPHAN_TEMP_RE.match(n))
    except OSError:
        outputs = []
    error = "" if code == 0 else _serve_one_line(
        text or " | ".join(errors.messages) or " | ".join(printed.lines)
        or (said[-1].strip() if said else "") or f"see the log: {log_file}")
    # Round 126: the job's list of imperfect outputs (main()'s
    # emit_summary_json made it; [] when the job ended before that). Extra
    # keys of an answer are free (JP-23): photo-backup reads id, exit, error.
    with _NOT_PERFECT_LOCK:
        not_perfect = [dict(e) for e in (_script_get(g, "_NOT_PERFECT_LAST") or [])]
    return {"id": jid, "exit": code, "outputs": outputs, "error": error,
            "not_perfect": not_perfect[:_NP_JSON_MAX]}, fatal


def _serve(g, main, argv) -> int:
    """--serve (see the section header): the script's `__main__` calls this
    instead of main() when its command line has --serve. Returns the
    process's exit code: 0 after the end line, 2 for a refused command line,
    a lost channel or a job that raised, 130 for Ctrl+C."""
    # A refusal below may name a folder in Japanese: stderr in UTF-8, as a
    # single call's argparse error has it (on a pipe it came out as \uXXXX,
    # the review of rc4). The answers go to their own ASCII channel.
    _utf8_console()
    if list(argv).count("--serve") != 1:
        sys.stderr.write("--serve: give it once\n")
        return 2
    options = [a for a in argv if a != "--serve"]
    why = _serve_refusal(g, options)
    if why and why.startswith("cannot start: "):
        sys.stderr.write(f"--serve {why}\n")
        return 2
    if why:
        sys.stderr.write(f"--serve refuses {why}: a serve process never deletes, never asks "
                         f"and never runs a maintenance mode\n")
        return 2
    why = _use_chosen_programs(Path(g.__file__).resolve().parent, g.__file__)
    if why:
        sys.stderr.write(f"--serve cannot start: {why}\n")
        return 2
    # stdin and stdout become the job and answer channels; file descriptors 0
    # and 1 then point at NUL, so nothing a run prints (progress, a summary
    # line) can reach the answers or fill a pipe nobody reads — the log file
    # has every line. stderr keeps only what Python prints when it dies.
    try:
        jobs = os.fdopen(os.dup(0), "rb")
        results = os.fdopen(os.dup(1), "w", encoding="ascii", newline="\n")
        null = os.open(os.devnull, os.O_RDWR)
        os.dup2(null, 0)
        os.dup2(null, 1)
        os.close(null)
        sys.stdin = open(os.devnull, "r", encoding="utf-8")
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    except OSError as e:
        sys.stderr.write(f"--serve: cannot take over stdin/stdout: {e}\n")
        return 2
    in_job = _serve_put_self_in_job() if os.name == "nt" else None
    g._SERVE_LOG = None
    log_file = g.setup_logger()
    g._SERVE_LOG = log_file
    g.logger.info(f"serve mode: one job per line on stdin, options {options}")
    if in_job is False:
        g.logger.warning("serve mode: this process could not be put in a Job Object of its "
                         "own (already in one that refuses it?): if it is killed, a cjxl, "
                         "djxl or ExifTool it started may outlive it")
    try:
        results.write(_serve_line({"serve": _SERVE_PROTOCOL, "version": g.TOOLKIT_VERSION,
                                   "script": Path(_script_get(g, "__file__")).name}))
        results.flush()
    except OSError:
        return 2
    answered = failed = 0
    in_a_job = False
    try:
        for raw in jobs:
            raw = raw.strip()
            if not raw:
                continue
            in_a_job = True
            result, fatal = _serve_job(g, main, raw, options, log_file)
            in_a_job = False
            answered += 1
            failed += result["exit"] != 0
            try:
                results.write(_serve_line(result))
                results.flush()
            except OSError:
                return 2
            if fatal:
                return 2
        results.write(_serve_line({"end": True, "jobs": answered, "failed": failed}))
        results.flush()
        return 0
    except KeyboardInterrupt:
        # A-150: a line in the log, idle or in a job's planning (a job the
        # #702 handler finished said it already).
        return _interrupted_exit(g, "outside the conversion (planning or the end-of-run steps)" if in_a_job
                                 else "while waiting for the next job")
    except OSError:
        return 2

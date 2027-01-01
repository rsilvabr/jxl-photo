"""Pixels: reading a photo and turning it into what the screen shows.

The original and the result go through exactly the same steps (`Shown`), so
whatever differs on the screen was done by the compression.
"""
import logging
import os
import re
import struct
import subprocess
import tempfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

import imagecodecs
import tifffile

from .colours import icc_name, of_icc, of_picture, says_copy, says_png

logging.getLogger("tifffile").setLevel(logging.CRITICAL)      # a damaged file is said on the page

TILE = 256
THREADS = max(2, min(8, (os.cpu_count() or 4) // 2))
_pool = ThreadPoolExecutor(THREADS, thread_name_prefix="px")
_SRGB = imagecodecs.cms_profile("srgb")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

TIFF_EXT = {".tif", ".tiff"}
JXL_EXT = {".jxl"}
JPEG_EXT = {".jpg", ".jpeg", ".jpe", ".jfif"}
PNG_EXT = {".png"}


class Unsupported(Exception):
    """A photo the window cannot show; the text is a key of web/strings."""


def kind_of(path) -> str:
    e = os.path.splitext(str(path))[1].lower()
    if e in TIFF_EXT:
        return "tiff"
    if e in JXL_EXT:
        return "jxl"
    if e in JPEG_EXT:
        return "jpeg"
    if e in PNG_EXT:
        return "png"
    return ""


def _strips(h, n=None, step=8):
    n = n or THREADS * 2
    size = max(step, -(-h // n) // step * step + step)
    return [(y, min(h, y + size)) for y in range(0, h, size)]


# --- reading -----------------------------------------------------------------

class Pixels:
    """One decoded photo: 8 or 16-bit samples, (h, w) or (h, w, 3), with the
    profile that gives them a meaning."""

    def __init__(self, a, icc, orientation=1, profile_name=""):
        self.a, self.icc, self.orientation = a, icc, orientation
        self.profile_name = profile_name or icc_name(icc)

    @property
    def bits(self):
        return self.a.dtype.itemsize * 8


def tiff_facts(path) -> dict:
    """Size, depth and what matters for the engine, from the header only."""
    with tifffile.TiffFile(path) as t:
        p = t.pages[0]
        photometric = int(p.photometric)
        spp = int(p.samplesperpixel)
        bits = p.bitspersample if isinstance(p.bitspersample, int) else int(p.bitspersample[0])
        ok = (photometric in (0, 1, 2) and bits in (8, 16) and spp in (1, 2, 3, 4)
              and (p.dtype is not None and p.dtype.kind == "u"))
        o, icc = p.tags.get(274), p.tags.get(34675)
        return {"w": int(p.imagewidth), "h": int(p.imagelength), "bits": bits,
                "ok": bool(ok), "orientation": int(o.value) if o else 1,
                "colour": of_icc(bytes(icc.value) if icc is not None and icc.value else None)[0], "grey": photometric in (0, 1),
                "decoded": (x := p.tags.get(700)) is not None and b"jxlphoto-src:" in bytes(x.value)}      # (the decoder's mark in all it writes)


def read_tiff(path) -> Pixels:
    facts = tiff_facts(path)
    if not facts["ok"]:
        raise Unsupported("err.kind")
    with tifffile.TiffFile(path) as t:
        p = t.pages[0]
        a = p.asarray()
        if a.ndim == 3 and int(p.planarconfig) == 2:
            a = np.moveaxis(a, 0, -1)
        if int(p.photometric) == 0:
            a = np.iinfo(a.dtype).max - a
        tag = p.tags.get(34675)
        icc = bytes(tag.value) if tag is not None and tag.value else None
    return Pixels(_plain(a), icc, facts["orientation"])


def _plain(a):
    """Colour or grey samples only: an infrared or alpha channel is not shown."""
    if a.ndim == 3 and a.shape[2] in (1, 2):
        a = a[:, :, 0]
    elif a.ndim == 3 and a.shape[2] > 3:
        a = a[:, :, :3]
    if a.dtype.byteorder == ">" or not a.flags.c_contiguous:
        a = np.ascontiguousarray(a.astype(a.dtype.newbyteorder("=")))
    return a


def read_jpeg(path) -> Pixels:
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = None
    with Image.open(path) as im:
        icc = im.info.get("icc_profile")
        im = ImageOps.exif_transpose(im)
        if im.mode not in ("RGB", "L"):
            raise Unsupported("err.kind")
        return Pixels(np.array(im), icc)


def read_png(path, djxl="djxl", cjxl="cjxl") -> Pixels:
    """Through cjxl without loss, so the gamma and colour notes a PNG may carry
    are read the way they are when it is converted."""
    with tempfile.TemporaryDirectory(prefix="jxlgui_") as tmp:
        j = os.path.join(tmp, "a.jxl")
        r = subprocess.run([cjxl, str(path), j, "-d", "0", "--effort", "1", "--quiet"],
                           capture_output=True, creationflags=NO_WINDOW, stdin=subprocess.DEVNULL)
        if r.returncode:
            raise Unsupported("err.kind")
        return read_jxl(j, djxl)


def _codestream(path, n=64) -> bytes:
    """The first bytes of the image itself, wherever in the file it begins."""
    with open(path, "rb") as f:
        if f.read(2) == b"\xff\x0a":
            f.seek(0)
            return f.read(n)
        f.seek(0)
        if f.read(12) != b"\0\0\0\x0cJXL \r\n\x87\n":
            raise Unsupported("err.kind")
        while True:
            h = f.read(8)
            if len(h) < 8:
                raise Unsupported("err.kind")
            size, kind, used = int.from_bytes(h[:4], "big"), h[4:], 8
            if size == 1:
                size, used = int.from_bytes(f.read(8), "big"), 16
            if kind == b"jxlc":
                return f.read(n)
            if kind == b"jxlp":
                f.read(4)
                return f.read(n)
            if size < used:                         # 0: to the end of the file
                raise Unsupported("err.kind")
            f.seek(size - used, 1)


def jxl_facts(path) -> dict:
    """Width and height as they are shown, and the bits (0: not said here),
    from the header (ISO/IEC 18181-1). The pinned imagecodecs has no function
    for it, and starting a program per file would be slow."""
    data = _codestream(path)
    if data[:2] != b"\xff\x0a":
        raise Unsupported("err.kind")
    bits, pos = int.from_bytes(data, "little"), 16

    def take(k):
        nonlocal pos
        v = (bits >> pos) & ((1 << k) - 1)
        pos += k
        if pos > len(data) * 8:
            raise Unsupported("err.kind")
        return v

    small = take(1)
    side = lambda: (take(5) + 1) * 8 if small else take((9, 13, 18, 30)[take(2)]) + 1
    h = side()
    ratio = take(3)
    w = side() if ratio == 0 else h * (1, 12, 4, 3, 16, 5, 2)[ratio - 1] // (1, 10, 3, 2, 9, 4, 1)[ratio - 1]
    if take(1):                                     # everything is the default
        return {"w": w, "h": h, "bits": 8}
    if take(1):                                     # orientation, and three more things
        if take(3) + 1 >= 5:
            w, h = h, w
        if take(3):
            return {"w": w, "h": h, "bits": 0}
    floating, kind = take(1), take(2)
    depth = take(6) + 1 if kind == 3 else ((32, 16, 24) if floating else (8, 10, 12))[kind]
    return {"w": w, "h": h, "bits": depth}


def read_jxl(path, djxl="djxl", threads=0) -> Pixels:
    """Through djxl, with the profile djxl says its samples are in."""
    with tempfile.TemporaryDirectory(prefix="jxlgui_") as tmp:
        out, icc = os.path.join(tmp, "a.ppm"), os.path.join(tmp, "a.icc")
        cmd = [djxl, str(path), out, "--quiet", "--bits_per_sample", "16", "--icc_out", icc]
        if threads:
            cmd += ["--num_threads", str(threads)]
        r = subprocess.run(cmd, capture_output=True, creationflags=NO_WINDOW,
                           stdin=subprocess.DEVNULL)
        names = [n for n in (out, os.path.join(tmp, "a.pgm")) if os.path.exists(n)]
        if r.returncode or not names:
            raise RuntimeError((r.stderr or b"").decode("utf-8", "replace")[-300:].strip()
                               or "djxl failed")
        prof = Path(icc).read_bytes() if os.path.exists(icc) else None
        return Pixels(_as_profile(read_pnm(names[0]), prof), prof)


def _as_profile(a, icc):
    """A PPM holds a grey picture three times over; its profile is for one."""
    if a.ndim == 3 and icc and icc[16:20] == b"GRAY":
        a = np.ascontiguousarray(a[:, :, 0])
    return a


def read_fine(path, djxl="djxl", cjxl="cjxl") -> Pixels:
    """A JPEG or a JXL as the scripts decode it to make a copy: 16 bits, also
    where the file says 8. What libjxl makes of a JPEG lies between the 8-bit
    steps, and at a low distance a copy of it takes half the bytes, or less,
    that one of the rounded pixels does. The file is fed through stdin or
    stands in the passing folder: no name of the user's is on a command line."""
    with tempfile.TemporaryDirectory(prefix="jxlgui_") as tmp:
        jxl, icc = os.path.join(tmp, "a.jxl"), os.path.join(tmp, "a.icc")
        data = Path(path).read_bytes()
        if kind_of(path) == "jpeg":
            r = subprocess.run([cjxl, "-", jxl, "--lossless_jpeg=1", "--effort", "1", "--quiet"], input=data,
                               capture_output=True, creationflags=NO_WINDOW)
            if r.returncode or not os.path.exists(jxl):
                raise Unsupported("err.kind")
        else:
            Path(jxl).write_bytes(data)
        del data
        r = subprocess.run([djxl, jxl, "-", "--output_format=pfm", "--quiet", "--icc_out", icc], capture_output=True,
                           creationflags=NO_WINDOW, stdin=subprocess.DEVNULL)
        if r.returncode or not r.stdout:
            raise RuntimeError((r.stderr or b"").decode("utf-8", "replace")[-300:].strip() or "djxl failed")
        return Pixels(_pfm16(r.stdout), Path(icc).read_bytes() if os.path.exists(icc) else None)


def _pfm16(data):
    """Floats, the last row first, as 16-bit samples."""
    kind, size, scale = data[:80].split(b"\n", 3)[:3]
    w, h = map(int, size.split())
    at = len(kind) + len(size) + len(scale) + 3
    a = np.frombuffer(data, "<f4" if float(scale) < 0 else ">f4", offset=at)
    a = a.reshape((h, w, 3) if kind == b"PF" else (h, w))[::-1]
    out = np.empty(a.shape, np.uint16)

    def one(b):
        out[b[0]:b[1]] = np.round(np.clip(a[b[0]:b[1]].astype(np.float32), 0, 1) * 65535)
    list(_pool.map(one, _strips(h)))
    return out


def read_pnm(path):
    with open(path, "rb") as f:
        head, tokens = b"", []
        while len(tokens) < 4:
            line = f.readline()
            if not line:
                raise RuntimeError("bad PNM")
            head += line
            tokens += line.split(b"#")[0].split()
        w, h, mx = (int(x) for x in tokens[1:4])
        ch = 3 if tokens[0] == b"P6" else 1
        a = np.fromfile(f, dtype=">u2" if mx > 255 else np.uint8, count=w * h * ch)
    a = a.reshape((h, w, 3) if ch == 3 else (h, w))
    return a.astype(np.uint16) if mx > 255 else a


def read_result(path, like: Pixels) -> Pixels:
    """A JXL the encoder made from a TIFF. Its samples are the TIFF's own
    numbers again, so they mean what the TIFF's profile says (what the
    decoder script does when it puts the original profile back)."""
    a = imagecodecs.jpegxl_decode(Path(path).read_bytes(), numthreads=THREADS)
    a = _plain(np.asarray(a))
    if a.ndim == 3 and like.a.ndim == 2:
        a = np.ascontiguousarray(a[:, :, 0])
    if a.dtype == np.uint16 and like.a.dtype == np.uint8 and np.array_equal(a >> 8, a & 255):
        a = (a >> 8).astype(np.uint8)          # 8-bit values the scripts store as 16
    if a.shape != like.a.shape:
        raise RuntimeError(f"the result is {a.shape}, the photo {like.a.shape}")
    return Pixels(a, like.icc, like.orientation, like.profile_name)


def read_any(path, djxl="djxl", cjxl="cjxl") -> Pixels:
    k = kind_of(path)
    if k == "tiff":
        return read_tiff(path)
    if k == "jxl":
        return read_jxl(path, djxl)
    if k == "jpeg":
        return read_jpeg(path)
    if k == "png":
        return read_png(path, djxl, cjxl)
    raise Unsupported("err.kind")


IDAT = 1 << 30                                       # cjxl refuses a chunk of that size (jxl_photo_common.py: _PNG_IDAT_LIMIT)


def make_png(a, icc) -> bytes:
    """An uncompressed PNG with the profile in it: what the scripts hand to
    cjxl. Written here because zlib's level 0 is the quickest there is."""
    h, w = a.shape[:2]
    depth = a.dtype.itemsize * 8
    be = np.ascontiguousarray(a.astype(">u2") if depth == 16 else a)
    be = be.reshape(h, -1).view(np.uint8)
    raw = np.zeros((h, be.shape[1] + 1), np.uint8)
    raw[:, 1:] = be

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    out = [b"\x89PNG\r\n\x1a\n",
           chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, depth, 2 if a.ndim == 3 else 0, 0, 0, 0))]
    if icc:
        out.append(chunk(b"iCCP", b"icc\0\0" + zlib.compress(icc)))
    data, step = zlib.compress(raw.tobytes(), 0), IDAT // 4
    out += [chunk(b"IDAT", data)] if len(data) < IDAT else [chunk(b"IDAT", data[at:at + step]) for at in range(0, len(data), step)]
    out.append(chunk(b"IEND", b""))
    return b"".join(out)


# --- what the screen shows ----------------------------------------------------

def pages_of(path):
    """How many pages a TIFF has, 0 when that can't be read."""
    import tifffile
    try:
        with tifffile.TiffFile(str(path)) as t:
            return len(t.pages)
    except (OSError, ValueError, LookupError):       # (a TIFF that is none is a ValueError there)
        return 0


def orient(a, o):
    """Turn stored pixels the way the EXIF Orientation says."""
    if o == 2:
        a = a[:, ::-1]
    elif o == 3:
        a = a[::-1, ::-1]
    elif o == 4:
        a = a[::-1]
    elif o == 5:
        a = a.swapaxes(0, 1)
    elif o == 6:
        a = a.swapaxes(0, 1)[:, ::-1]
    elif o == 7:
        a = a.swapaxes(0, 1)[::-1, ::-1]
    elif o == 8:
        a = a.swapaxes(0, 1)[::-1]
    return a


def to_srgb16(px: Pixels):
    """16-bit sRGB, (h, w, 3): relative colorimetric, by littleCMS."""
    a = px.a
    if a.dtype == np.uint8:
        a = a.astype(np.uint16) * 257
    h = a.shape[0]
    out = np.empty(a.shape[:2] + (3,), np.uint16)
    icc = px.icc
    if icc and (icc[16:20] == b"GRAY") != (a.ndim == 2):
        icc = None                           # a profile of another colour model says nothing
    if icc is None:
        out[...] = a if a.ndim == 3 else a[:, :, None]
    else:
        def one(b):
            out[b[0]:b[1]] = imagecodecs.cms_transform(
                a[b[0]:b[1]], icc, _SRGB, outcolorspace="rgb", outdtype=np.uint16,
                intent=1)
        if a.shape[0] * a.shape[1] < 3 << 20:    # starting a conversion costs more than a small picture
            one((0, h))
        else:
            list(_pool.map(one, _strips(h)))
    return np.ascontiguousarray(orient(out, px.orientation))


def to8(s16):
    return ((s16.astype(np.uint32) * 255 + 32895) >> 16).astype(np.uint8)


class Shown:
    """An image ready for the screen: 8-bit sRGB in halving sizes, cut in
    tiles of TILE pixels. (x0, y0) is where it sits in the whole photo.
    s16: 16-bit sRGB, or the 8 bits it comes to. least: those are of this
    level already, and the larger ones are left out."""

    def __init__(self, s16, x0=0, y0=0, full=None, least=0):
        self.x0, self.y0 = x0, y0
        self.full_h, self.full_w = full or s16.shape[:2]
        h, w = s16.shape[:2]
        base = s16 if s16.dtype == np.uint8 else np.empty((h, w, 3), np.uint8)

        def one(b):
            base[b[0]:b[1]] = to8(s16[b[0]:b[1]])
        if base is not s16:
            list(_pool.map(one, _strips(h)))
        self.levels = [None] * least + [base]
        while max(self.full_w, self.full_h) >> (len(self.levels) - 1) > TILE and \
                min(self.levels[-1].shape[:2]) >= 2:
            self.levels.append(_half(self.levels[-1]))

    @property
    def nbytes(self):
        return sum(x.nbytes for x in self.levels if x is not None)

    def tile(self, l, tx, ty):
        """The tile's bytes padded to TILE x TILE, or None when this image
        does not cover it."""
        if l >= len(self.levels):
            return None
        fw, fh = -(-self.full_w >> l), -(-self.full_h >> l)
        x, y = tx * TILE, ty * TILE
        if x >= fw or y >= fh or tx < 0 or ty < 0:
            return None
        x -= self.x0 >> l
        y -= self.y0 >> l
        w, h = min(TILE, fw - tx * TILE), min(TILE, fh - ty * TILE)
        a = self.levels[l]
        # A last odd row or column may be missing after halving: repeat the edge.
        if x < 0 or y < 0 or x + w > a.shape[1] + 1 or y + h > a.shape[0] + 1:
            return None
        t = a[y:y + h, x:x + w]
        if t.shape[:2] != (TILE, TILE):
            t = np.pad(t, ((0, TILE - t.shape[0]), (0, TILE - t.shape[1]), (0, 0)), "edge")
        return t.tobytes()


def _half(a):
    h, w = a.shape[0] // 2 * 2, a.shape[1] // 2 * 2
    out = np.empty((h // 2, w // 2, 3), np.uint8)

    def one(b):
        s = a[b[0] * 2:b[1] * 2, :w].astype(np.uint16)
        out[b[0]:b[1]] = ((s[0::2, 0::2] + s[1::2, 0::2] + s[0::2, 1::2] + s[1::2, 1::2] + 2)
                          >> 2).astype(np.uint8)
    list(_pool.map(one, _strips(h // 2)))
    return out

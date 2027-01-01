"""Pushing a photo the way a later edit would, to see what the compression left
in the parts nobody looks at: two, four or six stops brighter, or the shadows lifted.

It is done to the photo's own 16-bit numbers, in linear light, before they are
turned into the 8 bits of the screen. Brightening what the screen shows would
only show the screen's own steps, the same on both sides, and hide exactly what
an edit brings out. Original and result go through the same table.
"""
import functools
import struct

import numpy as np

import imagecodecs

from . import imaging as im

STOPS = {"e": 2.0, "e4": 4.0, "e6": 6.0}      # exposure. "e" alone was all there was: answers of a blind test are kept by these names
LIFT, KNEE = 3.0, 0.04             # "s", shadows: the deepest gain three stops, mid-grey a third of one
KINDS = ("", *STOPS, "s", *(k + "s" for k in STOPS))


def curve(x, how):
    """Light in, light out, 0 to 1. What passes 1 is burnt out, as in any editor."""
    if "e" in how:
        x = np.minimum(1.0, x * 2.0 ** STOPS[how.rstrip("s")])
    if "s" in how:
        def w(v):
            return 1.0 / (1.0 + (v / KNEE) ** 1.2)
        x = x * 2.0 ** (LIFT * (w(x) - w(1.0)) / (1.0 - w(1.0)))
    return np.clip(x, 0.0, 1.0)


def asked(b):
    """The push a request names; anything else is refused."""
    how = str(b.get("how") or "")
    if how not in KINDS:
        raise ValueError("how")
    return how


def pushed(px, how):
    """The same photo after the edit, still 16 bits in a profile of its own."""
    if how not in KINDS or not how:
        return px
    a, icc = px.a, px.icc
    if a.dtype == np.uint8:
        a = a.astype(np.uint16) * 257
    grey = a.ndim == 2
    if icc and (icc[16:20] == b"GRAY") != grey:
        icc = None                                   # as to_srgb16 does
    luts = _luts(icc, how)
    if luts is None:                                 # a scanner's table, no curves: through a space that has them
        a, icc = _wide(a, icc), _WIDE
        luts, grey = _luts(icc, how), False
    out = np.empty(a.shape, np.uint16)

    def one(b):
        s, d = a[b[0]:b[1]], out[b[0]:b[1]]
        if grey or luts[0] is luts[1] is luts[2]:
            np.take(luts[0], s, out=d, mode="clip")
        else:
            for c in range(3):
                d[..., c] = luts[c][s[..., c]]
    list(im._pool.map(one, im._strips(a.shape[0])))
    return im.Pixels(out, icc, px.orientation, px.profile_name)


@functools.lru_cache(maxsize=24)
def _luts(icc, how):
    """For each colour, a table from a stored value to the stored value after
    the edit; None when the profile does not say its curves."""
    tones = [_SRGB_TONE] if not icc else _tones(icc)
    if tones is None:
        return None
    v, out = np.linspace(0.0, 1.0, 65536), []
    for t in tones:
        same = next((o for o, u in zip(out, tones) if np.array_equal(t, u)), None)
        if same is None:
            up = np.maximum.accumulate(t)
            back = np.interp(curve(t, how), up, v)
            back[curve(t, how) >= up[-1]] = 1.0      # a curve may be flat at its top
            same = np.round(back * 65535).astype(np.uint16)
        out.append(same)
    return tuple(out * 3 if len(out) == 1 else out)


def _wide(a, icc):
    out = np.empty(a.shape[:2] + (3,), np.uint16)

    def one(b):
        out[b[0]:b[1]] = imagecodecs.cms_transform(a[b[0]:b[1]], icc, _WIDE, outcolorspace="rgb",
                                                   outdtype=np.uint16, intent=1)
    list(im._pool.map(one, im._strips(a.shape[0])))
    return out


# --- the curves of a profile -------------------------------------------------------

def _srgb(v):
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


_SRGB_TONE = _srgb(np.linspace(0.0, 1.0, 65536))
# ProPhoto's colours with a plain gamma: wide enough for whatever a scanner sees.
_WIDE = imagecodecs.cms_profile("rgb", whitepoint=[0.3457, 0.3585], gamma=1.8,
                                primaries=[0.7347, 0.2653, 0.1596, 0.8404, 0.0366, 0.0001])


def _tones(icc):
    """[light for each of the 65536 stored values] for grey or for r, g, b."""
    try:
        tags = {}
        for i in range(struct.unpack(">I", icc[128:132])[0]):
            sig, at, size = struct.unpack(">4sII", icc[132 + i * 12:144 + i * 12])
            tags[sig] = icc[at:at + size]
        if any(t[:3] == b"A2B" for t in tags):       # its curves are not what the conversion uses
            return None
        names = [b"kTRC"] if icc[16:20] == b"GRAY" else [b"rTRC", b"gTRC", b"bTRC"]
        return [_tone(tags[n]) for n in names]
    except (struct.error, KeyError, ValueError, IndexError):
        return None


def _tone(tag):
    v = np.linspace(0.0, 1.0, 65536)
    if tag[:4] == b"curv":
        n = struct.unpack(">I", tag[8:12])[0]
        if n == 0:
            return v
        if n == 1:
            return v ** (struct.unpack(">H", tag[12:14])[0] / 256.0)
        return np.interp(v, np.linspace(0.0, 1.0, n), np.frombuffer(tag[12:12 + 2 * n], ">u2") / 65535.0)
    if tag[:4] != b"para":
        raise ValueError("another kind of curve")
    kind = struct.unpack(">H", tag[8:10])[0]
    p = [x / 65536.0 for x in struct.unpack(f">{(1, 3, 4, 5, 7)[kind]}i", tag[12:12 + 4 * (1, 3, 4, 5, 7)[kind]])]
    g, a, b, c, d, e, f = p + [1.0, 0.0, 0.0, 0.0, 0.0, 0.0][len(p) - 1:]
    top = np.maximum(a * v + b, 0.0) ** g
    if kind == 0:
        return v ** g
    if kind in (1, 2):
        return np.clip(np.where(v >= -b / a, top, 0.0) + (c if kind == 2 else 0.0), 0.0, 1.0)
    return np.clip(np.where(v >= d, top + e, c * v + (f if kind == 4 else 0.0)), 0.0, 1.0)

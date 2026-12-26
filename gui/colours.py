"""Which colours a photo says it is in, by a short name: "ProPhoto", "sRGB",
"Adobe RGB", else what its profile calls itself.

    a name   its profile, or the colours its header names
    ""       it has none (a TIFF, a JPEG or a PNG; a JXL always says its colours)
    "?"      it has some, and they can't be named: never taken for "none"
    None     not looked at yet

A short name is said for the numbers alone: red, green and blue AND the curve are
those of that space. A profile's own name proves nothing ("sRGB" with a straight
curve is a well-known one), and red, green and blue alone say nothing about how
bright a photo looks. With another curve a profile keeps its own whole name.

Only headers are read here. A JXL made by jxl-photo carries the real profile in its
notes; whether they are of the picture that is in it now, probe.py asks (colour).
"""
import math
import re
import struct
import zlib

LONGEST = 40                                         # of a name, for one line of the page
SRGB, ADOBE, PROPHOTO, P3, WIDE = "sRGB", "Adobe RGB", "ProPhoto", "Display P3", "Rec. 2020"
D65, D50 = (.3127, .3290), (.3457, .3585)
AT = [i / 16 for i in range(17)]                     # where curves are compared
NEAR = .003                                          # as far apart as two spellings of one curve may be: 2.2 and sRGB's are .008
_srgb = lambda x: x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4
_tv = lambda x: x / 4.5 if x < .081 else ((x + .099) / 1.099) ** (1 / .45)
# Its white, its red, green and blue (x and y), its curve.
SPACES = {SRGB: (D65, (.64, .33, .30, .60, .15, .06), _srgb),
          ADOBE: (D65, (.64, .33, .21, .71, .15, .06), lambda x: x ** (563 / 256)),
          PROPHOTO: (D50, (.7347, .2653, .1596, .8404, .0366, .0001), lambda x: x / 16 if x < 1 / 32 else x ** 1.8),
          P3: (D65, (.68, .32, .265, .69, .15, .06), _srgb),
          WIDE: (D65, (.708, .292, .170, .797, .131, .046), _tv)}
# The one that is meant although its curve is another: ProPhoto with gamma 2.2, as many
# work with it, and the photos carry the word in their names.
MEANT = re.compile(r"LargeRGB-elle-V\d-g22")


# --- numbers ---------------------------------------------------------------------------------------

def _inverse(m):
    (a, b, c), (d, e, f), (g, h, i) = m
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    return [[(e * i - f * h) / det, (c * h - b * i) / det, (b * f - c * e) / det], [(f * g - d * i) / det, (a * i - c * g) / det, (c * d - a * f) / det],
            [(d * h - e * g) / det, (b * g - a * h) / det, (a * e - b * d) / det]]


def _times(m, n):
    return [[sum(m[r][k] * n[k][c] for k in range(3)) for c in range(len(n[0]))] for r in range(3)]


def matrix(white, xy):
    """X, Y and Z of red, green and blue (nine numbers) for the white of a profile, D50,
    as a profile holds them (Bradford)."""
    cone = [[.8951, .2664, -.1614], [-.7502, 1.7135, .0367], [.0389, -.0685, 1.0296]]
    lift = lambda x, y: [[x / y], [1], [(1 - x - y) / y]]
    cols = [lift(*xy[i:i + 2]) for i in (0, 2, 4)]
    m = [[c[r][0] for c in cols] for r in range(3)]
    s = _times(_inverse(m), lift(*white))
    m = [[m[r][c] * s[c][0] for c in range(3)] for r in range(3)]
    a, b = _times(cone, lift(*white)), _times(cone, [[.9642], [1], [.8249]])
    m = _times(_times(_times(_inverse(cone), [[b[r][0] / a[r][0] if r == c else 0 for c in range(3)] for r in range(3)]), cone), m)
    return [m[r][c] for c in range(3) for r in range(3)]


_MATRICES = {n: matrix(white, xy) for n, (white, xy, _) in SPACES.items()}
_PRIMARIES = {n: xy for n, (_, xy, _) in SPACES.items()}
_close = lambda a, b, by: all(abs(x - y) < by for x, y in zip(a, b))


def _numbers(icc):
    """(X, Y and Z of its red, green and blue, its three curves at AT) of a profile made of
    a matrix and curves; None of any other, or when a part can't be read."""
    try:
        n = struct.unpack(">I", icc[128:132])[0]
        tags = {s: o for s, o, _ in (struct.unpack(">4sII", icc[132 + i * 12:144 + i * 12]) for i in range(min(n, 60)))}
        if b"A2B0" in tags:
            return None
        xyz = [v / 65536 for k in (b"rXYZ", b"gXYZ", b"bXYZ") for v in struct.unpack(">3i", icc[tags[k] + 8:tags[k] + 20])]
        return xyz, [_curve(icc, tags[k]) for k in (b"rTRC", b"gTRC", b"bTRC")]
    except (struct.error, KeyError, IndexError, ValueError, OverflowError, ZeroDivisionError):
        return None


def _curve(icc, at):
    kind = icc[at:at + 4]
    if kind == b"curv":
        n = struct.unpack(">I", icc[at + 8:at + 12])[0]
        if n < 2:
            g = struct.unpack(">H", icc[at + 12:at + 14])[0] / 256 if n else 1
            return [x ** g for x in AT]
        t = [v / 65535 for v in struct.unpack(f">{n}H", icc[at + 12:at + 12 + 2 * n])]
        out = []
        for x in AT:
            i = min(int(x * (n - 1)), n - 2)
            out.append(t[i] + (t[i + 1] - t[i]) * (x * (n - 1) - i))
        return out
    if kind != b"para":
        raise ValueError(kind)
    f = struct.unpack(">H", icc[at + 8:at + 10])[0]
    many = (1, 3, 4, 5, 7)[f]
    v = [x / 65536 for x in struct.unpack(f">{many}i", icc[at + 12:at + 12 + 4 * many])]
    g, a, b, c, d, e, o = (v + [0] * 6)[:7]
    up = lambda x: max(a * x + b, 0) ** g
    return [{0: lambda x: x ** g, 1: lambda x: up(x) if a * x + b >= 0 else 0, 2: lambda x: up(x) + c if a * x + b >= 0 else c,
             3: lambda x: up(x) if x >= d else c * x, 4: lambda x: up(x) + e if x >= d else c * x + o}[f](x) for x in AT]


def _curve_word(ys):
    """"linear", "gamma 2.2", or "" when it is neither."""
    g = math.log(ys[8]) / math.log(.5) if 0 < ys[8] < 1 else 0
    if not g or not _close(ys, [x ** g for x in AT], NEAR):
        return ""
    return _gamma(g)


_gamma = lambda g: "linear" if abs(g - 1) < .005 else f"gamma {round(g, 2):g}"


def _family(icc):
    """(which space a profile is by all of its numbers, else "", which one by its red,
    green and blue alone, a word for its curve)."""
    got = _numbers(icc)
    if not got:
        return "", "", ""
    xyz, curves = got
    base = next((n for n, m in _MATRICES.items() if _close(xyz, m, .003)), "")
    want = [SPACES[base][2](x) for x in AT] if base else None
    alike = all(_close(c, curves[0], NEAR) for c in curves)
    return base if base and all(_close(c, want, NEAR) for c in curves) else "", base, _curve_word(curves[0]) if alike else ""


# --- names -----------------------------------------------------------------------------------------------

def icc_name(icc) -> str:
    """The profile's description; "" when it has none."""
    n = _description(icc)
    m = re.match(r"RGB_[\d.]+;[\d.]+_([\d.]+);[\d.]+;([\d.]+);", n)    # the names djxl makes up
    if m:
        r, g = float(m[1]), float(m[2])
        return ("ProPhoto RGB" if r > 0.73 and g < 0.17 else
                "Adobe RGB" if abs(r - 0.64) < 0.005 and abs(g - 0.21) < 0.005 else "")
    if n.startswith("RGB_D65_SRG"):
        return "sRGB"
    return n[:-4] if n.lower().endswith(".icc") else n


def _description(icc) -> str:
    if not icc or len(icc) < 132:
        return ""
    try:
        n = struct.unpack(">I", icc[128:132])[0]
        for i in range(min(n, 60)):
            sig, off, size = struct.unpack(">4sII", icc[132 + i * 12:144 + i * 12])
            if sig != b"desc":
                continue
            d = icc[off:off + size]
            if d[:4] == b"desc":
                k = struct.unpack(">I", d[8:12])[0]
                return d[12:12 + k].split(b"\0")[0].decode("latin-1").strip()
            if d[:4] == b"mluc":
                ln, o = struct.unpack(">II", d[20:28])
                return d[o:o + ln].decode("utf-16-be", "replace").strip("\0 ")
    except (struct.error, IndexError):
        pass
    return ""


def of_icc(icc):
    """(its name, is it for a grey picture?) of a profile; ("", False) of none."""
    if not icc:
        return "", False
    grey, (known, base, curve) = icc[16:20] == b"GRAY", _family(icc)
    own = " ".join(_description(icc).split())
    if known:
        return known, grey
    if base == PROPHOTO and curve == "gamma 2.2" and MEANT.search(own):
        return PROPHOTO, grey
    if not own or own.startswith("RGB_") and (";" in own or "_Rel_" in own or "_Per_" in own):      # none at all, or made up by djxl: then its numbers in words
        own = f"{base}, {curve}" if base and curve else ""
    if own in SPACES:                                # it calls itself so, and is not
        own += "?"
    return (own if len(own) <= LONGEST else own[:LONGEST - 1].rstrip() + "…") or "?", grey


def _header(colour):
    """(white, red green and blue, curve at AT, a word for it) of the colours a JXL's header
    names; None when it names none that can be written down so."""
    space, white, primaries, transfer = colour
    real = lambda v: ((v >> 1) ^ -(v & 1)) / 1e6
    white = {1: D65, 11: (.314, .351), 10: (1 / 3, 1 / 3)}.get(white) if not isinstance(white, tuple) else tuple(map(real, white[1]))
    xy = {1: SPACES[SRGB][1], 9: SPACES[WIDE][1], 11: SPACES[P3][1]}.get(primaries) if not isinstance(primaries, tuple) else tuple(real(v) for p in primaries[1:] for v in p)
    if space != 0 or not white or not xy or not transfer:
        return None
    if transfer[0] == "gamma":
        g = 1e7 / transfer[1] if transfer[1] else 1
        return white, xy, [x ** g for x in AT], _gamma(g)
    f = {13: (_srgb, "sRGB curve"), 1: (_tv, "Rec. 709"), 8: (lambda x: x, "linear"), 17: (lambda x: x ** 2.6, "gamma 2.6")}.get(transfer[1])
    return (white, xy, [f[0](x) for x in AT], f[1]) if f else (white, xy, None, {16: "PQ", 18: "HLG"}.get(transfer[1], ""))


def of_header(colour):
    """The same of the colours a JXL's header names itself (jxl_photo_common.py,
    _header_fields: space, white point, primaries, transfer). With another curve than
    the space's own that is said: "ProPhoto, gamma 2.2"."""
    if not colour:
        return "?", False
    if colour[0] == 1:
        return "?", True                             # (grey says all there is to say)
    h = _header(colour)
    return h and _spelled(*h) or "?", False


def _spelled(white, xy, ys, word):
    base = next((n for n, (w, p, _) in SPACES.items() if _close(xy, p, .004) and _close(white, w, .003)), "")
    if base and ys and _close(ys, [SPACES[base][2](x) for x in AT], NEAR):
        return base
    return f"{base}, {word}" if base and word else ""


def agrees(icc, colour):
    """Are these the colours the header names? True, False, or None when the profile is
    not one of a matrix and curves."""
    if colour and colour[0] == 1:
        return icc[16:20] == b"GRAY"
    a, b = _numbers(icc), _header(colour) if colour else None
    if not a or not b or not b[2]:
        return None
    return _close(a[0], matrix(b[0], b[1]), .005) and all(_close(c, b[2], .008) for c in a[1])


def of_picture(f, i):
    """(its name, is it grey?) of a JPEG or a PNG that is open, i: by Pillow. By what the
    file is, for a phone's WebP may well be called .jpg."""
    f.seek(0)
    head = f.read(8)
    if head == b"\x89PNG\r\n\x1a\n":
        return of_png(f)
    if head[:2] == b"\xff\xd8":
        return of_jpeg(f)[0], i.mode == "L"
    return of_icc(i.info.get("icc_profile"))[0] or ("" if i.format == "WEBP" else "?"), i.mode == "L"


def _segments(f, kinds):
    """The pieces of these kinds of a JPEG that is open, wherever before the picture they stand."""
    f.seek(2)
    while f.read(1) == b"\xff":
        b = f.read(1)
        while b == b"\xff":                          # (it may be filled up with these)
            b = f.read(1)
        if not b or b in b"\xd9\xda":
            break
        if b[0] == 1 or 0xd0 <= b[0] <= 0xd8:
            continue
        size = int.from_bytes(f.read(2), "big") - 2
        if size < 0:
            break
        if b in kinds:
            yield f.read(size)
        else:
            f.seek(size, 1)


def says_copy(f):
    """Does a JPEG that is open say that the scripts made it as a copy? (jxl_photo_common.py: DERIVED_MARK_PREFIX)"""
    f.seek(0)
    return f.read(2) == b"\xff\xd8" and any(d[:4] == b"http" and b"jxlphoto-derived:" in d for d in _segments(f, b"\xe1"))


def says_png(f):
    """What a PNG that is open says of itself, by the notes the scripts write before its
    picture: "copy", or "jxl" of one that was taken whole out of a JXL; else nothing."""
    f.seek(8)
    for _ in range(100):
        head = f.read(8)
        if len(head) < 8 or head[4:] in (b"IDAT", b"IEND"):
            break
        size = int.from_bytes(head[:4], "big")
        if head[4:] == b"iTXt" and size < 1 << 24:
            d = f.read(size)
            if d.startswith(b"XML:com.adobe.xmp\0"):
                return ("copy",) if b"jxlphoto-derived:" in d else ("jxl",) if b"jxlphoto-src:" in d else ()
            f.seek(4, 1)
        else:
            f.seek(size + 4, 1)
    return ()


def of_jpeg(f):
    """Of a JPEG that is open: the profile in its segments. One that is not whole is unknown."""
    parts, many = {}, 0
    for d in _segments(f, b"\xe2"):
        if d[:12] == b"ICC_PROFILE\0" and len(d) > 14:
            parts[d[12]], many = d[14:], d[13]
    if not parts:
        return "", False
    if sorted(parts) != list(range(1, many + 1)):
        return "?", False
    return of_icc(b"".join(parts[i] for i in sorted(parts)))


def of_png(f):
    """The same of a PNG that is open, by the notes before its picture. Where a profile and
    the colour numbers of `cICP` say two things, nobody knows which is meant."""
    f.seek(8)
    seen = {}
    while len(seen) < 100:
        size, kind = struct.unpack(">I4s", f.read(8))
        if kind in (b"IDAT", b"IEND"):
            break
        if kind in (b"IHDR", b"cICP", b"iCCP", b"sRGB", b"gAMA", b"cHRM") and size < 1 << 24:
            seen[kind] = f.read(size)
            f.seek(4, 1)
        else:
            seen[kind] = b""
            f.seek(size + 4, 1)
    grey, said = seen[b"IHDR"][9] in (0, 4), None
    if b"iCCP" in seen:
        try:
            said = of_icc(zlib.decompress(seen[b"iCCP"].split(b"\0", 1)[1][1:]))[0]
        except (zlib.error, IndexError):
            said = "?"
    if b"cICP" in seen:
        space, curve = seen[b"cICP"][:2]
        name = of_header((0, 1, {1: 1, 9: 9, 12: 11}.get(space), ("tf", 1 if curve in (6, 14, 15) else curve)))[0]
        return name if said in (None, name) else "?", grey
    if said is not None:
        return said, grey
    if b"sRGB" in seen:
        return SRGB, grey
    gamma = struct.unpack(">I", seen[b"gAMA"][:4])[0] / 1e5 if b"gAMA" in seen else 0
    if b"cHRM" in seen and not grey or gamma and abs(gamma - .45455) > .001:
        xy = [v / 1e5 for v in struct.unpack(">8I", seen[b"cHRM"][:32])] if b"cHRM" in seen else [*D65, *SPACES[SRGB][1]]
        g = 1 / gamma if gamma else 0
        # A gamma of 1/2.2 with sRGB's red, green and blue is how a PNG says sRGB.
        plain = not g or abs(gamma - .45455) < .001 and _close(xy[2:], SPACES[SRGB][1], .004)
        return _spelled(xy[:2], xy[2:], [_srgb(x) if plain else x ** g for x in AT], "" if plain else _gamma(g)) or "?", grey
    return "", grey


def count(items):
    """For one line of the page: how many photos are in which colours. Grey ones
    are counted as grey, whatever their profile is called."""
    names, r = {}, {"none": 0, "grey": 0, "unknown": 0, "reading": 0}
    for i in items:
        k = "grey" if i.grey else "reading" if i.colour is None else {"": "none", "?": "unknown"}.get(i.colour)
        if k:
            r[k] += 1
        else:
            names[i.colour] = names.get(i.colour, 0) + 1
    return {"names": sorted(names.items(), key=lambda x: (-x[1], x[0])), **r}

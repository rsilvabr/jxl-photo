"""The grid of Compare as one picture file: "Save as a picture" (several.py, web/several.js).

A PNG in sRGB with 8 bits, pixel for pixel what the screen shows, at a whole zoom, with names and sizes drawn over each part.
Neither on it nor in it stands the photo's name, its folder, its camera or its date. The words come from the page, in its language.

It is written where the person says, first beside its place under a name of its own, then renamed. An existing file is only
replaced when it is such a picture itself (MARK): never a photo, whatever Windows' own question was answered with.
"""
import errno
import functools
import io
import os
import re
import struct
import subprocess
import time
import uuid

import numpy as np

from . import compare, convert, paths, work
from . import imaging as im
from .calls import Call, Place, Problem
from .several import PICTURES, _asked

MARK = ("jxl-photo", "comparison")                   # a text in the file: it is one of these pictures
LEAST, MOST = (480, 400), (900, 760)                 # of each picture, in its own pixels
BACK, WHITE, GREY, AMBER, DARK = (20, 20, 20), (255, 255, 255), (165, 165, 165), (247, 171, 69), (29, 19, 0)
GAP, EDGE = 12, 16
OWN = re.compile(r".* \d{4}-\d\d-\d\d( \(\d+\))?\.png", re.IGNORECASE)      # the names it gives them itself (free_name)


# --- the picture ---------------------------------------------------------------------------------

def _font(size, bold=False, text=""):
    """text: what is written with it. Segoe UI has no Japanese letters."""
    from PIL import ImageFont
    japanese = ("YuGothB.ttc", "meiryob.ttc", "msgothic.ttc") if bold else ("YuGothM.ttc", "meiryo.ttc", "msgothic.ttc")
    for name in (*(japanese if any(ord(c) > 0x2E7F for c in text) else ()), *(("segoeuib.ttf", "arialbd.ttf") if bold else ("segoeui.ttf", "arial.ttf"))):
        try:
            return ImageFont.truetype(os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", name), size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def _name(draw, x, y, w, h, says, how, jxl):
    """The line over a picture: its name, how bright, its size. Smaller letters when it is too long for the place."""
    name, bright, size = says
    for f in range(round(h * 0.68), 9, -1):
        bold, plain, chip = _font(f, True, name), _font(f, False, size), _font(round(f * 0.78), True, bright)
        a, b, c = draw.textlength(name, bold), draw.textlength(bright, chip) if bright else 0, draw.textlength(size, plain)
        pad = round(f * 0.42)
        if a + (b + 2 * pad + f * 0.5 if bright else 0) + (c + f * 0.5 if size else 0) <= w:
            break
    mid, colour = y + h // 2, AMBER if jxl else WHITE
    draw.text((x, mid), name, colour, bold, anchor="lm")
    x += a + f * 0.5
    if bright:
        r = round(f * 0.56)
        draw.rounded_rectangle((x, mid - r, x + b + 2 * pad, mid + r), r, **({"fill": AMBER} if how else {"outline": (190, 190, 190), "width": 2}))
        draw.text((x + pad, mid), bright, DARK if how else WHITE, chip, anchor="lm")
        x += b + 2 * pad + f * 0.5
    draw.text((x, mid), size, colour, plain, anchor="lm")


def _lines(draw, text, font, w):
    """Broken between words, and within one that is longer than a line, as Japanese has none."""
    out, line = [], ""
    for bit in re.findall(r"\s+|[^\s\u2e80-\uffef]+|[\u2e80-\uffef]", text):
        if line and draw.textlength((line + bit).rstrip(), font) > w:
            out.append(line.rstrip())
            line = ""
        line += bit if line or bit.strip() else ""
    return [x for x in (*out, line.rstrip()) if x]


def compose(cuts, scale, says, head, shown=None, rect=None):
    """cuts: [(its 8-bit pixels, its push, is it a JXL?)], all of one size. says: [(name, how bright, size)]. head: the lines above
    them: title, how bright, sizes, program. shown, rect: the whole photo, small, with this part marked on it."""
    from PIL import Image, ImageDraw
    n, (h, w) = len(cuts), cuts[0][0].shape[:2]
    w, h = w * scale, h * scale
    cols, bar = int(np.ceil(np.sqrt(n))), round(min(w, 640) * 0.092)
    W, small, big = cols * w + (cols - 1) * GAP + 2 * EDGE, None, round(bar * 0.8)
    if shown is not None:
        side = round(bar * 5.2)
        k = min(side * 1.5 / shown.full_w, side / shown.full_h)
        a = next(a for a in reversed(shown.levels) if a.shape[1] >= shown.full_w * k or a is shown.levels[0])
        small = Image.fromarray(a).resize((max(1, round(shown.full_w * k)), max(1, round(shown.full_h * k))), Image.LANCZOS)
        d = ImageDraw.Draw(small)
        x0, y0, x1, y1 = (v * k for v in rect)
        grow = max(0, 10 - (x1 - x0)) / 2, max(0, 10 - (y1 - y0)) / 2
        d.rectangle((x0 - grow[0] - 2, y0 - grow[1] - 2, x1 + grow[0] + 2, y1 + grow[1] + 2), outline=AMBER, width=3)
    draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    left = EDGE + (small.width + 24 if small else 0)
    words = "".join(head)
    fonts = _font(big, True, words), _font(round(big * 0.8), True, words), _font(round(big * 0.62), False, words), _font(round(big * 0.55), False, words)
    text = [(line, f, c) for t, f, c in zip(head, fonts, (WHITE, AMBER, (215, 215, 215), GREY)) for line in _lines(draw, t, f, W - left - EDGE)]
    high = [round(f.size * 1.36) for _, f, _ in text]
    top = EDGE + max(sum(high), small.height if small else 0) + EDGE
    rows = -(-n // cols)
    out = Image.new("RGB", (W, top + rows * (bar + h) + (rows - 1) * GAP + EDGE), BACK)
    draw, y = ImageDraw.Draw(out), EDGE
    if small:
        out.paste(small, (EDGE, EDGE))
    for (line, f, c), more in zip(text, high):
        draw.text((left, y), line, c, f)
        y += more
    at = []
    for i, ((a, how, jxl), words) in enumerate(zip(cuts, says)):
        x, y = EDGE + i % cols * (w + GAP), top + i // cols * (bar + h + GAP)
        _name(draw, x, y, w, bar, words, how, jxl)
        out.paste(Image.fromarray(np.ascontiguousarray(np.repeat(np.repeat(a, scale, 0), scale, 1))), (x, y + bar))
        at.append((x, y + bar))
    return out, at


def png(picture):
    from PIL.PngImagePlugin import PngInfo
    info, b = PngInfo(), io.BytesIO()
    info.add(b"sRGB", b"\0")                         # its colours are the screen's: said, so that nobody guesses
    info.add_text(*MARK)
    picture.save(b, "PNG", pnginfo=info)
    return b.getvalue()


def ours(path):
    """Is this file such a picture? Read from the file itself, not from its name."""
    try:
        with open(path, "rb") as f:
            if f.read(8) != b"\x89PNG\r\n\x1a\n":
                return False
            for _ in range(20):
                size, kind = struct.unpack(">I4s", f.read(8))
                if kind == b"IDAT" or size > 1 << 20:
                    return False
                if f.read(size) == "\0".join(MARK).encode() and kind == b"tEXt":
                    return True
                f.read(4)
    except (OSError, struct.error):
        pass
    return False


# --- the file ---------------------------------------------------------------------------------------

def write(path, data):
    """The whole file or none, and never in the place of anything that is no such picture."""
    if not path.lower().endswith(".png"):
        path += ".png"
    if os.path.lexists(path) and not ours(path):
        raise Problem("sv.not_over", os.path.basename(path), 409)
    half = os.path.join(os.path.dirname(path), f"jxl-photo-{uuid.uuid4().hex[:12]}.tmp")
    try:
        try:
            with open(half, "xb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            if os.path.lexists(path):
                if not ours(path):                   # (somebody else was quicker)
                    raise Problem("sv.not_over", os.path.basename(path), 409)
                os.replace(half, path)
            else:
                os.rename(half, path)                # (refused by Windows when a file is there by now)
        finally:
            if os.path.lexists(half):
                os.unlink(half)
    except FileExistsError:
        raise Problem("sv.not_over", os.path.basename(path), 409) from None
    except OSError as e:
        raise Problem("sv.no_room" if e.errno == errno.ENOSPC or getattr(e, "winerror", 0) in (39, 112) else "sv.not_saved", e.strerror or type(e).__name__) from None
    return path


def _known(which):
    """The person's Pictures or Documents, wherever Windows has them."""
    import ctypes
    import uuid as ids
    guid = {"pictures": "33E28130-4E1E-4676-835A-98395C3BC3BB", "documents": "FDD39AD0-238F-46AF-ADB4-6C85480369C7"}[which]
    p = ctypes.c_wchar_p()
    try:
        ctypes.OleDLL("shell32").SHGetKnownFolderPath((ctypes.c_ubyte * 16)(*ids.UUID(guid).bytes_le), 0, None, ctypes.byref(p))
        return p.value or ""
    except (OSError, AttributeError):
        return ""
    finally:
        ctypes.OleDLL("ole32").CoTaskMemFree(p)


def of_photos(app, folder):
    """Does this folder belong to the photos that are open, or to a step of Sync?"""
    col = app.col
    theirs = [*(p if os.path.isdir(p) else os.path.dirname(p) for p in (col.picked if col else ())),
              *(r.get(k) for p in app.today.presets for r in p["rows"] for k in ("src", "dst"))]
    return any(work._within(folder, t) for t in theirs if t)


def begin_in(app):
    """The folder Windows' dialog opens in: the last one used for this, at first Pictures; Documents when that one holds the photos themselves."""
    last = app.settings.get("save_in")
    at = last if last and os.path.isdir(last) else _known("pictures")
    return _known("documents") if at and of_photos(app, at) else at


def free_name(folder, name):
    stem = "".join(c for c in name if c not in '<>:"/\\|?*' and ord(c) > 31).strip(". ")[:80] or "Comparison"
    stem += time.strftime(" %Y-%m-%d")
    names = (f"{stem}{f' ({n})' if n > 1 else ''}.png" for n in range(1, 1000))
    return next((n for n in names if not folder or not os.path.lexists(os.path.join(folder, n))), stem + ".png")


@functools.lru_cache(maxsize=4)
def _libjxl(cjxl):
    try:
        r = subprocess.run([cjxl, "--version"], capture_output=True, creationflags=im.NO_WINDOW, stdin=subprocess.DEVNULL, timeout=10, check=False)
        return "libjxl " + r.stdout.decode("utf-8", "replace").split(" v", 1)[1].split()[0].rstrip(",")
    except (OSError, IndexError, subprocess.TimeoutExpired):
        return "libjxl"


# --- what the page asks of it (server.py) -----------------------------------------------------------

def part_of(p, x, y, scale, w, h):
    """The part around (x, y) that fills a picture of w x h, no smaller than LEAST and no larger than MOST, in whole pixels of the photo."""
    out = []
    for at, side, least, most, full in ((x, w, LEAST[0], MOST[0], p.wh[0]), (y, h, LEAST[1], MOST[1], p.wh[1])):
        n = min(full, -(-max(least, min(most, int(side))) // scale))
        a = max(0, min(full - n, round(at - n / 2)))
        out.append((a, a + n))
    return out[0][0], out[1][0], out[0][1], out[1][1]


def picture_of(app, b):
    """(the PNG, where each part lies in it, the part): what the page shows, as one picture."""
    p = app.compare.photos[compare._photo(app, b)]
    items, e, scale = [_asked(app, b, k, how) for k, how in b["items"]], convert.asked({"d": 1, "e": b.get("e", 7)})[1], b["scale"]
    says = [tuple(str(x)[:60] for x in s) for s in b["says"]]
    if not 0 < len(items) <= PICTURES + 2 or len(says) != len(items) or any(len(s) != 3 for s in says) or type(scale) is not int or not 1 <= scale <= 16:
        raise ValueError("items")
    rect = x0, y0, x1, y1 = part_of(p, float(b["x"]), float(b["y"]), scale, float(b["w"]), float(b["h"]))
    try:
        got = app.several.apart(p, items, e, rect)
    except Exception as x:
        raise Problem("sv.save_wait", str(x)[:200], 409) from x
    cuts = [(a[y0 - v:y1 - v, x0 - u:x1 - u], how, k != "o" and not k.startswith("j")) for (a, u, v), (k, how) in zip(got, items)]
    head = [str(t)[:300].replace("{libjxl}", _libjxl(paths.tool("cjxl") or "cjxl")) for t in b["head"]][:4]
    out, at = compose(cuts, scale, says, head, p.shown if b.get("small") is not False else None, rect)
    return png(out), at, rect


def call_several_save(app, b):
    """Windows asks where; {"cancelled": True} when nobody said."""
    data = picture_of(app, b)[0]
    at = begin_in(app)
    path = app.shell.pick_save(str(b.get("title") or "")[:120], at, free_name(at, str(b.get("name") or "")))
    if not path:
        return {"cancelled": True}
    if work.inside(path):                            # it is emptied without asking
        raise Problem("work.not_out")
    app.several.saved = path = write(path, data)
    folder = os.path.dirname(path)
    app.settings["save_in"] = folder
    app.save_settings()
    return {"name": os.path.basename(path), "photos": of_photos(app, folder) or _photos_in(folder, os.path.basename(path))}


def _photos_in(folder, name):
    """Are there photos in this folder, beside this one? By their names alone: a file that is opened may be fetched from a cloud."""
    try:
        with os.scandir(folder) as es:
            return any(im.kind_of(e.name) and e.name.lower() != name.lower() and not OWN.fullmatch(e.name) for _, e in zip(range(3000), es))
    except OSError:
        return False


CALLS = (Call("several_save", call_several_save),)
PLACES = (Place("comparison", lambda app, b: app.several.saved, "mark"),)

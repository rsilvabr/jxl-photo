"""About how large a photo becomes, long before it is made: some strips across it, encoded for real,
stand for the whole. Only to be shown, and beside the word "about": nothing decides by it.

Measured on 26 December 2026 with 58 photos, each against the scripts' own file. With a loss each strip
is encoded by itself. 36 squares put together into one picture cost up to 18 % more than the photo does
(film scans of flowers); each square by itself is as good as the strips, but that is some 300 programs
for the eight distances, and takes twice as long.
One exact size of the same photo did not make the estimates noticeably better, so nothing waits for one,
and a number that is shown stays until the exact one takes its place.
"""
import struct
from pathlib import Path

import numpy as np

ROWS, HIGH, FLAT = 6, 256, 128                       # strips of 256 pixels (cjxl's own blocks); without loss, which takes ten times as long a pixel, half of that
WIDE = 8192                                          # and no wider than this
ALONE = {10.0: 1.055, 15.0: 1.06}                    # a strip by itself takes so many times what it takes inside its photo; at the other distances the same
NOTES, PICTURE = 10_000, 90_000                      # bytes beside the pixels: EXIF and XMP as cameras write them, and the small picture for Explorer
SHARE = 0.10                                         # that one goes in when it is no larger than this part of the file (the scripts' EXPLORER_THUMBNAIL_MAX_SHARE)


def strips(a, d):
    """The pictures that are encoded for this distance: strips spread evenly over the photo, or all of it when it is
    not much larger. Without loss they go together into one."""
    h, w = a.shape[:2]
    n, m = HIGH if d else FLAT, min(w, WIDE)
    if n * ROWS * m > 0.8 * h * w or h < 16 * ROWS:  # little would be saved
        return [a]
    # On the grid of the JPEG's own blocks: cut across them, a JPEG takes up to twice the bytes it does whole.
    at = [(int((i + 0.5) * h / ROWS - n / 2) // 16 * 16, (w - m) * i // (ROWS - 1) // 16 * 16) for i in range(ROWS)]
    cut = [np.ascontiguousarray(a[y:y + n, x:x + m]) for y, x in at]
    return cut if d else [np.concatenate(cut, 0)]


def whole(sizes, own, part, area, d):
    """The bytes of all the pixels, by those of the pictures of part of them. own: what each has whatever its size (the profile)."""
    pixels = max(sum(sizes) - own * len(sizes), 0) * area / part
    return pixels / (ALONE.get(d, 1) if len(sizes) > 1 else 1) + own


def beside(size, notes, picture):
    """With all that stands beside the pixels in the file. picture: does a small one go in at all?"""
    return int(size + notes + (PICTURE if picture and PICTURE <= SHARE * size else 0))


def notes(item):
    """The bytes of a photo's own notes, which go along. Of a JPEG they are read off its head, for scanner and phone
    programs write a lot there."""
    if item.kind != "jpeg":
        return NOTES + (5000 if item.kind == "png" else 0)
    n = 4000                                         # those the scripts add
    try:
        with open(item.path, "rb") as f:
            f.read(2)
            while (b := f.read(4))[:1] == b"\xff" and len(b) == 4 and b[1] not in (0xDA, 0xD9):
                size = struct.unpack(">H", b[2:])[0]
                n += size if b[1] == 0xE1 else 0
                f.seek(size - 2, 1)
    except OSError:
        pass
    return n


def more_than_colours(item):
    """Has the file another channel, infrared or transparency? It goes into the JXL, and the strips know nothing of it."""
    if item.kind == "tiff":
        import tifffile
        with tifffile.TiffFile(item.path) as t:
            p = t.pages[0]
            return int(p.samplesperpixel) not in (1, 3)
    if item.kind == "png":
        with open(Path(item.path), "rb") as f:
            return f.read(26)[25:] in (b"\x04", b"\x06")
    return False

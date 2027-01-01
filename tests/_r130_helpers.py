"""Shared by the test files of round 130 (v2.31.3-dev4): photos that differ as
photos do, a capture time and a date of their own, and which of them a file
holds. The scripts run as the user runs them (_r128_helpers)."""
import os
import subprocess
import time

import numpy as np
import tifffile

from _r128_helpers import (FIXTURES, HOSTILE, SCRIPTS, dated, env, load, needs_tools,  # noqa: F401
                           relation, run, summary, tag)

A, B = "2024:01:01 10:00:00", "2024:06:01 12:00:00"
OLD = 1.70e9                         # a date long before any JXL of a test
DELETE = ("--delete-source", "--delete-confirm-off")
FAST = ("--effort", "1", "--no-preflight", "--workers", "2")
# What only a camera writes: a time beside it is the shot's, not a roll's.
SHOT = ("-ExifIFD:ExposureTime=1/125", "-ExifIFD:FNumber=5.6")
OTHER_PHOTO = "Refused (the output name is another photo's)"


def scene(seed, h=160, w=240, ch=3):
    """Photo `seed`, 0 to 1: two of them have nothing in common."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:h, 0:w].astype(float)
    a = np.stack([np.sin(x / (9 + seed % 7 + 3 * c) + seed) + np.cos(y / (13 - 2 * c) + c + 2 * seed)
                  + .4 * np.sin(x / (2 + seed * .37) + seed) * np.cos(y / (2.6 + seed * .21))
                  for c in range(ch)], -1)
    a = (a - a.min()) / (a.max() - a.min()) * .85 + .07 + rng.normal(0, .004, a.shape)
    return np.clip(a, 0, 1)


def _photo(seed_or_scene):
    return scene(seed_or_scene) if isinstance(seed_or_scene, int) else seed_or_scene


def pixels(a, bits=16):
    return (a * (2 ** bits - 1)).round().astype(np.uint16 if bits > 8 else np.uint8)


def set_date(path, date):
    """The file's date: a time, or seconds from now (below 1e6)."""
    if date < 1e6:
        date += time.time()
    os.utime(path, (date, date))


def write_tiff(path, seed_or_scene, taken=None, date=OLD, bits=16, compression=None, sub=None,
               shot=True):
    """A TIFF of one photo; `taken` by a camera, or (shot=False) a roll's time."""
    a = _photo(seed_or_scene)
    path.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(str(path), pixels(a, bits), photometric="rgb", software="Capture One",
                     metadata=None, compression=compression)
    if taken:
        tag(path, f"-ExifIFD:DateTimeOriginal={taken}", "-IFD0:Make=NIKON", *(SHOT if shot else ()),
            *([f"-ExifIFD:SubSecTimeOriginal={sub}"] if sub else []))
    set_date(path, date)
    return path


def write_jpeg(path, seed, taken=None, date=OLD, shot=True, **save):
    from PIL import Image
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(pixels(_photo(seed), 8)).save(path, **{"quality": 92, **save})
    if taken:
        tag(path, f"-ExifIFD:DateTimeOriginal={taken}", *(SHOT if shot else ()))
    set_date(path, date)
    return path


def write_png(path, seed, taken=None, date=OLD, bits=16, shot=True):
    import imagecodecs
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(imagecodecs.png_encode(pixels(_photo(seed), bits)))
    if taken:
        tag(path, f"-ExifIFD:DateTimeOriginal={taken}", *(SHOT if shot else ()))
    set_date(path, date)
    return path


def holds(path, seeds=(1, 2, 3)):
    """Which photo a JXL, TIFF, JPEG or PNG holds, by its picture."""
    import imagecodecs
    if path.suffix.lower() in (".tif", ".tiff"):
        a = tifffile.imread(str(path), key=0)
    elif path.suffix.lower() == ".jxl":
        a = imagecodecs.png_decode(subprocess.run(
            ["djxl", str(path), "-", "--output_format", "png"], capture_output=True,
            timeout=120).stdout)
    elif path.suffix.lower() == ".png":
        a = imagecodecs.png_decode(path.read_bytes())
    else:
        a = imagecodecs.jpeg_decode(path.read_bytes())
    a = a / (65535.0 if a.dtype == np.uint16 else 255.0)
    return min(seeds, key=lambda s: np.abs(scene(s, *a.shape[:2]) - a).mean())


def refused_photos(out):
    """The files a run refused because another photo holds their output's
    name: counted under that name, none of them an error or a failure."""
    s = summary(out)
    names = sorted(e["file"] for e in s["not_perfect"] if any(
        w in e["reason"] for w in ("it was taken", "capture time", "made from", "JPEG archive")))
    assert s["extras"].get(OTHER_PHOTO, 0) == len(names), s
    assert not s["failures"] and s["errors"] == 0, s
    return names


def dry_then_real(tmp, script, *args):
    """The dry run, then the real one: both name the same photos."""
    rc, dry = run(tmp, script, *args, "--summary-json", "--dry-run")
    assert rc == 0, dry[-3000:]
    rc, out = run(tmp, script, *args, "--summary-json")
    assert refused_photos(dry) == refused_photos(out), (dry[-3000:], out[-3000:])
    return rc, out

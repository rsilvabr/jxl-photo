"""3.0.0-beta2: the proof by the picture against a lossy JXL, and `--provenance adopt`.

One number for a whole picture proves nothing of a dark scan: two linear negatives are
58 dB from each other whatever they show, and the bright holder around them is contrast
enough for a limit set against it. `--provenance adopt --delete-skipped` deleted 6 of 6
such TIFFs, each JXL another photo's, exit 0.

So the pictures are compared in 8 x 8 parts, and in each what the JXL still shows of the
grain must be this file's (_parts_differ). What cannot be told is no proof.
"""
import hashlib
import subprocess

import numpy as np
import pytest
import tifffile

from _r130_helpers import (DELETE, FAST, HOSTILE, OLD, load, needs_tools, relation, run,
                           set_date, summary, tag)

com = load("jxl_photo_common")
ENC = "jxl_tiff_encoder"
H, W = 480, 720


def noise(seed, sd, shape):
    return np.random.default_rng(seed).normal(0, sd, shape)


def photo(seed, h=H, w=W, grain=.012):
    """Photo `seed`, 0 to 1: soft forms, a horizon, things with edges, its own grain."""
    r = np.random.default_rng(seed)
    y, x = np.mgrid[0:h, 0:w].astype(float)
    a = .5 + sum(.09 * np.sin(x / r.uniform(12, 90) + r.uniform(0, 6))
                 * np.cos(y / r.uniform(12, 90) + r.uniform(0, 6)) for _ in range(6))
    a += r.uniform(-.2, .2) * (y > r.uniform(.3, .7) * h)
    for _ in range(12):
        cy, cx, ry, rx = r.uniform(0, h), r.uniform(0, w), r.uniform(8, 90), r.uniform(8, 90)
        a[((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 < 1] += r.uniform(-.25, .25)
    return np.clip(a[..., None] * [1, .9, .8] + noise(seed + 900, grain, (h, w, 3)), .02, .98)


def u16(a):
    return (np.clip(a, 0, 1) * 65535).round().astype(np.uint16)


def around(a, border, holder, light, dark=.004, seed=0):
    """A frame in its dark edge, that in a light holder: both the same for every scan
    but for their noise and where exactly the frame lies."""
    p, q = border + holder, holder
    o = np.full((a.shape[0] + 2 * p, a.shape[1] + 2 * p, 3), float(light))
    o[q:-q, q:-q] = dark
    o += noise(seed + 500, .0008, o.shape)
    y, x = np.random.default_rng(seed).integers(-3, 4, 2)
    o[p + y:p + y + a.shape[0], p + x:p + x + a.shape[1]] = a
    return o


def holes(a, seed):
    """A frame scanned over the film's sprocket holes."""
    o = around(a, 60, 1, .02, .02, seed)
    for x in range(10, o.shape[1] - 50, 80):
        o[12:44, x:x + 46] = o[-44:-12, x:x + 46] = .97
    return o


def negative(seed, light=.04, **k):
    """The linear scan of a negative: inverted, nothing brighter than `light`, with the
    grain of a film."""
    return light * (.12 + .88 * (1 - photo(seed, grain=.04, **k)) ** 1.8)


KINDS = {
    "as it is": photo,
    "dark negative": negative,
    "dark negative in a bright holder": lambda s: around(negative(s), 20, 20, .92, seed=s),
    "small dark frame in a bright mask": lambda s: around(negative(s, h=320, w=480), 16, 110, .92,
                                                          seed=s),
    "dark negative over the sprocket holes": lambda s: holes(negative(s), s),
    "film edge": lambda s: around(photo(s), 30, 20, .92, .03, seed=s),
    "white border": lambda s: around(photo(s), 1, 50, .96, seed=s),
    "grey dark negative": lambda s: negative(s)[..., 1],
    "infrared": lambda s: .7 + noise(s, .005, (H, W)) - .02 * photo(s)[..., 0],
    "8 bits": lambda s: (photo(s) * 255).round().astype(np.uint8),
    "blank frame in a bright holder": lambda s: around(
        .04 + noise(s, .004, (H, W, 3)), 20, 20, .92, seed=0),
}


def picture(kind, seed):
    a = KINDS[kind](seed)
    return a if a.dtype == np.uint8 else u16(a)


def lossy(tmp, a, distance, effort=4):
    """What a JXL of `a` gives back, read as the scripts read it."""
    import imagecodecs
    p = tmp / "x.png"
    p.write_bytes(imagecodecs.png_encode(a))
    subprocess.run(["cjxl", str(p), str(tmp / "x.jxl"), "-d", str(distance), "-e", str(effort),
                    "--quiet"], check=True, timeout=120)
    subprocess.run(["djxl", str(tmp / "x.jxl"), str(tmp / "y.png"), "--quiet"], check=True,
                   timeout=120)
    return com._canon_pixels(imagecodecs.png_decode((tmp / "y.png").read_bytes()))


# ------------------------------------------------------------------ the proof itself

@needs_tools
@pytest.mark.parametrize("kind", KINDS)
def test_two_photos_are_never_one_picture(tmp_path, kind):
    a = [com._canon_pixels(picture(kind, s)) for s in range(1, 5)]
    for distance in (.05, 1):
        for i, x in enumerate(a):
            j = lossy(tmp_path, picture(kind, i + 1), distance)
            for y in a[:i] + a[i + 1:]:
                assert not com._same_picture(y, j, False)
                assert com._parts_differ(y, j)
            assert com._parts_differ(x[::-1, ::-1], j)              # upside down


@needs_tools
@pytest.mark.parametrize("kind", [k for k in KINDS if k != "8 bits"])
def test_the_same_photo_is_proven_at_a_masters_distance(tmp_path, kind):
    x = picture(kind, 1)
    for distance in (.05, .1):
        assert com._parts_differ(x, lossy(tmp_path, x, distance)) is None, distance


@needs_tools
@pytest.mark.parametrize("bits", [8, 16])
def test_an_ordinary_photo_is_proven_at_any_distance_of_an_old_archive(tmp_path, bits):
    for seed in (1, 2, 3):
        x = picture("8 bits" if bits == 8 else "as it is", seed)
        for distance in (.1, .2, .5, 1):
            why = com._parts_differ(com._canon_pixels(x), lossy(tmp_path, x, distance))
            assert why is None, (seed, distance)


@needs_tools
@pytest.mark.parametrize("light", [1, .1])
def test_two_shots_of_one_scene_are_two_pictures(tmp_path, light):
    """The same scene, the same exposure, nothing moved: only the grain is another."""
    still = photo(1, grain=0)
    one, two = (u16(light * (still + noise(s, .012, still.shape))) for s in (1, 2))
    for distance in (.05, .1, .2, .5):
        j = lossy(tmp_path, one, distance)
        assert light != 1 and distance > .1 or com._parts_differ(one, j) is None
        assert com._parts_differ(two, j) and not com._same_picture(two, j, False)


@needs_tools
@pytest.mark.parametrize("part", [(0, 0), (3, 4), (7, 7)])
def test_one_part_of_another_photo_is_enough(tmp_path, part):
    x = u16(negative(1))
    j = lossy(tmp_path, x, .05)
    y, (r, c) = x.copy(), part
    at = np.s_[r * 60:r * 60 + 60, c * 90:c * 90 + 90]
    y[at] = u16(negative(2))[at]
    assert com._parts_differ(x, j) is None and com._parts_differ(y, j)


@needs_tools
def test_what_shows_nothing_proves_nothing(tmp_path):
    """Blank frames, also in a holder with a texture that is the same every time, and a
    JXL that lost all there was."""
    texture = .5 + noise(5, .003, (H, W, 3))
    blank = []
    for s in (1, 2):
        a = texture + noise(s, .0004, texture.shape)
        a[60:-60, 90:-90] = .04 + noise(s + 9, .00005, a[60:-60, 90:-90].shape)
        blank.append(u16(a))
    for distance in (.05, 1):
        j = lossy(tmp_path, blank[0], distance)
        assert com._parts_differ(blank[1], j) and com._parts_differ(blank[0], j)
    flat = [np.full((H, W, 3), v, np.uint16) for v in (2000, 2010)]
    assert com._parts_differ(*flat) and not com._same_picture(*flat, False)
    lost = u16(negative(1, .004))
    assert com._parts_differ(lost, lossy(tmp_path, lost, 5))


def test_a_part_that_is_darker_is_another_picture():
    """Its grain is the file's own: only the means of the tiles say it."""
    a = u16(photo(1))
    a[:160, :240] = np.maximum(a[:160, :240], 12000)
    b = a.astype(int)
    b[:160, :240] -= 12000
    assert com._parts_differ(a, a.copy()) is None
    assert com._parts_differ(a, b.astype(np.uint16))


def test_two_shots_of_a_scene_sharp_almost_everywhere():
    """Most tiles show the scene's own fine detail, the same in both; the flattest ones
    nothing but the noise of each shot."""
    y, x = np.indices((H, W))
    sharp = ((y // 8 + x // 8) % 3 != 0)[..., None]
    scene = 30000 + sharp * noise(1, 2500, (H, W, 3))
    one, two = (np.round(scene + noise(s, 40, scene.shape)).astype(np.uint16) for s in (2, 3))
    kept = np.round(one + noise(4, 4, one.shape)).astype(np.uint16)        # a JXL that kept nearly all
    assert com._parts_differ(one, kept) is None
    assert com._parts_differ(two, kept)


def test_what_is_too_small_or_of_another_shape_proves_nothing():
    a = u16(photo(1))
    near = a ^ 1                                            # another file, the same picture
    assert com._parts_differ(a, near) is None and com._same_picture(a, near, False)
    for cut in (np.s_[:63], np.s_[:, :63], np.s_[:1, :1], np.s_[:0], np.s_[:20, :]):
        assert com._parts_differ(a[cut], near[cut]) and not com._same_picture(a[cut], near[cut],
                                                                              False)
    for cut in (np.s_[:64, :64], np.s_[:71], np.s_[:, :101], np.s_[..., 0], np.s_[..., :2]):
        assert com._parts_differ(a[cut], near[cut]) is None
    for b in (near[:-1], near[..., 0], near.transpose(1, 0, 2)):
        assert com._parts_differ(a, b) and not com._same_picture(a, b, False)
    assert com._parts_differ(a[None], near[None])           # an animation: not told


@needs_tools
def test_the_old_limits_stay(tmp_path):
    """_same_picture lets nothing through that beta 1 refused: a lossless JXL must be
    equal, and a lossy one no further than 30 dB below the picture's contrast."""
    x = picture("as it is", 1)
    assert com._same_picture(x, x, True) and not com._same_picture(x, x ^ 1, True)
    j = lossy(tmp_path, x, 1)
    error = ((x.astype(float) - j) ** 2).mean() / x.astype(float).var()
    assert error > .001 and com._parts_differ(x, j) is None
    assert not com._same_picture(x, j, False)


def test_who_asks_for_the_proof(tmp_path, monkeypatch):
    """Only adopt. Not the check of a JXL this run made, and never the comparison where
    "another picture" lets a TIFF go over the JXL (_old_none_decode_why)."""
    enc = load(ENC)
    a = u16(photo(1))
    t = tmp_path / "a.tif"
    tifffile.imwrite(t, a, photometric="rgb", metadata=None)
    asked = []
    monkeypatch.setattr(enc._common, "_parts_differ", lambda *x: asked.append(1) or "asked")
    monkeypatch.setattr(enc, "_decode_jxl_for_verify", lambda *x, **k: a ^ 1)
    for d, k in ((.1, {}), (1, {}), (1, {"min_psnr": enc._SAME_PICTURE_8BIT_PSNR})):
        assert enc._verify_roundtrip_page(t, 0, t, d, **k)[0]
    assert not asked
    ok, why = enc._verify_roundtrip_page(t, 0, t, .1, min_psnr=enc.ADOPT_MIN_PSNR, proof=True)
    assert asked and not ok and "asked" in why and enc._is_verdict(why)
    assert not enc._verify_roundtrip_page(t, 0, t, 0, min_psnr=35, proof=True)[0]


# ------------------------------------------------------------------ --provenance adopt

HERE = ("--mode", "2", "--distance", "0.1", "--scan-distance", "same", "--eight-bit-distance",
        "same", *FAST)
ADOPT = ("--sync", "--provenance", "adopt", *DELETE, "--summary-json")


def put(path, *pages, date=OLD):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tifffile.TiffWriter(str(path)) as t:
        for a in pages:
            t.write(a, photometric="minisblack" if a.ndim == 2 else "rgb", metadata=None)
    set_date(path, date)


def old_archive(tmp, photos, distance="0.1", split=False):
    """JXLs of `photos` ({name: pages}) as an old version left them: without a record."""
    out = tmp / HOSTILE / "JXL"
    for name, pages in photos.items():
        put(tmp / "first" / name, *pages)
    here = [distance if x == "0.1" else x for x in HERE]
    rc, log = run(tmp, ENC, tmp / "first", out, *here,
                  *(("--multipage-mode", "split_all") if split else ()))
    assert rc == 0, log[-3000:]
    for j in out.glob("*.jxl"):
        ours = [m for m in relation(j) if m.startswith(("jxlphoto-src:", "jxlphoto-srcsum:"))]
        assert len(ours) == 2
        tag(j, *(f"-XMP-dc:Relation-={m}" for m in ours))
    return out


def shas(d):
    return {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in d.iterdir()
            if f.suffix in (".tif", ".jxl")}


DARK = ("dark negative", "dark negative in a bright holder", "small dark frame in a bright mask",
        "grey dark negative")


@needs_tools
@pytest.mark.parametrize("date", [OLD, 60], ids=["older", "newer"])
@pytest.mark.parametrize("scan", [True, False], ids=["scan", "no-adopt-scan"])
def test_adopt_keeps_a_dark_scan_whose_jxl_is_another_photos(tmp_path, scan, date):
    names = [f"{n:04}.tif" for n in range(1, len(DARK) + 1)]
    out = old_archive(tmp_path, {n: [picture(k, 1)] for n, k in zip(names, DARK)})
    was, d = shas(out), tmp_path / HOSTILE / "TIFF"
    for n, k in zip(names, DARK):
        put(d / n, picture(k, 2), date=date)
    tiffs = shas(d)
    rc, log = run(tmp_path, ENC, d, out, *HERE, *ADOPT, "--delete-skipped",
                  *(() if scan else ("--no-adopt-scan",)))
    assert shas(d) == tiffs, log[-3000:]
    flat = " ".join(log.split())
    # A newer one would be written over: it is refused before adopt is asked, with
    # --no-adopt-scan too.
    why = ("nothing proves that it holds this picture" if date == OLD else
           "neither its bytes nor its picture are what that file was made from")
    assert flat.count(why) >= len(names), log[-3000:]
    assert "give the tiff another name, move that jxl to another folder, or choose another output folder" in flat.lower()
    named = {e["file"].replace("\\", "/").rsplit("/", 1)[-1] for e in summary(log)["not_perfect"]}
    assert named == set(names)
    for n in names:                                         # both files, by name
        assert n in log and n.replace(".tif", ".jxl") in log
    if scan or date != OLD:
        assert rc == 1 and shas(out) == was
        assert "pass --no-adopt-scan" not in flat and "drop --delete-source" not in flat


@needs_tools
@pytest.mark.parametrize("distance", ["0.05", "0.1", "1"])
def test_adopt_still_takes_the_photos_own_archive(tmp_path, distance):
    """At a master's distance the TIFF goes, as ever; an archive at 1 is adopted and its
    TIFF kept by MASTER_MAX_DISTANCE."""
    kinds = ("as it is", "film edge", *(DARK if distance != "1" else ()))
    photos = {f"{n:04}.tif": [picture(k, 1)] for n, k in enumerate(kinds, 1)}
    out, d = old_archive(tmp_path, photos, distance), tmp_path / HOSTILE / "TIFF"
    for n, p in photos.items():
        put(d / n, *p)
    rc, log = run(tmp_path, ENC, d, out, *HERE, *ADOPT, "--delete-skipped")
    assert rc == 0 and f"stamped {len(kinds)} of {len(kinds)}" in log, log[-3000:]
    assert len(list(d.iterdir())) == (len(kinds) if distance == "1" else 0), log[-3000:]


@needs_tools
def test_adopt_one_page_of_two_is_another_photos(tmp_path):
    a, b, c = (picture("dark negative", s) for s in (1, 2, 3))
    out = old_archive(tmp_path, {"0001.tif": [a, b], "0002.tif": [a, b]}, split=True)
    d = tmp_path / HOSTILE / "TIFF"
    put(d / "0001.tif", a, c)
    put(d / "0002.tif", a, b)
    rc, log = run(tmp_path, ENC, d, out, *HERE, *ADOPT, "--delete-skipped", "--multipage-mode",
                  "split_all")
    assert rc == 1 and [f.name for f in d.iterdir()] == ["0001.tif"], log[-3000:]


@needs_tools
def test_adopt_a_dark_scan_and_a_lossless_archive(tmp_path):
    """Lossless stays what it was: equal, or refused."""
    a = {f"{s:04}.tif": [picture("blank frame in a bright holder", s)] for s in (1, 2)}
    out, d = old_archive(tmp_path, a, "0"), tmp_path / HOSTILE / "TIFF"
    put(d / "0001.tif", *a["0001.tif"])
    put(d / "0002.tif", *a["0001.tif"])
    rc, log = run(tmp_path, ENC, d, out, *HERE, *ADOPT, "--delete-skipped")
    assert rc == 1 and [f.name for f in d.iterdir()] == ["0002.tif"], log[-3000:]
    assert "pixel-identical" in log

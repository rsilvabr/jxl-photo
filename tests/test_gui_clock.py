"""How far a run is, and how long it still takes (gui/clock.py), with made-up photos and a made-up time.

| what happened                                   | what is said                                                       |
|---|---|
| nothing ended yet                               | nothing                                                            |
| JPEGs ended, TIFFs come                         | the TIFFs by their own work, not by how quick the JPEGs were       |
| the computer is slower than the one measured on | also the kinds that have not come yet are                          |
| a photo failed, or was left alone               | out of the total; nothing is learned from it; the bar never falls  |
| one is at work for longer than it should be     | the others of its kind take longer too, and it is never "nearly 0" |
| another pace                                    | how the kinds stand to each other stays, how quick they are is seen anew |
| the memory holds fewer than there are lanes     | as they will really be made                                        |
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import clock, convert, engine, library  # noqa: E402

ENC, TRA = ("encoder",), ("transcoder", "--force-transcode")


def photo(kind, mp, door=None):
    return clock.work(kind, mp, mp, mp / 2, False, 7, (door or (TRA if kind == "pack" else ENC),))


def play(photos, n, real, cores=8, look=None):
    """A run by itself: real(work, first of its lane) is what a photo takes. look(t, forecast, the truth, clock) at each end."""
    works = {i: w for i, w in enumerate(photos)}
    c, queue, busy, t, said, open_ = clock.Clock(works, cores, n), list(works), {}, 0.0, [], {}
    while queue or busy:
        for lane in range(n):
            if queue and lane not in busy:
                i = queue.pop(0)
                c.begins(i, lane, t, len(queue) + len(busy) + 1)
                first = not set(works[i].doors) <= open_.setdefault(lane, set())
                open_[lane].update(works[i].doors)
                busy[lane] = t + real(works[i], first), i, first
        lane = min(busy, key=lambda k: busy[k][0])
        t, i, first = busy.pop(lane)
        c.ends(i, t, True, first)
        said.append((t, c.left(t, queue), c.progress()))
    return [(at, left, t - at, bar) for at, left, bar in said]


def test_the_jpegs_that_come_first_say_nothing_false_of_the_tiffs():
    """The notebook: 16 JPEGs, then the TIFFs. By pixels alone it said two minutes, and seven and a half they were."""
    for n in (1, 2):
        slow = lambda w, first, n=n: 2.5 * (w.seconds(4 / n) + (clock.start(w.doors) if first else 0))
        for t, left, true, _ in play([photo("pack", 18)] * 16 + [photo("lossy", 24)] * 13 + [photo("lossless8", 24)] * 5, n, slow, cores=4):
            assert t < 10 or true < 60 or 2 / 3 < left / true < 4 / 3, (n, t, left, true)


@pytest.mark.parametrize("wrong", [0.6, 1.6])
def test_a_kind_that_is_not_as_expected_is_learned(wrong):
    """On this computer a TIFF takes longer, or less, beside a JPEG than on the one that was measured."""
    real = lambda w, first: w.seconds(8) * (wrong if w.kind == "lossy" else 1) + (3.5 if first else 0)
    said = play([photo(k, 20) for k in ["pack", "lossy"] * 30], 1, real)
    assert all(0.8 < left / true < 1.25 for _, left, true, _ in said[8:-3])


def test_what_failed_is_no_work():
    c = clock.Clock({i: photo("lossy", 24) for i in range(10)}, 8, 1)
    c.begins(0, 0, 0, 10), c.ends(0, 10, True)
    was, f, left = c.progress(), dict(c.seen), c.left(10, list(range(1, 10)))
    bars = [was]
    for i in range(1, 6):                                                             # five fail in no time
        c.begins(i, 0, 10, 10 - i), c.ends(i, 10.01, False)
        bars.append(c.progress())
    assert c.seen == f and bars == sorted(bars) and c.progress() == pytest.approx(1 / 5)
    assert c.left(10.05, [6, 7, 8, 9]) == pytest.approx(left * 4 / 9, rel=0.02)
    for i in range(6, 10):
        c.begins(i, 0, 11, 10 - i), c.ends(i, 12, False)
    assert c.progress() == 1.0 and c.left(12, []) == 0


def test_all_failed_is_no_division_by_nothing():
    c = clock.Clock({0: photo("pack", 1)}, 8, 1)
    c.begins(0, 0, 0, 1), c.ends(0, 1, False)
    assert c.progress() == 1.0 and clock.Clock({}, 8, 1).progress() == 1.0 and clock.Clock({}, 8, 1).left(0, []) == 0


def test_the_bar_goes_by_the_work_and_never_back():
    said = play([photo("pack", 18)] * 10 + [photo("lossy", 24)] * 10, 4, lambda w, first: w.seconds(2))
    bars = [bar for *_, bar in said]
    assert bars == sorted(bars) and bars[-1] == pytest.approx(1) and bars[9] < 0.25     # half of the photos, and far from half of the work


def test_a_photo_that_takes_longer_than_it_should():
    c = clock.Clock({i: photo("lossy", 24) for i in range(4)}, 8, 1)
    c.begins(0, 0, 0, 4), c.ends(0, 6, True)
    c.begins(1, 0, 6, 3)
    a, b = c.left(8, [2, 3]), c.left(60, [2, 3])
    assert b > 2 * a and c.left(60, []) > 5                                           # 54 seconds so far: not "a moment"


def test_another_pace():
    works = {i: photo("pack" if i % 2 else "lossy", 20) for i in range(40)}
    c = clock.Clock(works, 8, 1)
    t = 0.0
    for i in range(10):                                                              # a TIFF takes here three times what was expected, a JPEG what was expected
        c.begins(i, 0, t, 40 - i)
        t += works[i].seconds(8) * (1 if i % 2 else 3)
        c.ends(i, t, True)
    ratio = c.factor("lossy") / c.factor("pack")
    c.begins(10, 0, t, 30)
    c.turn(2, 8, t + 1)                                                               # Light: from here on
    assert not c.count and not c.seen and ratio > 2
    c.ends(10, t + 50, True)                                                         # begun before
    assert not c.count and not c.seen
    c.begins(11, 0, t + 50, 28), c.ends(11, t + 52, True)
    assert c.count == 1 and c.base["lossy"] * c.factor("lossy") / (c.base["pack"] * c.factor("pack")) == pytest.approx(ratio, rel=0.35)


def test_a_long_queue_is_reckoned_in_one_go(monkeypatch):
    c = clock.Clock({i: photo("pack" if i % 3 else "lossy", 5 + i % 20) for i in range(3000)}, 8, 6)
    c.begins(0, 0, 0, 3000), c.ends(0, 9, True, True)
    c.begins(1, 0, 9, 2999), c.ends(1, 9, False)
    quick = c.left(9, list(range(2, 3000))[-clock.MANY:])
    monkeypatch.setattr(clock, "MANY", 10 ** 6)
    assert quick == pytest.approx(c.left(9, list(range(2, 3000))), rel=0.03)


def test_the_memory_holds_fewer():
    c = clock.Clock({i: photo("lossy", 24) for i in range(9)}, 32, 8)
    c.begins(0, 0, 0, 9), c.ends(0, 6, True)
    eight, two = c.left(6, list(range(1, 9))), c.left(6, list(range(1, 9)), lambda ids: len(ids) <= 2)
    assert two > 2.5 * eight and c.left(6, [1, 2], lambda ids: False) > eight         # not even one: they go one by one, and it comes to an end


def item(name, kind, w=6000, h=4000, treat="", bits=16, scan_d=None):
    i = library.Item(name, f"E:\\x\\{name}", "", 9)
    i.kind, i.w, i.h, i.treat, i.bits, i.scan_d = kind, w, h, treat, bits, scan_d
    return i


@pytest.mark.parametrize("task,opts,it,kind,scripts", [
    ("masters", {}, item("a.tif", "tiff"), "lossy", [engine.ENCODER]),
    ("masters", {"d": 0}, item("a.tif", "tiff"), "lossless", [engine.ENCODER]),
    ("masters", {}, item("a.tif", "tiff", treat="8bit", bits=8), "lossless8", [engine.ENCODER]),
    ("masters", {"d": 0.5}, item("a.tif", "tiff", treat="8bit", bits=8), "lossy", [engine.ENCODER]),
    ("masters", {}, item("a.tif", "tiff", treat="scan", scan_d=0.0), "scan", [engine.ENCODER]),
    ("masters", {}, item("a.tif", "tiff", treat="scan"), "lossy", [engine.ENCODER]),       # the scripts' settings make no difference for scans
    ("masters", {"scan": 0.1}, item("a.tif", "tiff", treat="scan", scan_d=0.0), "lossy", [engine.ENCODER]),
    ("masters", {}, item("a.png", "png", bits=8), "lossless8", [engine.TRANSCODER]),
    ("masters", {}, item("a.jpg", "jpeg", bits=8), "pack", [engine.TRANSCODER]),
    ("pack", {}, item("a.jpg", "jpeg", bits=8), "pack", [engine.TRANSCODER]),
    ("light", {}, item("a.tif", "tiff"), "lossy", [engine.ENCODER]),                       # made in one step
    ("light", {"d": 1}, item("a.png", "png", bits=8), "lossy", [engine.TRANSCODER]),
    ("srgb", {"format": "jpeg"}, item("a.tif", "tiff"), "tiff jpeg", [engine.ENCODER, engine.TRANSCODER]),
    ("phone", {}, item("a.jpg", "jpeg", bits=8), "jpeg jxl", [engine.TRANSCODER, engine.RECOMPRESSOR]),
    ("srgb", {"format": "png"}, item("a.jxl", "jxl", treat="pixels"), "jxl png", [engine.TRANSCODER]),
    ("tiff", {}, item("a.jxl", "jxl", treat="pixels"), "tiff", [engine.DECODER]),
    ("jpeg", {}, item("a.jxl", "jxl", treat="jpeg", bits=8), "unpack", [engine.TRANSCODER]),
])
def test_what_is_really_done_with_a_photo(task, opts, it, kind, scripts):
    p = convert.Plan([], task, opts, "E:\\out", {})
    assert convert.done_with(p, it)[0] == kind and [d[0] for d in convert.done_with(p, it)[1]] == scripts
    w = convert.work_of(p, it)
    assert w.seconds(8) > 0 and w.kind == kind
    p.prove.add(it.id)
    assert convert.done_with(p, it)[0] == "unpack"


def test_a_photo_whose_size_nobody_knows_is_some_work():
    p = convert.Plan([], "masters", {}, "E:\\out")
    it = item("a.tif", "tiff", 0, 0)
    it.size = 100 << 20
    assert convert.work_of(p, it).seconds(8) > 3


@pytest.mark.parametrize("effort", range(1, 10))
def test_every_effort_has_its_work(effort):
    assert clock.work("lossy", 24, 24, 140, False, effort, ()).seconds(8) > 0


def test_scripts_that_stand_idle():
    other = ("transcoder", "--force-convert")
    c = clock.Clock({0: photo("lossy", 9), 1: photo("lossless8", 9, other), 2: photo("lossy", 9), 3: photo("pack", 9), 4: photo("lossy", 9)}, 8, 2)
    assert c.idle(0) == 0
    c.begins(0, 0, 0, 5), c.ends(0, 5, True), c.begins(1, 0, 5, 4)
    assert c.idle(2) == 1                                                             # the encoder of the lane that makes a PNG now
    c.begins(3, 1, 5, 3), c.ends(3, 6, True)
    assert c.idle(2) == 1                                                             # one that packs JPEGs holds next to nothing
    c.begins(2, 1, 6, 2), c.ends(2, 9, True)
    assert c.idle(4) == 1                                                             # the next photo takes the one that is free
    c.turn(1, 1, 9), c.leaves(1)
    assert c.idle(4) == 1 and list(c.lanes) == [0]


def test_a_jpeg_that_is_packed_goes_by_its_bytes():
    """19 megapixels in 3 MB took 0.45 seconds, 19 in 13 MB 1.05, 30 in 21 MB 1.4."""
    took = lambda mb: clock.work("pack", 19, 19, mb, False, 7, ()).seconds(4)
    assert all(took(mb) == pytest.approx(s, rel=0.3) for mb, s in ((3.3, 0.45), (1.8, 0.24), (9.6, 0.92), (13, 1.05), (20.8, 1.4)))

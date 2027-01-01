"""Photos by the memory they need (gui/fits.py, pace.py): with made-up photos and a made-up memory.

| the photo that is next                           | what happens                                              |
|---|---|
| there is room beside those at work               | it begins                                                 |
| there is none                                    | it waits, and no smaller one goes before it               |
| nothing else of ours is at work                  | it begins, whatever the memory says                       |
| there was room, but the memory is gone now       | it waits until a photo ends or the memory comes back      |
| it waits, and: a photo ends; Pause; Stop; Stop now; a press of the pace; the memory comes back | each wakes what waits |
| nobody can say what is free, or no limit is wanted | nothing is asked                                        |
| memory was missing at the press, and is back     | after a photo the number goes up, by a quarter at least (pace.py: again); a number the user named is not passed |

The page says how many really work, and at the end the most there were. The scripts are told the
number of the run, and not that of this instant: it would start the encoder anew each time.
"""
import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import convert, engine, fits, memory, pace  # noqa: E402
from test_gui_lanes import until  # noqa: E402
from test_gui_pace import Play, fresh  # noqa: E402, F401

GB, FREE = 1 << 30, fits.free
RULE = {"share": [1.0, 1.0], "unknown": 60_000_000, "lossy": 66, "lossless": 66, "copy": 0, "side": 0}


def rule(**k):
    return {**RULE, **k}


# --- the reckoning -------------------------------------------------------------------------------

def of(monkeypatch, sizes, room, cores=8, kind="lossy", **k):
    monkeypatch.setattr(fits, "free", lambda: room if isinstance(room, tuple) or room is None else (int(room * GB), int(room * GB)))
    return fits.Fits(rule(**k), {i: (int(mp * 1e6), int(mp * 1e6), kind, 1) for i, mp in enumerate(sizes)}, cores)


def test_one_huge_photo_takes_the_place_of_several_and_not_of_all(monkeypatch):
    f = of(monkeypatch, [68] + [12] * 40, 16)
    as_before = int(16 * GB // (68e6 * 66))                                          # each as if it were the largest
    assert as_before == 3 and f.most(16) >= 10
    small = max(n for n in range(1, 41) if f.together(range(1, n + 1)))
    beside = max(n for n in range(1, 41) if f.together(range(n)))
    assert small >= 10 and small - 6 <= beside - 1 < small


def test_photos_of_one_size_are_as_many_as_before(monkeypatch):
    for mp in (24, 45, 68):
        assert of(monkeypatch, [mp] * 30, 16).most(16) == max(1, int(16 * GB // (mp * 66e6)))


@pytest.mark.parametrize("kind,cores,scripts,mp,commit,physical", [                  # measured on 26 December 2026: the peak of all programs of one photo, in MiB
    ("lossy", 32, 1, 1.5, 1023, 228), ("lossy", 32, 1, 24.33, 1813, 972), ("lossless", 32, 1, 72.98, 3152, 2433), ("lossy", 4, 1, 1.5, 381, 226),
    ("scan", 32, 1, 68.22, 2027, 1283), ("scan", 32, 1, 24.33, 1989, 1251), ("scan", 32, 1, 48.65, 2972, 1974), ("lossy", 32, 1, 24.33, 1835, 989),
    ("pack", 32, 1, 1.5, 160, 184), ("pack", 32, 1, 30.43, 1816, 990), ("pack", 32, 1, 72.98, 4037, 1611), ("lossless8", 32, 1, 72.98, 2568, 1846), ("lossless8", 32, 1, 1.5, 905, 170), ("lossless8", 4, 1, 1.5, 258, 168),
    ("tiff jpeg", 32, 2, 48.65, 2575, 1775), ("tiff jxl", 32, 2, 48.65, 3658, 2044), ("tiff jxl", 32, 2, 72.98, 4393, 2783), ("tiff", 32, 1, 24.08, 1498, 758),
])
def test_no_estimate_is_below_what_was_measured(monkeypatch, kind, cores, scripts, mp, commit, physical):
    monkeypatch.setattr(fits, "free", lambda: (GB, GB))
    need = fits.Fits(rule(), {0: (int(mp * 1e6), int(mp * 1e6), kind, scripts)}, cores).needs[0]
    assert need[0] >= commit * 2 ** 20 and need[1] >= physical * 2 ** 20, [n / 2 ** 20 for n in need]


def test_an_effort_that_takes_the_whole_picture_at_once(monkeypatch):
    small, large = of(monkeypatch, [24] * 9, 40), of(monkeypatch, [24] * 9, 40, lossy=346)
    assert small.most(9) == 9 and large.most(9) == 5 and large.needs[0][0] >= 7675 * 2 ** 20      # measured at distance 1, effort 9
    assert of(monkeypatch, [24] * 9, 40, kind="lossless", lossy=346).most(9) == 9                 # those that stay without loss do not take it


def test_which_memory_and_how_much_of_it(monkeypatch):
    sizes = [45] * 30
    assert of(monkeypatch, sizes, (10 * GB, 40 * GB)).most(16) < of(monkeypatch, sizes, (40 * GB, 40 * GB)).most(16)
    assert of(monkeypatch, sizes, (10 * GB, 40 * GB), share=[0, 1.0]).most(16) == of(monkeypatch, sizes, (40 * GB, 40 * GB)).most(16)
    assert of(monkeypatch, sizes, 40, share=[0.5, 0.5]).most(16) == of(monkeypatch, sizes, 20).most(16)
    assert of(monkeypatch, sizes, 1, share=[0, 0]).most(16) == 16 == of(monkeypatch, sizes, None).most(16)      # no limit; nobody can say
    assert of(monkeypatch, sizes, 0.1).most(16) == 1 and of(monkeypatch, [], 1).most(4) == 1
    assert of(monkeypatch, [0], 1).needs[0] == of(monkeypatch, [60], 1).needs[0]     # a size nobody knows is a large one


def test_what_the_run_has_is_free_to_it(monkeypatch):
    monkeypatch.setattr(fits, "free", lambda: (4 * GB, 4 * GB))
    photos = {i: (45_000_000, 0, "lossy", 1) for i in range(20)}
    assert fits.Fits(rule(), photos, 8).most(16) == 1 and fits.Fits(rule(), photos, 8, held=(12 * GB, 12 * GB)).most(16) == 5


def test_now(monkeypatch):
    f, asked = of(monkeypatch, [45] * 20, 32), []
    held = lambda: (asked.append(1), (0, 0))[1]
    assert f.now([0, 1, 2], 0, held)
    monkeypatch.setattr(fits, "free", lambda: (5 * GB, 5 * GB))
    assert f.now([0, 1, 2], 0, held) and len(asked) == 1                             # a reading holds for a moment
    f.at = -9
    assert not f.now([0, 1, 2], 0, held) and f.now([0], 0, held)
    f.at = -9
    assert f.now([0, 1, 2], 0, lambda: (5 * GB, 5 * GB))                             # the rest is what the photos at work took themselves
    f.read = [int(9 * GB)] * 2
    assert f.now([0, 1], 0, held) and not f.now([0, 1], 14, held)                    # fourteen scripts that wait keep what they have
    monkeypatch.setattr(fits, "free", lambda: None)
    f.at = -9
    assert f.now(range(20), 0, held)


def test_the_real_memory_is_read():
    if os.name == "nt":
        commit, physical = FREE()
        assert commit > 1 << 20 and physical > 1 << 20


def test_what_the_scripts_say():
    ask = lambda task="masters", d=0.1, e=7, **k: engine.probe.ask(op="lanes", task=task, d=d, e=e, **k)
    a = ask()
    assert a["share"] == [1.0, 1.0] and a["lossy"] == a["lossless"] == fits.USUAL and not a["copy"] and a["unknown"] > 1e7
    assert ask(d=1, e=9)["lossy"] > 4 * a["lossy"] and ask(d=1, e=9)["lossless"] == a["lossless"]
    assert ask(share=0.5)["share"] == [0.5, 0.5] and ask(which="commit")["share"] == [1.0, 0] and ask(share=2, which="physical")["share"] == [0, 2.0]
    assert ask() == a                                                                # nothing of it stays behind
    c = ask("phone", d=1, e=9)
    assert c["copy"] > 300 and c["lossless"] == fits.USUAL and c["side"] > 0


def test_a_plan_asks_once_and_knows_each_photo(monkeypatch, tmp_path):
    from test_gui_lanes import photos
    items = photos(tmp_path / "in", 5)
    items[0].w, items[0].h = 10000, 6800
    monkeypatch.setattr(fits, "free", lambda: (20 * GB, 20 * GB))
    p = convert.Plan(items, "masters", {"d": 0.5, "lanes": 5}, str(tmp_path / "out"))
    assert convert.lanes_that_fit(p, 5) == 5 and p.fits.needs[items[0].id][1] == 68_000_000 * 66
    p.held = [40 * GB, 40 * GB]
    convert.lanes_that_fit(p, 5)
    assert p.fits.room == [60 * GB, 60 * GB]
    p = convert.Plan(items, "phone", {"lanes": 5}, str(tmp_path / "out"))
    assert convert.copied(p.opts, items[0]) == int(3072 * 3072 * 0.68) and convert.lanes_that_fit(p, 5) == 5
    monkeypatch.setattr(engine.probe, "ask", lambda **q: (_ for _ in ()).throw(RuntimeError("no answer")))
    assert convert.lanes_that_fit(p, 5) == 5 and p.fits is None
    pace.use({"limit": False})
    assert convert.lanes_that_fit(p, 5) == 5 and p.fits is None


# --- a run ---------------------------------------------------------------------------------------------

class Tight(Play):
    """needs: what each photo takes, in GB, in the order of the queue. self.free: the memory there is now for us, with what
    the run has: one number, as somebody else takes some or gives it back."""

    def __init__(self, monkeypatch, tmp, needs, room, **use):
        self.free = room
        monkeypatch.setattr(fits, "OLD", 0.0)
        monkeypatch.setattr(fits, "free", lambda: (int(self.free * GB), int(self.free * GB)))
        monkeypatch.setattr(pace, "held", lambda pids: [0, 0])
        super().__init__(monkeypatch, tmp, len(needs), lambda: 99, needs=needs, **use)

    def begun(self):
        return list(self.run.active)


@pytest.fixture
def tight(monkeypatch, tmp_path):
    made = []

    def f(needs, room, **use):
        def that_fit(plan, n):
            x = fits.Fits(RULE, {}, 1)
            x.script = 0, 0
            x.needs = {i.id: (int(g * GB),) * 2 for (i, _, _), g in zip(plan.todo, needs)}
            plan.fits = x
            return x.most(n)
        real = Play.__init__

        def init(self, mp, tmp, total, fit, needs=None, **use):
            patch = mp.setattr
            keep = type("M", (), {"setattr": staticmethod(lambda o, name, v: patch(o, name, that_fit if name == "lanes_that_fit" else v))})
            real(self, keep, tmp, total, fit, **use)
        monkeypatch.setattr(Play, "__init__", init)
        made.append(Tight(monkeypatch, tmp_path, needs, room, **{"n": 8, **use}))
        monkeypatch.setattr(Play, "__init__", real)
        return made[-1]
    yield f
    for p in made:
        p.free = 999
        p.let(99)
        p.run.cancel()


def names(p):
    return [int(i[1:]) for i in p.begun()]


def test_a_large_one_waits_for_its_room_and_nobody_goes_before_it(tight):
    p = tight([1, 1, 1, 1, 6, 1, 1, 1, 1, 1], 8)
    p.settles(4, 0)                                                                  # the sixth and the others would fit; they wait behind it
    x, r = p.pace(), p.run.public()
    assert names(p) == [0, 1, 2, 3] and (x["phase"], x["now"], r["lanes"], r["asked"]) == ("few", 4, 4, 8)
    p.let(1)
    p.settles(3, 1)
    p.let(1)
    p.settles(5, 2) if p.at == 5 else p.settles(3, 2)
    until(lambda: 4 in names(p))
    assert sum([6 if i == 4 else 1 for i in names(p)]) <= 8
    p.end()
    assert len(p.made) == 10 and set(p.shares) == {8}                                # the scripts were told one number from the first photo to the last
    r = p.run.public()
    assert r["asked"] == 8 and r["lanes"] == p.run.peak < 8 and memory.of_convert(p.run)["opts"]["lanes"] == p.run.peak


def test_one_that_never_fits_goes_alone(tight):
    p = tight([1, 50, 1, 1], 4)
    p.settles(1, 0)
    p.let(1)
    until(lambda: names(p) == [1])
    p.settles(1, 1)
    p.let(1)
    until(lambda: names(p) == [2, 3])
    p.end()
    assert len(p.made) == 4


def test_the_memory_falls_in_the_middle_and_comes_back(tight):
    p = tight([1] * 20, 8)
    p.settles(8, 0)
    assert p.pace()["phase"] == ""
    p.free = 3.5
    p.let(1)
    p.settles(7, 1)
    x = p.pace()
    assert (x["phase"], x["now"], x["at"], x["why"]) == ("few", 7, 7, "")
    p.let(4)
    p.settles(3, 5)
    p.let(1)
    p.settles(3, 6)                                                                  # three at a time now
    p.free = 0
    p.let(3)
    p.settles(1, 9)                                                                  # and one always goes
    p.free = 8
    p.settles(8, 9)                                                                  # nobody of ours ended: the memory is looked at by itself
    assert p.pace()["phase"] == ""
    p.end()
    assert len(p.made) == 20 and p.run.public()["lanes"] == 8


def test_stopped_while_one_waits(tight):
    p = tight([3, 3, 3, 3, 3], 7)
    p.settles(2, 0)
    began = time.monotonic()
    p.run.cancel()
    until(lambda: p.run.taking == 2, 5)
    assert time.monotonic() - began < 0.9                                            # woken, not looked at again a second later
    p.end()
    assert len(p.made) == 2 and len(p.run.queue) == 3


def test_stop_now_while_one_waits(tight):
    p = tight([3, 3, 3], 7)
    p.settles(2, 0)
    p.run.cancel()
    p.run.cancel(now=True)
    p.end()
    assert p.run.killed and len(p.run.queue) + len(p.run.cut) + len(p.made) >= 3


def test_paused_while_one_waits(tight):
    p = tight([3, 3, 3, 3, 3], 7)
    p.settles(2, 0)
    p.run.pause()
    p.let(2)
    p.settles(0, 2)                                                                  # there is room, and nothing begins
    assert p.pace()["phase"] != "few" or p.run.n < p.run.asked
    p.run.resume()
    p.settles(2, 2)
    p.end()
    assert len(p.made) == 5


def test_the_pace_is_pressed_while_one_waits(tight):
    p = tight([3] * 12, 10, n=4)
    p.settles(3, 0)
    p.free = 13
    p.run.change({"n": 6})                                                           # the memory is asked anew
    p.settles(4, 0)
    p.run.change({"n": 2})
    until(lambda: p.run.taking <= 4, 5)
    p.let(3)
    p.settles(2, 4) if len(p.made) == 4 else until(lambda: p.at <= 2)
    p.end()
    assert len(p.made) == 12 and not p.run.failed


@pytest.fixture
def soon(monkeypatch):
    monkeypatch.setattr(pace, "AGAIN", 0.0)


def test_the_memory_was_missing_at_the_press_and_comes_back(tight, soon):
    p = tight([1] * 40, 2)
    p.settles(2, 0)
    assert (p.run.n, p.pace()["phase"]) == (2, "few")
    p.free = 2.9
    p.let(1)
    p.settles(2, 1)
    assert p.run.n == 2                                                              # not enough for one more
    p.free = 8
    p.let(1)
    p.settles(8, 2)
    x = p.pace()
    assert (p.run.n, x["phase"], x["n"], x["now"]) == (8, "", 8, 8) and set(p.shares) == {2, 8}
    p.free = 99
    p.let(3)
    p.settles(8, 5)                                                                  # eight were asked for, by number
    assert p.run.n == 8 and p.run.ahead() > 0
    p.end()
    assert len(set(p.made)) == 40 == len(p.made)


def test_the_encoders_do_not_start_anew_for_each_bit_of_memory(tight, soon):
    p = tight([1] * 120, 4, n=16)
    p.settles(4, 0)
    for done in range(1, 60):
        p.free = 4 + done / 4
        p.let(1)
        until(lambda n=done: len(p.made) == n and p.at == min(p.run.n, 16))
    told = list(dict.fromkeys(p.shares))
    assert told == sorted(told) and len(told) <= 9 and told[-1] >= 13                # it never falls, and each step is worth the new start
    p.end()


def test_a_choice_by_its_name_follows_the_memory_and_a_number_does_not(tight, soon, monkeypatch):
    for how, press, ends in (("normal", None, 8), ("normal", {"n": 3}, 3), ("own", None, 2)):
        monkeypatch.setattr("gui.compare.free_memory", lambda: 8 << 30)
        p = tight([1] * 40, 2, how=how, n=2)
        assert p.run.n == 2 == p.run.three["normal"][0]
        p.settles(2, 0)
        monkeypatch.setattr("gui.compare.free_memory", lambda: 40 << 30)
        p.free = 30
        if press:
            p.run.change(press)
        p.let(2)
        p.settles(ends, 2)
        x = p.pace()
        assert (p.run.n, x["how"], x["n"]) == (ends, "normal" if ends == 8 else "own", ends)
        assert x["three"]["normal"][0] == (8 if how == "normal" and not press else x["three"]["normal"][0])
        p.end()


@pytest.mark.parametrize("n, priority", [(1, "normal"), (2, "normal"), (1, "low")])
def test_a_number_that_was_saved_stays_one_where_normal_is_the_same_just_now(monkeypatch, tight, soon, n, priority):
    """It was typed on a day with more memory. Now Normal (or Light) happens to be that number: called so, and not passed."""
    gb = 8 if n == 2 else 5
    monkeypatch.setattr("gui.compare.free_memory", lambda: gb << 30)
    pace.use({"how": "own", "n": n, "priority": priority})
    x = pace.now()
    p = tight([1] * 40, 30, how=x["how"], n=x["n"], priority=priority)
    assert x["how"] in ("normal", "light") and not p.run.named
    p.settles(n, 0)
    monkeypatch.setattr("gui.compare.free_memory", lambda: 60 << 30)
    p.let(2)
    p.settles(n, 2)
    assert p.run.n == n
    p.end()


def test_one_that_waited_for_a_room_that_was_small_at_the_press(tight, soon):
    p = tight([1, 5, 1, 1, 1], 4, n=2)
    p.settles(1, 0)                                                                  # five beside one did not fit into four
    p.free = 9
    p.let(1)
    p.settles(2, 1)
    p.end()


def test_no_look_at_the_memory_that_nobody_needs(tight, soon, monkeypatch):
    looks = []
    p = tight([1] * 12, 2)
    p.settles(2, 0)
    monkeypatch.setattr(pace, "AGAIN", 60)
    real = p.run.plan.fits.again
    p.run.plan.fits.again = lambda h: (looks.append(1), real(h))
    p.free = 20
    p.let(3)
    p.settles(2, 3)
    assert not looks                                                                 # too soon after the last one
    monkeypatch.setattr(pace, "AGAIN", 0.0)
    p.run.pause()
    p.let(2)
    p.settles(0, 5)
    assert not looks and p.run.n == 2
    p.run.resume()
    p.settles(2, 5)
    p.let(1)
    p.settles(6, 6)
    assert looks
    p.end()


def test_a_photo_that_ends_wakes_the_next(tight):
    p = tight([3] * 9, 7)
    p.settles(2, 0)
    for n in range(1, 6):
        began = time.monotonic()
        p.let(1)
        until(lambda: p.at == 2 and len(p.made) == n, 5)
        assert time.monotonic() - began < 0.9
    p.end()


def test_the_time_that_is_left_knows_of_it(tight):
    p = tight([3] * 9, 7)
    p.settles(2, 0)
    p.let(1)
    p.settles(2, 1)
    two = p.run.ahead()
    p.run.plan.fits.needs = {i: (0, 0) for i in p.run.plan.fits.needs}
    assert two >= p.run.ahead()


def test_every_order_ends_and_never_holds_more_than_there_is(tight):
    import random
    dice = random.Random(3)
    needs = [dice.choice([0.5, 1, 1, 2, 5, 9]) for _ in range(60)]
    p, seen = tight(needs, 10, n=16), []
    while len(p.made) < 60:
        now = names(p)
        seen.append(now)
        with p.run.cond:
            now = names(p)
            assert len(now) <= 1 or sum(needs[i] for i in now) <= 10
        p.let(1) if now else time.sleep(0.005)
    p.end()
    assert len(set(p.made)) == 60 and max(map(len, seen)) > 3

"""How much of the computer to use (gui/pace.py): Light, Normal, Full, or numbers of one's own.

The choice, remembered once for Convert and Settings:

| what is saved or pressed                         | what holds                                             |
|---|---|
| nothing, or nonsense                             | Normal, 16 at most, the memory as the scripts say      |
| one of the three                                 | its numbers for the photos in question                 |
| another number or priority                       | "own", with both numbers                               |
| numbers that are those of one of the three       | that one again                                         |
| "at most": 16, all, a number                     | the end of every number; never more than the cores     |
| the memory: nothing chosen                       | what the scripts' own settings say, and it is shown    |
| the memory: the very value of the scripts        | theirs, also when they change                          |
| the scripts have not answered yet                | "not known", no value                                  |
| masters and copies are set differently           | both are said, until one share and one memory hold for both; what is chosen then holds for both, also the very value of the masters |

A press while a run goes on. The priority: always at once, for every program of the run.
The number:

| the run                                          | fewer                         | more                                  |
|---|---|---|
| photos at work                                   | they finish, one lane less each | the memory is asked, new ones begin  |
| the memory holds fewer than that                 | -                             | as many as fit, and it is said        |
| nobody can tell what the memory holds            | -                             | as asked for                          |
| paused                                           | lanes that wait leave         | new ones wait too                     |
| stopping, or no photo is left to begin           | only the priority             | only the priority                     |
| over                                             | nothing                       | nothing                               |
| no room for the passing files of so many         | -                             | as many as have room, and it is said  |
| stopping, and "Stop now"                         | all programs end at once; what was at work counts as not made, and the next run makes it |  |
| pressed again before it was so                   | the later press holds         | the later press holds                 |

The remembered choice stays what it was. In Sync only the priority is changed, at once; a look is not touched.
"""
import ctypes
import json
import os
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import convert, engine, fits, library, pace, paths, server, shell  # noqa: E402
from test_gui_lanes import needs, photos, picture, until  # noqa: E402

windows = pytest.mark.skipif(os.name != "nt", reason="Windows")
OF = {v: k for k, v in pace.PRIORITIES.items()}


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(convert.os, "cpu_count", lambda: 32)
    monkeypatch.setattr("gui.compare.free_memory", lambda: 40 << 30)
    monkeypatch.setattr(fits, "free", lambda: (80 << 30, 80 << 30))                  # (what others use of this computer now is nothing to these tests)
    monkeypatch.setattr(pace, "said", None)
    pace.photos.update(px=0, task="")
    pace.use({})
    yield
    pace.use({})


# --- the choice ----------------------------------------------------------------------------------

@pytest.mark.parametrize("saved", [None, {}, [], "x", {"how": "fast"}, {"how": "own"}, {"how": "own", "n": 0, "priority": "low"}, {"how": "own", "n": 4, "priority": "high"},
                                   {"most": -1}, {"most": "every"}, {"limit": 1, "share": 9, "which": "disk"}, {"share": True, "most": True}])
def test_what_makes_no_sense_is_nothing_chosen(saved):
    assert pace.clean(saved) == pace.USUAL


def test_what_was_chosen_is_kept():
    x = {"how": "own", "n": 14, "priority": "low", "most": "all", "limit": True, "share": 1.2, "which": "commit"}
    assert pace.clean(x) == x == pace.clean(json.loads(json.dumps(pace.clean(x))))


@pytest.mark.parametrize("cores,free,three", [(1, 1, (1, 1, 1)), (4, 8, (1, 1, 2)), (8, 8, (1, 2, 4)), (16, 16, (2, 4, 8)), (24, 40, (2, 6, 12)), (32, 40, (2, 8, 12)), (32, 3, (1, 1, 12)), (40, 40, (2, 8, 15)), (64, 99, (2, 8, 16))])
def test_the_three_follow_the_machine(monkeypatch, cores, free, three):
    monkeypatch.setattr(convert.os, "cpu_count", lambda: cores)
    monkeypatch.setattr("gui.compare.free_memory", lambda: free << 30)
    x = pace.numbers(45_000_000, "masters")
    assert tuple(x[k][0] for k in ("light", "normal", "full")) == three and [x[k][1] for k in ("light", "normal", "full")] == ["low", "normal", "normal"]
    small = pace.numbers(3_000_000, "masters")
    assert small["full"][0] == min(16, cores) and small["normal"] == x["normal"]      # small photos leave cores idle
    assert pace.numbers(12_000_000, "pack")["full"] == pace.numbers(45_000_000, "pack")["full"] == small["full"]      # and so does a JPEG that is packed, of any size
    pace.use({"most": "all"})
    assert pace.numbers(45_000_000, "masters")["full"][0] <= max(12, cores * 3 // 8) and pace.numbers(3_000_000, "masters")["full"][0] == cores
    pace.use({"most": 2})
    assert all(n <= 2 for n, _ in pace.numbers(3_000_000, "masters").values())


def test_numbers_of_one_of_the_three_are_that_one():
    three = pace.numbers()
    own = pace.step(pace.now(), {"n": 14}, three)
    assert own == {"how": "own", "n": 14, "priority": "normal"}
    assert pace.step(own, {"priority": "low"}, three) == {"how": "own", "n": 14, "priority": "low"}
    assert pace.step({"how": "own", "n": 2, "priority": "normal"}, {"priority": "low"}, three)["how"] == "light"
    assert pace.step(own, {"n": 8}, three)["how"] == "normal" and pace.step(own, {"n": 12}, three)["how"] == "full"
    assert pace.step(own, {"how": "light"}, three) == {"how": "light", "n": 2, "priority": "low"}
    assert pace.step(own, {"n": 99}, three)["n"] == 16 and pace.step(own, {"n": -5}, three)["n"] == 1
    assert pace.step(own, {"n": True, "priority": "realtime", "how": "own"}, three) == own
    same = {"light": (1, "normal"), "normal": (1, "normal"), "full": (1, "normal")}      # one core: all three are one, and the one that was pressed stays lit
    assert pace.step(own, {"how": "full"}, same)["how"] == "full" and pace.step({"how": "full", "n": 1, "priority": "normal"}, {"n": 1}, same)["how"] == "full"


@pytest.fixture
def app():
    a = server.App(shell.NoShell())
    a.about_known.wait(60)
    yield a
    a.close()


def ask(app, **b):
    return app.call("computer", b)


def test_one_value_for_convert_and_settings(app, monkeypatch):
    s = app.get_state({})["computer"]
    assert (s["how"], s["most"], s["usual"], s["cores"], s["most_is"]) == ("normal", 16, 16, 32, 0) and s["three"]["normal"][0] == s["n"]
    assert ask(app, how="light")["how"] == "light"
    saved = json.loads(paths.settings_file().read_text("utf-8"))["computer"]
    assert saved["how"] == "light" and server.App._load_settings(app)["computer"] == saved
    assert ask(app, n=14)["how"] == "own" and app.settings["computer"]["n"] == 14
    assert ask(app, how="normal", n=3)["how"] == "normal"                             # the name wins
    for most, end in (("all", 32), (24, 24), (99, 32), (1, 1), (16, 16)):
        r = ask(app, most=most)
        assert r["most"] == end and convert.lanes_most() == end and (r["most_is"] == 0) == (most == 16)
    ask(app, most="all"), ask(app, n=30), ask(app, most=16)
    r = ask(app)
    assert (r["how"], r["n"]) == ("own", 16)
    pace.photos.update(task="pack")
    assert (ask(app)["how"], ask(app)["n"]) == ("full", 16)                           # the end came down to a number of the three, for photos that small


def test_the_memory_is_the_scripts_until_something_is_chosen(app, monkeypatch):
    real = engine.probe.ask(op="about")["memory"]
    assert real["masters"] == [1.0, "both"] == real["copies"]
    assert ask(app)["memory"] == {"limit": True, "share": 1.0, "which": "both", "copies": None} and pace.asks() == {}
    pace.heard({"memory": {"masters": [0.8, "commit"], "copies": [0.8, "commit"]}})
    assert ask(app)["memory"] == {"limit": True, "share": 0.8, "which": "commit", "copies": None}
    assert ask(app, share=1.2)["memory"]["share"] == 1.2 and pace.asks() == {"share": 1.2}
    assert ask(app, which="physical")["memory"]["which"] == "physical" and pace.asks() == {"share": 1.2, "which": "physical"}
    assert ask(app, limit=False)["memory"]["limit"] is False and pace.asks() is None
    assert ask(app, limit=True)["memory"] == {"limit": True, "share": 1.2, "which": "physical", "copies": None}
    ask(app, share=0.8, which="commit")
    assert pace.asks() == {} and app.settings["computer"] == pace.USUAL                # theirs again, also when they change
    pace.use({})
    pace.heard({"memory": {"masters": [0.5, "both"], "copies": [1.0, "both"]}})
    assert ask(app)["memory"] == {"limit": True, "share": 0.5, "which": "both", "copies": {"share": 1.0, "which": "both"}}
    pace.heard({"memory": {"masters": [0.0, "both"], "copies": [0.0, "both"]}})        # the scripts do not limit
    assert ask(app)["memory"]["limit"] is False and pace.asks() == {}
    assert ask(app, limit=True)["memory"]["share"] == 1.0 and pace.asks() == {"share": 1.0}
    ask(app, share=0.7)
    assert ask(app, limit=False)["memory"]["limit"] is False and app.settings["computer"] == pace.USUAL


ALIKE = {"limit": True, "copies": None}


@pytest.mark.parametrize("masters,copies,press,says,asked", [
    ([0.5, "both"], [1.2, "both"], {}, {"share": 0.5, "copies": {"share": 1.2, "which": "both"}}, {}),
    ([0.5, "both"], [1.2, "both"], {"which": "physical"}, {"share": 0.5, "which": "physical", "copies": {"share": 1.2, "which": "physical"}}, {"which": "physical"}),
    ([0.5, "both"], [0.0, "both"], {"which": "physical"}, {"share": 0.5, "copies": {"share": 0, "which": ""}}, {"which": "physical"}),
    ([0.5, "both"], [1.2, "both"], {"share": 0.5}, {"share": 0.5, **ALIKE}, {"share": 0.5}),                       # the very value of the masters
    ([0.5, "both"], [1.2, "both"], {"share": 1.2}, {"share": 1.2, **ALIKE}, {"share": 1.2}),
    ([0.5, "commit"], [0.5, "both"], {"share": 0.5}, {"which": "commit", "copies": {"share": 0.5, "which": "both"}}, {}),
    ([0.5, "commit"], [0.5, "both"], {"which": "commit"}, {"which": "commit", **ALIKE}, {"which": "commit"}),
    ([0.5, "commit"], [0.8, "both"], {"which": "commit", "share": 0.5}, {"share": 0.5, "which": "commit", **ALIKE}, {"which": "commit", "share": 0.5}),
    ([0.5, "both"], [0.0, "both"], {"limit": True}, {"share": 0.5, **ALIKE}, {"share": 0.5}),
    ([0.0, "both"], [0.7, "both"], {}, {"limit": False, "copies": {"share": 0.7, "which": "both"}}, {}),
    ([0.0, "both"], [0.7, "both"], {"limit": False}, {"limit": False, "copies": None}, None),                      # "No" where only the masters have none
    ([0.0, "both"], [0.7, "both"], {"limit": True}, {"share": 0.7, **ALIKE}, {"share": 0.7}),
    ([0.0, "both"], [0.0, "commit"], {}, {"limit": False, "copies": None}, {}),
])
def test_masters_and_copies_set_differently(app, masters, copies, press, says, asked):
    pace.heard({"memory": {"masters": masters, "copies": copies}})
    m = ask(app, **press)["memory"]
    assert {k: m[k] for k in says} == says and pace.asks() == asked
    # What is said is what the question of a run gets, for masters and for copies.
    for said, theirs in ((m if m["limit"] else {"share": 0}, masters), (m["copies"] or (m if m["limit"] else {"share": 0}), copies)):
        real = 0 if asked is None else asked.get("share", theirs[0])
        assert real == said["share"] and (not real or asked.get("which", theirs[1]) == said["which"])


def test_not_known_is_said_as_that(monkeypatch):
    assert pace.memory() == {"limit": None, "share": None, "which": None, "copies": None}
    pace.set_memory({"share": 1.0})
    assert pace.chosen["share"] == 1.0 and pace.memory()["limit"] is True              # nobody knows whether that is theirs, so it is the user's


def test_the_question_to_the_scripts(monkeypatch):
    """What is chosen here goes with the question, and the answer says what holds: how much of which memory."""
    asked, ask = [], engine.probe.ask
    monkeypatch.setattr(engine.probe, "ask", lambda **q: (asked.append(q), ask(**q))[1])
    monkeypatch.setattr(fits, "free", lambda: (40 << 30, 20 << 30))

    class P:
        opts, todo, task = {}, [], "masters"
    for press, share, room in (({}, [1.0, 1.0], [40 << 30, 20 << 30]), ({"share": 0.5}, [0.5, 0.5], [20 << 30, 10 << 30]), ({"which": "commit"}, [1.0, 0.0], [40 << 30, None]),
                               ({"share": 2.0, "which": "physical"}, [0.0, 2.0], [None, 40 << 30])):
        pace.use(press)
        convert.lanes_that_fit(P, 9)
        assert {k: asked[-1][k] for k in press} == press and P.fits.share == share and P.fits.room == room


def test_the_limit_can_be_off(monkeypatch):
    class P:
        opts, todo, task = {}, [], "masters"
    monkeypatch.setattr(fits.Fits, "most", lambda f, n: 1)
    assert convert.lanes_that_fit(P, 9) == 1 and P.fits
    pace.use({"limit": False})
    assert convert.lanes_that_fit(P, 9) == 9 and P.fits is None
    monkeypatch.setattr("gui.compare.free_memory", lambda: 1 << 30)
    assert pace.numbers()["normal"][0] == 8


def test_no_settings_file_of_the_scripts_is_written(app, monkeypatch):
    wrote, real, moved = [], Path.write_text, os.replace
    monkeypatch.setattr(Path, "write_text", lambda s, *a, **k: (wrote.append(s), real(s, *a, **k))[1])
    monkeypatch.setattr(os, "replace", lambda a, b, **k: (wrote.append(Path(b)), moved(a, b, **k))[1])
    ask(app, share=1.2, which="commit", limit=True, most="all", n=5, priority="below")
    assert wrote and {f.parent for f in wrote} == {paths.data_dir()}


# --- a run: the lanes, without any script --------------------------------------------------------

class Play:
    """A run whose photos are made by the test: each one waits until it is let go."""

    def __init__(self, monkeypatch, tmp, total, fit, **use):
        self.go, self.made, self.asked, self.fit = threading.Semaphore(0), [], [], fit
        self.shares, self.turns, self.starts = [], [], set()
        self.start_one = lambda serves: serves.many not in self.starts and (self.starts.add(serves.many), setattr(serves, "began", True))

        def one(run, serves, lane, it, folder, name):
            self.shares.append(serves.many)
            self.start_one(serves)
            assert it.id not in self.made
            self.go.acquire()
            self.made.append(it.id)
            run.ok.append(it.id)
            run.outputs[it.id] = name

        def fits(plan, k):
            self.asked.append((k, getattr(plan, "held", None)))
            return min(k, self.fit() if callable(self.fit) else self.fit)
        monkeypatch.setattr(convert.Run, "_one", one)
        monkeypatch.setattr(convert.Run, "_program_gone", lambda *a: False)
        monkeypatch.setattr(convert, "lanes_that_fit", fits)
        real = engine.Crew.turn
        monkeypatch.setattr(engine.Crew, "turn", lambda c, p: (self.turns.append(OF[p]), real(c, p)))
        plan = convert.Plan(photos(tmp / "in", total, 16, 12), "masters", {"d": 0.5, "lanes": use.get("n", 8)}, str(tmp / "out"))
        pace.take(plan, {})
        plan.pace = {"how": "own", "n": 8, "priority": "normal", **use}
        plan.opts["lanes"] = plan.pace["n"]
        self.run = convert.Run(plan, lambda e: None)

    @property
    def at(self):
        return len(self.run.active)

    def pace(self):
        return self.run.public()["pace"]

    def let(self, n):
        """So many photos end, those first that wait longest."""
        for _ in range(n):
            was = len(self.made)
            self.go.release()
            if n < 20:
                until(lambda: len(self.made) > was, 20)
                time.sleep(0.02)

    def settles(self, at, made):
        until(lambda: self.at == at and len(self.made) == made, 20)
        time.sleep(0.05)
        assert (self.at, len(self.made)) == (at, made)

    def end(self):
        self.let(99)
        if self.run.state == "paused":
            self.run.resume()
        until(lambda: not self.run.busy, 20)
        assert len(set(self.made)) == len(self.made) and self.run.left == 0 and all(not t.is_alive() or t.join(5) is None for t in self.run.lanes)


@pytest.fixture
def play(monkeypatch, tmp_path):
    made = []

    def f(**k):
        made.append(Play(monkeypatch, tmp_path, k.pop("photos", 20), k.pop("fit", 99), **k))
        return made[-1]
    yield f
    for p in made:
        p.let(99)
        p.run.cancel()


def test_fewer_the_photos_at_work_finish(play):
    p = play()
    p.settles(8, 0)
    p.run.change({"how": "light"})
    x = p.pace()
    assert (x["phase"], x["turned"], x["at"], x["n"], x["how"], x["measuring"]) == ("ending", True, 8, 2, "light", True) and p.turns == ["low"]
    p.let(3)
    p.settles(5, 3)                                                                   # none begins in their place
    p.let(3)
    p.settles(2, 6)
    x = p.pace()
    assert (x["phase"], x["turned"], x["now"]) == ("steady", False, 2)
    p.let(4)
    p.settles(2, 10)                                                                  # two at a time from here on
    p.end()
    assert len(p.made) == 20 and not p.run.failed
    assert p.shares[:8] == [8] * 8 and set(p.shares[8:]) == {8}                        # two at half of the cores: told as if eight


def test_more_new_ones_begin(play):
    p = play(n=2)
    p.settles(2, 0)
    p.run.change({"how": "full"})
    until(lambda: p.at == 16)
    assert p.asked[0] == (2, None) and p.asked[1][0] == 16 and p.asked[1][1] is not None and p.pace()["phase"] == "steady"
    p.end()
    assert len(p.made) == 20 and len(p.run.lanes) == 16 and p.shares[:2] == [2, 2] and set(p.shares[2:]) == {16}


def test_more_than_the_memory_holds(play):
    p = play(n=2, fit=4)
    p.settles(2, 0)
    p.run.change({"n": 8})
    until(lambda: p.at == 4)
    x, r = p.pace(), p.run.public()
    assert (x["phase"], x["now"], x["n"], r["lanes"], r["asked"]) == ("few", 4, 8, 4, 8)
    p.run.change({"n": 6})
    until(lambda: not p.run.asking)
    assert p.pace()["phase"] == "few" and p.at == 4
    p.fit = 1                                                                         # somebody else took the memory meanwhile: what runs goes on
    p.run.change({"n": 7})
    until(lambda: not p.run.asking)
    p.settles(4, 0)
    p.run.change({"n": 4})
    assert p.pace()["phase"] == "steady"
    p.end()
    assert len(p.made) == 20


def test_from_the_start_the_memory_held_fewer(play):
    p = play(n=8, fit=3)
    p.settles(3, 0)
    x = p.pace()
    assert (x["phase"], x["pressed"], x["measuring"], x["now"]) == ("few", False, False, 3)
    p.end()


def test_paused_and_fewer(play):
    p = play()
    p.settles(8, 0)
    p.run.pause()
    p.let(8)
    p.settles(0, 8)
    p.run.change({"how": "light"})
    until(lambda: sum(t.is_alive() for t in p.run.lanes) == 2, 20)
    assert p.pace()["phase"] == "steady" and p.at == 0 and p.run.state == "paused"
    p.run.resume()
    p.settles(2, 8)
    p.end()
    assert len(p.made) == 20


def test_paused_and_more(play):
    p = play(n=2)
    p.settles(2, 0)
    p.run.pause()
    p.let(1)
    p.settles(1, 1)
    p.run.change({"n": 6})
    until(lambda: len(p.run.lanes) == 6)
    p.settles(1, 1)                                                                   # nothing begins in a pause
    p.run.resume()
    p.settles(6, 1)
    p.end()
    assert len(p.made) == 20


def test_paused_changed_and_stopped(play):
    p = play()
    p.settles(8, 0)
    p.run.pause()
    p.run.change({"n": 3})
    p.run.change({"n": 12})
    p.run.cancel()
    p.end()
    assert len(p.made) == 8 and p.run.cancelled and len(p.run.queue) == 12


def test_right_after_stop_only_the_priority(play):
    p = play(n=2)
    p.settles(2, 0)
    p.run.cancel()
    p.run.change({"how": "full"})
    p.run.change({"how": "light"})
    x = p.pace()
    assert x["phase"] == "stopping" and x["turned"] and len(p.run.lanes) == 2 and p.turns[-1] == "low"
    p.end()
    time.sleep(0.2)
    assert len(p.made) == 2 and len(p.asked) == 1                                      # nobody asked what the memory holds


def test_one_photo_left(play):
    p = play(photos=5, n=2)
    p.settles(2, 0)
    p.let(4)
    p.settles(1, 4)
    p.run.change({"n": 8, "priority": "low"})
    x = p.pace()
    assert (x["phase"], x["turned"]) == ("last", True) and len(p.run.lanes) == 2 and len(p.asked) == 1 and p.turns == ["low"]
    p.end()
    assert len(p.made) == 5
    n = len(p.turns)
    p.run.change({"how": "normal"})                                                   # it is over
    assert len(p.turns) == n and p.run.use["priority"] == "low"


def test_a_run_with_nothing_to_make_ends(play):
    p = play(photos=0)
    until(lambda: not p.run.busy, 10)
    p.run.change({"how": "full"})
    assert len(p.run.lanes) == 1 and not p.made and p.run.left == 0


def test_the_same_again_is_nothing(play):
    p = play()
    p.settles(8, 0)
    p.run.change({"how": "normal"})
    p.run.change({"n": 8})
    assert not p.pace()["pressed"] and not p.turns and p.run.use["how"] == "normal"
    p.end()


def test_the_later_press_holds(play):
    gate, seen = threading.Event(), []

    def slow():
        seen.append(1)
        if len(seen) == 2:
            gate.wait(20)
        return 99
    p = play(n=2, fit=slow)
    p.settles(2, 0)
    p.run.change({"n": 16})
    until(lambda: len(seen) == 2)
    assert p.pace()["phase"] == "more"
    p.run.change({"priority": "below"})                                               # another thing: the question goes on
    assert p.run.asking
    p.run.change({"n": 3})                                                            # and this one is asked anew
    until(lambda: p.at == 3)
    gate.set()
    p.settles(3, 0)
    assert p.pace()["phase"] == "steady" and not p.run.asking and p.run.n == 3 and p.turns == ["below"]
    p.end()
    assert len(p.made) == 20


def test_the_priority_alone_leaves_the_question_be(play):
    gate, seen = threading.Event(), []

    def slow():
        seen.append(1)
        return 99 if len(seen) == 1 or gate.wait(20) else 1
    p = play(n=2, fit=slow)
    p.settles(2, 0)
    p.run.change({"n": 5})
    until(lambda: len(seen) == 2)
    p.run.change({"priority": "low"})
    gate.set()
    until(lambda: p.at == 5)
    assert p.pace()["phase"] == "steady" and p.turns == ["low"]
    p.end()


@pytest.mark.parametrize("end", ["stop", "over"])
def test_stopped_or_over_while_the_memory_is_asked(play, end):
    gate, seen = threading.Event(), []

    def slow():
        seen.append(1)
        return 99 if len(seen) == 1 or gate.wait(20) else 1
    p = play(n=2, photos=6, fit=slow)
    p.settles(2, 0)
    p.run.change({"n": 6})
    until(lambda: len(seen) == 2)
    if end == "stop":
        p.run.cancel()
    p.let(99)
    until(lambda: not p.run.busy)
    gate.set()
    until(lambda: not p.run.asking)
    assert len(p.run.lanes) == 2 and len(p.made) == (2 if end == "stop" else 6) and p.run.state == "done"


def test_pressed_without_rest(play):
    p, stop = play(photos=60, n=4), threading.Event()

    def press():
        k = 0
        while not stop.is_set():
            k += 1
            p.run.change([{"how": "light"}, {"n": 5}, {"how": "full"}, {"priority": "below"}, {"n": 1}][k % 5])
            (p.run.pause if k % 7 == 0 else p.run.resume)()
    ts = [threading.Thread(target=press) for _ in range(3)]
    for t in ts:
        t.start()
    for _ in range(60):
        p.let(1)
        time.sleep(0.004)
    stop.set()
    for t in ts:
        t.join()
    p.end()
    assert len(p.made) == 60 and p.run.taking == 0 and OF[p.run.crew.priority] == p.run.use["priority"]


def test_the_time_that_is_left_is_that_of_the_new_pace(play, monkeypatch):
    p = play(photos=12, n=4)
    p.start_one = lambda serves: None
    p.settles(4, 0)
    now = [time.monotonic()]
    monkeypatch.setattr(pace.time, "monotonic", lambda: now[0])
    p.run.started = now[0]
    now[0] += 10
    p.let(4)
    p.settles(4, 4)
    r = p.run.public()
    assert r["left"] and r["rate"] and not r["pace"]["measuring"]
    now[0] += 5
    p.run.change({"n": 2, "priority": "low"})
    r = p.run.public()
    assert r["left"] is None and r["rate"] is None and r["pace"]["measuring"]
    now[0] += 5
    p.let(2)
    p.settles(2, 6)                                                                   # those two were begun before: they say nothing of the new pace
    now[0] += 5
    p.let(2)
    p.settles(2, 8)
    assert p.run.public()["pace"]["measuring"] and not p.run.clock.count
    now[0] += 40
    p.let(2)
    p.settles(2, 10)
    r = p.run.public()
    assert not r["pace"]["measuring"] and r["left"] == pytest.approx(40, rel=0.1) and r["rate"] == pytest.approx(3)      # two photos to go, both begun, 40 seconds each
    p.run.change({"priority": "normal"})
    assert p.run.public()["left"] is None
    p.end()


def test_a_photo_for_which_a_script_was_started_says_nothing_of_the_pace(play, monkeypatch):
    p = play(photos=16, n=4)
    p.start_one = lambda serves: None
    p.settles(4, 0)
    now = [time.monotonic()]
    monkeypatch.setattr(pace.time, "monotonic", lambda: now[0])
    first = set()
    p.start_one = lambda serves: id(serves) not in first and (first.add(id(serves)), setattr(serves, "began", True))      # each lane has to start its script anew
    p.run.change({"n": 2})
    p.let(4)
    p.settles(2, 4)
    now[0] += 9                                                                       # nine seconds, most of them for the start
    p.let(2)
    p.settles(2, 6)
    assert p.run.public()["pace"]["measuring"] and not p.run.clock.count
    now[0] += 1
    p.let(2)
    p.settles(2, 8)
    r = p.run.public()
    assert not r["pace"]["measuring"] and 4 <= r["left"] < 6                               # eight photos to go, two at a time, a second each (what the starts took is only guessed)
    p.end()


def test_more_than_the_drive_for_passing_files_holds(play, monkeypatch):
    seen = []
    monkeypatch.setattr(convert, "lanes_with_room", lambda plan, n, tmp: (seen.append(n), (min(n, 5), "C:"))[1])
    p = play(n=2)
    p.settles(2, 0)
    assert not seen                                                                   # at the start the page of the choice says it
    p.run.change({"n": 12})
    until(lambda: p.at == 5)
    x = p.pace()
    assert (x["phase"], x["why"], x["drive"], x["now"], seen) == ("few", "room", "C:", 5, [12])
    p.fit = 3
    p.run.change({"n": 11})
    until(lambda: not p.run.asking)
    assert p.pace()["why"] == "" and p.at == 5                                        # the memory is what holds fewer now
    p.end()
    assert len(p.made) == 20


def test_room_is_counted_for_the_largest(tmp_path, monkeypatch):
    class P:
        task, opts = "masters", {"lanes": 1}
        todo = [(type("I", (), {"w": 8000, "h": 5000, "size": 1})(), "", "")] * 20
    each, mine = 8000 * 5000 * 8, []
    monkeypatch.setattr(convert.work, "size", lambda d: mine.pop() if mine else 0)
    room = lambda free, n: (monkeypatch.setattr(convert.work, "free", lambda p: free), convert.lanes_with_room(P, n, tmp_path)[0])[1]
    assert room(5 * each + (200 << 20), 16) == 5 and room(5 * each + (200 << 20), 4) == 4
    assert room(1, 16) == 1 and room(0, 16) == 16                                      # nobody can say: as asked for
    mine[:] = [each, each]
    assert room(5 * each + (200 << 20), 16) == 7                                       # what the run has there is free to it


# --- ended at once ------------------------------------------------------------------------------------------

@needs
@pytest.mark.parametrize("task,opts", [("masters", {}), ("srgb", {"format": "jxl"}), ("pack", {"verify": True})])
def test_stop_now_loses_no_photo(tmp_path, task, opts):
    items = photos(tmp_path / "in", 14, 2600, 1900)
    if task == "pack":
        items = jpegs(items, tmp_path / "jpg")
    before = {i.path: Path(i.path).read_bytes() for i in items}
    whole = convert_(items, tmp_path / "whole", task, **opts)
    whole.wait(240)
    r = convert_(items, tmp_path / "out", task, how={"n": 6, "priority": "low"}, **opts)
    until(lambda: len(r.active) == 6 and r.crew.pids())
    r.cancel(now=True)
    assert r.state == "stopping" and not r.killed                                      # without a Stop before it, it is that
    pids, t = r.crew.pids(), time.time()
    r.cancel(now=True)
    r.wait(30)
    x = r.public()
    assert not r.busy and time.time() - t < 20 and x["killed"] and x["cut_n"] == len(r.cut) >= 1 and not x["failed_n"], (x, r.failed)
    assert len(r.ok) + len(r.cut) + x["not_started"] == 14 and not pids & {p for p, _ in engine_pids()}
    for f in (tmp_path / "out").glob("*.jxl"):
        assert engine.subprocess.run([paths.tool("djxl"), str(f), "--disable_output"], capture_output=True).returncode == 0
    again = convert_(items, tmp_path / "out", task, **opts)
    again.wait(240)
    assert not again.failed, again.failed
    made = lambda d: {f.name: picture(f) for f in (tmp_path / d).iterdir() if f.suffix == ".jxl"}
    assert made("out") == made("whole") and len(made("out")) == 14
    assert not [f for f in (tmp_path / "out").iterdir() if f.suffix == ".tmp"] or others_at_work()
    assert before == {i.path: Path(i.path).read_bytes() for i in items}


def engine_pids():
    from gui import others
    return others.commands()


def others_at_work():
    """Somebody else's scripts on this computer: then what was cut stays noted for the next sweep."""
    from gui import others
    return bool(others.at_work())


def jpegs(items, d):
    from PIL import Image
    d.mkdir()
    out = []
    for i in items:
        f = d / (Path(i.path).stem + ".jpg")
        import tifffile
        Image.fromarray((tifffile.imread(i.path) >> 8).astype("uint8")).save(f, quality=90)
        out.append(library.Item(f.stem, str(f), "", f.stat().st_size))
        out[-1].read_facts()
    return out


def test_what_a_script_says_while_it_is_ended_is_no_fault_of_the_photo(play):
    p = play(photos=2, n=1)
    p.settles(1, 0)
    it = next(iter(p.run.active.values()))
    p.run.killed = True
    p.run._fail(it, "cjxl ended with 1", "")
    assert not p.run.failed and p.run._broken_off(it) and p.run.cut == [it.id]
    p.run.killed = False
    p.end()


@windows
def test_nothing_starts_in_an_ended_crew():
    """A photo that is between two of its programs when all are ended must not start the next."""
    crew = engine.Crew()
    crew.end()
    with pytest.raises(InterruptedError):
        engine.Child([sys.executable, "-c", "import time; time.sleep(60)"], crew=crew)
    assert not crew.all


@needs
def test_a_program_that_hangs_is_ended_by_stop_now(tmp_path, monkeypatch):
    """Without it Stop waits for the script's own limit, up to an hour."""
    code = "import json,sys,time;print(json.dumps({'serve': 1}), flush=True);sys.stdin.readline();time.sleep(600)"
    (tmp_path / "hangs.py").write_text(code, "utf-8")                   # (a file: the gate knows no "-c")
    monkeypatch.setattr(engine, "start", lambda script, lanes=1: [sys.executable, str(tmp_path / "hangs.py")])
    r = convert_(photos(tmp_path / "in", 5, 32, 24), tmp_path / "out", how={"n": 2, "priority": "low"})
    until(lambda: len(r.crew.all) == 2)
    r.cancel()
    r.wait(1.5)
    assert r.busy
    r.cancel(now=True)
    r.wait(15)
    x = r.public()
    assert not r.busy and (x["cut_n"], x["failed_n"], x["not_started"], x["ok"]) == (2, 0, 3, 0) and not r.crew.all
    assert not (tmp_path / "out").exists()


# --- whose log is read -----------------------------------------------------------------------------------------

LOG = "serve job 1: E:\\x.jxl -> x\n[1/1] OK{} | x.jxl\nserve job 1: exit 0\n"


@pytest.mark.parametrize("old,own,later,proof", [
    (["20261101_100000_4711.log"], None, None, False),                                 # only an old one with that number: nothing is proven
    (["20261101_100000_4711.log"], ("20261225_100000_4711.log", ""), None, False),
    (["20261101_100000_4711.log", "20261102_100000_4711.log"], ("20261225_100000_4711.log", " [MD5 PASS]"), None, True),
    (["20270101_100000_4711.log"], ("20261225_100000_4711.log", ""), None, False),      # the clock was put back
    ([], ("20261225_100000_4711.log", ""), "20261225_110000_4711.log", False),          # its number was given again while the run went on
    ([], ("20261225_100000_4711_1.log", " [MD5 PASS]"), None, True),
    ([], None, "20261225_100000_14711.log", False),                                     # another number that ends alike
])
def test_only_the_log_of_this_very_process_counts(old, own, later, proof):
    d = paths.logs_dir() / "jxl_jpeg_transcoder"
    d.mkdir(parents=True)
    for n in old:
        (d / n).write_text(LOG.format(" [MD5 PASS]"), "utf-8")
    s = engine.Serve.__new__(engine.Serve)
    s.script, s.n, s.child, s.before = engine.TRANSCODER, 1, type("C", (), {"p": type("P", (), {"pid": 4711})}), engine._logs(engine.TRANSCODER)
    assert s.log() == "" and s.said() == ""                                            # it has not begun one yet: not remembered as "none"
    if own:
        (d / own[0]).write_text(LOG.format(own[1]), "utf-8")
    if later:
        (d / later).write_text(LOG.format(" [MD5 PASS]"), "utf-8")
    assert ("[MD5 PASS]" in s.said()) is proof and Path(s.log()).name == (own[0] if own else "")


@needs
def test_without_its_log_nothing_is_proven(tmp_path, monkeypatch):
    items = jpegs(photos(tmp_path / "in", 2, 64, 48), tmp_path / "jpg")
    monkeypatch.setattr(engine, "find_log", lambda *a: "")
    r = convert_(items, tmp_path / "out", "pack", verify=True)
    r.wait(120)
    assert not r.proven and not r.ok and [f["key"] for f in r.failed] == ["fail.unproven"] * 2


@needs
def test_a_run_reads_its_own_logs_among_old_ones(tmp_path, monkeypatch):
    """Old logs for every number there may be, all of them without the word that proves."""
    items, d = jpegs(photos(tmp_path / "in", 6, 64, 48), tmp_path / "jpg"), paths.logs_dir() / "jxl_jpeg_transcoder"
    d.mkdir(parents=True)
    old = {n: f"20990101_000000_{n}.log" for n in range(0, 300000, 4)}
    monkeypatch.setattr(engine, "_logs", lambda script, real=engine._logs: real(script) | set(old.values()))
    r = convert_(items, tmp_path / "out", "pack", verify=True)
    r.wait(120)
    assert len(r.proven) == 6 and not r.failed and all(g and not Path(g).name.startswith("2099") for g in r.log_files())


# --- a run with the scripts: the priority of every program -------------------------------------------

def classes(run):
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = ctypes.c_void_p
    out = []
    for pid in run.crew.pids():
        h = ctypes.c_void_p(k.OpenProcess(0x1000, False, pid))
        if h:
            out.append(k.GetPriorityClass(h))
            k.CloseHandle(h)
    return [OF.get(x, x) for x in out if x]


def convert_(items, out, task="masters", how=None, **opts):
    p = convert.Plan(items, task, {"d": 0.5, "e": 7, "verify": True, "lanes": 6, **opts}, str(out))
    pace.take(p, {})
    p.pace = {"how": "own", "n": opts.get("lanes", 6), "priority": "normal", **(how or {})}
    p.opts["lanes"] = p.pace["n"]
    return convert.Run(p, lambda e: None)


@needs
@windows
@pytest.mark.parametrize("task,opts", [("masters", {}), ("srgb", {"format": "jxl"}), ("phone", {"format": "jpeg", "long": 900})])
def test_every_program_gets_it_at_once(tmp_path, task, opts):
    r = convert_(photos(tmp_path / "in", 36, 1500, 1100), tmp_path / "out", task, **opts)
    seen = {}
    for p in ("low", "below", "normal", "low"):
        until(lambda: len(classes(r)) >= 6 or not r.busy)
        r.change({"priority": p})
        assert set(classes(r)) <= {p}
        t = time.time()
        while time.time() - t < 1.5 and r.busy:                                       # also those that begin from now on: cjxl, djxl, exiftool, magick
            x = classes(r)
            assert set(x) <= {p}, (p, x)
            seen[p] = max(seen.get(p, 0), len(x))
    r.wait(180)
    assert not r.failed and len(r.ok) == 36 and min(seen.values()) > 6 and set(seen) == {"low", "below", "normal"}, seen
    assert not r.crew.all                                                             # none is kept


@needs
@windows
def test_a_run_begins_with_the_priority_of_its_choice(tmp_path):
    r = convert_(photos(tmp_path / "in", 4, 900, 700), tmp_path / "out", how={"how": "light", "n": 2, "priority": "low"})
    until(lambda: len(classes(r)) > 3)
    assert set(classes(r)) == {"low"}
    r.wait(120)
    assert len(r.ok) == 4 and not r.failed


@windows
def test_a_program_that_wants_more_does_not_get_it():
    """One that is started with a priority of its own, and one that takes it itself."""
    crew = engine.Crew(pace.PRIORITIES["low"])
    code = ("import ctypes,subprocess,sys,time;subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'],creationflags=0x20);k=ctypes.windll.kernel32;k.GetCurrentProcess.restype=ctypes.c_void_p;"
            "k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()),0x20);print(1,flush=True);time.sleep(60)")
    c = engine.Child([sys.executable, "-c", code], crew=crew, stdout=engine.subprocess.PIPE, text=True)
    try:
        c.p.stdout.readline()

        class R:
            pass
        R.crew = crew
        until(lambda: len(classes(R)) >= 2, 20)
        assert set(classes(R)) == {"low"}
    finally:
        c.kill()
        c.done()
    assert not crew.all


@needs
def test_a_script_gets_its_new_share_between_two_photos(tmp_path, monkeypatch):
    made, start = [], engine.Serve.__init__
    monkeypatch.setattr(engine.Serve, "__init__", lambda s, script, *a, **k: (made.append((script, k.get("lanes"), s)), start(s, script, *a, **k))[1])
    r = convert_(photos(tmp_path / "in", 30, 1200, 900), tmp_path / "out", verify=False)
    until(lambda: len(r.ok) >= 4)
    r.change({"how": "light"})
    until(lambda: len(r.ok) >= 16)
    r.change({"n": 5, "priority": "normal"})
    r.wait(240)
    assert not r.failed and len(r.ok) == 30
    assert [n for _, n, _ in made] == sorted([n for _, n, _ in made], key=[6, 8, 5].index) and {n for _, n, _ in made} == {6, 8, 5}
    assert all(s.child.p.poll() == 0 and not s.child.killed for _, _, s in made)       # each was let go, none was ended
    assert sum(s.n for _, _, s in made) == 30                                          # and no photo was given to two


# At a lower priority a step of a photo may take four times as long before the scripts end it: beside a game a large
# photo can need more than their 15 minutes. What the script gets, by the user's settings:
#   none, or no time in them: his, and the longer times       a time of his own: that one stays
#   off (JXLPHOTO_SETTINGS empty): only the longer times      not readable, or a file that is not there: nothing, the script says itself what is wrong

NAMES = {"jxl_tiff_encoder": "CJXL_TIMEOUT", "jxl_recompressor": "CJXL_TIMEOUT", "jxl_tiff_decoder": "DJXL_TIMEOUT", "jxl_jpeg_transcoder": "CODEC_TIMEOUT"}


@pytest.mark.parametrize("text,own", [("", {}), ("{}", {}), ('{"jxl_tiff_encoder": {"SCAN_DISTANCE": 0.125}, "other": 1}', {"SCAN_DISTANCE": 0.125}), ('{"jxl_tiff_encoder": {"CJXL_TIMEOUT": 60}}', {"CJXL_TIMEOUT": 60}),
                                      ("{", None), ("[1]", None), ('{"jxl_tiff_encoder": 3}', None), ("gone", None)])
def test_more_time_beside_the_users_settings(tmp_path, monkeypatch, text, own):
    f = tmp_path / "mine 写真.json"
    if text not in ("gone", ""):
        f.write_text(text, "utf-8")
    monkeypatch.setenv("JXLPHOTO_SETTINGS", str(f) if text else "")
    p = engine.Probe()
    try:
        got = p.ask(op="patience", times=4)["settings"]
    finally:
        p.close()
    if own is None:
        assert got is None
        return
    for m, name in NAMES.items():
        assert got.pop(m) == ({name: 3600, **own} if m == "jxl_tiff_encoder" else {name: 3600})
    assert got == ({"other": 1} if "other" in text else {})
    assert not text or f.read_text("utf-8") == text                                    # his file is as it was


def test_the_copy_of_the_settings_comes_back(tmp_path, play):
    p = play(photos=1)
    f = Path(p.run.patience(True))
    was = f.read_text("utf-8")
    f.unlink()
    assert p.run.patience(True) == str(f) and f.read_text("utf-8") == was and json.loads(was)["jxl_tiff_encoder"]["CJXL_TIMEOUT"] == 3600
    assert p.run.patience(False) is None
    p.end()


@needs
def test_a_script_at_a_lower_priority_has_more_time(tmp_path, monkeypatch):
    f = tmp_path / "mine.json"
    f.write_text(json.dumps({"jxl_tiff_encoder": {"SCAN_DISTANCE": 0.125}}), "utf-8")
    monkeypatch.setenv("JXLPHOTO_SETTINGS", str(f))
    engine.probe.rest()                                                                # (it was started without that)
    r = convert_(photos(tmp_path / "in", 30, 1200, 900), tmp_path / "out", verify=False, lanes=3)
    until(lambda: len(r.ok) >= 3)
    r.change({"priority": "low"})
    until(lambda: len(r.ok) >= 14)
    r.change({"priority": "normal"})
    r.wait(240)
    engine.probe.rest()
    assert len(r.ok) == 30 and not r.failed
    logs = [next(x for x in Path(g).read_text("utf-8").splitlines() if "Script settings overlay" in x) for g in r.log_files()]
    longer = ["CJXL_TIMEOUT" in x for x in logs]
    assert any(longer) and longer[:3] == longer[-3:] == [False] * 3 and all("SCAN_DISTANCE" in x for x in logs), logs


@needs
@pytest.mark.parametrize("task,opts", [("masters", {}), ("srgb", {"format": "jxl"})])
def test_changed_all_the_time_the_files_are_the_same(tmp_path, task, opts):
    items = photos(tmp_path / "in", 24, 1300, 1000)
    a = convert_(items, tmp_path / "plain", task, **opts)
    a.wait(240)
    b, k = convert_(items, tmp_path / "changed", task, **opts), 0
    while b.busy:
        k += 1
        b.change([{"how": "light"}, {"n": 9}, {"how": "full"}, {"priority": "below"}, {"n": 3}, {"how": "normal"}][k % 6])
        time.sleep(0.35)
    assert not a.failed and not b.failed and k > 8
    x, y = ({f.name: picture(f) for f in (tmp_path / d).iterdir()} for d in ("plain", "changed"))
    assert x == y and len(x) == 24


# --- through the server --------------------------------------------------------------------------------

@needs
def test_a_press_in_a_run_is_for_that_run(app, tmp_path, monkeypatch):
    items = photos(tmp_path / "in", 12, 900, 700)
    app.open_paths([str(tmp_path / "in")])
    until(lambda: app.col.done)
    p = app.call("plan", {"task": "masters", "kinds": ["tiff"]})
    assert p["computer"]["how"] == "normal" and p["opts"]["lanes"] == p["computer"]["n"] == p["computer"]["three"]["normal"][0]
    ask(app, how="light")
    with pytest.raises(server.Problem, match="run.changed"):                           # the page said Normal
        app.call("run", {"task": "masters", "kinds": ["tiff"], "seen": p["sign"]})
    p = app.call("plan", {"task": "masters", "kinds": ["tiff"]})
    monkeypatch.setattr("gui.compare.free_memory", lambda: 5 << 30)                    # another number for the same choice is no other choice
    r = app.call("run", {"task": "masters", "kinds": ["tiff"], "seen": p["sign"]})
    assert (r["pace"]["how"], r["pace"]["priority"]) == ("light", "low")
    r = app.call("control", {"do": "pace", "how": "full"})
    assert r["pace"]["how"] == "full" and r["pace"]["pressed"]
    r = app.call("control", {"do": "pace", "n": 3, "priority": "below"})
    assert (r["pace"]["how"], r["pace"]["n"], r["pace"]["priority"]) == ("own", 3, "below")
    app.run.wait(120)
    assert len(app.run.ok) == len(items) and ask(app)["how"] == "light" and app.settings["computer"]["how"] == "light"


# --- Sync: only the priority ------------------------------------------------------------------------------

@windows
@pytest.mark.parametrize("how,first", [({"how": "light"}, "low"), ({"how": "full"}, "normal"), ({"how": "own", "n": 3, "priority": "below"}, "below"), ({}, "normal")])
def test_sync_takes_the_priority_and_no_more(tmp_path, monkeypatch, how, first):
    from gui import routine
    pace.use(how)

    class Today:
        folder, steps, presets, sums, results, by_hand = str(tmp_path), [], [], {}, {}, {}
        tell = staticmethod(lambda: None)
    r = routine.Routine(Today, [{"name": "A", "first": None}], False)
    assert r.priority == first and OF[r.crew.priority] == first
    code = "import subprocess,sys,time;subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)']);time.sleep(60)"
    monkeypatch.setattr(engine, "preset_cmd", lambda *a: [sys.executable, "-c", code])
    monkeypatch.setattr(engine, "rows_file", lambda *a: None)
    s = routine.Step(str(tmp_path), {"name": "A", "rows": [{"src": "x", "dst": "y", "mode": 2}], "list": {}}, lambda s: 0, False, crew=r.crew)
    t = threading.Thread(target=s.run, daemon=True)
    t.start()
    try:
        until(lambda: s.child and len(classes(r)) >= 2, 20)
        assert set(classes(r)) == {first}
        for p in ("low", "normal", "below", "nonsense"):
            r.turn(p)
            assert set(classes(r)) == {p if p != "nonsense" else "below"} and r.priority == (p if p != "nonsense" else "below")
    finally:
        s.stop()
        s.stop(now=True)
        t.join(20)
    look = routine.Routine(Today, [{"name": "A", "first": None}], True)
    look.turn("low")
    assert look.crew is None and look.priority == "normal"                             # the reading of folders is not touched

"""Lines of the lists switched off and on (gui/switches.py, today.py, routine.py):
the state table, a test per row, on the stand-in for the wizard; then the same
through the real one on a made library. Two things must never be: that a line
that is off runs, and that all is said to be up to date while one was off."""
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import engine, lines, memory, others, paths, routine, server, shell, summary, switches, toolkit  # noqa: E402
from test_gui_lines import GOOD, NONE, again, lib, told, words  # noqa: E402,F401
from test_gui_routine import allow, app, jxls, look, make, originals, play, real, says, until, waiting  # noqa: E402,F401
from test_gui_today import kit, needs, sums, write_list  # noqa: E402,F401

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows")
YEARS = ("2024", "2025", "2026")


def by(a, name="MASTERS"):
    return next(p for p in a.today.public()["presets"] if p["name"] == name)


def key_of(a, name, folder):
    """What the line of this folder is switched with."""
    p = a.today.by_name(name)
    return next(a.today.units(p)[0][k] for k, r in zip(a.today.keys_of(p), p["rows"]) if Path(r["src"]).name == folder)


def switch(a, name, *folders, on=False):
    """As the page does it: the lines of these folders; without any, the whole preset."""
    return a.call("lines", {"set": [{"name": name, "keys": [key_of(a, name, f) for f in folders] or None, "on": on}]})


def press(a, names=None, wait=True, sure=(), **more):
    """"Start", as the page sends it: with what it showed as off. sure: the
    steps whose number of replaced JXLs was said yes to, or {step: another number}."""
    s = a.today.public()
    names = names or s["steps"]
    ps = {p["name"]: p for p in s["presets"] if p["name"] in names}
    a.call("routine", {"steps": {n: p["of"] for n, p in ps.items()}, "switches": {n: p["switches"] for n, p in ps.items()}, "sure": sure if isinstance(sure, dict) else {n: ps[n]["most"]["n"] for n in sure if ps[n]["most"]}, **more})
    if wait:
        until(lambda: not a.today.busy, 600)
    return a.today.public()["routine"]


def off_now(a, name="MASTERS"):
    p = by(a, name)
    return [Path(r["src"]).name for r, x in zip(p["rows"], p["lines"]) if x.get("off")]


def fresh_now(a, name="MASTERS"):
    p = by(a, name)
    return [Path(r["src"]).name for r, x in zip(p["rows"], p["lines"]) if x.get("new")]


def begin(a):
    """As if the window saw these lists for the first time."""
    sees = lambda: not any(a.today.switches.fresh(p["name"], a.today.keys_of(p)) for p in a.today.presets)
    until(lambda: not a.today.reading and gone(switches.file()) and a.today.settle() and sees())      # (its start may still be reading them in the background)


def gone(f):
    try:                                             # (the window may be reading it this instant)
        f.unlink(missing_ok=True)
        return True
    except PermissionError:
        return False


def kept():
    return json.loads(switches.file().read_text("utf-8"))


@pytest.fixture
def two(app, play, lib):                             # noqa: F811
    """MASTERS and SRGB (which reads what MASTERS makes) over three years, looked at."""
    play.steps([{"preset": "MASTERS"}, {"preset": "SRGB"}])
    play.lists = lib(*YEARS)
    begin(app)
    play.play(MASTERS={"rows": [GOOD] * 3, "src": play.lists}, SRGB={"rows": [NONE] * 3, "src": play.lists})
    look(app, ["MASTERS", "SRGB"])
    play.begin = lambda: (play.folder / "started.txt").unlink(missing_ok=True)
    play.begin()
    return app


# --- off: it is not run, not looked at, and never called done ---------------------------------------

def test_a_line_that_is_off_is_not_run(two, play):                                       # noqa: F811
    was = told(two)[1]
    switch(two, "MASTERS", "2025")
    assert off_now(two) == ["2025"] and off_now(two, "SRGB") == [] and told(two)[1] == was
    r = press(two, ["MASTERS"])
    assert play.started == ["MASTERS rows 1,3"]
    assert says(r) == ["some"] and r["word"] == "some" and r["covers"] == ["2024", "2026"]
    assert r["off"] == [{"name": "MASTERS", "src": [play.lists[1]], "all": False, "n": 3}]
    assert words(two, which="now") == ["made", "off", "made"] == [x["s"] if n != 1 else "off" for n, x in enumerate(told(two))]
    assert told(two)[1] == was                                                           # what was known of it is as good as before
    assert (r["steps"][0]["result"]["off"], r["steps"][0]["result"]["of_rows"], r["steps"][0]["result"]["folders"]) == (1, 3, 2)
    f = Path(two.today.results["MASTERS"]["log"]).parent / "rows.json"
    assert json.loads(f.read_text("utf-8")) == {"schema": 1, "preset": "MASTERS", "list": [[s, "", 7, {}] for s in play.lists], "run": [1, 3]}


def test_with_everything_on_it_is_the_run_of_the_bat(two, play):                         # noqa: F811
    r = press(two)
    assert play.started == ["MASTERS", "SRGB"] and r["word"] == "good" and r["off"] == [] and by(two)["off"] == 0
    assert two.today.public()["results"]["MASTERS"]["whole"] and "part" not in two.today.public()["results"]["MASTERS"]


def test_a_look_leaves_it_out_too(two, play):                                            # noqa: F811
    switch(two, "MASTERS", "2025")
    look(two, ["MASTERS"])
    r = two.today.public()["results"]["MASTERS"]
    assert play.started == ["MASTERS dry rows 1,3"] and (r["say"], r["part"], r["total"]["todo"]) == ("some", [2, 3], 12) and not r["whole"]


def test_the_numbers_are_those_of_what_is_on(two, play):                                 # noqa: F811
    switch(two, "MASTERS", "2024", "2026")
    r = two.today.public()["results"]["MASTERS"]                                         # the look was of all three
    assert (r["say"], r["part"], r["total"]["todo"], r["whole"]) == ("good", [1, 3], 6, False)
    switch(two, "MASTERS", on=True)
    r = two.today.public()["results"]["MASTERS"]
    assert r["total"]["todo"] == 18 and "part" not in r and r["whole"]


def test_a_step_that_is_off_as_a_whole_is_not_started(two, play):                        # noqa: F811
    old = dict(two.today.results["MASTERS"])
    switch(two, "MASTERS")
    p = by(two)
    assert p["all_off"] and p["off"] == 3 and not p["to_come"] and off_now(two) == list(YEARS)
    r = press(two)
    assert play.started == ["SRGB"] and says(r) == ["off", "good"] and r["word"] == "some" and two.today.results["MASTERS"] == old
    assert [x["s"] for x in told(two, which="now")] == ["off"] * 3
    assert memory.public()["runs"][1]["say"] == "off" and memory.public()["open"] == []
    switch(two, "SRGB", *YEARS)                                                          # line by line it is the same
    with pytest.raises(server.Problem) as e:
        press(two)
    assert e.value.key == "today.all_off"
    with pytest.raises(server.Problem) as e:
        two.call("look", {"names": ["MASTERS", "SRGB"]})
    assert e.value.key == "today.all_off" and play.started == ["SRGB"] and not two.today.busy


def test_one_of_a_preset_that_is_off_as_a_whole(two, play):                              # noqa: F811
    switch(two, "MASTERS")
    switch(two, "MASTERS", "2025", on=True)
    assert off_now(two) == ["2024", "2026"] and by(two)["to_come"]
    press(two, ["MASTERS"])
    assert play.started == ["MASTERS rows 2"]


# --- the gate: each line that is on was looked at with the settings it has now ----------------------------

def test_a_line_turned_on_is_looked_at_first(two, play):                                 # noqa: F811
    switch(two, "MASTERS", "2025")
    play.presets["MASTERS"]["d"] = 0.5
    play.save()
    two.today.read()
    look(two, ["MASTERS"])                                                               # the new setting was counted without 2025
    switch(two, "MASTERS", "2025", on=True)
    play.begin()
    assert by(two)["unseen"] == [play.lists[1]] and words(two)[1] == "changed"
    r = press(two, ["MASTERS"])
    assert r["over"] == {"key": "over.unseen", "step": "MASTERS", "what": [play.lists[1]]} and play.started == [] and r["word"] == "over"
    switch(two, "MASTERS", "2025")                                                       # off again: the others may run
    assert press(two, ["MASTERS"])["word"] == "some" and play.started == ["MASTERS rows 1,3"]
    switch(two, "MASTERS", "2025", on=True)
    look(two, ["MASTERS"])
    assert by(two)["unseen"] == [] and press(two, ["MASTERS"])["word"] == "good"


def test_a_line_counted_before_it_was_off_needs_no_new_look(two, play):                  # noqa: F811
    switch(two, "MASTERS", "2025")
    look(two, ["MASTERS"])
    switch(two, "MASTERS", "2025", on=True)
    play.begin()
    assert by(two)["unseen"] == [] and press(two, ["MASTERS"])["word"] == "good" and play.started == ["MASTERS"]


def test_a_line_that_was_never_looked_at(app, play, lib):                                # noqa: F811
    lib(*YEARS)
    app.today.settle()
    switch(app, "MASTERS", "2025")
    look(app, ["MASTERS"])
    switch(app, "MASTERS", "2025", on=True)
    r = press(app, ["MASTERS"])
    assert r["over"]["key"] == "over.unseen" and play.started == ["MASTERS dry rows 1,3"]


def test_an_older_count_is_as_good_as_it_was(two, play):                                 # noqa: F811
    f = paths.data_dir() / "counts.json"
    d = json.loads(f.read_text("utf-8"))
    for x in d.values():
        for c in x["counts"].values():
            assert set(c.pop("lines")) and c.pop("off") == []
    f.write_text(json.dumps(d), "utf-8")
    b = again(play)
    try:
        assert by(b)["unseen"] == [] and not by(b)["again"]
        switch(b, "MASTERS", "2025")
        look(b, ["MASTERS"])                                                             # and stays so for a line that is off now
        switch(b, "MASTERS", "2025", on=True)
        assert by(b)["unseen"] == [] and press(b, ["MASTERS"])["word"] == "good"
        for bad in ({"lines": 3}, {"lines": {"a": 1}}, {"off": "x"}, {"off": [1]}):       # a broken one never passes for an older one
            d2 = json.loads(json.dumps(d))
            for x in d2.values():
                x["counts"]["MASTERS"].update(bad)
            f.write_text(json.dumps(d2), "utf-8")
            c = again(play)
            assert by(c)["counted"] is None, bad
            c.close()
    finally:
        b.close()


@pytest.mark.parametrize("which,over", [("on", "over.gone"), ("off", None)])
def test_the_gate_asks_only_for_folders_that_are_on(two, play, which, over):             # noqa: F811
    """The only line that is on is on a drive that is away, or the only one that is off."""
    away = Path(play.lists[1])
    switch(two, "MASTERS", *(("2024", "2026") if which == "on" else ("2025",)))
    away.rename(away.with_name("away"))
    r = press(two, ["MASTERS"])
    assert (r["over"] or {}).get("key") == over and play.started == ([] if over else ["MASTERS rows 1,3"])


def test_a_drive_that_only_lines_that_are_off_need(two, play, monkeypatch):              # noqa: F811
    real_, d = routine.disks, os.path.splitdrive(play.lists[0])[0].upper()
    play.src["MASTERS"] = [*play.lists, "Q:\\2030"]
    disks = {"Q:": "OLD 1111-1111"}
    monkeypatch.setattr(routine, "disks", lambda p: {**real_([x for x in p if x[:2] != "Q:"]), **({"Q:": disks["Q:"]} if any(x[:2] == "Q:" for x in p) else {})})
    two.today.read()
    play.play(MASTERS={"rows": [NONE] * 4}, SRGB={"rows": [NONE] * 3})
    look(two, ["MASTERS", "SRGB"])
    disks["Q:"] = ""                                                                     # and now it is unplugged
    two.today.read()
    assert by(two)["changes"] == [{"k": "gone", "a": "Q:"}] and press(two)["over"]["key"] == "over.changed"
    switch(two, "MASTERS", "2030")
    play.begin()
    assert by(two)["changes"] == [] and by(two, "SRGB")["changes"] == [] and press(two)["word"] == "some" and play.started == ["MASTERS rows 1,2,3", "SRGB"]
    disks["Q:"] = "OTHER 2222-2222"                                                      # another disk under that letter: still nobody's business
    two.today.read()
    assert press(two)["word"] == "some"
    switch(two, "MASTERS", "2030", on=True)
    r = press(two)
    assert r["over"]["key"] in ("over.changed", "over.unseen") and d


# --- new lines, lines that leave and come back -----------------------------------------------------------

def test_a_new_line_is_on_new_and_looked_at_first(two, play, lib):                       # noqa: F811
    switch(two, "MASTERS", "2025")
    lib("2024", "2025", "2026", "2027")
    two.today.settle()
    assert off_now(two) == ["2025"] and fresh_now(two) == ["2027"] and told(two)[3] == {"s": "never", "fresh": True}
    play.play(MASTERS={"rows": [NONE] * 4}, SRGB={"rows": [NONE] * 4})
    r = press(two, ["MASTERS"])
    assert r["over"]["key"] == "over.changed" and play.started == []
    look(two, ["MASTERS"])
    assert fresh_now(two) == ["2027"]                                                    # still new: nothing was done with it
    assert press(two, ["MASTERS"])["word"] == "some" and fresh_now(two) == [] and play.started == ["MASTERS dry rows 1,3,4", "MASTERS rows 1,3,4"]


def test_a_line_that_leaves_and_comes_back_is_still_off(two, play, lib):                # noqa: F811
    switch(two, "MASTERS", "2025", "2026")
    lib("2024", "2026")
    two.today.settle()
    lib(*YEARS)
    two.today.settle()
    assert off_now(two) == ["2025", "2026"] and fresh_now(two) == []


def test_an_empty_list_forgets_nothing(two, play, lib):                                  # noqa: F811
    """His drive was away, and his program wrote a list without a line."""
    switch(two, "MASTERS", "2025")
    play.src["MASTERS"], play.why["MASTERS"] = [], ["today.why.empty"]
    two.today.read()
    two.today.settle()
    play.why.clear()
    lib(*YEARS)
    two.today.settle()
    assert off_now(two) == ["2025"] and fresh_now(two) == []


@pytest.mark.parametrize("why", ["today.why.list", "today.why.list_gone", "today.why.unread", "another file", "the .bat", "another window"])
def test_a_list_nobody_could_read_forgets_nothing(two, play, lib, why, monkeypatch):     # noqa: F811
    """Unknown is not "gone": the line would come back on."""
    switch(two, "MASTERS", "2025")
    lock = routine.Lock()
    if why.startswith("today."):
        play.src["MASTERS"], play.why["MASTERS"] = [], [why]
    else:
        play.src["MASTERS"] = play.lists[:1]
    two.today.read()
    if why == "another file":                                                            # it is being written this instant
        os.utime(play.folder / "m.csv", (5, 5))
    if why == "the .bat":
        monkeypatch.setattr(others, "commands", lambda: [(4, ["py", "jxl_photo.py", "--run-preset", "MASTERS"])])
    if why == "another window":
        assert lock.take()
    two.today.settle()
    lock.free()
    play.why.clear()
    lib(*YEARS)
    assert off_now(two) == ["2025"]


def test_a_preset_switched_off_stays_off_with_what_comes(two, play, lib):                # noqa: F811
    switch(two, "MASTERS")
    lib("2024", "2027")
    two.today.settle()
    assert off_now(two) == ["2024", "2027"] and fresh_now(two) == ["2027"]
    assert press(two)["over"]["step"] == "SRGB" and play.started == []                   # (only the other list asks for a new look)


# --- a list that a program of the user's writes ------------------------------------------------------------

WRITES = "import json, os, sys\nh = os.path.dirname(os.path.abspath(__file__))\nopen(os.path.join(h, 'wrote.txt'), 'a').write('x')\nprint('found')\nsys.exit(json.load(open(os.path.join(h, 'play.json'))).get('first', 0))\n"


@pytest.fixture
def listed(app, play, lib):                                                              # noqa: F811
    """JPEG's list is written by a program; when it runs it becomes play.next."""
    (play.folder / "list_them.py").write_text(WRITES, "utf-8")
    play.steps([{"preset": "MASTERS"}, {"preset": "JPEG", "first": {"program": "list_them.py", "word": "jpeg", "nothing": 10}}])
    lib("2024", presets=["MASTERS"])
    lib("a", "b", "c", presets=["JPEG"])
    allow(app)
    begin(app)
    play.next = None
    seen = lambda: (play.folder / "wrote.txt").stat().st_size if (play.folder / "wrote.txt").exists() else 0
    read, last = type(app.today).read, [0]

    def reading(t, folder=None):
        if play.next is not None and seen() > last[0]:
            for n in play.next:
                (play.lib / n).mkdir(exist_ok=True)
            play.src["JPEG"] = [str(play.lib / n) for n in play.next]
            play.play(JPEG={"rows": [NONE] * len(play.next)})
        last[0] = seen()
        read(t, folder)
    app.today.read = lambda folder=None: reading(app.today, folder)
    play.wrote = seen
    play.play(JPEG={"rows": [NONE] * 3})
    look(app, ["MASTERS", "JPEG"])
    (play.folder / "started.txt").unlink()
    return app


def test_a_line_born_after_the_question_runs_and_is_named(listed, play):                 # noqa: F811
    switch(listed, "JPEG", "b")
    play.next = ["a", "b", "c", "d"]
    r = press(listed)
    assert play.started == ["MASTERS", "JPEG rows 1,3,4"] and r["word"] == "some"
    assert r["came"] == [{"name": "JPEG", "src": [str(play.lib / "d")]}] and [Path(x).name for x in r["off"][0]["src"]] == ["b"]
    assert fresh_now(listed, "JPEG") == []                                               # it ran: it is new no more


def test_the_same_with_everything_on(listed, play):                                      # noqa: F811
    play.next = ["a", "b", "c", "d"]
    r = press(listed)
    assert play.started == ["MASTERS", "JPEG"] and r["word"] == "good" and r["came"] == [{"name": "JPEG", "src": [str(play.lib / "d")]}]


def test_its_line_leaves_and_comes_back(listed, play):                                   # noqa: F811
    switch(listed, "JPEG", "b")
    play.next = ["a", "c"]
    r = press(listed, ["JPEG"])
    assert play.started == ["JPEG rows 1,2"] and r["word"] == "good" and r["off"] == []  # what is off is not in the list any more
    play.next = ["a", "b", "c"]
    r = press(listed, ["JPEG"])
    assert play.started[-1] == "JPEG rows 1,3" and off_now(listed, "JPEG") == ["b"] and r["came"] == [] and [Path(x).name for x in r["off"][0]["src"]] == ["b"]


def test_all_its_lines_are_off(listed, play):                                            # noqa: F811
    """One by one: his program may still find something new. As a whole: it is not even started."""
    switch(listed, "JPEG", "a", "b", "c")
    n = play.wrote()
    r = press(listed)
    assert says(r) == ["good", "off"] and play.wrote() == n + 1 and play.started == ["MASTERS"] and r["word"] == "some"
    play.next = ["a", "b", "c", "d"]
    r = press(listed)
    assert play.started[-1] == "JPEG rows 4" and r["came"]
    switch(listed, "JPEG")
    n = play.wrote()
    r = press(listed)
    assert says(r) == ["good", "off"] and play.wrote() == n and r["off"][0]["all"]


def test_a_program_that_changed_does_not_stand_in_the_way_of_what_is_on(listed, play):   # noqa: F811
    switch(listed, "JPEG")
    (play.folder / "list_them.py").write_text(WRITES + "#\n", "utf-8")                   # it would need a new yes
    r = press(listed)
    assert says(r) == ["good", "off"] and play.started == ["MASTERS"]


def test_it_finds_nothing_while_one_is_off(listed, play):                                # noqa: F811
    switch(listed, "JPEG", "b")
    play.play(first=10)
    r = press(listed, ["JPEG"])
    assert says(r) == ["nothing"] and r["word"] == "some" and r["steps"][0]["result"]["off"] == 1        # its line is still in the list
    switch(listed, "JPEG", "b", on=True)
    assert press(listed, ["JPEG"])["word"] == "good"


def test_a_line_of_such_a_list_that_was_off_at_the_look(listed, play):                   # noqa: F811
    switch(listed, "JPEG", "b")
    play.presets["JPEG"]["d"] = 0.5
    play.save()
    listed.today.read()
    look(listed, ["JPEG"])
    switch(listed, "JPEG", "b", on=True)
    play.begin = (play.folder / "started.txt").unlink()
    assert by(listed, "JPEG")["unseen"] == [str(play.lib / "b")] and press(listed, ["JPEG"])["over"]["key"] == "over.unseen" and play.started == []


# --- what feeds what ---------------------------------------------------------------------------------------------

@pytest.fixture
def chain(two, play, monkeypatch):                                                       # noqa: F811
    """MASTERS, SRGB, and OTHER, which reads what SRGB makes."""
    read = type(two.today).read

    def longer(t, folder=None):
        read(t, folder)
        for p in t.presets:
            if p["name"] == "OTHER":
                p["after"] = ["SRGB"]
                for r in p["rows"]:
                    r["from"] = "SRGBx"
    monkeypatch.setattr(type(two.today), "read", longer)
    play.src["OTHER"] = play.lists
    play.steps([{"preset": "MASTERS"}, {"preset": "SRGB"}, {"preset": "OTHER"}])
    two.today.read()
    begin(two)
    play.play(MASTERS={"rows": [GOOD] * 3, "src": play.lists}, SRGB={"rows": [NONE] * 3, "src": play.lists}, OTHER={"rows": [NONE] * 3, "src": play.lists})
    look(two, ["MASTERS", "SRGB", "OTHER"])
    play.begin()
    return two


def test_the_warning_goes_back_to_the_first_line_of_the_chain(chain, play):              # noqa: F811
    marks = lambda n, kind="dry": [x.get(kind) for x in by(chain, n)["lines"]]
    assert not any(marks("SRGB") + marks("OTHER") + marks("MASTERS", "bare"))
    switch(chain, "MASTERS", "2025")
    first = [["MASTERS", play.lists[1]]]
    assert marks("SRGB") == marks("OTHER") == [None, first, None]                        # OTHER's own feeder is on: it gets old pictures all the same
    assert chain.today.public()["warns"] == [{"off": first[0], "kind": "dry", "names": ["SRGB", "OTHER"]}]
    switch(chain, "SRGB", "2025")
    assert marks("SRGB") == [None] * 3 and marks("OTHER") == [None, first, None]
    switch(chain, "MASTERS", "2025", on=True)
    srgb = [["SRGB", play.lists[1]]]
    assert marks("OTHER") == [None, srgb, None] and marks("MASTERS", "bare") == [None, srgb, None]          # the other way round
    r = press(chain)
    assert r["warns"] == [{"off": srgb[0], "kind": "bare", "names": ["MASTERS"]}, {"off": srgb[0], "kind": "dry", "names": ["OTHER"]}] and r["word"] == "some"


def test_copies_of_what_was_there_already_are_not_up_to_date(chain, play):               # noqa: F811
    """Only SRGB, all of its lines on, and all went through: but MASTERS 2025 was off."""
    switch(chain, "MASTERS", "2025")
    r = press(chain, ["SRGB"])
    assert says(r) == ["good"] and r["word"] == "some" and r["steps"][0]["result"]["dry"] == 1 and not r["off"] and r["warns"]
    assert not chain.today.public()["results"]["SRGB"]["whole"]
    switch(chain, "MASTERS", "2025", on=True)
    assert press(chain, ["SRGB"])["word"] == "good" and chain.today.public()["results"]["SRGB"]["whole"]


def test_nothing_is_waited_for_from_a_line_that_is_off(chain, play):                     # noqa: F811
    assert [x.get("after") for x in told(chain, "SRGB")] == ["MASTERS"] * 3
    switch(chain, "MASTERS", "2025")
    assert [x.get("after") for x in told(chain, "SRGB")] == ["MASTERS", None, "MASTERS"]


def test_a_folder_only_one_list_has(chain, play, lib):                                   # noqa: F811
    lib("2024", "2025", "2026", "2027", presets=["MASTERS"])
    gaps = lambda: [(g["from"], g["to"], g["names"]) for g in chain.today.public()["gaps"]]
    assert gaps() == [("MASTERS", "SRGB", ["2027"])]
    switch(chain, "MASTERS", "2027")
    assert gaps() == []                                                                  # nothing is made there


# --- what was shown is what runs ------------------------------------------------------------------------------------

def test_switched_in_another_window_after_the_page_was_drawn(two, play):                 # noqa: F811
    b = again(play)
    try:
        old = {p["name"]: p["switches"] for p in two.today.public()["presets"]}
        for on, showed in ((False, old), (True, None)):
            if showed is None:
                showed = {p["name"]: p["switches"] for p in two.today.public()["presets"]}
            switch(b, "MASTERS", "2025", on=on)
            r = press(two, ["MASTERS"], switches=showed)
            assert r["over"] == {"key": "over.switched", "step": "MASTERS"} and play.started == [], on
        switch(b, "MASTERS", "2025")
        assert off_now(two) == ["2025"]                                                  # the same file for both
        assert press(two, ["MASTERS"])["word"] == "some" and play.started == ["MASTERS rows 1,3"]
        r = press(two, ["MASTERS"], switches={})                                         # a page that says nothing of it
        assert r["over"]["key"] == "over.switched" and len(play.started) == 1
    finally:
        b.close()


def test_nobody_switches_while_a_run_goes_on(two, play):                                 # noqa: F811
    play.play(MASTERS={"wait": 60, "rows": [GOOD] * 3})
    b = again(play)
    try:
        press(two, ["MASTERS"], wait=False)
        until(lambda: play.listening)
        before = kept()
        for a, key in ((two, "err.look_on"), (b, "today.other_on")):
            with pytest.raises(server.Problem) as e:
                switch(a, "MASTERS", "2025")
            assert e.value.key == key
        with pytest.raises(engine.Refused):
            two.today.switch([("MASTERS", None, False)])
        assert kept() == before
        two.today.stop()
        until(lambda: not two.today.busy)
        switch(b, "MASTERS", "2025")
        assert off_now(two) == ["2025"]
    finally:
        b.close()


@pytest.mark.parametrize("how,over", [("off", "over.switched"), ("on", "over.switched"), ("broken", "over.lines_unread"), ("gone", "over.lines_unread"), ("all", "over.switched")])
def test_the_file_is_another_one_before_the_next_step(two, play, how, over):             # noqa: F811
    """By hand, or by a program that knows no lock: the step it is about does not start."""
    switch(two, "SRGB", "2025")
    play.play(MASTERS={"wait": 1.5, "rows": [GOOD] * 3}, SRGB={"rows": [NONE] * 3})
    press(two, wait=False)
    until(lambda: play.listening)
    d = kept()
    e = next(iter(d["folders"].values()))["SRGB"]
    if how == "off":
        e["off"].update(gone_off(key_of(two, "SRGB", "2024")))
    elif how == "on":
        e["off"] = {}
    elif how == "all":
        e["all"] = True
    if how == "gone":
        switches.file().unlink()
    else:
        switches.file().write_text("{ half" if how == "broken" else json.dumps(d), "utf-8")
    until(lambda: not two.today.busy)
    r = two.today.public()["routine"]
    assert r["over"] == {"key": over, "step": "SRGB"} and play.started == ["MASTERS"] and says(r) == ["good", None]


def test_the_list_was_edited_between_the_look_and_the_press(two, play, lib):             # noqa: F811
    switch(two, "MASTERS", "2025")
    lib("2023", *YEARS)                                                                  # every number means another folder now
    r = press(two, ["MASTERS"])
    assert r["over"]["key"] == "over.changed" and play.started == []


def test_kept_as_off_but_not_in_the_list_just_now(two, play, lib):                       # noqa: F811
    """The list lost the line, and may have it again before the wizard reads it:
    then nothing may run without the numbers."""
    switch(two, "MASTERS", "2025")
    lib("2024", "2026")
    play.play(MASTERS={"rows": [GOOD] * 2}, SRGB={"rows": [NONE] * 2})
    look(two, ["MASTERS"])
    play.begin()
    r = press(two, ["MASTERS"])
    assert play.started == ["MASTERS rows 1,2"] and r["word"] == "good"


# --- the file of switches --------------------------------------------------------------------------------------------

def one(**k):
    return {**switches.blank(), "known": [], **k}


def gone_off(key, **k):
    return {key: {"src": "E:\\x", "ids": [], "was": "", "gone": "", **k}}


BROKEN = {"half": lambda t, f: t[:len(t) // 2], "empty": lambda t, f: "", "of this branch, by single photos": lambda t, f: json.dumps({"schema": 1, "folders": {f: {"MASTERS": {"all": False, "n": 1, "off": {}, "on": {}, "known": None}}}}), "a list": lambda t, f: "[]", "later": lambda t, f: t.replace('"schema": 2', '"schema": 3'), "true": lambda t, f: t.replace('"schema": 2', '"schema": true'),
          "more": lambda t, f: t.replace('"schema": 2', '"schema": 2, "order": []'), "folder": lambda t, f: json.dumps({"schema": 2, "folders": {f: 3}}), "no folders": lambda t, f: '{"schema": 2}',
          "entry": lambda t, f: json.dumps({"schema": 2, "folders": {f: {"MASTERS": {"off": []}}}}), "words": lambda t, f: json.dumps({"schema": 2, "folders": {f: {"MASTERS": one(off="2025")}}}),
          "a number": lambda t, f: json.dumps({"schema": 2, "folders": {f: {"SRGB": one(off=gone_off("x", ids="1"))}}}), "all": lambda t, f: json.dumps({"schema": 2, "folders": {f: {"SRGB": one(all=1)}}}), "known": lambda t, f: json.dumps({"schema": 2, "folders": {f: {"SRGB": one(known=[3])}}}), "gone": lambda t, f: json.dumps({"schema": 2, "folders": {f: {"SRGB": one(off=gone_off("x", gone="yes"))}}}), "deep": lambda t, f: "[" * 200000, "bytes": lambda t, f: "\udcff"}


@pytest.mark.parametrize("how", BROKEN)
def test_a_file_that_cannot_be_read_starts_nothing(two, play, how):                      # noqa: F811
    switch(two, "MASTERS", "2025")
    f, folder = switches.file(), os.path.normcase(two.today.folder)
    f.write_bytes(BROKEN[how](f.read_text("utf-8"), folder).encode("utf-8", "surrogateescape"))
    old = f.read_bytes()
    s = two.today.public()
    assert s["switches"]["problem"] and off_now(two) == [] and by(two)["switches"] == ""
    r = press(two, ["MASTERS"])
    assert r["over"] == {"key": "over.lines_unread", "step": "MASTERS"} and play.started == [] and r["word"] == "over"
    with pytest.raises(server.Problem) as e:                                             # nor is anything written over it
        switch(two, "MASTERS", "2025")
    assert e.value.key == "sw.unread" and f.read_bytes() == old
    two.today.settle()
    look(two, ["MASTERS"])                                                               # to look at all of them harms nobody
    assert play.started == ["MASTERS dry"] and f.read_bytes() == old
    two.call("lines", {"do": "reset"})
    s = two.today.public()
    aside = list(paths.data_dir().glob("lines_*_old.json"))
    assert not s["switches"]["problem"] and off_now(two) == [] and [x.read_bytes() for x in aside] == [old]
    switch(two, "MASTERS", "2025")
    assert press(two, ["MASTERS"])["word"] == "some"


def test_another_folders_part_is_left_alone(two, play):                                  # noqa: F811
    switch(two, "MASTERS", "2025")
    d = kept()
    mine = os.path.normcase(two.today.folder)
    theirs = {"MASTERS": one(off=dict(d["folders"][mine]["MASTERS"]["off"]))}
    d["folders"] = {mine: {"MASTERS": 3}, "e:\\other kit": theirs}
    switches.file().write_text(json.dumps(d), "utf-8")
    assert two.today.public()["switches"]["problem"]
    two.call("lines", {"do": "reset"})
    assert kept()["folders"]["e:\\other kit"] == theirs and kept()["folders"][mine] == {} and off_now(two) == []
    d["folders"] = {mine: d["folders"][mine], "e:\\other kit": 3}                        # and a broken one of theirs is not mine
    d["folders"][mine] = theirs
    switches.file().write_text(json.dumps(d), "utf-8")
    assert not two.today.public()["switches"]["problem"] and off_now(two) == ["2025"]
    switch(two, "MASTERS", "2024")
    assert kept()["folders"]["e:\\other kit"] == 3


def test_a_preset_of_the_same_name_in_another_folder(two, play, tmp_path):               # noqa: F811
    switch(two, "MASTERS", "2025")
    s = switches.Switches()
    s.use(str(tmp_path / "another kit"))
    keys = two.today.keys_of(two.today.by_name("MASTERS"))
    off = lambda: set(switches.judge(s.entry("MASTERS"), keys))
    assert off() == set() and off_now(two, "SRGB") == [] and off_now(two, "OTHER") == []
    s.set([("MASTERS", None, False)], {"MASTERS": dict.fromkeys(keys, "x")})
    assert off_now(two) == ["2025"] and off() == set(keys)


def test_settings_are_written_while_somebody_reads_them(two):
    """A yes to a program of the user's was lost now and then: the page read the same file in that instant."""
    f, stop = paths.settings_file(), []

    def read():
        while not stop:
            paths.read_json(f)
            time.sleep(0.001)
    ts = [threading.Thread(target=read) for _ in range(2)]
    [t.start() for t in ts]
    try:
        for n in range(150):
            two.settings["d"] = n
            two.save_settings()
            assert json.loads(f.read_text("utf-8"))["d"] == n
    finally:
        stop.append(1)
        [t.join() for t in ts]


def test_what_cannot_be_written_is_not_switched(two, play, monkeypatch):                 # noqa: F811
    monkeypatch.setattr(switches, "_write", lambda *a: (_ for _ in ()).throw(OSError(28, "full")))
    before = kept()
    with pytest.raises(server.Problem) as e:
        switch(two, "MASTERS", "2025")
    assert e.value.key == "sw.not_written" and off_now(two) == [] and kept() == before
    assert routine.Lock().take(0)


def test_two_windows_write_at_once(two, play):                                           # noqa: F811
    b = again(play)
    got = []

    def click(a, name, folder):
        for _ in range(40):
            try:
                return switch(a, name, folder)
            except server.Problem as e:
                got.append(e.key)
                time.sleep(0.02)
    try:
        ts = [threading.Thread(target=click, args=x) for x in ((two, "MASTERS", "2024"), (b, "MASTERS", "2025"), (two, "SRGB", "2026"), (b, "SRGB", "2024"))]
        [t.start() for t in ts]
        [t.join() for t in ts]
        assert off_now(two) == off_now(b) == ["2024", "2025"] and off_now(two, "SRGB") == ["2024", "2026"] and set(got) <= {"today.other_on"}
    finally:
        b.close()


@pytest.mark.parametrize("bad", [{}, {"set": []}, {"set": [{"name": "MASTERS", "keys": [], "on": False}]}, {"set": [{"name": "MASTERS", "keys": None, "on": 0}]}, {"set": [{"name": "MASTERS", "keys": "x", "on": False}]},
                                 {"set": [{"name": "MASTERS", "keys": ["x"], "on": False}]}, {"set": [{"name": "gone", "keys": None, "on": False}]}, {"set": [{"name": "MASTERS", "keys": [3], "on": True}]}])
def test_the_page_names_lines_of_the_lists_and_nothing_else(two, bad):
    before = kept()
    with pytest.raises((server.Problem, KeyError, ValueError)):
        two.call("lines", bad)
    assert kept() == before


def test_a_preset_the_window_never_starts_has_no_switch(two, play):                      # noqa: F811
    play.why["MASTERS"] = ["today.why.deletes"]
    two.today.read()
    with pytest.raises(server.Problem):
        switch(two, "MASTERS", "2025")
    with pytest.raises(server.Problem):
        two.call("look", {"names": ["MASTERS"]})
    assert press(two)["over"]["key"] == "over.preset" and play.started == []


# --- an older jxl-photo ----------------------------------------------------------------------------------------------

def test_scripts_that_cannot_leave_out_a_line(two, play):                                # noqa: F811
    switch(two, "MASTERS", "2025")
    play.can = False                                                                     # he put the older ones back
    two.today.read()
    assert not two.today.public()["switches"]["can"] and off_now(two) == ["2025"]
    with pytest.raises(server.Problem) as e:
        switch(two, "MASTERS", "2024")
    assert e.value.key == "sw.old"
    r = press(two, ["MASTERS"])
    assert r["over"] == {"key": "over.no_rows", "step": "MASTERS"} and play.started == []
    look(two, ["MASTERS"])
    assert play.started == ["MASTERS dry"]
    two.call("lines", {"do": "all_on"})
    assert press(two, ["MASTERS"])["word"] == "good" and play.started[-1] == "MASTERS"


def test_the_words_a_preset_may_get(tmp_path, monkeypatch, play):                        # noqa: F811
    f = routine.new_folder(routine.runs_dir(), "x")
    p = {"name": "MASTERS", "rows": [{"src": "a"}, {"src": "b"}], "whole": [["a", "a", None, {}], ["b", "b", 7, {"sharpen": "print"}]]}
    rows = engine.rows_file(f, p, [2])
    assert json.loads(rows.read_text("utf-8")) == {"schema": 1, "preset": "MASTERS", "list": p["whole"], "run": [2]}
    c = engine.preset_cmd(str(play.folder), "MASTERS", False, rows)
    assert c[2:] == ["--run-preset", "MASTERS", "--rows", str(rows)] and engine.preset_cmd(str(play.folder), "MASTERS", True, rows) == c + ["--dry-run"]
    other = tmp_path / "rows.json"
    other.write_text("{}", "utf-8")
    (f / "more.json").write_text("{}", "utf-8")
    for bad in (c + ["--overwrite"], c + ["--rows", str(rows)], c[:4] + ["--rows"], c[:4] + ["--overwrite", str(rows)], c[:5] + [str(other)], c[:5] + [str(f / "more.json")], c[:5] + [str(f / "gone" / "rows.json")],
                c[:5] + [str(f / ".." / ".." / ".." / ".." / ".." / "rows.json")], c[:4] + ["--dry-run", "--rows", str(rows)], c[:5] + ["--dry-run"]):
        with pytest.raises(engine.Refused):
            engine.check_preset(bad)
    for run in ([], [0], [3], [1, 1]):
        with pytest.raises(engine.Refused):
            engine.rows_file(f, p, run)
    with pytest.raises(engine.Refused):
        engine.rows_file(f, {**p, "whole": p["whole"][:1]}, [1])


# --- the wizard's word is checked ----------------------------------------------------------------------------------------

def test_a_line_that_is_off_begins_all_the_same(two, play):                              # noqa: F811
    """It never should. Then everything ends at once, and nothing is called done."""
    switch(two, "MASTERS", "2025")
    play.play(MASTERS={"rows": [GOOD] * 3, "wait": 60, "say": [f"[1/2] row 2 | 7 | {play.lists[1]} → x"]})
    r = press(two, ["MASTERS"])
    assert r["over"] == {"key": "over.astray", "step": "MASTERS", "what": play.lists[1]} and r["word"] == "over" and r["steps"][0]["result"]["say"] == "stopped"


def test_a_name_broken_on_the_wizards_screen_is_no_alarm(two, play):                     # noqa: F811
    """It says the number of the row, and has compared the list itself: the text behind it may be cut, or look like another line."""
    switch(two, "MASTERS", "2025")
    log = "  10:00:00 | INFO | "
    play.play(MASTERS={"rows": [NONE] * 3, "say": [f"[1/2] row 1 | 7 | {play.lists[1]}", "写真 → x", log + "Input: " + play.lists[1], log + "Files found: 2", f"[2/2] row 3 | 7 | {play.lists[2][:9]}", "x"]})
    r = press(two, ["MASTERS"])
    assert r["word"] == "some" and r["over"] is None and words(two, which="now") == ["none", "off", "none"]


def test_what_goes_on_is_told_of_the_right_line(two, play):                              # noqa: F811
    switch(two, "MASTERS", "2024")
    log = "  10:00:00 | INFO | "
    play.play(MASTERS={"rows": [NONE, GOOD, GOOD], "wait": 60, "say": [f"[1/2] row 2 | 7 | {play.lists[1]} → x", log + "[1/2] OK | a", log + "[2/2] OK | b", f"[2/2] row 3 | 7 | {play.lists[2]} → x", log + "Files found: 9", log + "[1/6] OK | a"]})
    press(two, wait=False)
    until(lambda: play.listening and words(two, which="now")[2] == "work")
    assert words(two, which="now") == ["off", "through", "work"] and words(two, "SRGB", "now") == ["wait"] * 3
    r = two.today.public()["routine"]
    assert (r["now"]["folder"], r["now"]["row"], r["now"]["rows"], r["bar"]["rows"], r["bar"]["n"]) == (play.lists[2], 2, 2, 2, 8)      # two made, and the six of the look: not those of 2024
    two.today.stop()
    until(lambda: not two.today.busy)


R = {"exit": 0, "state": "ok", "total": {"todo": 2, "over": 0, "same": 0, "corrupt": 0, "err": 0}, "folders": 2, "run": [1, 3], "of_rows": 3, "off": 1, "rows_off": [2],
     "rows": [{"n": n, "state": "ok", "todo": 1, "over": 0, "same": 0, "corrupt": 0, "err": 0} for n in (1, 3)]}


@pytest.mark.parametrize("change,want", [
    ({}, "some"), ({"rows_off": []}, "part"), ({"rows_off": [1]}, "part"), ({"rows_off": [2, 3]}, "part"), ({"run": [1, 2]}, "part"), ({"run": None, "off": 0, "rows_off": []}, "part"), ({"of_rows": 4}, "part"), ({"of_rows": None}, "part"),
    ({"folders": 3}, "part"), ({"exit": 1}, "look"), ({"noted": ["x"]}, "some"), ({"run": [1, 2], "of_rows": 2, "rows_off": [], "off": 0, "rows": [{**R["rows"][0], "n": n} for n in (1, 2)]}, "good"), ({"total": {**R["total"], "todo": 3}}, "part"),
    ({"run": None, "of_rows": None, "off": 0}, "part")])
def test_good_is_only_what_ran_and_all_of_it(change, want):
    r = {**R, **change}
    assert summary.say({k: v for k, v in r.items() if v is not None}, r["folders"]) == want


def test_the_summary_of_a_chosen_run_is_read_as_the_wizard_writes_it():
    s = summary.read_summary("""[DRY RUN] Manifest complete: 1 entries - 1 ok, 0 with failures, 0 cancelled
Rows of the list: 1 of 3 chosen, 2 off (not run, not counted)
  #  mode folder                           OK    ovw   skip corrupt    err
  2  7    E:\\2025                          12      3   8412       0      0
  TOTAL files                              12      3   8412       0      0

ENTRIES (full paths)
  [2] mode 7 | ok | E:\\2025

ROWS SWITCHED OFF, NOT RUN (full paths)
  [1] off | mode 7 | E:\\2024
  [3] off | mode 7 | E:\\2026

FULL LIST: NOT A PERFECT OUTPUT
  [2] policy | E:\\2025\\x.tif
      -> as asked
""")
    assert [(r["n"], r["src"], r["todo"]) for r in s["rows"]] == [(2, "E:\\2025", 12)] and s["rows_off"] == [1, 3] and [i["class"] for i in s["items"]] == ["policy"]


def test_two_lines_of_one_folder_one_of_them_off():
    rows = [{"src": "E:\\a", "dst": d, "mode": 2} for d in ("E:\\x", "E:\\y", "E:\\z")]
    said_ = [{"n": 3, "src": "E:\\a", "todo": 3}]
    assert lines.pair(said_, rows) == {} and lines.pair(said_, rows, [3]) == {3: said_[0]}
    assert lines.pair([{"n": 3, "todo": 3}], rows, [3]) == {3: {"n": 3, "todo": 3}} and lines.pair(said_, rows, [2]) == {}


# --- more than half would be replaced -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("origin,row,most", [
    ("jxl", ["ok", 12, 12, 11, 0, 0], {"n": 12, "of": 23}), ("jxl", ["ok", 12, 12, 12, 0, 0], None), ("jxl", ["ok", 9, 9, 0, 0, 0], None), ("jxl", ["ok", 10, 10, 0, 0, 0], {"n": 10, "of": 10}), ("jxl", ["ok", 40, 0, 0, 0, 0], None),
    ("tiff", ["ok", 1, 1, 0, 0, 0], {"n": 1, "of": 1}), ("tiff", ["ok", 9, 9, 1, 0, 0], None), ("jpeg", ["ok", 9, 9, 0, 0, 0], {"n": 9, "of": 9}), ("tiff", ["ok", 30, 12, 5, 0, 1], {"n": 12, "of": 17})])
def test_most_would_be_replaced_needs_a_yes_of_its_own(two, play, origin, row, most, monkeypatch):            # noqa: F811
    """Ten or more and more than half; of masters made from originals also fewer, when it is all of them."""
    read = type(two.today).read

    def other(t, folder=None):
        read(t, folder)
        t.presets[0]["origin"] = origin
    monkeypatch.setattr(type(two.today), "read", other)
    two.today.read()
    play.play(MASTERS={"rows": [row, ["ok", 0, 0, 0, 0, 0], ["ok", 0, 0, 0, 0, 0]], "src": play.lists}, SRGB={"rows": [NONE] * 3})
    look(two, ["MASTERS", "SRGB"])
    play.begin()
    assert by(two)["most"] == most
    if most:
        for no in ({}, {"MASTERS": most["n"] - 1}, {"SRGB": most["n"]}):                 # no yes, or one to another number
            r = press(two, sure=no)
            assert r["over"] == {"key": "over.most", "step": "MASTERS", "what": most["n"]} and play.started == []
    assert press(two, sure=["MASTERS"])["word"] == ("look" if row[5] else "good") and play.started == ["MASTERS", "SRGB"]


@pytest.mark.parametrize("sure", [["MASTERS"], "MASTERS", {"MASTERS": "12"}, {"MASTERS": True}, 1])
def test_a_yes_is_to_a_number(two, sure):
    with pytest.raises((server.Problem, ValueError)):
        two.call("routine", {"steps": {"MASTERS": by(two)["of"]}, "switches": {}, "sure": sure})
    assert not two.today.busy


def test_only_what_is_on_is_counted_for_that(two, play):                                 # noqa: F811
    play.play(MASTERS={"rows": [["ok", 19, 19, 5, 0, 0], ["ok", 0, 0, 20, 0, 0], ["ok", 0, 0, 20, 0, 0]], "src": play.lists})
    look(two, ["MASTERS"])
    assert by(two)["most"] is None                                                       # 19 of 64
    switch(two, "MASTERS", "2025", "2026")
    assert by(two)["most"] == {"n": 19, "of": 24} and press(two, ["MASTERS"])["over"]["key"] == "over.most"
    switch(two, "MASTERS", "2025", "2026", on=True)
    switch(two, "MASTERS", "2024")
    assert by(two)["most"] is None and press(two, ["MASTERS"])["word"] == "some"


def test_the_copies_of_masters_that_were_made_again(two, play):                          # noqa: F811
    """MASTERS alone made them all again. SRGB's look is older than that: its number is not known, and still it asks."""
    play.play(MASTERS={"rows": [["ok", 30, 30, 0, 0, 0]] * 3, "src": play.lists}, SRGB={"rows": [["ok", 0, 0, 30, 0, 0]] * 3, "src": play.lists})
    look(two, ["MASTERS", "SRGB"])
    assert by(two, "SRGB")["most"] is None
    assert press(two, ["MASTERS"], sure=["MASTERS"])["word"] == "good"
    assert by(two, "SRGB")["most"] == {"n": 90, "of": 90, "by": "MASTERS"}
    switch(two, "SRGB", "2024")
    assert by(two, "SRGB")["most"] == {"n": 60, "of": 60, "by": "MASTERS"}
    r = press(two, ["SRGB"])
    assert r["over"] == {"key": "over.most", "step": "SRGB", "what": 60}
    play.play(SRGB={"rows": [["ok", 30, 30, 0, 0, 0]] * 3, "src": play.lists})
    assert press(two, ["SRGB"], sure=["SRGB"])["word"] == "some" and by(two, "SRGB")["most"] is None


def test_in_one_run_the_yes_to_the_masters_is_enough(two, play):                         # noqa: F811
    play.play(MASTERS={"rows": [["ok", 30, 30, 0, 0, 0]] * 3, "src": play.lists}, SRGB={"rows": [["ok", 0, 0, 30, 0, 0]] * 3, "src": play.lists})
    look(two, ["MASTERS", "SRGB"])
    play.begin()
    assert press(two, sure=["MASTERS"])["word"] == "good" and play.started == ["MASTERS", "SRGB"]


# --- the history ------------------------------------------------------------------------------------------------------------------

def test_a_run_solves_only_the_lines_that_were_on(two, play):                            # noqa: F811
    bad = {"rows": [NONE, ["failed", 0, 0, 5, 0, 1], NONE], "exit": 1, "items": [["environment", "E:\\x\\a.tif", "locked"]], "item_row": 2}
    play.play(MASTERS=bad)
    press(two, ["MASTERS"])
    assert waiting() == ["a.tif"]
    switch(two, "MASTERS", "2025")
    play.play(MASTERS={"rows": [NONE] * 3})
    press(two, ["MASTERS"])
    look(two, ["MASTERS"])
    assert waiting() == ["a.tif"]                                                        # nobody tried that photo again
    switch(two, "MASTERS", on=True)
    switch(two, "MASTERS", "2024", "2026")
    press(two, ["MASTERS"])                                                              # only its own line is enough
    assert waiting() == []


def test_a_folder_that_failed_waits_until_it_is_on_again(two, play):                     # noqa: F811
    play.play(MASTERS={"rows": [NONE, ["killed"], NONE], "exit": 1})
    press(two, ["MASTERS"])
    left = lambda: [(o["task"], o["say"]) for o in memory.public()["open"]]
    assert left() == [("MASTERS", "part")]
    switch(two, "MASTERS", "2025")
    play.play(MASTERS={"rows": [NONE] * 3})
    press(two, ["MASTERS"])
    assert left() == [("MASTERS", "part")]
    switch(two, "MASTERS", on=True)
    press(two, ["MASTERS"])
    assert left() == []
    r = memory.public()["runs"]
    assert (r[1]["off"], r[1]["of_rows"], r[1]["say"]) == (1, 3, "some") and "off" not in r[0]


def test_two_runs_that_have_all_lines_between_them(two, play):                           # noqa: F811
    play.play(MASTERS={"rows": [["killed"], ["killed"], NONE], "exit": 1})
    press(two, ["MASTERS"])
    play.play(MASTERS={"rows": [NONE] * 3})
    for some, left in (("2024", 1), ("2025", 1), ("2026", 0)):
        switch(two, "MASTERS", on=True)
        switch(two, "MASTERS", *[y for y in YEARS if y != some])
        press(two, ["MASTERS"])
        assert len(memory.public()["open"]) == left, some


# --- with the programs chosen in jxl-photo ------------------------------------------------------------------------------------------

def test_another_choice_of_programs_is_said_and_asks_for_no_new_look(two, play, tmp_path, monkeypatch):           # noqa: F811
    f = tmp_path / "choice.json"
    before = by(two)["of"]
    monkeypatch.setenv("JXLPHOTO_PROGRAMS", str(f))
    two.today.read()
    assert by(two)["of"] == before                                                       # nothing chosen: a count of before is what it was
    f.write_text("{}", "utf-8")
    two.today.read()
    p = by(two)
    assert p["changes"] == [{"k": "programs"}] and not p["again"] and press(two)["word"] == "good"
    monkeypatch.delenv("JXLPHOTO_PROGRAMS")
    around = lambda: routine.surroundings(play.folder).get("programs")
    before = around()
    (play.folder / ".jxl_photo_programs.json").write_text('{"x": 1}', "utf-8")           # beside his own scripts: that one counts
    assert around() not in (None, before)


# --- the same lines by folder ---

def lists(**presets):
    """{preset: its sources} as the wizard's reader gives them; a pair is a mode 2 line with its destination."""
    return [{"name": n, "rows": [{"src": s if isinstance(s, str) else s[0], "dst": "" if isinstance(s, str) else s[1], "mode": 7 if isinstance(s, str) else 2, "marker": "_EXPORT", "from": n, "to": n + "x"} for s in some]} for n, some in presets.items()]


def heads(presets):
    return lines.heads([{"name": p["name"], "units": {k: r["src"] for k, r in zip(lines.keys(p["rows"]), p["rows"])}} for p in presets])


def under(presets):
    got = heads(presets)
    keys = {k: r["src"] for p in presets for k, r in zip(lines.keys(p["rows"]), p["rows"])}
    assert not got or sorted(map(tuple, (x for h in got for x in h["lines"]))) == sorted((p["name"], k) for p in presets for k in lines.keys(p["rows"]))      # each line once
    return [(h["name"], h["at"], [(n, keys[k]) for n, k in h["lines"]]) for h in got]


def test_under_which_folder_a_line_falls():
    e = "D:\\2024\\240101_event\\CamA\\_EXPORT\\JPG_only"
    got = under(lists(M=["D:\\2024", "D:\\2025"], J=[(e, e[:-8] + "JXL")], S=["d:/2024/", "D:\\2026"]))
    assert got == [("2024", "D:\\", [("M", "D:\\2024"), ("J", e), ("S", "d:/2024/")]), ("2025", "D:\\", [("M", "D:\\2025")]), ("2026", "D:\\", [("S", "D:\\2026")])]
    assert under(lists(M=["D:\\2024", "E:\\2024"], S=["D:\\2024", "E:\\2024"])) == [("2024", d, [("M", d + "2024"), ("S", d + "2024")]) for d in ("D:\\", "E:\\")]
    nas = "\\\\nas\\fotos\\2024"
    assert [h[0] for h in under(lists(M=[nas, "Z:\\2024"], S=[nas]))] == ["2024", "2024"]                     # Z: may be the same place: nobody asks the network
    one = under(lists(M=["D:\\2024"], S=[("D:\\2024\\x\\a.jxl", "D:\\out"), ("E:\\y\\b.jxl", "D:\\out")]))
    assert [(h[0], [n for n, _ in h[2]]) for h in one] == [("2024", ["M", "S"]), ("y", ["S"])]                  # a photo as a line: with the folder that holds it
    whole = under(lists(M=["D:\\", "D:\\2024"], S=["D:\\2024"]))
    assert [(h[0], len(h[2])) for h in whole] == [("2024", 2), ("D:\\", 1)]                                   # a whole drive takes no others in
    assert under(lists(M=["D:\\20", "D:\\2024"], S=["D:\\2024"]))[1][0] == "2024"                         # D:\\20 does not hold D:\\2024


def test_it_is_only_offered_where_it_says_something():
    assert heads(lists(M=["D:\\2024", "D:\\2025"])) == [] == heads(lists(M=["D:\\a"], S=["D:\\b"])) == heads([]) == heads(lists(M=[]))


def test_a_folder_off_in_all_steps(two, play):                                             # noqa: F811
    """What the page sends for the switch of a folder: the same data and the same run."""
    assert [f["name"] for f in two.today.public()["folders"]] == ["lib"]                  # JPEG has the folder around them all in its list
    play.src["JPEG"] = play.src["OTHER"] = play.lists[:1]
    two.today.read()
    f = next(f for f in two.today.public()["folders"] if f["name"] == "2025")
    assert [n for n, _ in f["lines"]] == ["MASTERS", "SRGB"]
    two.call("lines", {"set": [{"name": n, "keys": [k], "on": False} for n, k in f["lines"]]})
    assert off_now(two) == off_now(two, "SRGB") == ["2025"] and press(two)["word"] == "some" and play.started == ["MASTERS rows 1,3", "SRGB rows 1,3"]


# --- through the real wizard ----------------------------------------------------------------------------------------------------------

def tags(kit):                                                                           # noqa: F811
    """Every JXL: its pixels and all its tags, but for the dates of the file and of the run."""
    import hashlib
    import subprocess
    out = {}
    for f in sorted(kit.lib.rglob("*.jxl")):
        raw = subprocess.run([paths.tool("djxl"), str(f), "-", "--output_format", "ppm"], capture_output=True).stdout
        d = json.loads(subprocess.run([paths.tool("exiftool"), "-j", "-G1", "-a", "-x", "System:all", "-x", "ExifTool:all", "-"], input=f.read_bytes(), capture_output=True).stdout)[0]
        assert raw and len(d) > 5 and d.pop("SourceFile")
        out[str(f.relative_to(kit.lib))] = hashlib.sha256(raw).hexdigest(), {k: v for k, v in d.items() if not re.search("MetadataDate|HistoryWhen", k)}
    return out


@needs
def test_off_then_on_makes_the_same_library(real, kit, tmp_path):                         # noqa: F811
    """Masters and their copies: first without 2024, then all; and beside it one plain run."""
    steps = ("MASTERS", "SRGB")
    before = originals(kit)
    real.today.settle()
    look(real, steps)
    for n in steps:
        switch(real, n, "2024")
    r = press(real, steps)
    assert r["word"] == "some" and [x["name"] for x in r["off"]] == list(steps), r
    made = jxls(kit)
    assert len(made) == 2 and all(f.startswith("2025") for f in made)
    real.call("lines", {"do": "all_on"})
    r = press(real, steps)
    assert r["word"] == "good" and originals(kit) == before, r
    now = jxls(kit)
    assert all(now[f] == made[f] for f in made)                                           # nothing made twice
    mine = tags(kit)
    for f in list(kit.lib.rglob("*.jxl")):
        f.unlink()
    look(real, steps)
    assert press(real, steps)["word"] == "good" and len(mine) == 6 and tags(kit) == mine


@needs
def test_the_list_changes_in_the_moment_it_starts(real, kit, monkeypatch):                # noqa: F811
    real.today.settle()
    look(real, ("MASTERS",))
    switch(real, "MASTERS", "2025")
    write = engine.rows_file

    def late(*a):
        f = write(*a)
        write_list(kit.folder / "m1.csv", [(kit.lib / y, "", 7, "tiff2jxl", "TIFF16", "16B_JXL") for y in ("2025", "2024")])
        return f
    monkeypatch.setattr(engine, "rows_file", late)
    r = press(real, ("MASTERS",))
    s = r["steps"][0]["result"]
    assert (s["say"], s["why"]) == ("refused", "sw.moved") and r["word"] == "refused" and not jxls(kit)


@needs
def test_two_lines_on_one_file_stay_refused_with_one_of_them_off(real, kit):              # noqa: F811
    """A shorter list would run, and the second photo take the first one's place."""
    import numpy as np
    import tifffile
    rows = []
    for n, shade in (("one", 9000), ("two", 50000)):
        d = kit.lib / n
        d.mkdir()
        tifffile.imwrite(d / "a.tif", np.full((60, 80, 3), shade, np.uint16), photometric="rgb")
        rows.append((d, kit.lib / "out", 2, "tiff2jxl"))
    write_list(kit.folder / "m1.csv", rows, ("Source", "Destination", "Mode", "Direction"))
    real.today.read()
    real.today.settle()
    for off in ("one", "two"):
        real.call("lines", {"do": "all_on"})
        switch(real, "MASTERS", off)
        look(real, ("MASTERS",))
        assert real.today.results["MASTERS"]["say"] == "refused"
        r = press(real, ("MASTERS",))
        assert r["over"]["key"] in ("over.never", "over.uncounted") and not jxls(kit)


@needs
def test_stopped_with_a_line_off_and_then_once_more(real, kit):                            # noqa: F811
    import numpy as np
    import tifffile
    d = kit.lib / "2024" / "Kyoto [final]" / "_EXPORT" / "TIFF16"
    noise = np.random.default_rng(1).integers(0, 65535, (1200, 1800, 3), np.uint16)
    for n in range(8):
        tifffile.imwrite(d / f"n{n}.tif", np.roll(noise, n), photometric="rgb", software="Capture One")
    before = originals(kit)
    real.today.settle()
    look(real, ("MASTERS",))
    switch(real, "MASTERS", "2025")
    press(real, ("MASTERS",), wait=False)
    until(lambda: real.today.look and real.today.look.photo and real.today.look.photo[0] >= 2)
    real.call("routine", {"do": "stop"})
    until(lambda: not real.today.busy)
    r = real.today.public()["routine"]
    assert r["word"] == "stopped" and words(real, which="now") == ["stopped", "off"] and not [f for f in jxls(kit) if f.startswith("2025")]
    r = press(real, ("MASTERS",))
    assert r["word"] == "some" and len(jxls(kit)) == 10 and originals(kit) == before and words(real)[1] == "todo"
    assert sums(kit.folder)["m1.csv"] and toolkit.steps(kit.folder)[1] is None


@needs
def test_a_program_that_names_one_event_only(real, kit):                                    # noqa: F811
    """A line for each JPEG of it. There is the preset's switch and no other. (Several events: test_gui_kept.py.)"""
    look(real, ("JPEG",))
    p = by(real, "JPEG")
    assert p["fixed"] and [x.get("unit") for x in p["lines"]] == [None] * 3
    for u in (p["lines"][1]["key"], os.path.normcase(kit.lib / "2024" / "Kyoto [final]" / "_EXPORT")):
        with pytest.raises(server.Problem) as e:
            real.call("lines", {"set": [{"name": "JPEG", "keys": [u], "on": False}]})
        assert e.value.key == "sw.gone"
    switch(real, "JPEG")
    with pytest.raises(server.Problem) as e:
        press(real, ("JPEG",))
    assert e.value.key == "today.all_off" and not jxls(kit)
    switch(real, "JPEG", on=True)
    assert press(real, ("JPEG",))["word"] == "good" and len(jxls(kit)) == 3


@needs
def test_a_preset_of_one_folder_without_a_list(real, kit):                                 # noqa: F811
    from test_gui_today import job
    kit.presets["MASTERS"] = {**job("tiff", "jxl", "", "jxl_tiff_encoder", last_distance=0.1), "last_output_mode": "7", "last_input_dir": str(kit.lib / "2025"), "last_mode_config": {"export_subfolder": "TIFF16", "export_jxl_folder": "16B_JXL"}}
    kit.save()
    real.today.read()
    real.today.settle()
    look(real, ("MASTERS", "SRGB"))
    switch(real, "MASTERS")
    r = press(real, ("MASTERS", "SRGB"))
    assert says(r)[0] == "off" and not jxls(kit)
    real.call("lines", {"do": "all_on"})
    assert press(real, ("MASTERS",))["word"] == "good" and len(jxls(kit)) == 1


def test_the_users_lists_and_presets_are_never_written(two, play):                         # noqa: F811
    before = sums(play.folder)
    switch(two, "MASTERS", "2025")
    switch(two, "SRGB")
    two.call("lines", {"do": "all_on"})
    assert sums(play.folder) == before
    assert shell and make                                                                  # (used by the fixtures)

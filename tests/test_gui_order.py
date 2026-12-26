"""In which order Sync does its work (gui/order.py, today.py, routine.py): steps
and lines moved by hand, and folder by folder. The state table, a test per row, on
the stand-in for the wizard; then through the real one on a made library. An
order may change when something is made, and never what comes out."""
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

from gui import lines, memory, order, paths, routine, server, switches, toolkit  # noqa: E402
import _order_model as model  # noqa: E402
from test_gui_lines import GOOD, NONE, again, lib, words  # noqa: E402,F401
from test_gui_routine import app, jxls, look, make, originals, play, real, says, until, waiting  # noqa: E402,F401
from test_gui_switches import begin, by, press, switch, tags  # noqa: E402
from test_gui_today import kit, needs, sums, write_list  # noqa: E402,F401

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows")
YEARS = ("2024", "2025", "2026")
FOUR = ("MASTERS", "SRGB", "JPEG", "OTHER")


@pytest.fixture
def four(app, play, lib, monkeypatch):               # noqa: F811
    """MASTERS; SRGB, which reads what MASTERS makes; JPEG, on its own; OTHER, which
    writes where JPEG does. Over three years, all looked at."""
    read = type(app.today).read

    def kinds(t, folder=None):
        read(t, folder)
        for p in t.presets:
            if p["name"] == "SRGB":
                p["origin"] = "jxl"
            for r in p["rows"] if p["name"] == "OTHER" and not getattr(play, "apart", False) else ():
                r["to"] = "JPEGx"
        ask(t)
    monkeypatch.setattr(type(app.today), "read", kinds)
    play.steps([{"preset": n} for n in FOUR])
    play.lists = lib(*YEARS, presets=FOUR)
    begin(app)
    play.play(**{n: {"rows": [GOOD if n == "MASTERS" else NONE] * 3, "src": play.lists} for n in FOUR})
    look(app, FOUR)
    play.begin = lambda: (play.folder / "started.txt").unlink(missing_ok=True)
    play.begin()
    return app


def ask(t):
    """Where the lines of these made-up presets read and write, as presets.py asks the scripts for real ones."""
    for p in t.presets:
        if p["rows"]:
            p.update({k: v for k, v in model.reached(p).items() if k in ("reach", "marks")})


def beside(play):                                    # noqa: F811
    """Another window, once it has read all there is."""
    b = again(play)
    until(lambda: all(p.get("reach") for p in b.today.presets))
    return b


def move(a, *names, **k):
    return a.call("order", {"of": "steps", "order": list(names), **k})


def lines_as(a, name, *folders):
    """The lines of this preset in this order, as the page sends it."""
    p = a.today.by_name(name)
    at = {Path(f).name: u for u, f in a.today.units(p)[1].items()}
    return a.call("order", {"of": "lines", "name": name, "order": [at[f] for f in folders]})


def places_as(a, *folders):
    at = {h["name"]: k for k, h in a.today.places()[0].items()}
    return a.call("order", {"of": "places", "order": [at[f] for f in folders]})


def by_folder(a, on=True):
    return a.call("order", {"of": "by_folder", "on": on})


def refused(do, *a, **k):
    with pytest.raises(server.Problem) as e:
        do(*a, **k)
    return e.value.key


def steps_now(a):
    return a.today.public()["steps"]


# --- which lines are tied (lines.tied, asked of the real scripts: reach.py) ---------------------------------------
# (Q: is no drive here: nothing is looked up on the disk.)

def row(src, mode=7, dst="", a="", b="", marker="_EXPORT"):
    return {"src": src, "dst": dst, "mode": mode, "marker": marker, "from": a, "to": b}


E7 = "Q:\\2024\\x\\_EXPORT"
TIES = [                                             # (a line, one of a later step, why they keep their order); all of JXLs
    ("reads its folder", row("Q:\\2024", a="T", b="16B"), row("Q:\\2024", a="16B", b="sRGB"), "reads"),
    ("another case", row("Q:\\2024", a="T", b="16B"), row("q:\\2024\\", a="16b", b="sRGB"), "reads"),
    ("a way with .. in it", row("Q:\\2024", a="T", b="16B"), row("Q:/2024/x/..", a="16B", b="sRGB"), "reads"),
    ("a dot at the end", row("Q:\\2024", a="T", b="16B"), row("Q:\\2024.", a="16B", b="sRGB"), "reads"),
    ("the long form", row("Q:\\2024", a="T", b="16B"), row("\\\\?\\Q:\\2024", a="16B", b="sRGB"), "reads"),
    ("another year", row("Q:\\2024", a="T", b="16B"), row("Q:\\2025", a="16B", b="sRGB"), ""),
    ("an event in the year", row("Q:\\2024\\x", a="T", b="16B"), row("Q:\\2024", a="16B", b="sRGB"), "reads"),
    ("a year around the event", row("Q:\\2024", a="T", b="16B"), row("Q:\\2024\\x", a="16B", b="sRGB"), "reads"),
    ("a year whose name begins the same", row("Q:\\2024", a="T", b="16B"), row("Q:\\2024b", a="16B", b="s"), ""),
    ("two copies of one master", row("Q:\\2024", a="16B", b="sRGB"), row("Q:\\2024", a="16B", b="mobile"), ""),
    ("into one folder", row("Q:\\2024", a="16B", b="mobile"), row("Q:\\2024", a="jpeg", b="mobile"), "place"),
    ("into one folder, another marker", row("Q:\\2024", a="16B", b="mobile"), row("Q:\\2024", a="jpeg", b="mobile", marker="EXPORT"), "reads"),      # both may mean _EXPORT; what one passes by the other may read
    ("another marker, another year", row("Q:\\2024", a="16B", b="mobile"), row("Q:\\2025", a="jpeg", b="mobile", marker="EXPORT"), ""),
    # lists as Auto Mode of the wizard writes them: inside the export folder, and the results beside that
    ("inside: reads what is made beside it", row(E7 + "\\T", a="T", b="16B"), row(E7 + "\\16B", a="16B", b="sRGB"), "reads"),
    ("inside, and the year reads it", row(E7 + "\\T", a="T", b="16B"), row("Q:\\2024", a="16B", b="sRGB"), "reads"),
    ("the year, and inside reads it", row("Q:\\2024", a="T", b="16B"), row(E7 + "\\16B", a="16B", b="sRGB"), "reads"),
    ("inside: a flat copy reads it", row(E7 + "\\T", a="T", b="16B"), row(E7 + "\\16B", 2, "Q:\\phone"), "reads"),
    ("inside: both into one", row(E7 + "\\T", a="T", b="16B"), row(E7 + "\\J", a="J", b="16B"), "place"),
    ("inside: two copies of one master", row(E7 + "\\16B", a="16B", b="sRGB"), row(E7 + "\\16B", a="16B", b="mobile"), ""),
    ("inside: two events", row(E7 + "\\T", a="T", b="16B"), row("Q:\\2024\\y\\_EXPORT\\16B", a="16B", b="sRGB"), ""),
    ("the export folder itself", row(E7, a="T", b="16B"), row(E7, a="16B", b="sRGB"), "reads"),
    ("a folder deeper inside", row(E7 + "\\T\\best", a="T", b="16B"), row(E7 + "\\16B", a="16B", b="sRGB"), "reads"),
    ("mode 6 inside", row(E7 + "\\T", 6, b="16B"), row("Q:\\2024", a="16B", b="sRGB"), "reads"),
    ("an export folder around the library", row("Q:\\C1_Export\\2024", a="T", b="16B"), row("Q:\\C1_Export\\16B", 2, "Q:\\phone"), ""),
    ("the same without a folder of its own", row("Q:\\C1_Export\\2024", 6, b="16B"), row("Q:\\C1_Export\\16B", 2, "Q:\\phone"), "reads"),
    # single photos
    ("one photo beside its folder, mode 5", row(E7 + "\\T\\a.jxl", 5), row(E7 + "\\JXL_recompressed", 2, "Q:\\phone"), "reads"),
    ("one photo in the renamed folder, mode 4", row("Q:\\x\\JXL\\a.jxl", 4), row("Q:\\x\\JXL_small", 2, "Q:\\phone"), "reads"),
    ("a photo into the folder of an event", row("Q:\\2024", a="16B", b="mobile"), row(E7 + "\\J\\a.jxl", 2, E7 + "\\mobile"), "place"),
    ("a photo into another folder of it", row("Q:\\2024", a="16B", b="mobile"), row(E7 + "\\J\\a.jxl", 2, E7 + "\\else"), ""),
    ("two photos into one folder", row(E7 + "\\J\\a.jxl", 2, E7 + "\\m"), row(E7 + "\\J\\b.jxl", 2, E7 + "\\m"), ""),
    ("two photos of one name", row(E7 + "\\J\\a.jxl", 2, E7 + "\\m"), row(E7 + "\\K\\A.jxl", 2, E7 + "\\m"), "place"),
    ("a photo and a page of it", row(E7 + "\\J\\a.jxl", 2, E7 + "\\m"), row(E7 + "\\m\\a_page2.jxl", 2, E7 + "\\n"), "reads"),
    ("a photo, and one below its folder", row(E7 + "\\J\\a.jxl", 2, E7 + "\\m"), row(E7 + "\\m\\sub", 2, "Q:\\phone"), ""),
    # plain folders
    ("into one plain folder", row("Q:\\a", 2, "R:\\out"), row("Q:\\b", 2, "R:\\out\\sub"), "place"),
    ("into two", row("Q:\\a", 2, "R:\\out"), row("Q:\\b", 2, "R:\\other"), ""),
    ("reads a plain folder", row("Q:\\a", 2, "R:\\out"), row("R:\\out", 2, "R:\\small"), "reads"),
    ("the later one feeds the earlier", row("R:\\out", 2, "R:\\small"), row("Q:\\a", 2, "R:\\out"), "reads"),
    ("export folders below a plain one", row("Q:\\a", 2, "Q:\\2024"), row("Q:\\2024", a="16B", b="s"), "reads"),
    ("the scripts' own name for the results", row("Q:\\2024", a="16B"), row("Q:\\2024", a="16B_JXL_small", b="mobile"), "reads"),
    ("results beside the photos", row("Q:\\2024\\in", 4), row("Q:\\2024", a="16B", b="s"), "reads"),
    ("results beside the photos, elsewhere", row("Q:\\2024\\in", 4), row("Q:\\2025", a="16B", b="s"), ""),
    ("no folder at all", row("", 4), row("Q:\\2025", a="16B", b="s"), "unknown"),
]


def ask_all(*rows):
    return model.reached({"origin": "jxl", "dest": "jxl", "rows": list(rows)})


@pytest.mark.parametrize("what,q,r,why", TIES, ids=[x[0] for x in TIES])
def test_what_must_keep_its_order(what, q, r, why):
    p = ask_all(q, r)
    a, b = p["reach"]
    assert lines.tied(a, b, marks=p["marks"]) == why and lines.tied(b, a, marks=p["marks"]) == why, (a, b)                 # it is the same from both sides
    far = [row(f"Q:\\{n}", a="none", b=f"to{n}") for n in range(1990, 2020)]
    assert {k: v for k, v in lines.ties(ask_all(*far, q), ask_all(*far[:5], r, *far[5:])).items() if k == (30, 5)} == ({(30, 5): why} if why else {})


def test_an_export_folder_inside_an_export_folder(tmp_path):
    """The masters' folder holds one of its own: what the one copy makes in there the other reads."""
    e = tmp_path / "_EXPORT" / "16B"
    (e / "x").mkdir(parents=True)
    of = lambda: (lambda p: lines.tied(*p["reach"], marks=p["marks"]))(model.reached({"origin": "jxl", "dest": "jxl", "rows": [row(str(e), a="16B", b="sRGB"), row(str(e), a="16B", b="mobile")]}))
    assert of() == ""
    old = e / paths.ASIDE / "2026-12-20 10-00"       # originals set aside: no script looks in there
    (old / "x" / "_EXPORT").mkdir(parents=True)
    (old / paths.ASIDE_JOURNAL).write_text("{}\n", "utf-8")
    model._asked.clear()
    assert of() == ""
    (old / paths.ASIDE_JOURNAL).unlink()             # a folder of somebody's with that name: they do
    model._asked.clear()
    assert of() == "reads"
    (old / "x" / "_EXPORT").rmdir()
    model._asked.clear()
    assert of() == ""
    (e / "x" / "_EXPORT").mkdir()
    model._asked.clear()
    assert of() == "reads"


def test_the_quick_way_finds_what_asking_each_pair_finds():
    import itertools
    import random
    some = random.Random(4)
    all_ = [x for t in TIES for x in t[1:3]]
    for _ in range(60):
        p, q = (ask_all(*some.sample(all_, 12)) for _ in range(2))
        slow = {(i, j): w for (i, a), (j, b) in itertools.product(enumerate(p["reach"]), enumerate(q["reach"])) if (w := lines.tied(a, b, marks=q["marks"]))}
        assert lines.ties(p, q) == slow


def test_what_no_photo_can_be_both():
    a, b = row("Q:\\a", 2, "R:\\out"), row("R:\\out", 2, "R:\\x")
    of = lambda o, d, r: {**ask_all(r), "origin": o, "dest": d}
    assert lines.ties(of("tiff", "jxl", a), of("jxl", "jxl", b)) and not lines.ties(of("tiff", "jxl", a), of("tiff", "jxl", b))
    assert lines.ties(of("tiff", "jxl", a), of("jpeg", "jxl", a)) and not lines.ties(of("tiff", "jxl", a), of("jxl", "jpeg", {**a, "src": "R:\\else"}))


def test_what_nobody_could_ask_keeps_its_order():
    p, r = ask_all(row("Q:\\a", 2, "R:\\a")), row("Q:\\b", 2, "R:\\b")
    assert lines.ties(p, {"rows": [r]}) is None and lines.ties(p, {"rows": [r], "reach": []}) is None and lines.ties(p, {"rows": []}) is None
    assert lines.ties(p, {"rows": [r, r], "reach": [None, *ask_all(r)["reach"]]}) == {(0, 0): "unknown"}


def test_many_lines_are_quick():
    rows = lambda a, b: [row(f"Q:\\2024\\e{n}\\_EXPORT\\{a}\\p{m}.jxl", 2, f"Q:\\2024\\e{n}\\_EXPORT\\{b}") for n in range(60) for m in range(75)]
    # (what reach.py makes of them, without asking for each: photos of one folder go one way)
    of = lambda rows_: {"rows": rows_, "reach": [{"in": [[os.path.dirname(r["src"]).lower(), "", "", Path(r["src"]).stem]], "out": [[r["dst"].lower(), "", "", Path(r["src"]).stem]]} for r in rows_]}
    p, q = of(rows("16B", "sRGB")), of(rows("sRGB", "mobile"))
    assert ask_all(*p["rows"][:2])["reach"] == p["reach"][:2]
    t = time.perf_counter()
    assert len(lines.ties(p, q)) == 4500 and time.perf_counter() - t < 3


def test_two_steps_that_are_tied_through_a_third(monkeypatch):
    """PHONE writes where SMALL writes, and SMALL is made of what PACK makes: which of two files of one
    name stays there goes by the dates, and those by who ran first. Neither needs the other."""
    ps = [{**model.reached({"origin": o, "dest": "jxl", "rows": rows}), "name": n, "why": [], "after": [], "list": {"path": n}} for n, o, rows in (
        ("PHONE", "tiff", [row(f"Q:\\{y}", a="T", b="mobile") for y in (2024, 2025)]), ("PACK", "jpeg", [row(f"Q:\\{y}", a="J") for y in (2024, 2025)]),
        ("SMALL", "jxl", [row(f"Q:\\{y}", a="JXL_jpeg", b="mobile") for y in (2024, 2025)]))]
    t = model.Known(ps)
    assert t.must() == [("PHONE", "SMALL", "place"), ("PACK", "SMALL", "reads"), ("PHONE", "PACK", "through", "SMALL")]
    assert t.places()[1] == [] and not any(map(t.line_must, ps))                          # year by year nothing of it matters
    ps[2] = {**model.reached({"origin": "jxl", "dest": "jxl", "rows": [row("Q:\\", a="JXL_jpeg", b="mobile")]}), "name": "SMALL", "why": [], "after": [], "list": {"path": "x"}}
    k = [lines.norm(f"Q:\\{y}") for y in (2024, 2025)]
    assert (k[0], k[1], "PHONE", "PACK", "through", "SMALL") in model.Known(ps).places()[1]


@pytest.mark.parametrize("within,one", [(False, False), (True, False), (False, True), (True, True)])
def test_every_order_that_is_allowed_makes_what_the_files_order_makes(within, one):
    """The checker's lists, at random (_order_model.py; by hand it takes as many as one likes)."""
    told, wrong = model.series(3, 1200, within, one)
    assert told["lists"] > 250 and told["orders"] > 300 and told["tours"] > 500 and told["lines"] > 100 and not wrong, (told, wrong[:2])


@pytest.mark.parametrize("now,want,out", [("abcd", "dbca", "dbca"), ("abcd", "db", "abdbc"[:0] or "adbc"), ("abcd", "", "abcd"), ("bcxa", "cab", "cxab"), ("ab", "bzya", "ba")])
def test_a_name_the_user_never_saw_stays_behind_its_neighbour(now, want, out):
    got = "".join(order.merged(list(now), list(want)))
    assert sorted(got) == sorted(now) and [c for c in got if c in want] == [c for c in want if c in now]
    if now == "bcxa":
        assert got == out


def test_as_far_as_it_is_allowed():
    assert order.arranged("cba", [("a", "b")]) == ["c", "a", "b"] and order.arranged("cba", []) == list("cba")
    assert order.arranged("abc", [("a", "b"), ("b", "a")]) is None and order.arranged("ab", [("x", "a"), ("a", "a")]) == ["a", "b"]
    assert order.broken("ba", [("a", "b", "why")]) == ("a", "b", "why") and not order.broken("ab", [("a", "b"), ("x", "a")])


# --- steps ----------------------------------------------------------------------------------------------------

def test_a_step_that_needs_no_other_goes_first(four, play):
    text = (play.folder / toolkit.STEPS).read_bytes()
    assert steps_now(four) == list(FOUR) and not four.today.public()["order"]["steps"]["hand"]
    move(four, "JPEG", "MASTERS", "OTHER", "SRGB")
    assert steps_now(four) == ["JPEG", "MASTERS", "OTHER", "SRGB"] == [p["name"] for p in four.today.public()["presets"]] and four.today.public()["order"]["steps"]["hand"]
    r = press(four)
    assert play.started == ["JPEG", "MASTERS", "OTHER", "SRGB"] and r["word"] == "good" and r["whole"]
    look(four, FOUR)
    assert play.started[4:] == ["JPEG dry", "MASTERS dry", "OTHER dry", "SRGB dry"]
    assert (play.folder / toolkit.STEPS).read_bytes() == text                              # the user's file is not written


def test_it_is_remembered(four, play):
    move(four, "JPEG", "MASTERS", "SRGB", "OTHER")
    b = beside(play)
    try:
        assert steps_now(b) == ["JPEG", "MASTERS", "SRGB", "OTHER"]
        b.call("order", {"of": "steps"})                                                 # as the file has it
        assert steps_now(b) == list(FOUR) and steps_now(four) == list(FOUR)                # (the other window, too)
        assert not four.today.public()["order"]["steps"]["hand"]
    finally:
        b.close()


@pytest.mark.parametrize("want,why", [(("SRGB", "MASTERS", "JPEG", "OTHER"), ("MASTERS", "SRGB", "reads")), (("MASTERS", "SRGB", "OTHER", "JPEG"), ("JPEG", "OTHER", "place")),
                                      (("SRGB", "JPEG", "OTHER", "MASTERS"), ("MASTERS", "SRGB", "reads"))])
def test_a_step_never_passes_one_it_needs(four, play, want, why):
    assert why in four.today.public()["order"]["steps"]["must"] and len(four.today.must()) == 2
    assert refused(move, four, *want) == "or.tied" and steps_now(four) == list(FOUR) and not order.file().exists()


@pytest.mark.parametrize("bad", [["MASTERS"], [*FOUR, "x"], [*FOUR[:3], FOUR[0]], ["a", "b", "c", "d"], []])
def test_only_the_steps_there_are(four, bad):
    assert refused(move, four, *bad) == "or.gone"
    with pytest.raises((ValueError, server.Problem)):
        four.call("order", {"of": "all", "order": []})


def test_a_step_whose_list_is_empty_now_stays(four, play, lib):
    lib(presets=["JPEG"])
    assert {(a, b) for a, b, w in four.today.must() if w == "unknown"} == {("MASTERS", "JPEG"), ("SRGB", "JPEG"), ("JPEG", "OTHER")}
    assert refused(move, four, "JPEG", "MASTERS", "SRGB", "OTHER") == "or.tied"


def test_the_file_has_the_last_word_when_it_changed(four, play):
    move(four, "JPEG", "MASTERS", "SRGB", "OTHER")
    play.steps([{"preset": n} for n in ("MASTERS", "JPEG", "SRGB", "OTHER")])
    four.today.read()
    assert steps_now(four) == ["MASTERS", "JPEG", "SRGB", "OTHER"] and not four.today.public()["order"]["steps"]["hand"]


def test_the_lists_changed_and_it_is_not_allowed_any_more(four, play, monkeypatch):
    move(four, "JPEG", "MASTERS", "SRGB", "OTHER")
    read = type(four.today).read

    def fed(t, folder=None):
        read(t, folder)
        for r in t.by_name("JPEG")["rows"]:
            r["to"] = "MASTERSx"                                                           # now both write into one folder
        ask(t)
    monkeypatch.setattr(type(four.today), "read", fed)
    four.today.read()
    assert steps_now(four) == ["MASTERS", "SRGB", "JPEG", "OTHER"]


@pytest.mark.parametrize("how", ["broken", "later", "other", "list"])
def test_a_file_nobody_can_read_costs_nothing(four, play, how):
    move(four, "JPEG", "MASTERS", "SRGB", "OTHER")
    f, d = order.file(), json.loads(order.file().read_text("utf-8"))
    f.write_text({"broken": "{ half", "later": json.dumps({**d, "schema": 2}), "other": json.dumps({**d, "folders": {k: {"steps": 3, "lines": [], "places": "x"} for k in d["folders"]}}), "list": "[]"}[how], "utf-8")
    assert steps_now(four) == list(FOUR) and press(four)["word"] == "good" and play.started == list(FOUR)
    if how == "later":
        assert refused(move, four, "JPEG", "MASTERS", "SRGB", "OTHER") == "or.not_written" and json.loads(f.read_text("utf-8"))["schema"] == 2
    else:
        move(four, "JPEG", "MASTERS", "SRGB", "OTHER")
        assert steps_now(four)[0] == "JPEG"


def test_what_cannot_be_written_is_not_moved(four, monkeypatch):
    monkeypatch.setattr(paths, "update_json", lambda f, do: {})
    assert refused(move, four, "JPEG", "MASTERS", "SRGB", "OTHER") == "or.not_written" and steps_now(four) == list(FOUR)


def test_nothing_is_moved_while_anything_runs(four, play):
    play.play(MASTERS={"rows": [NONE] * 3, "wait": 20})
    press(four, wait=False)
    until(lambda: play.listening)
    for do in (lambda: move(four, "JPEG", "MASTERS", "SRGB", "OTHER"), lambda: lines_as(four, "SRGB", "2025", "2024", "2026"), lambda: by_folder(four)):
        with pytest.raises(server.Problem):
            do()
    four.call("routine", {"do": "stop"})
    until(lambda: not four.today.busy)
    lock = routine.Lock()
    assert lock.take()
    try:
        assert refused(move, four, "JPEG", "MASTERS", "SRGB", "OTHER") == "today.other_on"
    finally:
        lock.free()
    assert not order.file().exists()


def test_moved_in_another_window_after_the_question(four, play):
    mark = four.today.public()["order"]["mark"]
    b = beside(play)
    try:
        move(b, "JPEG", "MASTERS", "SRGB", "OTHER")
    finally:
        b.close()
    with pytest.raises(server.Problem) as e:
        press(four, order=mark)
    assert e.value.key == "today.order_other" and not play.started and not four.today.busy
    marks = {mark, four.today.order_mark()}
    assert press(four, order=four.today.order_mark())["word"] == "good"
    lines_as(four, "OTHER", "2025", "2024", "2026")
    marks.add(four.today.order_mark())
    by_folder(four)
    marks.add(four.today.order_mark())
    places_as(four, "2025", "2024", "2026")
    assert len(marks | {four.today.order_mark()}) == 5


def test_a_list_changes_during_the_run_and_ties_what_was_moved(four, play, monkeypatch):
    """JPEG goes first by hand; while it works, OTHER's list becomes one that must come before it."""
    move(four, "JPEG", "MASTERS", "SRGB", "OTHER")
    read, now = type(four.today).read, []

    def fed(t, folder=None):
        read(t, folder)
        for r in t.by_name("JPEG")["rows"] if play.started else ():
            now.append(1)
            r["to"] = "MASTERSx"
        ask(t)
    monkeypatch.setattr(type(four.today), "read", fed)
    r = press(four)
    assert play.started == ["JPEG"] and now and r["over"] == {"key": "over.order", "step": "MASTERS", "what": "JPEG"}, r["over"]


# --- the lines of a list ----------------------------------------------------------------------------------------

def test_the_lines_go_as_they_were_moved(four, play):
    lines_as(four, "MASTERS", "2026", "2024", "2025")
    assert [Path(x["key"].split("|")[0]).name for x in by(four)["lines"]] == ["2026", "2024", "2025"] and [x["n"] for x in by(four)["lines"]] == [3, 1, 2]
    assert four.today.public()["order"]["lines"] == ["MASTERS"]
    r = press(four)
    assert play.started == ["MASTERS rows 3,1,2", "SRGB", "JPEG", "OTHER"] and r["word"] == "good" and r["off"] == [], r
    s = r["steps"][0]["result"]
    assert (s["folders"], s["off"], s["total"]["todo"]) == (3, 0, 18) and four.today.public()["results"]["MASTERS"]["whole"]
    assert words(four) == ["made"] * 3 and "part" not in four.today.public()["results"]["MASTERS"]
    f = Path(four.today.results["MASTERS"]["log"]).parent / "rows.json"
    assert json.loads(f.read_text("utf-8"))["run"] == [3, 1, 2] and [x[0] for x in json.loads(f.read_text("utf-8"))["list"]] == play.lists
    four.call("order", {"of": "lines", "name": "MASTERS"})
    play.begin()
    press(four, ["MASTERS"])
    assert play.started == ["MASTERS"]                                                      # the .bat's own command again


def test_one_that_is_off_keeps_its_place(four, play):
    lines_as(four, "MASTERS", "2026", "2025", "2024")
    switch(four, "MASTERS", "2025")
    assert press(four, ["MASTERS"])["word"] == "some" and play.started == ["MASTERS rows 3,1"]
    switch(four, "MASTERS", "2025", on=True)
    press(four, ["MASTERS"])
    assert play.started[1:] == ["MASTERS rows 3,2,1"]


def test_each_result_is_that_of_its_line(four, play):
    play.play(MASTERS={"rows": [GOOD, NONE, ["source not found"]], "src": play.lists, "exit": 1, "tell": True})
    look(four, ["MASTERS"])
    lines_as(four, "MASTERS", "2026", "2025", "2024")
    press(four, ["MASTERS"])
    assert dict(zip(["2026", "2025", "2024"], words(four, which="now"))) == {"2026": "gone", "2025": "none", "2024": "made"}


def test_the_folder_at_work_is_counted_in_that_order(four, play):
    lines_as(four, "MASTERS", "2026", "2025", "2024")
    s = routine.Step.__new__(routine.Step)
    s.keys, s.run_, s.row = lines.keys(four.today.by_name("MASTERS")["rows"]), [3, 2, 1], 1
    s.units, s.line = dict(zip(s.keys, s.keys)), 3
    assert s.folder_at() == (1, 3)
    s.line = 1
    assert s.folder_at() == (3, 3)


def test_the_bar_expects_each_folders_own_photos(four, play):
    play.play(MASTERS={"rows": [["ok", n, 0, 5, 0, 0] for n in (6, 0, 3)], "src": play.lists})
    look(four, ["MASTERS"])
    lines_as(four, "MASTERS", "2026", "2024", "2025")
    play.play(MASTERS={"rows": [NONE] * 3, "src": play.lists, "wait": 30})
    press(four, ["MASTERS"], wait=False)
    until(lambda: play.listening)
    assert four.today.routine.step.bar.work == [3, 6, 0]
    four.call("routine", {"do": "stop_now"})
    until(lambda: not four.today.busy)


def test_a_list_that_got_a_line(four, play, lib):
    lines_as(four, "MASTERS", "2026", "2025", "2024")
    lib("2023", "2024", "2025", "2026", "2027", presets=["MASTERS"])
    now = lambda: [Path(x["key"].split("|")[0]).name for x in by(four)["lines"]]
    assert now() == ["2023", "2026", "2027", "2025", "2024"]
    lib("2024", "2026", presets=["MASTERS"])
    assert now() == ["2026", "2024"]
    lib("2026", "2025", "2024", presets=["MASTERS"])                                        # written anew by hand, in another order
    assert now() == ["2026", "2025", "2024"] and four.today.public()["order"]["lines"] == []


def test_an_older_jxl_photo_has_the_lists_own_order(four, play):
    lines_as(four, "MASTERS", "2026", "2025", "2024")
    play.can = False
    four.today.read()
    assert refused(lines_as, four, "SRGB", "2026", "2025", "2024") == "or.gone"
    assert press(four, ["MASTERS"])["word"] == "good" and play.started == ["MASTERS"]


def test_what_a_rows_file_may_say(four, tmp_path):
    from gui import engine
    p = four.today.by_name("MASTERS")
    assert json.loads(engine.rows_file(tmp_path, p, [3, 1]).read_text("utf-8"))["run"] == [3, 1]
    for bad in ([], [0], [4], [1, 1], [1.0], ["1"], [True, 2]):
        with pytest.raises(engine.Refused):
            engine.rows_file(tmp_path, p, bad)


# --- folder by folder ----------------------------------------------------------------------------------------------

def rows_of(play):
    return [x.replace(" rows ", " ") for x in play.started]


ALL_BY = [f"{s} {n}" for n in (1, 2, 3) for s in FOUR]


def test_all_of_one_folder_then_the_next(four, play):
    before = {n: dict(r) for n, r in four.today.results.items()}
    by_folder(four)
    assert four.today.public()["order"]["folders"]["on"] and [f["name"] for f in four.today.tour(FOUR)] == list(YEARS)
    r = press(four)
    assert rows_of(play) == ALL_BY and says(r) == ["good"] * 4 and r["word"] == "good" and r["whole"], r
    assert [(s["result"]["folders"], s["result"]["total"]["todo"], s["result"]["total"]["same"]) for s in r["steps"]] == [(3, 18, 120), *[(3, 0, 15)] * 3]
    assert [(f["name"], f["state"], f["todo"], f["good"]) for f in r["tour"]["folders"]] == [(y, "done", 6, True) for y in YEARS]
    assert before and all(words(four, n) == (["made"] if n == "MASTERS" else ["none"]) * 3 for n in FOUR)


def test_what_is_known_afterwards_is_as_after_the_plain_way(four, play):
    """Nothing looks old or unseen only because a later folder ran after it."""
    press(four)
    plain = four.today.public()
    look(four, FOUR)
    by_folder(four)
    press(four)
    now = four.today.public()
    keep = lambda d: {n: {k: v for k, v in r.items() if k in ("say", "total", "stale", "whole", "folders", "changed", "left_out", "part")} for n, r in d["results"].items()}
    assert keep(now) == keep(plain) and not any(r["stale"] for r in now["results"].values())
    states = lambda d: {p["name"]: [x["was"]["s"] for x in p["lines"]] for p in d["presets"]}
    assert states(now) == states(plain)
    b = again(play)                                                                         # and in the next window
    try:
        assert keep(b.today.public()) == keep(plain) and states(b.today.public()) == states(plain)
    finally:
        b.close()
    runs = [r for r in memory.public()["runs"] if r["kind"] == "run"]
    assert [r["task"] for r in runs] == [*reversed(FOUR)] * 2 and memory.public()["open"] == []          # one record of each step, not one for each folder
    assert press(four, ["MASTERS"])["word"] == "good"                                       # no new look is asked for


def test_a_folder_in_which_nothing_was_made_leaves_the_counts_fresh(four, play):
    play.play(**{n: {"rows": [NONE] * 3, "src": play.lists} for n in FOUR})
    look(four, FOUR)
    before = dict(four.today.touched)
    by_folder(four)
    assert press(four)["word"] == "good" and four.today.touched == {**dict.fromkeys(FOUR, 0), **before}


def folders_told(r):
    return {f["name"]: (f["good"], f["off"], f["held"]) for f in r["tour"]["folders"]}


def test_a_folder_is_done_only_when_all_of_it_was_on_and_went_through(four, play, monkeypatch):
    by_folder(four)
    switch(four, "SRGB", "2025")
    r = press(four)
    assert r["word"] == "some" and folders_told(r) == {"2024": (True, [], []), "2025": (False, ["SRGB"], []), "2026": (True, [], [])}
    switch(four, "SRGB", "2025", on=True)
    switch(four, "OTHER")                                                                  # off as a whole
    assert {f[1][0] for f in folders_told(press(four)).values()} == {"OTHER"}
    switch(four, "OTHER", on=True)
    real_ = type(four.today).theirs
    monkeypatch.setattr(type(four.today), "theirs", lambda t, n: {"n": 1, "files": ["E:\\x.jxl"], "unread": ""} if n == "JPEG" else real_(t, n))
    r = press(four)                                                                        # somebody's JXL in its way: it is not started in any
    assert says(r) == ["good", "good", "theirs", "good"] and list(folders_told(r).values()) == [(False, [], ["JPEG"])] * 3, folders_told(r)


@pytest.mark.parametrize("row_,good", [(["ok", 0, 0, 0, 0, 0], True), (["ok", 1, 0, 0, 0, 1], False), (["source not found"], False)])
def test_a_folder_with_something_wrong_or_nothing_in_it(four, play, row_, good):
    by_folder(four)
    play.play(**{n: {"rows": [NONE, row_ if n == "SRGB" else NONE, NONE], "src": play.lists, "exit": 0 if good else 1} for n in FOUR})
    assert folders_told(press(four))["2025"][0] is good


def test_an_empty_folder_is_nothing_that_was_written(four, play):
    empty_ = ["ok", 0, 0, 0, 0, 0]
    play.play(**{n: {"rows": [NONE, NONE, empty_], "src": play.lists} for n in FOUR})
    look(four, FOUR)
    before = dict(four.today.touched)
    by_folder(four)
    assert press(four)["word"] == "good" and four.today.touched == {**dict.fromkeys(FOUR, 0), **before}


def test_a_run_keeps_its_own_logs(four, play, monkeypatch):
    """As many runs are kept as before, however many folders one goes through."""
    monkeypatch.setattr(routine, "KEEP_RUNS", 4)
    by_folder(four)
    press(four)
    runs = lambda: [r for r in memory.public()["runs"] if r["kind"] == "run"]
    logs = [f for r in runs() for f in memory.run(r["id"])["logs"]]
    assert len(logs) == 12 and all(map(os.path.isfile, logs)) and len(list(routine.runs_dir().iterdir())) == 1
    by_folder(four, False)
    press(four)                                                                            # four folders of its own: the oldest one goes
    assert len(list(routine.runs_dir().iterdir())) == 4 and not any(map(os.path.isfile, logs))


def test_the_folders_in_the_users_order(four, play):
    by_folder(four)
    places_as(four, "2026", "2024", "2025")
    assert [f["name"] for f in four.today.public()["folders"]] == ["2026", "2024", "2025"] and four.today.public()["order"]["folders"]["hand"]
    move(four, "JPEG", "MASTERS", "SRGB", "OTHER")
    press(four)
    assert rows_of(play) == [f"{s} {n}" for n in (3, 1, 2) for s in ("JPEG", "MASTERS", "SRGB", "OTHER")]
    by_folder(four, False)
    assert [f["name"] for f in four.today.public()["folders"]] == list(YEARS)
    play.begin()
    press(four)
    assert play.started == ["JPEG", "MASTERS", "SRGB", "OTHER"]
    by_folder(four)
    assert [f["name"] for f in four.today.public()["folders"]] == ["2026", "2024", "2025"]  # it was kept


def test_one_step_or_one_folder_is_a_plain_run(four, play):
    by_folder(four)
    r = press(four, ["MASTERS"])
    assert play.started == ["MASTERS"] and r["tour"] is None
    for n in FOUR:
        switch(four, n, "2024", "2026")
    play.begin()
    assert press(four)["word"] == "some" and play.started == [f"{n} rows 2" for n in FOUR]


def test_what_is_off_stays_out(four, play):
    by_folder(four)
    switch(four, "SRGB", "2025")
    switch(four, "MASTERS", "2026")
    switch(four, "JPEG")
    r = press(four)
    assert rows_of(play) == ["MASTERS 1", "SRGB 1", "OTHER 1", "MASTERS 2", "OTHER 2", "SRGB 3", "OTHER 3"]
    assert says(r) == ["some", "some", "off", "good"] and r["word"] == "some" and {x["name"]: len(x["src"]) for x in r["off"]} == {"MASTERS": 1, "SRGB": 1, "JPEG": 3}
    s = r["steps"][0]["result"]
    assert (s["off"], s["of_rows"], s["folders"], s["units"]) == (1, 3, 2, [2, 3])


def test_what_waits_says_so(four, play):
    by_folder(four)
    switch(four, "SRGB", "2026")
    play.play(**{n: {"rows": [NONE] * 3, "src": play.lists, "tell": True, **({"wait": 60} if n == "SRGB" else {})} for n in FOUR})
    press(four, wait=False)
    until(lambda: play.listening)
    r = four.today.public()["routine"]
    until(lambda: words(four, "SRGB", which="now")[0] in ("check", "work"))
    assert words(four, "MASTERS", which="now") == ["none", "wait", "wait"] and words(four, "SRGB", which="now")[1:] == ["wait", "off"] and words(four, "JPEG", which="now") == ["wait"] * 3
    assert (r["tour"]["i"], [f["state"] for f in r["tour"]["folders"]], r["i"], r["far"], r["tour"]["waits"]) == (0, ["at", "wait", "wait"], 1, 1, 2 + 1 + 3 + 3)
    assert [s["result"] for s in r["steps"]] == [None] * 4 and routine.read_notes()["now"]["place"] == "2024"
    four.call("routine", {"do": "stop"})
    until(lambda: not four.today.busy)
    r = four.today.public()["routine"]
    assert r["word"] == "stopped" and rows_of(play) == ["MASTERS 1", "SRGB 1"]
    assert says(r) == ["part", "stopped", None, None] and [x["state"] for x in r["steps"][0]["result"]["left_out"]] == ["not started"] * 2
    assert words(four, "MASTERS", which="now") == ["none", "notbegun", "notbegun"] and words(four, "MASTERS") == ["none", "todo", "todo"]
    assert memory.public()["runs"][1]["say"] == "part" and [x["src"] for x in memory.public()["runs"][1]["left_out"]] == play.lists[1:]
    play.play(**{n: {"rows": [NONE] * 3, "src": play.lists} for n in FOUR})
    assert press(four)["word"] == "some" and not memory.public()["open"]                    # the next press does the rest


@pytest.mark.parametrize("bad,over", [({"exit": 2, "rows": None}, "over.leg"), ({"exit": 1, "rows": [["ok", 1, 0, 0, 0, 1]] * 3, "items": [["pixels", "E:\\x\\a.tif", "why"]]}, None),
                                      ({"exit": 1, "rows": [["source not found"]] * 3}, None)])
def test_a_refusal_ends_it_and_an_error_in_a_photo_does_not(four, play, bad, over):
    by_folder(four)
    play.play(**{n: {"rows": [NONE] * 3, "src": play.lists, **({k: v for k, v in bad.items()} if n == "SRGB" else {})} for n in FOUR})
    r = press(four)
    if over:
        assert r["over"] == {"key": over, "step": "SRGB", "what": "2024"} and rows_of(play) == ["MASTERS 1", "SRGB 1"] and r["word"] == "over"
    else:
        assert not r["over"] and rows_of(play) == ALL_BY and says(r)[1] == ("part" if "source" in str(bad) else "look")


def test_a_full_drive_ends_it(four, play):
    by_folder(four)
    play.play(**{n: {"rows": [["ok", 6, 2, 0, 0, 0]] * 3, "src": play.lists, **({"say": ["10:00 | ERROR | ABORTING RUN: no space left on E:\\x (1 MB)"], "exit": 1} if n == "SRGB" else {})} for n in FOUR})
    r = press(four, sure={n: 99 for n in FOUR})
    assert r["over"] and (r["over"]["key"], r["over"]["what"]) == ("over.full", "E:") and rows_of(play) == ["MASTERS 1", "SRGB 1"]


def test_folders_that_need_each_other(four, play, monkeypatch):
    """SRGB of 2024 reads what MASTERS makes of 2025: that one goes first. And the other way round as well: then only step by step."""
    read, ring = type(four.today).read, []

    def crossed(t, folder=None):
        read(t, folder)
        for p in t.presets:
            for i, r in enumerate(p["rows"]):
                if p["name"] in ("MASTERS", "SRGB"):
                    n = "ab"[i] if i < 2 else ""
                    r.update(mode=2 if n else 7)
                    if n:
                        r["dst"] = f"Q:\\out\\{n}" if p["name"] == "MASTERS" else {"b": "Q:\\out\\a\\small", "a": "Q:\\out\\b\\small" if ring else "Q:\\far"}[n]
        ask(t)
    monkeypatch.setattr(type(four.today), "read", crossed)
    four.today.read()
    at = {h["name"]: k for k, h in four.today.places()[0].items()}
    assert [m[:4] for m in four.today.places()[1]] == [(at["2024"], at["2025"], "MASTERS", "SRGB")]
    by_folder(four)
    assert refused(places_as, four, "2025", "2024", "2026") == "or.tied"
    places_as(four, "2026", "2024", "2025")
    ring.append(1)
    four.today.read()
    o = four.today.public()["order"]["folders"]
    assert not o["on"] and o["why"] == "or.ring" and four.today.tour(FOUR) == []
    assert refused(by_folder, four) == "or.ring"


def test_folders_when_a_step_cannot_be_asked(four, play, monkeypatch):
    """Nobody can say where JPEG writes: then only step by step, and it keeps its place."""
    read = type(four.today).read

    def dumb(t, folder=None):
        read(t, folder)
        t.by_name("JPEG").pop("reach")
    monkeypatch.setattr(type(four.today), "read", dumb)
    by_folder(four)
    four.today.read()                                                                      # cannot_be_asked
    assert four.today.public()["order"]["folders"]["why"] == "or.unsure" and four.today.tour(FOUR) == [] and refused(by_folder, four) == "or.unsure"
    assert refused(move, four, "JPEG", "MASTERS", "SRGB", "OTHER") == "or.tied" and press(four)["word"] == "good" and play.started == list(FOUR)


def test_folders_when_single_lines_cannot_be_asked(four, monkeypatch):
    """They tie all folders to each other: that is no ring the user made, and the page does not say so."""
    read = type(four.today).read

    def dumb(t, folder=None):
        read(t, folder)
        for p in t.presets:
            p["reach"] = [None] * len(p["rows"])
    monkeypatch.setattr(type(four.today), "read", dumb)
    four.today.read()
    assert four.today.public()["order"]["folders"]["why"] == "or.unsure" and refused(by_folder, four) == "or.unsure"


def test_tied_through_a_third_in_the_run(four, play, monkeypatch):
    """JPEG goes first by hand. While it works SRGB's list changes: it now reads what JPEG makes and
    writes where MASTERS does, so JPEG and MASTERS should have kept their order."""
    move(four, "JPEG", "MASTERS", "SRGB", "OTHER")
    monkeypatch.setattr(type(four.today), "must", lambda t: [("MASTERS", "JPEG", "through", "SRGB")] if play.started else [])
    monkeypatch.setattr(routine.Routine, "_late", lambda *a: ("", {}))
    r = press(four)
    assert play.started == ["JPEG"] and r["over"] == {"key": "over.order", "step": "MASTERS", "what": "JPEG"}


def test_an_older_jxl_photo_goes_step_by_step(four, play):
    by_folder(four)
    play.can = False
    four.today.read()
    assert four.today.tour(FOUR) == [] and four.today.public()["order"]["folders"]["why"] == "sw.old"
    assert press(four)["word"] == "good" and play.started == list(FOUR)


def test_the_window_dies_between_two_folders(four, play):
    by_folder(four)
    play.play(**{n: {"rows": [NONE] * 3, "src": play.lists, "tell": True} for n in FOUR})
    d = {"state": "running", "dry": False, "folder": toolkit.known_as(four.today.folder), "pid": 1, "at": time.time() - 60, "beat": time.time() - 5, "i": 1, "steps": [{"name": n, "log": ""} for n in FOUR],
         "now": {"name": "SRGB", "row": 1, "rows": 1, "place": "2025"}}
    routine.write_notes(d)
    b = beside(play)
    try:
        until(lambda: b.today.cut)
        assert (b.today.public()["cut"]["name"], b.today.public()["cut"]["place"]) == ("SRGB", "2025")
        assert next(r for r in memory.public()["runs"] if r.get("state") == "cut")["place"] == "2025"
    finally:
        b.close()


# --- a list that the user's program writes ------------------------------------------------------------------------------

@pytest.fixture
def grows(four, play, monkeypatch):
    """JPEG's list is written by a program; from the leg of `play.when` on it is play.next."""
    from test_gui_switches import WRITES
    from test_gui_routine import allow
    (play.folder / "list_them.py").write_text(WRITES, "utf-8")
    play.steps([{"preset": n, **({"first": {"program": "list_them.py", "word": "jpeg", "nothing": 10}} if n == "JPEG" else {})} for n in FOUR])
    four.today.read()
    allow(four)
    play.next, play.when = None, 1
    read = type(four.today).read
    wrote = lambda: (play.folder / "wrote.txt").stat().st_size if (play.folder / "wrote.txt").exists() else 0

    def reading(t, folder=None):
        if play.next is not None and wrote() - play.zero >= play.when * play.one:
            for n in play.next:
                (play.lib / n).mkdir(exist_ok=True)
            play.src["JPEG"] = [str(play.lib / n) for n in play.next]
            play.play(**{n: {"rows": [NONE] * len(play.src[n]), "src": play.src[n]} for n in FOUR})
        read(t, folder)
    monkeypatch.setattr(type(four.today), "read", reading)
    play.zero, play.one = 0, 1
    look(four, FOUR)
    play.one = wrote()
    look(four, ["JPEG"])
    play.one, play.zero = wrote() - play.one, wrote()
    play.begin()
    by_folder(four)
    return four


@pytest.mark.parametrize("apart", [True, False])
def test_a_line_born_meanwhile_goes_to_its_folder_or_to_the_last(grows, play, apart):
    """apart: OTHER writes somewhere else. Else what is new in a folder that is done would
    have had to come before OTHER there: it waits for the next run, and is named."""
    play.apart = apart
    grows.today.read()
    look(grows, ["OTHER"])
    play.begin()
    play.when, play.next = 2, ["2024", "2024\\late", "2025", "2026", "2030"]
    r = press(grows)
    mine = [x for x in rows_of(play) if x.startswith("JPEG")]
    assert mine == ["JPEG 1", "JPEG 3", "JPEG 2,4,5" if apart else "JPEG 4,5"], (play.started, r["over"])      # 2024's leg was over: what is new in it goes with the last
    assert r["word"] == ("good" if apart else "part") and [Path(x).name for c in r["came"] for x in c["src"]] == (["late"] if apart else []) + ["2030"] and r["steps"][2]["result"]["folders"] == 5
    assert [Path(x["src"]).name for x in r["steps"][2]["result"]["left_out"]] == ([] if apart else ["late"]) and not r["over"]
    assert folders_told(r)["2024"] == ((True, [], []) if apart else (False, [], ["JPEG"]))                      # its tick goes when something new waits in it


def test_its_program_says_nothing_in_one_folder(grows, play):
    p = {n: {"rows": [NONE] * 3, "src": play.lists} for n in FOUR}
    play.play(first=10, **p)
    r = press(grows)
    assert says(r) == ["good", "good", "nothing", "good"] and r["word"] == "good" and not any(x.startswith("JPEG") for x in play.started)


def test_its_program_fails(grows, play):
    play.play(first=3, **{n: {"rows": [NONE] * 3, "src": play.lists} for n in FOUR})
    r = press(grows)
    assert r["over"] == {"key": "over.leg", "step": "JPEG", "what": "2024"} and rows_of(play) == ["MASTERS 1", "SRGB 1"] and says(r)[2] == "first_failed"


# --- through the real wizard ----------------------------------------------------------------------------------------------

REAL = ("MASTERS", "JPEG", "SRGB", "MOBILE", "JPEG_MOBILE")
WAYS = {                                             # {name: ([steps], {preset: [lines]}, [folders] or None)}
    "steps": (["JPEG", "MASTERS", "SRGB", "MOBILE", "JPEG_MOBILE"], {}, None),
    "lines": ([], {"MASTERS": ["2025", "2024"], "MOBILE": ["2025", "2024"]}, None),
    "folders": ([], {}, ["2025", "2024"]),
    "all": (["JPEG", "MASTERS", "SRGB", "MOBILE", "JPEG_MOBILE"], {"SRGB": ["2025", "2024"]}, ["2024", "2025"]),
}


def lay(a, way):
    steps, some, places = WAYS[way]
    if steps:
        move(a, *steps)
    for n, folders in some.items():
        lines_as(a, n, *folders)
    if places:
        by_folder(a)
        places_as(a, *places)


def library(kit):                                    # noqa: F811
    """All that lies in the library: what the JXLs show and say, and every other file by its bytes."""
    made = lambda k: k.endswith(".md5")                                                     # (written by the run: another time, the same bytes)
    return tags(kit), {k: v[0] if made(k) else v for k, v in sums(kit.lib).items() if not k.endswith(".jxl")}


def empty(a, kit, before):                           # noqa: F811
    """The library as it was before anything was made, and the order of the file and the lists."""
    for f in list(kit.lib.rglob("*.jxl")) + list(kit.lib.rglob("checksums.md5")):
        f.unlink()
    assert originals(kit) == before
    order.file().unlink(missing_ok=True)
    look(a, REAL)


@needs
@pytest.mark.parametrize("ways", [("steps", "folders"), ("lines", "all")], ids=" and ".join)
def test_the_same_library_in_any_order(real, kit, ways):                                    # noqa: F811
    """First as one plain run makes it, then in these orders, each from nothing."""
    text = {n: (kit.folder / n).read_bytes() for n in ("today_steps.json", "m1.csv", "m2.csv", "m3.csv")}
    before = originals(kit)
    real.today.settle()
    look(real, REAL)
    r = press(real)
    assert r["word"] == "good" and len(jxls(kit)) == 15, r
    plain = library(kit)
    for way in ways:
        empty(real, kit, before)
        lay(real, way)
        r = press(real)
        assert r["word"] == "good" and [(s["result"]["total"]["todo"], s["result"]["total"]["err"]) for s in r["steps"]] == [(3, 0)] * 5, r
        assert bool(r["tour"]) == bool(WAYS[way][2]) and library(kit) == plain
        made = jxls(kit)
    r = press(real)                                                                         # and once more there is nothing to do
    assert r["word"] == "good" and not any(s["result"]["total"]["todo"] for s in r["steps"]) and jxls(kit) == made, r["over"]
    assert not any(x["stale"] for x in real.today.public()["results"].values()) and text == {n: (kit.folder / n).read_bytes() for n in text}


def large(kit, n=6):                                 # noqa: F811
    import numpy as np
    import tifffile
    d = kit.lib / "2024" / "Kyoto [final]" / "_EXPORT" / "TIFF16"
    noise = np.random.default_rng(1).integers(0, 65535, (900, 1300, 3), np.uint16)
    for i in range(n):
        tifffile.imwrite(d / f"n{i}.tif", np.roll(noise, i), photometric="rgb", software="Capture One")


@needs
@pytest.mark.parametrize("how", ["stop", "now", "script"])
def test_ended_in_the_second_folder_and_then_once_more(real, kit, how):                     # noqa: F811
    from gui import others
    large(kit)
    before = originals(kit)
    look(real, REAL)
    lay(real, "folders")
    press(real, wait=False)
    until(lambda: real.today.routine and real.today.routine.at_folder == 1 and real.today.look and real.today.look.photo and real.today.look.photo[0] >= 1, 300)
    if how == "script":
        kids = [p for p, w in others.commands() if len(w) > 1 and w[1].startswith(str(kit.folder)) and w[1].endswith("jxl_tiff_encoder.py")]
        assert len(kids) == 1
        os.kill(kids[0], 9)                                                                 # a child of this test
    else:
        real.call("routine", {"do": "stop"})
        if how == "now":
            real.call("routine", {"do": "stop_now"})
    until(lambda: not real.today.busy, 120)
    r = real.today.public()["routine"]
    assert r["word"] == ("part" if how == "script" else "stopped") and originals(kit) == before, r
    assert how == "script" or r["steps"][2]["result"]["left_out"] and says(r)[2] == "part"
    r = press(real)
    assert r["word"] == "good" and len(jxls(kit)) == 15 + 6 * 3 and originals(kit) == before, r
    mine = library(kit)
    empty(real, kit, before)
    assert press(real)["word"] == "good" and library(kit) == mine
    # (what a script that is killed at once has half written keeps a name the scripts know, and sweep in a later run: as step by step)
    left = [f.name for f in kit.lib.rglob("*") if ".tmp" in f.name]
    assert not left if how == "stop" else all(re.fullmatch(r"[0-9a-f]{32}_.+\.tmp", n) for n in left), left


WINDOW = '''
import json, sys, threading, time
sys.path[:0] = [{root!r}]
from gui import server, shell
a = server.App(shell.NoShell())
while a.today.reading or not a.today.presets: time.sleep(0.05)
s = a.today.public()
a.call("routine", {{"steps": {{p["name"]: p["of"] for p in s["presets"]}}, "switches": {{p["name"]: p["switches"] for p in s["presets"]}}, "sure": {{}}}})
while a.today.busy:
    k = a.today.routine
    if k and k.at_folder == 1 and k.step and k.step.photo: print("now", flush=True)
    time.sleep(0.02)
print("over", flush=True)
'''


@needs
def test_the_window_is_killed_in_the_second_folder(real, kit, tmp_path):                     # noqa: F811
    import subprocess
    large(kit)
    before = originals(kit)
    look(real, REAL)
    lay(real, "folders")
    real.close()
    p = subprocess.Popen([sys.executable, "-c", WINDOW.format(root=str(ROOT))], stdout=subprocess.PIPE, text=True, env=dict(os.environ))
    try:
        assert p.stdout.readline().strip() == "now"
    finally:
        p.kill()                                                                            # it, and nothing else: its children go with it
        p.wait(30)
    b = server.App(__import__("gui.shell", fromlist=["x"]).NoShell())
    try:
        until(lambda: b.today.presets and not b.today.reading and b.today.cut)
        assert b.today.public()["cut"]["place"] == "2024" and originals(kit) == before and not switches.vanished()
        until(lambda: not routine.others.running(b.today.folder, list(REAL)))
        assert b.today.public()["results"]["MASTERS"]["left_out"], b.today.public()["results"]["MASTERS"]      # its second folder was not gone through
        r = press(b)
        assert r["word"] == "good" and len(jxls(kit)) == 33 and originals(kit) == before, r
        mine = library(kit)
        empty(b, kit, before)
        assert press(b)["word"] == "good" and library(kit) == mine
    finally:
        b.close()


HEAD = ("Source", "Destination", "Mode", "Direction", "ExportSubfolder", "ExportJxlFolder", "OutputICC", "ExportMarker")


def lists(kit, **presets):                           # noqa: F811
    """These presets, each with its list: {name: (what it reads, [(source, destination, mode, from, to[, marker])])}."""
    from test_gui_today import job
    kit.presets.clear()
    for n, (o, rows) in presets.items():
        write_list(kit.folder / f"{n}.csv", [(a, b, m, f"{o}2jxl", x, y, "sRGB" if o == "jxl" else "", *(z or ("",))) for a, b, m, x, y, *z in rows], HEAD)
        kit.presets[n] = job(o, "jxl", kit.folder / f"{n}.csv", "jxl_tiff_encoder" if o == "tiff" else "jxl_recompress", last_distance=0.1 if o == "tiff" else 0.7,
                             **({} if o == "tiff" else {"last_advanced_options": {"overwrite": False, "sync": True, "on_downgrade": "skip", "on_regeneration": "convert"}}))
    kit.save()


def told_by_the_scripts(kit):                        # noqa: F811
    import subprocess
    r = subprocess.run([sys.executable, str(ROOT / "gui" / "presets.py"), str(kit.folder)], capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL, timeout=120)
    d = json.loads(r.stdout)
    assert not d.get("error"), d
    assert all(p["reach"] and None not in p["reach"] for p in d["presets"] if not p["why"]), d["presets"]
    return {p["name"]: p for p in d["presets"]}


def test_one_folder_in_other_words(kit, tmp_path):                                         # noqa: F811
    """What the first makes the second reads, by a list that names the place in another way."""
    import ctypes
    import subprocess
    y, k = kit.lib / "2024", ctypes.windll.kernel32
    e = y / "Kyoto [final]" / "_EXPORT"
    subprocess.run(["cmd", "/c", "mklink", "/J", str(tmp_path / "link"), str(kit.lib)], check=True, capture_output=True)
    letter, short = next(c for c in "XYWVUT" if k.GetDriveTypeW(c + ":\\") == 1), ctypes.create_unicode_buffer(500)
    k.GetShortPathNameW(str(kit.lib), short, 500)
    share = "\\\\localhost\\" + str(y).replace(":", "$", 1)
    ways = {"plain": str(y), "junction": str(tmp_path / "link" / "2024"), "subst": letter + ":\\2024", "long": "\\\\?\\" + str(y), "dot": str(y) + ".", "case": str(y).upper(), "short": short.value + "\\2024", **({"share": share} if os.path.isdir(share) else {})}
    # The masters are written by a setting of the scripts, which no list and no preset names.
    (kit.folder / toolkit.SETTINGS).write_text(json.dumps({"jxl_tiff_encoder": {"EXPORT_JXL_FOLDER": "MINE", "JXL_FOLDER_NAME": "BESIDE"}}), "utf-8")
    masters = lambda *r: ("tiff", [r])
    copies = lambda *r: ("jxl", [r])
    try:
        assert k.DefineDosDeviceW(0, letter + ":", str(kit.lib))                           # what subst does
        lists(kit, MASTERS=masters(y, "", 7, "TIFF16", "16B_JXL"), INSIDE=masters(e / "TIFF16", "", 7, "TIFF16", "16B_JXL"), SIX=masters(y, "", 6, "", ""), ONE=masters(e / "TIFF16" / "a.tif", "", 5, "", ""),
              **{f"READ {n}": copies(src, "", 7, "16B_JXL", "sRGB") for n, src in ways.items()}, **{f"FLAT {n}": copies(src + e.as_posix()[len(y.as_posix()):].replace("/", "\\") + "\\16B_JXL", tmp_path / "phone", 2, "", "") for n, src in ways.items()},
              MARKER=copies(y, "", 7, "16B_JXL", "sRGB", "EXPORT"), MINE=copies(y, "", 7, "MINE", "sRGB"), BESIDE=copies(e / "BESIDE", tmp_path / "phone", 2, "", ""), NEXT=copies(kit.lib / "2025", "", 7, "16B_JXL", "sRGB"))
        ps = told_by_the_scripts(kit)
        tied = lambda a, b: set((lines.ties(ps[a], ps[b]) or {}).values())
        assert len(ways) >= 7 and {n: tied(m, f"{how} {n}") for n in ways for m in ("MASTERS", "INSIDE") for how in ("READ", "FLAT")} == {n: {"reads"} for n in ways}
        assert tied("MASTERS", "MARKER") == tied("INSIDE", "MARKER") == tied("SIX", "MINE") == tied("ONE", "BESIDE") == {"reads"}
        assert not tied("MASTERS", "MINE") and not tied("SIX", "READ plain") and not tied("ONE", "FLAT plain")
        assert not any(tied(m, "NEXT") for m in ("MASTERS", "INSIDE", "SIX", "ONE"))
        before = sums(kit.folder)
        told_by_the_scripts(kit)
        assert sums(kit.folder) == before                                                  # it only reads
    finally:
        k.DefineDosDeviceW(2, letter + ":", None)


@needs
def test_lists_as_auto_mode_writes_them(kit, tmp_path, monkeypatch):                       # noqa: F811
    """Its lines lie inside the export folders: the copies' folder comes before the masters' by its
    name. Folder by folder and by hand the copies are made after them all the same."""
    import numpy as np
    import tifffile
    from gui import shell
    ex = [kit.lib / y / "Kyoto [final]" / "_EXPORT" for y in ("2024", "2025")]
    for e in ex:
        (e / "16B_JXL").mkdir()
    lists(kit, MASTERS=("tiff", [(e / "TIFF16", e / "TIFF16", 7, "TIFF16", "16B_JXL") for e in ex]), SRGB=("jxl", [(e / "16B_JXL", e / "16B_JXL", 7, "16B_JXL", "sRGB") for e in ex]),
          MOBILE=("jxl", [(e / "16B_JXL", e / "16B_JXL", 7, "16B_JXL", "JXL_mobile") for e in ex]))
    names = ("MASTERS", "SRGB", "MOBILE")
    (kit.folder / toolkit.STEPS).write_text(json.dumps({"schema": 1, "steps": [{"preset": n} for n in names]}), "utf-8")
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.delenv("JXLPHOTO_LOG_DIR", raising=False)
    a = server.App(shell.NoShell())
    monkeypatch.setattr(a.shell, "pick_folder", lambda t: str(kit.folder), raising=False)
    try:
        a.call("toolkit", {})
        until(lambda: not a.today.reading and a.today.presets)
        a.today.settle()
        assert [m[:2] for m in a.today.must()] == [("MASTERS", "SRGB"), ("MASTERS", "MOBILE")]                             # and the two copies may go either way
        assert refused(move, a, "SRGB", "MASTERS", "MOBILE") == "or.tied"
        look(a, names)
        assert press(a, names)["word"] == "good" and len(jxls(kit)) == 9
        by_folder(a)
        move(a, "MASTERS", "MOBILE", "SRGB")
        order_ = [Path(h["src"]).name for h in a.today.public()["folders"]]
        assert order_ == ["TIFF16", "16B_JXL"] * 2 or order_ == ["TIFF16", "TIFF16", "16B_JXL", "16B_JXL"], order_
        tifffile.imwrite(ex[0] / "TIFF16" / "a.tif", np.full((120, 160, 3), (9999, 30000, 500), np.uint16), photometric="rgb", software="Capture One")
        look(a, names)
        r = press(a, names, sure=names)
        assert r["word"] == "good" and r["tour"] and [s["result"]["total"]["over"] for s in r["steps"]] == [1, 1, 1], r
        mine = tags(kit)
        for f in kit.lib.rglob("*.jxl"):
            f.unlink()
        order.file().unlink()
        look(a, names)
        assert press(a, names)["word"] == "good" and tags(kit) == mine
    finally:
        a.close()


def test_all_words_of_the_order_are_there():
    from gui import parts
    words_, text = parts.words(), "".join((ROOT / "gui" / f).read_text("utf-8") for f in ("order.py", "today.py", "routine.py", "web/order.js", "web/today.js", "web/folders.js", "web/lines.js", "web/routine.js", "web/now.js"))
    for k in {x for x in re.findall(r"[\"'](or\.[a-z_.]+)[\"']", text) if x[-1] not in "._"} | {"or.up", "or.down", "or.tip_up", "or.tip_down"} | {"today.order_other", "over.order", "over.leg", *(f"or.why.{w}" for w in (lines.READS, lines.PLACE, lines.UNKNOWN, lines.THROUGH))}:
        assert {"en", "pt"} <= set(words_[k]), k
    # Whoever only has routines made here meets no word of the scripts: these are shown beside a list or a steps file only.
    from test_gui_make_page import BANNED
    some = {k for k, w in words_.items() if k.startswith(("or.", "over.order", "over.leg")) and re.search(BANNED, w["en"] + " " + w["pt"], re.I) and k + ".plain" not in words_ and ".plain" not in k}
    assert some == {"or.back_file", "or.back_list", "or.file_stays", "or.first", "or.by_step", "or.means", "or.costs", "or.costs_many", "or.first_folders", "or.unsure", "or.ring", "or.old", "or.folder_done"}, some

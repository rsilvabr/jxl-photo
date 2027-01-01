"""A yes to JPEGs that were exported again, from the window (gui/exported.py), state by state, with
the real scripts. What a script does with one photo is in test_v300_k3_new_export.py and
test_b2_cut_exports.py; here is asked what the window counts, shows, starts and says.

    the button    compares and writes nothing: how many, how large, where to, is there room, who stays
    the yes       is for what was shown, once. Something changed since: compared and asked again
    in between    more were exported again before the script counts: none is replaced, also under ten
    afterwards    nothing is kept: a night, the menu and the next export are as before
"""
import json
import os
import shutil
import sys
import time
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

import jxl_photo as cui  # noqa: E402
from gui import engine, exported, paths, quick, routine, toolkit  # noqa: E402
from gui.calls import Problem  # noqa: E402
from gui_exported_helper import AGAIN, PHOTOS, STEP, Made, Win, at, patched, until, wizard, x  # noqa: E402
from test_gui_today import needs  # noqa: E402

pytestmark = [pytest.mark.skipif(os.name != "nt", reason="Windows"), needs]
WORDS = {k: v for f in (ROOT / "gui" / "web" / "strings").glob("*.json") for k, v in json.loads(f.read_text("utf-8")).items()}


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    return Made(tmp_path_factory.mktemp("exported"))


@pytest.fixture
def lib(made, monkeypatch):
    made.reset()
    patched(monkeypatch, made)
    return made


@pytest.fixture
def win(lib):
    w = Win(lib)
    yield w
    w.close()
    assert routine.Lock().take(0), "the lock of Sync is still held"
    lib.whole()
    assert not list(lib.lib.rglob("*.tmp"))


# --- whole ways ---------------------------------------------------------------------------------------------

def test_a_whole_shoot_exported_again(win, lib):
    lib.export(*range(AGAIN))
    x._jpg(lib.jpg(12), 77, days=0, when="2024:06:01 10:00:00")             # another photo of that name
    r, preset, before = win.look(), lib.config, lib.snap()
    assert (r["total"]["err"], r["total"]["over"]) == (13, 0) and len(win.named()) == 13
    assert next(p for p in win.t.public()["presets"] if p["name"] == STEP)["exports"] is True

    q = win.ask()
    assert lib.snap() == before and not lib.aside.exists()                    # a question writes nothing
    assert (q["step"], q["n"], q["can"], q["new"], q["data"]) == ("ask", AGAIN, True, 0, 0), q
    assert q["size"] == sum(len(lib.older[n]) for n in range(AGAIN)) and q["need"] == sum(lib.jpg(n).stat().st_size for n in range(AGAIN))
    assert os.path.normcase(q["place"]) == os.path.normcase(str(lib.aside)) and q["free"] > q["need"]
    assert [(s["key"], s["n"], [Path(f).name for f in s["files"]]) for s in q["stay"]] == [("why.again_other_time", 1, ["I_12.jpg"])]

    d = win.yes(q)
    assert (d["step"], d["n"], d["also"], d["stopped"], d["broken"]) == ("done", AGAIN, [], False, ""), d
    assert all(map(lib.gives, range(AGAIN))) and lib.jxl(12).read_bytes() == lib.older[12] and lib.jxl(13).read_bytes() == lib.older[13]
    assert len(lib.apart()) == AGAIN and len({f.parents[len(f.relative_to(lib.aside).parts) - 2] for f in lib.apart()}) == 1       # one dated folder
    assert [(s["key"], s["n"]) for s in d["stay"]] == [("why.again_other_time", 1)]
    # A look came after it, History has one line, and nothing is kept.
    r = win.t.public()["results"][STEP]
    assert (r["ran"], r["total"]["todo"], r["total"]["err"], win.named()) == (False, 0, 1, ["I_12.jpg"])
    h = win.history()[-1]
    assert (h["task"], h["state"], h["new_exports"], h["total"]["err"]) == (STEP, "partly", AGAIN, 1) and len([1 for r in win.history() if r["at"] == h["at"]]) == 1
    assert (lib.own / toolkit.CONFIG).read_bytes() == preset
    # Pressed once more there is nothing to say yes to.
    q = win.ask()
    assert (q["n"], q["can"], len(lib.apart())) == (0, False, AGAIN)


def test_a_night_and_the_next_export_ask_again(win, lib):
    lib.export(0, 1)
    win.look()
    assert win.yes(win.ask())["n"] == 2
    lib.export(0, 1, 2, tone=40)
    before = lib.snap()
    r = wizard(lib)
    assert r.returncode == 1 and "lossless archive of a DIFFERENT JPEG" in r.stdout and lib.snap() == before
    assert "new_export" not in (lib.own / toolkit.CONFIG).read_text("utf-8")
    win.look()
    assert win.named() == ["I_00.jpg", "I_01.jpg", "I_02.jpg"]
    assert not win.app.renamed.public()["job"]                                # and nobody says yes by itself


def test_new_photos_are_packed_too_and_only_the_data_changed(win, lib):
    lib.export(0)
    import subprocess
    subprocess.run(["exiftool", "-q", "-overwrite_original", "-XMP-xmp:Rating=4", str(lib.jpg(1).name)], cwd=lib.jpg(1).parent, check=True)
    x._jpg(lib.src / "Day 3" / "new.jpg", 60, days=0)
    win.look()
    q = win.ask()
    assert (q["n"], q["data"], q["new"], q["stay"]) == (2, 1, 1, [])
    d = win.yes(q)
    assert (d["n"], d["data"], d["new"]) == (2, 1, 1) and (lib.out / "Day 3" / "new.jxl").exists() and lib.gives(1)


def _made(lib, before):
    """How many JXLs of the library are others now, or new."""
    now = {str(f.relative_to(lib.lib)): (f.read_bytes(), f.stat().st_mtime_ns) for f in lib.out.rglob("*.jxl")}
    return sum(before.get(k) != v for k, v in now.items())


def test_the_same_bytes_with_a_new_date_are_shown_and_counted(win, lib):
    """The script makes them again in place, as Sync does: question, run and end say the same number."""
    lib.export(0, 1)
    for n in (5, 6, 7):
        os.utime(lib.jpg(n))
    x._jpg(lib.src / "Day 3" / "new.jpg", 60, days=0)
    win.look()
    q, before = win.ask(), lib.snap()
    assert (q["n"], sorted(Path(f).name for f in q["dated"]), q["new"], q["can"]) == (2, ["I_05.jpg", "I_06.jpg", "I_07.jpg"], 1, True)
    assert q["need"] == sum(f.stat().st_size for f in (*map(lib.jpg, (0, 1, 5, 6, 7)), lib.src / "Day 3" / "new.jpg"))
    d = win.yes(q)
    assert (q["same"], d["n"], d["same"], d["new"]) == (3, 2, 3, 1) and _made(lib, before) == 6 and len(lib.apart()) == 2
    assert win.history()[-1]["total"]["over"] == 5


@pytest.mark.parametrize("how", ["a new date", "a new photo"])
def test_one_more_of_the_others_is_asked_again_too(win, lib, how):
    lib.export(0)
    win.look()
    q = win.ask()
    assert (q["n"], q["same"], q["new"]) == (1, 0, 0)
    os.utime(lib.jpg(5)) if how == "a new date" else x._jpg(lib.src / "Day 3" / "new.jpg", 60, days=0)
    before = lib.snap()
    again = win.yes(q)
    assert (again["step"], again["anew"], again["n"], again["same"] + again["new"]) == ("ask", True, 1, 1) and lib.snap() == before
    d = win.yes(again)
    assert (d["n"], d["same"] + d["new"], _made(lib, before)) == (1, 1, 2)


def test_an_event_with_another_name_is_answered_first(win, lib):
    lib.export(0)                                                             # (of Day 1)
    win.look()
    (lib.src / "Day 2").rename(lib.src / "Trip")                              # in Explorer, and nobody has looked since
    q, before = win.ask(), lib.snap()
    assert (q["n"], q["can"], q["events"]) == (1, False, [["Day 2", "Trip"]])
    with pytest.raises(Problem, match="rn.changed"):
        win.send(id=q["id"])
    assert lib.snap() == before
    e = win.app.events.public()                                               # the offer is still there, and is answered in Sync
    o, = e["offers"]
    win.app.call("renamed", {"do": "write", "of": "event", "id": e["id"], "k": o["k"]})
    win.rest()
    assert win.app.events.public()["did"]["done"]
    q = win.ask()
    assert (q["n"], q["can"], q["events"], q["new"]) == (1, True, [], 0) and win.yes(q)["n"] == 1
    assert (lib.out / "Trip" / "I_01.jxl").read_bytes() == lib.older[1] and not (lib.out / "Day 2").exists()


def test_a_look_for_new_names_that_did_not_come_is_no_none(win, lib, monkeypatch):
    lib.export(0)
    win.look()
    monkeypatch.setattr(win.app.events, "looked", lambda *a, **k: win.app.events.drop())
    q = win.ask()
    assert q["step"] == "ask" and q["broken"] and not q["can"]
    with pytest.raises(Problem, match="rn.changed"):
        win.send(id=q["id"])


def test_they_are_other_photos_and_a_name_given_over_the_question(win, lib):
    lib.export(0)
    win.look()
    q = win.ask()
    assert q["can"]
    (lib.src / "Day 2").rename(lib.src / "Trip")
    before = lib.snap()
    q = win.yes(q)
    assert (q["step"], q["anew"], q["can"], q["events"]) == ("ask", True, False, [["Day 2", "Trip"]]) and lib.snap() == before
    e = win.app.events.public()
    win.app.call("event", {"do": "no", "id": e["id"], "k": e["offers"][0]["k"]})
    q = win.ask()
    assert (q["n"], q["can"], q["events"], q["new"]) == (1, True, [], 7)
    d = win.yes(q)
    assert (d["n"], d["new"]) == (1, 7)
    shutil.rmtree(lib.out / "Trip")                                           # (the same JPEGs, so the same JXLs a second time: the fixture counts each once)


# --- the yes is for what was shown --------------------------------------------------------------------------

def _more(lib):
    lib.export(5)


def _again(lib):
    lib.export(1, tone=40)


def _gone(lib):
    lib.jpg(1).unlink()


def _back(lib):
    shutil.copy2(lib.ready / lib.lib.name / "Travel" / f"{at(1)}.jpg", lib.jpg(1))


def _other_jxl(lib):
    x._old(lib.jxl(1), 2)                                                     # (written anew by somebody)


@pytest.mark.parametrize("change, n", [(_more, 4), (_again, 3), (_gone, 2), (_back, 2), (_other_jxl, 3)])
def test_something_changed_since_it_was_shown(win, lib, change, n):
    lib.export(0, 1, 2)
    win.look()
    q = win.ask()
    assert q["n"] == 3 and not q["anew"]
    change(lib)
    before = lib.snap()
    again = win.yes(q)
    assert (again["step"], again["anew"], again["n"]) == ("ask", True, n) and lib.snap() == before
    assert win.yes(again)["n"] == n and len(lib.apart()) == n
    with pytest.raises(Problem, match="rn.changed"):
        win.yes(q)                                                            # the first question is over


@pytest.mark.parametrize("shown", [3, AGAIN])
def test_more_are_exported_before_the_script_counts(win, lib, monkeypatch, shown):
    """In the seconds between the window's last look and the script's own: then none is replaced, also under ten."""
    lib.export(*range(shown))
    win.look()
    q, real, before = win.ask(), engine.exported_cmd, []

    def late(*a):
        lib.export(shown)
        before.append(lib.snap())
        return real(*a)
    monkeypatch.setattr(engine, "exported_cmd", late)
    d = win.yes(q)
    assert (d["step"], d["n"], d["more"]) == ("done", 0, True) and [lib.snap()] == before
    assert {(i["key"], i["why"]) for i in win.history()[-1]["items"]} == {("why.exported", "")}
    monkeypatch.setattr(engine, "exported_cmd", real)
    q = win.ask()
    assert q["n"] == shown + 1 and win.yes(q)["n"] == shown + 1


def test_as_many_but_another_one_is_named(win, lib, monkeypatch):
    lib.export(0, 1)
    win.look()
    q, real = win.ask(), engine.exported_cmd

    def late(*a):
        _back(lib)
        lib.export(7)
        return real(*a)
    monkeypatch.setattr(engine, "exported_cmd", late)
    d = win.yes(q)
    assert d["n"] == 2 and [Path(f).name for f in d["also"]] == ["I_07.jpg"] and len(lib.apart()) == 2


def test_another_preset_disk_or_question(win, lib, monkeypatch):
    lib.export(0)
    win.look()
    q = win.ask()
    for b in ({"id": q["id"] + 1}, {"id": q["id"], "name": "Another"}, {"id": str(q["id"])}):
        with pytest.raises(Problem, match="rn.changed"):
            win.send(**b)
    d = json.loads(lib.config)
    d["presets"][STEP]["last_effort"] = 5                                     # changed in the menu: no routine of this window's any more
    (lib.own / toolkit.CONFIG).write_text(json.dumps(d), "utf-8")
    with pytest.raises(Problem, match="rn.changed"):
        win.send(id=q["id"])
    (lib.own / toolkit.CONFIG).write_bytes(lib.config)
    monkeypatch.setattr(routine, "disks", lambda some: {"X:": "ANOTHER 0000-0001"})       # another disk under the letter
    with pytest.raises(Problem, match="rn.changed"):
        win.send(id=q["id"])
    assert not lib.aside.exists() and not win.app.renamed.busy


def test_two_windows(win, lib):
    lib.export(0, 1)
    win.look()
    q = win.ask()
    two = Win(lib)
    try:
        q2 = two.ask()
        assert q2["n"] == 2 and win.yes(q)["n"] == 2
        again = two.yes(q2)
        assert (again["step"], again["anew"], again["n"], again["can"]) == ("ask", True, 0, False) and len(lib.apart()) == 2
        lock = routine.Lock()
        assert lock.take()
        try:
            for b in ({}, {"id": again["id"]}):
                with pytest.raises(Problem, match="aside.other_on"):
                    two.send(**b)
        finally:
            lock.free()
    finally:
        two.close()


# --- no yes -----------------------------------------------------------------------------------------------------

def test_no_room(win, lib, monkeypatch):
    lib.export(0, 1)
    x._jpg(lib.src / "Day 3" / "new.jpg", 60, days=0)                         # (it needs room as well)
    win.look()
    q = win.ask()
    assert q["need"] > lib.jpg(0).stat().st_size + lib.jpg(1).stat().st_size
    monkeypatch.setattr(exported, "room", lambda folder: q["need"] - 1)
    again = win.yes(q)
    assert (again["step"], again["anew"], again["n"], again["can"], again["fits"]) == ("ask", True, 2, False, False)
    with pytest.raises(Problem, match="rn.changed"):
        win.send(id=again["id"])                                              # there was no yes in that question
    assert not lib.aside.exists()


def test_two_folders_of_photos_fill_one(win, lib):
    lib.export(0)
    win.look()
    from gui import made as notes
    other = lib.lib / "Other photos"
    other.mkdir()
    notes.change(win.t.folder, lambda e: e["past"].append({"task": "archive_jpeg", "source": str(other), "output": str(lib.out)}))
    with pytest.raises(Problem, match="exp.shared"):
        win.send()
    other.rmdir()                                                             # that folder is gone: nothing comes from it any more
    assert win.ask()["can"]
    away = next(f"{c}:\\" for c in "QRSTUVW" if not os.path.exists(f"{c}:\\"))       # its disk is away: who can say
    notes.change(win.t.folder, lambda e: e["past"].append({"task": "archive_jpeg", "source": away + "Photos", "output": str(lib.out)}))
    with pytest.raises(Problem, match="exp.shared"):
        win.send()


@pytest.mark.parametrize("who", ["sync", "convert", "aside", "care"])
def test_beside_nobody_else(win, lib, monkeypatch, who):
    lib.export(0)
    win.look()
    q, a = win.ask(), win.app
    if who == "sync":
        monkeypatch.setattr(a.today, "busy", True)
    elif who == "convert":
        monkeypatch.setattr(a, "run", types.SimpleNamespace(busy=True))
    elif who == "aside":
        monkeypatch.setattr(type(a.aside), "busy", property(lambda s: True))
    else:
        monkeypatch.setattr(type(a.in_order), "busy", property(lambda s: True))
    for b in ({}, {"id": q["id"]}):
        with pytest.raises(Problem):
            win.send(**b)
    monkeypatch.undo()


def test_where_it_is_not_offered(win, lib, monkeypatch):
    p = win.t.by_name(STEP)
    assert win.app.exported.can(p)
    assert not win.app.exported.can(None) and not win.app.exported.can({**p, "made": None}) and not win.app.exported.can({**p, "rows": p["rows"] * 2}) and not win.app.exported.can({**p, "why": ["today.why.unread"]})
    win.t.switch([(STEP, None, False)])
    assert not win.app.exported.can(p)
    win.t.switch([(STEP, None, True)])
    monkeypatch.setattr(win.t, "theirs", lambda n: {"n": 1})
    assert not win.app.exported.can(p)


def test_older_scripts_are_not_asked(tmp_path, lib):
    kit = tmp_path / "kit"
    shutil.copytree(lib.own, kit)
    assert toolkit.new_exports(str(kit)) and not toolkit.new_exports(str(tmp_path / "none"))
    f = kit / engine.TRANSCODER
    f.write_bytes(f.read_bytes().replace(b'"--new-export-yes", metavar', b'"--x", metavar'))
    assert not toolkit.new_exports(str(kit))
    with pytest.raises(engine.Refused):
        engine.exported_cmd(str(kit), str(lib.src), str(lib.out), 7, 2, "_EXPORT")


# --- stopped, closed, killed -----------------------------------------------------------------------------------

def _under_way(win, k=1):
    until(lambda: win.app.renamed.job and win.app.renamed.job.done >= k or not win.app.renamed.busy, 120)


@pytest.mark.parametrize("how", ["stop", "stop before the first", "close"])
def test_stopped_or_closed_meanwhile(lib, how):
    lib.export(*range(AGAIN))
    w = Win(lib)
    try:
        w.look()
        w.yes(w.ask(), wait=False)
        until(lambda: w.app.renamed.job and w.app.renamed.job.child, 60) if "before" in how else _under_way(w)
        if how != "close":
            w.app.call("renamed", {"do": "stop"})
            w.rest()
            end = w.app.renamed.public()["end"]
            assert end["stopped"] and not end["broken"] and w.history()[-1]["state"] == "stopped"
    finally:
        w.close()
    lib.whole()
    done = [n for n in range(AGAIN) if lib.gives(n)]
    assert len(done) == len(lib.apart())
    w = Win(lib)                                                              # the rest is offered again
    try:
        w.look()
        q = w.ask()
        assert q["n"] == AGAIN - len(done) and (not q["can"] or w.yes(q)["n"] == q["n"])
        assert all(map(lib.gives, range(AGAIN)))
    finally:
        w.close()
    lib.whole()


def test_a_question_that_is_stopped_says_nothing(win, lib, monkeypatch):
    lib.export(*range(AGAIN))
    win.look()
    real = engine.exported_cmd
    monkeypatch.setattr(engine, "exported_cmd", lambda *a: [paths.python_exe(), "-c", "import time; time.sleep(60)"])
    win.send()
    until(lambda: win.app.renamed.job and win.app.renamed.job.child, 60)
    win.app.call("renamed", {"do": "stop"})
    win.rest(30)
    assert win.app.renamed.public()["end"] is None and not lib.aside.exists()
    monkeypatch.setattr(engine, "exported_cmd", real)


def test_a_script_that_dies_is_said(win, lib, monkeypatch):
    lib.export(*range(AGAIN))
    win.look()
    q = win.ask()
    win.yes(q, wait=False)
    _under_way(win)
    win.app.renamed.job.child.kill()
    win.rest()
    d = win.app.renamed.public()["end"]
    assert d["broken"] and win.history()[-1]["state"] == "cut"
    monkeypatch.setattr(engine, "exported_cmd", lambda *a: [paths.python_exe(), "-c", "import sys; sys.exit(2)"])
    q = win.ask()
    assert q["step"] == "ask" and q["broken"] and not q["can"]


def test_a_window_that_went_away_is_in_history(win, lib, monkeypatch):
    """What History has from the first moment on: should nobody see the end, it stands there as interrupted."""
    lib.export(0, 1)
    win.look()
    q, seen, real = win.ask(), [], engine.exported_cmd
    monkeypatch.setattr(engine, "exported_cmd", lambda *a: seen.append([(r["state"], r["task"]) for r in win.history()][-1]) or real(*a))
    n = len(win.history())
    win.yes(q)
    assert seen == [("cut", STEP)] and len(win.history()) == n + 1 and win.history()[-1]["state"] == "ok"


def test_a_run_of_the_menu_that_begins_meanwhile(win, lib):
    """Not begun beside one; one that begins later is not held up, and nothing is lost or doubled."""
    lib.export(*range(AGAIN))
    win.look()
    win.yes(win.ask(), wait=False)
    until(lambda: win.app.renamed.job and win.app.renamed.job.child, 60)
    r = wizard(lib)
    win.rest()
    assert r.returncode in (0, 1)
    lib.whole()
    win.look()
    q = win.ask()
    assert not q["can"] or win.yes(q)["n"] == q["n"]
    assert all(map(lib.gives, range(AGAIN)))


def test_a_folder_behind_a_link(win, lib, tmp_path):
    """The script may go where the window does not: then the numbers do not agree, or it is left alone. Never a wrong yes."""
    import _winapi
    lib.export(0)
    far = lib.tmp / "far"
    shutil.rmtree(far, ignore_errors=True)
    x._jpg(far / "I_90.jpg", 90, days=5)
    _winapi.CreateJunction(str(far), str(lib.src / "Linked"))
    try:
        assert wizard(lib).returncode == 1                                    # (photo 0; the linked one is packed, if the script goes there)
        x._jpg(far / "I_90.jpg", 90, tone=25, days=0)
        win.look()
        q, before = win.ask(), lib.snap()
        linked = (lib.out / "Linked" / "I_90.jxl").exists()
        assert lib.snap() == before
        assert q["n"] == (2 if linked else 1) and q["can"] or q["broken"] and not q["can"], (linked, q)
    finally:
        os.rmdir(lib.src / "Linked")


def test_one_that_is_open_elsewhere_stays(win, lib):
    lib.export(0, 1)
    win.look()
    q = win.ask()
    with open(lib.jxl(0), "rb"):                                              # (Python lets nobody rename it)
        d = win.yes(q)
    assert d["n"] == 1 and sum(s["n"] for s in d["stay"]) == 1 and lib.gives(1) and lib.jxl(0).read_bytes() == lib.older[0]


# --- the command ---------------------------------------------------------------------------------------------------

def test_it_is_the_command_of_the_wizard(lib):
    """What the window starts for a routine is what jxl-photo's menu starts for it, and the yes."""
    w = Win(lib)
    try:
        p = w.t.by_name(STEP)
        mine = w.app.exported.command(w.t.folder, p, 5)
    finally:
        w.close()
    m = cui.ConfigManager()
    m.config.presets = json.loads(lib.config)["presets"]
    o, d, rows, menu = quick.jobs(cui, m, cui._preset_session(m.config.presets[STEP]))
    src, dst, mode, wf, adv = rows[0]
    its = menu.build_child_cmd(engine.TRANSCODER, o, d, src, dst, mode, 8, {**wf, "dry_run": False}, adv, manifest=True, quiet=True)

    def words(c):
        out, l = {}, list(map(str, c[2:]))
        for a, b in zip(l, [*l[1:], "--"]):
            if a.startswith("--"):
                out[a] = "" if b.startswith("--") else b
        return l[:2], {k: v for k, v in out.items() if k != "--workers"}
    (a, x1), (b, x2) = words(mine), words(its)
    assert a == b and x1.pop("--new-export") == "replace" and x1.pop("--new-export-yes") == str(5 + exported.FAR) and x1.pop("--new-export-step") == f"{exported.FAR}:0"
    assert x1 == {k: v for k, v in x2.items() if k != "--dry-run"}


def test_no_other_shape_passes(tmp_path, lib):
    c = engine.exported_cmd(str(lib.own), str(lib.src), str(lib.out), 7, 2, "_EXPORT", 3)
    look = engine.exported_cmd(str(lib.own), str(lib.src), str(lib.out), 7, 2, "_EXPORT")
    assert look[-1] == "--dry-run" and "--dry-run" not in c
    engine.check_exported(c)
    i = c.index("--mode")
    for bad in ([*c, "--delete-source"], [*c, "--overwrite"], c[:-1], [*c[:2], "--overwrite", *c[3:]], [*c[:i + 1], "8", *c[i + 2:]], ["cmd", *c[1:]], [c[0], str(lib.own / engine.RECOMPRESSOR), *c[2:]], [*c[:3], str(tmp_path / "none"), *c[4:]],
                [a if a != "--sync" else "--strip" for a in c], [a if a != "_EXPORT" else "--no-md5" for a in c], [a for a in look if a != "--dry-run"]):
        with pytest.raises(engine.Refused):
            engine.check_exported(bad)
    for gate in (engine.check, engine.check_preset, engine.check_aside, engine.check_renamed, engine.check_order, engine.check_care):
        with pytest.raises(engine.Refused):
            gate(c)


# --- what is said -----------------------------------------------------------------------------------------------------

def test_the_words():
    assert WORDS["exp.backup"]["pt"] == "O seu backup só guarda os antigos se você incluir esta pasta: {a}"
    assert WORDS["exp.data"]["pt"] == "Também conta quando só os dados da foto mudaram."
    for k, w in WORDS.items():
        if k.startswith("exp.") or k in ("rn.on_exported", "close.title_exported", "close.text_exported", "why.exported"):
            assert w["en"] and w["pt"] and w["en"] != w["pt"], k
    assert "exp.care" not in WORDS and "Care" not in (ROOT / "gui" / "web" / "exported.js").read_text("utf-8")      # (it does not find them all)
    code = "".join((ROOT / "gui" / f).read_text("utf-8") for f in ("exported.py", "web/exported.js", "web/aside.js", "web/main.js"))
    import re
    for k in set(re.findall(r'"(exp\.[a-z_.]+)"', code)):
        assert k in WORDS, k
    for k in [k for k in WORDS if k.startswith("exp.") and not k.endswith(".one")]:
        assert k in code or k.rsplit(".", 1)[0] + "." in code, f"{k} is said nowhere"


def test_the_line_in_free_up_space(win, lib, monkeypatch):
    lib.export(0, 1, 2)
    win.look()
    a = win.app.aside
    monkeypatch.setattr(paths, "ASIDE", "jxl-photo aside of a test")
    monkeypatch.setattr(type(a), "_tops", lambda s: {str(lib.lib)})
    assert a.older_jxls() is None
    win.yes(win.ask())
    o = a.older_jxls()
    assert (o["n"], o["size"]) == (3, sum(len(lib.older[n]) for n in range(3))) and os.path.normcase(o["path"]) == os.path.normcase(str(lib.aside))
    one, all_ = lib.apart()[0], lib.lib / "elsewhere"                         # by hand, in Explorer
    b = one.read_bytes()
    one.unlink()
    assert a.older_jxls()["n"] == 2
    one.write_bytes(b)
    lib.aside.rename(all_)
    assert a.older_jxls() is None
    all_.rename(lib.aside)


def test_photos_are_all_there(made):
    assert len(made.older) == PHOTOS and time.time()

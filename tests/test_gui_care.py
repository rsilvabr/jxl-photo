"""Settings, "Care of the archive" (gui/care.py): do my packed JPEGs still come back?

    a packed JPEG                                          the page says
    its line names the JPEG that comes back                same
    no line; the photo of a step lies there, equal         same
    no line; that photo was saved again since              newer
    no line; that photo is another one, and not newer      other
    no line, and no photo to compare it with               alone
    its line names another one, but the photo is equal     same
    its old marks were taken out                           mended
    does not come back                                     broken
    ... and has jxl-photo's old marks                      aged
    another one comes back than its line names             another
    two answers to one question                            differs
    can't be read, changed meanwhile, its photo is open    unread
    waits in the cloud                                     cloud
    a master, a copy                                       not counted

What the audit says of a file itself is in test_repair_answer.py; what can be mended, and the
press, in test_gui_in_order.py. And the quick look of
Sync: JXLs whose whole folder of photos is gone.
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from test_gui_make import MASTERS, PACK, PHONE, home, jpg, there  # noqa: F401
from test_gui_today import needs, until

from gui import calls, care, engine, parts, paths, server, shell
from gui.dev import drive
from gui.shell import EdgeShell

pytestmark = [pytest.mark.skipif(os.name != "nt", reason="Windows"), needs]


def looked(app, folder=None):
    """The answer of a look at this folder, to its end."""
    if folder:
        app.shell.pick_folder = lambda title: str(folder)
        app.call("care", {"do": "pick"})
    app.call("care", {"do": "look"})
    until(lambda: not app.care.busy)
    s = app.call("care", {})
    assert not s["error"], s
    return {k: v for k, v in s["result"]["counts"].items() if v and k in care.GROUPS}, s


def names(app, group):
    return app.call("care", {"do": "names", "group": group})["names"]


def no_lines(folder):
    for f in Path(folder).rglob("checksums.md5"):
        f.unlink()


# --- with a routine of the window ------------------------------------------------------------------------

def test_the_packed_jpegs_of_a_routine(home):  # noqa: F811
    a = home.app
    for n in range(2, 7):
        jpg(home.src / "Harbour" / f"d{n}.jpg", n)
    home.choose(on=["phone"])
    assert home.press() is None and home.run()["word"] == "good"
    at = home.lib / PACK
    s = a.call("care", {})
    assert [(x["of"], x["at"]) for x in s["offers"]] == [(PACK, str(at)), (MASTERS, str(home.lib / MASTERS))] and s["folder"] == "" and s["result"] is None       # not the copies
    assert a.call("care", {"do": "of", "name": PACK})["folder"] == str(at)                # from its card
    before, kept = there(home.lib), {f.name for f in paths.data_dir().iterdir()}
    got, s = looked(a)
    assert got == {"same": 6} and s["result"]["whole"] and s["result"]["files"] == 6 and s["result"]["which"] == ["bare"]                  # (the test's photos have no camera data)
    assert there(home.lib) == before and {f.name for f in paths.data_dir().iterdir()} - kept <= {"care", "care.json", "care.lock"} and not list((paths.data_dir() / "care").iterdir())

    # Without its lines each is compared with the photo it was made from, by the scripts' own plan.
    no_lines(at)
    assert looked(a)[0] == {"same": 6}
    src = home.src / "Harbour"
    jpg(src / "d2.jpg", 99)                                                               # exported again
    jpg(src / "d3.jpg", 98)
    os.utime(src / "d3.jpg", (1.6e9, 1.6e9))                                              # other bytes, an old date: nothing says which one is right
    (src / "d4.jpg").unlink()
    assert looked(a)[0] == {"same": 3, "newer": 1, "other": 1, "alone": 1}
    assert [names(a, g) for g in ("newer", "other", "alone", "same", "nonsense")] == [["Harbour\\d2.jxl"], ["Harbour\\d3.jxl"], ["Harbour\\d4.jxl"], [], []]

    # A line that names another JPEG is said as such, but not when the photo there is the very one that comes back.
    (at / "Harbour" / "checksums.md5").write_text("".join(f"{'0' * 32}  {n}.jxl\n" for n in ("d5", "d4")), "utf-8")
    assert looked(a)[0] == {"same": 3, "newer": 1, "other": 1, "another": 1} and names(a, "another") == ["Harbour\\d4.jxl"]

    # The photo is open in a program that lets nobody in: nothing is said against either.
    from test_repair_answer import held
    no_lines(at)
    free = held(src / "d5.jpg")
    try:
        assert looked(a)[0] == {"same": 2, "newer": 1, "other": 1, "alone": 1, "unread": 1} and names(a, "unread") == ["Harbour\\d5.jxl"]
    finally:
        free()

    # The masters' folder: nothing in it is a packed JPEG, and none is missed.
    got, s = looked(a, home.lib / MASTERS)
    assert got == {} and s["result"]["none"] == s["result"]["files"] == 3 and s["others"] == []
    b = server.App(shell.NoShell())                                                       # the next window knows both looks
    try:
        s = b.call("care", {})
        assert s["folder"] == str(home.lib / MASTERS) and s["result"]["none"] == 3
        assert b.call("care", {"do": "choose", "id": care.id_of(str(at))})["result"]["counts"]["same"] == 2
        assert names(b, "newer") == ["Harbour\\d2.jxl"]
    finally:
        b.close()


# --- a folder of one's own ------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def packed(tmp_path_factory):
    """One packed JPEG with its line."""
    top = tmp_path_factory.mktemp("care")
    jpg(top / "a.jpg")
    r = subprocess.run([sys.executable, str(ROOT / "jxl_jpeg_transcoder.py"), str(top / "a.jpg"), str(top / "jxl"), "--force-transcode", "--mode", "0"], capture_output=True, text=True, stdin=subprocess.DEVNULL, check=False)
    assert (top / "jxl" / "a.jxl").exists(), r.stdout + r.stderr
    return top / "jxl"


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("JXLGUI_PRESETS", "beside")
    a = server.App(shell.NoShell())
    yield a
    a.close()


def many(packed, to, n):
    """So many copies of it, each with its line."""
    to.mkdir(parents=True)
    line = (packed / "checksums.md5").read_text("utf-8").split()[0]
    for i in range(n):
        shutil.copy2(packed / "a.jxl", to / f"{i:04}.jxl")
    (to / "checksums.md5").write_text("".join(f"{line}  {i:04}.jxl\n" for i in range(n)), "utf-8")
    return to


def test_stop_keeps_what_was_looked_at(app, packed, tmp_path, monkeypatch):
    monkeypatch.setattr(care.Care, "lanes", lambda self: 1)
    d = many(packed, tmp_path / "写真 [1] 50%", 60)
    got, s = looked(app, d)
    first = s["result"]
    assert got == {"same": 60} and first["whole"]
    app.call("care", {"do": "look"})
    with pytest.raises(calls.Problem, match="care.on"):
        app.call("care", {"do": "look"})
    for do in ("pick", "choose", "of"):
        with pytest.raises(calls.Problem, match="care.on"):
            app.call("care", {"do": do})
    until(lambda: app.care.busy and app.care.job.phase == "jpegs" and app.care.job.done > 5)
    app.call("care", {"do": "stop"})
    until(lambda: not app.care.busy)
    s = app.call("care", {})
    r = s["result"]
    assert not s["error"] and not r["whole"] and 5 < r["done"] == r["counts"]["same"] < 60 == r["files"] and r["before"] == first["at"]
    assert {k: v for k, v in r["counts"].items() if v and k in care.GROUPS} == {"same": r["done"]}             # and none is said to be damaged or unread for it
    assert json.loads(care.file().read_text("utf-8"))["folders"][care.key(str(d))]["done"] == r["done"]


def test_a_look_that_comes_to_nothing_leaves_the_last_one(app, packed, tmp_path):
    d = many(packed, tmp_path / "x", 3)
    looked(app, d)
    d.rename(tmp_path / "gone")
    with pytest.raises(calls.Problem, match="care.away"):
        app.call("care", {"do": "look"})
    assert app.call("care", {})["result"]["counts"]["same"] == 3


def test_the_drive_goes_in_the_middle(app, packed, tmp_path, monkeypatch):
    """What was looked at stays, the rest was not looked at: nothing is said of it."""
    monkeypatch.setattr(care.Care, "lanes", lambda self: 1)
    d = many(packed, tmp_path / "x", 60)
    looked(app, d)
    real, gone = os.path.isdir, []
    monkeypatch.setattr(care.os.path, "isdir", lambda p: real(p) and not (gone and str(p) == str(d)))
    app.call("care", {"do": "look"})
    until(lambda: app.care.busy and app.care.job.phase == "jpegs" and app.care.job.done > 5)
    gone.append(1)
    for i in range(40, 60):
        (d / f"{i:04}.jxl").unlink()
    until(lambda: not app.care.busy)
    s = app.call("care", {})
    assert s["error"] == {"key": "care.away", "what": str(d)} and not s["result"]["whole"] and s["result"]["before"]
    assert {k: v for k, v in s["result"]["counts"].items() if v and k in care.GROUPS} == {"same": s["result"]["done"]} and s["result"]["done"] < 60


def test_the_window_closes_in_the_middle(app, packed, tmp_path, monkeypatch):
    monkeypatch.setattr(care.Care, "lanes", lambda self: 1)
    many(packed, tmp_path / "x", 60)
    app.shell.pick_folder = lambda title: str(tmp_path / "x")
    app.call("care", {"do": "pick"})
    app.call("care", {"do": "look"})
    until(lambda: app.care.busy and app.care.job.phase == "jpegs" and app.care.job.done > 2)
    t = time.monotonic()
    app.care.close()
    assert time.monotonic() - t < 15 and not app.care.busy
    r = json.loads(care.file().read_text("utf-8"))["folders"][care.key(str(tmp_path / "x"))]
    assert r["done"] > 2 and not r["whole"] and r["counts"]["broken"] == r["counts"]["unread"] == 0


def test_a_script_that_does_not_begin_is_said(app, packed, tmp_path, monkeypatch):
    d = many(packed, tmp_path / "x", 2)
    monkeypatch.setattr(engine, "care_cmd", lambda *a: [sys.executable, "-c", "import sys; sys.exit('no djxl here')"])
    app.shell.pick_folder = lambda title: str(d)
    app.call("care", {"do": "pick"})
    app.call("care", {"do": "look"})
    until(lambda: not app.care.busy)
    s = app.call("care", {})
    assert s["error"] == {"key": "care.failed", "what": "no djxl here"} and s["result"] is None


class Of:
    """A look whose answers the test gives."""

    def __init__(self, pairs):
        self.asked, self.p = 0, pairs

    def pairs(self, look):
        self.asked += 1
        return self.p


def heard(state, reason="", jpeg=None, pairs=None, stopping=False, date=0, **more):
    look = care.Look(Of(pairs or {}), str(ROOT))
    look._heard({"kind": "x", "files": 1, "folders_unread": []})
    look.stopping = stopping
    look._heard({"path": "C:\\x\\a.jxl", "state": state, "reason": reason, "size": 1, "date": date, "jpeg": jpeg, **more})
    counts, _, look.none = look.tally()
    return {k: v for k, v in counts.items() if v}, look


@pytest.mark.parametrize("who", ["nobody", "a conversion", "a run of its own"])
def test_files_under_way_are_no_leftovers(tmp_path, monkeypatch, who):
    busy = lambda x: type("X", (), {"busy": x})()
    app = type("X", (), {"run": busy(who == "a conversion"), "today": busy(False)})()
    monkeypatch.setattr(care.others, "scripts_around", lambda folder: who == "a run of its own")
    x = care.Look(type("X", (), {"app": app})(), str(tmp_path))
    file = lambda n, young, whole: {"path": str(tmp_path / n), "young": young, "whole": whole}
    x._begins({"files": 1, "folders_unread": [], "leftovers": [file("a", True, True), file("b", True, None), file("c", True, False), file("d", False, True), file("e", False, False)]})
    assert [os.path.basename(d["path"]) for d in x.left_over] == (["a", "b", "d", "e"] if who == "nobody" else ["d", "e"])


def test_the_groups(tmp_path):
    for state, group in (("same", "same"), ("mendable", "mendable"), ("another", "another"), ("differs", "differs"), ("damaged", "damaged"), ("unread", "unread"), ("cloud", "cloud"),
                         ("back", "alone"), ("a word of a later version", "unread")):
        got, look = heard(state)
        assert got == {group: 1} and look.done == 1 and look.care.asked == (state in ("back", "another"))
    assert heard("none")[0] == {"unasked": 1} and heard("none")[1].done == heard("none")[1].none == 1
    assert heard("back", "mended")[0] == {"mended": 1} and heard("broken", "no_jxl")[0] == {"broken": 1}
    for reason, doubt in (("still_fails", "aged"), ("no_marks", "broken"), ("signed", "broken")):      # nothing is said of it until it was seen whether it opens
        assert heard("broken", reason)[0] == {"unread": 1} and [r["doubt"] for r in heard("broken", reason)[1].rows.values()] == [doubt]
    assert heard("unread", "old_djxl")[1].old and not heard("unread", "open")[1].old
    # After Stop nothing is compared any more, so nothing is said of these.
    assert heard("back", jpeg="x", stopping=True)[0] == {} and heard("back", jpeg="x", stopping=True)[1].done == 0
    f = tmp_path / "a.jpg"
    f.write_bytes(b"one")
    pairs = {"c:\\x\\a.jxl": [str(tmp_path / "gone.jpg"), str(f)]}
    assert heard("back", jpeg="f97c5d29941bfb1b2fdab0874906ab82", pairs=pairs)[0] == {"same": 1}
    assert heard("another", jpeg="f97c5d29941bfb1b2fdab0874906ab82", pairs=pairs)[0] == {"same": 1}
    assert heard("another", jpeg="x", pairs=pairs)[0] == {"another": 1}                   # its line and the photo speak against it
    assert heard("back", jpeg="x", pairs=pairs)[0] == {"newer": 1}
    assert heard("back", jpeg="x", pairs=pairs, date=time.time_ns() + 10**9)[0] == {"other": 1}
    subprocess.run(["attrib", "+O", str(f)], check=True)                                  # its photo waits in the cloud: not read, so not downloaded
    assert heard("back", jpeg="x", pairs=pairs)[0] == {"alone": 1}


def test_the_gate(tmp_path, monkeypatch):
    """--repair-jbrd changes files without --dry-run: only this very shape goes through, and
    nowhere else does the word."""
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    mine = tmp_path / "data" / "care" / "look-1"
    mine.mkdir(parents=True)
    good = engine.care_cmd(str(tmp_path), mine / "answer.jsonl", 4)
    n = good.index("--repair-jbrd") - 1
    assert good[n:] == [str(tmp_path), "--repair-jbrd", "--dry-run", "--answer", str(mine / "answer.jsonl"), "--workers", "4"]
    for bad in ([x for x in good if x != "--dry-run"], good + ["--delete-source"], good[:n] + good[n + 1:], ["--repair-jbrd" if x == "--dry-run" else x for x in good],
                [str(tmp_path / "answer.jsonl") if x.endswith(".jsonl") else x for x in good], [str(tmp_path / "none") if x == str(tmp_path) else x for x in good],
                ["-1" if x == "4" else x for x in good], [x.replace("transcoder", "recompressor") for x in good]):
        with pytest.raises(engine.Refused):
            engine.check_care(bad)
    with pytest.raises(engine.Refused):
        engine.check(good)
    quick = engine.care_cmd(str(tmp_path), mine / "quick.jsonl", 4, True)
    assert quick[n:] == [str(tmp_path), "--repair-jbrd", "--dry-run", "--answer", str(mine / "quick.jsonl"), "--workers", "4", "--quick"]
    with pytest.raises(engine.Refused):
        engine.check_care([x for x in quick if x != "--dry-run"])


def test_a_file_of_another_version_is_nothing_known(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    (tmp_path / "data").mkdir()
    for text in ("{", "[]", '{"folders": []}', '{"folders": {"a": 1, "b": {"folder": "C:\\\\x", "at": 1}}}'):
        care.file().write_text(text, "utf-8")
        c = care.Care(None)
        assert c.known == {} and c.folder == ""


# --- the page ---------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def page(tmp_path_factory):
    if not EdgeShell.find_browser():
        pytest.skip("needs a browser")
    with drive.Session([], data=tmp_path_factory.mktemp("page") / "data", size=(1100, 900)) as s:
        s.js("App.state.settings.hinted = true; window.sent = []; window.realPost = post; window.said = null; post = async (p, b = {}) => { if (p !== 'care' && p !== 'reveal' && p !== 'menu') return realPost(p, b); sent.push([p, b]); return b.do === 'names' ? { names: ['Alps\\\\one.jxl', '写真 [1] 50%.jxl'] } : said; }")
        yield s
        assert not s.log, s.log


def state(counts=None, job=None, error=None, whole=True, none=0, folder="D:\\Photos\\Travel - JPEGs as JXL", old=False, before=None, offers=True):
    c = {**dict.fromkeys((*care.GROUPS, *care.MORE), 0), **(counts or {})}
    n = sum(v for k, v in c.items() if k not in care.MORE) + none
    return {"offers": [{"id": "a1", "of": "Travel - JPEGs as JXL", "at": "D:\\Photos\\Travel - JPEGs as JXL"}] if offers else [], "others": [], "folder": folder, "id": "a1" if folder else "", "error": error, "job": job and {"phase": "jpegs", **job}, "pictures": "on", "order": None,
            "result": None if counts is None else {"folder": folder, "at": time.time(), "files": n + (0 if whole else 90), "done": n, "none": none, "whole": whole, "old": old, "counts": c, "before": before,
                                                   "which": [k for k in care.LISTS if c[k]], **({"live": True} if job else {})}}


def show(page, s, lang="en"):
    page.js(f"said = {json.dumps(s)}; sent.length = 0; Care.open = {{}}; Care.names = {{}}; if (App.lang !== '{lang}') language('{lang}'); if (App.screen !== 'settings') Settings.open('care'); Care.set(said)")
    return page.js("$('#care-box').innerText")


ALL = {"same": 146, "alone": 2, "newer": 1, "other": 3, "mendable": 1, "broken": 2, "another": 1, "differs": 1, "damaged": 1, "unread": 4, "cloud": 2, "exif": 97, "folders": 1, "mended": 2, "aged": 26, "picture": 310, "bare": 38, "odd": 2, "signed": 1, "lost": 2, "torn": 1, "orig": 1, "rotten": 1, "closed": 2, "linked": 3, "unproven": 5, "unasked": 2, "shut": 1, "aged_hidden": 20}


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_every_state_has_its_words(page, lang):
    text = show(page, state(ALL, none=12, old=True), lang)
    want = {"en": ["185 packed JPEGs", "come back the same, byte for byte", "do not come back", "Keep them", "gave two different answers", "could not be read now", "another JPEG than the one noted", "wait in the cloud", "That says nothing against them", "older than 0.13", "only that one is identical", "open as always", "20 of them do not show their camera data", "1 of them does not open any more", "behind a link", "nothing tells whether", "do not open any more", "nobody saw whether", "may be the photo itself", "12 other JXLs"],
            "pt": ["185 JPEGs empacotados", "voltam iguais, byte por byte", "não voltam", "Guarde-os", "foi conferido duas vezes e deu respostas diferentes", "não puderam ser lidos agora", "devolve outro JPEG", "estão só na nuvem", "Isso não diz nada contra eles", "anterior à 0.13", "só ele é idêntico", "abrem como sempre", "20 deles também não mostram", "1 deles não abre mais", "atrás de um atalho", "nada diz se", "não abrem mais", "ninguém viu se", "pode ser a própria foto", "12 outros JXLs"]}[lang]
    assert not [w for w in want if w not in text] and "undefined" not in text and "care." not in text and "{" not in text, text
    assert page.js("$$('#care-mends > ul > li').map(l => l.dataset.line)") == ["mendable", "exif", "picture"]
    assert page.js("$$('#care-result > ul > li').map(l => l.dataset.line)") == ["differs", "same", "alone", "newer", "other", "mended", "aged", "broken", "another", "damaged", "closed", "rotten", "unread", "cloud", "linked", "lost", "folders", "unproven", "unasked", "odd", "signed", "bare", "torn"]
    assert page.js("$$('#care-result .grave').map(l => l.dataset.line)") == ["differs", "broken", "another", "damaged", "closed", "rotten", "lost"]          # neither what could not be read nor an old fault is one of them
    assert page.js("[!!$('#care-go'), $$('#care-mends input').length, !!$('#care-again')]") == [False, 0, True]          # these numbers are of no look of this window
    one = show(page, state(dict.fromkeys(ALL, 1), none=1), lang)
    assert "undefined" not in one and "care." not in one and ("1 volta igual" in one.replace("\n", " ") if lang == "pt" else "1 comes back the same" in one.replace("\n", " ")), one
    for size in ((860, 700), (1100, 900), (1900, 1000)):
        page.resize(*size)
        for large in ("true", "false"):
            page.js(f"textSize({large})")
            assert page.js("$$('#st-care, #st-care *, #st-nav').filter(e => e.scrollWidth > e.clientWidth + 1 && e.clientWidth && getComputedStyle(e).display !== 'inline').map(e => e.className + e.id + e.textContent.slice(0, 40))") == []
    page.resize(1100, 900)


NOW = "this very moment"            # (filled in by the test: these lines are read when the run begins, and after midnight that is yesterday)


@pytest.mark.parametrize("s, says, never", [
    (state({}, none=5), "5 JXLs, none with a JPEG inside", "come back,"),
    (state({}), "No JXL in this folder", "none with a JPEG"),
    (state({"unread": 5}), "5\ncould not be read now", "none with a JPEG"),                    # nobody knows what is in them
    (state({"cloud": 5}), "5\nwait in the cloud", "none with a JPEG"),
    (state({"folders": 1}), "1\nfolder could not be read", "No JXL in"),
    (state({}, none=5, whole=False), "It did not get to the end: 5 of 95", "none with a JPEG"),
    (state({"same": 5}, whole=False, before=NOW), "The whole folder was last looked at today", "undefined"),
    (state(None), "Look now", "looked at"),
    (state(None, folder=""), "Choose", "Look again"),
    (state(None, folder="", offers=False), "No folder chosen yet.", "Look again"),
    (state(None, error={"key": "care.failed", "what": "no djxl"}), "The look did not get to its end.\nno djxl", "undefined"),
])
def test_what_is_said_of_a_folder(page, s, says, never):
    for _ in range(2):
        day = time.localtime().tm_yday
        if s["result"] and s["result"]["before"]:
            s = {**s, "result": {**s["result"], "before": time.time()}}
        text = show(page, s)
        if time.localtime().tm_yday == day:
            break                                                                          # else midnight came between: once more
    assert says in text and never not in text.split("trouble.")[1], text


def test_a_look_goes_on(page):
    text = show(page, state({"same": 40}, job={"done": 40, "n": 151, "left": 65, "stopping": False}))
    assert "40 of 151 JXLs looked at" in text and "40 packed JPEGs so far" in text and "looked at today" not in text
    assert page.js("$('#care-folder').disabled && $('#care-pick').disabled && !$('#care-look')")
    page.js("window.stop_ = $('#care-stop')")
    show(page, state({"same": 41}, job={"done": 41, "n": 151, "left": 65, "stopping": False}))
    assert page.js("stop_ === $('#care-stop')")                                             # the button under the pointer stays the same one
    page.click("#care-stop")
    assert page.js("sent") == [["care", {"do": "stop"}]]


def test_which_ones(page):
    s = state(ALL)
    show(page, s)
    page.click("[data-line=of-broken] summary")
    page.wait("$$('[data-line=broken] li').length")
    assert page.js("sent.at(-1)") == ["care", {"do": "names", "group": "broken"}]
    assert page.js("$$('[data-line=broken] li .out').map(e => e.textContent)") == ["Alps\\one.jxl", "写真 [1] 50%.jxl"] and not page.js("!!$('[data-line=same] details')")
    page.click("[data-line=broken] li:nth-child(2) button")
    assert page.js("sent.at(-1)") == ["reveal", {"what": "care", "group": "broken", "n": 1}]
    page.click("[data-line=unread] summary")
    page.wait("$$('[data-line=unread] li').length == 3")                                    # two names, and how many more
    assert "and 2 more" in page.js("$('[data-line=unread]').innerText")


def test_a_tick_keeps_what_is_open(page):
    order = {"id": 1, "ticks": ["camera"], "n": 97, "size": 1e9, "read_only": 0, "there": 97, "gone": 0, "unknown": 0, "by": {"jpeg": 0, "camera": 97, "picture": 0}, "orig": 0, "odd_answers": False}
    show(page, {**state(ALL), "order": order})
    assert page.js("$$('#care-mends input').map(e => e.checked)") == [False, True, False] and "Put 97 JXLs in order" in page.js("$('#care-go').textContent")
    page.click("[data-line=of-exif] summary")
    page.wait("$$('[data-line=of-exif] li .out').length == 2")
    page.click("#care-tick-jpeg")
    page.wait("sent.at(-1)[1].do === 'tick'")
    assert page.js("sent.at(-1)") == ["care", {"do": "tick", "what": "jpeg", "on": True}] and page.js("$$('[data-line=of-exif] li .out').length") == 2


def test_the_way_from_the_card(page):
    page.js("if (App.lang !== 'en') language('en'); go('today')")      # (alone it opens in the language of Windows)
    link = "[...document.querySelectorAll('x')].length || (p => { const e = Care.link(p); return e && e.textContent; })"
    assert page.js(link + "({name: 'A', origin: 'jpeg', dest: 'jxl', how: 'transcode_lossless', rows: [1]})") == parts.words()["care.link"]["en"]
    for p in ("origin: 'tiff', dest: 'jxl', how: ''", "origin: 'jpeg', dest: 'jxl', how: 'jpeg_to_jxl_lossy'", "origin: 'jxl', dest: 'jpeg', how: ''"):
        assert page.js(link + "({name: 'A', " + p + ", rows: [1]})") is None
    page.js("said = " + json.dumps(state(ALL)) + "; sent.length = 0; Care.link({name: 'A', origin: 'jpeg', dest: 'jxl', how: '', rows: [1]}).click()")
    page.wait("App.screen === 'settings' && sent.some(x => x[1].do === 'of')")
    assert page.js("$('#st-nav .on').dataset.to") == "care" and ["care", {"do": "of", "name": "A"}] in page.js("sent")


def test_the_place_of_a_name(app, packed, tmp_path):
    d = many(packed, tmp_path / "x", 2)
    (d / "checksums.md5").unlink()
    assert looked(app, d)[0] == {"alone": 2}
    f = server.App.PLACES["care"].find
    assert sorted(f(app, {"group": "alone", "n": n}) for n in (0, 1)) == [str(d / "0000.jxl"), str(d / "0001.jxl")]
    assert [f(app, {"group": g, "n": n}) for g, n in (("alone", 2), ("alone", -1), ("alone", True), ("alone", "0"), ("broken", 0), (None, 0), ("same", 0))] == [""] * 7
    app.care.known[care.key(str(d))]["lists"]["alone"][0] = "C:\\" + "x" * 300
    with pytest.raises(calls.Problem, match="care.long"):
        f(app, {"group": "alone", "n": 0})


# --- the quick look of Sync: JXLs whose folder of photos is gone ------------------------------------------------

def quick(home):  # noqa: F811
    home.app.call("quick", {})
    until(lambda: not home.app.today.quick.on)
    q = home.app.today.public()["quick"]
    assert not q["error"], q
    a = q["answer"]
    return a["lones"], sorted((o, os.path.relpath(p, home.lib)) for o, p in a["lone"] or ())


def test_jxls_whose_folder_got_another_name(home):  # noqa: F811
    home.choose(on=["phone"])
    assert home.press() is None and home.run()["word"] == "good" and quick(home) == (0, [])
    was = home.src / "Harbour"
    was.rename(home.src / "Harbour, Lisbon")
    assert quick(home) == (3, [("jpeg", f"{PACK}\\Harbour\\d.jxl"), ("tiff", f"{MASTERS}\\Harbour\\b.jxl"), ("tiff", f"{MASTERS}\\Harbour\\c.jxl")])        # their copies have their masters
    # What can't be read is not gone, nor is a folder that is only empty.
    who = os.environ["USERDOMAIN"] + "\\" + os.environ["USERNAME"]
    subprocess.run(["icacls", str(home.src), "/deny", who + ":(RD)"], check=True, capture_output=True)
    try:
        assert quick(home)[0] in (None, 0)
    finally:
        subprocess.run(["icacls", str(home.src), "/remove:d", who], check=True, capture_output=True)
    (home.src / "Harbour, Lisbon").rename(was)
    assert quick(home) == (0, [])
    for f in was.iterdir():
        f.unlink()
    assert quick(home)[0] == 0 and (home.lib / PHONE / "Harbour").is_dir()


def test_a_folder_of_two_kinds_gives_no_format(home):  # noqa: F811
    """Masters and packed JPEGs in one folder: nobody can say which is which without opening them."""
    from gui import quick as q
    kept = [("tiff", "c:\\src", "c:\\out"), ("jpeg", "c:\\src", "c:\\out")]
    was, q.TREE = q.TREE, q.Tree()
    try:
        q.TREE.dirs = {"c:\\src": ([], []), "c:\\out": (["C:\\out\\top.jxl"], ["C:\\out\\old"]), "c:\\out\\old": (["C:\\out\\old\\a.jxl", "C:\\out\\old\\b_jxlphoto-error.jxl", "C:\\out\\old\\c.jpg"], [])}
        assert q.left({}, kept) == [["", "C:\\out\\old\\a.jxl"]] and q.left({}, kept[:1]) == [["tiff", "C:\\out\\old\\a.jxl"]]
        assert q.left({"c:\\out\\old": ()}, kept) == [] and q.left({}, []) == []               # another line writes there
        # Masters that lie among their own copies are no copies whose master is gone.
        inside = [("jxl", "c:\\out\\old", "c:\\out")]
        assert q.left({}, kept, {"c:\\out"}) == [["", "C:\\out\\old\\a.jxl"]]                   # (that copies are made from the results changes nothing)
        assert q.left({}, inside, {"c:\\out\\old"}) == [] and q.left({}, kept, {"c:\\src"}) == [["", "C:\\out\\old\\a.jxl"]]
        q.TREE.bad = {"c:\\src": "C:\\src"}
        assert q.left({}, kept) == []
        q.TREE.bad = {}
        q.TREE.dirs["c:\\src\\old"] = ([], [])
        assert q.left({}, kept) == []
    finally:
        q.TREE = was

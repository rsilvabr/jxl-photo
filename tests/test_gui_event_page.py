"""An event got another name, on the page (web/event.js), in a headless browser: the question in Sync
with its numbers, what is said before a yes, the answers, what can't be offered, what became of a
press, and what the question before a run says of one that is still open. The library is that of
test_gui_event.py, the scripts are the real ones."""
import json
import os
import shutil
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

import gui_aside_helper as h  # noqa: E402
from gui import paths  # noqa: E402
from gui.dev import drive as browser  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402
from gui_event_helper import NEW, OLD, STEPS, Library, cut, kept, tone  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != "nt" or not EdgeShell.find_browser() or not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs a browser and the tools")
SHOTS = os.environ.get("JXLGUI_SHOTS_EVENT")
WORDS = json.loads((ROOT / "gui" / "web" / "strings" / "event.json").read_text("utf-8"))
SIZES = [("en", "dark", (1200, 860)), ("pt", "light", (860, 760)), ("pt", "dark", (1900, 1000))]


@pytest.fixture(scope="module")
def made_library(tmp_path_factory):
    return Library(tmp_path_factory.mktemp("event page"))


@pytest.fixture
def lib(made_library):
    made_library.reset()
    return made_library


@pytest.fixture
def page(lib, tmp_path, request):
    lang, theme, size = getattr(request, "param", ("en", "dark", (1200, 860)))
    data = tmp_path / "data"
    data.mkdir()
    (data / "settings.json").write_text(json.dumps({"toolkit": str(lib.kit), "lang": lang, "theme": theme, "hinted": True}), "utf-8")
    with browser.Session(data=data, size=size, env={"JXLPHOTO_LOG_DIR": str(tmp_path / "logs")}) as s:
        s.lib, s.lang, s.name = lib, lang, f"{lang}_{theme}_{size[0]}"
        s.wait("Today.s && !Today.s.reading && Today.s.presets.length === 3")
        s.js("go('today')")
        yield s
        assert not [x for x in s.log if "400" not in x and "409" not in x], s.log


def shot(s, what):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        s.js("document.querySelector('#td-event')?.scrollIntoView({ block: 'nearest' })")
        s.shot(os.path.join(SHOTS, f"{what}_{s.name}.png"))


def says(page, key, /, **v):
    x = WORDS[key + ".one" if v.get("n") == 1 and key + ".one" in WORDS else key][page.lang]
    for k, a in v.items():
        x = x.replace("{" + k + "}", str(a))
    return x


def text(s, css="#td-event"):
    return s.js(f"document.querySelector({json.dumps(css)})?.innerText || ''")


def click(s, css):
    s.js(f"document.querySelector({json.dumps(css)}).click()")


def look(s, whole=False):
    was = s.js("Events.s.id")
    s.js(f"Today.look({json.dumps(STEPS)})()" if whole else "Quick.start()")
    s.wait("Quick.on || Today.s.busy")
    s.wait("!Quick.on && !Today.s.busy", 120)
    s.wait(f"!Events.s.on && Events.s.id > {was}", 60)


def fits(s):
    """Nothing of it stands out at the side."""
    assert s.js("(() => { const b = document.querySelector('#td-event'), w = b.getBoundingClientRect(); return [...b.querySelectorAll('*')].filter(e => e.offsetParent && e.getBoundingClientRect().right > w.right + 1).length })()") == 0


@pytest.mark.parametrize("page", SIZES, indirect=True, ids=["en", "pt narrow", "pt wide"])
def test_from_the_question_to_its_end(page, lib):
    s, at = page, lib.rename()
    tone(at / "I_1.tif")
    (at / "I_2.tif").unlink()
    look(s, whole=True)
    s.wait("Events.s.offers.length")
    t = text(s)
    for x in (says(s, "ev.is", a=OLD, b=NEW), says(s, "ev.sub", n=5), says(s, "ev.yes"), says(s, "ev.give"), says(s, "ev.no"), says(s, "ev.no_sub"), says(s, "ev.older"), says(s, "ev.k.masters", n=5), says(s, "ev.k.packed", n=1), says(s, "ev.k.copies", n=5)):
        assert x in t, x
    assert s.js("document.querySelector('[data-lone]').dataset.lone") == "2"
    # Between what the looks say and the cards.
    assert s.js("[...document.querySelector('#td').children].map(e => e.id)") == ["td-top", "td-quick", "td-event", "td-ways", "td-tag", "td-cards", "td-places", "td-foot"]
    fits(s)
    shot(s, "1_question")
    s.js("document.querySelector('#td-event details').open = true")
    assert f"MASTERS: {says(s, 'ev.k.masters', n=5)}, {says(s, 'ev.k.lone', n=1)}" in text(s)
    assert str(lib.m / OLD) in text(s) and str(lib.c / NEW) in text(s)
    fits(s)
    shot(s, "2_details")
    # "Bring up to date" names it as long as nobody has answered.
    s.js("Go.open(Today.s.steps)")
    s.wait("document.querySelector('#td-panel [data-open]')")
    assert says(s, "ev.open", a=OLD, b=NEW, n=5) in text(s, "#td-panel")
    shot(s, "3_before_a_run")
    click(s, "#go-not")
    before = lib.names(lib.m)
    click(s, "[data-give]")
    s.wait("Renamed.job")
    s.wait("document.querySelector('#renamed').open")
    assert says(s, "ev.on_it", a=OLD, b=NEW) in text(s, "#renamed") and lib.names(lib.m) == before
    s.wait("Renamed.job?.phase === 'compare' || !Renamed.job", 60)
    shot(s, "4_work")
    s.wait("Events.s.did && !Renamed.job", 120)
    s.wait("Today.s.busy", 30)
    s.wait("!Today.s.busy && !Events.s.on", 120)
    t = text(s)
    assert says(s, "ev.done", b=NEW) in t and says(s, "ev.aside", n=1) in t and says(s, "ev.went") in t and not s.js("Events.s.offers.length") and not s.js("document.querySelector('#renamed').open")
    assert s.js("Today.s.results.MASTERS.total.todo") == 1
    fits(s)
    shot(s, "5_done")
    click(s, "#ev-close")
    s.wait("!Events.s.did")
    assert s.js("document.querySelector('#td-event').hidden")
    s.js("go('history')")
    t = text(s, "#hs")
    assert says(s, "ev.hist", a=OLD, b=NEW) in t and says(s, "ev.h_done", n=4) in t
    shot(s, "6_history")


@pytest.mark.parametrize("page", [("pt", "light", (1200, 860)), ("en", "dark", (860, 760))], indirect=True, ids=["pt", "en narrow"])
def test_they_are_other_photos_and_back_in_settings(page, lib):
    s = page
    lib.rename()
    lib.rename("2025 Coast", "2026/2025 Coast")
    look(s)
    s.wait("Events.s.offers.length === 2")
    assert says(s, "ev.is_place", a="2025 Coast", b="2026\\2025 Coast") in text(s)
    k = s.js(f"Events.s.offers.find(o => o.a === {json.dumps(OLD)}).k")
    before = lib.names(lib.lib)
    click(s, f"[data-no={k}]")
    s.wait("document.querySelector('#ev-taken')")
    assert says(s, "ev.taken", a=OLD, b=NEW) in text(s) and s.js("Events.s.offers.length") == 1 and lib.names(lib.lib) == before
    shot(s, "7_other_photos")
    look(s)
    assert s.js("Events.s.offers.length") == 1
    s.js("go('settings'); Settings.to('kit')")
    assert f"{OLD} → {NEW}" in text(s, "#event-box") and says(s, "ev.set") in text(s, "#event-box")
    shot(s, "8_settings")
    click(s, "#event-box [data-ask]")
    s.wait("!document.querySelector('#event-box').innerText")
    s.js("go('today')")
    s.wait("Events.s.offers.length === 2 && !document.querySelector('#ev-taken')")


def test_refused_cut_and_finished(page, lib):
    s = page
    lib.rename()
    look(s)
    s.wait("Events.s.offers.length")
    with open(lib.c / OLD / "I_3.jxl", "rb"):
        click(s, "[data-give]")
        s.wait("Events.s.did && !Renamed.job", 120)
    t = text(s)
    assert says(s, "ev.nothing") in t and s.js("document.querySelector('#ev-did').dataset.why") == "in_use" and "is open in another program" in t
    assert s.js("document.querySelector('[data-give]').disabled") is False
    shot(s, "9_in_use")
    cut(lib.kit, "                done.append((s, a, b))\n")
    try:
        click(s, "[data-give]")
        s.wait("Events.s.did?.why === 'ended' && !Renamed.job", 120)
    finally:
        cut(lib.kit, "")
    s.wait("Events.s.offers[0]?.unfinished && !Quick.on", 120)
    t = text(s)
    assert says(s, "ev.half", b=NEW) in t and says(s, "ev.finish") in t and says(s, "ev.why.ended") in t and not s.js("document.querySelectorAll('[data-no]').length")
    shot(s, "10_not_finished")
    click(s, "[data-give]")
    s.wait("Events.s.did?.done && !Renamed.job", 120)
    s.wait("Quick.on", 30)
    s.wait("!Quick.on && !Events.s.on", 60)
    assert not s.js("Events.s.offers.length") and lib.sync() == 0


def test_a_run_without_a_look(page, lib):
    """Somebody opens the window and wants to begin at once."""
    s = page
    lib.rename()
    s.js("Go.open(Today.s.steps)")
    s.wait("document.querySelector('#td-panel [data-open]')", 60)
    assert says(s, "ev.open", a=OLD, b=NEW, n=6) in text(s, "#td-panel") and says(s, "ev.is", a=OLD, b=NEW) in text(s) and s.js("Events.s.id") == 1


def test_the_window_was_open_all_the_time(page, lib):
    """It has looked; the event gets its new name in Explorer; then a run is to begin. "Start" waits, "Not now" does not."""
    s = page
    s.js(f"Today.look({json.dumps(STEPS)})()")
    s.wait("Today.s.busy")
    s.wait("!Today.s.busy && !Events.s.on", 120)
    assert not s.js("Events.s.offers.length")
    lib.rename()
    slow = "        pairs, unfinished = [], []\n"
    cut(lib.kit, slow, "time.sleep(8)")
    try:
        s.js("Go.open(Today.s.steps)")
        s.wait("document.querySelector('#go-start')")
        for _ in range(12):                                  # also when the first instant, in which the button sleeps, is over
            assert s.js("document.querySelector('#go-start').disabled && !!document.querySelector('#ev-on') && !document.querySelector('#go-not').disabled")
            time.sleep(.15)
        assert says(s, "ev.looking") in text(s, "#td-panel")
        shot(s, "15_start_waits")
        click(s, "#go-not")
        assert not s.js("!!document.querySelector('#go-start')")
    finally:
        cut(lib.kit, "")
    s.js("Go.open(Today.s.steps)")
    s.wait("document.querySelector('#go-start') && !document.querySelector('#go-start').disabled", 60)
    assert says(s, "ev.open", a=OLD, b=NEW, n=6) in text(s, "#td-panel") and not s.js("!!document.querySelector('#ev-on')")
    # Answered, and opened once more: it is asked again, and there is nothing any more.
    click(s, "#go-not")
    click(s, "[data-give]")
    s.wait("Events.s.did?.done && !Renamed.job", 120)
    s.wait("Today.s.busy", 30)
    s.wait("!Today.s.busy && !Events.s.on", 120)
    s.js("Go.open(Today.s.steps)")
    s.wait("!Events.waits && !document.querySelector('#go-start')?.disabled", 60)
    assert not s.js("document.querySelectorAll('[data-open]').length")


REC = """window.rec = []; setInterval(() => { const b = document.querySelector('#go-start'), x = [!!b && !b.disabled, Events.s.offers.length > 0]; if (JSON.stringify(x) !== JSON.stringify(rec.at(-1)?.slice(1))) rec.push([performance.now(), ...x]); }, 4)"""


@pytest.mark.parametrize("page", [("en", "dark", (1200, 860)), ("pt", "dark", (860, 780))], indirect=True, ids=["en", "pt narrow"])
def test_start_does_not_wait_for_ever(page, lib):
    """A look that never ends, a name that comes late, and one that is given while the question is open."""
    s = page
    s.js(f"Today.look({json.dumps(STEPS)})()")
    s.wait("Today.s.busy")
    s.wait("!Today.s.busy && !Events.s.on", 120)
    assert s.js("Events.LIMIT") == 20000
    s.js(REC)
    slow = "        pairs, unfinished = [], []\n"
    lib.rename()
    cut(lib.kit, slow, "time.sleep(600)")
    s.js("Events.LIMIT = 3000; Go.open(Today.s.steps)")
    s.wait("document.querySelector('#go-start') && !document.querySelector('#go-start').disabled", 20)
    assert says(s, "ev.late") in text(s, "#td-panel") and says(s, "ev.looking") not in text(s, "#td-panel")
    shot(s, "17_late")
    # Its name comes all the same: "Start" sleeps for an instant, so that a click on its way does not begin the run.
    click(s, "#go-not")
    cut(lib.kit, slow, "time.sleep(6)")
    s.js("rec.length = 0; Go.open(Today.s.steps)")
    s.wait("Events.s.offers.length", 60)
    s.wait("document.querySelector('#go-start') && !document.querySelector('#go-start').disabled", 20)
    rec = s.js("rec")
    came = next(r[0] for r in rec if r[2])
    on = [r for r in rec if r[1] and r[0] >= came]
    assert on[0][0] - came > 800 and any(r[1] and not r[2] for r in rec), rec
    cut(lib.kit, "")
    # The question stands open, and the event gets one more name in Explorer: coming back to the window asks again.
    os.rename(lib.s / NEW, lib.s / "2025 Third")
    s.js("Events.LIMIT = 20000; window.dispatchEvent(new Event('focus'))")
    assert s.js("document.querySelector('#go-start').disabled")
    s.wait("Events.s.offers[0]?.b === '2025 Third' && !document.querySelector('#go-start').disabled", 60)
    assert says(s, "ev.open", a=OLD, b="2025 Third", n=6) in text(s, "#td-panel")
    # The question has long been open, and a look begins by itself, as after an answer given beside it: it has its own time.
    cut(lib.kit, slow, "time.sleep(4)")
    s.js("Events.since = Date.now() - 60000; post('event', { do: 'look' }); 0")
    s.wait("Events.s.on", 20)
    assert s.js("document.querySelector('#go-start').disabled") and says(s, "ev.late") not in text(s, "#td-panel")
    s.wait("!Events.s.on && !document.querySelector('#go-start').disabled", 60)


def test_packed_jpegs_of_a_folder_that_is_away(page, lib):
    s = page
    for n in range(2):
        h._jpg(lib.lib / "Second" / OLD / f"Z_{n}.jpg", 71 + n)
    for n in range(4):
        h._jpg(lib.s / OLD / f"p_{n}.jpg", 170 + n)
    second = kept("jpeg", "transcode_lossless", lib.lib / "Second", lib.p)
    lib.presets(SECOND=second)
    h.convert(lib.kit, lib.home, "PACKED", "SECOND")
    os.rename(lib.lib / "Second", lib.home / "drawer")
    try:
        lib.rename()
        s.js("refresh()")
        s.wait("Today.s.presets.length === 4 && !Today.s.reading")
        look(s)
        s.wait("Events.s.offers.length")
        assert says(s, "ev.lone_away", c=lib.lib / "Second", x="SECOND") in text(s)
        shot(s, "16_away")
    finally:
        shutil.rmtree(lib.home / "drawer")


def test_only_notes_are_missing(page, lib):
    """Somebody gave both the same new name by hand: no fault, and one press."""
    s = page
    lib.rename()
    for d in (lib.m, lib.p, lib.c):
        os.rename(d / OLD, d / NEW)
    look(s)
    s.wait("Events.s.offers.length")
    assert says(s, "ev.left", b=NEW) in text(s) and says(s, "ev.left_sub") in text(s)
    shot(s, "11_notes")
    click(s, "[data-give]")
    s.wait("Events.s.did?.done && !Renamed.job", 120)
    assert s.js("Events.s.did.notes") == {"mended": 10}


@pytest.mark.parametrize("page", [("pt", "dark", (1200, 860))], indirect=True)
def test_what_can_not_be_offered(page, lib):
    s = page
    at = lib.rename()
    (lib.p / NEW).mkdir()
    h._jpg(lib.p / NEW / "x.jpg", 3)
    look(s)
    s.wait("Events.s.not.length")
    t = text(s)
    assert says(s, "ev.maybe", a=OLD, b=NEW) in t and says(s, "ev.why.new_exists", s="PACKED", c=lib.p / NEW, d=lib.p) in t and not s.js("document.querySelectorAll('[data-give]').length")
    shot(s, "12_no_offer")
    from gui import memory
    r = memory.of_event({"at": 1, "spent": 1, "done": False, "why": "new_exists", "a": OLD, "b": NEW, "path": str(lib.p / NEW), "s": "PACKED", "d": str(lib.p)}, "")
    assert says(s, "ev.why.new_exists", s="PACKED", c=lib.p / NEW, d=lib.p) in s.js(f"Events.past.result({json.dumps(r)})")
    # A run that begins now names it, in one line.
    s.js("Go.open(Today.s.steps)")
    s.wait("document.querySelector('#ev-open-not')")
    assert says(s, "ev.open_not", x=f"“{OLD}” → “{NEW}”") in text(s, "#td-panel")
    shot(s, "14_before_a_run_no_offer")
    s.wait("!Events.waits", 60)
    click(s, "#go-not")
    click(s, "[data-hide]")                                  # both folders stay for good, and so would this line
    s.wait("Events.s.no.length === 1 && !Events.s.not.length")
    assert s.js("document.querySelector('#td-event').hidden")
    # Every reason has its sentence, and what nobody can do anything about stands behind "Details".
    s.js(f"""Events.set({{ ...Events.s, not: ["name_too_long", "originals_aside", "too_few", "shared_output", "away", "other_photo", "own", "reads", "other", "cloud", "unread"].map((why, n) => ({{ k: "p" + n, a: {json.dumps(OLD)}, b: {json.dumps(NEW)}, why: ["own", "reads", "other"].includes(why) ? "other_line" : why, line: why, c: {json.dumps(str(at / "I_1.tif"))}, s: "MASTERS", names: ["own", "reads"].includes(why) ? ["LIST"] : why === "shared_output" ? ["MASTERS", "PACKED"] : [], folders: ["too_few", "shared_output", "other"].includes(why) ? [{json.dumps(str(lib.m / OLD))}] : [] }})).concat([{{ why: "many", c: "D:\\\\x", s: "", names: [] }}]),
        rev: 1e9, rest: ["not_proven", "two", "inside", "no_record"].map(why => ({{ a: "A", b: "B", why, c: "D:\\\\x", s: "", names: [] }})) }})""")
    t = text(s)
    assert not __import__("re").search(r"(^|[ .])0( |$|[A-Z])", t.replace("2025", ""), __import__("re").M), t       # (a length that is none is no word)
    assert "{" not in t and "ev." not in t and says(s, "ev.why.too_few") in t and says(s, "ev.why.other_line.own", x="LIST") in t and says(s, "ev.why.other_line.reads", x="LIST") in t and says(s, "ev.why.other_line.other", c=at / "I_1.tif") in t and says(s, "ev.why.two") not in t
    fits(s)
    shot(s, "13_reasons")
    # Also one whose reason stands only behind "Details" is named before a run.
    assert s.js("(Events.s = { ...Events.s, not: [], rest: Events.s.rest.slice(0, 1) }, Events.asked().filter(Boolean).map(e => e.textContent).join(' '))").count("“A” → “B”") == 1
    s.js("Events.s = { ...Events.s, rest: ['two'].map(why => ({ a: 'A', b: 'B', why, c: '', s: '', names: [] })) }; Today.render(); document.querySelector('[data-line=rest]').open = true")
    assert says(s, "ev.why.two") in text(s)

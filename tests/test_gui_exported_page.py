"""JPEGs that were exported again, on the page (web/exported.js), in a headless browser: the line in Sync,
the comparison, the question with its numbers, a yes, what came of it, and the way there and back. The library
is that of test_gui_exported.py, the scripts are the real ones."""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import paths  # noqa: E402
from gui.dev import drive as browser  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402
from gui_exported_helper import AGAIN, STEP, Made, x  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != "nt" or not EdgeShell.find_browser() or not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs a browser and the tools")
SHOTS = os.environ.get("JXLGUI_SHOTS_EXPORTED")
WORDS = json.loads((ROOT / "gui" / "web" / "strings" / "exported.json").read_text("utf-8"))
SIZES = [("en", "dark", (1440, 900)), ("pt", "light", (860, 760)), ("pt", "dark", (1440, 900)), ("en", "light", (860, 760))]


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    return Made(tmp_path_factory.mktemp("exported page"))


@pytest.fixture
def page(made, request):
    lang, theme, size = getattr(request, "param", SIZES[0])
    made.reset()
    data = made.tmp / "data"
    f = data / "settings.json"
    f.write_text(json.dumps({**(json.loads(f.read_text("utf-8")) if f.exists() else {}), "lang": lang, "theme": theme, "hinted": True}), "utf-8")
    made.export(*range(AGAIN))
    x._jpg(made.jpg(12), 77, days=0, when="2024:06:01 10:00:00")
    with browser.Session(data=data, size=size, env={k: v for k, v in made.env().items() if k != "JXLGUI_DATA"}) as s:
        s.made, s.lang, s.name = made, lang, f"{lang}_{theme}_{size[0]}"
        s.wait("Today.s && !Today.s.reading && Today.s.presets.length === 1")
        s.js("go('today')")
        yield s
        assert not [e for e in s.log if "400" not in e and "409" not in e], s.log
    made.whole()


def shot(s, what):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        s.shot(os.path.join(SHOTS, f"{what}_{s.name}.png"))


def says(s, key, **v):
    w = WORDS[key + ".one" if v.get("n") == 1 and key + ".one" in WORDS else key][s.lang]
    for k, a in v.items():
        w = w.replace("{" + k + "}", str(a))
    return w


def box(s):
    return s.js("document.querySelector('#renamed').open ? document.querySelector('#renamed').innerText : ''")


def click(s, css):
    s.js(f"document.querySelector({json.dumps(css)}).click()")


def look(s, press=True):
    """See what is new; press False: the look that follows a yes by itself. A new one, not the one that is there."""
    r = f"Today.s.results[{json.dumps(STEP)}]"
    at = s.js(f"{r}?.at || 0") if press else s.at
    if press:
        s.js(f"Today.look([{json.dumps(STEP)}])()")
    s.wait(f"!Today.s.busy && {r} && {r}.at > {at} && !{r}.ran && !Events.s.on", 180)
    s.at = s.js(f"{r}.at")


def wide(s):
    """Nothing is cut off at the side, in the page or in the box."""
    return s.js("[document.documentElement, document.querySelector('#renamed'), document.querySelector('#td-panel .scroll')].every(e => !e || !e.offsetWidth || e.scrollWidth <= e.clientWidth + 1)")


@pytest.mark.parametrize("page", SIZES, indirect=True, ids=lambda p: "_".join(map(str, (p[0], p[1], p[2][0]))))
def test_from_the_line_in_sync_to_its_end(page):
    s = page
    look(s)
    s.wait("document.querySelector('#td-exported #exp-ask:not([disabled])')")
    said = s.js("document.querySelector('#td-exported').innerText")
    assert says(s, "exp.card", n=13) in said and says(s, "exp.short", n=13) in s.js("document.querySelector('#td-cards').innerText")
    assert WORDS["why.exported"][s.lang] in s.js("document.querySelector('#td-panel').textContent") and wide(s)
    s.js("document.querySelector('#td-exported').scrollIntoView({ block: 'center' })")
    shot(s, "1_sync")
    before = s.made.snap()
    click(s, "#exp-ask")
    s.wait("Renamed.s.end", 180)
    said = box(s)
    place = str(s.made.aside)
    for k, v in (("exp.title", {"n": AGAIN}), ("exp.backup", {"a": place}), ("exp.data", {}), ("exp.stay", {"n": 1}), ("exp.yes", {})):
        assert says(s, k, **v) in said, (k, said)
    assert s.made.snap() == before and wide(s)
    s.js("document.querySelector('#exp-stay').open = true")
    assert "I_12.jpg" in box(s)
    shot(s, "2_question")
    click(s, "#rn-close")                                                     # "Not now"
    s.wait("!Renamed.s.end && !Renamed.sent")
    assert not box(s) and s.made.snap() == before
    click(s, "#exp-ask")
    s.wait("Renamed.s.end", 180)
    # Something changes while the question is open: it comes again, and says so.
    s.made.export(13)
    click(s, "#exp-yes")
    s.wait("Renamed.s.end?.anew", 180)
    assert says(s, "exp.anew") in box(s) and says(s, "exp.title", n=AGAIN + 1) in box(s) and not s.made.aside.exists()
    shot(s, "3_again")
    click(s, "#exp-yes")
    s.wait("Renamed.job?.writes && Renamed.job.sum", 120)
    shot(s, "4_work")
    s.wait("Renamed.s.end?.step === 'done'", 240)
    said = box(s)
    assert says(s, "exp.done", n=AGAIN + 1) in said and says(s, "exp.backup", a="") in said and "I_12.jpg" in s.js("document.querySelector('#exp-stay').textContent") and wide(s)
    shot(s, "5_end")
    look(s, press=False)
    click(s, "#rn-close")
    s.wait("!Renamed.s.end && !Renamed.sent")
    assert says(s, "exp.card", n=1) in s.js("document.querySelector('#td-exported').innerText")       # the other photo of that name
    s.js("go('history')")

    shot(s, "6_history")


@pytest.mark.parametrize("page", SIZES[:2], indirect=True, ids=["en", "pt narrow"])
def test_what_else_is_made_and_an_event_that_waits_for_its_answer(page):
    """Only a new date, no JXL there: both said before the yes, and at the end. With a new name open there is no yes."""
    s = page
    s.made.reset_photos()
    s.made.export(0, 2)
    os.utime(s.made.jpg(4))
    x._jpg(s.made.src / "Day 3" / "new.jpg", 60, days=0)
    look(s)
    (s.made.src / "Day 2").rename(s.made.src / "Trip")
    click(s, "#exp-ask")
    s.wait("Renamed.s.end", 180)
    assert says(s, "exp.event", a="Day 2", b="Trip") in box(s) and not s.js("document.querySelector('#exp-yes')") and wide(s)
    shot(s, "8_event")
    click(s, "#rn-close")
    s.wait("!Renamed.s.end && !Renamed.sent && Events.s.offers.length === 1")
    (s.made.src / "Trip").rename(s.made.src / "Day 2")
    click(s, "#exp-ask")
    s.wait("Renamed.s.end", 180)
    said = box(s)
    assert says(s, "exp.same", n=1) in said and says(s, "exp.new", n=1) in said and says(s, "exp.title", n=2) in said and wide(s)
    shot(s, "9_what_else")
    click(s, "#exp-yes")
    s.wait("Renamed.s.end?.step === 'done'", 240)
    said = box(s)
    assert says(s, "exp.done", n=2) in said and says(s, "exp.same_done", n=1) in said and says(s, "exp.new_done", n=1) in said
    look(s, press=False)
    assert not s.js("document.querySelector('#td-exported')")


def test_none_can_be_made_again(page):
    s = page
    for n in range(AGAIN):
        x._jpg(s.made.jpg(n), 90 + n, days=0, when="2024:06:01 10:00:00")
    look(s)
    click(s, "#exp-ask")
    s.wait("Renamed.s.end", 180)
    assert says(s, "exp.none") in box(s) and says(s, "exp.stay", n=13) in box(s) and not s.js("document.querySelector('#exp-yes')")
    click(s, "#rn-close")
    s.wait("!Renamed.s.end")


def test_the_line_in_free_up_space(page):
    s = page
    s.js("Aside.set({ ...Aside.s, seq: 1e9, folders: [], offers: [], kit: { folder: 'x', why: '' }, older: { n: 10, size: 64e6 } }); go('aside')")
    s.wait("document.querySelector('#as-older') || Aside.s.seq < 1e9", 20)
    s.js("Aside.s.older = { n: 10, size: 64e6 }; Aside.render()")
    assert says(s, "exp.aside", n=10, a="").split("(")[0] in s.js("document.querySelector('#as-older').innerText")
    shot(s, "7_aside")

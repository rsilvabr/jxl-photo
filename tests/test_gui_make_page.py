"""The page of a routine made in the window (gui/web/make.js, see.js): what
somebody new sees, that no word of the scripts is said to them, and the ways in."""
import json
import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import make, parts  # noqa: E402
from gui.dev import drive  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402
from test_gui_lines import AT, STATES, public  # noqa: E402
from test_gui_quick import an_answer  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows")
BANNED = r"preset|\blists?\b|\blistas?\b|manifest|\betapas?\b|\bsteps?\b|\.bat\b|today_steps|\.csv\b"
LANGS = pytest.mark.parametrize("lang", ["en", "pt"])
NAMES = {"Travel - JXL masters": ("archive_tiff", "tiff", "E:\\Photos\\Travel"), "Travel - JPEGs as JXL": ("archive_jpeg", "jpeg", "E:\\Photos\\Travel"),
         "Travel - Smaller copies": ("derive_jxl", "jxl", "E:\\Photos\\Travel - JXL masters")}
M, J, C = NAMES


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    if not EdgeShell.find_browser():
        pytest.skip("needs a browser")
    with drive.Session([], data=tmp_path_factory.mktemp("page") / "data", size=(1440, 1000)) as s:
        s.wait("App.about", 120)                     # (what the scripts say of themselves comes seconds later, and the page then asks something by itself: it would stand in `sent`)
        s.js("App.state.settings.hinted = true; window.wasToday = Today.s; window.wasMake = Make.s; window.sent = []; window.realPost = post; window.answers = {};"
             "post = async (p, b = {}) => { sent.push([p, b]); const a = answers[p]; if (a?.error) { const x = new Error(a.error); x.key = a.error; x.detail = a.detail || ''; throw x; } return a || (p === 'make' ? Make.s : ['today', 'lines', 'routine', 'look', 'quick'].includes(p) ? Today.s : {}); }; Events.ask = () => {}")      # (the question before a run asks whether a folder got another name)
        yield s
        s.js("post = realPost; Make.set(wasMake); Today.set(wasToday)")
        assert not [x for x in s.log if "409" not in x and "400" not in x], s.log


def sync(names=NAMES, others=(), results=None, **k):
    """What the server says of routines made here; others: names of presets that were not."""
    rows = {n: [{"src": NAMES[n][2], "dst": f"E:\\Photos\\{n}", "mode": 2, "marker": "", "from": "", "to": "", "size": "", "sharpen": "", "icc": ""}] for n in names}
    rows.update({n: [{"src": "D:\\2024", "dst": "", "mode": 7, "marker": "_EXPORT", "from": "A", "to": "B", "size": "", "sharpen": "", "icc": ""}] for n in others})
    d = public(presets=rows, **k)
    for p in d["presets"]:
        n = p["name"]
        mine = n in NAMES
        p.update(off=0, all_off=False, to_come=True, switches="sum", unseen=[], most=None, swaps={"n": 0, "of": 0, "seen": False}, kept=[], lost=None, fixed="", units={}, may=not mine, here=False, asks="", first="",
                 made={"id": "1", "name": "Travel", "source": "E:\\Photos\\Travel", "task": NAMES[n][0], "output": f"E:\\Photos\\{n}"} if mine else None, list={"name": n + ".csv", "at": AT, "by": "", "path": "E:\\data\\lists\\x.csv"})
        if mine:
            p.update(origin=NAMES[n][1], dest="jxl", how={"archive_jpeg": "transcode_lossless"}.get(NAMES[n][0], ""), distance=0.1 if n == M else 1.0 if n == C else None, after=[M] if n == C else [])
    d.update(own=True, notes_bad=False, his_steps=False, file="", switches={"problem": False, "can": True, "undo": None}, warns=[], folders=[], results=results or {}, steps=list(names), quick={"on": False, "answer": None, "error": None, "news": {}, "took": None, "phase": ""}, took=None)
    if d["routine"]:
        d["routine"].update(off=[], came=[], warns=[], lost=[])
        for s in d["routine"]["steps"]:
            s["first"] = None
    return d


def draft(**k):
    part = lambda n, on, s="new", **m: {"k": n, "on": on, "folder": f"E:\\Photos\\Travel - {n}", "name": f"Travel - {n}", "s": s, **m}
    d = {"source": "E:\\Photos\\Travel", "name": "Travel", "place": "E:\\Photos", "beside": True, "d": 0.1, "before": "masters", "sign": "sum", "ready": True,
         "count": {"scanned": True, "done": True, "capped": False, "unread": 0, "folders": 12, "aside": 0, "tiff": 214, "jpeg": 96, "png": 0, "jxl": 0}, "scans": {"n": 0, "guess": False, "d": None},
         "parts": [part("masters", True), part("pack", True), part("phone", False)]}
    d.update(k)
    return d


NOTHING = {"folder": "", "own": False, "version": "", "problem": "", "presets": [], "steps": [], "results": {}, "folders": [], "routine": None, "busy": False, "reading": False, "error": "", "look": None, "waiting": [],
           "steps_problem": None, "gaps": [], "programs": [], "quick": {"on": False, "answer": None, "error": None, "news": {}, "took": None}, "switches": {"problem": False, "can": False, "undo": None}, "warns": [], "other": None, "cut": None, "took": None,
           "notes_bad": False, "his_steps": False, "file": ""}
FOUND = {"id": "c99", "label": "Travel", "root": "E:\\Photos\\Travel", "is_folder": False, "kinds": {}, "items": [], "folders": 0, "scanned": True, "done": True, "unread": 0, "other": 0, "aside": 0, "capped": False, "turn": 0, "gone": 0, "part": 0}


def show(s, lang="en", d=None, m=None, opened=False):
    m = {"draft": None, "doing": "", "trouble": None, "offer": None, **(m or {})}
    s.js("App.lang = '%s'; sent.length = 0; answers = {}; Go.asked = null; Go.seen = 0; Go.sure.clear(); Quick.closed = 0; Quick.choosing = false; Make.open = %s; Make.sure = 0; Make.s = %s; Today.set(%s); App.screen === 'today' ? Today.render() : go('today'); sent.length = 0"
         % (lang, json.dumps(opened), json.dumps(m), json.dumps(d or NOTHING)))


def said(s):
    """All of Sync's page that can be seen, heard or found with the pointer."""
    return s.js("[$('#today').innerText, ...$$('#today *').flatMap(e => [e.title, e.getAttribute('aria-label'), e.dataset.tip && t(e.dataset.tip), e.getAttribute('aria-valuetext')])].filter(Boolean).join('\\n')")


# --- somebody new -------------------------------------------------------------------------------------------------

@LANGS
def test_three_lines_and_one_button(page, lang):
    show(page, lang)
    assert page.js("[$('#mk-source').className, !$('#mk-go'), $$('#make .line').length]") == ["primary", True, 1]
    show(page, lang, m={"draft": draft()})
    text = said(page)
    assert ("214 TIFFs and 96 JPEGs in 12 folders" if lang == "en" else "214 TIFFs e 96 JPEGs em 12 pastas") in text and page.js("$$('#make .line').length") == 3
    assert ("These folders are new: nothing is replaced." if lang == "en" else "Essas pastas são novas: nada é substituído.") in text
    assert page.js("$('#mk-go').disabled") is False
    page.click("#mk-go")
    assert page.js("sent") == [["make", {"do": "make", "sign": "sum"}]]
    page.js("sent.length = 0; Compare.words()")                                           # (Compare writes its own words into the page by class)
    assert page.js("$('[data-part=masters] .made-from').innerText").startswith("TIFF \u2192 JXL") and page.js("$('#mk-d').offsetWidth > 60")
    page.click("[data-part=phone] .check i")
    page.js("$('#mk-d').value = '0.3'; $('#mk-d').dispatchEvent(new Event('change'))")
    assert page.js("sent") == [["make", {"do": "set", "part": "phone", "on": True}], ["make", {"do": "set", "d": 0.3}]]
    assert page.js("[...$('#mk-d').options].map(o => +o.value)") == [0, 0.05, 0.1, 0.3, 0.5, 0.7, 1, 2]


TOO = {"n": 2, "a": ["TIFF_16bits"], "beside": False}


@LANGS
def test_what_was_made_from_other_photos_there_is_said(page, lang):
    """Before it is made, and in its look; after its run it is no news."""
    en = lang == "en"
    show(page, lang, m={"draft": draft(made=TOO)})
    assert page.js("$('#mk-made').textContent") == ("2 files here were made from other photos of this folder (TIFF_16bits). Convert leaves them out; a routine can't tell and takes them too." if en else
                                                    "2 arquivos daqui foram feitos de outras fotos desta pasta (TIFF_16bits). O Converter os deixa de fora; a rotina não sabe disso e os leva junto.")
    show(page, lang, m={"draft": draft()})
    assert page.js("$('#mk-made')") is None
    r = {"state": "ok", "say": "good", "at": AT, "spent": 3.0, "ran": False, "rows": [], "items": [], "total": {"todo": 5, "over": 0, "same": 0, "err": 0}, "folders": 1, "left_out": [], "changed": False, "log": True, "stale": False, "whole": True}
    for ran in (False, True):
        d = sync([M], results={M: {**r, "ran": ran}})
        d["presets"][0]["too"] = {**TOO, "beside": True, "n": 1}
        show(page, lang, d)
        text = said(page)
        assert (("1 of them was made from another photo of this folder (TIFF_16bits and copies beside the photos). A run would take it too." if en else "1 delas foi feita de outra foto desta pasta (TIFF_16bits e cópias ao lado das fotos). Uma rodada a levaria junto.") in text) is not ran
        assert (("1 of them made from another photo here" if en else "1 delas feita de outra foto daqui") in text) is not ran


@LANGS
@pytest.mark.parametrize("state,says", [({"s": "taken", "a": "x.jpg"}, ("other files already (x.jpg)", "outros arquivos (x.jpg)")), ({"s": "used"}, ("kept up to date already", "mantida em dia")), ({"s": "unread", "a": "no"}, ("can't be read now", "não dá para ler")),
                                        ({"s": "?"}, ("looking into it", "olhando"))])
def test_a_folder_that_will_not_do_is_said_before_the_press(page, lang, state, says):
    d = draft()
    d["parts"][0].update(state)
    show(page, lang, m={"draft": d})
    text = said(page)
    assert says[lang == "pt"] in text and page.js("$('#mk-go').disabled") and not re.search("nothing is replaced|nada é substituído", text)
    d["parts"][0]["on"] = False                                                           # left out, it is nobody's business
    show(page, lang, m={"draft": d})
    assert page.js("$('#mk-go').disabled") is False


@LANGS
@pytest.mark.parametrize("d,en,pt", [(0.05, "The 214 that are there keep distance 0.05.", "Os 214 que já estão lá ficam com a distância 0,05."), (0, "The 214 that are there stay without loss.", "Os 214 que já estão lá continuam sem perdas."),
                                     (None, "The 214 that are there keep the distance they were made with.", "Os 214 que já estão lá ficam com a distância com que foram feitos.")])
def test_what_is_there_keeps_its_distance(page, lang, d, en, pt):
    x = draft(other_d={"n": 214, "d": d})
    x["parts"][0].update(s="filled", n=214)
    show(page, lang, m={"draft": x})
    assert (en if lang == "en" else pt) in said(page) and page.js("$('#mk-go').disabled") is False


@LANGS
def test_what_is_only_so_is_said(page, lang):
    d = draft(d=0.5)
    d["parts"][0].update(s="filled", n=214)
    d["parts"][2]["on"] = True
    show(page, lang, m={"draft": d})
    text, keep = said(page), "Masters to keep" if lang == "en" else "Masters para guardar"
    assert keep not in text and COPY[lang] in text and not re.search("nothing is replaced|nada é substituído", text)
    assert ("from the JXL copies" if lang == "en" else "das cópias em JXL") in text and ("of the TIFFs only" if lang == "en" else "só dos TIFFs") in text
    d = draft(scans={"n": 2, "guess": False, "d": 0}, before="pack", count={**draft()["count"], "png": 3, "tiff": 0, "folders": 1})
    d["parts"][0]["on"], d["parts"][2]["on"] = False, True
    show(page, lang, m={"draft": d})
    text = said(page)
    assert ("2 film scans (TIFF) are kept lossless" if lang == "en" else "2 digitalizações de filme (TIFF) ficam sem perdas") in text
    assert ("from the JPEGs" if lang == "en" else "dos JPEGs, em sRGB") in text and ("96 JPEGs in 1 folder" if lang == "en" else "96 JPEGs em 1 pasta") in text and "3 PNGs" in text
    assert ("export a TIFF again" if lang == "en" else "exportar um TIFF") not in text and ("does not replace its JXL" if lang == "en" else "não troca o JXL dele") in text


@LANGS
def test_every_reason_is_shown_with_its_file(page, lang):
    words = parts.words()
    for w in make.WHY:
        x = {"key": f"make.why.{w}", "what": "E:\\x", "file": "E:\\x" if w == "newer" else "", "said": ""}
        show(page, lang, m={"draft": draft(), "trouble": x})
        assert page.js("$('#mk-trouble p').textContent") == words[f"make.why.{w}"][lang].replace("{a}", "E:\\x") and page.js("!!$('#mk-file')") is (w == "newer")
        show(page, lang, d=sync(), m={"trouble": x})                                      # and above the cards, when it was about one that is there
        assert page.js("!!$('#td-top #mk-trouble')")


# --- no word of the scripts ------------------------------------------------------------------------------------------

def result(say="good", **k):
    total = {"todo": 3, "over": 1, "same": 9, "corrupt": 0, "err": 0}
    return {"state": "ok", "say": say, "total": total, "spent": 90, "said": [], "left_out": [], "folders": 1, "at": AT, "rows": [], "items": [], "ran": False, "whole": True, "changed": False, "stale": False, **k}


THEIRS, UNREAD = {"n": 1, "names": ["Harbour\\b.jxl"], "unread": ""}, {"n": 0, "names": [], "unread": "E:\\Photos\\Travel - JXL masters"}
HALF = [{"id": "3", "name": "Travel", "source": "E:\\Photos\\Travel"}]


def in_the_way(name, x):
    """A look has found somebody's JXL where this one would replace one: the server counts none for it."""
    d = sync(results={n: result(total={"todo": 3, "over": 1 if n == name else 0, "same": 9, "corrupt": 0, "err": 0}) for n in NAMES})
    next(p for p in d["presets"] if p["name"] == name)["theirs"] = x
    return d


def ended_with(x):
    d = in_the_way(M, x)
    d.update(routine=sync(now={}, i=2, word="theirs")["routine"])
    for s, say in zip(d["routine"]["steps"], ("theirs", "good", "held")):
        s["result"].update(say=say, state="ok" if say == "good" else say, **({"theirs": x} if say == "theirs" else {"after": M} if say == "held" else {}))
        if say != "good":
            s["result"]["total"] = None
    return d


def scenes():
    """All that Sync can say of routines made here."""
    yield "never", sync(was={n: [{"s": "never"}] for n in NAMES}), ""
    for k, (s, *_) in STATES.items():
        yield k, sync(was={n: [s] for n in NAMES}), ""
    for say in ("good", "look", "part", "empty", "failed", "refused", "stopped", "cut", "some"):
        for ran in (False, True):
            r = result(say, ran=ran, stale=not ran, left_out=[{"n": 1, "src": "E:\\Photos\\Travel", "state": "source not found"}] if say == "part" else [])
            if say in ("failed", "refused", "cut"):
                r["total"] = None
            yield f"{say} {ran}", sync(results={n: r for n in NAMES}), ""
    for why in ("unread", "list_gone", "list", "empty"):
        d = sync()
        for p in d["presets"]:
            p["why"] = [f"today.why.{why}"]
        yield why, d, ""
    d = sync()
    for p in d["presets"]:
        p.update(off=1, all_off=True, to_come=False)
        p["lines"][0]["off"] = True
    yield "off", d, "Go.open(Today.s.steps)"
    for k in ("folders", "disk", "gone", "settings", "tools", "programs", "release", "scripts", "other", "distance"):
        d = sync(results={n: result() for n in NAMES})
        for p in d["presets"]:
            p.update(changes=[{"k": k, "a": "a", "b": "b"}], again=True)
        yield "changed " + k, d, "Go.open(Today.s.steps)"
    for k, v in (("never", {"counted": None}), ("uncounted", {"uncounted": True}), ("unseen", {"unseen": ["E:\\Photos\\Travel"]}), ("ready", {}), ("most", {"most": {"n": 40, "of": 60}}), ("by", {"most": {"n": 40, "of": 60, "by": M}})):
        d = sync(results={n: result(total={"todo": 60, "over": 40, "same": 9, "corrupt": 0, "err": 0}, new_recipe=k == "most") for n in NAMES})
        for p in d["presets"]:
            p.update(v)
        yield "question " + k, d, "Go.open(Today.s.steps)"
    for state in ({"s": "check", "a": 1, "n": 9}, {"s": "work", "kind": "made", "a": 1, "n": 9}, {"s": "wait"}):
        for dry in (False, True):
            for i in (0, 2):
                d = sync(now={n: [state] for n in NAMES}, i=i, dry=dry)
                d["routine"]["bar"].update(row=1, rows=1, check=state["s"] == "check")
                yield f"at work {state['s']} {dry} {i}", d, ""
                d["routine"]["bar"].update(left=4)
                yield f"soon {i}", d, ""
    for word in ("good", "some", "look", "part", "refused", "cut", "stopped", "over", "off"):
        d = sync(now={}, i=2, word=word)
        for s in d["routine"]["steps"]:
            s["result"].update(say={"over": "good"}.get(word, word), state={"off": "off", "cut": "cut", "stopped": "stopped"}.get(word, "ok"), left_out=[{"n": 1, "src": "E:\\x", "state": "killed"}] if word == "part" else [])
        d["routine"]["whole"], d["routine"]["others"] = word != "good", [C] if word == "good" else []
        yield "end " + word, d, ""

    for n, x in enumerate((THEIRS, {**THEIRS, "n": 9}, UNREAD)):
        yield f"not ours {n}", in_the_way(M, x), "Go.open(Today.s.steps)"
        yield f"end, not ours {n}", ended_with(x), ""
    yield "half", {**sync(), "half": HALF}, ""

    text = (ROOT / "gui" / "routine.py").read_text("utf-8")
    for key in sorted(set(re.findall(r'over\("(over\.[a-z_]+)"', text)) - {"over.first", "over.tag", "over.kit", "over.no_rows"}):
        d = sync(now={}, i=0, word="over")
        what = {"over.changed": [{"k": "folders"}], "over.unseen": ["E:\\x"], "over.most": 12}.get(key, "E:\\x")
        d["routine"].update(over={"key": key, "step": M, "what": what, "why": "today.why.list_gone"})
        yield key, d, ""
    q = {"on": False, "error": None, "news": {}, "took": 9, "phase": ""}
    yield "quick", {**sync(), "quick": {**q, "answer": an_answer({"name": M, "new": 2, "again": 1}, {"name": J}, {"name": C, "after": M}, steps=[M, C])}}, ""
    for why in ("added", "seen", "ran", "before", "changed", "away", "menu", "removed", "new", "deleted"):
        past = [{"why": why, "n": 1, "a": M}]
        yield "quick, past " + why, {**sync(), "quick": {**q, "answer": an_answer({"name": M, "past": past, "all": True}, {"name": J, "past": past}, {"name": C, "full": [1]}, says="past")}}, ""


@LANGS
def test_no_word_of_the_scripts_for_somebody_who_never_had_any(page, lang):
    seen, bad = 0, []
    for name, d, then in scenes():
        show(page, lang, d=d)
        assert page.js("App.made") is True
        for js in (then, "Quick.choosing = true; Today.render()"):
            if js:
                page.js(js)
            text = said(page).replace(parts.words()["ls.from_sync"][lang], "")               # (the way to the page of the folder lists, by that page's own name)
            seen += 1
            bad += [(name, m[0], line[:160]) for line in text.splitlines() for m in [re.search(BANNED, line, re.I)] if m]
    assert seen > 100 and not bad, bad[:12]


NOT_SAID = {                                         # words with "preset", "list" or "step" that nobody meets who only has routines made here
    r"steps\..*|ask\..*|first\..*|today\.(list_first|list_by|asks.*|tag)|go\.tag|diff\.program|over\.tag|qk\.(writes|old_list)": "a steps file or a program of the user's",
    r"tk\..*|today\.(none|from|from_own|one_folder|list|why\.(name|deletes|moves|in_place))": "a folder or presets of the user's own",
    r"sw\.(fixed.*|to_come|kept\.one)|ln\.list_by|end\.gaps|gap\..*|fo\..*": "a list with many lines",
    r"mk\.(presets.*|menu|notes_bad_sub)": "about presets of the menu"}


def test_every_word_of_the_scripts_has_another_one_for_them():
    words = parts.words()
    sync_ = json.loads((ROOT / "gui" / "web" / "strings" / "sync.json").read_text("utf-8"))
    left = [k for k, w in sync_.items() if re.search(BANNED, w["en"] + " " + w["pt"], re.I) and not k.endswith(".plain") and ".plain." not in k
            and (k[:-4] + ".plain.one" if k.endswith(".one") else k + ".plain") not in words and not any(re.fullmatch(x, k) for x in NOT_SAID)]
    assert not left, left
    own = [k for k, w in words.items() if ".plain" in k and re.search(BANNED, w["en"] + " " + w["pt"], re.I)]
    assert not own, own
    assert not [k for k in words if ".plain" in k and k.replace(".plain", "") not in words]


# --- beside presets of the user's own -------------------------------------------------------------------------------------

@LANGS
def test_beside_the_users_own_presets_all_is_called_by_its_name(page, lang):
    d = sync(others=["NIGHT"])
    show(page, lang, d=d)
    assert page.js("App.made") is False
    page.js("Today.pick = 'NIGHT'; Today.render()")
    assert ("comes from JXL Photo's menu" if lang == "en" else "vem do menu do JXL Photo") in said(page)
    page.click("#mk-allow .link")
    assert page.js("sent") == [["make", {"do": "allow", "name": "NIGHT"}]]
    page.js("sent.length = 0; Today.pick = '%s'; Today.render()" % C)
    assert page.js("!$('#mk-allow') && $('#go-one').textContent") == ("Bring only Travel up to date" if lang == "en" else "Pôr só Travel em dia")
    page.click("#go-one")
    assert page.js("Go.asked") == [M, J, C]                                               # all of it goes together
    page.js("Go.asked = null; Today.render()")
    page.click("#mk-forget")
    assert page.js("sent") == [] and "Travel" in page.js("$('#mk-forget').textContent")   # asked first
    page.click("#mk-forget")
    assert page.js("sent") == [["make", {"do": "forget", "id": "1"}]]


@LANGS
def test_a_copy_that_was_not_made_is_named(page, lang):
    d = sync(now={}, i=2, word="left")
    for s in d["routine"]["steps"]:
        s["result"].update(say="good")
    d["routine"]["steps"][2]["result"].update(say="left", noted=["misty shore.jxl"], rule=1)
    d["results"] = {C: result("left", ran=True, noted=["misty shore.jxl"], rule=1)}
    show(page, lang, d=d)
    text = page.js("$('#ended').innerText")
    assert ("but for 1 photo that got no copy" if lang == "en" else "fora 1 foto que ficou sem cópia") in text and "misty shore.jxl" in text and page.js("!$('#ended h2 .tick') && !$('#ended .steps li:last-child .tick')")
    page.js("Go.seen = Go.r.at; Today.render()")
    card = page.js("$('[data-card=\"%s\"]').innerText" % C)
    assert ("gives 1 photo no copy" if lang == "en" else "1 foto fica sem cópia") in card and not page.js("$('[data-card=\"%s\"] .tick')" % C)


@LANGS
def test_jxls_made_again_from_undated_photos_are_said_without_alarm(page, lang):
    """The number of the scripts' own line (summary.py: unproven): at the end of a run, and on the step's panel."""
    d = sync(now={}, i=2, word="good")
    for s, n in zip(d["routine"]["steps"], (1, 12, 0)):
        s["result"].update(say="good", unproven=n)
    d["results"] = {M: result("good", ran=True, unproven=1), J: result("good", ran=False, unproven=12), C: result("good", ran=True)}
    show(page, lang, d=d)
    text = page.js("$('#ended').innerText")
    one, many = ("1 JXL was made again", "12 JXLs were made again") if lang == "en" else ("1 JXL foi refeito", "12 JXLs foram refeitos")
    assert one in text and many in text and text.count("made again from" if lang == "en" else "a partir de") == 2
    assert page.js("$$('#ended h2 .tick').length") == 1 and page.js("$$('#ended .steps li.bad').length") == 0
    page.js("Go.seen = Go.r.at; Today.render()")
    for name, want in ((M, True), (J, False), (C, False)):                                # a look only says what would be: not this
        page.js(f"Today.pick = {json.dumps(name)}; Today.render()")
        assert ((one if name == M else many) in page.js("$('#td-panel').innerText")) == want, name


SKIPPED = {
    "moved": ({"skip_moved": 8950, "skip_same": 12}, "8,950 photos were skipped: their files are there, made when the folder had another name (compared: 12, the same). Nothing to do.",
              "8.950 fotos foram puladas: os arquivos delas estão lá, feitos quando a pasta tinha outro nome (comparadas: 12, as mesmas). Nada a fazer."),
    "moved, one": ({"skip_moved": 1, "skip_same": 1}, "1 photo was skipped: its file is there", "1 foto foi pulada: o arquivo dela está lá"),
    "not compared": ({"skip_moved": 40}, "They could not be compared, so look whether they are the same photos.", "Não deu para comparar, então veja se são as mesmas fotos."),
    "one row of two": ({"skip_moved": 52, "skip_same": 12, "skip_untold": 40}, "12 photos were skipped: their files are there, made when the folder had another name (compared: 12, the same). Nothing to do.",
                       "40 fotos foram puladas: os arquivos com o nome delas dizem que foram feitos em outra pasta."),
    "neither": ({"skip_moved": 40, "skip_untold": 40}, "40 photos were skipped: the files with their names say", "40 fotos foram puladas: os arquivos com o nome delas dizem"),
    "by name": ({"skip_name": 3}, "3 photos were skipped by name alone", "3 fotos foram puladas só pelo nome"),
    "unread": ({"skip_unread": 1}, "1 photo was skipped, but what the file there says", "1 foto foi pulada, mas não deu para ler o que o arquivo que está lá diz"),
}


@LANGS
@pytest.mark.parametrize("how", SKIPPED)
def test_what_was_skipped_without_its_name_is_said_without_alarm(page, lang, how):
    """At the end of a run, on the step's panel (a look skips the same), and in the history."""
    n, en, pt = SKIPPED[how]
    d = sync(now={}, i=2, word="good")
    d["routine"]["steps"][0]["result"].update(say="good", **n)
    d["results"] = {M: result("good", ran=True, **n), J: result("good", ran=False, **n), C: result("good", ran=True)}
    show(page, lang, d=d)
    want = en if lang == "en" else pt
    assert page.js("$('#ended').innerText").count(want) == 1
    assert page.js("$$('#ended h2 .tick').length") == 1 and page.js("$$('#ended .steps li.bad').length") == 0
    page.js("Go.seen = Go.r.at; Today.render()")
    for name, there in ((M, True), (J, True), (C, False)):
        page.js(f"Today.pick = {json.dumps(name)}; Today.render()")
        assert (want in page.js("$('#td-panel').innerText")) == there, name
    run_ = {**result("good", ran=True, **n), "kind": "run", "task": M}
    said = page.js(f"History.result({json.dumps(run_)})")
    assert want in said and not said.rstrip().endswith(",") and ", ," not in said


def test_a_new_name_is_offered_once_for_both_sentences(page):
    """Some rows were compared, some could not be: the link writes the new name into all of them."""
    r = {"skip_moved": 52, "skip_same": 12, "skip_untold": 40, "at": 1}
    for more, lines in ((r, 2), ({**r, "skip_untold": 0}, 1), ({"skip_moved": 40, "at": 1}, 1)):
        got = page.js(f"(s => {{ const was = Renamed.sync; Renamed.sync = () => el('button', {{ class: 'rn' }}); const b = el('div', {{}}, Go.counted({json.dumps(more)}, 'M').map(x => el('p', {{}}, x))); Renamed.sync = was; return [b.children.length, b.querySelectorAll('.rn').length, !!b.lastChild.querySelector('.rn')]; }})()")
        assert got == [lines, 1, True], more


@LANGS
def test_the_first_question_promises_no_replacing(page, lang):
    """Nothing lies in the new folders, so nothing there can be replaced, whatever the masters bring to the copies."""
    n = {"todo": 214, "over": 0, "same": 0, "corrupt": 0, "err": 0}
    d = sync(results={M: result(total=n), J: result(total=n), C: result("empty", total={**n, "todo": 0})})
    show(page, lang, d=d)
    page.js("Go.open(Today.s.steps)")
    none = "No JXL that exists is replaced" if lang == "en" else "Nenhum JXL que já existe é trocado"
    assert page.js("$('#go-replaces').textContent").startswith(none) and page.js("$$('#td-panel .note.mine').length") == 0
    d["results"][C] = result(total={**n, "same": 5, "todo": 0})                           # once there are copies, the next masters may replace some
    show(page, lang, d=d)
    page.js("Go.open(Today.s.steps)")
    assert not page.js("$('#go-replaces').textContent").startswith(none)


@LANGS
def test_a_preset_that_keeps_the_older_ones_apart_is_not_said_to_replace_them(page, lang):
    pt, n = lang == "pt", {"todo": 3, "over": 3, "same": 9, "corrupt": 0, "err": 0}
    d = sync(names=[J], results={J: result(total=n)})
    p = d["presets"][0]
    for of, words in ((12, "3 JPEGs parecem exportados de novo" if pt else "3 JPEGs seem to be exported again"), (None, "Onde um JPEG foi exportado" if pt else "Where a JPEG was exported")):
        p.update(made=None, apart=True, swaps={"n": 3 if of else 0, "of": of or 0, "seen": False})
        show(page, lang, d=d)
        page.js("Go.open(Today.s.presets.map(p => p.name))")
        assert page.js("$('#go-apart').textContent").startswith(words) and not page.js("$('#go-replaces')")
        page.wait("!$('#go-start').disabled")
    p["swaps"] = {"n": 11, "of": 12, "seen": True}
    show(page, lang, d=d)
    page.js("Go.open(Today.s.presets.map(p => p.name))")
    assert ("11 das 12 fotos parecem" if pt else "11 of the 12 photos seem") in page.js("$('#td-panel').innerText") and page.js("$$('[data-sure]').length") == 0


@LANGS
def test_a_jxl_that_was_not_made_here_is_named_and_that_part_does_not_start(page, lang):
    pt = lang == "pt"
    none = "Nenhum JXL que já existe é trocado" if pt else "No JXL that exists is replaced"
    show(page, lang, d=in_the_way(M, THEIRS))
    card = page.js("$('[data-card=\"%s\"]').innerText" % M)
    assert ("Não começa: 1 arquivo ali não foi feito aqui" if pt else "Does not start: 1 file in there was not made here") in card and not page.js("$('[data-card=\"%s\"] .tick')" % M)
    page.click("#go-all")
    page.wait("$('#go-start')")
    text = page.js("$('#td-panel').innerText")
    # The masters stay, the copies wait for them, and the packed JPEGs go on: what is said of the run is said of those.
    assert ("Harbour\\b.jxl está no lugar onde vai o JXL desta foto, e nada nele diz que foi feito aqui. Mova ou renomeie" if pt else "Harbour\\b.jxl stands where the JXL of this photo goes, and nothing in it says that it was made here. Move or rename") in text
    assert (f"{C} também não começa: é feito a partir de {M}." if pt else f"{C} does not start either: it is made from {M}.") in text
    assert page.js("$('#go-replaces').textContent").startswith(none + ".") and page.js("$$('#td-panel .steps li').map(x => x.querySelector('b').textContent)") == [J] and page.js("$$('[data-sure]').length") == 0
    page.click(".theirs .link")
    assert page.js("sent.at(-1)") == ["reveal", {"what": "theirs", "name": M}]
    page.wait("!$('#go-start').disabled")
    page.click("#go-start")
    page.wait("sent.at(-1)[0] === 'routine'")
    assert page.js("[Object.keys(sent.at(-1)[1].steps), sent.at(-1)[1].held]") == [[M, J, C], [M]]
    # When nothing is left that could start there is only the look.
    d = in_the_way(M, THEIRS)
    d["presets"], d["steps"] = [p for p in d["presets"] if p["name"] != J], [M, C]
    show(page, lang, d=d)
    assert not page.js("$('#go-all').className.includes('primary')")
    page.js("Go.open(Today.s.steps)")
    assert page.js("!$('#go-start') && !$('#go-replaces')") and "Invalid" not in page.js("$('#td-panel').innerText")
    page.click("#look-first")
    page.wait("sent.at(-1)[0] === 'look'")
    assert page.js("sent.at(-1)[1].names") == [M, C]


@LANGS
@pytest.mark.parametrize("x", [THEIRS, UNREAD], ids=["somebodys", "nobody can tell"])
def test_the_end_says_what_did_not_start(page, lang, x):
    show(page, lang, d=ended_with(x))
    text = page.js("$('#ended').innerText")
    title = f"{M} não começou: nada diz que um JXL no caminho foi feito aqui." if lang == "pt" else f"{M} did not start: nothing says that a JXL in its way was made here."
    assert page.js("$('#ended h2').textContent") == title and (x["unread"] or x["names"][0]) in text and page.js("$$('#ended .steps .tick').length") == 1
    assert ("aquilo de que é feito não começou" if lang == "pt" else "what it is made from did not start") in text and page.js("!!$('#ended .theirs .link')")


@LANGS
def test_a_making_that_was_cut_is_said_in_plain_words(page, lang):
    """On the form, when there is nothing else, and above the cards; never a word of the menu's presets."""
    empty = {**NOTHING, "folder": "E:\\program\\scripts", "own": True, "half": HALF}
    for d in ({**NOTHING, "half": HALF}, empty, {**sync(), "half": HALF}):
        show(page, lang, d=d)
        text = said(page)
        assert ("“Travel” ficou pela metade" if lang == "pt" else "“Travel” was not made to the end") in text and "E:\\Photos\\Travel" in text
        assert not re.search("menu|preset", page.js("$('[data-half]').innerText"), re.I) and page.js("!!$('#mk-source')") is (not d["presets"]) and not page.js("$('#mk-allow')")
        assert page.js("$('[data-half] .link').textContent") == ("Esquecer" if lang == "pt" else "Forget it")
        page.click("[data-half] .link")
        page.wait("sent.length")
        assert page.js("sent") == [["make", {"do": "forget_half", "id": "3"}]]


def test_its_switch_is_that_of_all_of_it(page):
    show(page, "pt", d=sync(others=["NIGHT"]))
    card = "$('[data-card=\"%s\"] .opener.one %s')"
    assert page.js((card % (M, ".sw")) + ".hidden") is False and page.js((card % ("NIGHT", ".sw")) + ".hidden") is True
    page.js((card % (M, ".sw")) + ".click()")
    assert page.js("sent") == [["lines", {"set": [{"name": M, "keys": None, "on": False}]}]]
    d = sync(others=["NIGHT"])                                                            # seen by folder it is the same switch
    d["folders"] = [{"src": "E:\\Photos\\Travel", "name": "Travel", "at": "E:\\Photos", "lines": [[M, d["presets"][0]["lines"][0]["key"]], [J, d["presets"][1]["lines"][0]["key"]]]}]
    d["presets"][0]["lines"][0].update(off=True)
    d["presets"][0].update(off=1, all_off=True, to_come=False)
    show(page, "pt", d=d)
    page.js("Folders.view(true)")
    assert page.js("$$('.fcard li .sw').map(b => b.getAttribute('aria-checked'))") == ["false", "true"] and page.js("!$('.fcard .safe')")
    page.click(".fcard li:first-child .sw")
    page.wait("sent.length === 1")
    page.click(".fcard header .sw")
    assert page.js("sent.map(x => x[1].set)") == [[{"name": M, "keys": None, "on": True}], [{"name": M, "keys": None, "on": True}, {"name": J, "keys": None, "on": True}]]
    page.js("Folders.view(false)")


def test_the_first_tab_is_for_who_uses_it(page):
    order = "$$('#rail .go button').map(b => b.dataset.go)"
    show(page)
    assert page.js(order) == ["photos", "compare", "convert", "today", "lists", "history", "aside"]
    show(page, d=sync())
    assert page.js(order) == ["today", "lists", "photos", "compare", "convert", "history", "aside"]
    show(page)
    assert page.js(order) == ["photos", "compare", "convert", "today", "lists", "history", "aside"]


@LANGS
def test_out_of_every_state(page, lang):
    """A form that was opened, a folder that broke, notes that can't be read: each has its way on."""
    show(page, lang, d=sync())
    page.click("#mk-more")
    assert page.js("!!$('#make') && !!$('#mk-back')")
    page.click("#mk-back")
    assert page.js("!$('#make') && !!$('[data-card]')") and ["make", {"do": "drop"}] in page.js("sent")
    show(page, lang, d={**NOTHING, "folder": "E:\\program\\scripts", "own": True, "problem": "tk.config", "file": "C:\\Users\\x\\.jxl_tools_config.json"})
    assert "C:\\Users\\x\\.jxl_tools_config.json" in said(page) and page.js("$$('#td .drop button').length") == 3
    d = sync(names=(), others=["NIGHT"])
    d.update(notes_bad=True, steps=[])
    show(page, lang, d=d)
    assert ("What may run from here can't be read" if lang == "en" else "Não deu para ler o que pode rodar daqui") in said(page) and page.js("!!$('#mk-allow .link')")
    assert "today_steps" not in said(page)                                                # the scripts of this program: no word of a file to put there
    d.update(own=False, notes_bad=False)
    show(page, lang, d=d)
    assert "today_steps.json" in said(page) and page.js("!!$('#example')")


# --- the ways in, and out to the photos -------------------------------------------------------------------------------------

RUN = {"state": "done", "task": "masters", "folder": "E:\\Photos\\Travel - JXL masters", "ok": 3, "total": 3, "done": 3, "failed_n": 0, "skipped_n": 0, "kept_n": 0, "active": [], "last": [], "in": 9e6, "out": 3e6, "spent": 9, "left": None, "progress": 1,
       "cancelled": False, "opts": {}, "need": 0, "failed": [], "notes": [], "kept": [], "skipped": [], "unfit": [], "exists_n": 0, "full": None, "lost": False, "gone": None, "unread": 0, "capped": False, "notfor_n": 0, "not_started": 0, "proven": 0,
       "lanes": 1, "asked": 1, "rate": None, "at": "", "source": "Travel"}


@LANGS
def test_one_line_at_the_end_of_a_conversion(page, lang):
    show(page, lang)
    page.js("Make.s.offer = null; Convert.run = %s; Convert.showSetup = false; go('convert')" % json.dumps(RUN))
    assert page.js("!$('#keep-up')")
    page.js("Make.set({...Make.s, offer: {name: 'Travel', k: 'masters'}})")               # it comes a moment later
    assert page.js("$('#keep-up').textContent") == ("Will this folder get new photos, or photos exported again? Keep it up to date" if lang == "en" else "Esta pasta ainda vai receber fotos novas ou exportadas de novo? Manter em dia")
    page.js("answers.make = {draft: %s, doing: '', trouble: null, offer: null}" % json.dumps(draft()))
    page.click("#keep-up .link")
    page.wait("App.screen === 'today' && $('#mk-go')")
    assert page.js("sent.filter(x => x[0] === 'make')") == [["make", {"do": "from_run"}]]
    page.js("Convert.run = null; Convert.showSetup = true")


STEP = {"en": "No room is freed yet: the originals are still there. Open a few of the new files in your own programs to check them. To set the originals aside later, keep this folder in Sync.",
        "pt": "Nada foi liberado ainda: os originais continuam lá. Abra alguns dos arquivos novos nos seus programas para conferir. Para separar os originais depois, deixe esta pasta no Sincronizar."}
OFFER = {"name": "Travel", "k": "masters"}


@LANGS
@pytest.mark.parametrize("run,offer,there", [
    ({"opts": {"d": 0.1}}, OFFER, True), ({"opts": {"d": 0}}, OFFER, True), ({"opts": {"d": 0.05}}, {**OFFER, "list": True}, True), ({"task": "pack", "opts": {}}, {**OFFER, "k": "pack"}, True),
    ({"opts": {"d": 0.11}, "above": 3}, OFFER, False), ({"opts": {"d": 1}, "above": 3}, OFFER, False), ({"opts": {"d": 0.1}}, None, False),
    ({"task": "srgb", "opts": {"d": 0, "format": "jxl"}}, {**OFFER, "list": True}, False), ({"task": "tiff", "opts": {}}, {**OFFER, "list": True}, False), ({"task": "jpeg", "opts": {}}, None, False),
    ({"opts": {"d": 0.1}, "cancelled": True, "not_started": 4}, OFFER, False), ({"opts": {"d": 0.1}, "failed_n": 1, "failed": []}, OFFER, False), ({"opts": {"d": 0.1}, "unread": 2}, OFFER, False), ({"opts": {"d": 0.1}, "capped": True}, OFFER, False)])
def test_the_next_step_after_a_conversion(page, lang, run, offer, there):
    """Nobody deletes originals by hand because the page was silent. Said only where Free up space can take them later."""
    show(page, lang)
    page.js("Make.s.offer = %s; Convert.run = %s; Convert.showSetup = false; go('convert'); Convert.result()" % (json.dumps(offer), json.dumps({**RUN, **run})))
    assert page.js("$('#next-step')?.textContent ?? null") == (STEP[lang] if there else None)
    assert page.js("!!$('#keep-up')") == bool(offer)                                       # the question stays as it was
    page.js("Make.s.offer = null; Convert.run = null; Convert.showSetup = true")


@LANGS
@pytest.mark.parametrize("run,there", [({"opts": {"d": 1}, "above": 3}, True), ({"opts": {"d": 0.31}, "above": 1, "cancelled": True}, True), ({"opts": {"d": 0.3}, "above": 0}, False), ({"opts": {"d": 1}, "above": 0}, False), ({"opts": {"d": 0.1}, "above": 0}, False),
                                       ({"opts": {"d": 0.1, "scan": 0.5}, "above": 2}, False), ({"task": "srgb", "opts": {"d": 1, "format": "jxl"}, "above": 0}, False)])
def test_above_the_masters_the_end_says_that_it_is_a_copy(page, lang, run, there):
    show(page, lang)
    page.js("Make.s.offer = null; Convert.run = %s; Convert.showSetup = false; go('convert'); Convert.result()" % json.dumps({**RUN, **run}))
    assert page.js("$('#run-copy')?.textContent ?? null") == ((COPY[lang]) if there else None)
    page.js("Convert.run = null; Convert.showSetup = true")


COPY = {"en": "Above 0.3 this is a copy, not a master: keep the TIFFs. Free up space does not take them.", "pt": "Acima de 0,3 isto é uma cópia, não um master: guarde os TIFFs. O Liberar espaço não mexe neles."}


@LANGS
def test_a_routine_above_the_masters_says_it_too(page, lang):
    show(page, lang, m={"draft": draft(d=0.5)})
    assert page.js("$('#mk-d-says').textContent") == COPY[lang]
    show(page, lang, m={"draft": draft(d=0.3)})                                              # a master, but none that Free up space takes a TIFF for
    assert page.js("$('#mk-d-says').textContent") == {"en": "A master too, in a smaller file. Keep the TIFFs: Free up space takes them only up to 0.1.", "pt": "Também é um master, num arquivo menor. Guarde os TIFFs: o Liberar espaço só os pega até 0,1."}[lang]
    show(page, lang, m={"draft": draft()})
    assert page.js("$('#mk-d-says').textContent") == {"en": "Good for an archive.", "pt": "Boa para guardar como master."}[lang]


def test_settings_asks_again_when_the_presets_were_being_read(page):
    """As in Free up space: its answer came while they were read, and nothing else of Sync has changed since."""
    show(page)
    page.js("window.wasW = Settings.w; answers.work = %s; go('settings')" % json.dumps({"why": "", "chosen": "", "used": 0, "theirs": 0, "busy": False, "data": "", "at": "", "sync": {"staging": [], "temp": [], "reading": True, "n": 0}}))
    page.wait("Settings.w?.sync?.reading")
    page.js("emit('today', Today.s)")
    page.wait("!sent.length || Settings.w.sync.reading")
    page.js("sent.length = 0; answers.work = {...answers.work, sync: {...answers.work.sync, reading: false}}; emit('today', Today.s)")
    page.wait("!Settings.w.sync.reading", 5)
    page.js("sent.length = 0; emit('today', Today.s)")
    assert not page.js("sent.filter(x => x[0] === 'work').length")                          # and then no more
    page.js("Settings.w = wasW; delete answers.work; go('today')")


# What the page hears from the press to the cards: as the server says it now, and in every other order it can come in.
MAKING, DONE = {"draft": draft(), "doing": "making"}, {"draft": None, "doing": ""}
HEARS = {
    "as it is": [MAKING, "cards", DONE, DONE],
    "the answer before the news": [DONE, "cards", MAKING, DONE],
    "the form once more without its spinner": [MAKING, {**MAKING, "doing": ""}, "cards", DONE],
    "the page heard nothing meanwhile": ["cards", DONE]}


@pytest.mark.parametrize("way", ["the first one", "from Convert", "another one"])
@pytest.mark.parametrize("hears", HEARS)
def test_after_the_press_the_cards_are_there_and_no_empty_form(page, way, hears):
    """The second computer: made from the end of a conversion, the page went back to "No folder yet", and the routine was only seen after "Back"."""
    show(page, d=sync([C], others=["NIGHT"]) if way == "another one" else None, m={"draft": draft()}, opened=way != "the first one")
    assert page.js("!!$('#mk-go')")
    for x in HEARS[hears]:
        page.js("Today.set(%s)" % json.dumps(sync([M, J])) if x == "cards" else "Make.set({trouble: null, offer: null, ...%s})" % json.dumps(x))
    assert page.js("[Make.open, !!$('#make'), $$('[data-card]').map(c => c.dataset.card)]") == [False, False, [M, J]]


def test_with_trouble_the_form_stays(page):
    show(page, d=sync([C]), m={"draft": draft()}, opened=True)
    for x in (MAKING, {**MAKING, "doing": "", "trouble": {"key": "make.why.other", "what": "", "file": "", "said": ""}}):
        page.js("Make.set({trouble: null, offer: null, ...%s})" % json.dumps(x))
    assert page.js("[Make.open, !!$('#mk-go'), !!$('#mk-trouble')]") == [True, True, True]


@LANGS
def test_jpegs_that_lie_packed_already(page, lang):
    en, says, note = lang == "en", "$('[data-part=pack] .to').textContent", "$('#mk-twice')?.textContent"
    lie = lambda **k: {"n": 0, "a": "", "newer": 0, "unsure": 0, "b": "", "stays": 0, "fresh": 0, "dim": "", **k}
    d = draft(twice=None, comparing=0, copied="Travel - masters")
    d["parts"][1].update(folder=d["parts"][0]["folder"], name=d["parts"][0]["name"], s="filled", n=96, **{"with": True})
    d["parts"][2]["on"] = True
    show(page, lang, m={"draft": d})
    assert page.js(says) == "Travel - masters · " + ("96 JPEGs from here lie there already; new ones go beside them" if en else "96 JPEGs daqui já estão lá; os novos entram junto") and page.js(note) is None
    assert ("of the TIFFs only" if en else "só dos TIFFs") not in said(page) and page.js("$('#mk-go').disabled") is False           # the copies are of all that is there
    assert page.js("$('[data-part=phone] .made-from').textContent") == ("from all there is in “Travel - masters”, in sRGB, 3,072 px" if en else "de tudo o que está em “Travel - masters”, em sRGB, 3.072 px").replace(",072", "072").replace(".072", "072")
    d.update(copied="")                                                                   # the JPEGs lie in another folder than the one the copies are made from
    show(page, lang, m={"draft": d})
    assert ("of the TIFFs only" if en else "só dos TIFFs") in said(page)
    d["parts"][1]["n"] = 0
    d["twice"] = lie(stays=2)
    show(page, lang, m={"draft": d})
    assert "0 JPEG" not in page.js(says) and page.js(note).startswith("2 of the JPEGs here have changed since" if en else "2 JPEGs daqui mudaram depois")
    both = page.js("Make.lie(%s, true)" % json.dumps(lie(n=5, a="Travel - JXL masters", newer=1, unsure=2, b="Packed", fresh=3)))
    assert [x.split(" ")[0] for x in both] == ["1", "3", "5", "2"] and ("has changed" if en else "mudou depois") in both[0] and "Packed" in both[3] and page.js("Make.lie(%s, false)" % json.dumps(lie(stays=1))) == []
    d = draft(twice=lie(n=96, a="Travel - JXL masters"), comparing=0)
    d["parts"][1]["on"] = False
    show(page, lang, m={"draft": d})
    assert page.js(note).startswith("96 of the JPEGs here are packed already, in “Travel - JXL masters”." if en else "96 JPEGs daqui já estão empacotados, em “Travel - JXL masters”.")
    show(page, lang, m={"draft": draft(twice=lie(dim="Travel - JXL masters"), comparing=0)})
    assert page.js(note).startswith("“Travel - JXL masters” can't be read now" if en else "Não dá para ler “Travel - JXL masters” agora")
    show(page, lang, m={"draft": draft(twice=None, comparing=96, ready=False)})
    assert page.js("$('#mk-comparing').textContent").startswith("96 JPEGs seem to be packed" if en else "96 JPEGs parecem já estar") and page.js("$('#mk-go').disabled")


@LANGS
def test_it_is_for_folders_that_change(page, lang):
    """Not only for one that grows: photos are exported again, too."""
    want = "For folders that change: new photos, or photos exported again." if lang == "en" else "Para pastas que mudam: fotos novas ou exportadas de novo."
    show(page, lang)
    assert want in said(page)
    show(page, lang, d=sync())
    assert want in said(page)
    assert page.js("Object.values(App.words).filter(w => /folder that grows|pasta que cresce/.test(w.en + w.pt)).length") == 0


@LANGS
def test_the_photos_of_a_row(page, lang):
    show(page, lang, d=sync(others=["NIGHT"]))
    page.js("window.opened = App.photos; answers.see = %s" % json.dumps({**FOUND, "gone": 2}))
    assert page.js("$$('[data-card] .opener.one .see').length") == 4 and page.js("$('[data-card=NIGHT] .opener.one .see').getAttribute('aria-label')") == ("See the photos: NIGHT" if lang == "en" else "Ver as fotos: NIGHT")
    page.click("[data-card=NIGHT] .opener.one .see")
    page.wait("App.screen === 'photos'")
    assert page.js("sent.find(x => x[0] === 'see')") == ["see", {"name": "NIGHT", "keys": None}]
    assert ("2 of them are no longer there" if lang == "en" else "2 delas não estão mais lá") in page.js("$('#toast p').textContent")
    show(page, lang, d=sync(others=["NIGHT"]))                                            # what is refused is said, and Sync stays in front
    page.js("answers.see = {error: 'see.empty', detail: 'D:\\\\2024'}")
    page.click("[data-card=NIGHT] .opener.one .see")
    page.wait("$('#toast p').textContent.includes('D:\\\\2024')")
    assert page.js("App.screen") == "today" and page.js("See.at") == ""
    page.js("App.photos = opened; Photos.render(); $('#toast').hidden = true")


def test_a_row_of_a_list_has_two_small_buttons(page):
    d = public()
    d.update(own=False, folders=[], switches={"problem": False, "can": True, "undo": None}, warns=[], quick={"on": False, "answer": None, "error": None, "news": {}, "took": None})
    for p in d["presets"]:
        p.update(off=0, all_off=False, to_come=True, switches="s", unseen=[], most=None, kept=[], units={}, fixed="", made=None, may=False, here=False)
    show(page, "en", d=d)
    page.js("App.state.settings.open = ['MASTERS']; Today.render()")
    assert page.js("$$('[data-card=MASTERS] .ln li:first-child .ico').map(b => b.getAttribute('aria-label').split(':')[0])") == ["See the photos", "Open the folder"]
    page.js("answers.see = %s" % json.dumps(FOUND))
    page.click("[data-card=MASTERS] .ln li:nth-child(2) .see")
    page.wait("App.screen === 'photos'")
    assert page.js("sent.find(x => x[0] === 'see')[1]") == {"name": "MASTERS", "keys": [d["presets"][0]["lines"][1]["key"]]}
    page.js("App.state.settings.open = []; App.photos = null; go('today'); sent.length = 0")
    page.click("[data-card=MASTERS] .opener .see")                                        # all of the list at once
    page.wait("sent.some(x => x[0] === 'see')")
    assert page.js("sent.find(x => x[0] === 'see')[1]") == {"name": "MASTERS", "keys": None}
    page.js("App.photos = null")


@LANGS
def test_the_end_of_a_conversion_leads_to_free_up_space(page, lang):
    """One quiet line, and there that folder alone is ticked. Nothing is looked for by itself."""
    row = lambda src: {"src": src, "lines": [1], "off": False, "why": ""}
    offers = [{"name": "A", "made": True, "kind": "tiff", "d": 0.1, "sum": "1", "rows": [row("E:\\A")]}, {"name": "B", "made": True, "kind": "tiff", "d": 0.1, "sum": "2", "rows": [row("E:\\B1"), row("E:\\B2"), row("E:\\B3")]}]
    show(page, lang)
    page.js("Make.s.offer = null; Make.s.frees = null; Convert.run = " + json.dumps({**RUN, "opts": {"d": 0.1}}) + "; Convert.showSetup = false; go('convert'); Convert.result()")
    assert page.js("!$('#run-frees')")
    page.js("Make.set({...Make.s, frees: {name: 'B', src: ['E:\\\\B2']}})")
    assert page.js("$('#run-frees').textContent") == ("When you have opened a few of the new files, you can set the originals aside: Free up space" if lang == "en" else "Depois de abrir alguns dos arquivos novos, você já pode separar os originais: Liberar espaço")
    page.js("sent.length = 0; was_ = Aside.s; Aside.ticks.clear(); Aside.chosen = true; Aside.ticks.set('A', new Set([0])); Aside.sums.clear(); answers.aside = {...Aside.s, look: null, erase: null, seq: 1e9, offers: " + json.dumps(offers) + "}")
    page.click("#run-frees .link")
    page.wait("App.screen === 'aside' && !Aside.leads", 20)
    assert page.js("Aside.of().map(o => [o.name, o.rows])") == [["B", [1]]]
    assert {b["do"] for u, b in page.js("sent.filter(x => x[0] === 'aside')")} <= {"open", "state", "look_no"}
    page.js("Aside.s = was_; Aside.ticks.clear(); Aside.chosen = false; Make.s.frees = null; Convert.run = null; Convert.showSetup = true; go('today')")

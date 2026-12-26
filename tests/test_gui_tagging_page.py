"""What the page of Sync makes of photo-origin-tag (gui/web/tag.js): its place, the
question with its yes, its words while it writes, the question in the middle, the end."""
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

from gui import parts  # noqa: E402
from test_gui_lines import AT  # noqa: E402
from test_gui_order_page import laid  # noqa: E402
from test_gui_switches_page import page, result, show, text  # noqa: E402,F401

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows")
LANGS = pytest.mark.parametrize("lang", ["en", "pt"])
READ = {"en": "only read", "pt": "apenas lidos"}


def shown(name, code, folder="D:\\2026\\260412_Hase-dera\\_EXPORT\\TIFF16", why="its words"):
    return {"name": name, "folder": folder, "code": code, "why": why}


def tag(n=None, kinds=None, why="", by_why="", jpegs=None, jpeg_why="", **k):
    """What the server says of the step (tagging.py: public). jpegs: the counts of the step JPEG, when it has one here."""
    n = {**dict.fromkeys(("write", "redo", "there", "unknown", "undecided", "alone", "failed"), 0), **(n if n is not None else {"write": 40, "there": 12, "undecided": 3})}
    own = {key: k.pop(key, d) for key, d in (("ok", 0), ("other", 0), ("rewrites", 0), ("leftovers", 0), ("all", 99), ("folders", []), ("say", ""))}
    x = {"why": by_why, "file": "tiff", "at": AT, "n": n, "kinds": kinds or {"raw": 31, "jpeg": 8, "tiff": 1}, **own}
    more = {} if jpegs is None else {"JPEG": {"why": jpeg_why, "file": "jpeg", "say": "", "at": AT, "n": {**dict.fromkeys(n, 0), **jpegs}, "kinds": {"raw": 5, "jpeg": jpegs.get("write", 0) - 5} if jpegs.get("write") else {},
                                              "ok": 0, "other": 0, "rewrites": 0, "leftovers": 0, "all": 9, "folders": []}}
    by = {"MASTERS": x, **more}

    def offer(names):                                                                    # (as tagging.py: offer)
        l = [by[k] for k in names if not by[k]["why"]]
        a, b = (sum(y["n"]["write"] + y["n"]["redo"] for y in l if y["file"] == f) for f in ("tiff", "jpeg"))
        kinds_ = {}
        for y in l:
            for k, v in (y["kinds"].items() if y["n"]["write"] + y["n"]["redo"] else ()):
                kinds_[k] = kinds_.get(k, 0) + v
        return {"n": {k: sum(y["n"][k] for y in l) for k in n}, "tiffs": a, "jpegs": b, "kinds": kinds_, "rewrites": own["rewrites"], "mark": "" if not a + b else "the word" if len(names) == len(by) else "the word for " + names[0]}
    offers = {} if why else {"\n".join(some): offer(some) for some in ([list(by)] + ([[k] for k in by] if len(by) > 1 else []))}
    return {"why": why, "version": "0.9.0", "again": n["redo"] > 0, "trio": False, "steps": ["MASTERS", *more], "by": {} if why else {"MASTERS": x, **more}, "offers": offers, "loose": 0, "bad": [], "past": [],
            "undecided": [shown(f"_Z8A12{i}.tif", c) for i, c in enumerate(("no_original", "needs_label", "mix"))][:n["undecided"]], "alone": [shown("own.tif", "comment")][:n["alone"]], "failed": [], **k}


def told(t, **k):
    """All the server says, counted and ready to run, with this in it."""
    d = laid(results={p: result() for p in ("MASTERS", "SRGB", "MOBILE", "JPEG", "JPEG_MOBILE")}, **k)
    d["tag"] = t
    return d


def works(t, phase="tag", tagged=None, asks=None, did=None):
    d = laid(now={}, i=0)
    r = d["routine"]
    for s in r["steps"]:
        s["result"] = None
    r.update(phase=phase, now=None, bar=None, tagged=tagged, asks=asks, tag={"n": 40, "a": 0, "of": 40, "label": "", "done": 0, "same": 0, "late": 0, "left": 0, "failed": 0, "items": [], "began": True, **(did or {})})
    d["tag"] = t
    return d


def question(s, lang, t, **k):
    show(s, lang, d=told(t, **k))
    s.js("Go.open(Today.s.steps)")
    return text(s, "#td-panel")


def begin(s):
    """Start, once a double click could not reach it any more."""
    s.wait("!Go.early && !$('#go-start').disabled")
    s.click("#go-start")


@pytest.fixture(autouse=True)
def tidy(page):                                                                          # noqa: F811
    yield
    page.js("Go.asked = null; Tag.yes = ''; document.documentElement.style.removeProperty('--t')")


@LANGS
def test_who_has_not_named_it_reads_nothing_of_it(page, lang):                           # noqa: F811
    says = question(page, lang, None)
    assert page.js("$('#td-tag').hidden && !$('#td-tag').children.length && !$('#tag-ask')") and READ[lang] in says
    assert not re.search(r"origin.tag|ORIGEM|ORIGIN\b|\bTAG\b", says + text(page, "#td"))


@LANGS
def test_its_place_above_the_cards(page, lang):                                          # noqa: F811
    show(page, lang, d=told(tag(ok=8400, loose=2, other=1, leftovers=1)))
    says = text(page, "#td-tag")
    for x in {"en": ("ORIGIN", "right before MASTERS", "40 to mark: 40 TIFFs", "They came from: 31 RAW, 8 JPEG, 1 TIFF.", "12 not marked have their JXL already", "8,400 marked already", "3 without a decision", "2 JPEGs in JPG_only are read by nothing"),
              "pt": ("ORIGEM", "logo antes de MASTERS", "40 para marcar: 40 TIFFs", "Vieram de: 31 RAW, 8 JPEG, 1 TIFF.", "12 sem marca já têm o seu JXL", "8.400 já marcados", "3 sem decisão", "2 JPEGs em JPG_only não são lidos")}[lang]:
        assert x in says.replace("\xa0", " "), (x, says)
    page.js("$('#tag-undecided').open = true")
    assert {"en": "No original was found", "pt": "Nenhum original foi achado"}[lang] in text(page, "#tag-undecided") and READ[lang] not in text(page, "#td-panel")
    page.js("Today.set(%s)" % json.dumps(told(tag(), hand=True)))


@LANGS
@pytest.mark.parametrize("t,says", [
    (tag(why="tag.changed"), {"en": "it changed", "pt": "ele mudou"}), (tag(by_why="never"), {"en": "Not looked at yet", "pt": "Ainda não olhada"}), (tag(by_why="old"), {"en": "before the last run", "pt": "antes da última rodada"}),
    (tag(by_why="other"), {"en": "options changed", "pt": "opções dele mudaram"}), (tag(by_why="failed", say="no tifffile"), {"en": "no tifffile", "pt": "no tifffile"})])
def test_a_run_without_it_says_so(page, lang, t, says):                                  # noqa: F811
    q = question(page, lang, t)
    assert says[lang] in text(page, "#td-tag") and says[lang] in q and not page.js("!!$('#tag-yes')")
    begin(page)
    page.wait("sent.length")
    assert "tag" not in page.js("sent.at(-1)")[1]


@LANGS
def test_nothing_to_mark_asks_nothing(page, lang):                                       # noqa: F811
    q = question(page, lang, tag(n={"there": 5}))
    assert {"en": "Nothing to mark", "pt": "Nada para marcar"}[lang] in text(page, "#td-tag") and not page.js("!!$('#tag-ask')") and READ[lang] in q and {"en": "ORIGIN: Nothing to mark.", "pt": "ORIGEM: Nada para marcar."}[lang] in q
    show(page, lang, d=told(tag(n={}, all=0)))
    assert "_EXPORT" in text(page, "#td-tag")


@LANGS
def test_the_yes_is_given_and_never_there_before(page, lang):                            # noqa: F811
    q = question(page, lang, tag())
    assert not page.js("$('#tag-yes').checked") and {"en": "Write the origin into 40 TIFFs. They came from: 31 RAW, 8 JPEG, 1 TIFF.", "pt": "Escrever a origem em 40 TIFFs. Vieram de: 31 RAW, 8 JPEG, 1 TIFF."}[lang] in q and {"en": "Without this tick", "pt": "Sem esta marca"}[lang] in q
    assert READ[lang] not in q                                                           # not beside a tick that would write, set or not
    page.wait("!$('#go-start').disabled")
    page.click("#tag-ask")
    q = text(page, "#td-panel")
    assert page.js("$('#tag-yes').checked") and READ[lang] not in q and {"en": "Without this tick", "pt": "Sem esta marca"}[lang] not in q
    begin(page)
    page.wait("sent.length")
    assert page.js("sent.at(-1)")[1]["tag"] == "the word"
    question(page, lang, tag())                                                          # asked anew each time
    assert not page.js("$('#tag-yes').checked")
    begin(page)
    page.wait("sent.length")
    assert "tag" not in page.js("sent.at(-1)")[1]


@LANGS
def test_tiffs_and_jpegs_with_one_tick(page, lang):                                      # noqa: F811
    q = question(page, lang, tag(jpegs={"write": 12, "there": 80}))
    card = text(page, "#td-tag")
    both = {"en": "40 TIFFs and 12 JPEGs", "pt": "40 TIFFs e 12 JPEGs"}[lang]
    assert both in card and {"en": "right before MASTERS and JPEG", "pt": "logo antes de MASTERS e JPEG"}[lang] in card and "36 RAW, 15 JPEG, 1 TIFF" in card, card
    assert {"en": "Write the origin into ", "pt": "Escrever a origem em "}[lang] + both + "." in q and page.js("$$('#td-panel #tag-yes').length") == 1
    assert {"en": "Once a JPEG is packed it can't be marked any more.", "pt": "Depois de empacotado, um JPEG não pode mais ser marcado."}[lang] in q
    page.click("#tag-ask")
    begin(page)
    page.wait("sent.length")
    assert page.js("sent.at(-1)")[1]["tag"] == "the word"
    q = question(page, lang, tag(n={"write": 0}, jpegs={"write": 12}))
    assert {"en": "Write the origin into 12 JPEGs.", "pt": "Escrever a origem em 12 JPEGs."}[lang] in q


@LANGS
def test_the_numbers_are_those_of_the_steps_asked_for(page, lang):                       # noqa: F811
    d = told(tag(jpegs={"write": 12}))
    d["tag"]["offers"]["JPEG"].update(jpegs=9, kinds={"raw": 9})                          # whatever the server says of this one alone
    show(page, lang, d=d)
    page.js("Go.open(['JPEG'])")
    q = text(page, "#tag-ask")
    assert {"en": "into 9 JPEGs.", "pt": "em 9 JPEGs."}[lang] in q and "9 RAW." in q
    page.click("#tag-ask")
    begin(page)
    page.wait("sent.length")
    assert page.js("sent.at(-1)")[1]["tag"] == "the word for JPEG"


@LANGS
def test_who_cannot_be_asked(page, lang):                                                # noqa: F811
    show(page, lang, d=told(tag(n={"unknown": 40}, bad=[["OLD", "list", "old.csv", False, "tiff"], ["USB", "away", "Q:", True, "jpeg"]])))
    says = text(page, "#td-tag")
    for x in {"en": ("40 may have a JXL already", "OLD can't be asked", "old.csv", "Q: is not connected. Connect it and look again. Meanwhile no JPEG is marked. If USB is not", "Sync does not run it"), "pt": ("40 talvez já tenham um JXL", "Não dá para perguntar a OLD", "old.csv", "Q: não está conectado. Ligue-o e olhe de novo. Enquanto isso, nenhum JPEG é marcado. Se USB não", "O Sync não o usa")}[lang]:
        assert x in says, (x, says)


@LANGS
def test_a_disk_of_jxls_that_is_away_is_named(page, lang):                               # noqa: F811
    """Of a preset that is no step, and of what Convert has made."""
    show(page, lang, d=told(tag(n={"write": 3, "unknown": 40}, bad=[["OLD", "jxls", "Q:", False, "tiff"]], past=[["R:", AT], ["R:", AT, "", "away"], ["Q:", AT, "OLD", "other"], ["Q:\\my JXLs", AT, "", "gone"], ["Q:\\tests", AT, "", "many"], ["Q:\\others", AT, "OLD", "less"], ["", AT, "", "work"], ["", AT, "", "lost"], ["", 0, "", "lost"]])))
    says = text(page, "#td-tag")
    for x in {"en": ("The JXLs of OLD are in Q:, which can't be reached now. The photos it reads stay as they are.", "Convert has put JXLs on R: (", "The photos they may have been made from stay as they are. Connect that disk and look again.", "OLD has put JXLs on Q: (", "and Q: is another disk now.", "Convert has put JXLs into Q:\\my JXLs (", "Put it back where it was and look again; if you deleted it, these photos stay without the mark, and nothing else is missing.", "Convert has put JXLs into several folders in Q:\\tests (", "OLD has put JXLs into Q:\\others (", "not in their place", "Convert is making JXLs just now.", "is not known any more", "This window can't read now"),
              "pt": ("Os JXLs de OLD ficam em Q:, que não está ao alcance agora. As fotos que ele lê ficam como estão.", "O Converter gravou JXLs em R: (", "As fotos de que eles podem ter sido feitos ficam como estão. Ligue esse disco e olhe de novo.", "OLD gravou JXLs em Q: (", "e agora Q: é outro disco.", "O Converter gravou JXLs em Q:\\my JXLs (", "Ponha-a de volta no lugar e olhe de novo; se você a apagou, essas fotos ficam sem a marca, e nada mais falta.", "O Converter gravou JXLs em várias pastas dentro de Q:\\tests (", "OLD gravou JXLs em Q:\\others (", "não estão no lugar", "O Converter está fazendo JXLs agora mesmo.", "Não se sabe mais", "Esta janela não consegue ler agora")}[lang]:
        assert x in says, (x, says)


@LANGS
def test_what_a_new_file_does_not_keep_is_said(page, lang):                              # noqa: F811
    q = question(page, lang, tag())
    assert {"en": "Nothing else in the photo changes. The file gets a new date, and what Windows notes beside it (hidden, rights, comments) may be lost.", "pt": "Nada mais na foto muda. O arquivo ganha outra data, e o que o Windows anota ao lado dele (oculto, permissões, comentários) pode se perder."}[lang] in q


@LANGS
def test_which_files_the_number_stands_for(page, lang):                                  # noqa: F811
    """On the card and in the question; asked for when the list is opened, and open when the page is drawn anew."""
    question(page, lang, tag(n={"write": 2}))
    assert not page.js("sent.some(x => x[0] === 'tag_names')")
    page.js("window.kept = post; post = async (n, b) => n === 'tag_names' ? (sent.push([n, b]), { mark: 'the word', items: [{ name: 'a.tif', folder: 'x', code: '', why: 'Source: RAW' }, { name: 'b.tif', folder: 'x', code: '', why: 'Source: JPEG' }] }) : kept(n, b)")
    for box in ("#tag-which", "#tag-which-ask"):
        assert page.js(f"$('{box} summary').textContent") == {"en": "Which 2 files", "pt": "Quais são os 2 arquivos"}[lang]
        page.js(f"$('{box}').open = true")
        page.wait(f"$('{box} li') && $('{box}').open")
        assert "a.tif" in text(page, box) and "Source: JPEG" in text(page, box)
        page.js("Today.render()")
        assert page.js(f"$('{box}').open && $$('{box} li').length === 2")
    assert page.js("sent.filter(x => x[0] === 'tag_names')") == [["tag_names", {"steps": ["MASTERS"]}]]
    page.js("post = kept; Tag.open.clear(); Tag.named = {}")


@LANGS
def test_one_of_the_two_steps_was_not_looked_at(page, lang):                             # noqa: F811
    q = question(page, lang, tag(jpegs={}, jpeg_why="old"))
    says = {"en": "JPEG: The last look was before the last run.", "pt": "JPEG: A última olhada foi antes da última rodada."}[lang]
    assert says in text(page, "#td-tag") and says in q and page.js("!!$('#tag-yes')")
    q = question(page, lang, tag(by_why="old", jpegs={"write": 12}))
    assert says.replace("JPEG:", "MASTERS:") in q and {"en": "into 12 JPEGs", "pt": "em 12 JPEGs"}[lang] in q
    q = question(page, lang, tag(by_why="old", jpegs={}, jpeg_why="old"))
    assert q.count(says[6:]) == 1 and not page.js("!!$('#tag-yes')")                     # said once for both


@LANGS
def test_the_words_of_a_jpeg_at_work_and_at_the_end(page, lang):                         # noqa: F811
    show(page, lang, d=works(tag(), tagged={"label": "writing", "a": 3, "n": 12}, did={"kind": "jpeg"}))
    assert {"en": "of 12 JPEGs", "pt": "de 12 JPEGs"}[lang] in text(page, "#td-now")
    show(page, lang, d=works(tag(), "asks", asks={"n": 1, "items": [shown("a.jpg", "changed")]}, did={"kind": "jpeg"}))
    says = text(page, "#td-panel")
    assert {"en": "1 JPEG stayed without the mark", "pt": "1 JPEG ficou sem a marca"}[lang] in says and {"en": "can't be marked any more", "pt": "não pode mais ser marcado"}[lang] in says
    r = {"kind": "run", "state": "stopped", "say": "stopped", "tag": {"done": 0, "unsure": 2, "same": 0, "late": 0, "left": 0, "failed": 0}}
    assert {"en": "2 changed, but the program did not get to confirm", "pt": "2 mudaram, mas o programa não chegou a confirmar"}[lang] in page.js("History.result(" + json.dumps(r) + ")")
    for a, b, en, pt in ((52, 12, "40 TIFFs and 12 JPEGs marked.", "40 TIFFs e 12 JPEGs marcados."), (12, 12, "12 JPEGs marked.", "12 JPEGs marcados."), (1, 1, "1 JPEG marked.", "1 JPEG marcado."), (3, 0, "3 TIFFs marked.", "3 TIFFs marcados.")):
        r = {"kind": "run", "state": "ok", "say": "good", "tag": {"done": a, "jpegs": b, "same": 0, "late": 0, "left": 0, "failed": 0}}
        assert page.js("History.result(" + json.dumps(r) + ")") == {"en": en, "pt": pt}[lang]


def test_a_yes_does_not_hold_for_something_else(page):                                   # noqa: F811
    question(page, "en", tag())
    page.click("#tag-ask")
    other = tag(n={"write": 41})
    other["offers"]["MASTERS"]["mark"] = "another word"
    page.js("Today.set(%s)" % json.dumps(told(other)))
    assert "41 TIFFs" in text(page, "#tag-ask") and not page.js("$('#tag-yes').checked")
    begin(page)
    page.wait("sent.length")
    assert "tag" not in page.js("sent.at(-1)")[1]


@LANGS
def test_those_that_have_a_master_are_named_with_their_price(page, lang):                # noqa: F811
    d = told(tag(n={"write": 40, "redo": 1200}))
    for p in d["presets"]:
        p["pace"] = {"rate": 60, "check": 3}
    show(page, lang, d=d)
    assert {"en": "1,200 of them have a JXL that is up to date", "pt": "1.200 deles têm um JXL em dia"}[lang] in text(page, "#td-tag")
    page.js("Go.open(Today.s.steps)")
    q = text(page, "#tag-ask")
    assert {"en": "1,200 JXLs that are up to date are made again", "pt": "1.200 JXLs que estão em dia são feitos de novo"}[lang] in q and {"en": "take about 20", "pt": "cerca de 20"}[lang] in q
    page.click("#tag-ask")
    says = text(page, "#go-replaces")
    assert says == {"en": "Older JXLs are replaced by new ones.", "pt": "JXLs antigos são trocados por novos."}[lang]


def test_a_run_that_reads_no_tiff_does_not_ask(page):                                    # noqa: F811
    show(page, d=told(tag()))
    page.js("Go.open(['SRGB'])")
    assert not page.js("!!$('#tag-ask')") and "only read" in text(page, "#td-panel")


@LANGS
def test_while_it_writes(page, lang):                                                    # noqa: F811
    show(page, lang, d=works(tag(), tagged={"label": "writing", "a": 17, "n": 40}))
    says = text(page, "#td-now")
    assert {"en": "ORIGIN", "pt": "ORIGEM"}[lang] in says and "17" in says and {"en": "of 40 TIFFs", "pt": "de 40 TIFFs"}[lang] in says and page.js("$('#td-tag').hidden")
    show(page, lang, d=works(tag(), tagged={"label": "reading exports", "a": 200, "n": 400}))
    assert {"en": "before anything is written", "pt": "antes de gravar"}[lang] in text(page, "#td-now")


@LANGS
def test_some_were_not_written(page, lang):                                              # noqa: F811
    show(page, lang, d=works(tag(), "asks", asks={"n": 2, "items": [shown("a.tif", "changed"), shown("b.tif", "open_elsewhere")]}))
    says = text(page, "#td-panel")
    assert {"en": "2 TIFFs stayed without the mark", "pt": "2 TIFFs ficaram sem a marca"}[lang] in says and {"en": "It changed after the look", "pt": "Mudou depois da olhada"}[lang] in says
    page.click("#tag-go")
    page.wait("sent.length")
    page.js("Today.set(%s)" % json.dumps(works(tag(), "asks", asks={"n": 1, "items": [shown("a.tif", "changed")]})))
    page.click("#tag-stop")
    page.wait("sent.length > 1")
    assert page.js("sent") == [["routine", {"do": "tag_go"}], ["routine", {"do": "stop"}]]


@LANGS
def test_the_end_and_history(page, lang):                                                # noqa: F811
    d = works(tag(), did={"done": 38, "failed": 2, "items": [shown("a.tif", "changed"), shown("b.tif", "gone")]})
    d["busy"] = False
    d["routine"].update(done=True, word="look", phase="", over=None, tagged=None)
    for s in d["routine"]["steps"]:
        s["result"] = result(ran=True)
    show(page, lang, d=d)
    page.js("Go.seen = 0; Today.render()")
    says = text(page, "#ended")
    assert {"en": "38 TIFFs marked. 2 stayed without the mark.", "pt": "38 TIFFs marcados. 2 ficaram sem a marca."}[lang] in says, says
    assert page.js("History.result({kind: 'run', state: 'ok', say: 'good', tag: {done: 3, same: 0, late: 0, left: 0, failed: 0}})") == {"en": "3 TIFFs marked.", "pt": "3 TIFFs marcados."}[lang]


def test_nothing_runs_out_of_its_box(page):                                              # noqa: F811
    d = told(tag(n={"write": 40, "redo": 1200, "there": 12, "undecided": 3, "alone": 1}, ok=8400, leftovers=1, loose=4, jpegs={"write": 12, "there": 80}, other=2, rewrites=5, folders=["D:\\2026\\" + "x" * 90]))
    for size, scale in (((1200, 860), 1), ((1000, 640), 1), ((1000, 640), 2)):
        page.resize(*size)
        page.js(f"document.documentElement.style.setProperty('--t', {scale})")
        show(page, "pt", d=d)
        page.js("$$('#td-tag details').forEach(d => d.open = true); Go.open(Today.s.steps)")
        for box in ("#td", "#td-panel"):
            assert page.js(f"(() => {{ const b = $('{box}'), r = b.getBoundingClientRect(); return [...b.querySelectorAll('.tagcard *, #tag-ask, #tag-ask *')].filter(e => e.offsetParent && e.getBoundingClientRect().right > r.right + 1).map(e => e.className) }})()") == [], (size, scale)
    page.resize(1440, 1100)


def test_the_options_in_settings(page):                                                  # noqa: F811
    show(page, "pt", d=told(tag()))
    page.js("window.stub = post; post = realPost")                                       # (the other parts of that page need true answers)
    page.click("#tag-set")
    page.wait("App.screen === 'settings' && !Programs.tagging && Programs.tag")
    page.js("post = stub")
    o = json.dumps({"path": "E:\\t\\photo_origin_tag.py", "version": "0.9.0", "why": "", "ready": True, "sha": "ab", "again": False, "trio": True})
    page.js(f"window.next = {o}; Programs.tag = next; Programs.render()")
    assert page.js("$$('[data-tag] input').map(i => i.checked)") == [False, True] and "pode ser um dia" in text(page, "#prog-own") and "Nunca um JPEG já empacotado" in text(page, "#prog-own")
    page.js("sent.length = 0; $('[data-tag=again] input').click()")
    page.wait("!Programs.tagging && sent.length")
    page.js("window.next = null; go('today')")
    assert ["origin", {"do": "options", "again": True}] in page.js("sent")


def test_no_word_of_the_scripts():
    from test_gui_make_page import BANNED
    words = json.loads((ROOT / "gui" / "web" / "strings" / "tag.json").read_text("utf-8"))
    assert not [k for k, w in words.items() if re.search(BANNED, w["en"] + " " + w["pt"], re.I) and k + ".plain" not in parts.words()]

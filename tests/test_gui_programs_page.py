"""Settings, "Programs", in a headless browser: every row of its table of states, in
both languages, on made answers of the server; that no question is answered but by
a press on yes; and one way through with jxl-photo's real setup."""
import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
pytest.importorskip("imagecodecs")

from gui import parts, paths, programs  # noqa: E402
from gui.dev import drive  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402
from test_gui_programs import OLD, needs_old  # noqa: E402

pytestmark = pytest.mark.skipif(not EdgeShell.find_browser() or not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs a browser and the tools")
WORDS = parts.words()


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    d = tmp_path_factory.mktemp("page")
    (d / "home").mkdir()
    with drive.Session([], data=d / "data", size=(1100, 900), env={"USERPROFILE": str(d / "home"), "JXLPHOTO_PROGRAMS": None}) as s:
        s.js("window.realPost = post; window.sent = []; window.said = {}; post = async (p, b = {}) => { sent.push([p, b]); if (p in said) return said[p]; if (p === 'programs') return Programs.s; if (['origin', 'news', 'folders'].includes(p)) return {}; return realPost(p, b); }")
        s.js("Settings.asks = async () => {}; Programs.load = Settings.load = async () => {}; Settings.open('tools')")
        yield s
        assert not s.log, s.log


def row(place, version, from_="own", ok=True, why="", same=False):
    return {"place": place, "version": version, "folder": "C:\\p\\tools\\" + place, "from": from_, "ok": ok, "why": why, "same": same}


def view(**k):
    rows = [row("masters", "0.13.0", same=True), row("libjxl", "0.13.0"), row("exiftool", "13.59"), row("magick", "7.1.2-27")]
    return {"version": "3.0.0-beta1", "problem": "", "can": True, "file": "C:\\u\\x.json", "rows": rows, "all": True, "any": False, "list": [], "missing": [], "thumbs": None,
            "tested": {"libjxl": {"version": "0.13.0", "size": 8e6}, "exiftool": {"version": "13.59", "size": 11e6}, "magick": {"version": "7.1.2-27", "size": 22114896}}, **k}


def entry(version="0.11.2", id_="aa", ok=True, in_use=(), masters_only=True, program="libjxl"):
    return {"id": id_, "program": program, "version": version, "folder": f"E:\\tools\\{version}", "ok": ok, "why": "", "masters_only": masters_only, "in_use": list(in_use)}


def show(s, lang="en", v=None, sync="", folds=(), about="{version: '3.0.0-beta1', unsafe: [], missing: []}", **state):
    state = {"known": True, "gone": None, "fine": False, "talk": None, **state}
    s.js(f"sent.length = 0; App.about = {about}; about(); language('{lang}'); go('settings'); Programs.v = {json.dumps(v)}; Programs.sync = '{sync}'; Programs.bad = ''; Programs.over = false; Programs.linking = false; Programs.looking = false; "
         f"Programs.open = Object.fromEntries({json.dumps(list(folds))}.map(k => [k, true])); Programs.s = {json.dumps(state)}; strips(); Programs.render()")
    return s.js("$('#prog-box').innerText")


def talk(ask=None, what="add", **k):
    return {"what": what, "busy": True, "ask": ask, "part": None, "over": None, "program": "libjxl", "said": [], "calls": "", **k}


def asks(q, text="the setup's own sentence", kind="confirm", action="add", options=()):
    return {"n": 5, "q": q, "kind": kind, "action": action, "text": text, "options": [{"key": k, "text": k + "!"} for k in options]}


sent = lambda s: [x for x in s.js("sent") if x[0] == "programs"]


# --- the one line -------------------------------------------------------------------------------------

@pytest.mark.parametrize("lang,all_,with_", [("pt", "Está tudo aqui.", "JXL Photo 3.0.0-beta1, com libjxl 0.13.0, ExifTool 13.59 e ImageMagick 7.1.2-27"),
                                             ("en", "Everything is here.", "JXL Photo 3.0.0-beta1, with libjxl 0.13.0, ExifTool 13.59, and ImageMagick 7.1.2-27")])
def test_a_newcomer_sees_one_line(page, lang, all_, with_):
    said = show(page, lang, view())
    assert said.split("\n\n")[0] == all_ and with_ in said and "0.11.2" not in said
    assert page.js("[$$('#prog-box details[open], #opt-box details[open]').length, $$('#prog-line .tick').length, $$('#strips .strip').length]") == [0, 1, 0]


def test_no_tick_before_it_is_known(page):
    for v, state in ((None, {}), ({"problem": "it said nothing"}, {}), (view(all=False, missing=[{"program": "magick", "version": "7.1.2-27", "size": 22114896}]), {}),
                     (view(rows=[row("exiftool", "13.59", ok=False, why="does not run")] + view()["rows"][:2] + view()["rows"][3:]), {}),
                     (view(), {"about": "{missing: ['butteraugli_main', 'ssimulacra2'], unsafe: []}"}), (view(), {"about": "{broken: 'x', missing: [], unsafe: []}"}),
                     (view(), {"gone": {"place": "masters", "name": "libjxl 0.11.2", "why": "not there now"}})):
        show(page, "en", v, **state)
        assert page.js("$$('#st-tools .tick').length") == 0


def test_what_is_missing_is_named_with_its_size(page):
    v = view(all=False, missing=[{"program": "magick", "version": "7.1.2-27", "size": 22114896}])
    assert "Falta: ImageMagick (21" in show(page, "pt", v) and "Buscar o que falta" in page.js("$('#prog-get').innerText")
    assert "ImageMagick is missing (21" in show(page, "en", v)
    page.js("$('#prog-get').click()")
    assert sent(page) == [["programs", {"do": "prepare"}]]


@pytest.mark.parametrize("lang,text,button", [("pt", "libjxl 0.11.2 não está mais na pasta onde estava. Nada é convertido até você escolher outra versão.", "Usar o recomendado"),
                                              ("en", "libjxl 0.11.2 is no longer in its folder. Nothing is converted until another one is chosen.", "Use the recommended one")])
def test_the_chosen_one_is_gone(page, lang, text, button):
    g = {"place": "masters", "name": "libjxl 0.11.2", "why": "not there now (a drive that is not connected looks the same)"}
    said = show(page, lang, view(), gone=g)
    assert text in said and button in said and g["why"] in said
    for screen in ("photos", "compare", "convert"):                               # above every page, once
        page.js(f"go('{screen}')")
        assert page.js("$('#strip-gone p').textContent") == text and page.js("$$('.strip').length") == 1
    page.js("$('#strip-gone button').click()")
    assert sent(page)[0] == ["programs", {"do": "usual", "place": "masters"}] and page.js("App.screen") == "settings"
    show(page, lang, view())
    assert page.js("$$('.strip').length") == 0


def test_another_version_in_its_folder_and_a_list_that_cannot_be_read(page):
    assert "is not what it was" in show(page, "en", view(), gone={"place": "libjxl", "name": "libjxl 0.13.0", "why": "holds 0.12.0 now: add it again to use it"})
    said = show(page, "en", {"problem": "x"}, gone={"place": "", "name": "", "why": "not JSON"})
    assert "can't be read" in said and "Start a new list" in said
    said = show(page, "en", {"problem": "x"}, gone={"place": "", "name": "", "why": "jxl-photo gives no answer (x)"})
    assert "does not say which programs" in said and page.js("$('#prog-usual')") is None      # a new list would not help


# --- other versions ----------------------------------------------------------------------------------------

def test_0112_is_offered_for_masters_with_what_it_costs(page):
    v = view(any=True, list=[entry(in_use=["masters"]), entry("0.12.0", "bb", masters_only=False), entry("0.13.0", "cc", ok=False, masters_only=False)])
    assert "as que foram testadas" in show(page, "pt", view(), folds=["prog-other"])
    v["rows"][0] = row("masters", "0.11.2", "chosen")
    assert "as que foram testadas" not in show(page, "pt", v, folds=["prog-other"]) and "Os masters são feitos com libjxl 0.11.2." in page.js("$('#prog-line').innerText")
    said = show(page, "pt", v, folds=["prog-other", "prog-c-masters", "prog-c-libjxl", "prog-add"])
    for x in ("Só para masters: em cópias menores ela deita as fotos giradas.", "só vale a pena na distância 0,01", "Em 0,05 ela é igual à 0.13.0 ou um pouco mais fina, com arquivos até 12 % maiores.", "escolhida por você", "vem com o programa",
              "A escolha vale para o JXL Photo inteiro neste computador: esta janela, o menu e as tarefas agendadas.", "Usar o recomendado em tudo"):
        assert x in said, x
    pick = lambda place: page.js(f"$$('[data-place={place}] [role=radio]').map(b => [b.innerText, b.disabled, b.getAttribute('aria-checked')])")
    assert pick("masters") == [["A mesma de todo o resto (recomendada)", False, "false"], ["libjxl 0.11.2", False, "true"], ["libjxl 0.12.0", False, "false"], ["libjxl 0.13.0 (não está lá agora)", True, "false"]]
    assert [x[1] for x in pick("libjxl")] == [False, True, False, True]
    said = show(page, "en", v, folds=["prog-other", "prog-c-masters"])
    assert "worth it only at distance 0.01" in said and "At 0.05 it is equal to 0.13.0 or a little finer, in files up to 12 % larger" in said
    page.js("$$('[data-place=masters] [role=radio]')[2].click(); $('[data-forget=bb]').click(); $('#prog-all').click(); $$('[data-place=masters] [role=radio]')[1].click()")
    assert sent(page) == [["programs", {"do": "use", "place": "masters", "id": "bb"}], ["programs", {"do": "forget", "id": "bb"}], ["programs", {"do": "usual"}]]


def test_three_ways_to_add_one(page):
    show(page, "en", view(), folds=["prog-other", "prog-add"])
    page.js("$$('#prog-add .seg button')[1].click()")
    page.js("$('[data-add=folder]').click(); $('[data-add=file]').click()")
    page.wait("sent.filter(x => x[0] === 'programs').length === 2")
    page.js("$('[data-add=link]').click()")
    page.js("$('#prog-link').value = 'https://a.example/x.zip'; $('#prog-link-go').click()")
    assert [{k: b.get(k) for k in ("do", "program", "how", "link")} for _, b in sent(page)] == [
        {"do": "add", "program": "exiftool", "how": h, "link": x} for h, x in (("folder", None), ("file", None), ("link", "https://a.example/x.zip"))]
    page.js("Programs.adding = 'libjxl'; Programs.linking = false")


def test_nothing_can_be_changed_beside_a_run_or_when_it_is_off(page):
    v = view(any=True, list=[entry()])
    dead = "$$('#prog-other button:not([disabled])').map(b => b.innerText).filter(x => !['libjxl', 'ExifTool', 'ImageMagick'].includes(x))"
    folds = ["prog-other", "prog-c-masters", "prog-add"]
    page.js("Convert.run = {state: 'running', active: [], done: 0, total: 1}")
    try:
        assert "Há fotos sendo feitas agora" in show(page, "pt", v, folds=folds) and page.js(dead) == []
    finally:
        page.js("Convert.run = null")
    assert "JXLPHOTO_PROGRAMS" in show(page, "en", view(can=False), folds=folds) and page.js("$('#prog-add')") is None
    assert "does not know this choice yet" in show(page, "en", v, "old", folds) and "has a choice of its own" in show(page, "en", v, "own", folds)


# --- the questions ---------------------------------------------------------------------------------------------

QUESTIONS = [("setup.prepare", {}, "prepare"), ("setup.download", {}, "download"), ("setup.unknown_archive", {}, "unknown_archive"), ("setup.new_list", {}, "new_list"), ("setup.base_folder", {}, "base_folder"),
             ("setup.confirm", {"text": "libjxl 0.12.0 is not the version this release was tested with (0.13.0). Use it anyway?"}, "untested"), ("setup.confirm", {"action": "forget"}, "forget"),
             ("setup.confirm", {"text": "Use its short name C:\\X~1 instead?"}, "other"), ("setup.use", {"text": "Use libjxl 0.11.2 for masters?"}, "use_masters"), ("setup.use", {}, "use"), ("setup.brand_new", {}, "other")]


@pytest.mark.parametrize("lang", ["pt", "en"])
@pytest.mark.parametrize("q,k,word", QUESTIONS)
def test_each_question_in_the_words_of_the_window(page, lang, q, k, word):
    a = asks(q, **k)
    said = show(page, lang, view(), talk=talk(a, calls="libjxl 0.12.1"))
    assert WORDS["ask." + word][lang].replace("{a}", "libjxl 0.12.1") in said and a["text"] in said          # and jxl-photo's own sentence below
    assert "{" not in said and page.js("$('#prog-ask button').dataset.answer") == "no"                        # no stands first
    if word == "use_masters":
        assert WORDS["prog.masters_only"][lang] in said and ("0,05" if lang == "pt" else "0.05") in said
    page.js("$('#prog-ask [data-answer=no]').click(); $('#prog-ask [data-answer=yes]').click()")
    assert sent(page) == [["programs", {"do": "answer", "n": 5, "answer": False}], ["programs", {"do": "answer", "n": 5, "answer": True}]]


def test_only_a_press_on_yes_is_a_yes(page):
    """Neither a key anywhere, nor leaving, nor another language answers it."""
    show(page, "en", view(), talk=talk(asks("setup.unknown_archive")))
    assert "does not say its version" in page.js("$('#prog-ask').innerText")
    page.js("document.activeElement?.blur()")
    for k, c in (("Enter", 13), ("y", 0), (" ", 32)):
        page.key(k, code=c)
    page.js("language('pt'); go('photos'); go('settings'); Programs.render()")
    assert not [x for x in sent(page) if x[1].get("do") == "answer"]


def test_what_it_is_used_for_and_other_ways_after_a_failure(page):
    show(page, "pt", view(), talk=talk(asks("setup.place", kind="choose", options=["1", "2", "3", "0"])))
    assert page.js("$$('#prog-ask button').map(b => b.innerText)") == ["Tudo, masters também", "Só masters (TIFF para JXL)", "Todo o resto; os masters ficam como estão", "Não"]
    page.js("$('#prog-ask [data-answer=\"2\"]').click()")
    assert sent(page) == [["programs", {"do": "answer", "n": 5, "answer": "2"}]]
    show(page, "pt", view(), talk=talk(asks("setup.failed", kind="choose", options=["t", "a", "0"]), "prepare"))
    assert page.js("$$('#prog-ask button').map(b => b.innerText)") == ["Tentar de novo", "Outro link", "Um arquivo deste computador", "Uma pasta", "Parar"]
    page.js("$('#prog-ask [data-answer=t]').click(); $('#prog-ask [data-how=folder]').click()")
    page.js("$('#prog-ask [data-how=link]').click()")
    page.js("$('#prog-link').value = 'https://a.example/x.7z'; $('#prog-link-go').click(); $('#prog-ask [data-answer=no]').click()")
    assert [{k: v for k, v in b.items() if k != "title"} for _, b in sent(page)] == [
        {"do": "answer", "n": 5, "answer": "t"}, {"do": "answer", "n": 5, "how": "folder"}, {"do": "answer", "n": 5, "how": "link", "link": "https://a.example/x.7z"}, {"do": "stop"}]


@pytest.mark.parametrize("word,why", [("done", ""), ("listed", ""), ("same", ""), ("stopped", ""), ("not_done", "too old"), ("not_all", "another setup is writing it")])
def test_how_a_change_ended(page, word, why):
    for lang in ("pt", "en"):
        said = show(page, lang, view(), talk=talk(busy=False, over={"word": word, "changed": word == "done", "why": why}))
        assert WORDS["prog.end." + word][lang] in said and why in said
        assert (WORDS["prog.end.done"][lang] in said) == (word == "done")
    assert "{" not in show(page, "pt", view(), talk=talk(part={"a": 5e6, "b": 22e6, "x": 0.23}, what="prepare"))
    assert page.js("$('#prog-talk').innerText").startswith("Buscando o que falta… 4,8 MB de 21 MB".replace(" MB", "\u00a0MB"))


# --- a finer distance --------------------------------------------------------------------------------------------

def test_001_only_for_masters_of_tiffs_and_only_with_such_a_libjxl(page):
    page.js("App.photos = {id: 'x', items: [{id: '1', kind: 'tiff', name: 'a.tif', folder: '', size: 1}], kinds: {tiff: 1}, folders: 1, label: ''}; App.kinds = new Set(['tiff']); Convert.refresh = async () => {}; go('convert'); Convert.touched = true")
    typed = lambda task, x: page.js(f"Convert.task = '{task}'; Convert.typing = true; Convert.opts[Convert.task].format = 'jxl'; Convert.render(); (() => {{ const i = $('#cv .distance'); i.value = '{x}'; i.dispatchEvent(new Event('change')); }})(); Convert.opts[Convert.task].d")
    page.js("language('pt'); Programs.s = {known: true, gone: null, fine: true, talk: null}")
    assert typed("masters", "0,01") == 0.01 and "0,01 nos TIFFs" in page.js("$('#cv').innerText")
    assert typed("srgb", "0,01") == 0.05 and "nos TIFFs" not in page.js("$('#cv').innerText")
    page.js("Convert.opts.masters.d = 0.01; Programs.take({known: true, gone: null, fine: false, talk: null})")
    assert page.js("Convert.opts.masters.d") == 0.05                              # it went with its libjxl: the nearest there is, never without loss
    assert "passou de 0,01 para 0,05" in page.js("$('#toast p').textContent")
    page.js("Convert.opts.masters.d = 0.01; Programs.s = {known: false, gone: null, fine: false, talk: null}; Programs.take({known: true, gone: null, fine: false, talk: null})")
    assert page.js("Convert.opts.masters.d") == 0.05                              # also what the settings of the last time held
    assert typed("masters", "0,01") == 0.05 and "nos TIFFs" not in page.js("$('#cv').innerText")
    page.js("App.photos = null; App.kinds = null")


# --- the rest of the part ----------------------------------------------------------------------------------------------

def test_the_optional_program(page):
    ext = lambda o, lang="en": page.js(f"language('{lang}'); go('settings'); Programs.tagging = false; Programs.tagBad = ''; Programs.open['prog-own'] = true; Programs.tag = {json.dumps(o)}; Programs.render(); $('#prog-own').innerText")
    assert "does not come with JXL Photo" in ext({"path": ""}) and "Apontar o arquivo" in ext({"path": ""}, "pt")
    o = {"path": "E:\\t\\photo_origin_tag.py", "version": "0.9.0", "why": "", "ready": True, "sha": "ab"}
    assert "Versão 0.9.0" in ext(o, "pt") and o["path"] in ext(o) and page.js("$('#tag-allow')") is None
    assert "it changed" in ext({**o, "ready": False, "why": "tag.changed"})
    page.js("sent.length = 0; said.origin = {path: ''}; $('#tag-allow').click()")
    page.wait("!Programs.tagging")
    assert page.js("sent.filter(x => x[0] === 'origin')") == [["origin", {"do": "allow", "sha": "ab"}]]


def small(page, lang, state, older=False, **k):
    show(page, lang, view(thumbs={"state": state, "older": older}), **k)
    return page.js("$('#thumbs-now').innerText"), page.js("$$('#thumbs button').map(b => b.id)")


@pytest.mark.parametrize("state,older,pt,en,buttons", [
    ("off", False, "Desligadas.", "Off.", ["thumbs-on"]), ("on", False, "Ligadas.", "On.", ["thumbs-off"]), ("on", True, "Ligadas.", "On.", ["thumbs-new", "thumbs-off"]),
    ("windows", False, "O próprio Windows as faz", "Windows makes them itself", ["thumbs-on"]),
    ("other", False, "Outro programa cuida delas", "Another program makes them", []), ("unknown", False, "não diz", "does not say", [])])
def test_small_pictures_each_state_and_its_buttons(page, state, older, pt, en, buttons):
    for lang, says in (("pt", pt), ("en", en)):
        text, there = small(page, lang, state, older)
        assert says in text and there == buttons


def test_small_pictures_on_and_off_by_the_button(page):
    show(page, "pt", view())
    assert page.js("$('#thumbs')") is None                    # the program does not bring what makes them
    small(page, "pt", "off")
    assert "só para o seu usuário" in page.js("$('#thumbs').innerText")
    for id_, do, after in (("thumbs-on", "on", "on"), ("thumbs-off", "off", "off")):
        page.js(f"sent.length = 0; said.thumbs = {{thumbs: {{state: '{after}', older: false}}}}; $('#{id_}').click()")
        page.wait("!Programs.thumbing")
        assert page.js("sent.filter(x => x[0] === 'thumbs')") == [["thumbs", {"do": do}]] and page.js("$('#thumbs-now').innerText") == {"on": "Ligadas.", "off": "Desligadas."}[after]
    page.js("window.keptPost = post; post = async (p, b) => { if (p === 'thumbs') throw {key: 'thumbs.failed', detail: 'regsvr32: 5'}; return keptPost(p, b); }; $('#thumbs-on').click()")
    page.wait("!Programs.thumbing")
    assert "O Windows não aceitou a mudança. (regsvr32: 5)" in page.js("$('#thumbs-bad').innerText") and page.js("$('#thumbs-now').innerText") == "Desligadas."
    page.js("post = keptPost; Programs.thumbBad = ''")


def test_small_pictures_wait_for_a_run(page):
    small(page, "en", "on")
    page.js("window.keptToday = Today.s; Today.s = {...keptToday, busy: true}; Programs.render()")
    busy = page.js("[Programs.working, $('#thumbs-off').disabled]")
    page.js("Today.s = keptToday; Programs.render()")
    assert busy == [True, True] and page.js("$('#thumbs-off').disabled") is False


def test_news_where_one_begins_and_in_settings(page):
    n = lambda **k: page.js(f"App.state.version = '3.0.0-beta1'; News.take({json.dumps({'off': '', 'new': '3.0.0', 'later': False, **k})})")
    page.js("language('pt'); go('photos')")
    n()
    assert page.js("$('#strip-news').innerText").replace("\n", " ").split() == "Saiu a versão 3.0.0. Você tem a 3.0.0-beta1. Ver o que mudou Depois".split()
    for screen in ("compare", "convert", "history", "today"):
        page.js(f"go('{screen}')")
        assert page.js("$('#strip-news')") is None
    page.js("go('settings')")
    assert "Saiu a versão 3.0.0" in page.js("$('#news-here').innerText") and "uma vez por semana" in page.js("$('#news-box').innerText")
    n(later=True)
    page.js("go('photos')")
    assert page.js("$('#strip-news')") is None
    page.js("language('en'); go('settings')")
    assert "once a week" in page.js("$('#news-box').innerText") and "Version 3.0.0 is out. You have 3.0.0-beta1." in page.js("$('#news-here').innerText")
    for off, word in (("menu", "own menu"), ("computer", "this computer")):
        n(off=off, new="")
        assert word in page.js("$('#news-box').innerText") and page.js("$$('#set-news button').every(b => b.disabled) && $('#set-news .on').dataset.v") == "false"
    n(new="")
    page.js("sent.length = 0; said.news = {off: 'switch', new: '', later: false}; $('#set-news [data-v=false]').click()")
    page.wait("News.s.off === 'switch'")
    assert ["news", {"do": "off"}] in page.js("sent") and page.js("$('#set-news .on').dataset.v") == "false"


def test_the_two_folders_only_with_a_jxl_photo_that_knows_how(page):
    place = [{"path": "E:\\s", "presets": ["A"], "there": True, "free": 1e12, "drive": "E:"}]
    page.js(f"language('pt'); Settings.w = {{at: 'C:\\\\c', usual: true, used: 0, free: 1e12, drive: 'C:', busy: false, sync: {json.dumps({'staging': place, 'temp': place, 'n': 1, 'reading': False})}}}; Settings.can = false; Settings.box()")
    assert page.js("$('#fold-pick')") is None and "Como mudar estas duas" in page.js("$('#work-box').innerText")
    page.js("Settings.can = true; Settings.box()")
    text = page.js("$('#work-box').innerText")
    assert "Uma pasta para o seu JXL Photo trabalhar" in text and "Como mudar" not in text and "TEMP_DIR" in text
    page.js("Settings.can = false; Settings.box()")


def test_the_words_are_there_in_both_languages():
    mine = json.loads((paths.STRINGS_DIR / "programs.json").read_text("utf-8"))
    used = "".join(f.read_text("utf-8") for f in [*paths.WEB_DIR.glob("*.js"), *paths.WEB_DIR.glob("pages/*.html"), *(paths.WEB_DIR.parent).glob("*.py")])
    for k, w in mine.items():
        assert w["en"].strip() and w["pt"].strip(), k
        assert k in used or any(k.startswith(p) and p in used for p in ("ask.", "prog.end.", "prog.p.", "prog.from.", "prog.t.", "prog.usual.", "prog.sync_", "news.", "thumbs.")), k
        holes = [set(__import__("re").findall(r"\{\w+\}", w[x])) for x in ("en", "pt")]
        assert holes[0] == holes[1], k
        for x in (" my ", " mine", "I ", " meu", " minha", " eu "):                # nobody speaks as "I" here
            assert x not in w["en"] + "|" + w["pt"], (k, x)


# --- all of it once, with the real setup ---------------------------------------------------------------------------

@needs_old
def test_from_the_first_look_to_masters_by_0112_and_back(tmp_path):
    (tmp_path / "home").mkdir()
    mine = tmp_path / "libjxl 0.11.2"
    mine.mkdir()
    for n in ("cjxl.exe", "djxl.exe", "jxlinfo.exe"):
        shutil.copy2(OLD / n, mine)
    list_ = tmp_path / "home" / programs.FILE
    e = {"program": "libjxl", "version": "0.11.2", "folder": str(mine), "from": "folder", "sha256": None, "added": "2026-12-23"}
    list_.write_text(json.dumps({"schema": 1, "programs": [e], "use": {}}), "utf-8")
    store = tmp_path / "path.json"                                                # the PATH, as only the setup sees it here
    store.write_text(json.dumps({"user": {"value": ";".join(dict.fromkeys(str(Path(shutil.which(n)).parent) for n in ("cjxl", "exiftool", "magick"))), "type": 2}}), "utf-8")
    env = {"USERPROFILE": str(tmp_path / "home"), "JXLPHOTO_PROGRAMS": None, "JXLPHOTO_SETUP_PATH_STORE": str(store)}
    with drive.Session([], data=tmp_path / "data", size=(1100, 900), env=env) as s:
        s.js("language('en'); Settings.open('tools')")
        s.wait("Programs.v?.rows", 90)
        s.js("for (const k of ['prog-other', 'prog-c-masters']) Programs.open[k] = true; Programs.render(); $$('[data-place=masters] [role=radio]')[1].click()")
        s.wait("$('#prog-ask')", 90)
        assert "for the masters" in s.js("$('#prog-ask').innerText") and "masters" not in json.loads(list_.read_text("utf-8"))["use"]
        s.click("#prog-ask [data-answer=yes]")
        s.wait("$('#prog-over') && Programs.fine && Programs.v?.rows[0].from === 'chosen'", 90)
        assert json.loads(list_.read_text("utf-8"))["use"] == {"masters": str(mine)} and "libjxl 0.11.2" in s.js("$('[data-place=masters]').innerText")
        mine.rename(tmp_path / "away")
        s.js("Programs.load()")
        s.wait("$('#prog-gone')", 90)
        s.js("go('convert')")
        assert "no longer in its folder" in s.js("$('#strip-gone').innerText")
        s.js("$('#strip-gone button').click()")
        s.wait("!Programs.s.gone && $('#prog-over') && Programs.v?.all", 90)
        assert json.loads(list_.read_text("utf-8"))["use"] == {} and not s.js("Programs.fine") and not s.log

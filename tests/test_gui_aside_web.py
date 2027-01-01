"""The page "Free up space" itself, in a headless browser: what is ticked, what the
buttons say, what a press sends, and that nothing starts by itself. Its photos lie on
a drive of the test's own (gui_aside_helper.py)."""
import json
import os
import re
import shutil
import sys
import time
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

import gui_aside_helper as h  # noqa: E402
from gui import aside, memory, parts, paths  # noqa: E402
from gui.dev import drive as browser  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != "nt" or not EdgeShell.find_browser() or not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs a browser and the tools")


@pytest.fixture(scope="module")
def place(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("asideweb")
    with h.drive(tmp / "top") as d:
        kit, lib = h.make_kit(tmp / "kit"), d.top / "Fotos"
        folders = [lib / y / "Kyoto" for y in ("2023", "2024", "2025")]
        for n, f in enumerate(folders):
            for i in range(3):
                h._tif(f / "_EXPORT" / "TIFF16" / f"p{n}{i}.tif", 10 * n + i)
        for i in range(2):
            h._jpg(lib / "j" / f"j{i}.jpg", i)
        h.write_list(kit / "m1.csv", h.rows_of(folders))
        h.save(kit, {"MASTERS": h.masters(kit / "m1.csv"), "JPEG": h.packs("", last_output_mode="3", last_input_dir=str(lib / "j")), "OPEN": h.masters(kit / "m1.csv", last_overwrite_guard=False)})
        h.convert(kit, tmp, "MASTERS", "JPEG")
        h._tif(folders[1] / "_EXPORT" / "TIFF16" / "later.tif", 55)      # no JXL yet
        yield types.SimpleNamespace(tmp=tmp, drive=d, top=tmp / "top", kit=kit, lib=lib)


def data(place, name, lang="en", theme="dark"):
    d = place.tmp / name
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir()
    (d / "settings.json").write_text(json.dumps({"toolkit": str(place.kit), "lang": lang, "theme": theme, "hinted": True}), "utf-8")
    return d


@pytest.fixture
def page(place):
    with browser.Session(data=data(place, "data"), size=(1000, 640)) as s:
        s.wait("Today.s && !Today.s.reading && Today.s.presets.length")
        s.js("window.sent = []; const post0 = post; post = async (p, b) => { sent.push([p, b?.do || '']); return post0(p, b); }")
        s.js("go('aside')")
        s.wait("Aside.s.offers?.length && !Aside.s.looking && !Aside.s.kit.reading")
        yield s
        assert not [x for x in s.log if "400" not in x and "409" not in x], s.log


def text(s, css="#as"):
    return s.js(f"document.querySelector({json.dumps(css)})?.innerText || ''")


def enter(s):
    """The key as Windows sends it: a button that has the focus is pressed by it."""
    s.cdp("Input.dispatchKeyEvent", type="keyDown", key="Enter", code="Enter", text="\r", windowsVirtualKeyCode=13)
    s.cdp("Input.dispatchKeyEvent", type="keyUp", key="Enter", code="Enter", windowsVirtualKeyCode=13)


def ticked(s):
    return s.js("Object.fromEntries([...Aside.ticks].map(([k, v]) => [k, [...v]]))")


def safe(s, place):
    f = s.js("Aside.s.look.folders")
    assert f and all(x.upper().startswith(place.drive.name) for x in f), f


def test_from_the_first_look_to_the_way_back(page, place):
    s = page
    assert ticked(s) == {"MASTERS": [0]}, "one folder, and never all of them"
    assert s.js("sent.filter(x => x[1] && !['state', 'open'].includes(x[1])).length") == 0 and not s.js("!!document.querySelector('#as-go')"), "nothing starts by itself"
    s.click("#as-look")
    s.wait("Aside.job || Aside.s.look")
    s.wait("!Aside.job && Aside.s.look", 120)
    assert "Set aside 3 TIFFs" in text(s, "#as-go") and "distance 0.05: the same photo, with a tiny loss" in text(s)
    assert text(s, "#as-first") == "First copy the JXL files to another disk, and open some of them in your own programs."      # what the guide says, beside the button
    s.js("language('pt'); Aside.render()")
    assert text(s, "#as-first") == "Antes, copie os arquivos JXL para outro disco e abra alguns deles nos seus programas."
    s.js("language('en'); Aside.render()")
    # Another folder is ticked: what was looked at is not what is ticked, and nothing of it can be pressed.
    s.click('[data-line="MASTERS"] .more')
    s.click('[data-line="MASTERS"] .of .tick-line:nth-child(2)')
    assert ticked(s)["MASTERS"] == [0, 1] and not s.js("!!document.querySelector('#as-go')") and s.js("Aside.s.look") is None and s.js("sent.some(x => x[1] === 'look_no')")
    s.click('[data-line="MASTERS"] .top .tick-line')         # some of them: now all
    assert ticked(s)["MASTERS"] == [0, 1, 2] and s.js("[...document.querySelectorAll('[data-line=MASTERS] input')].every(i => i.checked)")
    s.click('[data-line="MASTERS"] .top .tick-line')         # and none
    assert ticked(s)["MASTERS"] == [] and s.js("document.querySelector('#as-look').disabled")
    s.click('[data-line="MASTERS"] .top .tick-line')
    s.click("#as-look")
    s.wait("Aside.job")
    s.wait("!Aside.job && Aside.s.look", 120)
    assert "Set aside 9 TIFFs" in text(s, "#as-go") and "without a JXL yet" in text(s) and place.drive.name + "\\jxl-photo set aside" in text(s).replace("/", "\\")
    r = s.js("(()=>{const r=document.querySelector('#as-go').getBoundingClientRect();return [r.top, r.bottom]})()")
    assert s.js("document.querySelector('#as').scrollTop") >= 0 and r[1] - r[0] > 30
    s.click("#as-see-stay")
    s.wait("document.querySelector('.as-ways .names')")
    assert "later.tif" in text(s)
    assert "Looked at: " in text(s) and all(y + "\\Kyoto" in text(s, "#as-looked") for y in ("2023", "2024", "2025"))
    # Enter on the page presses nothing. (The key is a real one: on a button that has the focus it does.)
    s.js("document.activeElement.blur()")
    enter(s)
    time.sleep(0.3)
    assert not s.js("!!Aside.job") and not (place.top / paths.ASIDE).exists()
    s.js("document.querySelector('#as-see-stay').focus()")
    enter(s)
    s.wait("!document.querySelector('.as-ways .names')", 5)
    safe(s, place)
    held = open(next(place.lib.rglob("p11.tif")), "rb")
    try:
        s.click("#as-go")
        s.wait("Aside.job?.do === 'set'")
        s.wait("document.querySelector('#as-stop')")
        assert "of 9" in text(s, "#as-now")
        s.js("go('photos')")
        assert "Setting aside" in text(s, "#runbar") and not s.js("document.querySelector('#runbar').hidden")
        s.js("go('aside')")
        s.wait("!Aside.job", 200)
    finally:
        held.close()
    assert text(s, "#as-end").startswith("8 TIFFs set aside") and "1 stayed where it was" in text(s, "#as-end") and "open in another program" in text(s, "#as-end")
    assert text(s).count("space is free") == 1 and "8 TIFFs" in text(s, "#as-done")
    s.js("go('history')")
    assert "Set aside 8 TIFFs" in text(s, "#hs") and "1 stayed" in text(s, "#hs") and "Put back" in text(s, "#hs")
    s.js("go('aside')")
    s.click("#as-back-all")
    s.wait("!Aside.job && Aside.s.end?.do === 'back'", 120)
    assert "8 TIFFs are back in the library" in text(s, "#as-end") and not s.js("!!document.querySelector('#as-done')")
    assert len(list(place.lib.rglob("*.tif"))) == 10


def test_two_presses_of_one_button_are_one(page, place):
    s = page
    s.click("#as-look")
    s.wait("Aside.job")
    s.wait("!Aside.job && Aside.s.look", 120)
    safe(s, place)
    s.js("sent.length = 0; (() => { const b = document.querySelector('#as-go'); b.click(); b.click(); })()")
    s.wait("Aside.job || Aside.s.end", 60)
    s.wait("!Aside.job", 120)
    assert s.js("Aside.s.end.n") == 3 and s.js("sent.filter(x => x[1] === 'set').length") == 1 and s.js("document.querySelector('#toast').hidden"), "the second one is not even sent, so no refusal stands there"
    s.js("(() => { const b = document.querySelector('#as-back-all'); b.click(); b.click(); })()")
    s.wait("!Aside.job && Aside.s.end?.do === 'back'", 120)
    assert s.js("Aside.s.end.n") == 3 and s.js("sent.filter(x => x[1] === 'back').length") == 1
    s.js("(() => { const b = document.querySelector('#as-look'); b.click(); b.click(); })()")
    s.wait("!Aside.job && Aside.s.look", 120)
    assert s.js("sent.filter(x => x[1] === 'look').length") == 1 and s.js("document.querySelector('#toast').hidden")


def test_the_day_comes_with_its_hour_and_the_question_is_told(page):
    """The seven days end at the hour of the press: the page says it, and says something else when it has come."""
    s = page
    s.js("Aside.ask = () => 0; language('pt')")
    s.js(f"Aside.set({{ ...{json.dumps({**STATE, 'folders': [FOLDER]})}, folders: [{{ ...{json.dumps(FOLDER)}, opens: Date.now() / 1000 + 2.5 }}] }})")
    t = text(s, "#as-done")
    assert re.search(r"a partir de hoje às \d?\d:\d\d, ou", t) and not s.js("!!document.querySelector('[data-line=erase-jpeg]')"), t
    s.wait("document.querySelector('[data-line=erase-jpeg]')", 8)
    assert "partir de" not in text(s, "#as-done")
    # The question stands there: its first line has the focus, and no key on it does anything.
    s.js("window.sent = []")
    s.js(f"Aside.set({json.dumps({**STATE, 'folders': [FOLDER], 'erase': ASK})})")
    assert s.js("document.activeElement.id") == "as-q" and s.js("document.querySelector('#as-question').getAttribute('aria-labelledby')") == "as-q"
    enter(s)
    s.key(" ")
    s.js("document.querySelector('#as-typed').focus(); Aside.render()")
    assert s.js("document.activeElement.id") == "as-typed" and not s.js("sent.length"), "news leave the focus where it is"
    s.js("language('en')")


def test_at_200_percent_the_title_and_the_button_are_in_view_together(page):
    s = page
    s.js("Aside.ask = () => 0")
    s.resize(500, 320, 2)
    try:
        for lang in ("en", "pt"):
            s.js(f"language({json.dumps(lang)}); Aside.s = null; Aside.asked = 0; Aside.set({json.dumps({**STATE, 'folders': [FOLDER], 'erase': {**ASK, 'waits': 5, 'untold': 2, 'deleted': 3}})})")
            s.js("document.querySelector('#as-erase').disabled = false")       # (one that is off takes no pointer, so it is not found at its place)
            for y in (0, 150, 9999):
                s.js(f"document.querySelector('#as').scrollTop = {y}")
                time.sleep(0.1)
                r = s.js("['#as-q', '#as-typed', '#as-cancel', '#as-erase'].map(i => { const r = document.querySelector(i).getBoundingClientRect(), e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return [r.top, r.bottom, r.right, !!e?.closest(i)]; })")
                assert all(top >= 0 and bottom <= 320 and right <= 500 and seen for top, bottom, right, seen in r), (lang, y, r)
    finally:
        s.resize(1000, 640)
        s.js("language('en')")


def test_the_list_is_another_one_and_the_same_box_is_ticked(page, place):
    """The check of 25 December, B1: the photos of one folder were offered, and went, under the tick of another."""
    s, m = page, place.kit / "m1.csv"
    keep = m.read_bytes()
    s.click("#as-look")
    s.wait("Aside.job")
    s.wait("!Aside.job && Aside.s.look", 120)
    assert "2023\\Kyoto" in text(s, "#as-looked") and s.js("!!document.querySelector('#as-go')")
    old = s.js("Aside.s.look")
    try:
        h.write_list(m, h.rows_of([place.lib / y / "Kyoto" for y in ("2024", "2025")]))
        s.js("go('today')")
        s.js("refresh()")
        s.js("go('aside')")
        s.wait("Aside.s.offers.find(o => o.name === 'MASTERS').rows.length === 2", 60)
        s.wait("!Aside.s.look", 20)
        assert "has changed since then" in text(s, "#as-look-why")
        s.click('[data-line="MASTERS"] .more')
        s.click('[data-line="MASTERS"] .of .tick-line:nth-child(1)')
        assert ticked(s)["MASTERS"] == [0] and not s.js("!!document.querySelector('#as-go')")
        # Also when the page would still hold it: nothing of it is shown, and the server knows better.
        s.js(f"Aside.s.look = {json.dumps(old)}; Aside.render()")
        assert not s.js("!!document.querySelector('#as-go')")
        e = s.js(f"post('aside', {{ do: 'set', look: {old['id']}, n: {old['n']}, of: {json.dumps([{k: x[k] for k in ('name', 'sum', 'rows')} for x in old['of']])} }}).then(() => '', e => e.key)")
        assert e == "aside.old_look" and not list(place.top.glob(paths.ASIDE + "/**/*.tif"))
        s.js("Aside.s.look = null")
    finally:
        m.write_bytes(keep)
    s.log.clear()


STATE = {"open": False, "kit": {"folder": "X:\\kit", "why": "", "version": "3.0.0", "mine": "3.0.0", "reading": False}, "looking": False, "later": False, "job": None, "look": None, "erase": None, "backup": {"folder": "", "why": "none"}, "others": [], "dropped": False, "end": None, "folders": [],
         "offers": [{"name": "MASTERS", "made": False, "kind": "tiff", "d": 0.05, "sum": "s", "rows": [{"src": "D:\\Fotos\\2024", "lines": [1], "off": False, "why": ""}, {"src": "D:\\Fotos\\2025", "lines": [2], "off": True, "why": ""}, {"src": "D:\\OneDrive\\x", "lines": [3], "off": False, "why": "cloud"}]}]}


def end(do="set", why="stopped", places=("D:\\jxl-photo set aside\\2026-12-20 09-00",), cut=False, kind="tiff", **n):
    """An end as the server tells it: how many of which word. Its numbers and words are aside.tell's own."""
    photos = [{"is": k, "size": 1000, "kind": kind, "why": why, "words": "", "place": places[i % len(places)], "src": f"D:\\Fotos\\{k}{i}", "folder": "D:\\x"} for k, m in n.items() for i in range(m)]
    r = {"do": do, "of": len(photos), **aside.tell(do, photos), "stopped": False, "ids": [1], "at": 5, "spent": 3, "why_not": "", "said": "", "log": True}
    return {**r, "cut": True} if cut else r


def entry(r):
    """That end in History."""
    photos = [{"is": k, "src": f"D:\\Fotos\\{k}{i}", "why": "stopped", "words": ""} for k in ("stayed", "missing", "untold") for i in range(r["stay" if k == "stayed" else k])]
    return memory.of_aside(r, photos, ["D:\\jxl-photo set aside\\2026-12-20 10-00"], "", "X:\\kit")


FOLDER = {"id": 1, "path": "D:\\jxl-photo set aside\\2026-12-20 10-00", "drive": "D:", "at": 1.79e9, "state": "here", "n": 412, "size": 3e9, "kinds": {"jpeg": 412}, "part": False, "opens": 1.79e9, "lost": 0, "doing": "", "cut": None}
# what the server says -> what must stand on the page, what must not (in both languages)
TABLE = {
    "old": ({"kit": {**STATE["kit"], "why": "aside.old", "version": "2.31.2"}, "offers": []}, ("2.31.2", "2.31.2"), ("Look", "Olhar")),
    "none": ({"kit": {**STATE["kit"], "folder": ""}, "offers": []}, ("there are none yet", "ainda não há nenhuma", "what is already converted is found, not made again", "o que já foi convertido é encontrado, não é feito de novo", "Go to Sync"), ()),
    "none_left": ({"kit": {**STATE["kit"], "n": 0}, "offers": []}, ("there are none yet", "ainda não há nenhuma"), ("No preset here", "Nenhum preset")),
    "one_a_copy": ({"kit": {**STATE["kit"], "n": 1}, "offers": []}, ("No preset here can be used", "Nenhum preset daqui serve"), ("there are none yet", "ainda não há nenhuma")),
    "no_masters": ({"offers": []}, ("No preset here can be used", "Nenhum preset daqui serve"), ()),
    "away": ({"folders": [{**FOLDER, "state": "away"}]}, ("Drive D: is not here", "O disco D: não está aqui"), ("deleted or moved", "apagada ou movida", "Put back", "Pôr de volta")),
    "no_list": ({"folders": [{**FOLDER, "state": "no_list", "opens": None, "lost": 412}]}, ("The list of this folder is missing", "Falta a lista desta pasta", "412 JPEGs"), ("Put back", "Pôr de volta", "All of it can be put back", "Tudo pode voltar", "Delete for good…")),
    "put together": ({"folders": [{**FOLDER, "lost": 3}]}, ("3 are not in the list of this folder", "3 não estão na lista desta pasta", "Put back"), ("All of it can be put back", "Tudo pode voltar")),
    "elsewhere": ({"end": end(went=3, elsewhere=3)}, ("3 lie set aside in another folder already", "3 já estão separados em outra pasta", "2026-12-20 09-00"), ("found nowhere", "lugar nenhum")),
    "dropped": ({"dropped": True}, ("has changed since then. Look again", "mudou desde então"), ()),
    "others": ({"others": [{"name": "GOOD", "why": "today.why.list_gone", "kind": "tiff"}], "offers": []}, ("GOOD", "No preset here can be used"), ("today.why",)),
    "gone": ({"folders": [{**FOLDER, "state": "gone"}]}, ("no longer there", "não está mais lá"), ("Put back", "Pôr de volta")),
    "unread": ({"folders": [{**FOLDER, "state": "unread"}]}, ("can't be looked into", "Não dá para ler"), ("Put back", "Pôr de volta")),
    "cut": ({"folders": [{**FOLDER, "cut": end(went=4, stayed=5)}]}, ("cut short after 4 TIFFs", "interrompida depois de 4 TIFFs", "Nothing was lost", "Nada se perdeu"), ()),
    "cut_missing": ({"folders": [{**FOLDER, "cut": end(went=4, stayed=4, missing=1)}]}, ("found nowhere", "não foi encontrado"), ("Nothing was lost", "Nada se perdeu")),
    "cut_unknown": ({"folders": [{**FOLDER, "cut": end(went=4, unknown=5)}]}, ("can't be told", "não dá para saber"), ("Nothing was lost", "Nada se perdeu")),
    "cut_no_list": ({"folders": [{**FOLDER, "cut": end()}]}, ("can't be told any more", "Não dá mais para saber"), ("before the first", "antes de o primeiro", "Nothing was lost", "Nada se perdeu")),
    "full": ({"end": {**end(went=2, stayed=7, why="not_reached"), "why_not": "full"}}, ("The drive is full", "O disco está cheio", "2 TIFFs"), ()),
    "stopped": ({"end": {**end(went=2, stayed=7), "stopped": True}}, ("Stopped.", "Parado."), ()),
    "nobody_went": ({"end": end(stayed=9, why="not_proven")}, ("No original was set aside", "Nenhum original foi separado"), ()),
    "unknown": ({"end": end(unknown=9)}, ("can't be told where they are", "não dá para saber onde estão", "can't be told whether any original was set aside"), ("found nowhere", "não foram encontrados", "No original was", "Nenhum original foi")),
    "erased": ({"end": end("erase", went=2, stayed=1, why="data_differs")}, ("2 TIFFs deleted for good", "2 TIFFs apagados de vez", "not found equal", "não foram achados iguais"), ("Put all back", "Pôr tudo de volta")),
    "erase_untold": ({"end": end("erase", untold=1)}, ("can't be told whether it was deleted", "não dá para saber se foi apagado", "No original is known to be deleted", "De nenhum original se sabe"), ("1 deleted", "1 TIFF deleted", "No original was deleted", "Nenhum original foi apagado")),
    "erase_none": ({"end": end("erase", stayed=3)}, ("No original was deleted", "Nenhum original foi apagado"), ("is known",)),
    "erase_drive": ({"end": end("erase", went=12, unknown=59)}, ("12 TIFFs deleted for good", "Of 59 it can't be told now whether they were deleted", "o Histórico é corrigido"), ("No original", "enhum original")),
    "erase_drive0": ({"end": end("erase", unknown=71)}, ("No original is known to be deleted", "De 71 não dá para saber agora"), ("No original was", "Nenhum original foi", "found")),
    "erase_missing": ({"end": end("erase", missing=2)}, ("nothing says that they were deleted here", "nada diz que foram apagados aqui"), ("No original was", "Nenhum original foi")),
    "erase_before": ({"end": end("erase", before=4)}, ("Nothing was deleted this time", "4 had been deleted for good already", "4 já tinham sido apagados de vez"), ("No original", "enhum original", "found nowhere", "não foram encontrados")),
    "erase_moved": ({"end": end("erase", went=2, elsewhere=2, places=("D:\\jxl-photo set aside\\d\\new.tif",))}, ("2 were not deleted: they lie whole", "2 não foram apagados: estão inteiros", "new.tif"), ("found nowhere", "encontrados")),
    "cut_erase": ({"folders": [{**FOLDER, "cut": end("erase", went=4, stayed=4, untold=1)}]}, ("cut short after 4 TIFFs", "can't be told whether it was deleted", "não dá para saber se foi apagado"), ("were not deleted.", "não foram apagados.", "Nothing was lost")),
    "cut_erase_fine": ({"folders": [{**FOLDER, "cut": end("erase", went=4, stayed=5)}]}, ("The others were not deleted", "Os outros não foram apagados"), ("Nothing was lost", "Nada se perdeu")),
    "cut_erase0": ({"folders": [{**FOLDER, "cut": end("erase", stayed=9)}]}, ("before the first original was deleted", "antes de o primeiro original ser apagado"), ("is known", "se sabe")),
    "cut_erase_unsure": ({"folders": [{**FOLDER, "cut": end("erase", stayed=7, untold=2)}]}, ("no original is known to be deleted", "de nenhum original se sabe"), ("before the first", "antes de o primeiro", "were not deleted.")),
    "not_open": ({"folders": [{**FOLDER, "opens": 4e9}]}, ("Can be deleted here from", "Dá para apagar aqui a partir de", "Choose the folder of the backup"), ("Delete for good…", "Apagar de vez…")),
    "no_day": ({"folders": [{**FOLDER, "opens": None}]}, ("The day it was made can't be told", "Não dá para saber o dia"), ("Delete for good…", "Apagar de vez…")),
    "by_backup": ({"folders": [{**FOLDER, "opens": 4e9}], "backup": {"folder": "Q:\\b", "why": ""}}, ("Delete for good…", "Apagar de vez…", "Backup: Q:"), ("Can be deleted here from",)),
    "by_backup_when": ({"folders": [{**FOLDER, "opens": 4e9}], "backup": {"folder": "Q:\\b", "why": ""}}, ("each copy is read whole", "cada cópia é lida inteira", "on that is not needed", "isso não é preciso"), ()),
    "backup_share": ({"folders": [{**FOLDER, "opens": 4e9}], "backup": {"folder": "\\\\NAS\\b", "why": "which_disk"}}, ("does not say on which disk", "não diz em que disco", "Can be deleted here from"), ("Delete for good…", "Apagar de vez…")),
    "backup_away": ({"folders": [{**FOLDER, "opens": 4e9}], "backup": {"folder": "Q:\\b", "why": "away"}}, ("its drive is not here now", "o disco dele não está aqui agora", "Can be deleted here from"), ("Delete for good…", "Apagar de vez…")),
    "missing": ({"end": end(went=8, missing=1)}, ("found nowhere", "não foi encontrado"), ()),
}


KEY = re.compile(r"\b(?:" + "|".join(sorted({k.split(".")[0] for k in parts.words()})) + r")\.[a-z_]")       # what a word looks like that nobody wrote


def test_no_key_stands_where_a_word_should(page):
    """Every reason, every end, every kind of question and of a cut run, on the page and in History."""
    s, words = page, parts.words()
    s.js("Aside.ask = () => 0; window.hist = m => { History.set(m); History.open = new Set(m.runs.map(r => r.id)); History.items = new Map(m.runs.map(r => [r.id, m.items[r.id]])); go('history'); History.render(); }")
    ways = ("went", "stayed", "before", "elsewhere", "already", "missing", "unknown", "untold")
    ends = [end(do, cut=cut, **n) for do in ("set", "back", "erase") for cut in (False, True) for own in [[k for k in ways if do == "erase" or k not in ("before", "untold")]] for n in ({}, *({k: m} for k in own for m in (1, 3)), dict.fromkeys(own, 2))]
    ends += [{**end("erase", went=1), "why_not": k, "said": "x", "stopped": True} for k in ("full", "busy", "two", "error")]
    whys = sorted(k[len("aside.why."):] for k in words if k.startswith("aside.why."))
    stays = {**end("erase", stayed=len(whys)), "why_stay": [[k, 1] for k in whys]}
    states = [{"end": e} for e in [*ends, stays, *({"do": "look", "why": k, "said": "x"} for k in ("look", "erase_look", "changed", "broken"))]] + [{"folders": [{**FOLDER, "cut": e}]} for e in ends]
    states += [{"folders": [{**FOLDER, "state": k}]} for k in ("here", "away", "gone", "unread", "no_list")] + [{"folders": [{**FOLDER, "opens": o}], "backup": {"folder": "Q:\\b", "why": k}} for o in (None, 4e9) for k in ("", "none", "away", "gone", "unread", "which_disk")]
    states += [{"folders": [FOLDER], "erase": {**ASK, "backup": {**B, "why": k, "asked": a, "over": o, "yes": y, "unknown": 1190 - y}, "waits": 2, "stay": len(whys), "why": [[w, 1] for w in whys], "deleted": 1, "untold": 1, "shut": 1, "n": n}}
               for k in ("", "none", "away", "gone", "unread", "same_disk", "which_disk", "copy_unread") for a in (True, False) for o in (True, False) for y in (0, 5) for n in (0, 1190)]
    states += [{"erase": {**ASK, "n": 0, "refused": {"why": k[len("aside.no."):], "words": "x"}}} for k in words if k.startswith("aside.no.")]
    job = {"n": 9, "done": 3, "went": 2, "size": 5, "kept": 1, "of": [1, 2], "folder": "D:\\x", "step": [1, 2], "backup": None, "x": 0.5, "left": 40, "stopping": False, "killed": False, "at": 1, "spent": 9, "looks": False, "priority": "normal"}
    states += [{"job": {**job, "do": do, "looks": "look" in do, "stopping": st, "backup": b}} for do in ("look", "set", "back", "erase_look", "erase") for st in (False, True)
               for b in (None, *(({"read": 5e8, "size": 9e9, "day": d} for d in (None, 1.79e9, 4e9)) if do == "erase_look" else ()))]
    runs = [dict(entry(e), id=f"r{n}") for n, e in enumerate(ends)]
    every = {**entry(stays), "id": "all", "items": [{"state": "failed", "name": "a", "folder": "D:\\Fotos", "why": "", "key": "aside.why." + k, "class": "", "log": "", "file": "D:\\a", "out": ""} for k in whys]}
    wait = [{**memory._shown(i), "run": r["id"], "n": n, "n_all": 1, "task": "aside", "kind": "aside", "at": 1, "do": "look"} for r in [*runs, every] for n, i in enumerate(r["items"]) if i["state"] == "failed"]
    past = {"runs": [{**{k: v for k, v in r.items() if k not in ("items", "logs")}, "notes": len(r["items"]), "log": True} for r in [*runs, every]], "wait": wait, "wait_n": len(wait), "open": [], "items": {r["id"]: [memory._shown(i) for i in r["items"]] for r in [*runs, every]}}
    for lang in ("en", "pt"):
        s.js(f"language({json.dumps(lang)}); go('aside')")
        for n in range(0, len(states), 40):
            said = s.js(f"{json.dumps([{**STATE, **x} for x in states[n:n + 40]])}.map(x => {{ Aside.s = null; Aside.asked = 0; Aside.set(x); document.querySelectorAll('#as details').forEach(d => d.open = true); return document.querySelector('#as').innerText + ' ' + document.querySelector('#as-now').innerText; }})")
            for x, t in zip(states[n:n + 40], said):
                assert t.strip() and not KEY.search(t) and not re.search(r"undefined|NaN|Invalid|null|[{}]", t), (lang, x, t)
        s.js("Aside.s = null; Aside.set(" + json.dumps(STATE) + ")")
        t = s.js(f"hist({json.dumps(past)}); document.querySelector('#hs').innerText")
        assert len(wait) > 100 and t.count("\n") > 500 and not KEY.search(t) and not re.search(r"undefined|NaN|Invalid|null|[{}]", t), KEY.findall(t)
        assert ("No original" if lang == "en" else "enhum original") not in t
    s.js("language('en')")


def test_what_the_page_says(page):
    """Each state of the server in both languages: no key without its words, and no
    sentence that is not so."""
    s = page
    s.js("Aside.ask = () => 0")
    for name, (more, there, not_there) in TABLE.items():
        both = ""
        for lang in ("en", "pt"):
            s.js(f"language({json.dumps(lang)}); Aside.set({json.dumps({**STATE, **more})}); Aside.render()")
            t = text(s)
            assert not KEY.search(t) and "undefined" not in t and "{" not in t, (name, lang, t)
            both += t
        assert all(x in both for x in there), (name, both)
        assert not any(x in both for x in not_there), (name, both)
    look = {"id": 1, "at": 1, "of": [{"name": "MASTERS", "sum": "s", "rows": [0], "folders": ["D:\\Fotos\\2024"]}], "n": 0, "size": 0, "kinds": {}, "ways": [], "stay": 6, "why": [["left_out", 3], ["changed_since", 2], ["other_photo", 1]], "refused": [{"src": "D:\\OneDrive\\x", "why": "cloud", "words": "", "names": [], "n": 0}], "folders": [], "passed": 0}
    s.js(f"language('pt'); Aside.ticks.set('MASTERS', new Set([0])); Aside.set({json.dumps({**STATE, 'look': look})}); Aside.render()")
    t = text(s)
    assert "Nenhum original para separar: 6 ficam" in t and "as apagaria também na nuvem" in t and "camadas" in t and not s.js("!!document.querySelector('#as-go')")
    s.js("language('en')")


@pytest.mark.parametrize("presets", ["a copy", "none"])
def test_where_no_folder_qualifies_the_reading_ends(place, tmp_path, presets):
    """A newcomer, 26 December: masters at distance 1 kept in Sync, and "Reading" for ever. Nothing of Sync had
    changed, so the page did not ask again. Also at the second way in, and at the tenth."""
    kit = h.make_kit(tmp_path / "kit")
    h.write_list(kit / "m1.csv", h.rows_of([place.lib / "2023" / "Kyoto"]))
    h.save(kit, {"COPIES": h.masters(kit / "m1.csv", 1.0)} if presets == "a copy" else {})
    d = tmp_path / "data"
    d.mkdir()
    (d / "settings.json").write_text(json.dumps({"toolkit": str(kit), "lang": "en", "hinted": True}), "utf-8")
    with browser.Session(data=d, size=(1000, 640)) as s:
        s.wait("Today.s && !Today.s.reading && Today.s.version")
        for n in range(4):
            s.js("go('today'); refresh()")
            s.js("go('aside')")
            time.sleep(0.6)                              # (what stood there before is gone, and the lists are read again)
            s.wait("document.querySelector('#as-cannot') && !Aside.s.kit.reading && !Aside.s.looking", 15)
            assert ("No preset here can be used" if presets == "a copy" else "there are none yet") in text(s, "#as-cannot") and "Reading" not in text(s), n
        assert not s.log, s.log


def test_an_answer_that_comes_late_is_not_the_last_word(page):
    """The server's news of the end can overtake the answer to the press that began it."""
    s = page
    s.js("window.now = Aside.s; Aside.ask = () => 0")
    s.js("Aside.set({ ...now, seq: now.seq + 5, looking: false, job: null }); Aside.set({ ...now, seq: now.seq + 4, looking: true })")
    assert not s.js("Aside.s.looking")
    s.js("Aside.set({ ...now, seq: now.seq + 6, looking: true })")
    assert s.js("Aside.s.looking")
    s.js("Aside.set({ ...now, seq: now.seq + 7, looking: false })")


def test_a_folder_that_is_off_or_in_the_cloud_is_not_ticked_by_the_whole(page):
    s = page
    s.js(f"Aside.ask = () => 0; Aside.chosen = false; Aside.sums.clear(); Aside.ticks.clear(); Aside.set({json.dumps(STATE)}); Aside.render()")
    assert ticked(s) == {"MASTERS": [0]}
    s.click('[data-line="MASTERS"] .top .tick-line')
    assert ticked(s) == {"MASTERS": []}
    s.click('[data-line="MASTERS"] .top .tick-line')
    assert ticked(s) == {"MASTERS": [0]}
    s.click('[data-line="MASTERS"] .more')
    assert s.js("[...document.querySelectorAll('.offer .of input')].map(i => i.disabled)") == [False, False, True]
    s.click('.offer .of .tick-line:nth-child(2)')
    assert ticked(s) == {"MASTERS": [0, 1]}


def test_the_rail_has_room_for_one_more(page):
    """Another page, "Lists", comes in the same version: with it, and with large letters, all of them fit at 1000 x 640."""
    s = page
    for lang in ("en", "pt"):
        fits = s.js(f"""(() => {{ language({json.dumps(lang)}); textSize(true); const go = document.querySelector('#rail .go'), b = document.querySelector('#rail [data-go=convert]').cloneNode(true); go.append(b);
            const last = go.lastElementChild.getBoundingClientRect().bottom, set = document.querySelector('#rail > button').getBoundingClientRect(); b.remove(); textSize(false); return [last, set.top, set.bottom, innerHeight]; }})()""")
        assert fits[0] <= fits[1] and fits[2] <= fits[3], (lang, fits)


ASK = {"id": 9, "folder": 1, "path": "D:\\jxl-photo set aside\\2026-12-20 10-00", "kind": "tiff", "refused": None, "n": 1190, "size": 3.3e11, "lossy": 978, "waits": 0, "stay": 0, "why": [], "deleted": 0, "untold": 0, "shut": 0,
       "backup": {"yes": 1190, "no": 0, "unknown": 0, "why": "", "last": "2026-12-20T10:14:00", "day": 1.79e9, "over": True, "asked": True}}
B = ASK["backup"]
# the question of the server -> what stands there, what does not
QUESTIONS = {
    "all in the backup": ({}, ("Delete 1,190 TIFFs for good", "Apagar de vez 1.190 TIFFs", "978 of these JXLs have a tiny loss; 212 are identical", "in the backup", "nem pela Lixeira"), ("can't tell whether", "of them have their JXL")),
    "some": ({"backup": {**B, "yes": 1000, "no": 190}}, ("1,000 of them have their JXL in the backup, 190 do not", "190 não têm"), ("can't tell",)),
    "none": ({"backup": {**B, "yes": 0, "no": 1190, "last": ""}}, ("None of their JXLs is in the backup", "Nenhum dos JXLs"), ("can't tell",)),
    "unknown": ({"backup": {**B, "yes": 0, "unknown": 1190, "why": "none", "last": "", "asked": False}}, ("can't tell whether these JXLs exist on another disk", "não sabe se há cópia"), ("None of their JXLs", "Nenhum dos JXLs", "Their JXLs are in the backup")),
    "same disk": ({"backup": {**B, "yes": 0, "unknown": 1190, "why": "same_disk", "last": ""}}, ("same disk as the photos", "mesmo disco das fotos"), ("None of their JXLs", "Their JXLs are in the backup")),
    "not read": ({"backup": {**B, "yes": 0, "unknown": 1190, "why": "", "last": "", "asked": False}}, ("The backup was not read now", "O backup não foi lido agora", "Check it now", "Conferir agora"), ("Their JXLs are in the backup", "None of their", "can't tell")),
    "which disk": ({"backup": {**B, "yes": 0, "unknown": 1190, "why": "which_disk", "last": "", "asked": False}}, ("can't tell whether", "does not say on which disk", "não diz em que disco"), ("Their JXLs are in the backup", "None of their", "Check it now")),
    "some not told": ({"backup": {**B, "yes": 1000, "no": 100, "unknown": 90, "why": "copy_unread"}}, ("1,000 have their JXL in the backup. 100 do not have it there. Of 90 it can't be told. Some copies", "De 90 não dá para saber. Algumas cópias"), ("Their JXLs are",)),
    "before the day": ({"n": 1190, "waits": 5, "backup": {**B, "no": 5, "over": False, "day": 1.8e9}}, ("5 more can't be deleted before", "Outros 5 não podem ser apagados antes de", "Their JXLs are in the backup"), ()),
    "untold": ({"untold": 2, "deleted": 3, "shut": 1}, ("Of 2 more it can't be told whether they were deleted", "De outros 2 não dá para saber", "3 of this folder were deleted for good before", "1 folder in it can't be looked into"), ("5 of this folder",)),
    "data differs": ({"stay": 1, "why": [["data_differs", 1]]}, ("not found equal", "não foram achados iguais"), ("by hand", "à mão")),
    "refused": ({"n": 0, "refused": {"why": "merged", "words": "a JXL lies in it (x.jxl)"}}, ("deletes nothing from this folder", "não apaga nada desta pasta", "put together with it", "x.jxl"), ("Delete 1,190", "Type how many", "Digite quantos")),
    "nothing": ({"n": 0, "waits": 3, "backup": {**B, "yes": 0, "unknown": 3, "why": "same_disk", "over": False, "day": 1.8e9}}, ("Nothing here can be deleted for good now", "3 more can't be deleted before", "same disk as the photos"), ("Type how many", "Digite quantos")),
}


def test_every_question(page):
    s = page
    s.js("Aside.ask = () => 0")
    for name, (more, there, not_there) in QUESTIONS.items():
        both = ""
        for lang in ("en", "pt"):
            s.js(f"language({json.dumps(lang)}); Aside.set({json.dumps({**STATE, 'folders': [FOLDER], 'erase': {**ASK, **more}})}); document.querySelectorAll('#as details').forEach(d => d.open = true)")
            t = text(s)
            assert not KEY.search(t) and "undefined" not in t and "{" not in t and "Invalid" not in t and "NaN" not in t, (name, t)
            both += t
        assert all(x in both for x in there), (name, both)
        assert not any(x in both for x in not_there), (name, both)
        assert not s.js("!!document.querySelector('#as-which, #as-go, #as-done, #as-look')"), "the question stands alone"
        assert s.js("!!document.querySelector('#as-erase')") == (((more.get("n", 1)) > 0) and not more.get("refused")), name
    s.js("language('en')")


def test_the_number_is_typed_and_no_key_presses_the_button(page):
    s = page
    s.js("Aside.ask = () => 0; window.erased = []; post = async (p, b) => { if (b?.do === 'erase') { erased.push(b); const x = new Error('x'); x.key = 'aside.wrong_number'; throw x; } return { ...Aside.s }; }")
    s.js(f"Aside.set({json.dumps({**STATE, 'folders': [FOLDER], 'erase': ASK})})")
    assert s.js("document.querySelector('#as-typed').value") == "" and s.js("document.querySelector('#as-erase').disabled") and "1190" not in s.js("document.querySelector('#as-question').innerHTML")
    red = s.js("[...document.querySelectorAll('#as button')].filter(b => getComputedStyle(b).backgroundColor === 'rgb(179, 38, 30)').map(b => b.id)")
    assert red == ["as-erase"], red
    s.js("document.querySelector('#as-erase').click()")
    s.js("document.querySelector('#as-typed').focus()")
    for c in "1190":
        s.key(c)
    assert s.js("document.querySelector('#as-typed').value") == "1190" and not s.js("document.querySelector('#as-erase').disabled")
    enter(s)
    s.js("document.querySelector('#as-erase').focus()")
    enter(s)
    s.js("document.activeElement.blur()")
    enter(s)
    time.sleep(0.2)
    assert s.js("erased.length") == 0
    s.js("Aside.render(); Aside.render()")               # news that come meanwhile leave the field alone
    assert s.js("document.querySelector('#as-typed').value") == "1190"
    s.click("#as-erase")
    s.wait("erased.length")
    assert s.js("erased") == [{"do": "erase", "look": 9, "typed": "1190"}]
    s.wait("!document.querySelector('#toast').hidden")
    assert "Nothing was deleted" in text(s, "#toast") and s.js("!!document.querySelector('#as-question')")
    # Another question begins with an empty field; leaving the page forgets it.
    s.js(f"Aside.set({json.dumps({**STATE, 'folders': [FOLDER], 'erase': {**ASK, 'id': 10}})})")
    assert s.js("document.querySelector('#as-typed').value") == "" and s.js("document.querySelector('#as-erase').disabled")
    s.js("window.words = []; post = async (p, b) => { words.push(b?.do); return { ...Aside.s, erase: null }; }; go('photos')")
    s.wait("words.includes('erase_no')")
    s.log.clear()


def test_deleting_for_good_from_the_first_press_to_the_last(page, place):
    s = page
    s.click("#as-look")
    s.wait("Aside.job")
    s.wait("!Aside.job && Aside.s.look", 120)
    safe(s, place)
    folder = s.js("Aside.s.look.folders")[0]
    s.click("#as-go")
    s.wait("Aside.job?.do === 'set'")
    s.wait("!Aside.job", 120)
    assert "Can be deleted here from" in text(s) and not s.js("!!document.querySelector('[data-line=erase-tiff]')")
    f = Path(folder) / paths.ASIDE_JOURNAL
    f.write_text(re.sub(r'"when": "20\d\d', '"when": "2001', f.read_text("utf-8")), "utf-8", newline="\n")
    s.js("Aside.ask()")
    s.wait("document.querySelector('[data-line=erase-tiff]')")
    s.click("[data-line=erase-tiff]")
    s.wait("Aside.s.erase", 120)
    assert "Delete 3 TIFFs for good" in text(s) and "can't tell whether these JXLs exist" in text(s)
    s.click("#as-typed")
    s.key("4")
    s.click("#as-erase")
    s.wait("!document.querySelector('#toast').hidden")
    assert "not the number of photos above" in text(s, "#toast") and len(list(Path(folder).rglob("*.tif"))) == 3
    s.js("document.querySelector('#as-typed').value = ''; document.querySelector('#as-typed').focus()")
    s.key("3")
    s.click("#as-erase")
    s.wait("Aside.job?.do === 'erase' || Aside.s.end?.do === 'erase'")
    s.wait("!Aside.job && Aside.s.end?.do === 'erase'", 120)
    assert text(s, "#as-end").startswith("3 TIFFs deleted for good") and not list(Path(folder).rglob("*.tif")) and not s.js("!!document.querySelector('#as-done')")
    s.js("go('history')")
    assert "Deleted 3 TIFFs for good" in text(s, "#hs")
    s.log.clear()

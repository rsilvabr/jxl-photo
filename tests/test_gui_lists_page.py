"""The page of the folder lists (gui/web/lists.js) over the real server and the real scripts: what
somebody sees who never heard of a mode, a preset or a CSV; both languages, small windows, the
keyboard, a drop, and two thousand lines."""
import json
import re
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import engine, others, parts, server  # noqa: E402
from gui.dev import drive  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402
from test_gui_lists import Kit, jxl_of  # noqa: E402
from test_gui_lists_edit import Mine  # noqa: E402
from test_gui_make import tif  # noqa: E402
from test_gui_today import needs, until  # noqa: E402

pytestmark = [pytest.mark.skipif(not EdgeShell.find_browser(), reason="needs Edge"), needs]
LANGS = pytest.mark.parametrize("lang", ["en", "pt"])


class Window(drive.Page):
    """A page over an App of this process: its dialogs answer what a test says."""

    def __init__(self, app, tmp, size=(1200, 860)):
        self.server, url = server.serve(app)
        self.edge = engine.Child([EdgeShell.find_browser(), "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={tmp / 'edge'}", "--no-first-run", "--disable-extensions",
                                  "--enable-unsafe-swiftshader", f"--window-size={size[0]},{size[1]}", "about:blank"])
        port = tmp / "edge" / "DevToolsActivePort"

        def there():
            try:
                return port.read_text().count("\n")
            except OSError:                                                                # not there yet, or being written this instant
                return 0
        until(there, 30)
        self.attach(port.read_text().split()[0])
        self.resize(*size)
        self.cdp("Page.navigate", url=url)
        self.wait("document.documentElement?.dataset.ready")
        self.js("App.state.settings.hinted = true")

    def close(self):
        self.edge.kill()
        self.server.shutdown()
        self.server.server_close()

    def quiet(self):
        """All is counted and checked, and the panel is of the line one is at."""
        self.wait("!Lists.s.doing && (!Lists.d?.lines.length || !Lists.d.checking && !Lists.d.lines.some(Lists.waits) && [Lists.pick, Lists.open].every(id => !id || Lists.rows.get(id)?.r && !Lists.rows.get(id).r.waiting && Lists.rows.get(id).r.way?.n == Lists.line(id).way?.n))")

    def text(self, css="#lists"):
        return self.js(f"$('{css}').innerText").replace("\u00a0", " ")


@pytest.fixture
def win(tmp_path, monkeypatch):
    monkeypatch.setattr(others, "commands", lambda: [])
    k = Kit(tmp_path, monkeypatch)
    w = k.win = Window(k.app, tmp_path)
    yield k
    w.close()
    k.app.close()
    assert not [x for x in w.log if "409" not in x and "400" not in x], w.log


def show(k, lang="pt"):
    k.win.js(f"language('{lang}'); go('lists')")
    k.win.wait("Lists.d || Lists.all.length")


def pick(k, *names, button="#ls-pick"):
    k.picks.append([k.lib / n for n in names])
    k.win.wait("!!document.querySelector('%s')" % button)
    k.win.click(button)
    k.win.wait(f"Lists.d.lines.length >= {len(names)}")
    k.win.quiet()


# --- somebody new -------------------------------------------------------------------------------------------

@LANGS
def test_a_newcomer_from_folders_to_the_look(win, lang):
    w = win.win
    win.photos("2024/a.tif", "2024/Praia/b.tif", "2025/c.tif", "2026/Kyoto/_EXPORT/TIFF16/d.tif", "2026/Kyoto/_EXPORT/Web/e.tif", "2026/raw/f.tif")
    show(win, lang)
    said = [w.text()]
    assert ("Drop the folders of your photos here" if lang == "en" else "Solte aqui as pastas das fotos") in said[0] and w.js("$('#ls-save').disabled")
    pick(win, "2024", "2025", "2026")
    said.append(w.text())
    assert ("3 folders, 5 photos" if lang == "en" else "3 pastas, 5 fotos") in said[1]
    assert w.js("$$('.lrow').map(e => [e.children[0].innerText, e.children[1].innerText.replace(/\\s*(\\d)$/, ' $1'), e.children[2].innerText])") == (
        [["2024", "A new folder beside", "2 photos"], ["2025", "A new folder beside", "1 photo"], ["2026", "In the export folders, from all 6", "2 of 3"]] if lang == "en" else
        [["2024", "Uma pasta nova ao lado", "2 fotos"], ["2025", "Uma pasta nova ao lado", "1 foto"], ["2026", "Nas pastas de exportação, de todas 6", "2 das 3"]])
    w.js("$$('.lrow')[2].focus()")
    w.wait("Lists.row?.name === '2026' && !Lists.row.waiting")
    panel = w.text("#ls-panel")
    said.append(panel)
    assert ("1 is left out: not in a folder _EXPORT." if lang == "en" else "1 fica de fora: não estão em pastas _EXPORT.") in panel and "16B_JXL\\" in panel
    w.click("#ls-only-save")
    w.wait("Lists.s.saved")
    said.append(w.text())
    assert ("is saved. Nothing was converted yet." if lang == "en" else "está salva. Nada foi convertido ainda.") in said[-1] and win.lib.name in said[-1]
    # Not a word of the code, but for the one sentence that says where else the list is.
    where = parts.words()["ls.in_menu"][lang]
    assert where in said[-1]
    for s in said:
        assert not re.search(r"preset|manifest|\bCSV\b|\bJSON\b|row\b|undefined|NaN|\bls\.|\bway\.\w", s.replace(where, ""), re.I), s
    w.click("#ls-see")
    w.wait("App.screen === 'today' && Today.s.busy")
    until(lambda: not win.app.today.busy, 300)


def test_save_and_look_goes_to_sync(win):
    w = win.win
    win.photos("2024/a.tif")
    show(win)
    pick(win, "2024")
    w.click("#ls-save")
    w.wait("App.screen === 'today' && Today.pick === '2024 - JXL masters'", 60)
    until(lambda: not win.app.today.busy, 300)
    w.js("go('lists')")
    assert w.js("[!!$('#ls-saved'), !!$('#ls-see'), $$('.table li').length]") == [True, False, 1]
    assert w.js("[...$$('#rail .go button')].map(b => b.dataset.go)")[:2] == ["today", "lists"]          # right after Sync, wherever that stands


def test_an_open_line(win):
    w = win.win
    win.photos("A/x/_EXPORT/TIFF16/a.tif", "A/x/_EXPORT/Web/b.tif", "A/raw/c.tif", "B/d.tif")
    show(win)
    pick(win, "A", "B")
    w.click(".folders li:first-child .lrow")
    w.wait("$$('#ls .way').length === 6")
    assert w.js("$('#ls .way.on .to').dataset.line") == "export" and w.js("$$('#ls .switch button').map(b => +b.dataset.mode)") == [8, 0, 3, 1, 5, 4, 6, 7]
    # The pointer on a line shows what it would do, and nothing changes; away from it the choice is there again.
    x, y = w.js("(() => { const r = $('#ls [data-line=sub]').getBoundingClientRect(); return [r.x + 20, r.y + 10]; })()")
    w.move(x, y)
    w.wait("$('#ls-panel').innerText.includes('O que aconteceria')")
    assert "JXL_16bits" in w.text("#ls-panel") and w.js("Lists.d.lines[0].way.n") == 6
    w.move(5, 5)
    w.wait("!$('#ls-panel').innerText.includes('O que aconteceria')")
    w.click("#ls [data-mode='7']")
    w.wait("Lists.d.lines[0].way.n === 7")
    w.quiet()
    assert w.js("[$('#ls-way-sub').value, [...$('#ls-way-sub').options].map(o => o.text)]") == ["TIFF16", ["TIFF16 (1 foto)", "Web (1 foto)"]]
    w.click("#ls-same")
    w.wait("$('#ls-unfit')")
    w.js("Lists.at(Lists.d.lines[1].id)")                                                  # looking at another line leaves the open one as it is
    w.wait("$('#ls-panel h2').innerText === 'B'")
    assert w.js("$$('#ls .way').length") == 6 and w.js("$('#ls .way.on .to').dataset.line") == "export"
    w.js("Lists.at(Lists.d.lines[0].id)")
    assert "1 pasta fica como está" in w.text("#ls-panel") and w.js("Lists.d.lines[1].way.n") is None
    # The same page over a flat folder and another place, by Windows' dialog alone.
    win.picks.append(win.lib / "Tudo")
    w.click("#ls [data-line=flat]")
    w.wait("Lists.d.lines[0].way.n === 2")
    w.quiet()
    assert "Tudo" in w.js("$('#ls .way.on').innerText") and w.js("$('#cv') === null || !$('#cv').innerText.includes('Tudo')")
    w.click("#ls-extra")
    w.js("$('#ls-leave').value = 'raw'; $('#ls-leave').dispatchEvent(new Event('change'))")
    w.wait("Lists.row?.leave.length")
    w.quiet()
    assert "não é levado" in w.text("#ls-panel")
    w.click("#ls-out")
    w.wait("Lists.d.lines.length === 1")


@LANGS
@pytest.mark.parametrize("by", ["the panel's button", "a name typed under More"])
def test_what_stays_out_in_the_usual_way(win, lang, by):
    """A new folder beside, and some folders left out of it: said, counted, and it can be saved."""
    w = win.win
    win.photos("2024/a.tif", "2024/raw/b.tif", "2024/TIFF_16bits/c.tif", "2025/d.tif")
    show(win, lang)
    pick(win, "2024", "2025")
    name = "TIFF_16bits" if by.startswith("the panel") else "raw"
    if name == "raw":
        w.click(".folders li:first-child .lrow")
        w.wait("$('#ls-extra')")
        w.click("#ls-extra")
        w.js("$('#ls-leave').value = 'raw'; $('#ls-leave').dispatchEvent(new Event('change'))")
    else:
        w.click("#ls-back-tiffs button")
    w.wait("Lists.d.lines[0].n === 2")
    w.quiet()
    text = w.text("#ls-panel").replace("\n", " ")
    assert ("2 of 3 photos" if lang == "en" else "2 das 3 fotos") in text and ("1 is left out: in a folder with a name that is left out." if lang == "en" else "1 fica de fora: em pastas com um nome que não é levado.") in text
    assert name + "\\" not in text and not w.js("$('#ls-save').disabled")
    w.click("#ls-panel #ls-left-which")
    assert ("c.tif" if name != "raw" else "b.tif") in w.text("#ls-panel")
    w.click("#ls-only-save")
    w.wait("Lists.s.saved")
    assert name in Path(next(iter(win.presets.values()))["last_manifest_path"]).read_text("utf-8-sig")


@LANGS
def test_counting_and_saving_can_be_left(win, lang):
    """A large folder takes its time: the page says that it counts, or checks, and that one may leave meanwhile."""
    w, s = win.win, win.app.lists
    win.photos("A/a.jpg")
    jxl_of(win.lib / "A" / "a.jxl", win.tmp, True)
    show(win, lang)
    win.ask(do="task", task="recover_jpeg")
    w.wait("$('#ls-task').value === 'recover_jpeg'")
    ask, judge, go = s.planner.ask, s.judge.ask, []
    s.planner.ask = lambda folder, **q: (until(lambda: go), ask(folder, **q))[1]
    win.picks.append([win.lib / "A"])
    w.click("#ls-pick")
    w.wait("$('#ls-counting')")
    leave = "You can leave this page meanwhile." if lang == "en" else "Dá para sair desta página enquanto isso."
    assert leave in w.text("#ls-counting")
    at = w.js("$('.lrow').getBoundingClientRect().top")
    w.js("go('photos')")
    go.append(1)
    until(lambda: win.d["lines"][0]["n"] is not None)
    w.js("go('lists')")
    w.quiet()
    assert not w.js("$('#ls-counting')") and w.js("$$('.lrow').length") == 1 and w.js("$('.lrow').getBoundingClientRect().top") == at      # nothing moves under the pointer
    win.way("A", 8)                                                                        # beside the packed ones, where the JPEG is there already
    w.wait("$('#ls-slow') && Lists.d.ready")
    assert ("built anew to be compared" if lang == "en" else "montado de novo para comparar") in w.text("#ls-slow")
    s.judge.ask = lambda folder, words, tell=lambda x: None: (until(lambda: len(go) > 1), judge(folder, words, tell))[1]
    w.click("#ls-only-save")
    w.wait("$('#ls-saving')")
    assert leave in w.text("#ls-panel")
    w.js("go('photos')")
    go.append(2)
    until(lambda: win.s["saved"] and not win.s["doing"])
    assert w.js("App.screen") == "photos"
    w.js("go('lists')")
    w.wait("$('#ls-saved')")


def test_a_list_thrown_away_leaves_nothing_on_the_next(win):
    w = win.win
    win.photos("Old/x/secret.tif", "New/a.tif")
    show(win)
    pick(win, "Old")
    w.wait("$('#ls-panel').innerText.includes('Old')")
    win.app.lists.planner.ask = lambda folder, _ask=win.app.lists.planner.ask, **q: (time.sleep(1.5), _ask(folder, **q))[1]      # a slow disk
    win.ask(do="drop_draft")
    win.picks.append([win.lib / "New"])
    win.ask(do="pick")
    w.wait("$('.lrow .nm')?.innerText === 'New'")
    assert "Old" not in w.text("#ls-panel") and "x\\" not in w.text("#ls-panel")
    w.quiet()
    assert "New - JXL masters" in w.text("#ls-panel")


def test_what_stands_against_it_is_on_the_line(win):
    w = win.win
    win.photos("A/in/a.tif", "B/_EXPORT/Adobe/b.tif")
    show(win)
    pick(win, "A", "A/in", "B")
    assert w.js("$('#ls-save').disabled") and "2 linhas precisam de um acerto" in w.text("#ls-panel")
    assert w.js("$$('.says-why').length") == 2 and "2 pedem um olhar." in w.text()
    w.click("#ls-look .link")
    assert w.js("$$('.lrow').length") == 2
    win.app.lists.first = 0
    win.ask(do="out", ids=[win.line("in")["id"]])
    win.way("B", 7, "TIFF16")
    w.wait("$('.says-why')?.innerText.includes('Adobe')")
    w.js("Lists.at(Lists.d.lines.find(x => x.name === 'B').id)")
    w.wait("$('#ls-use')")
    assert "Nenhuma foto em _EXPORT\\TIFF16. Há 1 TIFF em _EXPORT\\Adobe." in w.text() and w.js("$('.ct.look').innerText") == "0 das 1"
    w.click("#ls-use")
    w.wait("!$('.says-why')")
    w.quiet()
    assert not w.js("$('#ls-save').disabled")


def test_a_drop_on_this_page_makes_lines(win):
    w = win.win
    for n in ("2024/a.tif", "2025/b.tif"):               # (whole ones: Photos asks for their small picture)
        tif(win.lib / n)
    win.app.shell.dropped = lambda names: [str(win.lib / n) for n in names]
    drop = "(() => { const d = new DataTransfer(); for (const n of %s) d.items.add(new File([], n)); window.dispatchEvent(new DragEvent('drop', { dataTransfer: d, bubbles: true, cancelable: true })); })()"
    show(win)
    w.js(drop % json.dumps(["2024", "2025"]))
    w.wait("Lists.d.lines.length === 2")
    assert w.js("App.screen") == "lists" and win.app.col is None
    w.js("go('photos')")                                                                   # anywhere else it is as it was
    w.js(drop % json.dumps(["2024"]))
    w.wait("App.photos?.done")
    assert w.js("Lists.d.lines.length") == 2


def test_the_name_and_the_choices(win):
    w = win.win
    win.photos("M/a.tif", "M/b.jxl")
    win.write({"presets": {"Eventos": {"last_output_mode": "0", "last_input_dir": "D:\\x"}}})
    show(win)
    pick(win, "M")
    w.click("#ls-rename")
    w.js("$('#ls-name').value = 'Eventos'")
    w.js("$('#ls-name').blur()")
    w.wait("$('#ls-taken')")
    assert "Este vai se chamar Eventos 2." in w.text()
    w.js("$('#ls-d').value = '0.5'; $('#ls-d').dispatchEvent(new Event('change'))")
    w.wait("Lists.d.opts.d === .5")
    assert "Acima de 0,1 isto é uma cópia, não um master: guarde os TIFFs." in w.text() and w.js("Lists.s.draft.name") == "Eventos"
    w.js("$('#ls-d').value = 'other'; $('#ls-d').dispatchEvent(new Event('change'))")
    w.js("$('#ls-typed').value = '0,33'; $('#ls-typed').dispatchEvent(new Event('change'))")
    w.wait("Lists.d.opts.d === .33")
    w.js("$('#ls-task').value = 'derive_jxl'; $('#ls-task').dispatchEvent(new Event('change'))")
    w.wait("Lists.d.task === 'derive_jxl'")
    w.quiet()
    assert w.js("[$('#ls-long').value, $('#ls-icc').value, $('#ls-sharpen').value, $('.lrow .ct').innerText]") == ["3072", "srgb", "screen", "1 foto"]
    w.click("#ls-only-save")
    w.wait("Lists.s.saved")
    assert "Eventos 2" in win.presets and win.presets["Eventos"] == {"last_output_mode": "0", "last_input_dir": "D:\\x"}


def test_a_list_that_is_not_saved_yet_waits(win):
    w = win.win
    win.photos("A/a.tif", "B/b.tif")
    show(win)
    pick(win, "A")
    w.click("#ls-only-save")
    w.wait("$('#ls-new')")
    w.click("#ls-new")
    w.wait("$('#ls-pick')")
    pick(win, "B")
    w.js("go('photos'); go('lists')")
    assert w.js("$$('.lrow').length") == 1
    w.click("#ls-back")
    assert "ainda não foi salva" in w.text() and not w.js("$('#ls-new')")
    w.click("#ls-throw")
    assert w.js("Lists.d.lines.length") == 1                                               # asked first
    w.click("#ls-throw")
    w.wait("!Lists.d")
    w.click("#ls-forget")
    w.click("#ls-forget")
    w.wait("!Lists.all.length", 60)
    assert win.presets == {}


# --- a list that is there ------------------------------------------------------------------------------------------

@LANGS
def test_the_users_own_list_opened_and_changed_after_a_yes(win, lang):
    w = win.win
    win.photos("2024/a.tif", "2025/b.tif", "2026/c.tif")
    mine = Mine(win, text=f"Source,Destination,Mode,Direction\n{win.lib}\\2024,,3,tiff2jxl\n{win.lib}\\2025,,3,tiff2jxl\n{win.lib}\\2026,,3,tiff2jxl\n")
    win.app.today.tell()
    show(win, lang)
    w.wait("$$('.table li').length === 1")
    assert ("a file of yours" if lang == "en" else "arquivo seu") in w.text()
    w.js("$('.table li .link').click()")
    w.wait("Lists.d?.mode === 'view'")
    w.quiet()
    assert not w.js("$('#ls-pick') || $('#ls-save') || $('.folders .check')") and w.js("$('#ls-task').disabled && $('#ls-d').disabled")
    assert ("not counted" if lang == "en" else "não contada") in w.text()
    w.js("$('#ls-yes').focus()")                                                           # by the keyboard alone: the second press is the yes, and it goes on in the list
    w.key(" ")
    assert w.js("document.activeElement.id") == "ls-yes"
    assert ("a dated copy of the file is put beside it first" if lang == "en" else "antes uma cópia do arquivo, com data, fica ao lado dele") in w.text("#ls-panel") and mine.now == mine.text
    assert w.js("Lists.d.mode") == "view"                                                  # asked first
    w.key(" ")
    w.wait("Lists.d.mode === 'change'")
    w.wait("document.activeElement === $('#ls .lrow')")
    w.quiet()
    w.click(".folders li:nth-child(2) .lrow")
    w.wait("$$('#ls .way').length === 6")
    w.quiet()
    w.click("#ls [data-mode='8']")
    w.wait("Lists.d.lines[1].way.n === 8 && Lists.d.ready")
    w.click("#ls-only-save")
    w.wait("Lists.s.saved")
    assert [i for i, (a, b) in enumerate(zip(mine.text.split("\n"), mine.now.split("\n"), strict=True)) if a != b] == [2] and len(mine.copies) == 1
    w.js("go('today'); Today.pick = 'MASTERS'; Today.render()")                            # and the way there from its card
    w.click("#td-list")
    w.wait("App.screen === 'lists' && Lists.d?.mode === 'change'")


def test_the_panel_after_a_run(win):
    """The page is left open, nobody presses anything: what the panel says is of after the run."""
    w = win.win
    win.photos("2024/1.tif", "2024/2.tif")
    show(win)
    pick(win, "2024")
    win.way("2024", 3)
    w.wait("Lists.row?.tree.reduce((n, x) => n + x.new, 0) === 2")
    (win.lib / "2024" / "JXL_16bits").mkdir()
    (win.lib / "2024" / "JXL_16bits" / "1.jxl").write_bytes(b"")
    win.app.lists.run_over()
    w.wait("Lists.row.tree.reduce((n, x) => n + x.new, 0) === 1 && $('#ls-named')", 20)
    w.quiet()
    assert w.js("Lists.d.lines[0].way.n") == 3 and not w.js("$('#ls-save').disabled")


@LANGS
def test_what_is_said_of_files_that_are_there(win, lang):
    """A list that made something keeps its distance; a file of the same name is never called the photo's own; a cell that goes is
    counted beside Save, and one that nobody knows keeps the line in its way; a list of a deleted preset has all lines on."""
    w, en, L = win.win, lang == "en", str(win.lib)
    win.photos("A/_FINAL/T/1.tif", "B/2.tif", "C/3.tif", "D/4.tif", "B/JXL_16bits/2.jxl", "B/2.jxl", "T/x.jxl")
    lines_ = ["Source,Destination,Mode,Direction,ExportMarker,ExportSubfolder", f"{L}\\A,,7,tiff2jxl,_FINAL,T", f"{L}\\B,,3,tiff2jxl", f"{L}\\D,{L}\\Dx,0,tiff2jxl", ""]
    Mine(win, text="\n".join(lines_))
    p = win.app.today.by_name("MASTERS")
    win.app.today.switch([("MASTERS", [win.app.today.keys_of(p)[1]], False)])
    show(win, lang)
    win.ask(do="open", name="MASTERS")
    win.ask(do="change", yes=True)
    until(lambda: win.d["locked"])
    w.js("Lists.view = 'edit'; Lists.render()")
    w.quiet()
    says = w.text()
    assert ("For others, make another list of these folders." if en else "Para outros, faça outra lista com estas pastas.") in says and w.js("[$('#ls-d').disabled, $('#ls-e').disabled]") == [True, False]
    w.click(".folders li:nth-child(2) .lrow")
    w.wait("$('#ls-there') && $('#ls-off')")
    doubt = "same name" if en else "mesmo nome"
    assert w.text("#ls-there") == ("1 is there already." if en else "1 já está lá.") and doubt not in w.text() + w.text("#ls-panel")      # the line stands as in the file: no doubt without a reason
    win.way("B", 8)
    w.wait("$('#ls-named')")                                                               # it goes where such a file lies already
    panel = w.text("#ls-panel")
    assert doubt in panel and ("1 has a file of the same name there already, and it can't be told whose it is. It does not count as done." if en else "1 já tem lá um arquivo com o mesmo nome, e não dá para dizer de quem ele é. Não conta como feita.") in panel
    assert ("Changing it here does not turn it on." if en else "Mudar aqui não a liga.") in panel and not w.js("$('#ls-there')")
    win.way("B", 3)
    w.click(".folders li:nth-child(3) .lrow")
    w.wait("$('#ls-cells')")
    assert "Destination" in w.text("#ls-cells") and w.js("$$('#ls .way').length") == 0 and w.js("!!$('#ls-out')")
    w.click(".folders li:nth-child(1) .lrow")
    w.wait("$('#ls-kept')")
    assert "ExportMarker" in w.text("#ls-kept") and not w.js("$('#ls-loses')")
    win.way("A", 3)
    w.wait("$('#ls-loses')")
    assert ("1 line loses ExportMarker when the list is saved" if en else "1 linha perde ExportMarker ao salvar") in w.text("#ls-loses")
    w.wait("!$('#ls-kept')")
    assert ("First a dated copy" if en else "Antes, uma cópia do arquivo") in w.text("#ls-copy")
    w.click("#ls-other-recipe")
    w.wait("Lists.d.mode === 'like' && !$('#ls-d').disabled")
    win.write({"presets": {}})
    win.app.today.read()
    win.ask(do="again", ids=[])
    w.wait("$('#ls-fresh')")
    assert ("All the folders will be on in it." if en else "Todas as pastas ficam ligadas nela.") in w.text("#ls-panel")
    w.click("#ls-fresh")
    w.wait("$('#ls-fresh-on')")
    w.quiet()
    assert "MASTERS" in w.text("#ls-fresh-on") and not w.js("Lists.d.lines.some(x => x.off)")
    # A folder that is chosen by hand, and has files in it.
    win.picks.append(win.lib / "T")
    win.ask(do="flat", ids=[win.line("A")["id"]])
    w.js("Lists.at(Lists.d.lines[0].id)")
    w.wait("$('#ls-others')")
    assert ("There are other files in T already." if en else "Já há outros arquivos em T.") in w.text("#ls-others")


def test_many_lines_ticked(win):
    w = win.win
    names = [f"e{i}" for i in range(8)]
    win.photos(*[f"{n}/_EXPORT/T/a.tif" for n in names[:6]], *[f"{n}/a.tif" for n in names[6:]])
    show(win)
    pick(win, *names)
    box = lambda n: f".folders li:nth-child({n}) .check i"
    w.click(box(2))
    w.wait("$('#ls-bar')")
    x, y = w.js(f"(() => {{ const r = $('{box(8)}').getBoundingClientRect(); return [r.x + 8, r.y + 8]; }})()")
    w.mouse("mousePressed", x, y, button="left", clickCount=1, buttons=1, modifiers=8)      # with Shift: a range
    w.mouse("mouseReleased", x, y, button="left", clickCount=1, modifiers=8)
    w.wait("Lists.ticked.size === 7 && Lists.many?.r?.n === 7 && Lists.many.r.info.names.marker")
    assert w.js("$$('#ls .way').length") == 6 and w.js("$$('#ls .way.on').length") == 0 and "Hoje cada uma vai de um jeito" in w.text("#ls-panel")
    assert "nome de cada uma - JXL masters" in w.text() and w.js("$$('#ls .goes .to[tabindex=\"0\"]').length") == 1
    w.click("#ls [data-mode='6']")
    w.wait("Lists.d.undo")
    w.quiet()
    assert w.js("Lists.d.lines.map(x => x.way.n)") == [7, 6, 6, 6, 6, 6, None, None]
    assert "2 pastas ficam como estão" in w.text("#ls-panel") and "5 pastas" in w.text("#ls-panel")
    w.click("#ls-undo")
    w.wait("!Lists.d.undo")
    w.click("#ls-tick-all")
    assert w.js("Lists.ticked.size") == 8
    w.click("#ls-tick-done")
    assert w.js("!$('#ls-bar') && Lists.ticked.size === 0")
    w.click(box(1))
    w.click("#ls-out-many")
    w.wait("Lists.d.lines.length === 7 && !$('#ls-bar')")


def test_what_was_not_saved_is_there_again(win, tmp_path):
    w = win.win
    win.photos("A/a.tif", "B/b.tif")
    show(win)
    pick(win, "A", "B")
    until(lambda: win.app.lists.shelf.was)
    w.close()
    win.begin()
    w = win.win = Window(win.app, tmp_path / "again")
    show(win)
    w.wait("$('#ls-restored')")
    w.quiet()
    assert "Está como você deixou" in w.text() and w.js("$$('.lrow').length") == 2 and not w.js("$('#ls-save').disabled")
    w.click("#ls-throw")
    w.click("#ls-throw")
    w.wait("Lists.d && !Lists.d.lines.length")


def test_copies_of_masters_from_the_table(win):
    w = win.win
    win.photos("A/a.tif")
    show(win)
    pick(win, "A")
    w.click("#ls-only-save")
    w.wait("$('#ls-copies')")
    win.photos("A - JXL masters/a.jxl")
    w.click("#ls-copies")
    w.wait("Lists.d?.task === 'derive_jxl' && Lists.d.lines.length")
    w.quiet()
    assert w.js("$('.lrow .nm').innerText") == "A - JXL masters" and w.js("$('.lrow .ct').innerText") == "1 foto" and "A - Smaller copies" in w.text()


# --- how it looks ----------------------------------------------------------------------------------------------

def overflows(w):
    """What runs out of its box, or out of the window, in the page and the panel."""
    return w.js("""(() => { const out = []; for (const e of $$('#lists *')) { const r = e.getBoundingClientRect(); if (!r.width || getComputedStyle(e).visibility === 'hidden') continue;
        const p = e.closest('.panel, .stage').getBoundingClientRect(); if (r.right > p.right + 1 || r.left < p.left - 1) out.push(e.outerHTML.slice(0, 120)); } return out.slice(0, 5); })()""")


@LANGS
def test_nothing_runs_out_of_a_small_window(win, lang):
    w = win.win
    win.photos("Uma pasta com um nome bem comprido para uma lista/x/_EXPORT/TIFF16/a.tif", "2025 京都 [final] 100%/_EXPORT/TIFF 16 bits Adobe RGB (1998) finais/b.tif", "C/c.tif")
    show(win, lang)
    pick(win, "Uma pasta com um nome bem comprido para uma lista", "2025 京都 [final] 100%", "C")
    w.click(".folders li:nth-child(2) .lrow")
    w.wait("$$('#ls .way').length === 6")
    for size in ((1000, 640), (1200, 860), (900, 600)):
        for large in ("false", "true"):
            w.resize(*size)
            w.js(f"textSize({large})")
            assert overflows(w) == [], (size, large)
            assert w.js("$('#rail').scrollHeight <= innerHeight && $('#rail .go').getBoundingClientRect().bottom <= $('#rail > button').getBoundingClientRect().top")
            assert w.js("(() => { const r = $('#ls-save').getBoundingClientRect(); return r.bottom <= innerHeight; })()")
            w.js("Lists.tick(Lists.d.lines[0].id, true)")
            w.wait("Lists.many?.r")
            assert overflows(w) == [], (size, large, "ticked")
            w.js("Lists.tick(Lists.d.lines[0].id, false)")
    w.js("textSize(false)")
    w.resize(1000, 640)
    w.js("$('#rail .go').append(...[...$$('#rail .go button')].slice(0, 1).map(b => b.cloneNode(true)))")       # and there is room for one tab more
    assert w.js("$('#rail .go').getBoundingClientRect().bottom <= $('#rail > button').getBoundingClientRect().top")


def test_by_keyboard(win):
    w = win.win
    win.photos("A/a.tif", "B/b.tif")
    show(win)
    pick(win, "A", "B")
    w.js("$('.lrow').focus()")
    w.key(" ")
    w.wait("$$('#ls .way').length === 6")
    assert w.js("document.activeElement.className").startswith("lrow")                     # it stays where it was
    w.js("$('#ls .way.on .to').focus()")
    w.key("ArrowDown", code=40)
    w.wait("Lists.d.lines[0].way.n === 8")
    w.quiet()
    assert w.js("document.activeElement.dataset.line") == "beside"
    w.key("ArrowUp", code=38)
    w.wait("Lists.d.lines[0].way.n === null")


def test_two_thousand_lines(win):
    w = win.win
    for i in range(2000):
        win.photos(f"{i // 100:02}/e{i:04}/a.tif")
    show(win)
    t = time.time()
    win.picks.append([win.lib / f"{i // 100:02}" / f"e{i:04}" for i in range(2000)])
    w.click("#ls-pick")
    w.wait("Lists.d.lines.length === 2000 && $$('.lrow').length === 2000", 60)
    slow = w.js("(() => { const t = performance.now(); Lists.draw(); document.body.offsetHeight; return performance.now() - t; })()")
    w.wait("!Lists.d.lines.some(Lists.waits) && !Lists.d.checking", 300)
    print(f"2000 lines: counted and checked in {time.time() - t:.0f} s, drawn in {slow:.0f} ms")
    assert slow < 600 and w.js("$('#ls-count').innerText") == "2.000 pastas, 2.000 fotos" and not w.js("$('#ls-save').disabled")
    w.js("$('#ls-find').value = 'e0777'; $('#ls-find').dispatchEvent(new Event('input'))")
    assert w.js("$$('.lrow').length") == 1

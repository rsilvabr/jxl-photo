"""The window in Japanese: the texts that lie apart, what stands between two
pieces of a sentence, dates and numbers, and the look of the page. The Japanese
in here is invented; the real one is in gui/web/strings/ja."""
import json
import re
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
pytest.importorskip("imagecodecs")

import japanese  # noqa: E402

from gui import app as gui_app  # noqa: E402
from gui import parts, paths, server, shell  # noqa: E402
from gui.dev import drive  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402

needs_edge = pytest.mark.skipif(not EdgeShell.find_browser() or not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs a browser and the tools")


# --- the texts ---------------------------------------------------------------------------------------------------

def laid(folder, ja, en=None):
    (folder / "ja").mkdir(parents=True)
    en = en or {"a": "{n} photos in <b>{a}</b>", "a.one": "1 photo in <b>{a}</b>", "b": "Stop"}
    (folder / "x.json").write_text(json.dumps({k: {"en": v, "pt": v} for k, v in en.items()}), "utf-8")
    (folder / "y.json").write_text('{"z": {"en": "Go", "pt": "Ir"}}', "utf-8")
    (folder / "ja" / "x.json").write_text(json.dumps(ja), "utf-8")
    return folder


def test_the_japanese_that_is_there_is_right():
    assert japanese.wrong() == []


def test_what_is_still_said_in_english(capsys):
    """Only said, as long as japanese.WHOLE is not set."""
    no, other = japanese.missing(), japanese.changed()
    with capsys.disabled():
        print(f"\n{len(no)} texts of the window have no Japanese, {len(other)} are for another English: python tools/japanese.py --keys")
    assert not japanese.WHOLE or not no and not other, no + other


def test_a_key_without_japanese_has_none(tmp_path):
    w = parts.words(laid(tmp_path / "s", {"b": "停止", "a": "", "gone": "無い"}))
    assert w["b"] == {"en": "Stop", "pt": "Stop", "ja": "停止"} and "ja" not in w["a"] and "gone" not in w and set(w) == {"a", "a.one", "b", "z"}
    assert "ja" not in json.dumps(parts.words(tmp_path / "s" / "ja" / "none"))           # and a folder without any is one too


def test_a_text_twice_is_refused(tmp_path):
    d = laid(tmp_path / "s", {"b": "停止"})
    (d / "ja" / "y.json").write_text('{"b": "中止"}', "utf-8")
    with pytest.raises(parts.Twice, match="b is in ja/x.json and in ja/y.json"):
        parts.words(d)
    (d / "ja" / "y.json").write_text('{"z": "中止", "z": "実行"}', "utf-8")
    with pytest.raises(parts.Twice, match="y.json: z"):
        parts.words(d)


@pytest.mark.parametrize("ja,says", [
    ({"a": "<b>{a}</b> に {n} 枚", "a.one": "<b>{a}</b> に {n} 枚", "b": "停止"}, []),
    ({"a": "<b>{a}</b> に写真"}, ["a: {n} in one of the two only"]),
    ({"b": "{n} 停止"}, ["b: {n} in one of the two only"]),
    ({"a": "{a} に {n} 枚"}, ["a: </b> <b> in one of the two only"]),
    ({"b": " "}, ["b: is empty"]),
    ({"z": "実行"}, ["z: is in ja/x.json, its English in y.json"]),
    ({"q": "何"}, ["q: there is no such key"]),
    ({"e": "スキャン {n} 枚{e}", "e.mine": "はそのままです。", "e.free": "。そのままです。"}, []),
    ({"e.mine": "そのままです。"}, ["e.mine: ends the sentence of e, so it begins with 。 or は and has a 。 at its end"])])
def test_what_is_wrong_is_named(tmp_path, ja, says):
    en = {"a": "{n} photos in <b>{a}</b>", "a.one": "1 photo in <b>{a}</b>", "b": "Stop", "e": "{n} scans{e}", "e.mine": " stay.", "e.free": ". They stay."}
    assert japanese.wrong(laid(tmp_path / "s", ja, en)) == says


def test_a_text_whose_english_changed_is_named(tmp_path):
    d, seen = laid(tmp_path / "s", {"a": "<b>{a}</b> に {n} 枚", "b": "停止"}), tmp_path / "seen.json"
    assert japanese.changed(d, seen) == ["a", "b"] and japanese.missing(d) == ["z"]         # a.one needs none beside a
    japanese.note((), d, seen)
    assert japanese.changed(d, seen) == []
    (d / "x.json").write_text((d / "x.json").read_text("utf-8").replace("Stop", "Stop now").replace("photos in", "pictures in"), "utf-8")
    assert japanese.changed(d, seen) == ["a", "b"]
    japanese.note(["b"], d, seen)
    assert japanese.changed(d, seen) == ["a"]


# --- which language ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("number,lang", [(0x0411, "ja"), (0x0416, "pt"), (0x0816, "pt"), (0x0409, "en"), (0x0804, "en"), (0x0407, "en")])
def test_the_window_opens_in_the_language_of_windows(monkeypatch, number, lang):
    import ctypes

    class Kernel:
        GetUserDefaultUILanguage = staticmethod(lambda: number)
    monkeypatch.setattr(ctypes, "windll", type("W", (), {"kernel32": Kernel}))
    assert server.system_language() == lang


def test_japanese_is_kept_as_the_choice(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    a = server.App(shell.NoShell())
    try:
        a.call("settings", {"lang": "ja"})
        a.call("settings", {"lang": "zh"})
        assert a.settings["lang"] == "ja" and server.App(shell.NoShell()).settings["lang"] == "ja"
        # What is said before there is a page: its Japanese, else its English.
        said = []
        monkeypatch.setattr("ctypes.windll", type("W", (), {"user32": type("U", (), {"MessageBoxW": staticmethod(lambda h, text, *k: said.append(text))})}))
        for w in ({"en": "No", "pt": "Não", "ja": "いいえ"}, {"en": "No", "pt": "Não"}):
            monkeypatch.setattr(parts, "words", lambda: {"win.x": w})
            gui_app.tell(a, "x")
        assert said == ["いいえ", "No"]
    finally:
        a.close()


# --- the page ----------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def page(tmp_path_factory):
    from PIL import Image
    d = tmp_path_factory.mktemp("ja")
    Image.new("RGB", (640, 480), (90, 120, 60)).save(d / "a.jpg")
    (d / "data").mkdir()
    (d / "data" / "settings.json").write_text('{"lang": "ja", "hinted": true}', "utf-8")
    with drive.Session([d], data=d / "data", size=(1366, 768)) as s:
        s.wait("App.photos?.done")
        yield s
        left = [x for x in s.log if not re.search(r"/api/thumb\?id=j\d", x)]      # (the thirty invented photos have no small picture)
        assert not left, left


def says(page, text):
    return page.js(f"(() => {{ const was = App.words; App.words = {{...was, 'x.a': {{en: '{{n}} photos', ja: '{{n}} 枚'}}, 'x.a.one': {{en: '1 photo'}}, 'x.b': {{en: 'Only English'}}, 'x.d': {{en: 'x', ja: '{{a}} は'}}, "
                   f"'x.c': {{en: 'x', ja: '4〜5 段'}}, 'time.h': {{en: '', ja: '{{h}} 時間 {{m}} 分'}}, 'when.at': {{en: '', ja: '{{d}} {{h}}'}}, 'when.today': {{en: '', ja: '今日'}}}}; try {{ return {text}; }} finally {{ App.words = was; }} }})()")


@needs_edge
def test_the_page_is_in_japanese(page):
    assert page.js("[App.lang, document.documentElement.lang, locale(), $('#set-lang .on').textContent]") == ["ja", "ja", "ja-JP", "日本語"]
    assert says(page, "[t('x.a', {n: 1234}), t('x.a', {n: 1}), t('x.b'), t('x.c'), t('x.none')]") == ["1,234\u00a0枚", "1\u00a0枚", "Only English", "4\u2060〜\u20605\u00a0段", "x.none"]
    assert says(page, "[t('x.d', {a: '15\u00a0秒'}), t('x.d', {a: 'Masters'})]") == ["15\u00a0秒は", "Masters\u00a0は"]      # the number and its counter in one line


@needs_edge
def test_what_stands_between_two_pieces(page):
    assert says(page, "[listed(['A', 'B', 'C']), ['A', 'B'].join(comma()), ['A', 'B'].join(periods()) + period() + gap() + 'C']") == ["A、\u200bB、\u200bC", "A、\u200bB", "A。B。C"]
    page.js("language('en')")
    try:
        assert page.js("[listed(['A', 'B', 'C']), ['A', 'B'].join(comma()), ['A', 'B'].join(periods()) + period() + gap() + 'C']") == ["A, B, and C", "A, B", "A. B. C"]
    finally:
        page.js("language('ja')")


@needs_edge
def test_dates_numbers_sizes_and_times(page):
    at = "new Date(2020, 11, 5, 15, 7) / 1000"
    assert says(page, f"[when({at}), num(1234.5, 1), bytes(3.4 * 2 ** 30), duration(3 * 3600 + 5 * 60), dist(0.3)]") == ["2020年12月5日 15:07", "1,234.5", "3.4\u00a0GB", "3\u00a0時間 5\u00a0分", "0.3"]
    assert re.fullmatch(r"今日 \d{1,2}:\d\d", says(page, "when(Date.now() / 1000)"))


@needs_edge
def test_a_number_from_the_japanese_keyboard(page):
    assert page.js("['０．１', '０。３', '０，５', '３', '1.5', '三'].map(x => { const v = typed(x); return isNaN(v) ? null : v; })") == [0.1, 0.3, 0.5, 3, 1.5, None]
    # Enter that takes what the input proposes ends nothing.
    assert page.js("""(() => { const i = document.createElement('input'), got = []; document.body.append(i); i.addEventListener('keydown', e => got.push(e.isComposing));
        for (const isComposing of [true, false]) i.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', isComposing, bubbles: true})); i.remove(); return got; })()""") == [False]


@needs_edge
def test_no_chinese_shapes_and_no_word_cut_in_two(page):
    """The font is named, wherever a rule of the page names one of its own."""
    fonts = page.js("""(() => { const l = [...document.querySelectorAll('body, body *')], bad = l.filter(e => !/"?Yu Gothic UI"?/.test(getComputedStyle(e).fontFamily)); return [l.length, bad.map(e => e.nodeName + '.' + e.className + '#' + e.id)]; })()""")
    assert fonts[0] > 100 and fonts[1] == []
    assert page.js("(s => [s.lineBreak, s.wordBreak])(getComputedStyle($('#rail')))") == ["strict", "auto-phrase"]
    page.js("language('en')")
    try:
        assert page.js("[$('#set-lang [data-v=ja]'), document.body].map(e => /Yu Gothic UI/.test(getComputedStyle(e).fontFamily))") == [True, False]
    finally:
        page.js("language('ja')")


@needs_edge
def test_where_a_line_may_end(page):
    got = page.js("['4〜5 段', '切り替えて見比べる', '書き出し直した写真', 'JXL、TIFF、{a}、写真', 'はい、もう一度'].map(whole)")
    assert got == ["4\u2060〜\u20605\u00a0段", "切り\u2060替えて見\u2060比べる" if "見\u2060" in got[1] else "切り\u2060替えて見比べる", "書き\u2060出し\u2060直した写真", "JXL、\u200bTIFF、\u200b{a}、写真", "は\u2060い\u2060、も\u2060う\u2060一\u2060度"]
    # What a preset makes, without a profile: no comma is left over (today.js: what).
    says = page.js("Today.what({origin: 'jxl', dest: 'jxl', distance: 0.7, rows: [{size: 'long:3072', icc: 'none'}]})")
    assert "3072" in says and not re.search("、\u200b?、|、\u200b?$", says)


# --- the question when the window is closed (in every language) --------------------------------------------------

@needs_edge
@pytest.mark.parametrize("lang,cut,made,stay,convert", [
    ("en", "What is done stays done; the other photos stay where they are.", "They are made the next time.", "Keep going", "Keep converting"),
    ("pt", "O que foi feito fica feito; as outras fotos ficam onde estão.", "Elas são feitas na próxima vez.", "Continuar", "Continuar convertendo")])
def test_closing_says_what_is_so(page, lang, cut, made, stay, convert):
    """What is not moved or deleted is not done by itself the next time; and who writes a new name down converts nothing."""
    ask = "(() => { emit('closing', {}); const r = [$('#closing-cut p').textContent, $('#closing-stay').textContent]; $('#closing').close(); return r; })()"
    page.js(f"language('{lang}')")
    try:
        said, button = page.js(ask)
        assert said.endswith(made) and button == convert
        page.js("window.job = Object.getOwnPropertyDescriptor(Aside, 'job'); Object.defineProperty(Aside, 'job', { configurable: true, get: () => ({ do: 'erase' }) })")
        said, button = page.js(ask)
        assert said.endswith(cut) and made not in said and button == stay
        page.js("job ? Object.defineProperty(Aside, 'job', job) : delete Aside.job; window.job = Object.getOwnPropertyDescriptor(Renamed, 'job'); Object.defineProperty(Renamed, 'job', { configurable: true, get: () => ({}) })")
        said, button = page.js(ask)
        assert said.endswith(cut) and button == stay
    finally:
        page.js("job ? Object.defineProperty(Renamed, 'job', job) : delete Renamed.job; language('ja')")


@needs_edge
@pytest.mark.parametrize("large", [False, True])
def test_the_word_for_a_packed_jpeg_is_whole_under_the_smallest_photo(page, large):
    """元 JPEG に戻せる has no short form: the megapixels and the size give way for it."""
    page.js(f"go('photos'); textSize({str(large).lower()}); window.was = App.photos.items; App.kinds = new Set(['jxl']); "
            "App.photos = {...App.photos, turn: 77, items: Array.from({length: 30}, (_, n) => ({...was[0], id: 'j' + n, name: n + '.jxl', kind: 'jxl', treat: 'jpeg', w: 1000, h: 3000}))}; Photos.render(); Grid.size(Grid.LOW)")
    try:
        ask = ("(() => { const c = $('#grid .cell[data-id]'), w = c && $('.word', c); if (!w) return null; const r = w.getBoundingClientRect(), b = c.getBoundingClientRect(); return [w.textContent, r.left >= b.left - .5 && r.right <= b.right + .5 && r.top < $('.facts', c).getBoundingClientRect().bottom - 3, b.width]; })()")
        for _ in range(100):                                                    # (the grid is drawn once more when the sizes are known)
            got = page.js(ask)
            if got and got[1]:
                break
            time.sleep(.05)
        text, whole, wide = got
        assert text.replace("\u00a0", " ") == parts.words()["photos.jpeg_in"]["ja"] and whole and wide < 100
    finally:
        page.js("textSize(false); App.photos = {...App.photos, items: was}; App.kinds = new Set(['jpeg']); Grid.size(0); Photos.render()")


def test_a_word_in_latin_letters_and_what_follows_it_stay_on_one_line():
    js = (paths.WEB_DIR / "core.js").read_text("utf-8")
    assert "([A-Za-z]) (?=[はがをにのでともへや])" in js and '.replace(/ \\/ /g, "\\u00a0/\\u00a0")' in js      # JXL は, 3 / 12

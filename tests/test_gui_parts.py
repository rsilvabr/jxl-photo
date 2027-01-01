"""The page and the server are put together from parts, one or more for each page
of the window: that nothing is there twice, nothing is forgotten, and that a page
more is a file more and one line."""
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
pytest.importorskip("imagecodecs")

from gui import calls, parts, paths, server, shell  # noqa: E402

PAGES = sorted((paths.WEB_DIR / "pages").glob("*.html"))


# --- the words ---------------------------------------------------------------------------------------------------

def test_no_word_is_there_twice():
    said = [k for f in paths.STRINGS_DIR.glob("*.json") for k in re.findall(r'^\s*"([^"]+)": \{', f.read_text("utf-8"), re.M)]
    assert sorted(said) == sorted(parts.words()) and len(said) > 1000


def test_without_loss_is_said_in_the_plural():
    """The owner's words: "sem perdas", "com perdas". ("sem nenhuma perda" and "sem perda visível" are right as they are.)"""
    bad = [(k, w["pt"]) for k, w in parts.words().items() if re.search(r"\b(sem|com)\s+perda\b(?! visível)", w["pt"], re.I)]
    assert not bad, bad


@pytest.mark.parametrize("a,b,why", [
    ('{"x": {"en": "1", "pt": "1"}, "x": {"en": "2", "pt": "2"}}', '{}', "a.json: x"),
    ('{"x": {"en": "1", "pt": "1"}}', '{"y": {}, "x": {"en": "1", "pt": "1"}}', "x is in a.json and in b.json"),
    ('{"x": {"en": "1", "en": "2", "pt": "1"}}', '{}', "a.json: en")])
def test_a_word_twice_is_refused(tmp_path, a, b, why):
    (tmp_path / "a.json").write_text(a, "utf-8")
    (tmp_path / "b.json").write_text(b, "utf-8")
    with pytest.raises(parts.Twice) as e:
        parts.words(tmp_path)
    assert str(e.value) == why


# --- the pages ---------------------------------------------------------------------------------------------------

def test_every_file_of_the_page_is_in_it():
    html = parts.index()
    assert "<!--page" not in html
    for f in [*paths.WEB_DIR.glob("*.js"), *paths.WEB_DIR.glob("*.css")]:
        assert html.count(f'"/{f.name}?t=%TOKEN%"') == 1, f.name
    for x in re.findall(r'(?:src|href)="/([^"?]+)\?', html):
        assert (paths.WEB_DIR / x).is_file() or x == "icon.ico", x
    ids = re.findall(r'\bid="([^"]+)"', html)
    assert len(ids) == len(set(ids))


def test_every_page_registers_itself():
    html = parts.index()
    js = "".join(f.read_text("utf-8") for f in paths.WEB_DIR.glob("*.js"))
    screens = re.findall(r'<section id="([^"]+)" class="screen"', html)
    assert len(screens) == len(PAGES) and sorted(screens) == sorted(re.findall(r'^page\("([^"]+)"', js, re.M))
    assert re.findall(r'<button data-go="([^"]+)"', html.split("</nav>")[0]) == screens      # and has its button, in the same order


def test_a_new_page_is_a_file_and_a_line(tmp_path):
    (tmp_path / "pages").mkdir()
    for f in PAGES:
        (tmp_path / "pages" / f.name).write_text(f.read_text("utf-8"), "utf-8")
    line = "  <!--page settings-->\n"
    text = (paths.WEB_DIR / "index.html").read_text("utf-8")
    assert text.count(line) == 1
    (tmp_path / "index.html").write_text(text.replace(line, "  <!--page more-->\n" + line), "utf-8")
    (tmp_path / "pages" / "more.html").write_text('<button data-go="more"><b></b></button>\n<section id="more" class="screen" hidden></section>\n<script defer src="/more.js?t=%TOKEN%"></script>\n', "utf-8")
    html, was = parts.index(tmp_path), parts.index()
    a, b = '<button data-go="more"><b></b></button>\n', '<section id="more" class="screen" hidden></section>\n<script defer src="/more.js?t=%TOKEN%"></script>\n'
    assert html.count(a) == html.count(b) == 1 and html.replace(a, "").replace(b, "") == was
    assert html.index(a) < html.index("</nav>") < html.index(b) < html.index("</main>")


# --- the calls ---------------------------------------------------------------------------------------------------

@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    a = server.App(shell.NoShell())
    yield a
    a.close()


def test_every_module_with_a_table_is_in_the_server():
    mine = {f.stem for f in Path(server.__file__).parent.glob("*.py") if re.search(r"^(CALLS|PLACES) = ", f.read_text("utf-8"), re.M)}
    assert mine == {m.__name__.split(".")[-1] for m in server.MODULES}
    with pytest.raises(ValueError):
        server._by_name([calls.Call("x", None), calls.Call("x", None)])


def test_the_page_asks_only_for_what_there_is():
    js = "".join(f.read_text("utf-8") for f in paths.WEB_DIR.glob("*.js"))
    assert set(re.findall(r'\bpost\("([a-z_]+)"', js)) == set(server.App.CALLS)
    named = set(re.findall(r'\bwhat: "([a-z_]+)"', js)) | set(re.findall(r'\breveal\("([a-z_]+)"', js))
    assert named and named <= set(server.App.PLACES)


class Busy:
    busy = running = True

    def __getattr__(self, name):
        return lambda *a, **k: None


@pytest.mark.parametrize("name", sorted(server.App.CALLS))
def test_what_may_be_done_beside_a_run(app, monkeypatch, name):
    """Each call beside a conversion and beside Sync, as its table says, and
    every word that is let through."""
    c, done = server.App.CALLS[name], []
    monkeypatch.setitem(app.CALLS, name, c._replace(do=lambda a, b: done.append(b) or {}))
    today, run = app.today, app.run

    def ask(b):
        try:
            return app.call(name, b)
        except calls.Problem as e:
            return e.key
    for what, key in (("run", "err.run_on"), ("today", "err.look_on")):
        monkeypatch.setattr(app, "run", Busy() if what == "run" else run)
        monkeypatch.setattr(app, "today", Busy() if what == "today" else today)
        free = c.beside is True or c.beside == "run" and what == "run"
        assert ask({}) == ({} if free else key) and ask({"do": "x"}) == ({} if free else key)
        assert all(ask({"do": w}) == {} for w in (c.beside if isinstance(c.beside, tuple) else ()))
    monkeypatch.setattr(app, "run", run)
    monkeypatch.setattr(app, "today", today)
    assert ask({}) == {}


def test_who_may_not_run_beside_another():
    """The table itself: these eleven and no others, so that a new call that writes is thought of."""
    assert {n: c.beside for n, c in server.App.CALLS.items() if c.beside is not True} == {
        "run": False, "again": False, "toolkit": "run", "allow": "run", "look": ("stop", "stop_now"), "quick": ("stop",), "lines": "run", "order": "run",
        "routine": ("stop", "stop_now", "stop_other", "stop_other_now", "pace", "tag_go"),
        "programs": ("look", "answer", "stop"), "folders": ("ask",), "thumbs": False,
        "aside": ("state", "open", "look_no", "stop", "stop_now", "pace", "erase_no", "backup", "no_backup", "seen", "forget", "names", "photos"),
        "renamed": ("stop", "seen")}
    assert json.dumps(parts.words())                          # (and the words go out as they are)


def test_the_style_of_compares_grid_stays_in_it():
    """Photos has cells too: a rule without its place took the pointer from them."""
    css = (paths.WEB_DIR / "several.css").read_text("utf-8")
    bare = [x.strip() for x in re.findall(r"(?:^|[}\n])\s*([^{}\n@/*]+)\{", css) if re.search(r"(^|, )\.(cell|pic|name)\b", x.strip())]
    assert not bare, bare

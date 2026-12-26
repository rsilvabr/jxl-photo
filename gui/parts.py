"""The page is put together from parts, so that who works on one page of the
window need not touch the files of another.

A page NAME is `web/pages/NAME.html` and one line `<!--page NAME-->` in
`web/index.html`. That line stands where the page's button goes in the rail. The
file begins with the button (a page without one leaves it out), then come
its style sheet, its <section class="screen"> and its scripts. What is said on
it is in `web/strings/`, a file for each page; common.json has the words of
several pages.
"""
import json
import re

from . import paths

PAGE = re.compile(r"^[ \t]*<!--page ([a-z_]+)-->\n", re.M)
PLACE = "<!--pages-->\n"                             # where the pages themselves go
BUTTON = re.compile(r"\s*(<button data-go=.*?</button>\n)", re.S)


class Twice(ValueError):
    """A key that is there twice: one of the two texts would be lost in silence."""


def _once(pairs):
    d = dict(pairs)
    if len(d) != len(pairs):
        names = [k for k, _ in pairs]
        raise Twice(", ".join(sorted({k for k in names if names.count(k) > 1})))
    return d


def words(folder=None) -> dict:
    """All the words of the page, {key: {"en", "pt"}}, from one file for each page."""
    all_, of = {}, {}
    for f in sorted((folder or paths.STRINGS_DIR).glob("*.json")):
        try:
            mine = json.loads(f.read_text("utf-8"), object_pairs_hook=_once)
        except Twice as e:
            raise Twice(f"{f.name}: {e}") from None
        for k in mine:
            if k in all_:
                raise Twice(f"{k} is in {of[k]} and in {f.name}")
            of[k] = f.name
        all_.update(mine)
    return all_


def index(folder=None) -> str:
    """index.html with its pages in it."""
    web = folder or paths.WEB_DIR
    text, pages = (web / "index.html").read_text("utf-8"), []

    def button(line):
        page = (web / "pages" / f"{line[1]}.html").read_text("utf-8")
        mine = BUTTON.match(page)
        pages.append(page[mine.end():] if mine else page)
        return mine[1] if mine else ""
    return PAGE.sub(button, text).replace(PLACE, "".join(pages))

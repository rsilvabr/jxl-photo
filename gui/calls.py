"""What the page can ask for. A module that answers something hands over two
tables, and server.py puts them together (`MODULES`):

    CALLS = (Call("plan", call_plan), Call("run", call_run, beside=False))
    PLACES = (Place("out", lambda app, b: app.run.plan.out),)

A call is `/api/NAME`, always a POST with the token; its function gets the App
and what the page sent, and answers with a dict, or with bytes. A place is
something the page may have shown by Windows (reveal.py): the page names it, and
only the function knows the path.
"""
from typing import Callable, NamedTuple


class Problem(Exception):
    """An answer the page shows: a key of web/strings, and details."""

    def __init__(self, key, detail="", status=400):
        super().__init__(key)
        self.key, self.detail, self.status = key, detail, status


class Call(NamedTuple):
    """beside: may it be done while something runs?
        True     always (or the function has a rule of its own)
        False    neither beside a conversion nor beside Sync
        "run"    beside a conversion, not beside Sync
        (words)  as False, but for these words in "do": to stop, for one"""
    name: str
    do: Callable
    beside: object = True


class Place(NamedTuple):
    """how: "" as it is (a folder in Explorer, a text in the editor), "log" only
    a .log, "photo" in the program Windows has for it, "mark" marked in its
    folder, "line" a folder or a photo of a list."""
    name: str
    find: Callable
    how: str = ""


def is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and abs(x) < 1e6

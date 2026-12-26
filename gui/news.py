"""Is there a newer version? Asked by itself once a week, some time after the
start, never while photos are made, and in silence when there is no answer. Every
question that reached GitHub counts for the week, whatever came back; only when
nothing left this computer it is tried again, the next day at the earliest.

GitHub is asked for its public list of versions of jxl-photo, with a name any
copy of the program uses: nothing about the user, the computer or the photos.
Nothing is downloaded. Of the answer only version names that fit TAG are read,
and the address of the page the user may open is built from such a name here.

- A test version (a beta) hears of newer test versions and of final ones, a
  final one only of final ones. What GitHub marks as a test is one, whatever its name.
- Off: by the switch in Settings, by jxl-photo's own (its menu's "Check for new
  releases"), by JXLPHOTO_NO_UPDATE_CHECK.
"""
import json
import os
import re
import socket
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import paths, toolkit
from .calls import Call, Problem

WEEK, DAY = 7 * 86400, 86400                         # between two questions; after a try that did not leave this computer
START, PATIENCE, MOST = 20, 5, 4 << 20               # seconds after the start; seconds for each step of the answer; its bytes
LONGEST = 15                                         # seconds for all of it
NO_WAY = {10050, 10051, 10065, 101, 113}             # network down, unreachable, no route (Windows; others)
TAG = re.compile(r"v(\d{1,4})\.(\d{1,4})\.(\d{1,4})(?:-(beta|rc)(\d{1,3}))?", re.A)
MINE = re.compile(r"(\d{1,4})\.(\d{1,4})\.(\d{1,4})(?:-(dev|beta|rc)(\d{1,3}))?", re.A)
RANK = {"dev": 0, "beta": 1, "rc": 2, None: 3}
FINAL = 3
SINCE = (3, 0, 0)                                    # the first version this program is published with
HOME = "https://github.com/{}/jxl-photo/releases/tag/v{}"
LIST = "https://api.github.com/repos/{}/jxl-photo/releases?per_page=30"


def key(name, rule=MINE):
    m = rule.fullmatch(name) if isinstance(name, str) else None
    return (*map(int, m.groups()[:3]), RANK[m[4]], int(m[5] or 0)) if m else None


def newer(mine, final="", test=""):
    """Which of the two a copy of version `mine` hears of, the newer one, or "".
    test: what GitHub or its name calls a test version (read)."""
    me, best = key(mine), None
    for v, is_test in ((final, False), (test, True)):
        k = key(v)
        if me and k and k > me and k[:3] >= SINCE and k[3] and (me[3] != FINAL or not is_test and k[3] == FINAL) and (best is None or k > key(best)):
            best = v
    return best or ""


def read(answer):
    """{"final", "test"}: the newest of each in GitHub's list. What is marked
    there as a test version is one, whatever its name."""
    out = {}
    if not isinstance(answer, list):
        raise ValueError("not a list")
    for r in answer:
        tag = r.get("tag_name") if isinstance(r, dict) and not r.get("draft") else None
        k = key(tag, TAG)
        if k:
            kind = "final" if k[3] == FINAL and not r.get("prerelease") else "test"
            if kind not in out or k > key(out[kind]):
                out[kind] = tag[1:]
    return out


# --- asking --------------------------------------------------------------------------------

def _account():
    """Where jxl-photo is published, as its own scripts name it."""
    try:
        with open(paths.SCRIPTS_DIR / toolkit.WIZARD, "rb") as f:
            m = re.search(rb'^_UPDATE_OWNER = "([A-Za-z0-9-]{1,39})"', f.read(), re.M)
    except OSError:
        return ""
    return m[1].decode() if m else ""


def _address():
    made = None if paths.FROZEN else os.environ.get("JXLGUI_NEWS_URL")       # (a server of the tests)
    a = _account()
    return made or (LIST.format(a) if a else "")


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None                                  # not sent on to anywhere


def ask(url):
    q = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "jxl-photo-update-check"})
    end, got = time.monotonic() + LONGEST, b""
    with urllib.request.build_opener(_Stay).open(q, timeout=PATIENCE) as r:
        while part := r.read1(1 << 16):
            got += part
            if len(got) > MOST or time.monotonic() > end:
                raise ValueError("too long")
    return read(json.loads(got.decode("utf-8")))


def _nothing_left(e):
    """Did the question surely never leave this computer? What is not sure
    counts as asked."""
    r = e.reason if isinstance(e, urllib.error.URLError) and not isinstance(e, urllib.error.HTTPError) else None
    return isinstance(r, (socket.gaierror, ConnectionRefusedError)) or \
        isinstance(r, OSError) and (getattr(r, "winerror", None) in NO_WAY or r.errno in NO_WAY)


def _in_time(url):
    """ask(), and no longer than LONGEST, also when a server gives its answer
    letter by letter: (what is read or None, did it surely not leave?)."""
    came = []

    def go():
        try:
            came.append((ask(url), False))
        except Exception as e:
            came.append((None, _nothing_left(e)))
    t = threading.Thread(target=go, daemon=True, name="news: the question")
    t.start()
    t.join(LONGEST)
    return came[0] if came else (None, False)


def file():
    return paths.data_dir() / "news.json"


def _number(d, k):
    return d[k] if isinstance(d.get(k), (int, float)) and not isinstance(d.get(k), bool) else 0


def _claim(now):
    """(is it time, and is this the window that asks?, when it was asked before).
    Two that are open share the file. A time that lies ahead (the clock was set
    back) counts as long ago. It counts as asked from here on: whatever happens to
    this window meanwhile, GitHub is not asked twice."""
    mine = []

    def put(d):
        was = _number(d, "asked")
        if not 0 <= now - was < WEEK and not 0 <= now - _number(d, "tried") < DAY:
            d["asked"] = now
            mine.append(was)
    return (True, mine[0]) if paths.update_json(file(), put) and mine else (False, 0)


def off(app):
    """Why nothing is asked: "" (it is), "switch", "menu" or "computer"."""
    if os.environ.get("JXLPHOTO_NO_UPDATE_CHECK"):
        return "computer"
    home = Path(os.environ.get("USERPROFILE") or Path.home())
    for folder in filter(None, (paths.SCRIPTS_DIR, app.settings["toolkit"], home)):
        try:
            d = json.loads((Path(folder) / toolkit.CONFIG).read_text("utf-8-sig"))
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and d.get("check_for_updates") is False:
            return "menu"
    return "" if app.settings["news"] else "switch"


def check(app, now=None):
    """One question, if it is time for one. True: there was an answer."""
    now = time.time() if now is None else now
    if off(app) or app.working:
        return False
    url = _address()
    mine, before = _claim(now) if url else (False, 0)
    if not mine:
        return False
    got, not_left = _in_time(url)
    if not_left:                                     # no network: tomorrow
        paths.update_json(file(), lambda d: d.update({"asked": before, "tried": now}))
    if got is None:
        return False
    paths.update_json(file(), lambda d: d.update({"final": got.get("final", ""), "test": got.get("test", "")}))
    app.notify({"t": "news", **public(app)})
    return True


def begin(app):
    """Watches as long as its window is open; app.over: it is closed."""
    def watch():
        if app.over.wait(START):
            return
        while True:
            while app.working:
                if app.over.wait(5):
                    return
            check(app)
            if app.over.wait(3600):
                return
    threading.Thread(target=watch, daemon=True, name="news").start()


# --- what the page asks of it (server.py) ------------------------------------------------------

def public(app):
    """new: a version to be told of, "" for none; later: it was put off, so
    only Settings says it."""
    why, d = off(app), paths.read_json(file())
    new = "" if why else newer(paths.version(), d.get("final"), d.get("test"))
    return {"off": why, "new": new, "later": bool(new) and d.get("later") == new}


def _browser(url):
    os.startfile(url)


def call_news(app, b):
    new = public(app)["new"]
    if b.get("do") in ("on", "off"):
        app.settings["news"] = b["do"] == "on"
        app.save_settings()
    elif b.get("do") == "open":
        if not new or not _account():
            raise Problem("err.gone")
        _browser(HOME.format(_account(), new))
    elif b.get("do") == "later" and new:
        paths.update_json(file(), lambda d: d.update({"later": new}))
    return public(app)


CALLS = (Call("news", call_news),)

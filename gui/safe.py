"""One question before a script is started on photos, or a line of one is shown: are the
scripts set to delete or replace files? It is asked here and nowhere else, by the press on
Convert, by "Show the command" and by Compare.

  the scripts can't be asked             nothing starts: about.broken
  DELETE_SOURCE and the like are on      nothing starts and no line is shown: err.unsafe
  the settings file can't be read now    nothing starts, and it is said: err.menu_file (a damaged one that can be read is
                                         another thing: the page says it, and the scripts' own values count)
  a script, or the settings file, was    asked anew, so that neither a script changed by hand nor
  changed since they were asked          a distance changed in the menu goes by the answer of before
  ... changed while a run works          the run goes on with those it began with: settings()

Not only the distance of scans: any setting that decides what comes out (options.py: standing, "set").
What the page says of them comes back with the press as a part of its sum (convert.py: sign), so a change
that was heard of in between, by a look or by Compare, is refused there like one that nobody saw yet. A file
that says what the scripts would do anyway is no change. The photos are not read again while somebody waits:
the press is answered at once, and what each TIFF is comes behind the page (library.py: settled).
"""
import hashlib
import os
import threading

from . import engine, pace, paths, toolkit
from .calls import Call, Place, Problem

_one = threading.Lock()                               # one asks at a time; who comes second finds the answer
_from = None                                         # (the settings file, how all of them stood) when the scripts were asked
_unread = False                                      # could they not read that file then?
UNREAD = "unread"


def _sum(data):
    return data and hashlib.sha256(data).hexdigest()


def _stand(settings):
    """How the scripts and their settings file are now: that one by what is in it, for a program can put its date back."""
    try:
        out = [settings, _sum(toolkit.settings_in(settings))]
    except OSError:
        out = [settings, UNREAD]
    for f in [paths.SCRIPTS_DIR / n for n in (*toolkit.SCRIPTS, toolkit.SETTINGS)]:
        try:
            s = os.stat(f)
            out.append((str(f), s.st_size, s.st_mtime_ns))
        except OSError:
            out.append((str(f), None))
    return out


def about():
    """What the scripts say of themselves (probe.py: about)."""
    global _from, _unread
    was = _from and _stand(_from[0])                 # (as it was before they were asked: what is saved meanwhile is asked the next time)
    a = engine.probe.ask(op="about")
    f = a.pop("settings")
    _from, _unread = was if was and was[0] == f else _stand(f), bool((a.get("menu") or {}).get("unread"))
    return a


def settings():
    """The settings file as it stands when a run begins, right after ask(): bytes, for all the
    scripts of the run (pace.py: Paced.settings), or one that starts later would go by what the
    menu was told meanwhile. None: it changed since it was asked."""
    held = _file(_from[0])
    return (b"{}" if held is None else held) if _stand(_from[0]) == _from and _sum(held) == _from[1] else None


def _file(f):
    """What is in the settings file now, None when there is none; a Problem when nobody can say."""
    try:
        return toolkit.settings_in(f)
    except OSError as e:
        raise Problem("err.menu_file", str(e)[:300], 409)


def _as_asked():
    """Is there no reason to ask the scripts again? While nobody can read the settings file there is none either: they
    could not, and a press is refused (ask). One that they could not read then and that can be read now is one."""
    now = _stand(_from[0])
    return now[1] == UNREAD or now == _from and not _unread


def heard(app):
    """Asks the scripts again when they, or their settings file, are not as they were. True: something that
    decides what comes out is another than before. A conversion that works goes on by what it began with, its
    photos too: what they are by the new settings is read when it is over."""
    app.about_known.wait(60)
    with _one:
        was, other = app.about or {}, False
        if not was or was.get("broken"):
            raise Problem("about.broken", was.get("broken", ""))
        if app.unsettled and not (app.run and app.run.busy):
            app.unsettled = False
            app.col.settled()
            app._col_changed(app.col)
        if _from is None or _as_asked():
            return False
        engine.probe.rest()                          # (it holds the scripts as they were)
        try:
            now = about()
        except (RuntimeError, OSError, ValueError, KeyError) as e:
            raise Problem("about.broken", str(e)[:300])
        old, new = was.get("menu") or {}, now.get("menu") or {}
        other = any(k in was and was[k] != now[k] for k in ("scan_distance", "tiff", "turned")) or old.get("set") != new.get("set")
        app.about = {**was, **now}
        pace.heard(now)
        app.estimator.samples.clear()
        for col in {id(c): c for c in (app.col, app.make.draft and app.make.draft.col) if c}.values():      # (a routine that is being made has photos of its own)
            if other:
                col.regroup()
            if old.get("reads") != new.get("reads"):
                if col is app.col and app.run and app.run.busy:
                    app.unsettled = True
                    continue
                col.settled()
            for i in col.items:
                if i.treat == "scan":
                    i.scan_d = now["scan_distance"]
        app.notify({"t": "about", **app.about})
        if app.col:
            app._col_changed(app.col)
        app.make.tell()
        app.today.refresh()                          # (its cards say it too)
    return other


def ask(app):
    """A Problem when nothing may start. True: the settings of the scripts are others than the page knew."""
    other = heard(app)
    if app.about["unsafe"]:
        raise Problem("err.unsafe", ", ".join(app.about["unsafe"]))
    if _from:
        _file(_from[0])
    return other


def look(app):
    """The same for somebody who only looks: never in the middle of some work, and what can't be asked is no trouble here."""
    if app.about and not app.working:
        try:
            return heard(app)
        except Problem:
            pass
    return False


def call_menu(app, b):
    """What the menu has set, for the page of Settings, as it is now."""
    look(app)
    return {"own": (app.about or {}).get("menu"), "sync": app.today.menu, "folder": app.today.folder}


CALLS = (Call("menu_set", call_menu),)
PLACES = (Place("menu_file", lambda app, b: ((app.today.menu if b.get("of") == "sync" else (app.about or {}).get("menu")) or {}).get("file"), "mark"),)

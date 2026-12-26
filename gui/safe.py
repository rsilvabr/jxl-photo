"""One question before a script is started on photos, or a line of one is shown: are the
scripts set to delete or replace files? It is asked here and nowhere else, by the press on
Convert, by "Show the command" and by Compare.

  the scripts can't be asked             nothing starts: about.broken
  DELETE_SOURCE and the like are on      nothing starts and no line is shown: err.unsafe
  a script, or the settings file, was    asked anew, so that neither a script changed by hand nor
  changed since they were asked          a distance changed in the menu goes by the answer of before
  ... changed while a run works          the run goes on with those it began with: settings()
"""
import os

from . import engine, pace, paths, toolkit
from .calls import Problem

_from = None                                         # (the settings file, how all of them stood) when the scripts were asked


def _stand(settings):
    out = [settings]
    for f in [paths.SCRIPTS_DIR / n for n in (*toolkit.SCRIPTS, toolkit.SETTINGS)] + ([settings] if settings else []):
        try:
            s = os.stat(f)
            out.append((str(f), s.st_size, s.st_mtime_ns))
        except OSError:
            out.append((str(f), None))
    return out


def about():
    """What the scripts say of themselves (probe.py: about)."""
    global _from
    was = _from and _stand(_from[0])                 # (as it was before they were asked: what is saved meanwhile is asked the next time)
    a = engine.probe.ask(op="about")
    f = a.pop("settings")
    _from = was if was and was[0] == f else _stand(f)
    return a


def settings():
    """The settings file as it stands when a run begins, right after ask(): bytes, for all the
    scripts of the run (pace.py: Paced.settings), or one that starts later would go by what the
    menu was told meanwhile. None: it changed since it was asked."""
    try:
        with open(_from[0], "rb") as f:
            held = f.read()
    except OSError:                                  # there is none (or it can't be read, by the scripts neither)
        held = b"{}"
    return held if _stand(_from[0]) == _from else None


def ask(app):
    """A Problem when nothing may start. True: the settings give another distance to film scans,
    or another TIFF, than the page knew."""
    app.about_known.wait(60)
    was, other = app.about or {}, False
    if not was or was.get("broken"):
        raise Problem("about.broken", was.get("broken", ""))
    if _from is not None and _stand(_from[0]) != _from:
        engine.probe.rest()                          # (it holds the scripts as they were)
        try:
            now = about()
        except (RuntimeError, OSError, ValueError, KeyError) as e:
            raise Problem("about.broken", str(e)[:300])
        other = any(k in was and was[k] != now[k] for k in ("scan_distance", "tiff"))
        app.about = {**was, **now}
        pace.heard(now)
        for i in app.col.items if app.col else ():
            if i.treat == "scan":
                i.scan_d = now["scan_distance"]
        app.notify({"t": "about", **app.about})
        if app.col:
            app._col_changed(app.col)
    if app.about["unsafe"]:
        raise Problem("err.unsafe", ", ".join(app.about["unsafe"]))
    return other

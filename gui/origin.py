"""photo-origin-tag, a program of the user's that does not come with jxl-photo:
where it lies, that it is the one that was allowed, and the only words it is
started with. What it is asked to do is in tagging.py (a step of Sync).

The file the user points to in the Windows dialog is looked at first (its name,
no link, its size, the version it names), then exactly its bytes are allowed
(SHA-256, in the settings). A file that changed is asked about again.

It runs as `first.py --origin FILE SUM WORDS...`: the settings must name this file
with this sum (door()), and those bytes are run, not the file. It gets this
program's own Python, so none has to be installed. Three ways to start it, and no
other (words()): its version; a look, which writes nothing but its answer; and
`--apply --plan`, which writes what a look has shown and nothing else.
"""
import os
import re
import subprocess

from pathlib import Path

from . import engine, paths, toolkit
from .calls import Call, Problem

NAME, LEAST = "photo_origin_tag.py", (0, 9, 0)
VERSION = re.compile(rb'^VERSION = "(\d{1,4})\.(\d{1,4})\.(\d{1,4})[^"\r\n]{0,20}"', re.M)
WHY = {"first.name": "tag.name", "first.gone": "tag.gone", "first.link": "tag.link", "first.big": "tag.big"}
WAIT = 60                                            # seconds for its version
OPTIONS = ("trio", "again")                          # trio: its --trio-blue-raw; again: also the TIFFs whose JXL is up to date
TRIO = "--trio-blue-raw"


def clean(x):
    """What the settings keep of it, or None."""
    if not isinstance(x, dict) or not all(isinstance(x.get(k), str) for k in ("path", "sha", "version")) or not os.path.isabs(x["path"]):
        return None
    return {**{k: x[k] for k in ("path", "sha", "version")}, **{k: True for k in OPTIONS if x.get(k) is True}}


def look(path):
    """(its bytes, their sum, its version, "") of a file that may serve;
    (b"", "", "", why) of any other: a key of web/strings."""
    folder, name = os.path.split(os.path.abspath(path))
    if name != NAME:
        return b"", "", "", "tag.name"
    data, sha, why = toolkit.program(folder, name)
    if why:
        return b"", "", "", WHY.get(why, "tag.gone")
    m = VERSION.search(data)
    if not m:
        return b"", "", "", "tag.not_one"
    v = tuple(int(x) for x in m.groups())
    if v < LEAST:
        return b"", "", "", "tag.old"
    return data, sha, ".".join(map(str, v)), ""


def allowed():
    """As the settings file has it now."""
    return clean(paths.read_json(paths.settings_file()).get("origin"))


def door(mine, path, sha):
    """(the bytes to run, "") when the settings allow this file with this sum
    and it is still that file; (b"", why)."""
    if not mine or (mine["path"], mine["sha"]) != (path, sha):
        return b"", "not the program the user allowed"
    data, now, _, why = look(path)
    return (data, "") if not why and now == sha else (b"", why or "it changed")


def words(some):
    """Are these the words of one of the three ways? The answers and the plans lie
    among this window's own logs."""
    some, home = list(some), paths.logs_dir().resolve()

    def mine(f, new):
        f = Path(f)
        return f.is_absolute() and f.suffix == ".json" and home in f.resolve().parents and f.exists() is not new
    if some == ["--version"]:
        return True
    if some[:1] == ["--apply"]:
        return len(some) in (5, 6) and some[1::2][:2] == ["--plan", "--json"] and mine(some[2], False) and mine(some[4], True) and some[5:] in ([], [TRIO])
    rest = some[4:]
    if rest[:1] == [TRIO]:
        rest = rest[1:]
    return some[::2][:2] == ["--json", "--report"] and mine(some[1], True) and Path(some[3]).parent == Path(some[1]).parent and \
        bool(rest) and all(os.path.isabs(r) for r in rest)


def look_words(folder, roots, trio=False):
    """To see what it would write below these folders; its answer and its report go into this one."""
    return ["--json", str(Path(folder) / "look.json"), "--report", str(Path(folder) / "report.csv"), *([TRIO] if trio else []), *map(str, roots)]


def write_words(folder, trio=False):
    """To write what plan.json in this folder names."""
    return ["--apply", "--plan", str(Path(folder) / "plan.json"), "--json", str(Path(folder) / "done.json"), *([TRIO] if trio else [])]


def command(mine, some):
    """The whole command line, asked here as in the child (first.py)."""
    if door(mine, mine["path"], mine["sha"])[1] or not words(some):
        raise engine.Refused("not allowed: " + NAME)
    return paths.child_command("first") + ["--origin", mine["path"], mine["sha"], *some]


def env():
    """What it needs from around it. Never PHOTO_ORIGIN_TAG_LOG_DIR: its lock lies
    beside it, where the user's own run finds it too."""
    e = dict(paths.child_env(), PYTHONUTF8="1")
    e["PHOTO_ORIGIN_TAG_EXIFTOOL"] = paths.tool("exiftool") or "exiftool"
    return e


# --- what the page asks of it (server.py) ------------------------------------------------------

def state(app):
    """"" when none is named; ready: it is there, whole, and the one allowed."""
    o = app.settings["origin"]
    if not o:
        return {"path": ""}
    _, sha, version, why = look(o["path"])
    if not why and sha != o["sha"]:
        why = "tag.changed"
    return {"path": o["path"], "version": version or o["version"], "why": why, "ready": not why and bool(o["version"]), "sha": sha, **{k: bool(o.get(k)) for k in OPTIONS}}


def _allow(app, path, sha=None):
    """The user's yes, to the bytes that are there now (sha: those the page
    spoke of). It has to answer with its version, or it is not kept."""
    _, now, version, why = look(path)
    if why:
        raise Problem(why)
    if sha is not None and sha != now:
        raise Problem("tag.changed")
    was = app.settings["origin"]
    app.settings["origin"] = {**{k: True for k in OPTIONS if (was or {}).get(k)}, "path": os.path.abspath(path), "sha": now, "version": ""}
    app.save_settings()                              # its child asks the file
    ok = False
    try:
        ok = version in _says(app.settings["origin"])
    finally:
        app.settings["origin"] = {**app.settings["origin"], "version": version} if ok else was
        app.save_settings()
    if not ok:
        raise Problem("tag.silent")


def _says(o):
    try:
        around = env()
    except Problem:                                  # (its version needs no ExifTool)
        around = paths.child_env()
    c = engine.Child(paths.child_command("first") + ["--origin", o["path"], o["sha"], "--version"], env=around, stdin=subprocess.DEVNULL,
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        out = c.p.communicate(timeout=WAIT)[0].decode("utf-8", "replace")
        return out if c.p.returncode == 0 else ""
    except subprocess.TimeoutExpired:
        return ""
    finally:
        c.kill()


def call_origin(app, b):
    do = b.get("do")
    if do and app.today.busy:                        # Sync may be at work with it
        raise Problem("err.look_on")
    if do == "pick":
        got = app.shell.pick_files(str(b.get("title") or "")[:120], "origin")
        if not got:
            return {"cancelled": True}
        _allow(app, got[0])
    elif do == "allow" and app.settings["origin"]:
        _allow(app, app.settings["origin"]["path"], str(b.get("sha")))
    elif do == "forget":
        app.settings["origin"] = None
        app.save_settings()
    elif do == "options" and app.settings["origin"] and all(type(b.get(k, False)) is bool for k in OPTIONS):
        kept = {k: v for k, v in app.settings["origin"].items() if k not in OPTIONS}
        app.settings["origin"] = {**kept, **{k: True for k in OPTIONS if b.get(k, app.settings["origin"].get(k))}}
        app.save_settings()
    if do:
        app.today.tell()                             # its card in Sync comes, goes, or says something else
    return state(app)


def call_names(app, b):
    """The files behind the number of the question, for these steps."""
    return app.today.tag.names([str(n) for n in b.get("steps") or []])


CALLS = (Call("origin", call_origin), Call("tag_names", call_names))

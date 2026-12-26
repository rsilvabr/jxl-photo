"""One folder for the user's own jxl-photo to work in: its two, "staging" (where
photos are finished) and TEMP_DIR, are put into it by jxl-photo's own command
`preset --json --do folders --value FOLDER`, which knows all the places where
they are written down. This window writes none of them.

Only a jxl-photo that says it knows the command is asked; with any other the
page explains how to change the two by hand, as before.
"""
import json
import os
import subprocess
import threading

from . import engine, paths, toolkit, work
from .calls import Call, Problem

PATIENCE = 120
_lock, _asked = threading.Lock(), {}                 # (folder, its script's date and size) -> the words it knows


def _run(folder, value=""):
    c = engine.Child(engine.folders_cmd(folder, value), env=paths.toolkit_env(paths.logs_dir(), folder), stdin=subprocess.DEVNULL,
                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        out = c.p.communicate(timeout=PATIENCE)[0].decode("utf-8", "replace")
    finally:
        c.kill()
    said = []
    for line in out.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if isinstance(d, dict):
            said.append(d)
    return c.p.returncode, said


def known(folder):
    """Does the jxl-photo in this folder know the command? (That of this program
    has no folders of its own: its passing files go where the window's go.)"""
    return not toolkit.is_own(folder) and can(folder, "folders")


def can(folder, word):
    """Its answer to `preset --json` names what it can do; an older one refuses the word."""
    if not folder or toolkit.release(folder)[1]:
        return False
    try:
        s = os.stat(os.path.join(folder, toolkit.WIZARD))
    except OSError:
        return False
    k = os.path.normcase(folder), s.st_mtime_ns, s.st_size
    with _lock:
        if k not in _asked:
            try:
                code, said = _run(folder)
            except (OSError, subprocess.SubprocessError, engine.Refused):
                return False
            _asked[k] = said[-1]["do"] if code == 0 and said and isinstance(said[-1].get("do"), list) else []
        return word in _asked[k]


def call_folders(app, b):
    """{do: pick}: both go into the folder chosen in the Windows dialog. Else
    only whether that can be done here. The changed presets are read again."""
    folder = app.today.folder
    if b.get("do") != "pick":
        return {"can": known(folder)}
    if not known(folder):
        raise Problem("fold.old")
    if os.environ.get("JXLPHOTO_SETTINGS") is not None:
        raise Problem("fold.env")
    p = app.shell.pick_folder(str(b.get("title") or "")[:120])
    if not p:
        return {"cancelled": True}
    why = work.check(p, work._photo_folders(app))
    if why:
        raise Problem(why, p)
    with app.work_lock:
        if app.working:                              # it began while the dialog was open
            raise Problem("work.busy")
        try:
            code, said = _run(folder, p)
        except (OSError, subprocess.SubprocessError) as e:
            raise Problem("fold.failed", str(e)[:300])
    end = said[-1] if said else {}
    if code or end.get("done") is not True:
        heard = [str(d["say"]) for d in said if d.get("kind") == "warning" and d.get("say")]
        raise Problem("fold.failed", str(end.get("error") or " ".join(heard[-2:]))[:300])
    app.today.refresh()
    return {"can": True, "at": p}


CALLS = (Call("folders", call_folders, beside=("ask",)),)

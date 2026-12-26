"""Explorer, the text editor or a photo's own program, at a place this program
made or was shown. Which places there are, the other modules say (calls.Place)."""
import os
import subprocess

from . import imaging as im
from .calls import Call, Problem


def call_reveal(app, b):
    what = b.get("what")
    place = app.PLACES.get(what) if isinstance(what, str) else None
    target, how = (place.find(app, b) if place else "") or "", place.how if place else ""
    if not target or not os.path.exists(target) or (how == "log" and not target.lower().endswith(".log")):
        raise Problem("err.log_gone" if how == "log" else "err.gone_file")
    target = os.path.normpath(target)
    if how == "photo":
        if not im.kind_of(target):                   # photos only, never a program
            raise Problem("err.gone_file")
        os.startfile(target)
    elif how == "mark" or how == "line" and not os.path.isdir(target):
        subprocess.Popen(f'explorer.exe /select,"{target}"')
    elif how == "line":                              # a name of the user's, maybe with a comma: that needs the quotes
        subprocess.Popen(f"explorer.exe {target}" if target.endswith("\\") else f'explorer.exe "{target}"')
    elif os.path.isdir(target):
        subprocess.Popen(["explorer.exe", target])
    else:
        subprocess.Popen(["notepad.exe", target])
    return {}


CALLS = (Call("reveal", call_reveal),)

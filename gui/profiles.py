"""Colour profiles of the user's own, for copies (Convert): a file is chosen in the
Windows dialog, the scripts say whether anything can be converted into it (probe.py:
target), and then it is kept in the data folder under the sum of its bytes, and looked at
again before each use. So the copies of one run are all in the same colours, whatever
becomes of the file, and History finds it again. The options name it "file:SUM"; the page never sends a path.
"""
import base64
import hashlib
import os
import re
import shutil

from . import colours, engine, paths
from .calls import Call, Problem

MOST = 16 << 20                                      # bytes; the largest real ones have some 4 MB
NAME = re.compile(r"file:([0-9a-f]{40})")


def home():
    return paths.data_dir() / "profiles"


def is_file(icc):
    """Do the options name a file? (Whether it is still there says path.)"""
    return bool(isinstance(icc, str) and NAME.fullmatch(icc))


def _kept(icc):
    try:
        folder = home() / icc[5:]
        return next((str(folder / n) for n in sorted(os.listdir(folder)) if n.lower().endswith((".icc", ".icm"))), "")
    except OSError:
        return ""


_said = {}                                           # {the sum of a profile: what the scripts said to it}


def _why(icc, file):
    """Why nothing can be converted into these colours, "" when it can: asked once for the same bytes."""
    if icc not in _said:
        try:
            _said[icc] = engine.probe.ask(op="target", file=str(file))["why"]
        except (RuntimeError, OSError, ValueError, KeyError) as e:
            raise Problem("prof.unread", str(e)[:200])
    return _said[icc]


def path(icc):
    """The kept file, when it is there, still these bytes, and photos can be converted into it
    (an earlier version kept files that were cut); else a Problem: never other colours in silence."""
    f = _whole(icc)
    if not f:
        raise Problem("prof.gone")
    if _why(icc, f):
        raise Problem("prof.damaged")
    return f


def _whole(icc):
    f = _kept(icc)
    try:
        with open(f, "rb") as x:
            if hashlib.sha1(x.read(MOST + 1)).hexdigest() == icc[5:]:
                return f
    except OSError:
        pass
    return ""


def name(icc):
    """As the user knows it: the name of the file, without its ending."""
    return os.path.splitext(os.path.basename(_kept(icc)))[0]


def keep(file):
    """The option for this file, or a Problem that says why nothing can be converted into it."""
    try:
        if os.path.getsize(file) > MOST:
            raise Problem("prof.icc")
        with open(file, "rb") as x:
            data = x.read()
    except OSError as e:
        raise Problem("prof.unread", str(e)[:200])
    icc = "file:" + hashlib.sha1(data).hexdigest()
    folder, new = home() / icc[5:], home() / f"{os.getpid()}.new"
    try:
        shutil.rmtree(new, ignore_errors=True)
        new.mkdir(parents=True)
        mine = new / (os.path.basename(file) + ("" if file.lower().endswith((".icc", ".icm")) else ".icc"))      # (_kept looks for these)
        mine.write_bytes(data)
        why = _why(icc, mine)                        # (these bytes, not what the file may be by then)
        if why:
            raise Problem("prof." + why)
        if not _whole(icc):                          # not there, or damaged since: this one is good
            shutil.rmtree(folder, ignore_errors=True)
            os.replace(new, folder)
    except OSError as e:
        raise Problem("prof.not_kept", str(e)[:200])
    finally:
        shutil.rmtree(new, ignore_errors=True)
    return icc


_one_way = {}                                       # {(a photo, its size and date) or the sum of a profile: the answer}


def one_way(it):
    """Is this JPEG or PNG in the colours of a scanner's or camera's profile, which can be
    read and never written to? Compressed in its own colours, a JXL of it cannot be compared
    with it, and other programs show it too dark or too light. The scripts say it, once for
    each profile; one of a well known name is not asked about."""
    if it.kind not in ("jpeg", "png") or it.colour in colours.SPACES or it.colour == "" or it.grey:
        return False
    k = it.path, it.size, it.date
    if k not in _one_way:
        try:
            from PIL import Image
            with Image.open(it.path) as i:
                data = i.info.get("icc_profile") or b""
            s = hashlib.sha1(data).hexdigest()
            if s not in _one_way:
                _one_way[s] = bool(data) and engine.probe.ask(op="one_way", icc=base64.b64encode(data).decode())["one_way"]
            _one_way[k] = _one_way[s]
        except (RuntimeError, OSError, ValueError, KeyError, SyntaxError):
            return False                             # (then the script's own check of the picture has the last word)
    return _one_way[k]


def call_profile(app, b):
    got = app.shell.pick_files(str(b.get("title") or "")[:120], "icc")
    if not got:
        return {"cancelled": True}
    icc = keep(got[0])
    return {"icc": icc, "name": name(icc)}


CALLS = (Call("profile", call_profile),)

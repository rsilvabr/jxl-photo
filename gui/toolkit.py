"""The jxl-photo folder the window works with for Today: chosen by the user in
the Windows dialog, never looked for; without one, this program's own scripts
(own()), once there are presets for them. It holds the scripts, and beside them,
else in the user's own folder, the presets; the window only reads there.

today_steps.json, which the user puts there, says what Today may run and in
which order; what this window keeps of its own beside it is in made.py. A preset
that neither of them names is only looked at.
"""
import hashlib
import json
import os
import re
import stat
from pathlib import Path

from . import paths

SCRIPTS = ("jxl_photo.py", "jxl_photo_common.py", "jxl_tiff_encoder.py", "jxl_tiff_decoder.py",
           "jxl_recompressor.py", "jxl_jpeg_transcoder.py")
WIZARD = SCRIPTS[0]
CONFIG = ".jxl_tools_config.json"
SETTINGS = ".jxl_script_settings.json"
STEPS = "today_steps.json"
STEPS_MAX = 20


def release(folder):
    """(version, "") of a folder that holds all the scripts in one release;
    ("", why) of any other: a key of web/strings."""
    seen = set()
    for n in SCRIPTS:
        v = paths.version_of(os.path.join(folder, n))
        if not v:
            return "", "tk.not_one"
        seen.add(v)
    return (seen.pop(), "") if len(seen) == 1 else ("", "tk.mixed")


def settings_in(f):
    """What the scripts find in their settings file f, whole; None: there is none for them (no such file, or a folder of
    that name). OSError: it is there and can't be read now, another program holds it or it may not be opened. That is
    never "there is none": the scripts would go by their own values, and what the user has set would count for nothing."""
    try:
        return None if not f or stat.S_ISDIR(os.stat(f).st_mode) else Path(f).read_bytes()
    except (FileNotFoundError, NotADirectoryError):
        return None


ASIDE_WORDS = (b'"--set-aside-look"', b'"--set-aside"', b'"--set-aside-back"', b'"--set-aside-delete"')
_asides = {}                                         # {(file, size, time): does it know them}


def sets_aside(folder):
    """"" when the scripts of this folder can set originals aside, all of it: look,
    press, way back and delete; else why not. Asked of the scripts themselves: a
    number says less, for the first test version of 3.0.0 could not."""
    why = release(folder)[1]
    if why:
        return why
    f = os.path.join(folder, SCRIPTS[1])
    try:
        s = os.stat(f)
        key = os.path.normcase(f), s.st_size, s.st_mtime_ns
        if key not in _asides:
            data = Path(f).read_bytes()
            _asides[key] = all(w in data for w in ASIDE_WORDS)
        return "" if _asides[key] else "aside.old"
    except OSError:
        return "tk.not_one"


_mends = {}


def mends(folder):
    """"" when the scripts of this folder can write the new name of a folder down for the
    window (renamed.py): the wizard passes it on, the encoder tells what became of each."""
    why = release(folder)[1]
    if why:
        return why
    try:
        for name, words in ((WIZARD, (b'"--restamp-moved", metavar="OUT"',)), (SCRIPTS[2], (b'"--answer"', b"RESTAMP_KIND"))):
            f = os.path.join(folder, name)
            s = os.stat(f)
            key = os.path.normcase(f), s.st_size, s.st_mtime_ns
            if key not in _mends:
                data = Path(f).read_bytes()
                _mends[key] = all(w in data for w in words)
            if not _mends[key]:
                return "rn.old"
        return ""
    except OSError:
        return "tk.not_one"


_names_events = {}


def names_events(folder):
    """Can the scripts of this folder give the JXL folders of an event its new name (event_name.py)?
    An older jxl-photo has no such command: then nothing is asked, and nothing is said."""
    if release(folder)[1]:
        return False
    f = os.path.join(folder, WIZARD)
    try:
        s = os.stat(f)
        key = os.path.normcase(f), s.st_size, s.st_mtime_ns
        if key not in _names_events:
            data = Path(f).read_bytes()
            _names_events[key] = b"def _renamed_main(" in data and b'"not_told_photos"' in data
        return _names_events[key]
    except OSError:
        return False


_exports = {}


def new_exports(folder):
    """Do the scripts of this folder take a yes to JPEGs that were exported again, up to a number (exported.py)?"""
    if release(folder)[1]:
        return False
    f = os.path.join(folder, SCRIPTS[5])
    try:
        s = os.stat(f)
        key = os.path.normcase(f), s.st_size, s.st_mtime_ns
        if key not in _exports:
            data = Path(f).read_bytes()
            _exports[key] = b'"--new-export-yes", metavar' in data and b'"--new-export-step", metavar' in data
        return _exports[key]
    except OSError:
        return False


# "beside": only a presets file that lies beside the scripts is known, never the
# one in the user's own folder. For tests and trials from the sources.
ONLY = "JXLGUI_PRESETS"


def presets_file(folder):
    """Where the jxl-photo of this folder keeps its presets: beside the scripts,
    else in the user's own folder, as its menu looks for them. The only place
    that says so; the file may not be there yet."""
    f = os.path.join(folder, CONFIG)
    if os.path.exists(f) or os.environ.get(ONLY) == "beside":
        return f
    return os.path.join(os.environ.get("USERPROFILE") or str(Path.home()), CONFIG)


_marks = {}                                          # a file of presets -> (its size and date, the name the menu has for the export folders)


def export_marker(folder):
    """What the menu of this jxl-photo calls the export folders, as its file has it; None when it says nothing."""
    f = presets_file(folder)
    s = os.stat(f)
    k = s.st_size, s.st_mtime_ns
    if _marks.get(f, (None,))[0] != k:
        with open(f, encoding="utf-8-sig") as t:
            _marks[f] = k, json.load(t).get("export_marker")
    return _marks[f][1]


def own():
    """This program's own scripts, as a jxl-photo folder."""
    return str(paths.SCRIPTS_DIR)


def is_own(folder):
    return bool(folder) and os.path.normcase(os.path.realpath(folder)) == os.path.normcase(os.path.realpath(own()))


def known_as(folder):
    """The name under which the window keeps what it knows of a folder. That of
    its own scripts is a word: with each new version they lie somewhere else."""
    return "own" if is_own(folder) else folder


def in_use():
    """The folder Today works with: the chosen one, else the program's own, as
    soon as there is a preset for it (or a presets file nobody can read: that has
    to be said). "" when there is nothing yet."""
    if chosen():
        return chosen()
    try:
        with open(presets_file(own()), encoding="utf-8-sig") as f:
            d = json.load(f)
        some = not isinstance(d, dict) or bool(d.get("presets"))
    except FileNotFoundError:
        some = False
    except (OSError, ValueError):
        some = True
    return own() if some and not release(own())[1] else ""


def config_problem(folder):
    """The scripts set a presets file they cannot read aside and start a new
    one. The window never lets it come to that: it does not start them then."""
    try:
        with open(presets_file(folder), encoding="utf-8-sig") as f:
            return "" if isinstance(json.load(f), dict) else "tk.config"
    except FileNotFoundError:
        return "tk.no_config"
    except (OSError, ValueError):
        return "tk.config"


def chosen():
    """The folder in the settings, "" when there is none."""
    t = paths.read_json(paths.settings_file()).get("toolkit")
    return t if isinstance(t, str) and os.path.isabs(t) else ""


# --- the steps ----------------------------------------------------------------------

class Bad(ValueError):
    """Something in the steps file that cannot be used: a word for the page,
    what it is about, and the line."""

    def __init__(self, key, what="", line=0):
        super().__init__(key)
        self.key, self.what, self.line = key, str(what)[:120], line


def steps(folder):
    """(steps, problem). ([], None) when the file is not there: Today only
    looks. One mistake makes all of it unusable; nothing is guessed."""
    try:
        with open(os.path.join(folder, STEPS), "rb") as f:
            raw = f.read((1 << 16) + 1)
    except FileNotFoundError:
        return [], None
    except OSError as e:
        return [], {"key": "steps.unread", "what": str(e)[:200], "line": 0}
    try:
        return _steps(raw), None
    except Bad as e:
        return [], {"key": e.key, "what": e.what, "line": e.line}


def line_of(folder, preset):
    """The line of the steps file that names this preset, for a message."""
    try:
        with open(os.path.join(folder, STEPS), encoding="utf-8-sig") as f:
            return next((i for i, ln in enumerate(f, 1) if json.dumps(preset, ensure_ascii=False) in ln), 0)
    except (OSError, ValueError):
        return 0


def _steps(raw):
    if len(raw) > 1 << 16:
        raise Bad("steps.big")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Bad("steps.json", "UTF-8")
    lines = text.splitlines()

    def line(word, nth=1, after=0):
        """Where a word stands: its nth line, from a line on."""
        hits = [i for i, ln in enumerate(lines, 1) if i >= after and word in ln]
        return hits[min(nth, len(hits)) - 1] if hits else 0

    def once(pairs):
        d = {}
        for k, v in pairs:
            if k in d:
                raise Bad("steps.twice", k, line(json.dumps(k), 2))
            d[k] = v
        return d
    try:
        d = json.loads(text, object_pairs_hook=once)
    except json.JSONDecodeError as e:
        raise Bad("steps.json", e.msg, e.lineno)
    except RecursionError:
        raise Bad("steps.json")

    def keys(x, need, may, at):
        if not isinstance(x, dict):
            raise Bad("steps.form", str(x)[:40], at)
        for k in x:
            if k not in need + may:
                raise Bad("steps.key", k, line(json.dumps(k, ensure_ascii=False), after=at) or at)
        for k in need:
            if k not in x:
                raise Bad("steps.missing", k, at)
    keys(d, ("schema", "steps"), (), 1)
    if type(d["schema"]) is not int or d["schema"] != 1:
        raise Bad("steps.schema", d["schema"], line('"schema"'))
    if not isinstance(d["steps"], list) or not 1 <= len(d["steps"]) <= STEPS_MAX:
        raise Bad("steps.many", STEPS_MAX, line('"steps"'))
    out = []
    for n, s in enumerate(d["steps"], 1):
        at = line('"preset"', n)
        keys(s, ("preset",), ("first",), at)
        p, first = s["preset"], s.get("first")
        if not isinstance(p, str) or not p.strip() or p.startswith("-"):
            raise Bad("steps.name", p, at)
        if p in [o["preset"] for o in out]:
            raise Bad("steps.twice", p, at)
        if "first" in s:
            keys(first, ("program", "word", "nothing"), (), at)
            if not program_name(first["program"]):
                raise Bad("steps.program", first["program"], line('"program"', after=at))
            if not isinstance(first["word"], str) or not re.fullmatch(r"[a-z0-9_]{1,20}", first["word"]):
                raise Bad("steps.word", first["word"], line('"word"', after=at))
            if type(first["nothing"]) is not int or not 3 <= first["nothing"] <= 125:
                raise Bad("steps.nothing", first["nothing"], line('"nothing"', after=at))
        out.append({"preset": p, "first": dict(first) if first else None})
    return out


# --- a program of the user's that a step starts first -----------------------------------

def program_name(name):
    """A bare name of a Python file, and not one of the scripts: they have a
    door of their own, with their own checks."""
    return isinstance(name, str) and bool(re.fullmatch(r"[A-Za-z0-9_]{1,60}\.py", name)) and \
        name.lower() not in SCRIPTS


def program(folder, name):
    """(its bytes, sha-256, "") of a normal file directly in the folder;
    (b"", "", why) of anything else."""
    if not program_name(name):
        return b"", "", "first.name"
    f = os.path.join(folder, name)
    try:
        if name not in os.listdir(folder):           # its real name: no short one, no other spelling
            return b"", "", "first.gone"
        s = os.lstat(f)
        if not stat.S_ISREG(s.st_mode) or getattr(s, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            return b"", "", "first.link"
        with open(f, "rb") as t:
            data = t.read((1 << 20) + 1)
    except OSError:
        return b"", "", "first.gone"
    if len(data) > 1 << 20:
        return b"", "", "first.big"
    return data, hashlib.sha256(data).hexdigest(), ""


def _place(folder, name):
    return os.path.normcase(os.path.join(os.path.abspath(folder), name))


def allowed(folder, name):
    """The sum of the bytes the user allowed under this name, "" for none."""
    a = paths.read_json(paths.settings_file()).get("allowed")
    v = a.get(_place(folder, name)) if isinstance(a, dict) else ""
    return v if isinstance(v, str) else ""


def allow(settings, folder, name, sha):
    """Writes the user's yes into the settings: for these bytes, in this folder."""
    settings["allowed"] = {**settings.get("allowed", {}), _place(folder, name): sha}


def first_ready(folder, name, word):
    """(the program's bytes, "") when it may run now with this word: named so
    in the steps file, and exactly the bytes the user allowed."""
    if not any(s["first"] and (s["first"]["program"], s["first"]["word"]) == (name, word) for s in steps(folder)[0]):
        return b"", "first.not_named"
    data, sha, why = program(folder, name)
    if why:
        return b"", why
    return (data, "") if sha == allowed(folder, name) else (b"", "first.ask")


def may_run(script):
    """May this program start itself to run this file? Its own scripts, and
    those of the chosen folder while it is whole; nothing else."""
    script = Path(script).resolve()
    if script.name not in SCRIPTS or not script.is_file():
        return False
    if script.parent == paths.SCRIPTS_DIR.resolve():
        return True
    mine = chosen()
    return bool(mine) and Path(mine).resolve() == script.parent and not release(script.parent)[1]

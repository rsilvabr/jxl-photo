""""Show the command" (Convert, "More options"): the lines of jxl-photo's scripts that do
the same as the press, to copy into PowerShell. The scripts and their options come from where
the run itself takes them (convert.py: steps); here is only which photos one line can
stand for, from the widest to the narrowest:

  the whole folder that was opened   --mode 2 --keep-folders for the new folder beside, or
                                     the mode that was chosen
  one folder                         --mode 0 FOLDER RESULTS
  one photo                          --mode 0 PHOTO RESULTS

A line for a folder stands there only when the script would take exactly these photos from it:
those of the kinds it reads, asked of the scripts for the modes. Whatever the page leaves
out (a copy, a name twice, a damaged file, a photo that is there already and older) makes
it narrower. A copy of a photo that is no JXL takes two lines, with a folder for the JXLs
between them; nothing lies in that one yet, so the first line would pass over nothing and
the second would meet what is there: such a line takes the photos of the plan and no other.
tests/test_gui_command.py runs them and sets the files beside the window's.
"""
import os
import re
import time
import uuid

from . import beside, convert, engine, paths, safe, toolkit, ways
from .calls import Call, Problem

KEPT = re.compile(r"[A-Za-z0-9_:\\/.=+-]+")           # what PowerShell takes as it stands
DROP = {"--workers": 1, "--icc-cache-dir": 1, "--summary-json": 0, "--no-preflight": 0, "--mode": 1}      # {an option that changes no file: how many words follow it}
END = {engine.ENCODER: "encode", engine.DECODER: "decode", engine.TRANSCODER: "transcode", engine.RECOMPRESSOR: "recompress"}      # in the packed program (menu.py)


def quoted(word):
    """For PowerShell: in single quotes nothing has a meaning but a quote, and to it the
    typographic ones are quotes too."""
    w = str(word)
    return w if KEPT.fullmatch(w) else "'" + re.sub("(['\u2018\u2019\u201a\u201b])", r"\1\1", w) + "'"


def line(script, opts, src, out, mode, keep=False):
    first = [str(paths.APP_DIR / f"{paths.MENU}.exe"), END[script]] if paths.FROZEN else paths.script_command(script)
    # The recompressor asks at a prompt what the window decides by the settings: with nothing to read from it does the same.
    begin = "$null | & " if script == engine.RECOMPRESSOR else "& "
    return begin + " ".join(map(quoted, [*first, src, *([out] if out else []), "--mode", mode, *(["--keep-folders"] if keep else []), *opts]))


def told(opts):
    out, skip = [], 0
    for w in opts:
        if skip:
            skip -= 1
        elif w in DROP:
            skip = DROP[w]
        else:
            out.append(w)
    return tuple(out)


def reads(script, opts):
    """The kinds of photos this script takes from a folder."""
    if script == engine.ENCODER:
        return {"tiff"}
    if script in (engine.DECODER, engine.RECOMPRESSOR) or "--decode" in opts:
        return {"jxl"}
    return {"jpeg"} if "--force-transcode" in opts else {"jpeg", "png"}


norm = lambda p: os.path.normcase(os.path.normpath(p))


class Lines:
    def __init__(self, app, p):
        self.app, self.p, self.col = app, p, app.col
        self.capped = len(app.col.items) >= app.col.limit
        self.out, self.temp, self.n = [], "", 0
        self.names = {w[0].id: (w[1], w[2]) for w in p.wants}
        self.done = {}                               # normed path of a photo that needs no line -> True: it is there, and no older
        for i in p.exists:
            f = os.path.join(self.names[i.id][0], self.names[i.id][1][0]) if i.id in self.names else ""
            there = convert.stamp(f) if f else None
            self.done[norm(i.path)] = bool(there) and there[1] >= i.date

    # -- what a line would take

    def files(self, it):
        return [norm(f) for f in self.p.pages.get(it.id, [it.path])]

    def whole(self, script, opts, group, root, two=False):
        """The words for one line over all of this opened folder, or None. two: another line goes on from it."""
        p, way = self.p, self.p.way
        kinds, top = reads(script, opts), norm(root).rstrip("\\") + os.sep
        there = [i for i in self.col.items if i.kind in kinds and norm(i.path).startswith(top)]
        mine = {f: folder for it, folder, _ in group for f in self.files(it) if f.startswith(top)}
        if self.col.passed or self.col.aside or self.capped or not self._only(script, opts, there, mine, two):
            return None
        if way and not toolkit.is_own(self.app.ways.folder()):      # its folders have the names of another jxl-photo
            return None
        n, out = (way["n"], p.out if way["n"] == 2 else "") if way else (2, p.out if self.col.is_folder else os.path.join(p.out, os.path.basename(root)))
        try:
            at = self.app.ways.takes(p.task, p.opts, kinds, n, out, way["sub"] if way else "", (way or {}).get("mark", ""))
        except (Problem, KeyError):
            return None
        at = {k: v for k, v in at.items() if k.startswith(top)}
        copies = {norm(i.path) for i, why in p.left if why == "copy"}      # (the script knows them only once it has read them)
        if two and set(at) != set(mine) or not way and set(at) != {norm(i.path) for i in there} or not set(mine) <= set(at) or any(k not in mine and k not in copies and not self._harmless(script, opts, k) for k in at):
            return None
        if way and n != 2 and any(norm(at[k]) != norm(v) for k, v in mine.items()):
            return None
        mark = n in (6, 7) and (way.get("mark") or ways.usual_mark(self.app.ways.folder()))
        return n, out, ([] if n != 7 else ["--export-subfolder", way["sub"]]) + ([f"--export-marker={mark}"] if mark else [])

    def _harmless(self, script, opts, path):
        """Would the script pass over this one, for its file is there? One that is no older it
        leaves alone; not so a copy made by another recipe."""
        return script != engine.RECOMPRESSOR and "--decode" not in opts and script != engine.DECODER and self.done.get(path, False)

    def _only(self, script, opts, there, mine, two):
        return all(norm(i.path) in mine for i in there) if two else all(norm(i.path) in mine or self._harmless(script, opts, norm(i.path)) or self.p.way and self._left(i) for i in there)

    def _left(self, it):
        """The scripts leave it out by themselves in this mode."""
        return any(it is i and why != "own_name" for i, why in self.p.left)

    def folder(self, script, opts, group, d, two=False):
        """One folder, without those in it. The same line of a photo that lies alone would do as well."""
        if not any(os.path.isdir(x) and (norm(d) + os.sep).startswith(norm(x).rstrip("\\") + os.sep) for x in self.col.picked) or self.capped:
            return False
        kinds = reads(script, opts)
        there = [i for i in self.col.items if i.kind in kinds and norm(os.path.dirname(i.path)) == norm(d)]
        return len(there) > 1 and all(norm(i.path) in {f for it, _, _ in group for f in self.files(it)} or not two and self._harmless(script, opts, norm(i.path)) for i in there)

    # -- the lines

    def add(self, *a, **k):
        self.out.append(line(*a, **k))

    def note(self, key, a=""):
        if [key, a] not in self.out:
            self.out.append([key, a])

    def between(self):
        if not self.temp:
            self.temp = os.path.join(os.environ.get("TEMP") or os.path.expanduser("~"), time.strftime("jxl-photo between %Y%m%d-%H%M%S ") + uuid.uuid4().hex[:8])      # (letters of its own: two commands shown in one second never mix their photos)
        self.n += 1
        return os.path.join(self.temp, str(self.n))

    def make(self):
        p, groups = self.p, {}
        for t in p.todo:
            it = t[0]
            if it.id in p.prove:
                self.note("cmd.prove")
                continue
            every = it.id in p.finish and convert.ask_pages([(it, t[1])])[0]["all"]
            how = [(s, told(o)) for s, o in convert.steps(p.task, p.opts, it, every)]
            if len(how) == 2 and it.kind != "jpeg":  # (a JXL without loss knows none of the recompressor's rules about what is compressed already)
                how[1] = (how[1][0], tuple(how[1][1][:how[1][1].index("--on-downgrade")] + how[1][1][how[1][1].index("--on-downgrade") + 4:]) if "--on-downgrade" in how[1][1] else how[1][1])
            if p.opts.get("beside"):
                how[-1] = (how[-1][0], (*how[-1][1], "--on-left-out", "send", "--on-content-out", "send"))
            alone = len(how) == 2 and it.kind == "tiff" and len(it.pages or ()) != 1      # its other pages are no copies
            groups.setdefault((tuple(how), alone), []).append(t)
        for (how, alone), group in groups.items():
            self.group(how, group, alone)
        if any(i.kind == "jpeg" and i.id not in p.prove for i, _, _ in p.todo) and p.task in ("masters", "pack") and p.opts.get("verify"):
            self.note("cmd.verify")
        if self.temp:
            self.note("cmd.between", self.temp)
        return self.out

    def group(self, how, group, alone):
        (script, opts), last = how[0], how[-1] if len(how) == 2 else None
        rest, flat = list(group), self.p.way is None or self.p.way["n"] == 2
        # A copy made in one step from a photo that is no JXL is the encoder's work, in the folder of the recompressor's.
        named = last is None and (self.p.task not in ways.COPIES or group[0][0].kind == "jxl")
        if not alone and (flat or named):
            for root in [x for x in self.col.picked if os.path.isdir(x)]:
                mine = [t for t in rest if (norm(t[0].path)).startswith(norm(root).rstrip("\\") + os.sep)]
                w = self.whole(script, opts, mine, root, bool(last)) if mine else None
                if not w:
                    continue
                n, out, more = w
                keep = n == 2 and self.p.way is None
                if last:
                    t = self.between()
                    self.add(script, opts, root, t, 2, keep=True)
                    self.add(*last, t, out, 2, keep=keep)
                else:
                    self.add(script, [*opts, *more], root, out, n, keep=keep)
                rest = [t for t in rest if t not in mine]
        by = {}
        for t in rest:
            by.setdefault((os.path.dirname(t[0].path), t[1]), []).append(t)
        for (d, folder), l in by.items():
            if not alone and self.folder(script, opts, l, d, bool(last)):
                self.one(script, opts, last, d, folder)
                continue
            t = self.between() if last and not alone else ""
            for it, _, _ in l:
                files = self.p.pages.get(it.id, [it.path])
                if len(files) > 1:                   # (the decoder joins what it finds in a folder; the window hands it a list: pages.py)
                    self.note("cmd.pages", it.name)
                elif t:
                    self.add(script, opts, it.path, t, 0)
                else:
                    self.one(script, opts, last, files[0], folder, os.path.splitext(it.name)[0] + ".jxl")
            if t:
                self.add(*last, t, folder, 0)

    def one(self, script, opts, last, src, folder, name=""):
        """A folder or a photo; name: of the JXL between the two steps."""
        if last:
            t = self.between()
            self.add(script, opts, src, t, 0)
            self.add(*last, os.path.join(t, name) if name else t, folder, 0)
        else:
            self.add(script, opts, src, folder, 0)


def call_command(app, b):
    """{"lines": [a line, or [a sentence of the page, what it is about], ...]}"""
    if not app.col or not app.col.scanned or not app.col.done:
        raise Problem("err.scanning")
    safe.ask(app)
    p = convert.plan_of(app, b)
    if p.reading:
        raise Problem("cmd.not_yet")
    return {"lines": Lines(app, p).make(), "n": len(p.todo)}


CALLS = (Call("command", call_command),)

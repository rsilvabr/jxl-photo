"""Care of the archive, a part of Settings: are the JXLs of a folder in order, and what can be
put in order without compressing anything again?

**A look** (Look) reads and writes nothing. It asks jxl-photo's own two looks (engine.care_cmd): the quick
one over every JXL, at its boxes, and, where one of them holds a JPEG, the transcoder's audit, which makes that
JPEG again in memory. Their answers come as files that grow (the tables are in the scripts, above
ANSWER_KIND and at _order_quick), so Stop at any moment keeps what was looked at. The whole answer stays in
memory as long as this window lives (Look.rows): a press goes by that very answer, and by none of another
sitting. The numbers, and some names, go to care.json.

What these two leave open, a child of this window's own asks the scripts' functions (sound.py): whether an archive
whose JPEG does not come back still opens, before it is said that it does; and whether the picture of each other JXL is
the one its integrity record names. That reads every file whole, so it comes last, and Stop keeps the rest.
One without such a record is decoded whole. **What was not looked at is never called in order, and never offered**: only a file that
was seen to be whole can be pressed (finds). Written again, a damaged one would get another size, and a backup would copy it over its good one.

What lies behind a link in the folder is somebody else's folder: it is left out and named, as in "Free up space".

**A press** (in_order.py) hands the scripts a list: every file in which something was found that is ticked, and for
each of them every ticked mend. What is then done to a file the scripts decide, never this window.

What the page says of a file is one of GROUPS. "Does not come back" is the gravest
sentence of the page: it stands only on what the audit was told twice, never on a file
that could not be read, and never on a JXL without a JPEG in it, which is not counted.
A JPEG that comes back and has no line in checksums.md5 is compared with the photo it was
made from, where a preset of Sync says which one that is (packed_of.py). The presets are asked, too, whose
original still lies there (Care.originals): what they can't tell is "not known", never "the only copy".

The page never sends a path: a folder goes by the id it was offered with, or comes from
the dialog of Windows; a name by its place in the list that was shown.
"""
import contextlib
import hashlib
import json
import os
import shutil
import subprocess
import threading
import time

from . import aside, engine, others, pace, paths, programs, stopping, thumbs, toolkit, whose
from .calls import Call, Place, Problem

# group     what of the audit's answer falls into it
# same      the JPEG of its line, or the very JPEG that lies there now
# alone     a JPEG comes back, and there is nothing to compare it with
# newer     another one than the JPEG that lies there now, which is newer than the JXL
# other     another one than the JPEG that lies there now, and no date says why
# mended    those marks were taken out of it: the same picture, other bytes than the original's
# mendable  comes back as soon as the old marks of jxl-photo 2.0 are taken out
# aged      does not come back, and has such marks: a fault of 2.0 that nobody can mend. Its picture was seen to open
# broken    does not come back: asked twice. ("shut": nor does its picture open)
# another   another JPEG comes back than its line names: damaged, or made anew, or the line is an old one
# differs   asked twice, two answers
# damaged   no whole JXL any more, and nothing says that a JPEG was in it
# rotten    holds no JPEG, and its picture is not the one its integrity record names
# closed    holds no JPEG, has no such record, and does not open any more
# unread    can't be told now
# cloud     waits in the cloud: not looked at, for that would download it
# linked    lies behind a link in this folder: left out
GROUPS = ("same", "alone", "newer", "other", "mended", "mendable", "aged", "broken", "another", "differs", "damaged", "rotten", "closed", "unread", "cloud", "linked")
OF = {"same": "same", "back": "alone", "mendable": "mendable", "broken": "broken", "another": "another", "differs": "differs", "damaged": "damaged", "cloud": "cloud"}
BACK = ("same", "alone", "newer", "other", "mended")
# found     what else is said, of any JXL
# exif      IrfanView shows no camera data, and can (a mend: "camera")
# picture   without loss, and no small picture for Explorer, or one of another version of the photo (a mend: "picture")
# orig      a mendable one, and a JPEG of its name still lies there: better packed again from that one
# bare      has no camera data at all
# odd       its camera data can't be put right for sure: several blocks, a damaged one
# signed    something could be mended, but it may hold a signature
# unproven  holds no JPEG and opens, and has no integrity record to hold its picture against
# unasked   nobody has seen whether it is whole: the look was stopped, or that question came to nothing
# shut      of the "broken": its picture does not open any more either
# aged_hidden  of the "aged": IrfanView does not show its camera data, and that can't be mended
# lost      a leftover of a run that was ended, and its JXL is gone: it may be the photo itself
# torn      such a one that is cut: only unfinished
# folders   could not be listed
MORE = ("exif", "picture", "orig", "bare", "odd", "signed", "unproven", "unasked", "shut", "aged_hidden", "lost", "torn", "folders")
LISTS = (*GROUPS[1:], *MORE)                         # what "Which" can show
MENDS, FIRST = ("jpeg", "camera", "picture"), ("camera",)        # as the scripts call them; and what is ticked to begin with
HIDDEN = ("compressed", "behind", "offset")
KEEP, FOLDERS, SITTING = 300, 20, 3                  # names of a list; folders whose last look is kept; whole looks in memory
WAIT = 10                                            # seconds a script has for the photos in hand after Stop


def file():
    return paths.data_dir() / "care.json"


def key(folder):
    return os.path.normcase(os.path.normpath(folder))


def id_of(folder):
    return hashlib.sha256(key(folder).encode("utf-8", "surrogatepass")).hexdigest()[:16]


def into(p):
    """The folder each line of a preset that makes JXLs puts them into ("" where that can't be told); [] of every other preset."""
    if p.get("dest") != "jxl":
        return []
    out = []
    for r, x in zip(p["rows"], p.get("reach") or [None] * len(p["rows"])):
        to = r["dst"] or (x and x["out"] and x["out"][0][0]) or r["src"]       # (in export folders: the folder that holds them)
        out.append(os.path.normpath(to) if to and os.path.isabs(to) else "")
    return out


def packs(p):
    """Does this preset pack JPEGs without loss?"""
    return p.get("dest") == "jxl" and p.get("origin") == "jpeg" and p.get("how") in ("", "transcode_lossless")


def follow(c, out, heard, tell):
    """The answers of a script as they come: heard(each line). A line that is not whole yet waits for its end."""
    rest, f, last = b"", None, 0.0
    try:
        while True:
            ended = c.p.poll() is not None           # asked before the reading: nothing is written after it
            with contextlib.suppress(FileNotFoundError, PermissionError):
                f = f or open(out, "rb")      # noqa: SIM115
            new = f.read() if f else b""
            *lines, rest = (rest + new).split(b"\n")
            for line in lines:
                heard(json.loads(line))
                if time.monotonic() > last:
                    began = time.monotonic()
                    tell()
                    last = time.monotonic() + max(0.25, 10 * (time.monotonic() - began))
            if ended and not new:
                return
            if not new:
                time.sleep(0.1)
    finally:
        if f:
            f.close()


def said_last(file):
    """The last words a script has said, for one that did not get to its end."""
    try:
        words = [x for x in file.read_text("utf-8", "replace").splitlines() if x.strip() and "| INFO |" not in x]      # (its steps are no reason)
    except OSError:
        words = []
    return words[-1].strip()[-300:] if words else ""


def _writable(f):
    """May this window write there now? Nothing is written."""
    try:
        with open(f, "r+b"):
            return True
    except OSError:
        return False


def _seen_whole(r):
    """Was it seen in this look that its picture is whole? Of a packed one its JPEG tells: it came back, or does so without the old marks."""
    return r["g"] in ("mendable", *BACK) or r["g"] == "none" and r["sound"] in ("ok", "opens")


def finds(r):
    """What of this file could be mended, whatever is ticked: some of MENDS. The camera data of a "mendable" one only
    together with its JPEG (the scripts leave it otherwise)."""
    if r["spent"] or r["signed"] or not _seen_whole(r):
        return set()
    out = {"jpeg"} if r["g"] == "mendable" else set()
    if r["camera"] in HIDDEN and not r["stays"]:
        out.add("camera")
    if r["packed"] is False and r["lossless"] and r["picture"] in ("none", "old"):         # (one with loss shows quickly without)
        out.add("picture")
    return out


def wanted(r, ticks):
    f = finds(r)
    return (f - {"camera"} if r["g"] == "mendable" and "jpeg" not in ticks else f) & set(ticks)


class Look:
    """One folder being looked at, and what was found."""

    def __init__(self, care, folder):
        self.care, self.folder = care, folder
        self.n = self.done = 0
        self.rows, self.phase = {}, "boxes"          # {normcase(path): what is known of it}; phase: boxes, jpegs, pictures, decoding, places
        self.part = [0, 0]                           # how far the last three of these are
        self.links = {}                              # {a folder: is it, or one above it up to this one, a link?}
        self.folders, self.left_over = [], []        # that could not be read; leftovers whose JXL is gone
        self.began, self.stopping, self.stopped, self.over = time.monotonic(), False, False, False
        self.old = False                             # a libjxl from before 0.13 was asked, which can't read all of them
        self.child, self.stop_, self.left, self.stop_now = None, None, None, False      # stop_now: it only reads, and there is nothing to finish
        self.pairs, self.jpeg_lines = None, []       # what the presets that pack JPEGs say of it (Care.pairs)
        self.ticks, self.at = set(FIRST), time.time()

    def row(self, path):
        """spent: a press has had its turn with it, and there is nothing more to do before the next look. quick: why the quick look
        could not tell. stays: does the audit say that its camera data can't be put right? doubt: what it is when its picture opens.
        named: the MD5 of the JPEG it was made from, by its line. sound: its integrity record (ok, none), or "opens": without one, and decoded whole. of: there, gone or None (not known), its original."""
        k = os.path.normcase(path)
        if k in self.rows:
            return self.rows[k]
        r = self.rows[k] = {"path": path, "size": None, "date": None, "packed": None, "g": None, "quick": None, "camera": None, "picture": None, "lossless": None, "signed": None,
             "read_only": False, "stays": False, "doubt": "", "shut": False, "named": None, "sound": None, "jpeg": None, "beside": None, "of": None, "spent": False}
        if self.behind(path):
            r["g"] = "linked"
        return r

    def behind(self, path):
        """Does it lie behind a link in this folder, or is it one? The folder itself may be reached by one: it was chosen."""
        def link(d):
            if key(d) == key(self.folder) or os.path.dirname(d) == d:
                return False
            if d not in self.links:
                self.links[d] = os.path.isjunction(d) or os.path.islink(d) or link(os.path.dirname(d))
            return self.links[d]
        return link(os.path.dirname(path)) or os.path.islink(path)

    def tally(self):
        counts, lists = dict.fromkeys((*GROUPS, *MORE), 0), {g: [] for g in LISTS}

        def note(group, path):
            counts[group] += 1
            if group in lists and len(lists[group]) < KEEP:
                lists[group].append(path)
        none = 0
        for r in self.rows.values():
            g, path = r["g"], r["path"]
            if g == "none":
                none += 1
            elif g:
                note(g, path)
            if wanted(r, ("camera",)):
                note("exif", path)
            if "picture" in finds(r):
                note("picture", path)
            if g == "mendable" and r["of"] == "there":
                note("orig", path)
            if g in (None, "none", *BACK):
                if r["camera"] == "none":
                    note("bare", path)
                elif r["camera"] in ("several", "unread") or r["camera"] in HIDDEN and r["stays"] and not r["signed"]:
                    note("odd", path)
            if g == "none" and r["sound"] != "ok":
                note("unproven" if r["sound"] == "opens" else "unasked", path)
            if r["shut"]:
                note("shut", path)
            if g == "aged" and r["camera"] in HIDDEN:
                note("aged_hidden", path)
            if r["signed"] and finds({**r, "signed": False}) & {"jpeg", "camera"}:
                note("signed", path)
        for d in self.left_over:
            note("torn" if d.get("whole") is False else "lost", d["path"])
        for f in self.folders:
            note("folders", f)
        return counts, lists, none

    def result(self):
        counts, lists, none = self.tally()
        return {"folder": self.folder, "at": self.at, "files": self.n, "done": self.done, "none": none,
                "whole": self.over and self.done >= self.n, "old": self.old, "counts": counts, "lists": {k: v for k, v in lists.items() if v}}

    # -- the thread

    def run(self):
        """Raises Problem for what the page has to say."""
        home = paths.data_dir() / "care"
        home.mkdir(parents=True, exist_ok=True)
        for f in home.iterdir():                     # what a window that was killed has left
            with contextlib.suppress(OSError):
                if time.time() - f.stat().st_mtime > 86400:
                    shutil.rmtree(f) if f.is_dir() else f.unlink()
        mine = home / f"look-{os.getpid()}-{time.time_ns()}"
        mine.mkdir()
        self.stop_ = stopping.Stop()
        try:
            self._ask(mine, True)
            if not self.stopping:
                self._audit(mine)
            if not self.stopping:
                self.pictures()
            if not self.stopping:
                self.phase, self.left = "places", None
                self.care.originals(self)
        finally:
            self.child = None
            self.stop_.close()
            shutil.rmtree(mine, ignore_errors=True)

    def _audit(self, mine):
        """The JPEGs of the packed ones. Without any there is nothing to ask, but where a file could not be read, or is no whole
        JXL any more: that it once held a JPEG only the audit knows."""
        if all(r["packed"] is False for r in self.rows.values() if r["g"] not in ("cloud", "linked")):
            for r in self.rows.values():
                r["g"] = r["g"] or "none"
            self.done = self.n
            return
        for r in self.rows.values():
            r["g"] = "linked" if r["g"] == "linked" else None
        self.done, self.began, self.over, self.phase = 0, time.monotonic(), False, "jpegs"
        self._ask(mine, False)
        self._opens()

    def _opens(self):
        """The packed ones whose JPEG does not come back: is their picture whole, and which JPEG were they made from?"""
        def heard(r, d):
            r["named"] = d["named"]
            if r["doubt"]:
                r["shut"] = d["opens"] is False
                r["g"] = "broken" if r["shut"] or r["doubt"] == "broken" else r["doubt"] if d["opens"] else "unread"
        some = [r for r in self.rows.values() if r["doubt"] or r["g"] == "mendable"]
        for r in some:                               # (that the JPEG does not come back is known without an answer here)
            r["g"] = "broken" if r["doubt"] == "broken" else r["g"]
        self._sound("packed", some, heard)

    def pictures(self):
        """The others, by their integrity record: each is read whole. One without is decoded."""
        def heard(r, d):
            if (d["size"], d["date"]) != (r["size"], r["date"]):         # another file than the one whose boxes were read
                r["g"] = "unread"
            elif "opens" in d:
                r["sound"], r["g"] = "opens" if d["opens"] else None, "none" if d["opens"] else "closed" if d["opens"] is False else "unread"
            else:
                r["sound"], r["g"] = d["state"], {"bad": "rotten", "unread": "unread"}.get(d["state"], r["g"])
        some = [r for r in self.rows.values() if r["g"] == "none"]
        self.phase, self.part, self.left = "pictures", [0, len(some)], None
        self._sound("pictures", some, heard)

    def _sound(self, what, some, heard):
        """sound.py asks. An answer that does not come leaves the file as one that nobody could tell of."""
        if not some or self.stopping:
            return
        self.care.tell()
        by, size, read, began = {r["path"]: r for r in some}, sum(r["size"] or 0 for r in some), 0, time.monotonic()
        c = self.child = engine.Child(engine.sound_cmd(self.care.lanes()), low=True, env=paths.toolkit_env(paths.logs_dir(), toolkit.own()), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
        self.stop_now = True
        try:
            if self.stopping:                        # pressed in the instant before
                c.kill()
            c.p.stdin.write(json.dumps({what: [*by]}) + "\n")
            c.p.stdin.flush()
            told = 0.0
            for line in c.p.stdout:
                d = json.loads(line)
                if self.stopping or "over" in d:
                    continue
                if "decode" in d:                    # said before the first of them: it can take long
                    self.phase, self.part, self.left = "decoding", [0, d["decode"]], d["seconds"]
                    size, read, began = d["seconds"], 0, time.monotonic()
                    self.care.tell()
                    continue
                r = by[d["path"]]
                heard(r, d)
                read += d["seconds"] if self.phase == "decoding" else r["size"] or 0
                if what == "pictures":
                    self.part[0] += 1
                    spent = time.monotonic() - began
                    self.left = spent / read * (size - read) if read and spent > 3 else self.left
                if time.monotonic() > told:
                    self.care.tell()
                    told = time.monotonic() + .5
        except (OSError, ValueError, KeyError):
            pass
        finally:
            self.stop_now = False
            c.kill()
            c.done()

    def _ask(self, mine, quick):
        out, words = mine / ("quick.jsonl" if quick else "answer.jsonl"), mine / f"said{int(quick)}.txt"
        env = dict(paths.toolkit_env(paths.logs_dir(), toolkit.own()), TEMP=str(mine), TMP=str(mine), **{stopping.NAME: self.stop_.name})
        with open(words, "wb") as said:
            c = self.child = engine.Child(engine.care_cmd(self.folder, out, self.care.lanes(), quick), low=True, env=env,
                                          stdin=subprocess.DEVNULL, stdout=said, stderr=subprocess.STDOUT)
            if self.stopping:                        # pressed in the instant before
                c.kill()
            try:
                follow(c, out, self._heard_quick if quick else self._heard, self.care.tell)
            finally:
                c.kill()
                c.done()
        if not self.over and not self.stopping:
            raise Problem("care.failed", said_last(words) or f"exit code {c.p.wait(5)}")

    def _begins(self, d):
        self.n, self.folders = d["files"], [f for f in d["folders_unread"] if not self.behind(os.path.join(f, "x"))]
        self.left_over = [x for x in d.get("leftovers") or () if not (x.get("young") and (x.get("whole") is False or self._works())) and not self.behind(x["path"])]

    def _works(self):
        """Is a run at work, in this window or on its own around this folder? Then a file that is an hour old at the most can be its own."""
        app = self.care.app
        return bool(app.run and app.run.busy or app.today.busy) or others.scripts_around(self.folder)

    def _heard_quick(self, d):
        if "kind" in d:
            return self._begins(d)
        if "over" in d:
            self.over = True
            return
        r, state = self.row(d["path"]), d["state"]
        if r["g"] == "linked":
            return self._one_more()
        r.update({k: d[k] for k in ("size", "date", "packed", "camera", "picture", "lossless", "signed")}, read_only=bool(d["read_only"]), beside=d["jpeg_beside"])
        if state != "known":                         # (what an "unknown" one is, the audit is asked again)
            r["g"] = r["quick"] = "cloud" if state == "cloud" else "damaged" if d["reason"] == "damaged" else "unread"
            r["packed"] = None if state != "cloud" else r["packed"]
        self._one_more()

    def _one_more(self):
        self.done += 1
        spent = time.monotonic() - self.began
        self.left = spent / self.done * (self.n - self.done) if self.done >= 8 and spent > 3 else None

    def _heard(self, d):
        if "kind" in d:
            return self._begins(d)
        if "over" in d:
            self.over = True
            return
        state, r = d["state"], self.row(d["path"])
        if r["g"] == "linked":
            return self._one_more()
        group = "none" if state == "none" else OF.get(state, "unread")          # a word of a later version is no "no"
        if group == "none" and r["quick"]:            # it has seen no JPEG in it, and does not ask whether the rest is whole
            group = r["quick"]
        if group == "unread" and not os.path.isdir(self.folder):
            raise Problem("care.away", self.folder)              # its drive went: that is no answer about any file, and the look ends
        if group == "broken" and d.get("reason") != "no_jxl":            # (until it was seen whether it opens, nothing is said of it: _opens)
            r["doubt"], group = "aged" if d.get("reason") == "still_fails" else "broken", "unread"
        if state in ("back", "another"):
            if self.stopping:
                return                               # not compared any more: it counts as not looked at
            group = self._beside(d, "mended" if d.get("reason") == "mended" else group)
            if group is None:
                return
        if r["size"] is not None and (r["size"], r["date"]) != (d["size"], d["date"]):
            r["camera"] = r["picture"] = None        # saved again since the quick look: nothing is known of its boxes
        r.update(g=group, size=d["size"], date=d["date"], jpeg=d.get("jpeg"), read_only=bool(d.get("read_only") or r["read_only"]))
        # "stays" has many reasons, and only one of them speaks of the camera data: that nobody may write there is said as such.
        r["stays"] = d.get("irfanview") == "stays" and not r["read_only"] and not r["signed"] and _writable(d["path"])
        if d.get("irfanview") and r["camera"] is None:
            r["camera"] = "behind"
        if state != "none":
            r["packed"], r["beside"] = True, d.get("jpeg_beside")
        self.old = self.old or d.get("reason") == "old_djxl"
        self._one_more()

    def _beside(self, d, group):
        """The JPEG that came back, beside those that lie where the photos of this JXL are."""
        if self.pairs is None:
            self.pairs = self.care.pairs(self)
            if self.stopping:
                return None
        found, dates = [], []
        for f in self.pairs.get(os.path.normcase(d["path"]), ()):
            try:
                st = os.stat(f)
                if st.st_file_attributes & 0x441000:                     # it waits in the cloud, and reading would download it
                    continue
                dates.append(st.st_mtime_ns)
                found.append(self.sum(f))
            except (FileNotFoundError, NotADirectoryError):
                continue
            except OSError:
                return group if d["state"] == "another" else "unread"
            if self.stopping:
                return None
        if d.get("jpeg") in found:
            return "same"
        if d["state"] == "another" or not found or group == "mended":
            return group
        return "newer" if min(dates) > d["date"] else "other"

    def sum(self, f):
        h = hashlib.md5()
        with open(f, "rb") as t:
            while (b := t.read(1 << 22)) and not self.stopping:
                h.update(b)
        return h.hexdigest()

    # -- what a press would do

    def order(self, mends):
        """The files of a press: [(row, what was found and is ticked)], by the ticks and the mends that can be offered."""
        ticks = self.ticks & set(mends)
        return ticks, [(r, w) for r in self.rows.values() if r["size"] is not None and (w := wanted(r, ticks))]

    # -- from outside

    def stop(self):
        """The photos in hand are finished, for a moment at the most."""
        if self.stopping:
            return
        self.stopping = self.stopped = True
        c, s = self.child, self.stop_
        if c and s:
            s.set()
            t = threading.Timer(0 if self.stop_now else WAIT, c.kill)
            t.daemon = True
            t.start()

    def kill(self):
        self.stopping = self.stopped = True
        c = self.child
        if c:
            c.kill()


class Care:
    def __init__(self, app):
        self.app, self.lock, self.job, self.thread = app, threading.Lock(), None, None
        self.folder, self.error, self.asking, self.can = "", None, None, "on"
        self.sitting = {}                            # {key of a folder: its whole look, of this window and no other}
        d = paths.read_json(file())
        self.known = {k: v for k, v in d.get("folders", {}).items() if _is_result(v)} if isinstance(d.get("folders"), dict) else {}
        if self.known:
            self.folder = max(self.known.values(), key=lambda r: r["at"])["folder"]

    @property
    def busy(self):
        return self.job is not None

    # -- which folders

    def offers(self):
        """[(the name of a preset, a folder it puts JXLs of originals into)]: packed JPEGs first, then masters."""
        ps = self.app.today.presets
        return list(dict.fromkeys((p["name"], f) for some in (packs, aside.kind_of) for p in ps if some(p) for f in into(p) if f))

    def by_id(self, id_):
        for f in (*(f for _, f in self.offers()), *(r["folder"] for r in self.known.values()), self.folder):
            if f and id_of(f) == id_:
                return f
        raise Problem("care.gone")

    # -- whose original is there

    def _asked(self, look, some):
        """({a JXL: the photos it was made from, as the scripts themselves name them}, [(a folder, could that line be asked?)])
        of the lines that write into this folder, below it or above it, of the presets that are `some`."""
        t, lines = self.app.today, []
        here = key(look.folder).rstrip(os.sep) + os.sep
        for p in t.presets:
            for n, to in enumerate(into(p) if some(p) else (), 1):
                there = key(to).rstrip(os.sep) + os.sep if to else ""
                if not there or there.startswith(here) or here.startswith(there):
                    lines.append(([p["name"], n], there))
        if not any(there for _, there in lines) or not t.folder:
            return {}, [(there, False) for _, there in lines]
        d = {}
        try:
            c = self.asking = engine.Child(paths.child_command("packed_of") + [t.folder, look.folder, json.dumps([x for x, there in lines if there])], low=True, env=paths.toolkit_env(paths.logs_dir(), t.folder),
                                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
            if look.stopping:
                c.kill()
            out, _ = c.p.communicate()
            c.done()
            d = json.loads(out)
        except (OSError, ValueError):
            pass                                     # nobody can say: then there is nothing to compare with
        finally:
            self.asking = None
        d = d if isinstance(d, dict) else {}
        return d.get("pairs") or {}, [(there, x in (d.get("told") or ())) for x, there in lines]

    def pairs(self, look):
        """{a packed JXL: the JPEGs it was made from}"""
        found, look.jpeg_lines = self._asked(look, packs)
        return found

    def originals(self, look):
        """Of each file a press could write: does its original still lie where a preset of Sync reads it? Asked for what is said
        before the press, and only when there is something to mend. A packed JPEG is compared by its sum, where that is known."""
        some = [r for r in look.rows.values() if finds(r)]
        if not some:
            return
        if look.pairs is None and any(r["packed"] for r in some):
            look.pairs = self.pairs(look)
        others, lines = {}, []
        if not look.stopping and not all(r["packed"] for r in some):
            others, lines = self._asked(look, lambda p: not packs(p))
        look.part = [0, len(some)]
        for r in some:
            if look.stopping:
                return
            look.part[0] += 1
            if not look.part[0] % 50:
                self.tell()
            mine = (look.pairs, look.jpeg_lines) if r["packed"] else (others, lines)              # (a TIFF of its name is no original of a packed JPEG)
            r["of"] = self._original(look, r, self._photos(mine[0], r["path"]), mine[1])

    @staticmethod
    def _photos(found, path):
        """The photos a JXL was made from. A plan names the first page of a scan alone; the others lie beside it."""
        at, name = os.path.split(path)
        return next((found[k] for n in whose.names(os.path.splitext(name)[0]) if (k := key(os.path.join(at, n + ".jxl"))) in found), ())

    @staticmethod
    def _original(look, r, photos, lines):
        if r["beside"] is True:
            return "there"
        if r["g"] in ("newer", "other"):
            return "gone"                            # (another JPEG lies there now: this one is in the JXL alone)
        doubt, want = False, r["named"] if r["g"] == "mendable" else r["jpeg"]         # (what a mendable one gives back is not what it was made from)
        try:
            for f in photos:
                try:
                    st = os.stat(f)
                except (FileNotFoundError, NotADirectoryError):
                    continue
                if not r["packed"]:
                    return "there"
                if not want or st.st_file_attributes & 0x441000:         # nothing says which one it was; or it waits in the cloud, and reading would download it
                    doubt = True
                    continue
                now = look.sum(f)
                if look.stopping:                    # it may not have been read to its end
                    return None
                if now == want:
                    return "there"
        except OSError:
            return None
        k = key(r["path"])
        mine = [told for there, told in lines if not there or k.startswith(there)]
        return "gone" if mine and all(mine) and not doubt else None

    def lanes(self):
        """How many at a time: few beside a run."""
        n = pace.numbers(task="pack")
        busy = self.app.run and self.app.run.busy or self.app.today.busy
        return min(8, max(1, n["light" if busy else pace.chosen["how"] if pace.chosen["how"] in n else "normal"][0]))

    # -- what can be ticked

    def pictures(self):
        """Can small pictures be offered? "on"; "none": Explorer shows no JXLs by jxl-thumb here, so nobody would see them;
        "set": the settings of the scripts say off or keep. With "off" the script would take them out."""
        for script, name, value, _ in ((self.app.about or {}).get("menu") or {}).get("changed") or ():
            if script == "jxl_recompressor" and name == "EXPLORER_THUMBNAIL" and value not in ("auto", "on"):
                return "set"
        return "on" if thumbs.state()["state"] == "on" else "none"

    def mends(self):
        return [m for m in MENDS if m != "picture" or self.can == "on"]

    def look_of(self, folder=None):
        return self.sitting.get(key(folder or self.folder)) if folder or self.folder else None

    def tick(self, b):
        look = self.look_of()
        if self.job or not look or b.get("what") not in self.mends():
            raise Problem("care.again_first", status=409)
        (look.ticks.add if b.get("on") is True else look.ticks.discard)(b["what"])

    # -- to begin and to end

    def start(self):
        with self.lock:
            if self.job:
                raise Problem("care.on", status=409)
            if self.app.in_order.busy:
                raise Problem("ord.on", status=409)
            if not self.folder:
                raise Problem("care.gone")
            if programs.busy():
                raise Problem("prog.busy", status=409)
            if not os.path.isdir(self.folder):
                raise Problem("care.away", self.folder)
            self.error, self.job = None, Look(self, self.folder)
            self.thread = threading.Thread(target=self._run, args=(self.job,), daemon=True, name="care")
        self.thread.start()

    def _run(self, look):
        whole = False
        try:
            look.run()
            self.can = self.pictures()
            whole = True
        except Problem as e:
            self.error = {"key": e.key, "what": e.detail}
        except Exception as e:                       # noqa: BLE001 (whatever it is, the page hears of it)
            self.error = {"key": "care.failed", "what": f"{type(e).__name__}: {e}"[:300]}
        finally:
            look.at = time.time()
            if look.phase != "boxes" and (look.done or look.over):       # what was looked at stays; one that came to nothing leaves the last one alone
                k = key(look.folder)
                r, was = look.result(), self.known.get(k) or {}
                if not r["whole"]:
                    r["before"] = was.get("at") if was.get("whole") else was.get("before")
                self.sitting.pop(k, None)
                if whole:
                    self.sitting = dict([*self.sitting.items(), (k, look)][-SITTING:])
                self.keep(k, {**{x: was[x] for x in ("yes", "put") if x in was}, **r})
            self.job = None
            self.tell()

    def keep(self, k, r):
        self.known[k] = r
        self.known = dict(sorted(self.known.items(), key=lambda x: -x[1]["at"])[:FOLDERS])
        paths.update_json(file(), lambda d: {"folders": dict(sorted({**{a: b for a, b in (d.get("folders") if isinstance(d.get("folders"), dict) else {}).items() if _is_result(b)}, k: r}.items(),
                                                                    key=lambda x: -x[1]["at"])[:FOLDERS])})

    def pressed(self, look, was, done):
        """A press is over (in_order.py). was: {normcase(path): (the answer about it or None, may it be tried again?)}; done: {"id",
        "at", "n", "left": files without an answer}. The numbers of the page follow from the answers; nothing is looked at again."""
        for k, (d, again) in was.items():
            r = look.rows.get(k)
            if not r:
                continue
            did = d["did"] if d and d["state"] == "done" else ()
            if d and (d["size"], d["date"]) != (r["size"], r["date"]):
                if did and d["date"] == r["date"]:       # (a mend keeps the date)
                    r["size"] = d["size"]
                else:                                # another file by now: what the look said is not about it
                    r["spent"] = True
            if "camera" in did:
                r["camera"] = "shown"
            if "picture" in did:
                r["picture"] = "there"
            if "jpeg" in did:
                r["g"], r["jpeg"] = "same" if d.get("original") is True else "mended", d.get("jpeg")
            r["spent"] = r["spent"] or not again and not (did and not d["reason"])
        k = key(look.folder)
        r = self.known.get(k) or {}
        self.keep(k, {**r, **{x: v for x, v in look.result().items() if x != "at"}, "at": r.get("at", look.at), "yes": True, "put": done})
        self.tell()

    def stop(self):
        job = self.job
        if job:
            job.stop()
            if self.asking:
                self.asking.kill()
            self.tell()

    def close(self):
        """The window goes: what was looked at is kept."""
        job = self.job
        if job:
            job.kill()
            if self.asking:
                self.asking.kill()
            self.thread.join(20)

    # -- for the page

    def tell(self):
        self.app.notify({"t": "care", **self.public()})

    def order(self):
        """What stands above the button: how many files, and what is said before the yes. None without a look of this sitting."""
        look = self.look_of()
        return self.told(look, *look.order(self.mends())) if look and not self.job else None

    def told(self, look, ticks, some):
        """That, of these ticks and these files (Look.order)."""
        rows = [r for r, _ in some]
        n = {w: sum(r["of"] == w for r in rows) for w in ("there", "gone")}
        said = hashlib.sha256(json.dumps([key(look.folder), sorted(ticks), sorted((r["path"], r["size"], r["date"]) for r in rows)]).encode("utf-8", "surrogatepass")).hexdigest()
        return {"id": said, "aside": self.set_aside() if n["gone"] else [], "ticks": [m for m in MENDS if m in ticks], "n": len(rows), "size": sum(r["size"] for r in rows), "read_only": sum(r["read_only"] for r in rows), **n, "unknown": len(rows) - sum(n.values()),
                "by": {m: sum(m in w for _, w in some) for m in MENDS}, "unproven": sum(r["sound"] == "opens" for r in rows), "orig": sum(r["g"] == "mendable" and r["of"] == "there" for r in rows), "odd_answers": any(r["g"] == "differs" for r in look.rows.values())}

    def set_aside(self):
        """The newest folders of originals set aside that are there: an original that is not in its place may lie in one."""
        days = [x["path"] for x in self.app.aside._saved().values() if os.path.isdir(x["path"])]
        return sorted(days, key=os.path.basename, reverse=True)[:2]

    def public(self):
        j, r = self.job, self.known.get(key(self.folder)) if self.folder else None
        if j:
            r = {**j.result(), "live": True}
        offers = [{"id": id_of(f), "of": n, "at": f} for n, f in self.offers()]
        seen = {x["id"] for x in offers}
        return {"offers": offers, "others": [{"id": id_of(x["folder"]), "at": x["folder"]} for x in self.known.values() if id_of(x["folder"]) not in seen],
                "folder": self.folder, "id": id_of(self.folder) if self.folder else "", "error": self.error, "pictures": self.can, "order": self.order(),
                "job": {**dict(zip(("done", "n"), j.part if j.phase in ("places", "pictures", "decoding") else (j.done, j.n))), "left": j.left, "stopping": j.stopping, "phase": j.phase} if j else None,
                "result": r and {**{k: v for k, v in r.items() if k != "lists"}, "counts": {**dict.fromkeys((*GROUPS, *MORE), 0), **r["counts"]}, "which": [k for k in r["lists"] if r["lists"][k]]}}

    def shown(self, group):
        """The names of a list, as this result has them."""
        j, r = self.job, self.known.get(key(self.folder)) or {}
        l = (j.result()["lists"] if j else r.get("lists") or {}).get(group)
        return sorted(l or ()) if group in LISTS else []


def _is_result(r):
    """The file may be of another version, or edited."""
    number = lambda x: type(x) in (int, float)
    return isinstance(r, dict) and isinstance(r.get("folder"), str) and os.path.isabs(r["folder"]) and all(number(r.get(k)) for k in ("at", "files", "done", "none")) and \
        isinstance(r.get("counts"), dict) and all(type(v) is int for v in r["counts"].values()) and isinstance(r.get("lists"), dict) and \
        all(isinstance(v, list) and all(isinstance(x, str) for x in v) for v in r["lists"].values()) and \
        (r.get("put") is None or isinstance(r["put"], dict) and number(r["put"].get("at")) and type(r["put"].get("n")) is int and isinstance(r["put"].get("id"), str))


def call_care(app, b):
    c, do = app.care, b.get("do")
    if not do:
        threading.Thread(target=app.in_order.cuts, daemon=True, name="cut presses").start()
    if do in ("pick", "choose", "of") and c.busy:
        raise Problem("care.on", status=409)
    if do in ("pick", "choose", "of", "tick") and app.in_order.busy:
        raise Problem("ord.on", status=409)
    if do == "pick":
        p = app.shell.pick_folder(str(b.get("title") or "")[:120])
        if not p:
            return {**c.public(), "cancelled": True}
        c.folder, c.error = os.path.normpath(p), None
    elif do == "choose":
        c.folder, c.error = c.by_id(b.get("id")), None
    elif do == "of":                                 # from the card of a step
        mine = [f for n, f in c.offers() if n == b.get("name")]
        if mine and key(c.folder or ".") not in map(key, mine):
            c.folder, c.error = mine[0], None
    elif do == "look":
        c.start()
    elif do == "stop":
        c.stop()
    elif do == "tick":
        c.tick(b)
    elif do == "press":
        app.in_order.start(b)
    elif do == "names":
        here = key(c.folder).rstrip(os.sep) + os.sep
        return {"names": [os.path.relpath(f, c.folder) if os.path.normcase(f).startswith(here) else f for f in c.shown(b.get("group"))]}
    return c.public()


def _place(app, b):
    names, n = app.care.shown(b.get("group")), b.get("n")
    if type(n) is not int or not 0 <= n < len(names):
        return ""
    return markable(names[n])


def markable(f):
    if len(f) >= 260:
        raise Problem("care.long", f)                # Explorer can't mark it, and it is not gone
    return f


CALLS = (Call("care", call_care),)                   # it only reads: beside whatever runs
PLACES = (Place("care", _place, "mark"),)

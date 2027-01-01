"""Freeing space: originals that have a proven JXL are set aside, in a folder on
the same drive, put back, or at last deleted for good. The only page that takes
originals out of a library, and the only one that ever deletes any.

The scripts prove and act, photo by photo (jxl_photo_common.py, "Setting originals
aside"); here is what they are asked, and what became of it. The steps:

    look    each photo of the folders that were ticked: may it go, and why not.
            The list stays here; the page gets a number for it, good for one press
    set     the photos of that list, and no others. Each is compared with its JXL
            right before it goes: so fewer can go than the button said, never more
    back    all that lies in one dated folder, never over a file
    erase   for good, of one dated folder and one kind of photo: seven days after it was
            made, or as soon as the JXL is in the user's backup (backed.py). A look again,
            then the person types how many. Each is compared with its JXL once more

What is told of a press or a way back is counted on the disk, photo by photo: the
journal in the folder says why one stayed. "Can't be told" has a word of its own,
and a drive that is away is never "gone"; when it is back, History is put right.
"None was deleted" is said only where that is known of every photo (tell). The tables
are at the top of tests/test_gui_aside_page.py and tests/test_gui_aside_erase.py.
"""
import collections
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

from . import backed, engine, memory, others, pace, paths, programs, routine, stopping, toolkit, work
from .calls import Call, Place, Problem

KIND, FORMAT = "jxl-photo set aside look", 1        # of the scripts' answer to a look (ASIDE_LIST_KIND, ASIDE_FORMAT)
ORIGINALS = "originals"                              # what a dated folder holds, by every "start" line of its journal
EXPORTED = "replaced by a new export"                 # why an older JXL lies there, in its line of the journal (ASIDE_NEW_EXPORT)
ERASE_KIND = "jxl-photo set aside delete look"        # of the answer to a look before a delete (ASIDE_ERASE_KIND)
WAIT = 7 * 86400                                     # so long after the last press into a folder nothing in it can be deleted here, but for what is in the backup
SCRIPTS = {"tiff": engine.ENCODER, "jpeg": engine.TRANSCODER}        # which one deletes which kind
MASTER = 0.1                                         # up to this distance a JXL may stand for its TIFF here, whatever somebody wrote into the scripts (MASTER_MAX_DISTANCE; a lower one there counts: bounded); the word "master" goes further (convert.py: MASTERS)
KINDS = {".tif": "tiff", ".tiff": "tiff", ".jpg": "jpeg", ".jpeg": "jpeg", ".jpe": "jpeg", ".jfif": "jpeg"}
NO_PHOTO = {paths.ASIDE_JOURNAL, "checksums.md5", "checksums.md5.lock", "thumbs.db", "desktop.ini", ".ds_store"}
SHOWN = 500                                          # names in one answer
OLD = 2 * 86400                                      # seconds after which a list nobody pressed is swept


def notes_file():
    """What this window knows of the folders of originals set aside, and how quick it went."""
    return paths.data_dir() / "aside.json"


# --- the disk ------------------------------------------------------------------------

def plain(p):
    """Without Windows' prefix for long paths."""
    s = str(p)
    return "\\\\" + s[8:] if s.startswith("\\\\?\\UNC\\") else s[4:] if s.startswith("\\\\?\\") else s


def norm(p):
    return os.path.normcase(os.path.normpath(plain(p)))


def long(p):
    s = os.path.abspath(plain(p))
    return "\\\\?\\UNC\\" + s[2:] if s.startswith("\\\\") else "\\\\?\\" + s


def lies(p):
    """Is there something at this place? None: that can't be told."""
    try:
        os.lstat(long(p))
        return True
    except (FileNotFoundError, NotADirectoryError):
        return False
    except (OSError, ValueError):
        return None


def date_of(p):
    try:
        return os.stat(long(p)).st_mtime_ns
    except OSError:
        return None


def number_of(folder):
    """The number Windows keeps for a folder, whatever its name; None when it can't be asked."""
    try:
        return os.stat(folder).st_ino or None
    except OSError:
        return None


def volume(folder):
    """The number of the disk a folder is on; None when it can't be asked."""
    try:
        return os.stat(folder).st_dev & 0xFFFFFFFF
    except (OSError, ValueError):
        return None


def inside(folder):
    """([(path below it, bytes)] of the photos that lie in a dated folder, how
    many folders in it could not be looked into). A link is never followed."""
    out, shut, todo = [], 0, [""]
    while todo:
        d = todo.pop()
        try:
            with os.scandir(os.path.join(long(folder), d)) as it:
                for e in it:
                    s = e.stat(follow_symlinks=False)
                    if e.is_dir(follow_symlinks=False) and not getattr(s, "st_reparse_tag", 0):
                        todo.append(os.path.join(d, e.name))
                    elif e.name.lower() not in NO_PHOTO and not e.name.lower().endswith(".tmp"):
                        out.append((os.path.join(d, e.name), s.st_size))
        except OSError:
            shut += 1
    return out, shut


class Ledger:
    """What the journals of some dated folders say from here on, photo by photo: of
    one press, one way back or one delete, and of nothing before it. of: {the photo's
    place at home: {"begun", "done", "sha", "folder", "why", "words"}}. said: what the scripts
    said of it on their own lines, for a journal that can't be read any more."""
    BEGUN, DONE = {"set": "going", "erase": "deleting"}, {"set": "done", "back": "back", "erase": "deleted"}
    STAYS = ("kept", "already", "delete_kept")
    NONE = {"begun": False, "done": False, "sha": "", "why": "", "words": ""}
    LINE = re.compile(r"\] DELETED (FOR GOOD|BEFORE) \| (.+)$")

    def __init__(self, do, folders, at=None):
        """at: {folder: where to begin in its journal}, of a run that was cut; else its end as it is now."""
        self.do, self.at = do, {f: self._size(f) if at is None else at.get(f) or 0 for f in dict.fromkeys(folders)}
        self.begins, self.rest, self.runs, self.of = dict(self.at), {f: b"" for f in self.at}, {f: 0 for f in self.at}, {}
        self.said, self.mine, self._whole = {}, True, {}        # mine: False when another run was at it, and these lines are that one's

    @staticmethod
    def _size(folder):
        try:
            return os.stat(long(os.path.join(folder, paths.ASIDE_JOURNAL))).st_size
        except OSError:
            return 0

    @staticmethod
    def _key(folder, rel):
        return norm(os.path.join(os.path.dirname(os.path.dirname(folder)), rel))

    def read(self):
        """The new lines: [(the photo's place at home, what the line says)]."""
        out = []
        for f in self.at:
            try:
                with open(long(os.path.join(f, paths.ASIDE_JOURNAL)), "rb") as t:
                    t.seek(self.at[f])
                    new = t.read()
            except OSError:
                continue
            self.at[f] += len(new)
            *whole, self.rest[f] = (self.rest[f] + new).split(b"\n")
            for e in journal(whole):
                if self.do == "erase":               # one delete is one run of the scripts: what comes after it, the menu's or another window's, is not its own
                    self.runs[f] += e["at"] in ("delete_begin", "start")
                    if self.runs[f] > 1:
                        break
                if isinstance(e.get("source"), str) and e["at"] in (self.BEGUN.get(self.do), self.DONE[self.do], *self.STAYS):
                    k = self._key(f, e["source"])
                    x = self.of.setdefault(k, {**self.NONE, "folder": f})
                    if e["at"] in self.STAYS:
                        x.update({} if x["done"] else {"why": str(e.get("why") or "not_proven"), "words": str(e.get("words") or "")})
                    else:
                        x.update(folder=f, sha=e.get("sha256") or x["sha"], **{"done" if e["at"] == self.DONE[self.do] else "begun": True})
                    out.append((k, e["at"]))
        return out

    def hear(self, line, folder):
        """A line of the scripts themselves: that they deleted a photo, now or before."""
        m = self.LINE.search(line)
        if m and norm(m[2]).startswith(norm(folder) + "\\"):
            self.said[self._key(folder, norm(m[2])[len(norm(folder)) + 1:])] = "deleted" if m[1] == "FOR GOOD" else "before"

    def get(self, p):
        return self.of.get(norm(p["src"])) or {**self.NONE, "folder": p["folder"]}

    def deleted(self, p, there=True):
        """Is it known that this photo was deleted for good: "went" (by this very run), "before" (earlier, or by
        another), "" no? there: is its disk? Else what can be read under that letter now is another one's."""
        k = norm(p["src"])
        if self.get(p)["done"] or self.said.get(k) == "deleted":
            return "went" if self.mine else "before"
        return "before" if self.said.get(k) == "before" or there and self._all(p["folder"])[k][0] == "deleted" else ""

    def sum(self, p):
        """The photo's SHA-256 by the journal, "" when it has none."""
        return self.get(p)["sha"] or self._all(p["folder"])[norm(p["src"])][1]

    def _all(self, folder):
        """{a photo's place at home: [the last word of the whole journal on it, its sum]}."""
        if folder not in self._whole:
            out = self._whole[folder] = collections.defaultdict(lambda: ("", ""))
            try:
                for e in lines_of(folder):
                    if isinstance(e.get("source"), str) and e["at"] in ("going", "done", "back", "deleting", "deleted", "delete_kept"):
                        k = self._key(folder, e["source"])
                        out[k] = e["at"], str(e.get("sha256") or "") or out[k][1]
            except OSError:
                pass
        return self._whole[folder]


def journal(raw):
    """The lines of a journal that can be read."""
    for b in raw:
        try:
            e = json.loads(b.removeprefix(b"\xef\xbb\xbf").decode("utf-8", "surrogatepass"))
        except (ValueError, RecursionError):
            continue
        if isinstance(e, dict) and isinstance(e.get("at"), str):
            yield e


def lines_of(folder):
    """Those of the journal of a dated folder. OSError."""
    with open(long(os.path.join(folder, paths.ASIDE_JOURNAL)), "rb") as f:
        yield from journal(f)


def told(folder):
    """What the journal of a dated folder says of the whole: its "start" lines, and the
    photos it knows the way home of, by their path below it. OSError."""
    begun, known = [], set()
    for e in lines_of(folder):
        if e["at"] == "start":
            begun.append(e)
        elif e["at"] in ("going", "done") and isinstance(e.get("source"), str):
            known.add(norm(e["source"]))
    return begun, known


def opens(folder, begun=None):
    """When the seven days of a dated folder are over, by the last press into it as
    its journal says; None when that can't be told: then they never are."""
    try:
        when = [datetime.fromisoformat(e["when"]).timestamp() for e in (told(folder)[0] if begun is None else begun)]
        return max(when) + WAIT if when else None
    except (OSError, KeyError, TypeError, ValueError, OverflowError):
        return None


def past(day):
    return day is not None and time.time() >= day


def sha_of(p):
    h = hashlib.sha256()
    with open(long(p), "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# --- the look's answer ------------------------------------------------------------------

class Bad(ValueError):
    """An answer that is not what the scripts write."""


def read_look(file):
    """The runs of the scripts' answer, every field that is used here checked."""
    d = json.loads(Path(file).read_text("utf-8"))
    ok = isinstance(d, dict) and d.get("kind") == KIND and d.get("format") == FORMAT and isinstance(d.get("runs"), list)
    whole = lambda x: type(x) is int and x >= 0
    for r in d["runs"] if ok else ():
        ok = ok and isinstance(r, dict) and all(isinstance(r.get(k), str) for k in ("script", "input", "folder")) and isinstance(r.get("photos"), list) and \
            (r.get("refused") is None and bool(r["folder"]) or isinstance(r.get("refused"), dict) and isinstance(r["refused"].get("why"), str)) and \
            all(isinstance(p, dict) and isinstance(p.get("source"), str) and os.path.isabs(p["source"]) and isinstance(p.get("why"), str) and
                whole(p.get("size")) and whole(p.get("mtime_ns")) and isinstance(p.get("outputs"), list) for p in r["photos"])
    if not ok:
        raise Bad("not the answer of a look")
    return d


def read_erase(file):
    """The answer to a look before a delete, checked in the same way."""
    d = json.loads(Path(file).read_text("utf-8"))
    whole = lambda x: type(x) is int and x >= 0
    ok = isinstance(d, dict) and d.get("kind") == ERASE_KIND and d.get("format") == FORMAT and isinstance(d.get("folder"), str) and isinstance(d.get("script"), str) and \
        isinstance(d.get("photos"), list) and whole(d.get("deleted")) and whole(d.get("untold")) and isinstance(d.get("not_looked_into"), list) and \
        (d.get("refused") is None or isinstance(d["refused"], dict) and isinstance(d["refused"].get("why"), str)) and \
        all(isinstance(p, dict) and isinstance(p.get("file"), str) and p["file"] and not os.path.isabs(p["file"]) and isinstance(p.get("why"), str) and whole(p.get("size")) and
            isinstance(p.get("outputs"), list) and all(isinstance(o, dict) and isinstance(o.get("path"), str) and whole(o.get("size")) and whole(o.get("mtime_ns")) for o in p["outputs"])
            for p in d["photos"])
    if not ok:
        raise Bad("not the answer of a look")
    return d


class Erase:
    """What may be deleted for good of one kind of photo in one dated folder. The
    scripts say which are proven; the window adds the day, and the backup."""

    def __init__(self, id_, kit, folder, kind, backup, file, d):
        self.id, self.kit, self.folder, self.kind, self.backup, self.file, self.d = id_, kit, folder, kind, backup, str(file), d
        self.sum, self.refused = _sum(file), d["refused"]
        base = os.path.dirname(os.path.dirname(folder["path"]))
        mine = [] if self.refused else [p for p in bounded(d["photos"], SCRIPTS[kind]) if p["why"] != "other_script"]      # (the other kind has a look of its own)
        self.photos = [{"src": os.path.join(base, p["file"]), "rel": p["file"], "size": p["size"], "kind": kind, "date": p.get("mtime_ns"), "folder": folder["path"], "base": base, "why": p["why"], "words": str(p.get("words") or ""),
                        "proof": p.get("proof") or "", "jxls": [(o["path"], o["size"], o["mtime_ns"]) for o in p["outputs"]]} for p in mine]
        self.go, self.said, self.held = [], {}, {}           # held: what judge() proved of the backup

    def jxls(self, photos=None):
        return [j for p in (self.photos if photos is None else photos) if not p["why"] for j in p["jxls"]]

    def judge(self, check=False, each=lambda done, of: None, stop=lambda: False):
        """Which photos may be deleted now, and what is said of the backup: {"yes", "no", "unknown": how many
        are in it; "why" something can't be told; "last": when the last copy was made; "day"; "over": it has come;
        "asked": the copies were read}. Once the day is over nobody needs the backup, and its copies are read
        only when that is asked for (check). Raises backed.Stopped."""
        may, day = [p for p in self.photos if not p["why"]], opens(self.folder["path"])
        asked, answer, last = check or not past(day), {}, ""
        if asked:
            answer, why, last, self.held = backed.ask(self.backup, self.jxls(), each, stop)
        else:
            why = backed.problem(self.backup) or backed.apart(self.backup, [j[0] for j in self.jxls()])
        for p in may:                                # every JXL of it: a scan has several
            said = {answer.get(j[0], "unknown") for j in p["jxls"]} or {"unknown"}
            p["backed"] = "no" if "no" in said else "unknown" if "unknown" in said else "yes"
        over = past(day)
        self.go = [p for p in may if over or p["backed"] == "yes"]
        self.said = {**{k: sum(p["backed"] == k for p in may) for k in ("yes", "no", "unknown")}, "why": why, "last": last, "day": day, "over": over, "asked": asked}

    def stands(self):
        """At the press: may each photo of the question still go? The day has come, or its JXLs and
        their copies are what they were when they were compared, by size, date, place and disk."""
        if past(opens(self.folder["path"])):
            return True
        files = self.jxls(self.go)
        return all(p["backed"] == "yes" for p in self.go) and len(backed.still(self.backup, files, self.held)) == len({j[0] for j in files})

    def public(self):
        stay, n = [p for p in self.photos if p["why"]], len(self.go)
        return {"id": self.id, "folder": self.folder["id"], "path": self.folder["path"], "kind": self.kind, "refused": self.refused and {"why": self.refused["why"], "words": str(self.refused.get("words") or "")[:600]},
                "n": n, "size": sum(p["size"] for p in self.go), "lossy": sum(p["proof"] == "same_picture" for p in self.go), "backup": self.said, "waits": sum(not p["why"] for p in self.photos) - n,
                "stay": len(stay), "why": reasons(stay), "deleted": self.d["deleted"], "untold": self.d["untold"], "shut": len(self.d["not_looked_into"])}


class Look:
    """What a look said: which photos may go, and why the others stay. id: the
    number the page has for it. It belongs to exactly what it looked at: asked holds
    the names, the recipes and the folders of its own, the page speaks from these, and
    when one of them is another now the look is gone (Aside.stands)."""

    def __init__(self, id_, kit, asked):
        self.id, self.kit, self.asked = id_, kit, asked
        self.at, self.photos, self.refused, self.lists, self.sums, self.passed = time.time(), {}, [], [], {}, 0

    def add(self, n, file, d):
        """The answer for preset n of those that were asked."""
        self.sums[str(file)] = hashlib.sha256(Path(file).read_bytes()).hexdigest()
        script, runs = "", []
        for r in d["runs"]:
            self.passed += r["passed_over"] if type(r.get("passed_over")) is int else 0
            if r["refused"]:
                self.refuse(r["input"], r["refused"]["why"], r["refused"].get("words") or "", clash(r["photos"]) if r["refused"]["why"] == "two_for_one" else [])
                continue
            script, go = r["script"], []
            r = {**r, "photos": bounded(r["photos"], script)}
            base = os.path.dirname(os.path.dirname(plain(r["folder"])))
            for p in r["photos"]:
                x = {"src": plain(p["source"]), "size": p["size"], "kind": p.get("kind") or KINDS.get(os.path.splitext(p["source"])[1].lower(), "tiff"), "why": p["why"], "words": str(p.get("words") or ""),
                     "proof": p.get("proof") or "", "d": p["distance"] if type(p.get("distance")) in (int, float) else None, "folder": plain(r["folder"]), "base": base, "date": p["mtime_ns"]}
                had = self.photos.get(norm(x["src"]))
                if had is None or had["why"] and not x["why"]:           # in two presets: it may go when one of them lets it
                    self.photos[norm(x["src"])] = x
                if not p["why"]:
                    go.append(p)
            if go:
                runs.append(dict(r, photos=go))
        if runs:                                     # only what may go is ever on the list of a press
            self.lists.append({"n": n, "script": script, "list": dict(d, runs=runs)})

    def refuse(self, src, why, words="", names=()):
        self.refused.append({"src": plain(src), "why": why, "words": words[:600], "names": list(names)[:60], "n": len(names)})

    @property
    def go(self):
        return [p for p in self.photos.values() if not p["why"]]

    @property
    def stay(self):
        return [p for p in self.photos.values() if p["why"]]

    def public(self):
        go, stay, ways = self.go, self.stay, {}
        for p in go:
            w = ways.setdefault((p["proof"], p["d"] if p["proof"] == "same_picture" else None), [0, 0])
            w[0] += 1
            w[1] += p["size"]
        return {"id": self.id, "at": self.at, "of": [{**{k: a[k] for k in ("name", "sum", "rows", "kind", "made")}, "folders": [r["src"] for r in a["of"]]} for a in self.asked], "n": len(go), "size": sum(p["size"] for p in go), "kinds": kinds(go),
                "ways": [{"proof": k, "d": d, "n": n, "size": s} for (k, d), (n, s) in sorted(ways.items(), key=lambda w: (w[0][0], w[0][1] or 0))],
                "stay": len(stay), "why": reasons(stay), "renamed": sum(p["why"] == "other_place" and p["kind"] == "tiff" for p in stay), "refused": self.refused, "folders": sorted({p["folder"] for p in go}), "passed": self.passed}


def clash(photos):
    """Of a folder that was refused: the photos that share the name of a JXL."""
    by = {}
    for p in photos:
        for o in p["outputs"]:
            by.setdefault(norm(o.get("path") if isinstance(o, dict) else o), []).append(os.path.basename(p["source"]))
    return [n for some in by.values() if len(some) > 1 for n in some]


def _why_above(d):
    """The word for a JXL above the distance up to which its TIFF may go: a master, only not one for this page; else a smaller copy."""
    from . import convert

    return "above_free" if d is not None and MASTER < d <= convert.MASTERS else "above_limit"


def bounded(photos, script):
    """The photos of an answer as this page takes them: a TIFF whose JXL is above MASTER stays, also where somebody raised that
    limit in the encoder; one of which nobody says the distance too. The scripts have judged them before by their own limit,
    so fewer can go by this and never more. A JPEG that comes back byte for byte has no distance."""
    out = []
    for p in photos:
        d = p.get("distance")
        if script == engine.ENCODER and p["why"] == "above_limit":      # the scripts' own limit, which they say with the distance: up to MASTERS it is a master all the same
            m = re.search(r"\(distance ([0-9.]+)\)", str(p.get("words") or ""))
            p = {**p, "why": _why_above(float(m[1]) if m and m[1].replace(".", "", 1).isdigit() else None)}
        if script == engine.ENCODER and not p["why"] and not (type(d) in (int, float) and d <= MASTER):      # (no number is above it, and so is what is none)
            known = type(d) in (int, float) and d > MASTER
            p = {**p, "why": _why_above(d) if known else "distance_unknown", "words": f"its JXL is a smaller copy, not an archive of it (distance {float(d):g})" if known else "its JXL does not say how it was encoded"}
        out.append(p)
    return out


def kinds(photos):
    """{"tiff": how many, "jpeg": how many}, only those there are."""
    out = {}
    for p in photos:
        out[p["kind"]] = out.get(p["kind"], 0) + 1
    return out


def same_choice(shown, now, x):
    """The recipe is another one than the page showed: are the ticked folders, the kind and the
    distance the same all the same (a drive was plugged in, a program is newer)? Then a look at it as it is now is what was asked for."""
    try:
        return shown is not None and shown["sum"] == x["sum"] and all(shown[k] == now[k] for k in ("kind", "d")) and all(shown["rows"][n]["src"] == now["rows"][n]["src"] for n in x["rows"])
    except (IndexError, TypeError):
        return False


def fits(answer, rows, run):
    """Is this the answer for the folders that were asked, and for no other? The wizard
    may have read another list, or a preset that was saved with another folder since."""
    for r in answer["runs"]:
        k, at = r.get("row"), norm(r["input"])
        if at not in {norm(rows[n - 1]["src"]) for n in run} or type(k) is int and len(rows) > 1 and not (k in run and norm(rows[k - 1]["src"]) == at):
            return False
        if any(norm(p["source"]) != at and not norm(p["source"]).startswith(at.rstrip("\\") + "\\") for p in r["photos"]):
            return False
    return True


def reasons(photos):
    """[[why, how many]], the most frequent first."""
    out = {}
    for p in photos:
        out[p["why"]] = out.get(p["why"], 0) + 1
    return sorted(map(list, out.items()), key=lambda x: (-x[1], x[0]))


# --- what became of it -----------------------------------------------------------------------

def days(folder):
    """All dated folders beside this one, itself among them."""
    top = os.path.dirname(folder)
    try:
        with os.scandir(long(top)) as it:
            return [os.path.join(top, e.name) for e in it if e.is_dir(follow_symlinks=False)]
    except OSError:
        return []


def is_it(p, place, sha=""):
    """Is the file at this place this very photo: by its bytes where the journal has
    their sum, else by size and date, which a rename leaves as they are?"""
    try:
        s = os.stat(long(place))
        return s.st_size == p["size"] and (sha_of(place) == sha if sha else p.get("date") == s.st_mtime_ns)
    except OSError:
        return False


def outcome(do, photos, ledger, there=True):
    """Each photo gets one word, from the lines of this very run and from the disk:

        went       it has its line of the end, and lies where that says; or it was begun, and is there.
                   Of a delete the line is enough, also when the drive is away now; but a photo that lies in
                   the folder, whole, was not deleted, whatever was said (a drive that is pulled can lose its last writes)
        before     a delete found it deleted for good already, or another run did it
        stayed     with why
        already    it lay in the folder before
        elsewhere  whole, in another place or with another name (place)
        untold     its delete was begun, has no end, and it is found nowhere
        missing    in no place at all: said only when every dated folder was asked
        unknown    its drive is away, or a place can't be looked at

    A file of the same name proves nothing: the folder can hold an older one."""
    asked = {}
    for p in photos:
        x, name = ledger.get(p), p["rel"]
        p["folder"] = x["folder"] if x["done"] or x["begun"] else p["folder"]
        here = os.path.join(p["folder"], name)
        home, folder = (lies(p["src"]), lies(here)) if there else (None, None)
        p["is"], why, gone = "", x["why"], ledger.deleted(p, there) if do == "erase" else ""
        if gone == "went" and folder and is_it(p, here, ledger.sum(p)):
            p["is"], why = "stayed", "still_there"
        elif gone == "went" or gone and folder is None:
            p["is"] = gone
        elif home is None or folder is None:
            p["is"] = "unknown"
        elif do == "set":
            if folder and (x["done"] or x["begun"] and (not home or is_it(p, here, x["sha"]))):
                p["is"] = "went"
            elif home:
                p["is"], why = "stayed", why or "not_reached"
            elif folder:
                p["is"] = "already"
        elif do == "back":
            if folder:
                p["is"], why = "stayed", why or ("place_taken" if home else "not_back")
            elif home:
                p["is"] = "went"
        elif folder:
            p["is"], why = "stayed", why or "not_reached"
        elif home and is_it(p, p["src"], ledger.sum(p)):
            p["is"], p["place"] = "elsewhere", os.path.dirname(p["src"])
        elif gone:
            p["is"] = gone
        if not p["is"]:
            base = os.path.dirname(p["folder"])
            if base not in asked:
                asked[base] = _Lying(days(p["folder"]))
            p["place"] = asked[base].find(p, name, x["sha"] or ledger.sum(p))
            p["is"] = "elsewhere" if p["place"] else "untold" if x["begun"] and do == "erase" else "missing"
        if p["is"] == "stayed":
            p["why"], p["words"] = why, x["words"]
    return photos


class _Lying:
    """All that lies in some dated folders, for a photo that is not where it should be."""

    def __init__(self, folders):
        self.folders, self.by = folders, None

    def find(self, p, name, sha):
        """The folder in which this photo lies under its name, or its whole path when somebody gave it
        another one; "" nowhere. Another name is believed only with the sum of all its bytes."""
        d = next((d for d in self.folders if is_it(p, os.path.join(d, name), sha)), "")
        if d or not sha:
            return d
        if self.by is None:
            self.by = {}
            for d in self.folders:
                for rel, size in inside(d)[0]:
                    self.by.setdefault(size, []).append(os.path.join(d, rel))
        return next((f for f in self.by.get(p["size"], ()) if date_of(f) == p.get("date") and is_it(p, f, sha)), "")


WAYS = "went", "stayed", "before", "elsewhere", "already", "missing", "unknown", "untold"


def tell(do, photos):
    """The numbers of an end and its words, for the page, for a run that was cut, and for History: nobody else
    counts them. n, size, kinds: of what went; why_stay, places; and

        head    the sentence it begins with: do (some went), do + "0" (none went, and that is known of every
                photo), "_before" (none now, some earlier), "_unsure" (none is known to have gone, which is another thing)
        says    [[what, how many]] of all others, in the order of the page"""
    of = {k: [p for p in photos if p["is"] == k] for k in WAYS}
    r = {"n": len(of["went"]), "size": sum(p["size"] for p in of["went"]), "kinds": kinds(of["went"]), "stay": len(of["stayed"]), "why_stay": reasons(of["stayed"]),
         "places": sorted({p["place"] for p in of["elsewhere"]})[:6], **{k: len(of[k]) for k in WAYS[2:]}}
    unsure = r["missing"] or r["unknown"] or r["untold"] or not photos        # (none: which ones they were is not known any more)
    return {**r, "head": do + ("" if r["n"] else "_unsure" if unsure else "_before" if r["before"] else "0"), "says": [[k, r[k]] for k in ("untold", "unknown", "missing", "before", "stay", "elsewhere", "already") if r[k]]}


# --- a piece of work --------------------------------------------------------------------------------

_BACK = re.compile(r"(STAYS IN THE FOLDER|CHANGED|NOT FOUND)(?:[^|]*?\((.*)\))?[^|]*\| (.+)$")
_ERROR = re.compile(r"(?:\| ERROR \| |^ERROR: |^✗ )(.+)$")
_FULL = re.compile(r"No space left|WinError 112|Errno 28")
_REJECTED = re.compile(r"Entry REJECTED by \S+: (.+)")            # the wizard's word for a folder whose command a script refused
_TWO = re.compile(r"two photos would share one JXL name")
_STAYS = tuple((re.compile(a), b) for a, b in (                     # the scripts' words for a photo that did not come back
    ("a file lies at its old place", "place_taken"), ("old place cannot be looked at", "home_unread"), ("no line of the journal says|nothing says safely", "no_home"),
    ("cannot be read to the end", "unreadable"), ("old folder cannot be made", "no_folder"), ("stopped before it", "stopped"), ("open in another program", "open_elsewhere"), ("came in meanwhile", "came_in"),
    ("refused the rename|does not let it be taken", "rename_failed")))
_BUSY = re.compile(r"another run is setting originals aside")


class Job:
    """What is at work now: a look, a press or a way back. n, size: what it is about."""

    def __init__(self, do, n=0, size=0):
        self.do, self.n, self.size, self.at, self.t0 = do, n, size, time.time(), time.monotonic()
        self.looks = do in ("look", "erase_look")                             # it writes nothing
        self.went = self.went_size = self.kept = 0
        self.of, self.folder, self.step = [0, 0], "", None                    # the folder at work: which, of how many; its name; [so many looked at, of so many]
        self.backup = None                                                    # while the copies in the backup are read: {"read", "size": bytes, "day": from when on nobody needs that}
        self.rate = 0.0                                                       # bytes a second, the last time
        self.stopping = self.killed = False
        self.dir = routine.new_folder(routine.looks_dir() if self.looks else routine.runs_dir(), "aside_" + do)
        self.priority = "normal" if self.looks else pace.priority()
        self.crew = engine.Crew(pace.PRIORITIES[self.priority])
        self.child, self.button, self.hand, self.said, self.log = None, None, threading.Lock(), [], ""

    def run(self, cmd, folder, logs, each, name):
        """One program from its start to its end: its exit code; None when it was
        not started, or did not end by itself."""
        env = paths.toolkit_env(logs, folder) if self.looks else routine.run_env(folder, logs)
        with self.hand:
            if self.stopping:
                return None
            self.button, self.log = stopping.Stop(), str(self.dir / f"{name}.log")
            env[stopping.NAME] = self.button.name
            self.child = engine.Child(cmd, crew=self.crew, env=env, cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")

        def line(s):
            if s:
                self.said = (self.said + [s])[-40:]
            each(s)
        try:
            return routine.read_out(self.child, self.log, line)
        finally:
            with self.hand:
                self.child = None
                self.button.close()

    def stop(self, now=False):
        """The photo in hand is finished, and no other begins. A look, which writes
        nothing, ends at once. now: everything does."""
        with self.hand:
            self.stopping, self.killed = True, self.killed or now
            if self.child:
                self.button.set()
                if now or self.looks:
                    self.child.kill()

    def turn(self, priority):
        if priority in pace.PRIORITIES:
            self.priority = priority
            self.crew.turn(pace.PRIORITIES[priority])

    @property
    def wrong(self):
        """The scripts' own last words about an error."""
        return next((m[1].strip()[:600] for s in reversed(self.said) for m in [_ERROR.search(s)] if m), "")

    def left(self):
        """Seconds until the end, by the bytes so far; None as long as that is a guess."""
        spent, done = time.monotonic() - self.t0, self.went_size
        if self.backup:
            b = self.backup
            spent = time.monotonic() - b["t0"]
            rate = b["read"] / spent if spent > 5 and b["read"] else self.rate
            return (b["size"] - b["read"]) / rate if rate and b["size"] and not self.stopping else None
        return spent / done * (self.size - done) if self.do in ("set", "erase") and spent > 5 and self.went + self.kept > 2 and done and not self.stopping else None

    def public(self):
        done = self.went + self.kept
        b = self.backup and {k: self.backup[k] for k in ("read", "size", "day")}
        x = b["read"] / max(1, b["size"]) if b else done / self.n if self.n else (self.of[0] - 1) / self.of[1] if self.of[1] and self.of[0] else 0.0
        return {"do": self.do, "n": self.n, "done": done, "went": self.went, "size": self.went_size, "kept": self.kept, "of": self.of, "folder": self.folder, "step": self.step, "backup": b,
                "x": min(1.0, max(0.0, x)), "left": self.left(), "stopping": self.stopping, "killed": self.killed, "at": self.at, "spent": time.monotonic() - self.t0,
                "looks": self.looks, "priority": None if self.looks else self.priority}


class Aside:
    def __init__(self, app):
        self.app, self.lock = app, threading.RLock()
        self.job = self.look = self.end = None       # at work; the last look, until it is pressed; what became of the last press or way back
        self.erase = None                            # what may be deleted for good, until it is pressed or the page is left
        self.shut = threading.Event()                # nothing is at work
        self.shut.set()
        self.last_id, self.told, self.closed, self.seq = 0, 0.0, False, 0
        self.older = None                            # what lies there of JPEGs exported again (older_jxls)
        self.offered, self.folders, self.looking = None, [], False       # offered: None until the page asks
        self.backup_why = "none"                     # why the user's backup can't be asked just now, "" when it can
        self.dropped = False                         # what was looked at is another now
        self.stayed, self.log = [], ""               # of the last press: which photos stayed; its log
        self.waits = any(paths.aside_dir().glob("later-*.json"))       # there is a run whose drive went in the middle (_later)

    @property
    def busy(self):
        return self.job is not None

    @property
    def writes(self):
        j = self.job
        return bool(j and not j.looks)

    # -- which folders

    def offers(self):
        """The folders of the user's presets that make masters or pack JPEGs, and of
        the routines made here; a preset the window never starts is not among them.
        Nothing is remembered of what was ticked."""
        t, out, roots = self.app.today, [], work.cloud_folders()
        for p in t.order():
            kind = kind_of(p)
            if not kind or p["why"] or not p["rows"]:
                continue
            (unit, folder), off, rows = t.units(p), t.off_keys(p), []
            for u, src in folder.items():
                some = [n for n, k in enumerate(unit, 1) if unit[k] == u]
                r = p["rows"][some[0] - 1]
                if r["marker"] and os.path.basename(src).lower() == r["marker"].lower():
                    src = os.path.dirname(src)
                top = os.path.splitdrive(src)[0]
                gone = (t.around.get("disks") or {}).get(top.upper()) == "" and not os.path.exists(top + "\\")
                rows.append({"src": src, "lines": some, "off": all(k in off for k in unit if unit[k] == u), "why": "cloud" if work.in_cloud(src, roots) else "away" if gone else ""})
            out.append({"name": p["name"], "made": bool(p.get("made")), "kind": kind, "d": p.get("distance") if kind == "tiff" else None, "sum": t.fingerprint(p), "rows": rows})
        return out

    def after(self, r):
        """Do the originals of this conversion qualify here now? {"name": a preset that is offered, "src": those of its
        folders that hold them}, or None. Only where all that it made is a master or a packed JPEG that lies where
        that very preset puts it: the scripts look for it there, and nowhere else."""
        if not r or r.busy or r.away or r.plan.task not in ("masters", "pack") or r.past_free or not self.app.today.folder or self.kit_problem():
            return None
        for o in self.offers():
            mine, lines = [(os.path.dirname(i.path), f) for i, f, _ in r.plan.todo if i.id in r.outputs and i.kind == o["kind"]], self.app.today.by_name(o["name"])["rows"]

            def goes(x, at, to):
                a, src = norm(at), norm(x["src"])
                if a != src and (x["mode"] == 0 or not a.startswith(src + os.sep)):
                    return False
                return norm(to) == (norm(x["dst"]) + a[len(src):] if x["mode"] in (0, 2) and x["dst"] else a if x["mode"] == 8 else None)      # (of the other modes nobody says it here)

            def takes(row, at, to, lines=lines):
                return not row["why"] and not row["off"] and any(goes(lines[n - 1], at, to) for n in row["lines"])
            at = [[k for k, row in enumerate(o["rows"]) if takes(row, *x)] for x in dict.fromkeys(mine)]
            if at and all(at):
                return {"name": o["name"], "src": [o["rows"][k]["src"] for k in sorted({k[0] for k in at})]}
        return None

    def not_offered(self):
        """The presets that would keep an original whole and can't be used as they are, with
        the reason that Sync gives: none is left out without a word."""
        return [{"name": p["name"], "why": p["why"][0], "kind": kind_of(p)} for p in self.app.today.order() if kind_of(p) and (p["why"] or not p["rows"]) and p["why"]]

    def stands(self, look):
        """Is all that this look stands on as it was: the jxl-photo folder, each preset's
        recipe (its list, its folders, their disks, the scripts, the settings), and the lines that were ticked?"""
        t, now = self.app.today, {o["name"]: o for o in self.offers()}
        return look.kit == t.folder and all(a["name"] in now and now[a["name"]]["sum"] == a["sum"] and a["rows"][-1] < len(now[a["name"]]["rows"]) and
                                            [now[a["name"]]["rows"][n]["src"] for n in a["rows"]] == [r["src"] for r in a["of"]] for a in look.asked)

    def drop(self, why=False):
        """No look any more, and no question. why: something it stood on has changed, and the page says so."""
        with self.lock:
            self.dropped, self.look, self.erase = bool(why and self.look), None, None

    def read_again(self):
        """The presets and lists as they are on the disk this instant."""
        t = self.app.today
        if t.folder and not self.busy and not t.busy:
            t.read()
            self.offered = self.offers() if not self.kit_problem() else []

    def lists_read(self):
        """Sync has read the lists to the end. The page that came meanwhile was told "reading", and
        would wait for ever where nothing in them is another than before."""
        if self.offered is not None and not self.busy:
            self.offered = self.offers() if not self.kit_problem() else []
            self.tell()

    def kit_problem(self):
        t = self.app.today
        return "" if not t.folder else t.problem or toolkit.sets_aside(t.folder)

    # -- before anything starts

    def _alone(self):
        """Nothing else is at it, here, in another window or at a prompt. The lock
        of Sync serves here too: it is handed over, and held to the end."""
        app, t, lock = self.app, self.app.today, routine.Lock()
        why = self.kit_problem()
        if why or not t.folder:
            raise Problem(why or "aside.none")
        if self.busy or self.closed:
            raise Problem("aside.on")
        if app.renamed.busy:
            raise Problem("rn.on", status=409)
        if app.in_order.busy:
            raise Problem("ord.on", status=409)
        if app.run and app.run.busy:
            raise Problem("err.run_on")
        if t.busy or t.quick.on or t.closed:
            raise Problem("err.look_on")
        if programs.busy():
            raise Problem("prog.busy", status=409)
        try:
            if not lock.take():
                raise Problem("aside.other_on")
        except OSError:
            raise Problem("today.no_notes")
        for n in range(4):                           # one that just ended is still listed for an instant
            o = others.running(t.folder, [p["name"] for p in t.presets], list(t.sums))
            if not o:
                self._later()                        # what is not told yet of an older run is read before new lines come
                return lock
            time.sleep(0.3)
        lock.free()
        raise Problem("aside.others" if o["what"] != "TAG" else "aside.tag", o["what"])

    def _begin(self, job, lock, work_):
        """work_(job) on a thread of its own, with one way out."""
        def whole():
            end = None
            try:
                end = work_(job)
            except Exception as e:
                print(f"aside: {type(e).__name__}: {e}", file=sys.stderr)
                end = {"do": job.do, "why": "broken", "said": f"{type(e).__name__}: {e}"[:300]}
            finally:
                if job.child:
                    job.child.kill()                 # nothing goes on without its job
                lock.free()
                try:
                    self._look_around()              # before it counts as over: what the page offers next is so
                except Exception as e:
                    print(f"aside: {type(e).__name__}: {e}", file=sys.stderr)
                with self.lock:
                    self.job, self.end = None, end
                self.shut.set()
                self.tell()
                self.app.aside_over(job.do)
        self.job, self.end = job, None
        self.shut.clear()
        threading.Thread(target=whole, daemon=True, name="aside").start()
        self.tell()

    def number(self):
        """One that was never given before, also not before a restart."""
        with self.lock:
            self.last_id = max(self.last_id + 1, int(time.time() * 1000))
            return self.last_id

    # -- the look

    def start_look(self, of):
        """of: [{"name", "sum": the recipe the page showed, "rows": numbers of the folders ticked}]."""
        shown = {o["name"]: o for o in self.offered or ()}
        self.read_again()
        now = {o["name"]: o for o in self.offers()}
        if not isinstance(of, list) or not of or len({str(x.get("name")) for x in of if isinstance(x, dict)}) != len(of):
            raise ValueError("of")
        asked = []
        for x in of:
            o, some = now.get(x["name"]), x["rows"]
            if not o or o["sum"] != x["sum"] and not same_choice(shown.get(x["name"]), o, x):
                raise Problem("aside.changed")
            if not isinstance(some, list) or not some or not all(type(n) is int and 0 <= n < len(o["rows"]) for n in some) or len(set(some)) != len(some):
                raise ValueError("rows")
            asked.append({"name": o["name"], "sum": o["sum"], "rows": sorted(some), "kind": o["kind"], "made": o["made"], "of": [o["rows"][n] for n in sorted(some)]})
        with self.lock:
            lock = self._alone()
            try:
                paths.aside_dir().mkdir(parents=True, exist_ok=True)
                sweep()
                job = Job("look")
            except OSError:
                lock.free()
                raise Problem("today.no_notes")
            self.drop()                              # the number of the last one is worth nothing from here on
            self._begin(job, lock, lambda j: self._look(j, asked))

    def _look(self, job, asked):
        t = self.app.today
        look = Look(self.number(), t.folder, asked)
        whole = sum(len(r["lines"]) for a in asked for r in a["of"])
        before = 0
        for n, a in enumerate(asked):
            p, run = t.by_name(a["name"]), []
            for r in a["of"]:                        # what the window knows itself is not asked of anybody
                if r["why"]:
                    look.refuse(r["src"], r["why"])
                else:
                    run += r["lines"]
            if not run or not p:
                before += sum(len(r["lines"]) for r in a["of"])
                continue
            why = routine.ready_folders(t.folder, a["name"], p, True)
            if why:
                return {"do": "look", "why": why["key"], "said": why["what"]}
            run.sort()
            d, out = routine.new_folder(job.dir, "rows"), paths.aside_dir() / f"look-{look.id}-{n}.json"
            rows = engine.rows_file(d, p, run) if p.get("list") else None
            job.of, no = [before + 1, whole], {}

            def each(line, before=before, p=p, run=run, no=no):
                if m := routine._ON.match(line):
                    i = int(m[1])
                    job.of, job.step = [before + i, whole], None
                    job.folder = p["rows"][run[i - 1] - 1]["src"] if 0 < i <= len(run) else ""
                elif m := _REJECTED.search(line):
                    no[norm(job.folder)] = m[1]
                elif m := routine._STEP.search(line):
                    job.step = [int(m[2]), int(m[3])]
                self.tell(False)
            code = job.run(engine.aside_cmd(t.folder, "look", out, preset=a["name"], rows=rows), t.folder, job.dir, each, f"look_{n}")
            if job.stopping:
                return None
            try:
                answer = read_look(out)
            except (OSError, ValueError):
                return {"do": "look", "why": "look", "code": code, "said": job.wrong or " ".join(job.said[-3:])[:600], "log": job.log}
            if not fits(answer, p["rows"], run):
                return {"do": "look", "why": "changed", "code": code, "said": "", "log": job.log}
            told = {r.get("row") for r in answer["runs"]} | {norm(r["input"]) for r in answer["runs"]}
            look.add(n, out, answer)
            for r in look.refused:                   # by the script's own word, where it gave one
                if r["why"] == "failed" and norm(r["src"]) in no:
                    r.update(why="rejected", words=no[norm(r["src"])][:600])
            for k in run:                            # a folder nobody answered for is never "nothing in it"
                src = p["rows"][k - 1]["src"]
                if k not in told and norm(src) not in told:
                    look.refuse(src, "away" if not lies(src) else "failed")
            before += len(run)
        with self.lock:
            self.look = look
        return None

    # -- the press

    def press(self, id_, n, of):
        """Sets the photos of a look aside. id_: its number, good once. n: how many
        the page showed: the user has read that number. of: what is ticked on the page,
        which must be what was looked at. The lists are read again first."""
        look = self.look
        if type(id_) is int and look and look.id == id_:
            self.read_again()
        with self.lock:
            look = self.look
            if type(id_) is not int or type(n) is not int or not look or look.id != id_ or look.kit != self.app.today.folder:
                raise Problem("aside.old_look")
            if n != len(look.go) or not n or of != [{k: a[k] for k in ("name", "sum", "rows")} for a in look.asked]:
                raise Problem("aside.old_look")
            if not self.stands(look) or any(_sum(f) != s for f, s in look.sums.items()):       # (or somebody wrote into the scripts' answer)
                self.drop(True)
                raise Problem("aside.old_look")
            lock = self._alone()
            try:
                job = Job("set", n, sum(p["size"] for p in look.go))
                photos = [dict(p, rel=os.path.relpath(p["src"], p["base"])) for p in look.go]
                lists = [(x["script"], write_list(look.id, x["n"], x["list"])) for x in look.lists]
                ledger = Ledger("set", norm_dirs(r["folder"] for x in look.lists for r in x["list"]["runs"]))
                ids = self._note(job, photos, [a["name"] for a in look.asked], ledger)
            except OSError:
                lock.free()
                raise Problem("today.no_notes")
            self.drop()
            self._begin(job, lock, lambda j: self._set(j, look, photos, lists, ledger, ids))

    def _set(self, job, look, photos, lists, ledger, ids):
        by, codes, last = {norm(p["src"]): p for p in photos}, [], {}
        for n, x in enumerate(look.lists):           # a photo of two presets has stayed only when the last of its lists has said so
            last.update({norm(p["source"]): n for r in x["list"]["runs"] for p in r["photos"]})
        went, kept = set(), set()

        def news(*_):
            for k, at in ledger.read():
                if k in by and at == "done":
                    went.add(k)
                elif k in by and at == "kept" and last.get(k) == len(codes):
                    kept.add(k)
            job.went, job.went_size, job.kept = len(went), sum(by[k]["size"] for k in went), len(kept - went)
            self.tell(False)
        for n, (script, file) in enumerate(lists):
            code = job.run(engine.aside_cmd(look.kit, "set", file, script=script), look.kit, logs_of(look.kit), news, f"set_{n}")
            news()
            codes.append(code)
            if job.stopping or code not in (0, 1):
                break
        self._outcome("set", photos, ledger)
        return self._ended(job, photos, ids, codes, ledger)

    def _outcome(self, do, photos, ledger):
        for f in {p["folder"] for p in photos}:
            some, there = [p for p in photos if p["folder"] == f], self._there(f)
            outcome(do, some, ledger, there)
            if there and not self._there(f):         # it went while the disk was asked: a "not there" of these is worth nothing
                outcome(do, some, ledger, False)

    # -- the way back

    def back(self, ids):
        """Puts back all that lies in these folders."""
        with self.lock:
            self._look_around()
            some = [f for i in ids for f in self.folders if type(i) is int and f["id"] == i]
            if not ids or len(some) != len(ids) or len(set(ids)) != len(ids):
                raise Problem("aside.no_folder")
            if any(f["state"] != "here" for f in some):
                raise Problem("aside.not_here")
            lock, photos = self._alone(), []
            try:
                for f in some:
                    base = os.path.dirname(os.path.dirname(f["path"]))
                    photos += [{"src": os.path.join(base, rel), "rel": rel, "size": size, "kind": KINDS.get(os.path.splitext(rel)[1].lower(), "tiff"), "date": date_of(os.path.join(f["path"], rel)), "folder": f["path"], "base": base, "why": "", "words": ""}
                               for rel, size in inside(f["path"])[0]]
                job, ledger = Job("back", len(photos), sum(p["size"] for p in photos)), Ledger("back", (f["path"] for f in some))
                self._note(job, photos, [], ledger)
            except OSError:
                lock.free()
                raise Problem("today.no_notes")
            self.drop()                              # what they counted is no longer so
            kit = self.app.today.folder
            self._begin(job, lock, lambda j: self._back(j, kit, photos, ledger, [f["id"] for f in some]))

    def _back(self, job, kit, photos, ledger, ids):
        said, changed, codes = {}, [], []

        def each(line):
            if "BACK | " in line:
                job.went += 1
            elif m := _BACK.search(line):
                if m[1] == "CHANGED":
                    changed.append(os.path.basename(m[3]))
                elif m[1].startswith("STAYS"):
                    said[norm(m[3])] = m[2] or ""
                    job.kept += 1
            self.tell(False)
        for n, folder in enumerate(dict.fromkeys(p["folder"] for p in photos)):
            job.folder = folder
            codes.append(job.run(engine.aside_cmd(kit, "back", folder, script=engine.ENCODER), kit, logs_of(kit), each, f"back_{n}"))
            if job.stopping or codes[-1] not in (0, 1, 2):
                break
        ledger.read()
        self._outcome("back", photos, ledger)
        for p in photos:                             # why one stayed is only in the words of the scripts: no line of the journal has it
            words = said.get(norm(os.path.join(p["folder"], p["rel"])))
            if p["is"] == "stayed" and words is not None:
                p["words"], p["why"] = words, next((k for r, k in _STAYS if r.search(words)), p["why"])
        return dict(self._ended(job, photos, ids, codes, ledger), changed=changed[:60], changed_n=len(changed))

    # -- for good

    def look_erase(self, id_, kind, check=False):
        """What of this kind may be deleted for good in this folder. Nothing is deleted.
        check: the copies in the backup are read, also when the day is over."""
        with self.lock:
            f = next((f for f in self.folders if type(id_) is int and f["id"] == id_), None)
            if not f or kind not in SCRIPTS:
                raise Problem("aside.no_folder")
            if f["state"] != "here":
                raise Problem("aside.not_here")
            backup = self.app.settings["backup"]
            if not self._may_open(f, backup):
                raise Problem("aside.not_yet")
            lock = self._alone()
            try:
                paths.aside_dir().mkdir(parents=True, exist_ok=True)
                sweep()
                job = Job("erase_look")
            except OSError:
                lock.free()
                raise Problem("today.no_notes")
            self.drop()
            job.folder, kit = f["path"], self.app.today.folder
            self._begin(job, lock, lambda j: self._look_erase(j, kit, dict(f), kind, backup, check))

    def _may_open(self, f, backup):
        """The seven days are over, or there is a backup that can be asked."""
        return past(opens(f["path"])) or not backed.problem(backup)

    def _look_erase(self, job, kit, f, kind, backup, check):
        id_ = self.number()
        out = paths.aside_dir() / f"look-{id_}-0.json"

        def each(line):
            if m := routine._STEP.search(line):
                job.step = [int(m[2]), int(m[3])]
            self.tell(False)
        code = job.run(engine.aside_cmd(kit, "erase_look", f["path"], script=SCRIPTS[kind], out=out), kit, job.dir, each, "erase_look")
        if job.stopping:
            return None
        try:
            d = read_erase(out)
            if norm(d["folder"]) != norm(f["path"]) or d["script"] != SCRIPTS[kind]:
                raise Bad("of another folder")
        except (OSError, ValueError):
            return {"do": "erase_look", "why": "erase_look", "code": code, "said": job.wrong or " ".join(job.said[-3:])[:600], "log": job.log}
        x, rate = Erase(id_, kit, f, kind, backup, out, d), paths.read_json(notes_file()).get("rate")
        job.rate = rate["backup"] if isinstance(rate, dict) and type(rate.get("backup")) in (int, float) else 0.0

        def read(done, of):
            job.step, job.backup = None, {"t0": time.monotonic(), "day": opens(f["path"]), **(job.backup or {}), "read": done, "size": of}
            self.tell(False)
        try:
            x.judge(check, read, lambda: job.stopping)
        except backed.Stopped:
            return None
        b = job.backup
        if b and b["read"] > 200e6 and time.monotonic() - b["t0"] > 5:
            paths.update_json(notes_file(), lambda d: d.setdefault("rate", {}).update(backup=b["read"] / (time.monotonic() - b["t0"])))
        with self.lock:
            self.erase = x
        return None

    def no_erase(self):
        """Cancelled, or the page was left: the number is worth nothing."""
        with self.lock:
            self.erase = None

    def no_look(self):
        """Something else is ticked on the page: so is that of the look."""
        with self.lock:
            self.look, self.dropped = None, False

    def press_erase(self, id_, typed):
        """Deletes for good the photos of that look. typed: what the person wrote, as it was
        written. It must be the number of the photos that may go; and all of what allowed them,
        the day and the backup, is asked again."""
        with self.lock:
            x = self.erase
            f = next((f for f in self.folders if x and f["id"] == x.folder["id"]), None)
            if type(id_) is not int or not x or x.id != id_ or not f or (f["path"], f["state"]) != (x.folder["path"], "here") or x.kit != self.app.today.folder or x.refused or x.backup != self.app.settings["backup"] or not x.go:
                raise Problem("aside.old_look")
            if not isinstance(typed, str) or not re.fullmatch(r"[0-9]{1,9}", typed):
                raise Problem("aside.digits")
            if int(typed) != len(x.go):
                raise Problem("aside.wrong_number")
            if _sum(x.file) != x.sum or not x.stands():
                self.erase = None
                raise Problem("aside.old_look")
            lock = self._alone()
            try:
                job, photos = Job("erase", len(x.go), sum(p["size"] for p in x.go)), [dict(p) for p in x.go]
                go = {p["rel"] for p in x.go}
                file = write_list(x.id, 0, dict(x.d, photos=[p for p in x.d["photos"] if not p["why"] and p["file"] in go]))
                ledger = Ledger("erase", [x.folder["path"]])
                ids = self._note(job, photos, [], ledger)
            except OSError:
                lock.free()
                raise Problem("today.no_notes")
            self.drop()
            self._begin(job, lock, lambda j: self._erase(j, x, photos, file, typed, ledger, ids))

    def _erase(self, job, x, photos, file, typed, ledger, ids):
        by, went, kept = {norm(p["src"]): p for p in photos}, set(), set()

        def news(line=""):
            ledger.hear(line, x.folder["path"])
            for k, at in ledger.read():
                if k in by:
                    (went if at == "deleted" else kept if at == "delete_kept" else set()).add(k)
            job.went, job.went_size, job.kept = len(went), sum(by[k]["size"] for k in went), len(kept - went)
            self.tell(False)
        code = job.run(engine.aside_cmd(x.kit, "erase", x.folder["path"], script=SCRIPTS[x.kind], out=file, typed=typed), x.kit, logs_of(x.kit), news, "erase")
        news()
        ledger.mine = not (code not in (0, 1) and _BUSY.search(" ".join(job.said)))      # the scripts did not begin, for another run was at it: its lines are not ours
        self._outcome("erase", photos, ledger)
        return self._ended(job, photos, ids, [code], ledger)

    # -- the user's backup

    def pick_backup(self, title):
        """The folder of a photo-backup, from the Windows dialog; only where its list lies."""
        p = self.app.shell.pick_folder(title)
        if not p:
            return
        f = backed.home(p)
        if not f:
            raise Problem("aside.no_backup")
        self.set_backup(f)

    def set_backup(self, folder):
        self.app.settings["backup"] = folder
        self.app.save_settings()
        self.no_erase()

    # -- its end

    def _ended(self, job, photos, ids, codes, ledger):
        r = {"do": job.do, "of": len(photos), **tell(job.do, photos), "stopped": job.stopping, "ids": ids, "at": job.at, "spent": time.monotonic() - job.t0, "why_not": "", "said": "", "log": bool(job.log)}
        if not job.stopping and any(c not in (0, 1) for c in codes):         # it ended with an error, or was ended from outside
            words = " ".join(job.said[-40:])
            r["why_not"], r["said"] = "full" if _FULL.search(words) else "busy" if _BUSY.search(words) else "two" if _TWO.search(words) else "error", job.wrong
        self.stayed, self.log = [p for p in photos if p["is"] == "stayed"], job.log
        if job.do == "set" and job.went_size > 50e6 and r["spent"] > 5 and not job.stopping:
            for k, n in r["kinds"].items():
                if n == r["n"]:                      # of one kind only: else nobody can say which took how long
                    paths.update_json(notes_file(), lambda d: d.setdefault("rate", {}).update({k: job.went_size / r["spent"]}))
        self._settled(ids)
        at = self._saved()
        return self._remember(r, photos, [at[i]["path"] if i in at else "" for i in ids], job.log, ledger)

    def _remember(self, r, photos, where, log, ledger):
        """Into History; and when a drive was away, into a note of its own, so that History is put right later."""
        kit = toolkit.known_as(self.app.today.folder)
        id_ = self.app._keep(memory.of_aside, r, photos, where, log, kit)
        if r["unknown"] and isinstance(id_, str):
            r["run"], self.waits = id_, True
            with_suppressed(lambda: write(paths.aside_dir() / f"later-{id_}.json", {"r": r, "photos": [{k: v for k, v in p.items() if k != "jxls"} for p in photos], "where": where, "log": log, "kit": kit, "from": ledger.begins, "mine": ledger.mine}))
        return r

    def _later(self):
        """A run whose drive went in the middle: when the drive is back, what became of each photo is read
        there, and the page and History say that. Nobody may be at work. Nothing here stops anything else."""
        files = sorted(paths.aside_dir().glob("later-*.json")) if self.waits else []
        self.waits = bool(files)
        for file in files:
            try:
                d = paths.read_json(file)
                r, photos, begins = d["r"], d["photos"], {}
                saved = [x["path"] for i, x in self._saved().items() if i in r["ids"]]
                for f, at in d["from"].items():      # its drive may have another letter now
                    now = next((x for x in saved if norm(os.path.splitdrive(x)[1]) == norm(os.path.splitdrive(f)[1])), f)
                    begins[now] = at
                    for p in photos:
                        if norm(p["folder"]) == norm(f):
                            base = os.path.dirname(os.path.dirname(now))
                            p.update(folder=now, base=base, src=os.path.join(base, p["rel"]))
                if not all(self._there(f) for f in begins):
                    continue
                ledger = Ledger(r["do"], begins, begins)
                ledger.mine = d["mine"]
                ledger.said = {norm(p["src"]): "deleted" if p["is"] == "went" else "before" for p in photos if r["do"] == "erase" and p["is"] in ("went", "before")}       # what was known stays known
                ledger.read()
                self._outcome(r["do"], photos, ledger)
                new = {**r, **tell(r["do"], photos)}
                if new != r:
                    self.app._keep(memory.of_aside, new, photos, d["where"], d["log"], d["kit"])
                    with self.lock:
                        if self.end and self.end.get("run") == r["run"]:
                            self.end, self.stayed = new, [p for p in photos if p["is"] == "stayed"]
                if new["unknown"]:
                    write(file, {**d, "r": new, "photos": photos, "from": begins})
                else:
                    file.unlink()
            except Exception as e:
                print(f"aside: {file.name}: {type(e).__name__}: {e}", file=sys.stderr)
        self.waits = any(f.exists() for f in files)

    def _put_right(self):
        """That, when nobody is at work here or in another window."""
        lock = routine.Lock()
        with self.lock:
            if not self.waits or self.busy or not lock.take(0):
                return
            try:
                self._later()
            finally:
                lock.free()

    # -- the folders that are known

    def _note(self, job, photos, presets, ledger):
        """Before the first photo moves: which folders, how long their journals are, and
        which photos, so that a run that is cut short can be told from the lines it wrote and from what
        lies on the disk. A folder may not be there yet, and may never be. OSError."""
        ids, file = [], f"names-{int(time.time() * 1000)}-{os.getpid() % 1000}.json"
        by = {f: {"from": at, "photos": []} for f, at in ledger.at.items()}
        for p in photos:
            by[next(f for f in by if norm(f) == norm(p["folder"]))]["photos"].append([p["rel"], p["size"], p["kind"], p.get("date")])
        write(paths.aside_dir() / file, {"do": job.do, "at": job.at, "folders": by})

        def put(d):
            f = d["folders"] = d["folders"] if isinstance(d.get("folders"), dict) else {}
            for path in by:
                base = os.path.dirname(os.path.dirname(path))
                k = next((k for k, x in f.items() if isinstance(x, dict) and norm(x.get("path") or "") == norm(path)), None)
                if k is None:
                    k = str(self.number())
                    f[k] = {"path": path, "at": job.at, "presets": [], "n": None}
                f[k] = {**f[k], "at": job.at if job.do == "set" else f[k].get("at"), "base": base, "volume": volume(base), "n": None, "doing": job.do, "names": file, "cut": None, "presets": sorted({*f[k].get("presets", []), *presets})}
                ids.append(int(k))
        if not paths.update_json(notes_file(), put):
            raise OSError("the notes")
        return ids

    def _settled(self, ids, cut=None):
        """Nothing is at work in these folders any more. cut: what is said of a run
        nobody was there to end."""
        names = set()

        def put(d):
            for i in ids:
                f = d.get("folders", {}).get(str(i))
                if f:
                    names.add(f.get("names") or "")
                    f.update(doing="", names="", cut=cut)
        paths.update_json(notes_file(), put)
        for n in names - {""}:
            with_suppressed(lambda n=n: os.unlink(paths.aside_dir() / n))
        for i, x in self._saved().items():           # the receipt outlives the folder
            if i in ids:
                with_suppressed(lambda i=i, f=x["path"]: shutil.copyfile(long(os.path.join(f, paths.ASIDE_JOURNAL)), paths.aside_dir() / f"receipt-{i}.jsonl"))

    def _saved(self):
        d = paths.read_json(notes_file()).get("folders")
        return {int(k): x for k, x in (d.items() if isinstance(d, dict) else ()) if k.isdecimal() and isinstance(x, dict) and isinstance(x.get("path"), str) and os.path.isabs(x["path"])}

    def _there(self, path, saved=None):
        """Is the disk this folder was made on there? Another one under the same letter is not it."""
        x = saved or next((x for x in self._saved().values() if norm(x["path"]) == norm(path)), {})
        now = volume(os.path.dirname(os.path.dirname(path)))
        return now is not None and (x.get("volume") is None or x["volume"] == now)

    def _look_around(self):
        """What lies in the folders that are known, and in those a jxl-photo made
        beside them: the disk is asked each time."""
        self.backup_why = backed.problem(self.app.settings["backup"])
        known, out = self._saved(), []
        found = [f for f in self._found() if norm(f["path"]) not in {norm(x["path"]) for x in known.values()}]
        moved = {}
        for i, x in list(known.items()):             # the same folder under another letter of its drive, or with another name (by the number Windows keeps for it)
            y = next((f for f in found if x.get("volume") is not None and f["volume"] == x["volume"] and (x.get("ino") == f["ino"] or norm(os.path.splitdrive(f["path"])[1]) == norm(os.path.splitdrive(x["path"])[1]))), None)
            if y and lies(x["path"]) is not True:
                moved[i] = y
                found.remove(y)
        if found or moved:
            def put(d):
                f = d["folders"] = d["folders"] if isinstance(d.get("folders"), dict) else {}
                for i, y in moved.items():
                    f[str(i)].update(path=y["path"], base=y["base"], ino=y["ino"])
                for y in found:
                    if norm(y["path"]) not in {norm(str(x.get("path"))) for x in f.values() if isinstance(x, dict)}:
                        f[str(self.number())] = {**y, "presets": [], "doing": "", "names": "", "cut": None, "n": None}      # (a number that was never another folder's: History keeps them)
            paths.update_json(notes_file(), put)
            known = self._saved()
        counted = {}
        for i, x in sorted(known.items(), key=lambda y: -(y[1].get("at") or 0)):
            state, n, size, some, shut, begun, lost = "here", 0, 0, {}, 0, None, 0
            is_ = lies(x["path"])
            if not self._there(x["path"], x):
                state = "away" if x.get("n") != 0 else "empty"
            elif is_ is None:
                state = "unread"
            elif not is_:                            # deleted or moved by hand; but one that nothing ever lay in, or that was empty again, is no loss to speak of
                state = "gone" if x.get("n") else "empty"
                counted[i] = {"n": x.get("n") or 0}
            else:
                files, shut = inside(x["path"])
                n, size, some = len(files), sum(s for _, s in files), kinds([{"kind": KINDS.get(os.path.splitext(f)[1].lower(), "other")} for f, _ in files])
                state, counted[i] = "here" if n else "unread" if shut else "empty", {"n": None if shut else n, "ino": number_of(x["path"])}
                try:
                    begun, way = told(x["path"])
                    lost = sum(norm(f) not in way for f, _ in files)
                except OSError:
                    begun, lost = [], n
                if n and not begun:                  # without its journal nothing in it goes home by itself
                    state = "no_list"
            out.append({"id": i, "path": x["path"], "drive": os.path.splitdrive(x["path"])[0], "at": x.get("at") or 0, "state": state, "n": n, "size": size, "kinds": some, "part": bool(shut), "lost": lost,
                        "opens": opens(x["path"], begun) if state == "here" else None, "doing": x.get("doing") or "", "cut": x.get("cut")})
        if any(known[i].get(k) != v for i, new in counted.items() for k, v in new.items() if not known[i].get("doing")):
            paths.update_json(notes_file(), lambda d: [d["folders"][str(i)].update(new) for i, new in counted.items() if str(i) in d.get("folders", {}) and not d["folders"][str(i)].get("doing")] and None)
        older = self.older_jxls()
        with self.lock:
            self.folders, self.older = out, older

    def _tops(self):
        """Where the JXLs of Sync have their set-aside folder: the top of their drive, and the user's own folder."""
        return {os.path.splitdrive(f)[0] + "\\" for p in self.app.today.presets if p.get("dest") == "jxl" for r in p["rows"] for f in (r["src"], r["dst"]) if f[1:2] == ":"} | {str(Path.home())}

    def older_jxls(self):
        """{"n", "size", "path"} of the older JXLs of JPEGs that were exported again (the scripts' --new-export), as far as they
        lie there now; None: there are none. This page passes over them: nothing here moves or deletes them."""
        n = size = 0
        path = ""
        for top in sorted(self._tops()):
            for d in _dated(top):
                try:
                    some = {norm(e["source"]): e["source"] for e in lines_of(d) if e.get("reason") == EXPORTED and isinstance(e.get("source"), str)}
                except OSError:
                    continue
                for f in some.values():
                    with contextlib.suppress(OSError):
                        size += os.stat(long(os.path.join(d, f))).st_size
                        n, path = n + 1, path or os.path.dirname(d)
        return {"n": n, "size": size, "path": path} if n else None

    def _found(self):
        """Dated folders of originals at the places where the offered folders' own would be."""
        tops = {os.path.splitdrive(r["src"])[0] + "\\" for o in self.offered or () for r in o["rows"] if not r["why"] and r["src"][1:2] == ":"}
        out = []
        for top in sorted(tops | {str(Path.home())}):
            for d in _dated(top):
                try:
                    s = told(d)[0]
                    if s and all(e.get("holds") == ORIGINALS for e in s):     # (older JXLs, kept there by a new export, are none)
                        out.append({"path": d, "base": top, "volume": volume(top), "ino": number_of(d), "at": os.stat(d).st_mtime})
                except OSError:
                    pass
        return out

    def refresh(self):
        """For the page that comes to the front: the folders to choose from at once,
        what lies on the disks a moment later."""
        self.offered = self.offers() if not self.kit_problem() else []
        with self.lock:
            if self.look and not self.busy and not self.stands(self.look):
                self.drop(True)
            if self.looking or self.busy:
                return
            self.looking = True

        def go():
            try:
                self._cuts()
                self._look_around()
                self._put_right()
            except Exception as e:
                print(f"aside: {type(e).__name__}: {e}", file=sys.stderr)
            finally:
                self.looking = False
                self.tell()
        threading.Thread(target=go, daemon=True, name="aside folders").start()

    def _cuts(self):
        """A press or a way back whose window went away in the middle: what became
        of each photo is read from the disk, and said once."""
        open_ = {i: x for i, x in self._saved().items() if x.get("doing")}
        if not open_:
            return
        lock = routine.Lock()
        try:
            with self.lock:
                if self.busy or not lock.take(0):    # somebody is at it just now
                    return
            by = {}
            for i, x in open_.items():
                if not self._there(x["path"], x):    # its drive is away: later
                    continue
                by.setdefault(x.get("names") or "", []).append(i)
            for names, ids in by.items():
                d = paths.read_json(paths.aside_dir() / names) if names else {}
                photos, begins = [], {}
                for i in ids:
                    x = open_[i]
                    base = os.path.dirname(os.path.dirname(x["path"]))
                    listed = next((v for k, v in (d.get("folders") or {}).items() if norm(os.path.splitdrive(k)[1]) == norm(os.path.splitdrive(x["path"])[1])), {})
                    begins[x["path"]] = listed.get("from") or 0
                    photos += [{"src": os.path.join(base, rel), "rel": rel, "size": size, "kind": kind, "date": date, "folder": x["path"], "base": base, "why": "", "words": ""} for rel, size, kind, date in listed.get("photos") or []]
                do = open_[ids[0]]["doing"]
                ledger = Ledger(do, begins, begins)
                ledger.read()
                self._outcome(do, photos, ledger)
                r = {"do": do, "of": len(photos), **tell(do, photos), "stopped": False, "cut": True, "at": d.get("at") or open_[ids[0]].get("at") or 0, "spent": 0.0, "why_not": "", "said": "", "log": False, "ids": ids}
                cut = {k: r[k] for k in ("do", "of", "n", "size", "kinds", "stay", *WAYS[2:], "places", "head", "says", "at", "ids")}
                self._settled(ids, cut)
                self._remember(r, photos, [open_[i]["path"] for i in ids], "", ledger)
        except OSError:
            return
        finally:
            lock.free()

    def seen(self, id_, forget=False):
        """The note on a run that was cut has been read; or a folder that is gone leaves the list."""
        f = next((f for f in self.folders if f["id"] == id_), None)
        if not f or forget and f["state"] != "gone":
            raise Problem("aside.no_folder")

        def put(d):
            for k, x in list(d.get("folders", {}).items()):
                if forget and k == str(id_):
                    del d["folders"][k]
                elif not forget and isinstance(x, dict) and (k == str(id_) or (x.get("cut") or {}).get("ids") == (f["cut"] or {}).get("ids")):
                    x["cut"] = None
        paths.update_json(notes_file(), put)
        self._look_around()

    # -- photos, for the page to name or to open

    def some(self, what, why="", d=None):
        """The photos behind a number of the page. what: "stay" or "go" of the look, "end":
        what stayed at the last press, or the number of a folder."""
        if type(what) is int:
            f = next((f for f in self.folders if f["id"] == what), None)
            if not f or f["state"] != "here":
                raise Problem("aside.no_folder")
            return [{"src": os.path.join(f["path"], rel), "why": "", "words": ""} for rel, _ in sorted(inside(f["path"])[0])]
        if what == "end":
            if not self.end or "n" not in self.end:
                raise Problem("aside.old_look")
            all_ = self.stayed
        elif what == "kept":
            if not self.erase:
                raise Problem("aside.old_look")
            all_ = [dict(p, src=os.path.join(p["folder"], p["rel"])) for p in self.erase.photos if p["why"]]
        elif what in ("stay", "go", "lossy"):
            if not self.look:
                raise Problem("aside.old_look")
            all_ = self.look.stay if what == "stay" else [p for p in self.look.go if what == "go" or p["proof"] == "same_picture" and d in (None, p["d"])]
        else:
            raise ValueError("what")
        return sorted((p for p in all_ if not why or p["why"] == why), key=lambda p: (p["why"], p["src"].lower()))

    # -- telling, stopping, the way out

    def stop(self, now=False):
        j = self.job
        if j:
            j.stop(now)
            self.tell()

    def close(self):
        """The window is gone: the photo in hand is finished, then no other."""
        self.closed = True
        j = self.job
        if j:
            j.stop()
            if not self.shut.wait(1800):
                j.stop(now=True)
                self.shut.wait(30)

    def public(self):
        with self.lock:
            t, look = self.app.today, self.look
            rate = paths.read_json(notes_file()).get("rate")
            shown = look and look.public()
            if shown and isinstance(rate, dict) and len(shown["kinds"]) == 1 and type(rate.get(next(iter(shown["kinds"])))) in (int, float):
                shown["secs"] = shown["size"] / max(1, rate[next(iter(shown["kinds"]))])
            open_ = not self.job and any(x.get("doing") for x in self._saved().values())       # one was cut: the page asks, also when nobody opens it
            self.seq += 1                            # an answer can reach the page after the news that came later
            return {"seq": self.seq, "open": open_, "later": self.waits, "kit": {"folder": t.folder, "why": self.kit_problem(), "version": t.version, "mine": paths.version(), "reading": t.reading, "n": None if t.error else len(t.presets)}, "offers": self.offered, "looking": self.looking,
                    "job": self.job and self.job.public(), "look": shown, "dropped": self.dropped, "others": self.not_offered(), "erase": self.erase and self.erase.public(), "backup": {"folder": self.app.settings["backup"], "why": self.backup_why}, "end": self.end, "older": self.older and {k: self.older[k] for k in ("n", "size")}, "folders": [f for f in self.folders if f["state"] != "empty" or f["cut"]]}

    def tell(self, always=True):
        """To the page. An error on the way there never touches what is running."""
        if not always and time.monotonic() - self.told < 0.2:
            return
        self.told = time.monotonic()
        try:
            self.app.aside_event({"t": "aside", **self.public()})
        except Exception as e:
            print(f"aside: {type(e).__name__}: {e}", file=sys.stderr)


def _dated(top):
    """The folders in the set-aside folder of this place; [] also where nobody can look."""
    try:
        with os.scandir(os.path.join(top, paths.ASIDE)) as it:
            return [e.path for e in it if e.is_dir(follow_symlinks=False)]
    except OSError:
        return []


def kind_of(p):
    """"tiff" of a preset that makes masters, "jpeg" of one that packs JPEGs without
    loss, "" of every other: copies prove no original."""
    d = p.get("distance")
    if p.get("dest") != "jxl":
        return ""
    if p.get("origin") == "tiff":
        return "tiff" if d is None or d <= MASTER else ""
    return "jpeg" if p.get("origin") == "jpeg" and p.get("how") in ("", "transcode_lossless") else ""


def logs_of(folder):
    """Where the logs of a run that changes the library go: beside the .bat's (routine.py: Step)."""
    return Path(os.environ.get("JXLPHOTO_LOG_DIR") or (paths.logs_dir() if toolkit.is_own(folder) else Path(folder) / "Logs"))


def write(file, d):
    """Whole and on the disk. OSError."""
    file.parent.mkdir(parents=True, exist_ok=True)
    new = file.with_suffix(".new")
    with open(new, "w", encoding="utf-8") as f:
        json.dump(d, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(new, file)


def write_list(id_, n, d):
    f = paths.aside_dir() / f"press-{id_}-{n}.json"
    write(f, d)
    return f


def _sum(file):
    try:
        return hashlib.sha256(Path(file).read_bytes()).hexdigest()
    except OSError:
        return ""


def norm_dirs(folders):
    """These folders, each once, plain."""
    return list({norm(f): plain(f).rstrip("\\/") for f in folders}.values())


def with_suppressed(f):
    try:
        f()
    except OSError:
        pass


def sweep():
    """Lists nobody pressed. Another window may have one on its page: only old ones go."""
    for f in paths.aside_dir().iterdir():
        if re.fullmatch(r"(look|press)-\d+-\d+\.json(\..*)?", f.name) and time.time() - f.stat().st_mtime > OLD:
            with_suppressed(f.unlink)


# --- what the page asks of it (server.py) ------------------------------------------------------

def call_aside(app, b):
    """{do: "look", of} | {do: "set", look: its number, n: the number shown, of: what is ticked} | {do: "back",
    folders: their numbers} | {do: "erase_look", folder, kind, check: the backup too} | {do: "erase", look, typed: what
    the person wrote} | erase_no | backup, no_backup | stop, stop_now, pace, seen, forget, names, photos | state:
    how things are, asked anew. No path ever comes from the page."""
    a, do = app.aside, b.get("do")
    if do == "look":
        with app.work_lock:
            a.start_look(b["of"])
    elif do == "set":
        with app.work_lock:
            a.press(b.get("look"), b.get("n"), b.get("of"))
    elif do == "back":
        if not isinstance(b.get("folders"), list):
            raise ValueError("folders")
        with app.work_lock:
            a.back(b["folders"])
    elif do in ("stop", "stop_now"):
        a.stop(do == "stop_now")
    elif do == "pace":
        if a.job and a.writes:
            a.job.turn(b.get("priority"))
    elif do == "erase_look":
        with app.work_lock:
            a.look_erase(b.get("folder"), b.get("kind"), b.get("check") is True)
    elif do == "erase":
        with app.work_lock:
            a.press_erase(b.get("look"), b.get("typed"))
    elif do == "open":                               # the page comes to the front: also the lists as they are now
        app.today.refresh()
        a.refresh()
    elif do == "look_no":
        a.no_look()
    elif do == "erase_no":
        a.no_erase()
    elif do in ("backup", "no_backup"):
        if a.busy:
            raise Problem("aside.on")
        a.pick_backup(str(b.get("title") or "")[:120]) if do == "backup" else a.set_backup("")
        a.refresh()
    elif do in ("seen", "forget"):
        a.seen(b.get("folder"), do == "forget")
    elif do == "names":
        some = a.some(b.get("which"), str(b.get("why") or ""))
        return {"n": len(some), "photos": [{"name": os.path.basename(p["src"]), "folder": os.path.dirname(p["src"]), "why": p["why"], "words": p["words"]} for p in some[:SHOWN]]}
    elif do == "photos":
        some = [p["src"] for p in a.some(b.get("which"), str(b.get("why") or ""), b.get("d")) if lies(p["src"])]
        if not some:
            raise Problem("err.gone")
        try:
            root = os.path.commonpath([os.path.dirname(p) for p in some])
        except ValueError:                           # two drives
            root = os.path.dirname(some[0])
        return app.open_paths(some, root)
    elif do == "state":
        a.refresh()
    else:
        raise ValueError("do")
    return a.public()


def _folder(app, b):
    return next((f["path"] for f in app.aside.folders if f["id"] == b.get("folder")), "")


CALLS = (Call("aside", call_aside, beside=("state", "open", "look_no", "stop", "stop_now", "pace", "erase_no", "backup", "no_backup", "seen", "forget", "names", "photos")),)
PLACES = (Place("aside", _folder), Place("aside_log", lambda app, b: getattr(app.aside, "log", ""), "log"), Place("aside_older", lambda app, b: (app.aside.older or {}).get("path", "")))

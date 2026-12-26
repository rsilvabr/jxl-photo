"""Has this TIFF or JPEG a JXL in one of the places where Convert or Sync has put JXLs
(jxl_places.py)? Convert's usual way is a new folder beside the photos, or any folder the
user chose, and a list may have named another folder before: no mode of today leads there
(on_disk.py). Part of the child that asks which files have a JXL (masters_of.py). It only reads.

**A place that has got JXLs of these photos, and has not that of this one now, is "nobody can tell",
never "none"**: people move such a folder to the backup disk, rename it, or take a few JXLs out.

    the place               a JXL of its name is there    none is there
    is on its own disk      it is the photo's (below)     nobody can tell ("gone": the whole folder; "less")
      and can't be read     -                             nobody can tell
    its disk is away        -                             nobody can tell
    another disk, or a      it is the photo's             nobody can tell
      link, has its letter
    a run is at it now      it is the photo's             nobody can tell: it may come this instant
    the file of places is   -                             nobody can tell, for a photo that is not newer
      broken, or was

A disk that has another letter now is found by its number (jxl_places.py: where_now).

"Nobody can tell" is said of the photos that were in what was converted, but for those
that are newer than the end of the last run there, by both of their dates: a library
copied back has a new one, and so has a photo exported again in place, but also one that
only got a new date and holds the bytes the JXL was made from. No date tells these two
apart; where the JXL can be read, its own words do (on_disk.py: judge). Not even a newer one
is free when a checksums.md5 in the place has the sum of this very JPEG.

Whose photo is it? By the path its folder had then, by the number Windows keeps for the folder
(renamed, moved on its disk, another letter), and, when it is not there any more, by its name:
D:\\2024 may be E:\\Library\\2024 now. Wherever a photo lies, a JPEG is known by its sum in the
checksums.md5 of any place, and of a TIFF "nobody can tell" as long as a place has a JXL of its
name whose own TIFF is not where it was.

Whose is a JXL: that of the photo in the same place. Where the entry can't say the place,
the JXLs of that name are asked themselves, by the sum of the bytes they were made from
(told); one that doesn't say counts as the photo's.

A line that is only known to have been in a list, and never to have run, has got nothing.

Not found: photos that were moved out of the folder they were in, or that lie on another disk now
in a folder with another name, while the JXLs can't be asked; those that got another name and
another folder; and what somebody made outside this window into a folder that no list
names any more.
"""
import contextlib
import os
from pathlib import Path

from gui import jxl_places, switches

LATE = 120                                           # seconds: a photo of a card, or of another disk's clock


def known():
    """The places as they are now, and which of the runs in them go on ("work") or were cut ("cut"). Before any
    folder is looked into: a run that is over by now has made all of its JXLs, and one that is not is known as such."""
    try:
        d = jxl_places.read()
    except (OSError, ValueError):
        return {"places": [], "lost": float("inf")}
    for s in (s for p in d["places"] for s in p["of"]):
        goes_on = [jxl_places.alive(r) for r in s["busy"]]
        s["work"], s["cut"] = any(goes_on), not all(goes_on)
    return d


def _name(folder):
    """By what a folder is known when it is not where it was: its name; of one in an export folder, which many events
    have, from the event on ("kyoto\\_export\\jpg_only"). "": a whole drive."""
    parts = os.path.splitdrive(folder)[1].strip("\\/").split(os.sep)
    at = max((n for n, x in enumerate(parts) if x == "_export"), default=0)
    return os.sep.join(parts[at - 1:] if at else parts[-1:])


class Past:
    def __init__(self, search, real, d):
        """search: on_disk.py. real: the real place of a folder. d: known()."""
        self.search, self.real, self.away = search, real, {}      # away: {(where, by whom, why): when}: what keeps a photo from being told (name)
        self.src, self.all, self.lost, self._of, self._named = {}, [], d["lost"], {}, {}
        self.ids, self.names, self._id, self._sum, self._md5, self._jxls, self.places = {}, {}, {}, {}, None, None, d["places"]
        drives = {}
        for p in d["places"]:
            if p["disk"] is None:                    # it was away when it was noted
                p["is"] = "" if os.path.isdir(p["folder"]) else "away"
            else:
                p["folder"], p["is"] = jxl_places.where_now(p, drives)
            for s in p["of"]:
                s["got"] = bool(s["src"] and (s["until"] or s["cut"] or s["since"]))
                if not s["src"]:
                    self.all.append((p, s))
                    continue
                for k in {jxl_places.norm(x) for x in (s["src"], real(s["src"]))}:      # (a photo may be asked for by its real place)
                    self.src.setdefault(k, []).append((p, s))
                if s.get("id"):
                    self.ids.setdefault(s["id"], []).append((p, s))
                name = _name(jxl_places.norm(s["src"]))
                if name and not os.path.isdir(s["src"]):      # renamed, moved, or on a disk with another letter (a whole drive has no name: a card that was taken out)
                    self.names.setdefault(name, []).append((p, s))

    def _of_folder(self, up):
        """The entries of this very folder, by whichever name it had."""
        k = os.path.normcase(up)
        if self.ids and k not in self._id:
            self._id[k] = switches.number(up)
        some = [*self.src.get(k, ()), *self.ids.get(self._id.get(k), ()), *self.names.get(_name(k), ())]
        return list({id(s): (p, s) for p, s in some}.values())

    def _went(self, kind, d):
        """[(place, entry, the folders in which the JXL of a photo right in d would lie)]."""
        if (kind, d) not in self._of:
            out, up, d_ = [(p, s, [p["folder"]]) for p, s in self.all if kind in s["kinds"]], os.path.normpath(d), os.path.normpath(d)
            while True:
                for p, s in self._of_folder(up):
                    if kind in s["kinds"] and (s["how"] != "dir" or up == d_):
                        top, deep = (os.path.normpath(os.path.join(p["folder"], s["to"], x)) for x in ("", d_[len(up):].strip("\\/")))
                        out.append((p, s, {"tree": [deep], "line": list(dict.fromkeys((top, deep)))}.get(s["how"], [top])))
                if os.path.dirname(up) == up:
                    break
                up = os.path.dirname(up)
            self._of[kind, d] = out
        return self._of[kind, d]

    def _state(self, p, photo):
        """"" its own disk is there; "away"; "other": something else has its letter."""
        letter = lambda x: os.path.splitdrive(os.path.normcase(x))[0]
        return p["is"] if p["disk"] is not None or not p["is"] or letter(p["folder"]) != letter(photo) else ""

    # -- known by the name of the photo alone, wherever it lies now

    def _sums(self):
        """{a name: [(its place, the sum of the JPEG it was made from, that JXL)]} by each checksums.md5 in the places that are there."""
        if self._md5 is None:
            self._md5 = {}
            for p in {id(p): p for p in self.places if not p["is"]}.values():
                for d, _, files in os.walk(p["folder"]):
                    if "checksums.md5" not in map(str.lower, files):
                        continue
                    with contextlib.suppress(OSError), open(os.path.join(d, "checksums.md5"), encoding="utf-8-sig", errors="replace") as t:
                        for l in t:
                            sum_, _, name = l.strip().partition(" ")
                            name = name.strip().lstrip("*")
                            stem, end = os.path.splitext(os.path.normcase(name))
                            if end == ".jxl" and not l.startswith("#"):
                                self._md5.setdefault(stem, []).append((p, sum_.lower(), os.path.join(d, name)))
        return self._md5

    def _by_sum(self, f, stem):
        """[(place, JXL)] that were made from this very JPEG, whether they are there still or not."""
        some = self._sums().get(stem)
        if some and f not in self._sum:
            try:
                self._sum[f] = self.search.child["jpeg"].md5_of_file(Path(f)).lower()
            except (OSError, ValueError, AttributeError):
                self._sum[f] = ""
        return [(p, j) for p, sum_, j in some if sum_ == self._sum[f]] if some else []

    def _left_behind(self, stem):
        """[(place, entry, JXL)] with a JXL of this name whose own TIFF is not where it was: it may be this one, moved or renamed with
        its folder. To ask the bytes of whole TIFFs would take hours."""
        if self._jxls is None:
            self._jxls, first = {}, self.search.child["tiff"]._parse_output_page_suffix
            for p in self.places:
                if not p["is"] and any("tiff" in s["kinds"] for s in p["of"]):
                    for k, some in self.search.whole(p["folder"])[0].items():
                        for n in {k, first(k)[0]}:
                            self._jxls.setdefault(n, []).extend((p, j) for j in some)
        out = []
        for p, j in self._jxls.get(stem, ()):
            if self.search.w._common._jbrd_box_state(j) is True:      # a JPEG's
                continue
            home = set()
            for s in p["of"]:
                for top in (p["folder"], os.path.join(p["folder"], s["to"])) if s["src"] and "tiff" in s["kinds"] else ():
                    rel = os.path.relpath(os.path.dirname(j), top)
                    home |= {s["src"]} | ({os.path.join(s["src"], rel)} if not rel.startswith("..") else set())
            if not any(os.path.lexists(os.path.join(d, stem + end)) for d in home for end in (".tif", ".tiff")):
                out.append((p, next(s for s in p["of"] if "tiff" in s["kinds"]), j))
        return out

    @staticmethod
    def _was_here(s, dirs, f):
        """Would its JXL have been in this very folder? An old entry of a mode names only a few of its folders."""
        d = os.path.normcase(os.path.dirname(f))
        return s["how"] != "here" or any(os.path.normcase(x) == d or os.path.normcase(os.path.dirname(x)) in (d, os.path.dirname(d)) for x in dirs)

    def _where(self, p, bad):
        """What to name: asked once of each place, and not for thousands of photos."""
        return self._named.get((id(p), bad)) or self._named.setdefault((id(p), bad), self._name_of(p, bad))

    @staticmethod
    def _name_of(p, bad):
        """The disk, for that is what has to be connected; the folder, where its drive is there."""
        drive = os.path.splitdrive(p["folder"])[0]
        if bad == "away" and not os.path.exists(drive + os.sep) or bad == "other" and (jxl_places.disk_of(drive + os.sep)[0] != p["disk"] or jxl_places.norm(os.path.realpath(drive + os.sep)) != jxl_places.norm(drive + os.sep)):
            return drive.upper() if drive[1:] == ":" else drive
        return p["folder"]

    def found(self, kind, paths, made=()):
        """(its JXLs, those of its name that have to be asked whose they are, [why not every place
        could be asked]: each as in `away`, with its time). made: the folders where presets put its JXL; None: it has
        one there that is up to date, and is not looked for by its name alone."""
        own, ask, why = {}, {}, {}
        put = lambda to, some: to.update((os.path.normcase(f), f) for f in some or ())
        for f in paths:
            stem = os.path.normcase(os.path.splitext(os.path.basename(f))[0])
            if self.lost and not self._newer(self.lost, f):
                why["", "", "lost"] = 0 if self.lost == float("inf") else self.lost
            went, known = self._went(kind, os.path.dirname(f)), False
            for p, j in self._by_sum(f, stem) if kind == "jpeg" else ():
                if os.path.isfile(j):
                    known = True
                    put(own, [j])
                elif not any(os.path.isfile(x) for _, x in self._by_sum(f, stem)):
                    why[self._where(p, "less"), p["of"][0]["by"], "less"] = max(x["until"] or x["since"] for x in p["of"])
            if kind == "tiff" and made is not None:
                for p, s, j in self._left_behind(stem):
                    if self.real(os.path.dirname(j)) not in made and not any(x is s for _, x, _ in went) and not self._newer(s["until"] or s["since"], f):
                        why[self._where(p, "less"), s["by"], "less"] = s["until"] or s["since"]
            for p, s, dirs in went:
                if isinstance(s["names"], list) and stem not in s["names"]:
                    continue
                bad, here = self._state(p, f), []
                if s["how"] == "ask":
                    all_, whole = self.search.whole(p["folder"])
                    here, bad = self.search.of_name(kind, all_, f), bad or ("" if whole else "unread")
                for d in dirs if s["how"] != "ask" else ():
                    some = self.search.lying(kind, d, f)
                    here, bad = here + (some or []), bad or ("unread" if some is None else "")
                sure = s["how"] not in ("ask", "here") and s["names"] != "some"
                put(own if sure else ask, here)
                if not bad and not known and not s["work"] and not (here and sure) and s["got"] and self._was_here(s, dirs, f):
                    bad = "less" if os.path.isdir(p["folder"]) else "gone"
                if s["work"] and not (here and sure):
                    why["", s["by"], "work"] = s["since"]
                elif bad and (s["work"] or s["cut"] or not s["until"] or not self._newer(s["until"], f)):
                    why[self._where(p, bad), s["by"], bad] = s["until"] or s["since"]
        return list(own.values()), [f for k, f in ask.items() if k not in own], why

    @staticmethod
    def _newer(end, f):
        """Is this photo newer than that, by both of its dates? Then nothing was made of it until then."""
        try:
            s = os.stat(f)
            return min(s.st_mtime, getattr(s, "st_birthtime", s.st_ctime)) > end + LATE
        except (OSError, ValueError):
            return False

    def name(self, why):
        """These keep a photo from its mark: the page says so."""
        for k, at in why.items():
            self.away[k] = max(at, self.away.get(k, 0))

    def said(self):
        """[[where, when, by whom, why]] for the page. Of many folders of one hand the one that holds them all."""
        by = {}
        for (where, who, why), at in self.away.items():
            by.setdefault((who, why), []).append((where, at))
        out = []
        for (who, why), some in by.items():
            if len(some) > 3:
                try:
                    some, why = [(os.path.commonpath([w for w, _ in some]), max(at for _, at in some))], "many" if why == "gone" else why
                except ValueError:                   # on several disks
                    pass
            out += [[w, at, who, why] for w, at in some]
        return sorted(out)[:20]


def told(child, asked):
    """{(photo, JXL): was this JXL made of these very bytes; None: it doesn't say} of [(kind, photo,
    JXL)]. By the scripts' own notes: of a TIFF in the JXL, of a JPEG in the checksums.md5 beside it."""
    out, tiffs = {}, sorted({j for kind, _, j in asked if kind == "tiff"})
    marks, sums = child["tiff"]._read_source_markers_batch(tiffs) if tiffs else {}, {}
    for kind, photo, jxl in asked:
        note = child["jpeg"].read_md5_db(Path(jxl)) if kind == "jpeg" else None if (marks.get(jxl) or {}).get("unread") else (marks.get(jxl) or {}).get("srcsum")
        try:
            if note and photo not in sums:
                sums[photo] = child["jpeg"].md5_of_file(Path(photo)) if kind == "jpeg" else child["tiff"]._file_content_id(Path(photo))
            out[photo, jxl] = sums[photo].lower() == note.lower() if note else None
        except (OSError, ValueError, AttributeError):
            out[photo, jxl] = None
    return out

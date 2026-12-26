"""Was an original of this export taken out of the library by "Free up space" (aside.py)?
photo-origin-tag says what an export was made from by the originals that lie beside its
_EXPORT. With one of them set aside, or deleted for good, what is left is not the whole
truth: of a RAW and a JPEG only the RAW, and "Source: RAW" may be wrong. Nobody can take
that back later, so such an export stays without a decision (tagging.py: look).

What went is told by the journal in each dated folder, by the files that lie in there, and
by the copy of the journal that the window keeps, for a dated folder that somebody has
deleted by hand. One that is back home counts no more. A journal that can't be read: then
nobody can say it of any export on that drive.

Whose original: by the program's own rule, a file beside the _EXPORT whose name the
export's begins with, whole or up to a "_". It takes the longest such name; here any will do.
Where the folder an original came from is not there any more (an event with another name now),
the name counts for every export on that drive.
"""
import os
from pathlib import Path

from . import paths


class Absent:
    """Of one look: each drive is asked once."""

    def __init__(self):
        self._known, self._receipts = {}, None

    def why(self, export):
        """"" or a word for the page: "set_aside", "aside_unread" (nobody can say)."""
        parts = os.path.abspath(export).split(os.sep)
        at = max((n for n, x in enumerate(parts[:-1]) if x.casefold() == "_export"), default=0)
        if not at:
            return ""
        base, stem, unread = os.path.normcase(os.sep.join(parts[:at]) + os.sep), os.path.splitext(parts[-1])[0].lower(), False
        home = os.path.normcase(str(Path.home())) + os.sep
        for top in [os.path.splitdrive(base)[0] + os.sep, *([home] if base.startswith(home) else ())]:
            if top not in self._known:
                self._known[top] = self._of(top)
            gone, shut = self._known[top]
            if any((stem == k or stem.startswith(k + "_")) and not os.path.lexists(f) for k, f in gone.get(base, ())) or any(k in gone.get("", ()) for k in _names(stem)):
                return "set_aside"
            unread = unread or shut
        return "aside_unread" if unread else ""

    def _of(self, top):
        """({folder: [(name without its ending, its place at home)], "": the names from folders that are not there
        any more}, could something not be read)."""
        from . import aside
        out, shut = set(), False
        try:
            days = [e.path for e in os.scandir(os.path.join(top, paths.ASIDE)) if e.is_dir()]
        except (FileNotFoundError, NotADirectoryError):
            days = []
        except OSError:
            days, shut = [], True
        for d in days:
            some, unread = aside.inside(d)
            out |= {f for f, _ in some}
            try:
                out |= _left(aside.lines_of(d))
            except FileNotFoundError:                # (then the files in it are all there is to know)
                pass
            except OSError:
                unread = 1
            shut = shut or bool(unread)
        if self._receipts is None:
            self._receipts, self._shut = [], False
            for f in paths.aside_dir().glob("receipt-*.jsonl"):
                try:
                    with open(f, "rb") as t:
                        l = list(aside.journal(t))
                    self._receipts.append((next((e for e in l if e["at"] == "start"), {}), _left(l)))
                except OSError:
                    self._shut = True
        for start, some in self._receipts:           # it may have another letter now
            base, disk = os.path.normcase(str(start.get("base") or "")), start.get("volume")
            if base.rstrip("\\/") == top.rstrip("\\/") or os.path.splitdrive(base)[1] in ("", os.sep) and type(disk) is int and disk & 0xFFFFFFFF == aside.volume(top):
                out |= some
        by = {}
        for f in out:
            place = os.path.normcase(os.path.join(top, f))
            if not place.endswith(".jxl"):           # (older JXLs, kept there by a new export)
                by.setdefault(os.path.dirname(place).rstrip("\\/") + os.sep, []).append((os.path.splitext(os.path.basename(place))[0], place))
        by[""] = {k for d, some in by.items() if not os.path.isdir(d) for k, _ in some}
        return by, shut or self._shut


def _names(stem):
    """The names an original of this export can have."""
    return [stem, *(stem[:n] for n, c in enumerate(stem) if c == "_" and n)]


def _left(lines):
    """The paths, below the top, of what has left the library by these lines and did not come back."""
    out = {}
    for e in lines:
        if isinstance(e.get("source"), str) and e["at"] in ("going", "done", "deleting", "deleted", "delete_kept", "back"):
            out[os.path.normcase(e["source"])] = e["at"] != "back"
    return {f for f, went in out.items() if went}

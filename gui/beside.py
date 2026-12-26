"""The original copied beside a JXL that could not keep everything (Convert, "More
options"): layers, a second picture, a piece of the photo's data. The scripts name
such a photo in their answer (`not_perfect`); in serve mode they copy nothing, so the
window asks for it afterwards. The copy itself is made by their own function (probe.py:
beside), which compares it byte for byte, never writes over a file, never touches the
original, and notes it in `jxlphoto_sent_originals.txt`, so that no run of theirs takes
the copy for a photo of its own.

  what the scripts name              what happens
  a part of the picture, or only of  the original is copied
  the photo's data, was left out
  no JXL was made                    nothing: the photo is named as not converted
  a rule, a tool or the disk         nothing: that is not about the JXL
"""
import os
import threading

from . import convert, engine

NOTED = "jxlphoto_sent_originals.txt"                # jxl_photo_common.py: SENT_LEDGER_FILE
CLASSES = {"picture_left_out", "metadata_left_out"}


def place(way):
    """Can it be done there? In 0 and 8 the original lies beside its JXL already; in 3 and 4
    the copy would lie where the next run takes it for another photo (the scripts refuse that too)."""
    return way is None or way["n"] not in (0, 3, 4, 8)


class Sender:
    """One process that copies, one photo after the other, for one run."""

    def __init__(self):
        self.probe, self.lock = None, threading.Lock()
        self.rows, self.bytes, self.ended = [], 0, False

    def send(self, it, folder):
        """The photo's JXL is in this folder. What became of its original is a row of the result."""
        state, why = "not_sent", ""
        try:
            if convert.room(folder) and convert.room(folder) < it.size + (200 << 20):
                why = "no space left"
            else:
                with self.lock:
                    if self.ended:
                        raise InterruptedError
                    self.probe = self.probe or engine.Probe()
                a = self.probe.ask(op="beside", photo=it.path, folder=folder)
                state, why = a["state"], a["words"]
        except InterruptedError:
            state, why = "ended", ""
        except (RuntimeError, OSError, ValueError, KeyError) as e:
            state, why = ("ended", "") if self.ended else ("not_sent", str(e)[:300])
        if state == "in_place":
            return
        with self.lock:
            self.rows.append({"id": it.id, "name": it.name, "folder": it.rel, "state": state, "why": why, "path": it.path, "out": os.path.join(folder, it.name)})
            self.bytes += it.size if state == "copied" else 0

    def end(self):
        """At once: what is being copied has no final name yet, and goes with the sweep."""
        with self.lock:
            self.ended, p = True, self.probe
        if p:
            p.end()

    def close(self):
        if self.probe:
            self.probe.close()

    def public(self):
        """copied: beside their JXLs now (some may have been there before); not: these are not, and why."""
        with self.lock:
            show = lambda some: [{k: r[k] for k in ("id", "name", "folder", "why", "state")} for r in some[:500]]
            there, bad = [r for r in self.rows if r["state"] in ("copied", "there")], [r for r in self.rows if r["state"] not in ("copied", "there")]
            return {"n": len(there), "bytes": self.bytes, "rows": show(there), "not_n": len(bad), "not": show(bad)}


def named(folders):
    """{a file: the photo it was copied from}, of what the scripts have noted in these folders."""
    if not folders:
        return {}
    try:
        return {os.path.normcase(a): os.path.normcase(b) for a, b in engine.probe.ask(op="sent", folders=folders)["sent"]}
    except (RuntimeError, OSError, ValueError, KeyError):
        return {}                                    # nobody can say: then they are photos

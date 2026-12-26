"""Does Compare work out the other distances while one is looked at?

The user says always, never, or leaves it to the program; then this computer
decides, as it is now. The distance that is looked at is made in any case.
"""
import os
import time

from . import paths

CHOICES = ("auto", "always", "never")
THREADS, ROOM, SLOW = 8, 4 << 30, 20.0               # processor threads, bytes of free memory, seconds for one photo
ALIKE = 1.5                                          # up to so many times larger or smaller, photos count as of one size
FRESH = 14 * 86400                                   # so long a measured time counts: then it is measured anew


def decide(choice, threads, free, battery, took):
    """(yes or no, why not). took: seconds one whole photo of this size took
    here, None when that is not known: then it is no reason."""
    if choice != "auto":
        return choice == "always", "" if choice == "always" else "never"
    why = "threads" if threads < THREADS else "battery" if battery else "memory" if free < ROOM else \
        "slow" if took is not None and took > SLOW else ""
    return not why, why


def battery():
    """Does it run on battery now? No when that can't be told."""
    try:
        import ctypes
        s = (ctypes.c_uint8 * 12)()                  # SYSTEM_POWER_STATUS; its first byte: 0 on battery, 1 plugged in
        return bool(ctypes.windll.kernel32.GetSystemPowerStatus(s)) and s[0] == 0
    except (AttributeError, OSError):
        return False


def computer():
    return f"{os.environ.get('PROCESSOR_IDENTIFIER', '')} x{os.cpu_count()}"


class Speed:
    """How long one whole photo took: measured, for this computer, by the size
    of the photo and the effort."""

    def __init__(self, file):
        self.file = file
        d = paths.read_json(file).get(computer())
        self.known = {k: v for k, v in d.items() if isinstance(v, dict) and all(type(v.get(x)) in (int, float) for x in ("s", "at", "mp", "e"))} \
            if isinstance(d, dict) else {}

    def _fresh(self):
        return {k: v for k, v in self.known.items() if 0 <= time.time() - v["at"] < FRESH}

    def took(self, pixels, effort):
        """Of the photo nearest in size that was measured, if there is one of about this size."""
        far = lambda v: max(v["mp"], mp) / min(v["mp"], mp)
        mp = max(pixels / 1e6, 0.1)
        return min((v for v in self._fresh().values() if v["e"] == effort and v["mp"] > 0 and far(v) <= ALIKE), key=far, default={}).get("s")

    def last(self):
        """The one measured last, whatever its size."""
        return max(self._fresh().values(), key=lambda v: v["at"], default={}).get("s")

    def keep(self, pixels, effort, seconds):
        mp = round(max(pixels / 1e6, 0.1), 1)
        self.known[f"{mp:.0f} e{effort}"] = {"s": round(seconds, 1), "at": time.time(), "mp": mp, "e": effort}
        mine = dict(self.known)
        paths.update_json(self.file, lambda d: d.update({computer(): mine}))

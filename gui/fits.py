"""Which photos the memory holds side by side.

Each photo takes room by its own size, out of the memory that was free when the run asked:
one large scan among small photos waits until there is room for it, and takes the place of
a few. And before a photo begins, the memory that is free at this moment is looked at too:
somebody may have opened a large program since. In both cases one photo always goes, and
the photos keep their order: none is overtaken again and again by smaller ones.

The scripts say how many bytes a pixel takes (probe.py: lanes) and which part of the free
memory may be used. Measured on 26 December 2026, that is enough for the large photos and
too little for the small ones, because it leaves out what a script takes before it has
opened any photo. Peak of all programs of one photo, in GB of memory promised by Windows
(commit), beside what the scripts reckon (66 bytes a pixel), on 32 threads:
  TIFF, 0.1, checked       1.5 MP: 1.1 (0.1)    24 MP: 1.9 (1.6)    73 MP: 3.2 (4.8)
  the same without loss                                             73 MP: 3.3 (4.8)
  scan with infrared                            24 MP: 2.1 (1.6)    49 MP: 3.1 (3.2)
  JPEG, packed             1.5 MP: 0.2 (0.1)    30 MP: 1.9 (2.0)    73 MP: 4.2 (4.8)
  sRGB copy as JXL                              49 MP: 3.8 (3.2)    73 MP: 4.6 (4.8)
So the larger of the two holds here: theirs, or what a script takes and MORE a pixel.
"""
import ctypes
import time

# Two numbers of memory stand here in this order: of RAM and paging file, and of RAM alone.
BARE = 100 << 20, 150 << 20                          # a script that has not opened a photo yet, and
THREAD = 24 << 20                                    # so much more for each thread of the computer that its number library only reserves
BESIDE = 200 << 20                                   # the small programs beside it, whatever the photo
MORE = 45                                            # bytes a pixel, measured, with a margin of a tenth
PACK = 250 << 20, 62                                 # a JPEG that is packed: its script takes no such library
USUAL = 66                                           # bytes a pixel, as the scripts reckon for a photo that is made strip by strip
OLD = 0.5                                            # seconds a reading of the free memory holds


def free():
    """The memory that is free now, None when nobody can say."""
    class S(ctypes.Structure):
        _fields_ = [("n", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [(x, ctypes.c_uint64) for x in ("tp", "ap", "tf", "af", "tv", "av", "e")]
    try:
        s = S(n=ctypes.sizeof(S))
        return (s.af, s.ap) if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)) else None
    except (AttributeError, OSError):
        return None


class Fits:
    """rule: the scripts' answer. photos: {id: (pixels, those of the copy, kind of work, scripts at
    once)}. held: what the run has already, which is free to it."""

    def __init__(self, rule, photos, cores, held=(0, 0)):
        self.share, self.rule = rule["share"], rule
        now = free()
        self.room = [int((f + h) * s) if s else None for f, h, s in zip(now, held, self.share)] if now else [None, None]
        self.script = BARE[0] + THREAD * cores, BARE[1]
        self.needs = {i: self._need(*p) for i, p in photos.items()}
        self.read, self.at = None, 0.0

    def again(self, held):
        """The room anew, in the middle of a run: what was missing at the press may be back. It only
        grows here; that there is less now is seen before each photo (now)."""
        f = free()
        if f:
            self.room = [r and max(r, int((x + h) * s)) for r, x, h, s in zip(self.room, f, held, self.share)]

    def _need(self, px, small, kind, scripts):
        px = px or self.rule["unknown"]
        small = min(small or px, px)
        theirs = max(px * self.rule["lossless" if kind != "lossy" else "lossy"], small * self.rule["copy"], px * self.rule["side"])
        if kind == "pack":
            return (int(max(theirs, PACK[0] + PACK[1] * px)),) * 2
        whole = max(0, theirs - px * USUAL)          # (an effort that takes the whole picture at once)
        return tuple(int(max(theirs, x * scripts + BESIDE + MORE * px + whole)) for x in self.script)

    def together(self, ids, room=None):
        """Is there room for these at once?"""
        return all(r is None or sum(self.needs[i][k] for i in ids) <= r for k, r in enumerate(room or self.room))

    def most(self, n):
        """How many can ever be at work at once, of so many."""
        ids = sorted(self.needs, key=lambda i: self.needs[i])[:n]
        while len(ids) > 1 and not self.together(ids):
            ids.pop()
        return max(1, min(n, len(ids)))

    def abreast(self, i):
        """How many like this one would there be room for?"""
        return max(1, min((r // self.needs[i][k] for k, r in enumerate(self.room) if r is not None), default=99))

    def now(self, ids, idle, held):
        """And in the memory as it is at this moment? ids: those at work and the one that is to begin;
        idle: so many scripts wait for a photo and keep what they have. held: asks what the run has."""
        if time.monotonic() - self.at > OLD or self.read is None:
            f = free()
            self.read = f and [a + b for a, b in zip(f, held())]      # (what a photo takes meanwhile goes from one to the other)
            self.at = time.monotonic()
        return not self.read or self.together(ids, [s and int(r * s) - idle * x if s else None for r, s, x in zip(self.read, self.share, self.script)])

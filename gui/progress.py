"""How far a step of Sync is, over all its folders: one number, one bar and,
once there is a basis for it, a time.

It only listens to what the toolkit says while it works. The photos to make are
those of the last look, plus what the steps before this one have made for it,
and each folder's own number as soon as the toolkit names it.

The bar never goes back and never stands at its end before the step has ended:
when a folder turns out to have more photos than was thought, what is left of
the bar is shared out anew among what is left to do.
"""
import ctypes
import os
import threading
from collections import deque

from . import lines
from .lines import norm as _norm

WINDOW = 1800                                        # seconds at work whose speed counts
CHECK_PART = 0.3                                     # of a folder's part of the bar, where its photos are not known yet
FRESH = 3 * 3600                                     # an older look knows nothing of the photos that came since
SMALL = 0.02                                         # of the bar: for the checks of all folders together


def awake():
    """Seconds, without those the computer slept."""
    t = ctypes.c_uint64()
    ctypes.WinDLL("kernel32").QueryUnbiasedInterruptTime(ctypes.byref(t))
    return t.value / 1e7


class Progress:
    """plan: for each folder {todo, sure, files}: photos to make (None: not
    known), whether that is all of them, and files to check. listed: this
    script numbers every photo it passes, also those that are up to date."""

    def __init__(self, plan, dry=False, listed=False, now=awake):
        plan = plan or [{}]
        self.work = [p.get("todo") for p in plan]
        self.sure = [bool(p.get("sure")) and p.get("todo") is not None for p in plan]
        self.files = [p.get("files") for p in plan]
        self.n, self.dry, self.listed, self.now = len(plan), dry, listed, now
        self.lock = threading.RLock()
        self.i, self.before, self.x, self.ended = 0, 0, 0.0, False
        self._open()
        # In photos when every folder has a number and there is something to
        # make, else in folders; the same for the whole step.
        self.by_photos = not dry and None not in self.work and sum(self.work) > 0
        # the clock: only while photos are being made, never in a check, never asleep
        self.spent, self.began, self.marks = 0.0, None, deque()
        self.costs, self.opened = [], None           # (seconds, files) of the checks that are over
        self.end, self.moved, self.scope, self.rate_said = None, 0.0, "", None

    def _open(self):
        self.seen, self.worked, self.total = set(), set(), None
        self.passes, self.label, self.part = 0, None, 0.0

    # -- what the toolkit says

    def row(self, i):
        """The next folder begins."""
        with self.lock:
            if not self.i < i <= self.n:
                return
            old = self._rest()
            if self.i:
                self._close()
            for j in range(self.i, i - 1):           # one that was passed over
                self.work[j], self.sure[j] = 0, True
            self.i = i
            self._open()
            self.opened = self.now()
            self._go(old, self._rest())

    def _close(self):
        k = self.i - 1
        self._checked()
        if self.began is not None:
            self.spent, self.began = self._active(), None
        self.before += len(self.worked)
        self.work[k], self.sure[k] = len(self.worked), True

    def found(self, n):
        with self.lock:
            self.row(self.i or 1)
            if self.total is None:
                self._replan(lambda: self.files.__setitem__(self.i - 1, n))

    def check(self, label, a, n):
        """One of a folder's checks: this many of these are done. How many
        checks there are nobody says, so each gets half of what is left."""
        with self.lock:
            self.row(self.i or 1)
            if self.total is not None or n <= 0:
                return
            old = self._rest()
            if label != self.label:
                self.label, self.passes = label, self.passes + 1
            self.part = max(self.part, 1 - 0.5 ** (self.passes - 1) * (1 - min(a / n, 1) / 2))
            self._go(old, self._rest())

    def photo(self, i, n, passed=False):
        """A photo of this folder is done: made, failed, or passed because it is up to date."""
        if self.dry:
            return
        with self.lock:
            self.row(self.i or 1)
            if self.total != n:
                self._checked()
                self._replan(lambda: setattr(self, "total", n))
            if self.began is None:
                self.began = self.now()
            if i in self.seen:
                return
            old = self._rest()
            self.seen.add(i)
            if not passed:
                self.worked.add(i)
                self.marks.append((self._active(), self.before + len(self.worked)))
                while self.marks[-1][0] - self.marks[0][0] > WINDOW:
                    self.marks.popleft()
            self._go(old, self._rest())

    def finish(self, whole):
        """The step has ended. whole: every folder was gone through."""
        with self.lock:
            if self.i and not self.ended:
                self._close()
                self.worked = set()
            self.ended = True
            if whole:
                self.x = 1.0

    # -- the bar

    def _this(self):
        """The photos this folder has to make; None: that can't be told yet."""
        if not self.i or self.ended:
            return 0
        known, k = self.work[self.i - 1], len(self.worked)
        if self.total is None:
            return known
        most = max(self.total - (len(self.seen) - k), k)
        if not self.listed or len(self.seen) >= self.total:
            return most
        return None if known is None else min(max(known, k), most)

    def _count(self):
        """(made, all of them, whether these are all) over the folders."""
        n = self.before + self._this() + sum(self.work[self.i:])
        exact = self.i and self.total is not None and (not self.listed or len(self.seen) >= self.total)
        sure = all(self.sure[self.i:]) and bool(not self.i or exact or self.sure[self.i - 1])
        return self.before + len(self.worked), n, sure

    def _rest(self):
        """What is left of the step, in photos or in folders."""
        if self.by_photos:
            made, n, _ = self._count()
            return n - made + SMALL * max(n, 1) * (self.n - max(self.i - 1, 0)) / self.n
        known = [f for f in self.files if f]
        size = [f or (sum(known) / len(known) if known else 1) for f in self.files]
        if not self.i:
            return sum(size)
        this, done = self._this(), 0.0
        if this:
            done = len(self.worked) / this
        elif self.total:
            done = len(self.seen) / self.total
        part = self.part * (1 if self.dry else CHECK_PART)
        return size[self.i - 1] * max(1 - part - (1 - part) * done, 0.001) + sum(size[self.i:])

    def _go(self, old, new):
        if 0 <= new < old:
            self.x = 1 - (1 - self.x) * new / old
        if self.by_photos:
            made, n, _ = self._count()
            self.x = max(self.x, made / max(n, 1) * (1 - SMALL))
        self.x = min(self.x, 0.998)

    def _replan(self, change):
        """Another number of photos or files: the bar stays where it is."""
        change()
        self._go(0, self._rest())

    # -- the time

    def _active(self):
        return self.spent + (self.now() - self.began if self.began is not None else 0.0)

    def _checked(self):
        if self.opened is not None:
            self.costs.append((self.now() - self.opened, self.files[self.i - 1]))
            self.opened = None

    def _speed(self):
        """Photos a second at work, over the last half hour; None before that can be told."""
        if len(self.marks) < 2 or self.ended:
            return None
        t, n = self._active(), self.marks[-1][1]
        t0, n0 = self.marks[0]
        if n - n0 < 3 or t - t0 < (45 if n - n0 >= 10 else 120):
            return None
        return (n - n0) / (t - t0)

    def _left(self):
        """(seconds, "step" or "folder", whether the moment stands still), or None."""
        speed, this = self._speed(), self._this()
        if not speed or self.ended or self.total is None or this is None:
            return None
        if self.listed and not self.sure[self.i - 1] and len(self.seen) < self.total:
            return None
        left, scope = (this - len(self.worked)) / speed, "folder"
        if all(self.sure[self.i:]):
            known = [(s, f) for s, f in self.costs if f]
            each = sum(s for s, _ in known) / sum(f for _, f in known) if known else 0
            some = sum(s for s, _ in self.costs) / len(self.costs) if self.costs else 0
            left += sum(w / speed + (f * each if f and known else some) for w, f in zip(self.work[self.i:], self.files[self.i:]))
            scope = "step"
        now = self.now()
        if self.end is None or scope != self.scope or abs(now + left - self.end) > max(20, 0.15 * left):
            self.end, self.moved, self.scope = now + left, now, scope
        return max(self.end - now, 0.0), scope, now - self.moved > 180

    def _rate(self):
        """Photos a minute, which stay the same word until they differ."""
        v = self._speed()
        if v and (not self.rate_said or abs(v * 60 / self.rate_said - 1) > 0.05):
            self.rate_said = v * 60
        return self.rate_said if v else None

    # -- for the page

    def here(self):
        """("made" or "passed", how many, of how many) of the folder at work; None before its photos begin."""
        with self.lock:
            this, k = self._this(), len(self.worked)
            more = self.listed and k > (self.work[self.i - 1] or 0) and len(self.seen) < (self.total or 0)     # than the look said: how many, nobody knows
            if self.total and this and not more:
                return "made", k, this
            return ("passed", len(self.seen), self.total) if self.total else None

    def public(self):
        with self.lock:
            this = self._this()
            if self.by_photos:
                what = dict(zip(("a", "n", "sure"), self._count()), kind="photos")
            elif self.total and this:
                what = {"kind": "here", "a": len(self.worked), "n": this}
            elif self.total:
                what = {"kind": "passed", "a": len(self.seen), "n": self.total}
            else:
                what = {"kind": "folders" if self.i and self.n > 1 else "none", "a": self.i, "n": self.n}
            left = self._left()
            return {**what, "x": self.x, "made": self.before + len(self.worked), "here": self.here(), "check": self.total is None and not self.ended, "row": self.i, "rows": self.n, "rate": self._rate(),
                    "left": left and left[0], "scope": left and left[1], "steady": bool(left and left[2])}


# --- what is known before a step begins -------------------------------------------------

def expected(p, last, usable, fresh, before=()):
    """The plan for a preset's folders. last: its last result, usable: that was
    a look at these very settings; fresh: not long ago. before: [(preset,
    result)] of the steps of this run whose results it reads."""
    old = {}
    for x in (last or {}).get("rows") or []:
        if isinstance(x, dict) and type(x.get("todo")) is int and x.get("state") in ("ok", "failed"):
            old.setdefault(_norm(x.get("src") or ""), []).append(x)
    made = [(q["rows"][n - 1], x) for q, res in before for n, x in lines.pair((res or {}).get("rows") or [], q["rows"], (res or {}).get("run")).items()]
    out = []
    for i, r in enumerate(p["rows"], 1):
        same = old.get(_norm(r["src"]))              # (of two lines of one folder perhaps only the second was on)
        x = same.pop(next((k for k, y in enumerate(same) if y.get("n") == i), 0)) if same else None
        todo, sure = (x["todo"], fresh) if x and usable else (None, False)
        for q, y in made:
            feeds = lines.feeds_into(q, r)
            if feeds is False:
                continue
            if feeds is None or type(y.get("todo")) is not int or type(y.get("over")) is not int:
                sure = False                         # some photos, nobody knows how many
                continue
            new, over = max(y["todo"] - y["over"], 0), y["over"]
            if new or over:
                # A photo that is new was in no count. One that was made again
                # may have been counted already.
                todo, sure = new + max(todo or 0, over), sure and not over and todo is not None
        files = x["todo"] + sum(x[k] for k in ("same", "err") if type(x.get(k)) is int) if x else None
        out.append({"todo": todo, "sure": sure, "files": files or None})
    return out

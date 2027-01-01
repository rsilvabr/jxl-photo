"""How far a conversion is, and how long it still takes.

Neither photos nor bytes a second say it: a JPEG is packed in a sixth of the time its
pixels take as a TIFF. The work of a photo is its pixels times what one of them takes for
what is really done with it (where a JPEG is packed no pixel is touched: there it is the
bytes of its file), and a part that every photo takes. With that a run begins; from
then on each kind of work counts by what it took in this very run, and a kind that has not
come yet by how much faster or slower than expected the others were. Nothing is kept for
the next run: one beside somebody's game would spoil all that follow.
"""
import heapq

# What a photo takes: {kind: (seconds, seconds a megapixel however many threads it has, and those that
# are shared out among its threads)}. Measured on 26 December 2026 on 32 threads, 1, 2 and 8 at a time, and
# on 4 of them. Only how they stand to each other counts for long.
TOOK = {
    "pack": (0.15, 0.055, 0.02),                     # a JPEG, packed, taken out again and compared: for each MB of it
    "unpack": (0.15, 0.03, 0.01),                    # a JPEG taken out, the same
    "lossy": (0.9, 0.17, 0.25),                      # a master of a TIFF at a distance, or a copy made in one step
    "lossless": (1.0, 0.26, 3.8),                    # a photo of 16 bits without loss
    "lossless8": (1.0, 0.08, 1.35),                  # of 8 bits: PNGs, and the TIFFs that stay without loss
    "scan": (1.0, 0.4, 1.8),                         # a film scan without loss: its grain is packed, not searched
    "tiff": (0.5, 0.12, 0.1),                        # a TIFF from a JXL
}
FIRST = {"tiff": (0.5, 0.08, 0.1), "png": (0.5, 0.07, 0.1), "jpeg": (0.2, 0.02, 0.02), "jxl": (0.0, 0.0, 0.0)}      # a copy in two steps: the photo becomes a JXL without loss, quickly, and
LAST = {"jpeg": (0.5, 0.12, 0.1), "png": (0.5, 1.0, 0.1), "jxl": (4.0, 0.25, 0.1)}                                 # that a copy (jxl: by a script that starts for each photo)
# So many times that at another effort than 7 (at 5 and 6 as at 7), measured beside each other. WHOLE: from 8 on, above
# distance 0.5, the encoder takes the whole picture at once.
EFFORT = {"pack": (1.0, 4.0, 17.0), "lossless": (0.4, 2.2, 3.0), "lossless8": (0.8, 1.7, 2.0), "scan": (0.6, 1.5, 2.0), "lossy": (1.0, 1.1, 1.2)}      # {kind: (up to 4, 8, 9)}
WHOLE = 8.0
GREY = 0.4                                           # a picture without colours, of its pixels
BEGIN, QUICK = 3.5, 1.4                              # seconds until a script stands ready, the first time a lane has work for it; one that only packs JPEGs or takes them out
SURE = 0.5                                           # seconds: so much work has to be seen before it outweighs what was expected
FADE = 0.95                                          # with each photo of a kind, those before it count so much less
GUESS = 0.5                                          # and one whose script had to start says so much of its kind: nobody knows how much of the time was the start
LATE, REST = 1.15, 0.2                               # a photo at work for longer than expected takes at least so many times what it took so far; and so much of it is always left
MANY = 200                                           # of the photos to come, only so many of the last are gone through one by one


class Work:
    """What is done with one photo. kind: those that are learned from together. doors: the
    scripts it needs, each with its options."""
    __slots__ = "doors", "kind", "own", "shared"

    def __init__(self, kind, own, shared, doors=()):
        self.kind, self.own, self.shared, self.doors = kind, own, shared, doors

    def seconds(self, threads):
        """threads: how many of them there are for each photo at work."""
        return self.own + self.shared / max(1.0, threads)


def work(kind, mp, small, mb, grey, effort, doors, d=0.0):
    """mp: millions of pixels; small: of what is made of them; mb: millions of bytes. kind: of TOOK, or for a
    copy in two steps what the photo is and what it becomes ("tiff jpeg"). d: the distance of what is lossy."""
    low, eight, nine = EFFORT.get(kind, (1.0, 1.0, 1.0))
    more = low if effort <= 4 else nine if effort >= 9 else eight if effort == 8 else 1.0
    if kind == "lossy" and effort >= 8 and d > 0.5:
        more = WHOLE
    if grey:
        mp, small = mp * GREY, small * GREY
    if kind in TOOK:
        steps = [(TOOK[kind], mb if kind in ("pack", "unpack") else mp)]
    else:
        a, b = kind.split()
        steps = [(FIRST[a], mp), (LAST[b], (mp + small) / 2)]
    return Work(kind, sum(t[0] + t[1] * px for t, px in steps) * more, sum(t[2] * px for t, px in steps) * more, doors)


def quick(door):
    return "--force-transcode" in door


def start(doors):
    return sum(QUICK if quick(d) else BEGIN for d in doors)


class Clock:
    """works: {id of a photo: its Work}. The run tells when a photo begins and ends (all of
    it with the run's lock held). n: so many side by side; told: so many the scripts are told (pace.py)."""

    def __init__(self, works, cores, n, told=0):
        self.works, self.cores, self.n = works, cores, max(1, n)
        self.base, self.seen, self.at, self.lanes, self.done, self.total = {}, {}, {}, {}, 0.0, 0.0      # base: what was learned at another pace; seen: {kind: (seconds, expected)} at this one; at work: {id: (since, lane, seconds for the scripts it had to start, expected)}; lanes: {lane: the doors that are open there}
        self.turn(n, told, 0.0)
        self.units = {i: w.seconds(self.threads(MANY)) for i, w in works.items()}      # the bar goes by these to its end
        self.total = float(sum(self.units.values()))
        self.waiting = {}                            # {kind: (seconds of its own, shared ones)} of all that have not begun: a queue of thousands is not gone through at each photo
        for w in works.values():
            self._waits(w, 1)

    def turn(self, n, told, t):
        """Another pace, from t on: what a photo takes now has to be seen anew."""
        self.base = {k: self.base.get(k, 1.0) * self.factor(k) for k in {"begin", *(w.kind for w in self.works.values())}}
        self.n, self.told, self.since = max(1, n), max(1, told or n), t
        self.seen, self.count, self.spent = {}, 0, 0.0      # count, spent: photos for which no script had to start, and their seconds

    def _waits(self, w, sign):
        own, shared = self.waiting.get(w.kind, (0.0, 0.0))
        self.waiting[w.kind] = own + sign * w.own, shared + sign * w.shared

    def threads(self, rest):
        """So many a photo has while it is made. rest: photos that are not made yet, with itself: at
        the end of a run there are fewer side by side, and each is quicker."""
        side = min(self.n, max(1.0, rest / 2))
        return min(self.cores / side, max(4, 2 * self.cores // self.told), self.cores)      # (the middle one is the scripts' own rule: share.py)

    # -- what is learned

    def expects(self, w, rest):
        return w.seconds(self.threads(rest)) * self.base.get(w.kind, 1.0)

    def factor(self, kind, late=()):
        """How much slower than expected. How long the scripts take to start says nothing of the photos. late: [(kind, seconds, expected)] of photos that are at
        work for longer than they should be: how long they take is not known yet, but that much it is."""
        mine, every = [0.0, 0.0], [SURE, SURE]
        for k, s, e in [*((k, *x) for k, x in self.seen.items()), *late]:
            if k != "begin":
                every = [every[0] + s, every[1] + e]
            if k == kind:
                mine = [mine[0] + s, mine[1] + e]
        as_others = (every[0] / every[1]) ** (0.5 if self.n > 2 else 1)      # (side by side JPEGs get in each other's way, which says little of the TIFFs that come)
        return (mine[0] + SURE * as_others) / (mine[1] + SURE)

    def begins(self, id_, lane, t, rest):
        w, open_ = self.works[id_], self.lanes.setdefault(lane, set())
        self.at[id_] = t, lane, start(set(w.doors) - open_), self.expects(w, rest)
        open_.update(w.doors)
        self._waits(w, -1)

    def leaves(self, lane):
        """This lane takes no more photos, and its scripts end."""
        self.lanes.pop(lane, None)

    def ends(self, id_, t, made, began=False):
        """made: it became what it was to become. Else it is no work, neither done nor to do.
        began: a script was started for it."""
        since, _, opens, expected = self.at.pop(id_, (None, 0, 0, 0))
        w, u = self.works[id_], self.units[id_]
        if not made:
            self.total -= u
            return
        self.done += u
        if since is None or since < self.since:
            return
        took, opens = max(t - since, 0.01), (opens or start(w.doors[:1])) * self.base["begin"] if began else 0.0
        a, b = self.factor(w.kind) * expected, self.factor("begin") * opens      # (its seconds are shared out between the two)
        for k, part, e in ((w.kind, a, expected), ("begin", b, opens)):
            if part:
                x = self.seen.get(k, (0.0, 0.0))     # (what is long past counts less: somebody may have begun to work beside it)
                sure = GUESS if began and k == w.kind else 1.0
                self.seen[k] = x[0] * FADE + sure * took * part / (a + b), x[1] * FADE + sure * e
        if not began:                                # (with small photos the start would be most of the time)
            self.count, self.spent = self.count + 1, self.spent + took

    def idle(self, id_):
        """So many scripts stand open and have no photo, when this one begins now. Not those for
        JPEGs that are packed: they hold next to nothing."""
        at, n, mine = {x[1]: set(self.works[i].doors) for i, x in self.at.items()}, 0, set()
        for lane, open_ in self.lanes.items():
            rest = {d for d in open_ - at.get(lane, set()) if not quick(d)}
            n += len(rest)
            mine |= rest if lane not in at else set()
        return n - len(mine & set(self.works[id_].doors))

    # -- what is said

    def progress(self):
        return min(1.0, self.done / self.total) if self.total > 1e-9 else 1.0

    def left(self, t, queue, fits=None):
        """Seconds, for the photos at work and those that wait, as the lanes will take them. queue: the
        ids of the last of these, MANY at most; those before them are taken by their sum. fits: does the
        memory hold these together (ids)? None: nobody asks."""
        f, late = {k: self.factor(k) for k in self.base}, []
        begin = self.base["begin"] * f["begin"]
        for i, (since, _, opens, e) in self.at.items():
            k = self.works[i].kind
            much = (t - since) * LATE / (e * f[k] + begin * opens)
            if much > LATE:
                late.append((k, e * f[k] * much, e))
        f = {k: self.factor(k, late) for k in self.base}
        busy, now, new = [], 0.0, 0
        for i, (since, lane, opens, e) in self.at.items():
            e = e * f[self.works[i].kind] + begin * opens
            busy.append((max(e - (t - since), REST * e), lane, i))
        open_ = {k: set(v) for k, v in self.lanes.items()}
        idle = [k for k in open_ if all(k != x[1] for x in busy)]
        more = 0.0
        if len(queue) >= MANY:
            before = dict(self.waiting)
            for w in (self.works[i] for i in queue):
                before[w.kind] = before[w.kind][0] - w.own, before[w.kind][1] - w.shared
            more = sum(self.expects(Work(k, *x), MANY) * f[k] for k, x in before.items()) / self.n
        heapq.heapify(busy)
        for n, i in enumerate(queue):
            while busy and (len(busy) >= self.n or fits and not fits([x[2] for x in busy] + [i])):
                now, lane, _ = heapq.heappop(busy)
                idle.append(lane)
            if idle:
                lane = idle.pop()
            else:
                lane, new = -1 - new, new + 1
            w, there = self.works[i], open_.setdefault(lane, set())
            e = self.expects(w, len(queue) - n + len(busy)) * f[w.kind] + begin * start(set(w.doors) - there)
            there.update(w.doors)
            heapq.heappush(busy, (now + e, lane, i))
        return more + max((x[0] for x in busy), default=now)

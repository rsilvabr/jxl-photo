"""How much of the computer a conversion uses: Light, Normal, Full, or numbers of one's own.

One remembered choice, shown in Convert and in Settings; a change while a run goes on
holds for that run only. A choice is two numbers: how many photos at a time, and the
priority Windows gives their programs. The files are the same whatever is chosen.

The priority is set on the job each child lies in (engine.py: Crew), at once, for all it
has started and will start. The number changes between two photos: a lane that is one too
many ends after its photo, new ones begin when the memory holds them. A script that was
told its share of the cores is started anew with another share, never inside a photo.
"""
import ctypes
import json
import os
import threading
import time

from . import engine
from .calls import Call, is_number

PRIORITIES = {"normal": engine.NORMAL, "below": engine.LOW, "low": engine.LAST}      # as Task Manager calls them: Normal, Below normal, Low
# Measured on 25 December 2026 (32 threads, 64 GB; and on 8 of its threads), photos a minute at so many at a time:
#   45 MP master, distance 0.1, checked   2: 14    4: 22    8: 25    12: 26        (more than 14 the memory did not hold)
#   45 MP master without loss                      4: 7.5   8: 8.3   12: 8.5
#   45 MP smaller copy                             4: 15    8: 20    12: 21
#   24 MP master, distance 0.1, checked            4: 35    8: 49    16: 50        8 threads: 1: 13   2: 18   4: 23   8: 26
#   12 MP JPEG, packed                             4: 457   8: 679   16: 793   32: 797        8 threads: 1: 150   2: 227   4: 342   8: 430
MOST = 16                                            # photos at a time, unless Settings says otherwise: 32 made no more than 16
SMALL = 16_000_000                                   # pixels: a photo below that leaves most of the cores idle
LARGE = 12                                           # of larger ones: beyond that only the memory in use grows
TIMES = 4                                            # the time for one step of a photo at a lower priority: an hour, where the scripts give 15 minutes
SHARES = 0.5, 2.0                                    # of the free memory
WHICH = ("physical", "commit", "both")               # RAM; RAM and the paging file; the smaller of the two (the scripts' WORKER_MEMORY_LIMIT)
USUAL = {"how": "normal", "n": 0, "priority": "normal", "most": 0, "limit": None, "share": None, "which": None}

chosen = dict(USUAL)                                 # None: as the scripts' own settings say
said = None                                          # those, of the script that makes masters and of that for copies: ({"share", "which"}, the same); None: not known yet
photos = {"px": 0, "task": ""}                       # what the page looks at: an average photo, and what is to be made


def clean(x):
    """The choice as it was saved; what makes no sense is as nothing chosen."""
    r, x = dict(USUAL), x if isinstance(x, dict) else {}
    if x.get("how") in ("light", "normal", "full"):
        r["how"] = x["how"]
    if x.get("how") == "own" and is_number(x.get("n")) and x["n"] >= 1 and x.get("priority") in PRIORITIES:
        r.update(how="own", n=int(x["n"]), priority=x["priority"])
    if x.get("most") == "all" or is_number(x.get("most")) and x["most"] >= 1:
        r["most"] = x["most"] if x["most"] == "all" else int(x["most"])
    if isinstance(x.get("limit"), bool):
        r["limit"] = x["limit"]
    if is_number(x.get("share")) and SHARES[0] <= x["share"] <= SHARES[1]:
        r["share"] = round(float(x["share"]), 2)
    if x.get("which") in WHICH:
        r["which"] = x["which"]
    return r


def use(settings):
    chosen.clear()
    chosen.update(clean(settings))


def heard(about):
    """What the scripts say about the memory (probe.py: about)."""
    global said
    m = about.get("memory")
    if m:
        said = tuple({"share": s, "which": w if w in WHICH else "both"} for s, w in (m["masters"], m["copies"]))


# --- the numbers ---------------------------------------------------------------------------

def cores():
    return os.cpu_count() or 1


def most():
    """The end of the number: 16, all cores, or one of one's own; never more than there are cores."""
    m = chosen["most"] or MOST
    return max(1, min(cores(), cores() if m == "all" else m))


def numbers(px=0, task=""):
    """{choice: (photos at a time, priority)} for photos of so many pixels."""
    from . import convert
    n, top = cores(), most()
    usual = chosen["limit"] is None and not chosen["share"]
    normal = min(top, convert.lanes_default() if usual else convert.lanes_default(room))
    small = 0 < px < SMALL or task in ("pack", "jpeg")      # (a JPEG is packed on one core)
    large = min((n + 1) // 2, max(LARGE, n * 3 // 8))
    return {"light": (min(normal, 2, max(1, n // 8)), "low"), "normal": (normal, "normal"),
            "full": (max(normal, min(top, n if small else large)), "normal")}


def called(n, priority, three, first="normal"):
    """The choice that has these numbers, "own" when none has."""
    return next((k for k in dict.fromkeys((first, "normal", "light", "full")) if three.get(k) == (n, priority)), "own")


def now(three=None):
    """{"how", "n", "priority"} for the photos in question."""
    three = three or numbers(**photos)
    if chosen["how"] != "own":
        return dict(zip(("n", "priority"), three[chosen["how"]]), how=chosen["how"])
    n = min(most(), chosen["n"])
    return {"how": called(n, chosen["priority"], three), "n": n, "priority": chosen["priority"]}


def priority():
    """What was chosen, for Sync: there it is all that holds of the choice."""
    return chosen["priority"] if chosen["how"] == "own" else "low" if chosen["how"] == "light" else "normal"


def step(was, b, three):
    """The choice after a press: one of the three by its name, or another number or priority."""
    if b.get("how") in three:
        return dict(zip(("n", "priority"), three[b["how"]]), how=b["how"])
    n = min(most(), max(1, int(b["n"]))) if is_number(b.get("n")) else was["n"]
    p = b["priority"] if b.get("priority") in PRIORITIES else was["priority"]
    return {"how": called(n, p, three, was["how"]), "n": n, "priority": p}


def told(n, priority):
    """How many the scripts are told that work side by side (share.py). Twice the cores
    are shared out among them; at a low priority half of the cores."""
    return 4 * n if priority == "low" else n


# --- the memory ------------------------------------------------------------------------------

def room(free):
    """Of the free memory, what may be used by what was chosen here."""
    return 1 << 60 if chosen["limit"] is False else free * (chosen["share"] or 1)


def _share():
    """The share that was chosen here, for masters and copies alike; None: each script's own.
    "Limit" alone, where one of them does not, is with a share too."""
    if chosen["share"] or not chosen["limit"]:
        return chosen["share"]
    return said and next((s["share"] for s in said if s["share"]), 1.0) or 1.0


def asks():
    """What the question to the scripts says besides (probe.py: lanes); None: it is not asked."""
    if chosen["limit"] is False:
        return None
    return {k: v for k, v in (("share", _share()), ("which", chosen["which"])) if v}


def memory():
    """As the page shows it; None: not known yet. copies: what holds for them, as long as it
    is not the same as for masters."""
    def holds(s):
        share = 0 if chosen["limit"] is False else _share() or s["share"]
        return {"share": share, "which": chosen["which"] or s["which"]} if share else {"share": 0, "which": ""}
    masters, copies = map(holds, said) if said else [holds({"share": None, "which": None})] * 2
    shown = chosen["share"] or (said and (said[0]["share"] or next((s["share"] for s in said if s["share"]), None)))
    known = said or chosen["limit"] is not None or chosen["share"]
    return {"limit": masters["share"] > 0 if known else None, "share": masters["share"] or shown or None, "which": chosen["which"] or (said and said[0]["which"]),
            "copies": copies if copies != masters else None}


def set_memory(b):
    """What is chosen holds for masters and copies. Only where both scripts have that very
    value by themselves it is theirs from then on, also when they change."""
    both = lambda f, v: bool(said) and all(f(s) == v for s in said)
    if isinstance(b.get("limit"), bool):
        theirs = both(lambda s: s["share"] > 0, b["limit"])
        chosen["limit"] = None if theirs else b["limit"]
        if theirs and not b["limit"]:
            chosen["share"] = None
    if is_number(b.get("share")):
        v = round(min(SHARES[1], max(SHARES[0], float(b["share"]))), 2)
        chosen["share"] = None if both(lambda s: s["share"], v) else v
    if b.get("which") in WHICH:
        chosen["which"] = None if both(lambda s: s["which"], b["which"]) else b["which"]


class _Counters(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_uint32), ("faults", ctypes.c_uint32), ("peak", ctypes.c_size_t), ("working", ctypes.c_size_t), ("a", ctypes.c_size_t * 4),
                ("pagefile", ctypes.c_size_t), ("peak_pagefile", ctypes.c_size_t), ("private", ctypes.c_size_t)]


def held(pids):
    """The memory these processes have now: [of RAM and paging file, of RAM]. A run that
    is under way must not be counted against itself."""
    r = [0, 0]
    if os.name == "nt":
        k = ctypes.WinDLL("kernel32")
        k.OpenProcess.restype = ctypes.c_void_p
        for pid in pids:
            h = ctypes.c_void_p(k.OpenProcess(0x1000, False, pid))       # PROCESS_QUERY_LIMITED_INFORMATION
            if h:
                c = _Counters(cb=ctypes.sizeof(_Counters))
                if k.K32GetProcessMemoryInfo(h, ctypes.byref(c), c.cb):
                    r = [r[0] + c.private, r[1] + c.working]
                k.CloseHandle(h)
    return r


# --- a plan ---------------------------------------------------------------------------------------

def take(plan, opts):
    """The choice for this plan. A number the page names itself wins."""
    sizes = [i.w * i.h for i, _, _ in plan.todo if i.w]
    photos.update(px=sum(sizes) // len(sizes) if sizes else 0, task=plan.task)
    three = numbers(**photos)
    plan.pace = step(now(three), {"n": opts["lanes"]}, three) if (opts or {}).get("lanes") else now(three)
    plan.opts["lanes"] = plan.pace["n"]
    # What the press is for (convert.py: sign): the choice, and not the number that follows from the memory of this instant.
    plan.paced = plan.pace["how"] if plan.pace["how"] != "own" and not (opts or {}).get("lanes") else [plan.pace["n"], plan.pace["priority"]]


# --- a run ------------------------------------------------------------------------------------------

class Serves(dict):
    """The script processes of one lane. many: how many they are told that work side by
    side. slow: they run at a lower priority, and are given more time for a step. began: one
    of them was started for the photo at work."""
    many, slow, began = 1, False, False

    def share(self, many, slow=False):
        """Between two photos: with another number the encoder is started anew (the others
        have no such rule), with another time all of them."""
        if (many, slow) != (self.many, self.slow):
            for k in [k for k in self if slow != self.slow or k[0] == engine.ENCODER]:
                self.pop(k).close()
            self.many, self.slow = many, slow


class Paced:
    """The part of a run (convert.py: Run) that says how many photos are made side by
    side. It has the run's lock (cond), its queue and its photos at work (active)."""

    def begin_pace(self, plan, fit, space):
        """fit: how many the memory holds of so many (convert.py: lanes_that_fit). space: how
        many the folder for passing files has room for, and its drive (convert.py: lanes_with_room)."""
        self.fit, self.space, plan.held = fit, space, None
        self.why, self.drive, self.killed, self.cut = "", "", False, []      # why there are fewer; ended at once: those that were at work then
        self.use = dict(getattr(plan, "pace", None) or {"how": "own", "n": plan.opts["lanes"], "priority": "normal"})
        px = [i.w * i.h for i, _, _ in plan.todo if i.w]
        self.three = numbers(sum(px) // len(px) if px else 0, plan.task)
        self.crew = engine.Crew(PRIORITIES[self.use["priority"]])
        self.asked = min(self.use["n"], max(1, self.total))
        self.n = fit(self.asked)                     # how many there are to be
        self.lanes, self.left, self.taking = [], 0, 0      # all that ever began; those that have not ended; those that take photos
        self.pressed = self.turned = self.asking = False
        self.press, self.presses = threading.Lock(), 0
        self.steady = None                           # since when the new pace holds
        self.held = getattr(plan, "settings", None)  # the user's settings of the scripts, as they stood at the press (safe.py)
        self.patient, self.pen = "", threading.Lock()      # patience(): the text of the file, "" not asked yet, None: there is none
        self.since, self.speeds = {}, []             # when each photo at work began; (work, seconds) of those made at the new pace

    # (these five with the lock held)

    def more_lanes(self):
        for _ in range(max(min(self.n - self.taking, len(self.queue)), not self.lanes)):      # (one at least at the start: the last one ends the run, also one with nothing to make)
            t = threading.Thread(target=self._lane, args=(len(self.lanes),), daemon=True)
            try:
                t.start()                            # (it waits for the lock before it does anything)
            except RuntimeError:                     # Windows gives no other thread: one that never began would never end
                if not self.lanes:
                    raise
                break
            self.taking, self.left = self.taking + 1, self.left + 1
            self.lanes.append(t)

    def goes_on(self):
        """Is there another photo for this lane? It is one less when not."""
        while self.state == "paused" and self.taking <= self.n:
            self.cond.wait()
        if self.state == "stopping" or not self.queue or self.taking > self.n:
            self.taking -= 1
            self.settle()
            return False
        return True

    def begins(self, it):
        self.active[it.id], self.since[it.id] = it, time.monotonic()
        return told(self.n, self.use["priority"]), self.use["priority"] != "normal"

    def settings(self, slow):
        """The file of settings for a script of this run: those of the press, whenever it starts."""
        f = self.patience(slow)
        if f or self.held is None:
            return f
        f = self.tmp / "settings of the press.json"
        with self.pen:
            if not f.is_file():
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(self.held)
        return str(f)

    def patience(self, slow):
        """The file of settings for a script that runs at a lower priority. The scripts end a
        step after 15 minutes, for a program that hangs; one that hardly gets a turn beside
        somebody's game does not hang. None: the settings as they are."""
        if not slow:
            return None
        f = self.tmp / "settings.json"
        with self.pen:
            try:
                if self.patient == "":
                    self.patient = None
                    said = engine.probe.ask(op="patience", times=TIMES, **({} if self.held is None else {"held": self.held.decode("utf-8-sig")}))["settings"]
                    self.patient = said and json.dumps(said, ensure_ascii=False)
                if self.patient and not f.is_file():       # (written again when somebody took it away: without it the user's own settings would be lost)
                    f.parent.mkdir(parents=True, exist_ok=True)
                    f.write_text(self.patient, "utf-8")
            except (RuntimeError, OSError, ValueError, KeyError):
                return None
            return str(f) if self.patient else None

    def ends(self, it, work, began=False):
        """began: a script was started for it. That takes seconds and comes once: with small
        photos it would be most of the time, so such a photo says nothing of the pace."""
        t = self.since.pop(it.id, None)
        if self.active.pop(it.id, None) and not began and self.steady is not None and t and t >= self.steady and it.id in self.outputs:
            self.speeds = self.speeds[-39:] + [(work, max(time.monotonic() - t, 0.01))]

    def settle(self):
        """From when on the new pace holds: nobody is asked any more, and no lane is one too many."""
        if self.pressed and self.steady is None and not self.asking and self.taking <= self.n:
            self.steady = time.monotonic()
            self.turned = self.turned and (not self.queue or self.state == "stopping")      # (there the priority is all there is to say)

    def change(self, b):
        """A press while it runs. The priority holds at once; the number from the next photos on."""
        with self.press:                             # (two presses: the later one is the one that holds)
            with self.cond:
                if self.state == "done":
                    return
                was, self.use = self.use, step(self.use, b, self.three)
                if (was["n"], was["priority"]) == (self.use["n"], self.use["priority"]):
                    return
                n = self.use["n"]
                self.turned = self.turned or was["priority"] != self.use["priority"]
                self.pressed, self.steady, self.speeds = True, None, []
                if n != was["n"] and self.state != "stopping":
                    self.presses += 1
                    self.asked, self.why = min(n, max(1, len(self.active) + len(self.queue))), ""
                    self.asking = self.asked > self.n and bool(self.queue)
                    if self.asking:
                        threading.Thread(target=self._more, args=(self.presses, self.asked), daemon=True).start()
                    else:
                        self.n = min(self.n, n)
                    self.cond.notify_all()           # one that waits in a pause may be one too many
                self.settle()
            if was["priority"] != self.use["priority"]:
                self.crew.turn(PRIORITIES[self.use["priority"]])
        self._tell()

    def _more(self, press, n):
        """How many the memory holds takes a moment to ask, and how many the drive for passing
        files. A photo that finds no room there fails after minutes of work."""
        self.plan.held = held(self.crew.pids())
        fit, why = self.fit(n), ""
        room, drive = self.space(n)
        if room < fit:
            fit, why = room, "room"
        with self.cond:
            if press != self.presses:
                return                               # pressed again since
            self.asking = False
            if self.state in ("running", "paused"):
                self.n, self.why, self.drive = max(self.n, fit), why, drive
                self.more_lanes()
            self.settle()
        self._tell()

    def paced(self):
        """For the page: what is chosen, what is true now, and which sentence says so."""
        n, at = self.use["n"], len(self.active)
        phase = "stopping" if self.state == "stopping" else "" if not self.pressed and self.n >= self.asked else "few" if not self.pressed else \
            "last" if not self.queue else "more" if self.asking else "ending" if at > self.n else "few" if self.n < self.asked else "steady"
        return {**self.use, "three": self.three, "most": max(most(), n), "now": self.n, "at": at, "phase": phase, "why": self.why, "drive": self.drive, "turned": self.turned, "pressed": self.pressed,
                "measuring": self.pressed and self.state != "done" and len(self.speeds) < (2 if self.n < 3 else 3)}

    def ahead(self):
        """(seconds left, photos a minute) by the photos made at the new pace alone."""
        work, spent, t = sum(w for w, _ in self.speeds), sum(s for _, s in self.speeds), time.monotonic()
        speed, lanes = work / spent, max(1, min(self.n, len(self.active) + len(self.queue)))
        here = sum(min(0.95 * self._work(i), speed * (t - self.since.get(i.id, t))) for i in self.active.values())
        return max(1.0, (self.work_total - self.work_done - here) / speed / lanes), lanes * 60 * len(self.speeds) / spent


# --- what the page asks of it (server.py) -------------------------------------------------------

def public():
    three = numbers(**photos)
    return {**now(three), "three": three, "most": most(), "most_is": chosen["most"], "usual": min(MOST, cores()), "cores": cores(), "memory": memory()}


def call_computer(app, b):
    """The remembered choice, or one of the numbers behind it, is another one."""
    if any(k in b for k in ("how", "n", "priority")):
        chosen.update(step(now(), b, numbers(**photos)))
        if chosen["how"] != "own":                   # (its numbers follow from the photos, each time anew)
            chosen.update(n=0, priority="normal")
    if b.get("most") == "all" or is_number(b.get("most")):
        m = b["most"]
        chosen["most"] = "all" if m == "all" else 0 if int(m) == min(MOST, cores()) else min(cores(), max(1, int(m)))
    set_memory(b)
    app.settings["computer"] = dict(chosen)
    app.save_settings()
    return public()


CALLS = (Call("computer", call_computer),)

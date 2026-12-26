"""The lines of a preset's folder list, one object for each: which one it is,
and what is known of it. Nothing here starts anything or counts a photo.

A line is known by its key: its folder, its destination, its mode, the marker
and the two folder names, as the wizard's own reader gives them. Not by its
number (the list may change) and not by its size or sharpening (it stays the
same line with another one).

Its state is {"s": one of the words below, and the numbers that belong to it}:

    never     not looked at yet (new: it came into the list after the last look)
    changed   its settings are others than when it was looked at
    stale     seen before the last run
    unknown   the step came to an end and said nothing of it
    lost      the list changed under the step: nobody can say which result is its
    todo, none, empty       a look: photos to make, nothing new, no photo in it
    made                    a run: photos made, nothing wrong
    look      gone through, and something in it needs a look
    gone      the folder was not there
    word      refused, ended by a safety check, killed, failed (w: the toolkit's word)
    stopped   stopped in the middle
    idle      the user's own program found no photo for the step
    off       switched off: the step does not touch it
    notbegun  the step ended before it, or never began
    menu      a preset the window never starts
    wait, later, check, work, through       in a step that is going on

Where nothing is known there is a word for that. A line is only "made" or
"none" when the toolkit's own summary says so of this very folder.
"""
import os
import re

from .summary import COLUMNS, QUIET

LAST = ("todo", "none", "empty", "made", "look", "gone", "word", "stopped", "unknown", "lost", "idle")      # what is kept of a line


def norm(p):
    return os.path.normcase(os.path.normpath(p)) if p else ""


def key(r):
    name = lambda k: str(r.get(k) or "").lower()
    return "|".join((norm(r["src"]), norm(r.get("dst") or ""), str(r.get("mode")), name("marker"), name("from"), name("to")))


def keys(rows):
    """The key of every row. The same one twice (the wizard refuses such a list) gets a number."""
    seen, out = {}, []
    for r in rows:
        k = key(r)
        seen[k] = seen.get(k, 0) + 1
        out.append(k if seen[k] == 1 else f"{k}#{seen[k]}")
    return out


def pair(said, rows, run=None):
    """{number in the list: what a summary says of it}: by the folder it names.
    The number only tells two lines of one folder apart, and only when the
    summary is of this very list. (One that names no folder at all goes by its
    numbers, if there are as many.) run: the numbers of the lines that were on,
    when some were off; the summary has the numbers of the whole list."""
    said = [x for x in said if isinstance(x, dict) and type(x.get("n")) is int]
    all_ = len(said) == len(rows) if run is None else sorted(x["n"] for x in said) == sorted(run)
    if not any(x.get("src") for x in said):
        return {x["n"]: x for x in said if all_ and 0 < x["n"] <= len(rows)}
    at, named = {}, {}
    for i, r in enumerate(rows, 1):
        at.setdefault(norm(r["src"]), []).append(i)
    for x in said:
        named.setdefault(norm(x.get("src")), []).append(x)
    same = all_ and all(x["n"] in at.get(norm(x.get("src")), ()) for x in said)
    out = {}
    for src, xs in named.items():
        if len(xs) == len(at.get(src, ())) == 1:
            out[at[src][0]] = xs[0]
        elif same:
            out.update({x["n"]: x for x in xs})
    return out


def find(rows, i, n, text):
    """The number of the line the wizard has just begun ("[i/n] 7 | D:\\2024 -> ...",
    a long folder without its middle); 0 when that can't be told."""
    src = re.split(r" ?(?:→|->)", text, maxsplit=1)[0].strip().lower()
    a, cut, b = src.partition("...")

    def fits(r):
        p = r["src"].lower()
        return p == src or bool(cut) and len(p) >= len(a) + len(b) and p.startswith(a) and p.endswith(b)
    if n == len(rows) and 0 < i <= n and fits(rows[i - 1]):
        return i
    some = [k for k, r in enumerate(rows, 1) if fits(r)]
    return some[0] if len(some) == 1 else 0


def state(x, items=(), ran=True):
    """What a row of the toolkit's summary means. items: the photos it names in that row."""
    s = x.get("state") or ""
    known = all(type(x.get(c)) is int for c in COLUMNS)
    n = {"todo": x["todo"], "over": x["over"], "same": x["same"], "need": max(x["err"], x["corrupt"])} if known else {}
    if s == "source not found":
        return {"s": "gone"}
    if s == "not started":
        return {"s": "notbegun"}
    if s == "interrupted" or s == "cancelled" and known:
        return {"s": "stopped", **n}
    if s in ("ok", "failed") and known:
        n["need"] = max(n["need"], len({i.get("file") for i in items if i.get("class") not in QUIET}))
        if n["need"] or s == "failed":
            return {"s": "look", **n}
        if not any(n.values()):
            return {"s": "empty"}
        return {"s": ("made" if ran else "todo") if n["todo"] or n["over"] else "none", **n}
    return {"s": "word", "w": s, **n} if s and s != "ok" else {"s": "unknown"}


PHOTO = (".jxl", ".jpg", ".jpeg", ".png", ".tif", ".tiff")


def heads(presets):
    """The units of all lists by folder, only to be shown so: [{src, name, at,
    lines: [[preset, unit], ...]}]. presets: [{name, units: {unit: its folder}}].
    A unit falls under the shortest folder of all the lists that holds it. A
    whole drive takes no others in; the network is not asked whether two ways of
    writing are one place. [] when no folder holds units of two presets: then
    this view says nothing the cards don't."""
    root = lambda p: os.path.splitdrive(p)[1] in ("", os.sep)
    lone = lambda p: os.path.splitext(p)[1].lower() in PHOTO              # one photo as a line
    all_ = [(p["name"], u, src) for p in presets for u, src in p["units"].items()]
    tops = {norm(s) for _, _, s in all_ if s and not lone(s) and not root(norm(s))}
    out = {}
    for name, k, src in all_:
        at = [norm(src)]
        while not root(at[-1]) and os.path.dirname(at[-1]) != at[-1]:
            at.append(os.path.dirname(at[-1]))
        up = next((n for n in range(len(at) - 1, -1, -1) if at[n] in tops), 1 if lone(src) and len(at) > 1 else 0)
        # As it is written in the list, and not as it is compared.
        shown = os.path.normpath(src) if src else ""
        for _ in range(up):
            shown = os.path.dirname(shown)
        h = out.setdefault(at[up], {"src": shown, "name": os.path.basename(shown) or shown, "at": os.path.dirname(shown) if os.path.basename(shown) else "", "lines": []})
        h["lines"].append([name, k])
    if not any(len({n for n, _ in h["lines"]}) > 1 for h in out.values()):
        return []
    return [out[k] for k in sorted(out, key=lambda k: (root(k), k))]


def _inside(a, b):
    return a == b or a.startswith(b.rstrip("\\/") + os.sep)


def _in_export(path, marker, name):
    """Is this path in the folder of that name in an export folder? None: it is
    not in one, or is the export folder itself."""
    parts = path.split(os.sep)
    after = [b for a, b in zip(parts, parts[1:]) if a == marker]
    return name in after if after else None


def _one(q):
    """The one file, without its ending, that a line of a single photo makes; ""
    where that can't be told: a TIFF may have several pages."""
    src, dst = norm(q["src"]), norm(q.get("dst") or "")
    stem, end = os.path.splitext(os.path.basename(src))
    return os.path.join(dst, stem) if dst and q["mode"] == 2 and end in (".jxl", ".jpg", ".jpeg", ".png") else ""


def feeds_into(q, r):
    """Does what this line of an earlier step makes go into this one? None:
    some of it may. One of them may lie inside the other: events in one list,
    years in the other."""
    a, b, name = norm(q["src"]), norm(r["src"]), lambda x, k: norm(x.get(k) or "")
    if q["mode"] == r["mode"] == 7:
        if name(q, "to") != name(r, "from") or name(q, "marker") != name(r, "marker"):
            return False
        return True if _inside(a, b) else None if _inside(b, a) else False
    if q["mode"] == 7:                               # r reads a folder and all below it
        if _inside(a, b):
            return True
        return None if _inside(b, a) and _in_export(b, name(q, "marker"), name(q, "to")) is not False else False
    a = name(q, "dst")
    if not a or not b:
        return False
    if r["mode"] == 7:
        return bool(_inside(a, b) and _in_export(a, name(r, "marker"), name(r, "from")))
    if _inside(a, b):
        return True
    if not _inside(b, a):
        return False
    if _one(q):
        return b.endswith(PHOTO) and _one(q) == os.path.splitext(b)[0]
    (d, f), (_, g) = os.path.split(b), os.path.split(norm(q["src"]))            # a list with a row for each photo
    return True if d == a and os.path.splitext(f)[0] == os.path.splitext(g)[0] else None


def feeds(before, rows):
    """{line: [lines of an earlier preset that make what it reads]}, by their
    places in the lists: feeds_into() of each pair, but quick for long lists."""
    def up(p):
        while True:
            yield p
            d = os.path.dirname(p)
            if d == p or not d:
                return
            p = d
    at, under, out = {}, {}, {}
    for j, q in enumerate(before):
        a = _one(q) or norm(q["src"] if q["mode"] == 7 else q.get("dst") or "")
        if a:
            at.setdefault(a, []).append(j)
            for d in up(a):
                under.setdefault(d, []).append(j)
    for i, r in enumerate(rows):
        b = norm(r["src"])
        got = [j for j in under.get(b, []) + [j for d in [os.path.splitext(b)[0], *list(up(b))[1:]] if d != b for j in at.get(d, ())] if feeds_into(before[j], r) is not False]
        if got:
            out[i] = got
    return out


def chain(presets):
    """{preset: [those whose results it reads]}; not those that can't be used
    here, or it would wait for them for ever. Of two that would read each other
    only what is certain counts."""
    fits = lambda q, p: q is not p and not q["why"] and q["rows"] and p["rows"] and (not q.get("dest") or not p.get("origin") or q["dest"] == p["origin"])
    # (in mode 7 without a folder name the results are told by a mark inside them: nobody can say it from here)
    made = {q["name"]: [r for r in q["rows"] if r["mode"] != 7 or r.get("to")] for q in presets}
    found = {(q["name"], p["name"]): feeds(made[q["name"]], p["rows"]) for p in presets for q in presets if fits(q, p)}
    rows = {p["name"]: p["rows"] for p in presets}
    sure = lambda q, p: any(feeds_into(made[q][j], rows[p][i]) for i, js in found[q, p].items() for j in js)
    return {p["name"]: [q["name"] for q in presets if found.get((q["name"], p["name"])) and (not found.get((p["name"], q["name"])) or sure(q["name"], p["name"]))] for p in presets}


# --- which lines must keep their order -------------------------------------------------------------
#
# Two lines of two steps may change places only when neither reads what the other
# makes, and both can never write one file. Where each reads and writes the scripts
# themselves have said (reach.py): regions, whose words are explained there. What
# nobody could be asked, or what can't be told from the answers, counts as a tie.

READS, PLACE, UNKNOWN, THROUGH = "reads", "place", "unknown", "through"


def _page_of(a, b):
    """Is one of two files the other, or a page of it (photo_page2)?"""
    return a == b or a.startswith(b + "_") or b.startswith(a + "_")


def _in_named(folder, g, marks):
    """May something below this folder, which lies in g's, lie in the region g, which has
    a name? The first export folder on the way decides; None: there is none on it."""
    top, name, marker, _ = g
    way, is_export = folder[len(top.rstrip(os.sep)):].strip(os.sep).split(os.sep), marks.get(marker, ())
    at = next((i for i, x in enumerate(way) if x in is_export), None)
    return None if at is None else at == len(way) - 1 or way[at + 1] == name


def _meet(g, h, marks):
    """May one file lie in both of these regions?"""
    (a, name, marker, stem), (b, other, mark, end) = g, h
    if name and other:
        if marker != mark:                           # what one takes for an export folder the other may pass by
            return _near(a, b)
        if a == b or not _near(a, b):
            return a == b and name == other
        some = _in_named(b, g, marks) if _inside(b, a) else _in_named(a, h, marks)
        return name == other if some is None else some
    if name or other:
        (folder, *_, file), named = (h, g) if name else (g, h)
        return _in_named(folder, named, marks) is not False if _inside(folder, named[0]) else not file and _inside(named[0], folder)
    if stem and end:
        return a == b and _page_of(stem, end)
    return _inside(a, b) if stem else _inside(b, a) if end else _near(a, b)


def _near(a, b):
    return _inside(a, b) or _inside(b, a)


def tied(q, r, feeds_=True, back=True, place=True, marks=None):
    """Why these two lines must keep their order; "" when they need not. q, r: where
    they read and write (reach.py). feeds_, back: may the photos of one be read by the
    other at all, by their kind; place: may the results of both have one name."""
    if q is None or r is None:
        return UNKNOWN
    some = lambda xs, ys: any(_meet(g, h, marks or {}) for g in xs for h in ys)
    if feeds_ and some(q["out"], r["in"]) or back and some(r["out"], q["in"]):
        return READS
    return PLACE if place and some(q["out"], r["out"]) else ""


def ties(p, q):
    """{(line of p, line of q): why}, by their places in the lists, of two presets: the
    pairs that must keep their order; None: nobody can say, for one of them could not
    be asked or has no line now. Quick for long lists: only lines whose folders lie in
    each other are asked, and of single photos only those whose names may be one."""
    if not p["rows"] or not q["rows"] or any(len(x.get("reach") or ()) != len(x["rows"]) for x in (p, q)):
        return None
    kind = lambda a, b: not p.get(a) or not q.get(b) or p[a] == q[b]
    may, marks = (kind("dest", "origin"), kind("origin", "dest"), kind("dest", "dest")), {k: set(v) for x in (p, q) for k, v in (x.get("marks") or {}).items()}
    if not any(may):
        return {}
    files, at, under, bare, out = {}, {}, {}, set(), {}

    def up(d):
        while d:
            yield d
            e = os.path.dirname(d)
            if e == d:
                return
            d = e
    file = lambda g: (g[0], g[3].split("_")[0])      # two names that may be one begin with the same word
    for j, r in enumerate(q["reach"]):
        if r is None:
            bare.add(j)
            continue
        for g in map(tuple, (*r["in"], *r["out"])):
            if g[3]:
                files.setdefault(file(g), set()).add(j)
            else:
                at.setdefault(g[0], set()).add(j)
            for d in up(g[0]):
                under.setdefault(d, set()).add(j)
    for i, r in enumerate(p["reach"]):
        near = set(range(len(q["reach"]))) if r is None else set(bare)
        for g in {tuple(g) for g in (*r["in"], *r["out"])} if r else ():
            near |= files.get(file(g), set()) if g[3] else under.get(g[0], set())
            for d in up(g[0]):
                near |= at.get(d, set())
        for j in near:
            why = tied(r, q["reach"][j], *may, marks)
            if why:
                out[i, j] = why
    return out


def timed(ps, ties_):
    """[(a step, {(step, line)} that make what a line of it reads, {(step, line)} that
    write where that line writes)]. Such a line goes by the dates: it replaces what
    another step has put there when its own photo is newer. So what makes the one and
    what makes the other keep their order too, though neither needs the other
    (THROUGH). ps: the steps; ties_: {(step, step): ties()}."""
    kind, out = lambda a, b: not a or not b or a == b, {}
    for n, z in enumerate(ps):
        by = {}
        for q in ps[:n] + ps[n + 1:]:
            some = ties_.get((q["name"], z["name"])) or {(j, i): w for (i, j), w in (ties_.get((z["name"], q["name"])) or {}).items()}
            may, marks = (kind(q.get("dest"), z.get("origin")), kind(q.get("dest"), z.get("dest"))), {k: set(v) for x in (q, z) for k, v in (x.get("marks") or {}).items()}
            for i, k in some:
                a, b = q["reach"][i], z["reach"][k]
                meet = lambda which: a is None or b is None or any(_meet(g, h, marks) for g in a["out"] for h in b[which])
                feeds_, there = by.setdefault(k, (set(), set()))
                if may[0] and meet("in"):
                    feeds_.add((q["name"], i))
                if may[1] and meet("out"):
                    there.add((q["name"], i))
        for a, b in by.values():
            if a and b:
                out[z["name"], frozenset(a), frozenset(b)] = 1               # (many lines of a list say the same)
    return list(out)

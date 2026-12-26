"""Which of the photos that are open were made from another one of them: what a mode
brought into the folder is no photo to convert once more. Convert leaves them out by
itself and says so; Photos shows them all.

It takes the file's own word, and that the photo it was made from is open here (table: tests/test_gui_results.py):
- a TIFF whose mark names a JXL that is open, wherever the TIFF lies (probe.py: came_from),
  or that lies where a mode puts what comes back. But somebody may have edited it since, and
  that is what one brings it back for; or its JXL is another one by now, or damaged. So it is
  left out only when its pixels and its JXL's bytes are proven to be those of that day
  (probe.py: came_back). They are read whole for it, behind the page and once (waiting, prove);
- the same of a JPEG that was taken out of its JXL: only when it is the very one that went in,
  by the line in checksums.md5 (probe.py: packed);
- no copy when its picture was taken at another moment than the photo's: two photos of one
  number (probe.py: others);
- a copy that says it is one, with a photo of its name in a folder that belongs to its own (homes);
- an original the scripts copied beside its JXL, by their own note there (beside.py), when its photo is open;
- else the place and the file's word:
- it lies in one of the folders the modes make, by the names the scripts give them now,
  and the photo it would have been made from is in the very place that mode takes it
  from (where.py: made). Or it lies beside a photo of its name and says it is a copy;
- and the file says it (Item.says: read with its other facts). A TIFF: the mark the
  decoder leaves in what it writes. A JPEG: the mark of a copy; one that was taken out
  of a JXL is the camera's own file and has no mark, there the JXL has to hold a JPEG.
  A JXL: that it holds the JPEG or was made from a JPEG or a PNG, that the recompressor
  made it, or that it is a copy.
In doubt it is a photo. Above all a JXL: it may be the only master there is. One made from
a TIFF that is here is never called made here; beside TIFFs JXLs are not chosen anyway. And two
files are never left out because of each other: what one was made from stays, or that one's photo.

Never: a photo that was picked by itself, and what lies in a folder that was opened
itself.
"""
import functools
import os
import re
import time

from . import ways
from .calls import Problem

KINDS = ("tiff", "jpeg", "png", "jxl")
END = 256 << 10
LOOK = 20                                            # seconds the look of a routine reads TIFFs that came back
PAGE = re.compile(r"(_page\d+)?(_thumbnail)?$")       # how the JXLs of a TIFF of several pages end: the TIFF has the name without it
stem = lambda i: os.path.splitext(i.name)[0].lower()
norm = lambda p: os.path.normcase(p).rstrip("\\/")
beside = lambda i: (os.path.dirname(i.path).lower(), stem(i))


def alike(items):
    """{the name without its ending: the photos that have it}, where there are several."""
    by = {}
    for i in items:
        by.setdefault(stem(i), []).append(i)
    return {k: l for k, l in by.items() if len(l) > 1}


def in_folders(app, col):
    """{photo's id: [(the folder of a mode it lies in, the id of the photo it could be made
    from, could that one be made from this one just as well?)]}: by the places alone. {}
    when nobody can say."""
    picked, tops = {os.path.normcase(p) for p in col.picked}, {}
    for top, l in ways.roots(col):
        tops.update((i.id, norm(top)) for i in l)
    at, dirs = {}, {}                                # (folder, name, kind) -> the photo; (folder, kind) -> the folder as it is spelled
    for k, l in alike(col.items).items():
        if len({os.path.dirname(i.path) for i in l}) > 1:
            for i in l:
                d = os.path.dirname(i.path)
                at[norm(d), k, i.kind] = i
                dirs[norm(d), i.kind] = d
    if not dirs:
        return {}
    try:
        said = app.ways.made([[d, kind] for (_, kind), d in dirs.items()], col)
    except (Problem, KeyError):
        return {}
    into, goes = {}, set()                           # (folder, kind of a file in it) -> [(the folder of its photo, its kind, the folder of the mode)]
    for (d, kind), l in zip(dirs, said):
        for to, folder, mode in l:
            into.setdefault((norm(folder), to), []).append((d, kind, mode))
            goes.add((d, kind, norm(folder), to))
    out = {}
    for (d, k, kind), i in at.items():
        if os.path.normcase(i.path) in picked:
            continue
        for od, okind, folder in into.get((d, kind), ()):
            o = at.get((od, k, okind))
            if o is not None and o is not i and norm(folder).startswith(tops[i.id] + os.sep):
                name = i.path.split(os.sep)[folder.rstrip("\\/").count(os.sep)]       # (as it is spelled there)
                out.setdefault(i.id, []).append((name, o.id, (d, kind, od, okind) in goes))
    return out


def to_name(col, items):
    """[(TIFF, the JXLs it may have come from)], of those that say that they were made from a JXL
    and that nobody has asked yet which one."""
    some = [i for i in items if i.kind == "tiff" and "jxl" in (i.says or ()) and i.named is None]
    by = _jxls(col) if some else {}
    for i in some:
        if stem(i) not in by:
            i.named = ""
    return [(i, by[stem(i)]) for i in some if i.named is None]


def _jxls(col):
    """{the name a TIFF made of them would have: [JXLs]}"""
    by = {}
    for i in col.items:
        if i.kind == "jxl":
            for k in {stem(i), PAGE.sub("", stem(i))}:
                by.setdefault(k, []).append(i)
    return by


def name(pairs, ask):
    """Ask the scripts' marks which of the JXLs each of these TIFFs names (probe.py: came_from)."""
    for (i, _), f in zip(pairs, ask(op="named", files=[[i.path, [j.path for j in l]] for i, l in pairs])["named"] if pairs else ()):
        i.named = os.path.normcase(f) if f else ""


@functools.lru_cache(8192)
def homes(c):
    """{a folder of photos: the folder of results (c, or one above it)}: where the photo of a copy
    in the folder c may lie, by the paths alone (all as norm gives them). Below the folder of
    results the folders are those of the photos, and it lies inside of the folder these count
    from, or beside it with the name this window gives it ("Trip - sRGB copies"). Two trips side by
    side with the same numbers are no such pair."""
    from . import convert
    c, out = c.split(os.sep), {}
    for n in range(len(c), 0, -1):
        r, tail = c[:n], c[n:]
        above = [r[:k] for k in range(n - 1, 0, -1)] + [[*r[:-1], r[-1][:-len(e)]] for e in (f" - {convert.FOLDERS[k]}".lower() for k in ways.COPIES) if n > 1 and r[-1].endswith(e)]
        for s in above:
            out.setdefault(os.sep.join(s + tail), os.sep.join(r))
    return out


def _sound(o):
    """Can it be read, as far as is known? Else what was made from it may be all there is."""
    return o.ok and not o.unread and o.treat != "unread"


def may_be_of(c, o):
    """Can this copy be one of the photo o, by what the two say? A copy is no original, and
    no copy is larger than its photo."""
    return not o.copy and _sound(o) and (o.says is not None or o.kind == "png") and not (o.w and c.w * c.h > o.w * o.h)


def near(col):
    """The ids of the photos that may turn out to be copies of others here, by where they lie:
    only these have to be read before anything is said (cameras count from 1 again and again)."""
    key = col.turn, len(col.items)
    if col.near is None or col.near[0] != key:
        folder = {i.id: norm(os.path.dirname(i.path)) for i in col.items}
        by, dirs = [[(i, folder[i.id]) for i in l] for l in alike(col.items).values()], set()
        for l in by:
            have = {d for _, d in l}
            dirs |= {d for d in have - dirs if not have.isdisjoint(homes(d))} | (have if len(have) == 1 else {d for d in have if sum(x == d for _, x in l) > 1} if len(have) < len(l) else set())
        col.near = key, {i.id for l in by for i, d in l if i.kind != "tiff" and d in dirs}
    return col.near[1]


def _same(i, o):
    """Is it the same JXL once more? The recompressor copies one whole that would not get
    smaller. By its size, its beginning and its end: whole scans are not read for it."""
    if i.size != o.size:
        return False
    try:
        with open(i.path, "rb") as a, open(o.path, "rb") as b:
            if a.read(END) != b.read(END):
                return False
            for f in (a, b):
                f.seek(max(0, i.size - END))
            return a.read(END) == b.read(END)
    except OSError:
        return False


def made_from(i, o, both):
    """Does this file say that it was made from a photo such as o? both: by the places o could be made from it as well."""
    says = i.says or ()
    if i.kind == "tiff" or i.kind == "png" and "copy" not in says:
        return "jxl" in says
    if "copy" in says:
        return True
    if i.kind == "jpeg":
        return o.kind == "jxl" and o.treat == "jpeg" and not both
    if o.kind == "jxl":
        return "jxl" in says or _same(i, o)
    return o.kind in ("jpeg", "png") and o.kind in says and not (both and i.treat == "jpeg")


def of(col):
    """{photo's id: the folder it lies in, "" of a copy beside its photo}."""
    return _known(col)[0]


def waiting(col):
    """{photo's id: what has to be read before anybody can say whether it was made here (convert.py: Sums)}."""
    return _known(col)[1]


def prove(col, items, sums, turn, wait=3):
    """Has it read what these photos wait for, as the last work of `sums`. How many files are still to be read."""
    end = time.monotonic() + wait
    while True:                                      # (one answer can lead to another question)
        w = waiting(col)                             # once for all of them: it looks at every photo that is open
        keys = [k for i in items for k in w.get(i.id, ())]
        if not keys:
            return 0
        if None in sums.of(keys, turn, max(0, end - time.monotonic())) or time.monotonic() > end:
            break
    w = waiting(col)
    return len({k[1] for i in items for k in w.get(i.id, ())})


def news(col):
    """Is all known, and other than what the page was told last?"""
    return not waiting(col) and of(col) != col.told


def _known(col):
    from .convert import Sums
    if not col.items:
        return {}, {}
    key = Sums.backs, col.turn, len(col.items), len(col.made_in), *(sum(x) for x in zip(*((i.says is not None, i.named is not None, bool(i.treat), bool(i.ok), i.unread) for i in col.items)))
    if col.results is None or col.results[0] != key:
        col.results = key, _find(col, Sums.known)
    return col.results[1]


def _find(col, known):
    here, out, froms, wait, back, jxls, picked = {i.id: i for i in col.items}, {}, {}, {}, {}, None, {os.path.normcase(p) for p in col.picked}
    if col.sent:
        at = {os.path.normcase(i.path): i for i in col.items}
        for a, b in col.sent.items():
            if a in at and b in at and a not in picked:
                out[at[a].id], froms[at[a].id] = os.path.basename(os.path.dirname(at[a].path)), at[b].id

    def take(i, o, name):
        """i was made from o; not when o itself goes back to i, or came from it once."""
        n = o.id
        if i.id in back.get(n, ()):
            return False
        if n in wait:                                # nobody knows yet whether that one is a photo
            wait.setdefault(i.id, []).extend(wait[n])
            return False
        while n != i.id and n in froms:
            n = froms[n]
        if n != i.id:
            out[i.id], froms[i.id] = name, o.id
        return n != i.id

    def came_back(i, j, name):
        """A TIFF that may have come back from the JXL j: only what is proven is left out."""
        nonlocal jxls
        jxls = _jxls(col) if jxls is None else jxls
        d, s = os.path.dirname(j.path), stem(i)
        k = "back", i.path, (i.size, i.date), j.path, tuple((x.path, (x.size, x.date)) for x in jxls.get(s, [j]) if os.path.dirname(x.path) == d)
        back.setdefault(i.id, set()).add(j.id)
        x = known(k)
        if x is True:
            take(i, j, name)
        elif x is None:
            wait.setdefault(i.id, []).append(k)

    file = lambda i: (i.path, (i.size, i.date))

    def made(i, o, name):
        """i may have been made from o, by its place and its word: only what the files bear out."""
        jpeg = i if i.kind == "jpeg" and not i.copy else o if i.kind == "jxl" and i.treat == "jpeg" and o.kind == "jpeg" and o.date > i.date else None
        if i.id in back.get(o.id, ()):
            return False
        if jpeg is not None:                         # it was taken out of its JXL, or saved again since it was packed: is it still that one?
            k, want = ("out", *file(jpeg), *file(o if jpeg is i else i)), True
        elif i.copy:
            k, want = ("taken", *file(i), *file(o)), False
        else:
            return take(i, o, name)
        x = known(k)
        if x is None:
            wait.setdefault(i.id, []).append(k)
        return x is want and take(i, o, name)

    def by_place(tiffs):
        for n, l in col.made_in.items():
            for name, o, both in l:
                if n in here and o in here and n not in out and (here[n].kind == "tiff") == tiffs and made_from(here[n], here[o], both):
                    (came_back if tiffs else made)(here[n], here[o], name)
    by_place(True)                                   # first what names the very file it was made from
    named = [i for i in col.items if i.named and i.id not in out and os.path.normcase(i.path) not in picked]
    if named or any(i.copy for i in col.items):
        top = {i.id: norm(t) for t, l in ways.roots(col) for i in l}      # (what lies in a folder that was opened itself has no photo in another one)
    at = {os.path.normcase(j.path): j for j in col.items if j.kind == "jxl"} if named else {}
    for i in named:
        j = at.get(i.named)
        if j is not None and top[i.id] == top[j.id] and _sound(j):
            d, e = os.path.dirname(i.path), os.path.dirname(j.path)
            came_back(i, j, "" if norm(d) == norm(e) else _called(d, homes(norm(d)).get(norm(e))) or os.path.basename(d))
    for n in out.keys() & wait.keys():
        del wait[n]
    by_place(False)
    copies = [i for i in col.items if i.copy and i.id not in out and os.path.normcase(i.path) not in picked]
    rest = lambda: (out, {n: list(dict.fromkeys(l)) for n, l in wait.items() if n not in out})
    if not copies:
        return rest()
    by, photos = alike(col.items), {}
    for o in col.items:
        if not o.copy:
            photos.setdefault(beside(o), []).append(o)
    for i in copies:                                 # beside its photo
        any(made(i, o, "") for o in photos.get(beside(i), ()))
    at = {i.id: norm(os.path.dirname(i.path)) for i in col.items}
    where, own = {}, set()                           # own: the folders that hold photos, at any depth; nothing that says a script made it from a JXL
    for i in col.items:
        d = at[i.id] if i.id not in out and not {"copy", "jxl"} & {*(i.says or ())} else ""
        while d and d not in own:
            own.add(d)
            d = os.path.dirname(d)
    for i in copies:
        if i.id not in out:
            where.setdefault(at[i.id], []).append(i)
    for d, l in where.items():
        _elsewhere(d, l, by, at, top, own, out, made)
    return rest()


def _called(d, r):
    """The last name of the folder r, which is d or above it, as it is spelled there."""
    return d.split(os.sep)[r.count(os.sep)] if r else ""


def _elsewhere(d, copies, by, at, top, own, out, take):
    """The copies in the folder d, whose photos lie in other folders. Where photos lie among
    them, or between them and the folder they would be from, it is a folder of photos of its
    own, whose numbers may be the same by chance."""
    home, above = homes(d), set()
    may = lambda i, o: top[o.id] == top[i.id] and at[o.id] != d and may_be_of(i, o)
    for i in copies:
        for o in by.get(stem(i), ()):
            r = home.get(at[o.id])
            if r and may(i, o) and not _among(r, d, at[o.id], own) and take(i, o, _called(os.path.dirname(i.path), r)):
                if r == d and d.startswith(at[o.id] + os.sep):
                    above.add(at[o.id])
                break
    if all(i.id in out for i in copies):
        return
    # All in one folder: it lies in the photos' own, a photo of one of the copies lies right there, and
    # each of the others has its photo somewhere below. Else nobody can say whose they are.
    for a in sorted(above, key=len, reverse=True):
        under = {i.id: [o for o in by.get(stem(i), ()) if (at[o.id] + os.sep).startswith(a + os.sep) and may(i, o)] for i in copies}
        if all(under.values()):
            for i in copies:
                if i.id not in out:
                    any(take(i, o, os.path.basename(os.path.dirname(i.path))) for o in under[i.id])


def dim(col, items):
    """The ids of those among these that may be made here, and nobody has read yet what they say."""
    if not items or col.done:
        return set()
    by, jxls, out = None, _jxls(col) if any(i.kind == "tiff" for i in items) else {}, set()
    unread = lambda i: i.ok and i.says is None
    for i in items:
        if i.kind == "tiff":
            if i.ok and stem(i) in jxls and (i.says is None or "jxl" in i.says and i.named is None) or unread(i) and i.id in col.made_in:
                out.add(i.id)
        elif unread(i) and (i.id in near(col) or i.id in col.made_in):
            out.add(i.id)
        elif i.copy:
            by = by or alike(col.items)
            if any(o is not i and unread(o) for o in by.get(stem(i), ())):
                out.add(i.id)
    return out - of(col).keys() if out else out


def _among(r, d, o, own):
    """Do photos lie in the folder of results r, or on the way to it? (Not asked of the one this window names itself.)"""
    s = o[:len(o) - len(d) + len(r)]                 # the folder that the photos in o count from
    return r.startswith(s + os.sep) and os.sep.join(r.split(os.sep)[:s.count(os.sep) + 2]) in own


def unknown(col, items):
    return bool(dim(col, items))


def names(items, made):
    """For one line of the page: {"n", "a": the folders they lie in, "beside": are copies beside their photos among them?}, None without any."""
    l = [made[i.id] for i in items if i.id in made]
    return {"n": len(l), "a": sorted({x for x in l if x})[:3], "beside": "" in l} if l else None


# --- a routine looks after the whole folder ------------------------------------------------------------------

def taken_too(app, col, kinds):
    """The photos of these kinds that were made here and that jxl-photo's own run over the
    whole folder takes all the same, as a routine does: some it passes over by itself."""
    made = of(col)
    some = [i for i in col.items if i.kind in kinds and i.id in made]
    if not some:
        return []
    try:
        takes = app.ways.whole(col, kinds)
    except (Problem, KeyError):
        return some                                  # nobody can say: rather one word too many
    return [i for i in some if os.path.normcase(i.path) in takes]


def a_routine_takes(app, col, kinds):
    """Would a routine for this folder take some of what was left out of these kinds? It takes
    TIFFs where there are TIFFs of the user's own, and JPEGs where there are such JPEGs."""
    made = of(col)
    return bool(taken_too(app, col, [k for k in kinds if any(i.kind == k and i.id not in made for i in col.items)]))


def _read_now(col, items):
    """What these wait for, read here and now, for a while: a look can't go on behind a page. What is not read by then is a photo."""
    from . import convert, engine
    end, probe, done = time.monotonic() + LOOK, engine.Probe(), set()
    try:
        while time.monotonic() < end:
            w = waiting(col)                         # once for all of them; and once more, for one answer can lead to another question
            keys = [k for k in dict.fromkeys(k for i in items for k in w.get(i.id, ())) if k not in done]
            if not keys:
                break
            for k in keys:
                if time.monotonic() < end:
                    done.add(k)
                    convert.Sums.ask(probe, [k])
    finally:
        probe.close()


def in_routine(app, p):
    """The same of one step of a routine made here, for its look: names() of those that have
    no JXL yet, so that its next run would make one. None: nothing of the kind."""
    from . import engine, library
    kind = {"archive_tiff": "tiff", "archive_jpeg": "jpeg"}.get((p.get("made") or {}).get("task"))
    if not kind or not p["rows"]:
        return None
    src, dst = p["rows"][0]["src"], p["rows"][0]["dst"]
    col = library.Listing(src)
    col.made_in, by = in_folders(app, col), {i.id: i for i in col.items}
    others = _jxls(col) if kind == "tiff" else alike(col.items)
    has = lambda i: os.path.exists(os.path.join(dst, i.rel, os.path.splitext(i.name)[0] + ".jxl"))
    some = [i for i in col.items if i.kind == kind and (i.id in col.made_in or (stem(i) in others if kind == "tiff" else i.id in near(col)))]
    for i in some:
        i.read_facts()
    if kind == "tiff":
        name(to_name(col, some), engine.probe.ask)
    else:                                            # what they may have been made from is read too
        more = {o.id: o for i in some for o in [*(by[o] for _, o, _ in col.made_in.get(i.id, ())), *(others.get(stem(i), ()) if i.copy else ())] if o.says is None and o.ok}
        for o in more.values():
            if o.kind != "png":
                o.read_facts()
        jxls = [o for o in more.values() if o.kind == "jxl" and o.ok]
        if jxls:
            r = engine.probe.ask(op="jpegs", files=[i.path for i in jxls])
            for i, k, says in zip(jxls, r["kinds"], r["says"]):
                i.treat, i.says = k, tuple(says)
    _read_now(col, [i for i in some if not has(i)])
    left = [i for i in taken_too(app, col, (kind,)) if not has(i)]
    return names(left, of(col))

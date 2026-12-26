"""A small model of the scripts' modes (docs/modes.md: what each takes, and where it
puts it), and the window's own rules of the order over it: random lists of two to
four steps, and every order of the steps and of the folders that the window allows.
Each must end in the library that the file's order makes. Written by the checker of
the round, not by who wrote the rules. Where a line reads and writes is asked of the
real scripts all the same (gui/reach.py): the model says only what comes out.

    _order_model.py SEED SERIES [inside] [one]         by hand, for as many as you like
"""
import collections
import importlib
import itertools
import logging
import os
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [p for p in (str(ROOT),) if p not in sys.path]
import jxl_photo as w  # noqa: E402

from gui import lines, order, reach, today  # noqa: E402

P = os.path
OUT3 = {"tiff": "JXL_16bits", "jpeg": "converted_jxl", "jxl": "JXL_recompressed"}
OUT5 = {"tiff": "JXL_16bits", "jpeg": "JXL_jpeg", "jxl": "JXL_recompressed"}
OUT1 = {"tiff": "converted_jxl", "jpeg": "converted_jxl", "jxl": "recompressed_jxl"}
OUT6 = {"tiff": "16B_JXL", "jpeg": "JXL_jpeg", "jxl": "16B_JXL_small"}
WORD = {"tiff": ("TIFF", "JXL"), "jpeg": ("JPEG", "JXL"), "jxl": ("JXL", "JXL_small")}
EXT = {"tiff": ".tif", "jpeg": ".jpg", "jxl": ".jxl"}
OWN = {x.lower() for x in (OUT3["jxl"], OUT1["jxl"], OUT6["jxl"], "JXL_small", "JXL_jpeg")}


# --- where a line reads and writes, asked of the scripts ------------------------------------------

_asked, MARKS = {}, {}


def reached(p):
    """The preset (origin, dest, rows) with what presets.py would hand over with it."""
    child = importlib.import_module(w._child_module(p["origin"], p["dest"]))
    some = []
    for r in p["rows"]:
        k = (p["origin"], p["dest"], r["src"], r["dst"], r["mode"], r["marker"], r["from"], r["to"])
        if k not in _asked:
            _asked[k] = _ask(child, p, r) if r["src"] else None
        some.append(_asked[k])
    names = {x for r in _asked.values() if r for g in (*r["in"], *r["out"]) for x in g[0].split(os.sep)}
    for m in MARKS:
        MARKS[m] = sorted(x for x in names if w._common._marker_matches(x, m))
    return {**p, "reach": some, "marks": dict(MARKS)}


def _ask(child, p, r):
    words = [r["src"], *([r["dst"]] if r["dst"] else []), "--mode", str(r["mode"]), *(["--export-marker", r["marker"], "--export-subfolder", r["from"]] if r["mode"] in (6, 7) else []),
             *(["--export-jxl-folder", r["to"]] if r["mode"] in (6, 7) and r["to"] and p["dest"] == "jxl" else [])]
    end = P.splitext(r["src"])[1]
    one = end.lower() in reach.PHOTO
    logging.disable(logging.CRITICAL)
    try:
        return reach.ask(w, child, child.build_parser().parse_args(words), w._direction(p["origin"], p["dest"]), r["src"], one, end if one else reach.KIND[p["origin"]], MARKS)
    except (Exception, SystemExit):
        return None
    finally:
        logging.disable(logging.NOTSET)


# --- what comes out ---------------------------------------------------------------------------------

def inside(a, b):
    return a == b or a.startswith(b.rstrip("\\") + "\\")


def is_marker(name, m):
    return name.lower().startswith(m.lower()) or name.lower().endswith(m.lower())


def swap(name, a, b):
    parts = name.split("_")
    for i, x in enumerate(parts):
        if x.lower() == a.lower():
            return "_".join(parts[:i] + [b] + parts[i + 1:])
    return name + "_" + b


def plan(o, r, files):
    """{photo: its result} of one line over these files; None: the wizard or the script refuses it."""
    src, m, dst, ext, out = r["src"], r["mode"], r["dst"], EXT[o], {}
    one = P.splitext(src)[1].lower() == ext
    mine = [f for f in files if f.lower().endswith(ext) and (f.lower() == src.lower() if one else inside(f.lower(), src.lower()))]
    for f in mine:
        d, n = P.split(f)
        n = P.splitext(n)[0] + ".jxl"
        flat = one or d.lower() == src.lower()
        if m == 0:
            if flat:
                out[f] = P.join(dst or d, n)
        elif m == 1:
            if flat:
                out[f] = P.join(d, OUT1[o], n)
        elif m == 2:
            out[f] = P.join(d, OUT1[o], n) if one and not dst else P.join(dst or (P.join(src, OUT1[o]) if o == "jxl" else src), n)
        elif m == 3:
            out[f] = P.join(d, OUT3[o], n)
        elif m == 4:
            out[f] = P.join(P.dirname(d), swap(P.basename(d), *WORD[o]), n)
        elif m == 5:
            out[f] = P.join(P.dirname(d), OUT5[o], n)
        elif m == 8:
            out[f] = P.join(d, n)
        else:
            if one and o != "jxl":
                return None
            k, parts = len((P.dirname(src) if one else src).split("\\")), d.split("\\")
            at = next((i for i in range(k - 1, len(parts)) if is_marker(parts[i], r["marker"])), None)
            at = next((i for i in range(k - 1, 0, -1) if is_marker(parts[i], r["marker"])), None) if at is None else at
            if at is None:
                continue
            rest, to = parts[at + 1:], r["to"] or OUT6[o]
            if m == 7 and r["from"] and (not rest or rest[0].lower() != r["from"].lower()):
                continue
            if o == "jxl" and not (m == 7 and r["from"]) and rest and rest[0].lower() in OWN | {to.lower()} or rest and rest[0].lower() == to.lower():
                continue
            out[f] = P.join(parts[0] + "\\", *parts[1:at + 1], to, *rest[1:], n)
    if o == "jxl":
        out = {f: g for f, g in out.items() if f.lower() != g.lower()}
    if len({g.lower() for g in out.values()}) < len(out) or {g.lower() for g in out.values()} & {f.lower() for f in out}:
        return None
    return out


class Lib:
    """{file: (what it was made of, when)}."""

    def __init__(self, files):
        self.f, self.t = {f: (f, i) for i, f in enumerate(files)}, len(files)

    def copy(self):
        x = Lib([])
        x.f, x.t = dict(self.f), self.t
        return x

    def run(self, name, o, r):
        for f, g in (plan(o, r, list(self.f)) or {}).items():
            k = next((x for x in self.f if x.lower() == g.lower()), g)
            if k not in self.f or self.f[k][1] < self.f[f][1]:
                self.t += 1
                self.f[k] = (name + "(" + self.f[f][0] + ")", self.t)

    def what(self):
        return {f.lower(): v[0] for f, v in self.f.items()}


class Known(today.Today):
    """What today.py knows of these presets, without a folder, a file or a window."""
    by_hand = {"steps": None, "lines": {}, "by_folder": False, "places": []}

    def __init__(self, ps):
        self.presets, self.steps, self.mine, self.folder, self.can_choose, self._ties, self._placed, self._heads, self.busy = ps, [{"preset": p["name"], "first": None} for p in ps], [], "x", True, None, None, (None, []), False
        self.u = {p["name"]: (dict(zip(k := lines.keys(p["rows"]), k)), {a: r["src"] for a, r in zip(k, p["rows"])}) for p in ps}

    def units(self, p):
        return self.u[p["name"]]

    def written(self, n):
        return False

    def entry(self, n):
        return ""

    def off_keys(self, p, e=None):
        return set()


def world(g, within, one):
    """(files, presets) at random. within: lines may point into export folders, as Auto
    Mode writes them; one: at single photos."""
    e, f = "Q:\\L\\2024\\Ky\\_EXPORT", "Q:\\L\\2025\\Na\\_EXPORT"
    files = [P.join(e, "TIFF16", "a.tif"), P.join(e, "JPG", "j.jpg"), P.join(f, "TIFF16", "b.tif"), P.join(f, "JPG", "k.jpg"), "Q:\\L\\2025\\TIFF\\c.tif", "Q:\\L\\2025\\JPEG\\d.jpg", "Q:\\L\\2024\\e.tif"] + \
        ([P.join(e, "TIFF16", "s", "f.tif")] if g.random() < .3 else []) + ([P.join(e, "JPG", "a.jpg")] if g.random() < .3 else [])
    src = ["Q:\\L", "Q:\\L\\2024", "Q:\\L\\2025", "Q:\\L\\2024\\Ky", e, f, "Q:\\L\\2025\\TIFF", "Q:\\L\\2025\\JPEG", "Q:\\L\\2025\\JXL", "Q:\\L\\2025\\JXL_16bits", "Q:\\out", "Q:\\L\\out", "Q:\\out\\s", "Q:\\"] + \
        ([P.join(x, y) for x in (e, f) for y in ("TIFF16", "JPG", "16B_JXL", "sRGB", "JXL_jpeg", "mobile")] if within else []) + (files[:6] if one else [])
    dst, ps = ["", "Q:\\out", "Q:\\L\\out", "Q:\\out\\s", P.join(e, "16B_JXL"), P.join(e, "sRGB"), P.join(f, "mobile"), "Q:\\L\\2024"], []
    for n in "ABCD"[:g.choice((2, 3, 3, 4))]:
        o, rows = g.choice(("tiff", "jpeg", "jxl", "jxl")), []
        for _ in range(g.choice((1, 2, 2, 3))):
            m = g.choice((0, 2, 2, 2, 3, 4, 5, 6, 7, 7, 7, 7, 1, 8))
            r = {"src": g.choice(src), "mode": m, "dst": g.choice(dst) if m in (0, 2) else "", "marker": "_EXPORT", "from": "", "to": "", "size": "", "sharpen": "", "icc": ""}
            if m == 7:
                r["from"], r["to"] = {"tiff": "TIFF16", "jpeg": "JPG"}.get(o) or g.choice(("16B_JXL", "sRGB", "JXL_jpeg")), g.choice(("16B_JXL", "sRGB", "mobile", "JXL_jpeg", "")) if o != "jpeg" else ""       # (the transcoder has no word for it)
            if m in (6, 7) and g.random() < .1:
                r["from"] = ""
            if m in (3, 4, 5, 6, 7) and not one and P.splitext(r["src"])[1] or o == "jxl" and (m == 8 or m == 0 and not r["dst"] or r["from"].lower() == r["to"].lower() != "") or P.splitext(r["src"])[1].lower() not in ("", EXT[o]):
                continue
            rows.append(r)
        if not rows:
            return None
        ps.append({"name": n, "origin": o, "dest": "jxl", "rows": rows, "why": [], "list": {"path": n}, "how": ""})
    return files, ps


def alone(p, files):
    """Would the wizard take this list? (No folder in another, and none writes where another reads or writes.)"""
    rs = p["rows"]
    for a, b in itertools.combinations(rs, 2):
        x, y = a["src"].lower(), b["src"].lower()
        if inside(x, y) and (b["mode"] not in (0, 1) or x == y) or inside(y, x) and (a["mode"] not in (0, 1) or x == y):
            return False
    outs = [{P.dirname(g).lower() for g in (plan(p["origin"], r, files) or {}).values()} for r in rs]
    return not any(i != j and (any(inside(o, q["src"].lower()) for o in outs[i]) or outs[i] & outs[j]) for i in range(len(rs)) for j, q in enumerate(rs))


def go(ps, lib, steps, tour=None, t=None):
    by = {p["name"]: p for p in ps}
    at = {(n, u): k for k, h in t.places()[0].items() for n, u in h["lines"]} if tour else {}
    for k in tour or (None,):
        for n in steps:
            for key, r in zip(lines.keys(by[n]["rows"]), by[n]["rows"]):
                if not tour or at[n, key] == k:
                    lib.run(n, by[n]["origin"], r)
    return lib.what()


def series(seed, n, within=False, one=False):
    """({what: how many}, [the wrong ones])."""
    told, wrong = collections.Counter(), []
    for q in range(n):
        g = random.Random(seed * 1000003 + q)
        x = world(g, within, one)
        if not x:
            continue
        files, ps = x
        full = Lib(files)
        for _ in range(3):
            go(ps, full, [p["name"] for p in ps])
        if not all(alone(p, list(full.f)) for p in ps):
            continue
        after, names = lines.chain(ps), [p["name"] for p in ps]
        ps = [reached({**p, "after": after[p["name"]]}) for p in ps]
        if today.out_of_order(names, ps):
            continue
        t = Known(ps)
        must, (heads, tied) = [m[:2] for m in t.must()], t.places()
        done = Lib(files)
        go(ps, done, names)
        go(ps, done, names)
        again = done.copy()                          # up to date, and then two photos were exported again
        for f in g.sample(files, 2):
            again.t += 1
            again.f[f] = f + "'", again.t
        told["lists"] += 1
        for lib in (Lib(files), again):
            plain = go(ps, lib.copy(), names)
            for steps in itertools.permutations(names):
                if list(steps) != names and not order.broken(list(steps), must):
                    told["orders"] += 1
                    if go(ps, lib.copy(), steps) != plain:
                        wrong.append(("order", steps, ps))
            for n, p in enumerate(ps):               # and the lines of one list in any order that is allowed
                keys, bound = lines.keys(p["rows"]), [m[:2] for m in t.line_must(p)]
                for way in itertools.permutations(range(len(keys))) if len(keys) > 1 else ():
                    if list(way) != sorted(way) and not order.broken([keys[i] for i in way], bound):
                        told["lines"] += 1
                        if go([*ps[:n], {**p, "rows": [p["rows"][i] for i in way]}, *ps[n + 1:]], lib.copy(), names) != plain:
                            wrong.append(("lines", (p["name"], way), ps))
            for places in itertools.islice(itertools.permutations(heads), 24) if len(heads) > 1 else ():
                out = order.arranged(list(places), [m[:2] for m in tied])
                if out is None:
                    break
                if out == list(places):
                    told["tours"] += 1
                    if go(ps, lib.copy(), names, out, t) != plain:
                        wrong.append(("tour", out, ps))
    return told, wrong


if __name__ == "__main__":
    import time
    t0 = time.time()
    told, wrong = series(int(sys.argv[1]), int(sys.argv[2]), "inside" in sys.argv, "one" in sys.argv)
    print(dict(told), len(wrong), "wrong", round(time.time() - t0), "s", len(_asked), "lines asked")
    for how, what, ps in sorted(wrong, key=lambda x: len(str(x[2])))[:3]:
        print(how, what)
        for p in ps:
            print("  ", p["name"], p["origin"], [(r["src"], r["dst"], r["mode"], r["from"], r["to"]) for r in p["rows"]], p["reach"])

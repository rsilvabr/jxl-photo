"""The Japanese of the window (gui/web/strings/ja): what is still said in
English, and what was written for another English than the one of now.

    python tools/japanese.py               how much, file by file
    python tools/japanese.py --keys        with every key and its English
    python tools/japanese.py --seen        the Japanese that is there fits the English of now
    python tools/japanese.py --seen KEY .. that of these keys only

--seen notes a short sum of the English of each text in japanese_seen.json, here
beside. When the English is another one later, the text is named as "changed"
until somebody has looked at it and says --seen again.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gui import parts, paths  # noqa: E402

WHOLE = True                        # True: tests/test_gui_japanese.py fails while a text is missing or changed
SEEN = Path(__file__).with_name("japanese_seen.json")
PLACE = re.compile(r"\{\w+\}|</?\w[^>]*>")
ENDING = re.compile(r"(.+)\.(free|at|mine)(\.one)?")          # what core.js: scanSays puts for the {e} of a sentence about film scans


def total(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


def read(folder=None):
    """{key: its file}, {key: English}, {key: Japanese}, {key: the file that has it}"""
    folder, of, english, his = folder or paths.STRINGS_DIR, {}, {}, {}
    for f in sorted(folder.glob("*.json")):
        for k, v in json.loads(f.read_text("utf-8")).items():
            of[k], english[k] = f.name, v["en"]
    for f in sorted((folder / "ja").glob("*.json")):
        his.update(dict.fromkeys(json.loads(f.read_text("utf-8")), f.name))
    return of, english, parts.japanese(folder), his


def wrong(folder=None):
    """What can't stay: a key nobody asks for, a text in another file than its English, a number that would not be said."""
    of, english, ja, his = read(folder)
    out = []
    for k, text in ja.items():
        if k not in of:
            out.append(f"{k}: there is no such key")
            continue
        if his[k] != of[k]:
            out.append(f"{k}: is in ja/{his[k]}, its English in {of[k]}")
        want, has = set(PLACE.findall(english[k])), set(PLACE.findall(text))
        may = want | set(PLACE.findall(english.get(k.removesuffix(".one"), "")))       # "1 photo" may be "{n} ..." as in the plural
        if not text.strip():
            out.append(f"{k}: is empty")
        elif want - has or has - may:
            out.append(f"{k}: {' '.join(sorted(want ^ has))} in one of the two only")
        elif (m := ENDING.fullmatch(k)) and "{e}" in english.get(m[1], "") and not re.fullmatch(r"[。は].*。", text):
            out.append(f"{k}: ends the sentence of {m[1]}, so it begins with 。 or は and has a 。 at its end")
    return out


def missing(folder=None):
    """The keys that are said in English. One for a single thing (.one) is not needed where the plural has its Japanese (core.js: t)."""
    of, _, ja, _ = read(folder)
    return [k for k in of if not ja.get(k) and not (k.endswith(".one") and ja.get(k.removesuffix(".one")))]


def changed(folder=None, seen=SEEN):
    """The keys whose English is not the one the Japanese was written for, or was never noted."""
    _, english, ja, _ = read(folder)
    was = json.loads(seen.read_text("utf-8")) if seen.exists() else {}
    return [k for k in ja if k in english and was.get(k) != total(english[k])]


def note(keys=(), folder=None, seen=SEEN):
    _, english, ja, _ = read(folder)
    was = json.loads(seen.read_text("utf-8")) if seen.exists() else {}
    now = {k: total(english[k]) if not keys or k in keys else was.get(k) for k in ja if k in english}
    seen.write_text(json.dumps({k: v for k, v in sorted(now.items()) if v}, indent=0) + "\n", "utf-8", newline="\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--keys", action="store_true")
    ap.add_argument("--seen", nargs="*", metavar="KEY")
    o = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    of, english, ja, _ = read()
    if o.seen is not None:
        if unknown := [k for k in o.seen if k not in ja]:
            sys.exit("no Japanese for: " + ", ".join(unknown))
        note(o.seen)
    no, other, bad = missing(), changed(), wrong()
    for name in sorted(set(of.values())):
        mine = [k for k in of if of[k] == name]
        print(f"{name:15} {len(mine):4} texts, {sum(of[k] == name for k in no):4} without Japanese")
    print(f"{'all':15} {len(of):4} texts, {len(no):4} without Japanese, {len(other)} changed since, {len(bad)} wrong")
    for title, keys in (("without Japanese", no if o.keys else []), ("changed since", other)):
        for k in keys:
            print(f"{title}: {k}: {english[k]}")
    print(*(f"wrong: {x}" for x in bad), sep="\n", end="\n" if bad else "")
    return 1 if bad or WHOLE and (no or other) else 0


if __name__ == "__main__":
    sys.exit(main())

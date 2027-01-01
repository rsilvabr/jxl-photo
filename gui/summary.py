"""What the wizard says at the end of a preset, as data, and what it proves.

Its TOTAL line does not count what it did not see: a folder that is missing or
a script that was killed adds nothing, and a run of nothing but those ends with
zeros. So a good result is only said when the exit code, every folder and the
total agree (say()).
"""
import re

# Number, mode and folder have 38 characters, the five counts 7, 7, 7, 8 and 7.
# Full columns touch: number and mode from row 100 on ("1007"), counts from a
# million on. So they are taken by their places; by the gaps only where those
# don't fit.
_COUNTS = r"([ \d]{6}\d)([ \d]{6}\d)([ \d]{6}\d)([ \d]{7}\d)([ \d]{6}\d)\s*$"
_ROWS = re.compile(r"^  (\d+)\s*\d {4}.{28}" + _COUNTS), re.compile(r"^  (\d+)\s*\d {4}.*?(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*$")
_BARE = re.compile(r"^  (\d+)\s*\d {4}.*\(no summary - (.+)\)\s*$")
_TOTALS = re.compile(r"^  TOTAL files {25}" + _COUNTS), re.compile(r"^  TOTAL files\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*$")
_ENTRY = re.compile(r"^  \[(\d+)\] mode \d \| ([^|]+) \| (.*)$")
_ITEM = re.compile(r"^  \[(\d+)\] ([a-z_]+) \| (.*)$")
_UNPROVEN = re.compile(r"^  Made again from files without a camera's time: (\d+) JXL")      # jxl_photo_common.py: SUMMARY_UNPROVEN
_SKIPS = {k: re.compile(rf"^  {re.escape(x)}: (\d+) file") for k, x in {                          # jxl_photo_common.py: SUMMARY_SKIPS
    "skip_moved": "Up to date, the output records another folder", "skip_same": "Up to date, another folder, and compared: the same photo",
    "skip_untold": "Up to date, another folder, and not to be compared", "skip_name": "Up to date by name only", "skip_unread": "Up to date, the output's record could not be read"}.items()}
EXPORTS = {"new_exports": "Replaced by a new export (the old JXL set aside)", "new_data": "Of these, only the photo's data changed",      # jxl_photo_common.py: SUMMARY_NEW_EXPORT, _NEW_DATA, _PUT_BACK, _WAITING
           "put_back": "Older JXLs put back (a run had been stopped)", "waiting": "Older JXLs that wait in the set-aside folder"}
_EXPORTS = {k: re.compile(rf"^  {re.escape(x)}: (\d+) JXL") for k, x in EXPORTS.items()}
LINKS = {"behind": "Not converted, behind links", "links_untold": "Links that could not be looked into"}      # jxl_photo_common.py: SUMMARY_BEHIND_LINKS, _LINKS_UNTOLD
_LINKS = {k: re.compile(rf"^  {re.escape(x)}: (\d+) (?:photo|link)") for k, x in LINKS.items()}
_OFF = re.compile(r"^  \[(\d+)\] off \| ")
COLUMNS = ("todo", "over", "same", "corrupt", "err")
HEAD = ["#", "mode", "folder", "OK", "ovw", "skip", "corrupt", "err"]           # another release's table is not guessed at
COUNTED = ("unproven", *_SKIPS, *_EXPORTS, *_LINKS)                      # what a run counts beside its table; only there when there were such
QUIET = ("picture_left_out", "metadata_left_out", "policy")          # good to know, nothing to do
OWN = ("said", "refused", "failed", "stopped", "cut", "nothing", "first_failed", "first_late", "off", "theirs", "held")


def read_summary(text):
    """The wizard's combined log of a folder list, as data: a row per folder,
    its own total, and the photos it names as not perfect. rows_off: the
    numbers of the lines it was told to leave alone, when there were such. unproven: how
    many JXLs were made again from photos without a camera's time, when there were such.
    skip_...: how many photos were skipped although the file there does not say that it is
    theirs: it names another folder (_moved; _same: so many of these were compared, and are
    the same; _untold: so many lie where nobody could tell), nobody (_name), or could not be read (_unread).
    new_exports: how many older JXLs were kept apart for a JPEG exported again, new_data: in how many of them only
    the photo's data had changed; put_back: older ones of a run that was stopped, in their place again; waiting:
    those that are not, each named among the items. behind: how many photos lie behind links nobody has answered, or
    would have their new files there; links_untold: how many links could not be looked into. Such a run ends with
    code 1 though no file failed."""
    rows, total, items, part, known, off, counted = {}, None, [], "", False, [], {}
    for ln in text.splitlines():
        known = known or ln.split() == HEAD
        if ln.startswith("ENTRIES"):
            part = "entries"
        elif ln.startswith("FULL LIST: NOT A PERFECT"):
            part = "items"
        elif ln.startswith("ROWS SWITCHED OFF"):
            part = "off"
        elif ln.startswith("FULL "):
            part = "other"
        elif part == "off" and (m := _OFF.match(ln)):
            off.append(int(m[1]))
        elif part == "entries" and (m := _ENTRY.match(ln)):
            rows.setdefault(int(m[1]), {}).update(state=m[2].strip(), src=m[3])
        elif part == "items" and (m := _ITEM.match(ln)):
            items.append({"row": int(m[1]), "class": m[2], "file": m[3], "why": ""})
        elif part == "items" and items and ln.startswith("      -> "):
            items[-1]["why"] = ln[9:]
        elif not part and (m := _TOTALS[0].match(ln) or _TOTALS[1].match(ln)):
            total = dict(zip(COLUMNS, map(int, m.groups())))
        elif not part and (m := _UNPROVEN.match(ln)):
            counted["unproven"] = int(m[1])
        elif not part and (m := next(((k, x) for k, r in (*_SKIPS.items(), *_EXPORTS.items(), *_LINKS.items()) if (x := r.match(ln))), None)):
            counted[m[0]] = int(m[1][1])
        elif not part and total is None and (m := _BARE.match(ln)):
            rows.setdefault(int(m[1]), {})
        elif not part and known and total is None and (m := _ROWS[0].match(ln) or _ROWS[1].match(ln)):
            rows.setdefault(int(m[1]), {}).update(zip(COLUMNS, map(int, m.groups()[1:])))
    return {"rows": [dict(rows[i], n=i) for i in sorted(rows)], "total": total if known else None, "items": items,
            **({"rows_off": off} if off else {}), **{k: n for k, n in counted.items() if n}}


def numbers(r, folders):
    """The numbers of the lines this result is of: those that were on (run), or all of them."""
    run = r.get("run")
    return sorted(n for n in run if type(n) is int) if isinstance(run, list) else list(range(1, folders + 1))


def as_told(r):
    """Did the toolkit leave alone exactly the lines it was told to, by its own word?"""
    run, off = r.get("run"), r.get("rows_off") or []
    if run is None:
        return not off
    return type(r.get("of_rows")) is int and sorted(off) == [n for n in range(1, r["of_rows"] + 1) if n not in run]


def whole(r, folders):
    """Was every one of these folders gone through and counted?"""
    rows, total = r.get("rows") or [], r.get("total")
    try:
        return bool(total) and r.get("exit") in (0, 1) and folders > 0 and as_told(r) and len(rows) == folders and [x["n"] for x in rows] == numbers(r, folders) \
            and all(x.get("state") in ("ok", "failed") and all(type(x.get(c)) is int for c in COLUMNS) for x in rows) \
            and all(sum(x[c] for x in rows) == total[c] for c in COLUMNS)
    except (KeyError, TypeError):
        return False


def say(r, folders):
    """One word for a result. "good" is the only one that may get a tick:

    good      every folder gone through, nothing wrong
    some      as good, but some lines were switched off: every folder that was on
    off       all its lines were switched off, so it was not started
    left      as good or nothing, but the user's own program named photos it left out
    look      every folder gone through, and something in it needs a look
    empty     every folder gone through, and not one photo found in them
    part      not everything was gone through
    said      it came to its end and gave no numbers (a preset without a list)
    nothing   the user's own program found no photo for it, so it was not started
    theirs    somebody's JXL stands where it would replace one, so it was not started
    held      it reads what such a step makes, so it was not started
    refused, failed, stopped, cut, first_failed, first_late    as the result's own state
    """
    state = r.get("state")
    if state == "nothing" and r.get("noted"):
        return "left"
    if state not in ("ok", "partly"):
        return state if state in OWN else "failed"
    if not whole(r, folders):
        return "part"
    named = any(i.get("class") not in QUIET for i in r.get("items") or []) or any(r.get(k) for k in LINKS)
    if not any(r["total"].values()) and not named:       # (a photo that was refused is in no number, and it is there)
        return "empty"
    if r["exit"] or r["total"]["err"] or r["total"]["corrupt"] or any(x["state"] != "ok" for x in r["rows"]) or named:
        return "look"
    return "some" if r.get("off") else "left" if r.get("noted") else "good"


def left_out(r, folders):
    """The folders that were not gone through: [{n, src, state}]."""
    seen = {x.get("n"): x for x in r.get("rows") or [] if isinstance(x, dict)}
    out = []
    for n in numbers(r, max([folders, *(k for k in seen if type(k) is int)])):
        x = seen.get(n) or {}
        if x.get("state") not in ("ok", "failed") or type(x.get("todo")) is not int:
            out.append({"n": n, "src": x.get("src") or "", "state": x.get("state") or ""})
    return out

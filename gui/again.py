""""Do it again" (History): Convert with the photos, the way and the choices of a past
conversion. Nothing begins by itself; what is not there or not possible any more is
said, each thing in a sentence of its own, and never replaced in silence.

  then                                 now
  a folder, or some photos             opened, as far as it is there; none of it: refused, with its name
  the kinds that were chosen           chosen
  the folder for the new files         the same; its drive is not there: the usual one, and it is said
  a mode                               the same; not possible for this work now: the new folder, and it is said
  distance, size, colours, ...         the same; what this program would not take now is said with both values
  "as the settings say"                as long as they say the same; else what was used then is chosen, and
                                       both values are said (film scans, the bits, compression and small preview
                                       of a TIFF, turned photos as JPEG)
  noted by an earlier version          no list of photos, no kinds: the folder, and it is said
"""
import os

from . import convert, memory, profiles, results, ways, work
from .calls import Call, Problem


def _drive(path):
    """Is the place there on which this folder would be made?"""
    top = os.path.splitdrive(os.path.abspath(path))[0] + os.sep
    return os.path.isdir(top)


def _settings_since(app, task, opts, asked):
    """What was left to the settings of the scripts, where they say another thing now: chosen as it was."""
    app.about_known.wait(30)
    out, was = [], asked.get("used") if isinstance(asked.get("used"), dict) else {}
    try:
        now = convert.used(app.about, task, {**convert.DEFAULTS[task], **opts})
    except (TypeError, ValueError, KeyError):
        return out
    if "tiff" not in (asked.get("kinds") or ["tiff"]):
        was = {k: v for k, v in was.items() if k != "scan"}      # (no scans among them)
    if not {"jpeg", "jxl"} & set(asked.get("kinds") or ["jpeg"]):
        was = {k: v for k, v in was.items() if k != "turned"}    # (nor a photo that was a JPEG)
    was = {k: v for k, v in was.items() if not opts.get(k)}      # (what was chosen by hand is there, and holds)
    for k, good in (("scan", lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)), ("bits", lambda x: x in (8, 16)), ("pack", lambda x: x in ("zip", "lzw", "none")),
                    ("turned", lambda x: x in ("original", "upright")), ("preview", lambda x: x in ("yes", "no"))):
        if k in was and k in now and good(was[k]) and was[k] != now[k]:
            can = k in convert.DEFAULTS[task] and (k, was[k]) != ("preview", "yes")      # (the scripts have no word that brings it back)
            if can:
                opts[k] = was[k]
            out.append([f"again.{k}_set" if can else f"again.{k}_other", {} if k in ("turned", "preview") else {"a": was[k], "b": now[k]}])
            if k in ("turned", "preview"):
                out[-1][0] += "." + was[k]
    return out


def call_again(app, b):
    r = memory.run(str(b.get("run")))
    if not r or r["kind"] != "convert" or r.get("task") not in convert.DEFAULTS:
        raise Problem("err.gone")
    task, was, said = r["task"], r.get("opts") if isinstance(r.get("opts"), dict) else {}, []
    asked = r.get("asked") if isinstance(r.get("asked"), dict) else {}
    picked = [p for p in asked.get("picked") or [r.get("from")] if isinstance(p, str) and p]
    there = [p for p in picked if os.path.exists(p)]
    if not there:
        raise Problem("again.gone", picked[0] if picked else "")
    if len(there) < len(picked):
        said.append(["again.some", {"n": len(picked) - len(there)}])
    if (asked.get("picked_n") or 0) > len(picked):
        said.append(["again.many", {"n": len(picked), "of": asked["picked_n"]}])
    if not asked:
        said.append(["again.old", {}])
    opts = {k: v for k, v in was.items() if k in convert.DEFAULTS[task]}
    if profiles.is_file(opts.get("icc")):
        try:
            profiles.path(opts["icc"])
        except Problem as e:
            if e.key != "prof.unread":               # (else nobody can say, and the plan asks again)
                opts["icc"] = "srgb"
                said.append(["again.profile", {}])
    said += _settings_since(app, task, opts, asked)
    try:
        now = convert.clean_options(task, opts)
    except (TypeError, ValueError):                  # not what this program ever wrote
        now = convert.clean_options(task, {})
        said.append(["again.opts", {}])
    else:
        for k in ("d", "scan"):
            if isinstance(opts.get(k), (int, float)) and abs(opts[k] - now[k]) > 1e-9:
                said.append(["again." + k, {"a": opts[k], "b": now[k]}])
        if opts.get("sharpen", now.get("sharpen")) != now.get("sharpen"):      # (a number that nobody can read, or beyond what is offered now)
            said.append(["again.sharpen", {}])
    del now["lanes"]
    root = asked.get("given") or ""
    photos = app.open_paths(there, root if isinstance(root, str) else "")
    kinds = [k for k in asked.get("kinds") or () if k in results.KINDS]
    try:
        way = ways.clean(r.get("way"))
    except Problem:
        way = None
    if way and way["n"] in ways.cannot(task, now, kinds):
        way = None
        said.append(["again.way", {"n": str(r["way"]["n"])}])
    folder = r.get("folder")
    if isinstance(folder, str) and os.path.isabs(folder) and (way is None and not r.get("way") or way and way["n"] == 2):
        if not _drive(folder) or work.inside(folder):
            said.append(["again.out", {"a": folder}])
            way = None
        elif way:
            app.flats[task] = folder
        elif os.path.normcase(folder) != os.path.normcase(convert.default_out(app.col, task)):
            app.outs[task] = folder
    elif way and way["n"] == 2:
        way = None
        said.append(["again.way", {"n": "2"}])
    return {"photos": photos, "task": task, "opts": now, "way": way, "kinds": kinds, "made": [k for k in asked.get("made") or () if k in results.KINDS], "said": said, "at": r["at"]}


CALLS = (Call("again", call_again, beside=False),)

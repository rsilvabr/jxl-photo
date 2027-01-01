"""A child process that reads the presets and folder lists of a jxl-photo folder
and prints them as JSON: `presets.py FOLDER`. How a preset is read, which rows
a list holds, what deletes and what replaces in place is asked of that folder's
own wizard, so the window has no copy of those rules. Reads only.
"""
import contextlib
import hashlib
import importlib
import io
import json
import logging
import os
import re
import sys


def main():
    out, folder = sys.stdout, os.path.abspath(sys.argv[1])
    sys.stdout = sys.stderr                          # nothing but the answer on stdout
    sys.dont_write_bytecode = True
    sys.path.insert(0, folder)
    if __package__:
        from . import lines, options, reach, toolkit
        from .engine import FORBIDDEN
    else:
        sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from gui import lines, options, reach, toolkit
        from gui.engine import FORBIDDEN
    try:
        import jxl_photo as wizard
        logging.disable(logging.CRITICAL)
        with open(toolkit.presets_file(folder), encoding="utf-8-sig") as f:
            config = json.load(f)
        found = config.get("presets") or {}
        r = {"presets": [_preset(wizard, folder, config, n, p, FORBIDDEN) for n, p in found.items()
                         if isinstance(p, dict)]}
        after = lines.chain(r["presets"])            # which reads what another one makes
        for p in r["presets"]:
            p["after"] = after[p["name"]]
        with contextlib.suppress(Exception):         # (an old one, or one that can't say it: then nothing is said of them)
            r["menu"] = options.standing([importlib.import_module(m) for m in options.SCRIPTS])
        reach.add(wizard, r["presets"], found, r.get("menu"))       # where each line reads and writes: what may change its place (lines.ties)
        for p in r["presets"]:
            if not p["why"] and (p.get("also") or {}).get("door"):      # an option newer than this window, which that jxl-photo itself calls dangerous
                p["why"], p["bad_flags"] = ["today.why.flags"], p["also"]["door"]
        r["some"] = hasattr(wizard, "_rows_to_run")  # can it run some lines of a list? (--rows, from 3.0.0 on)
    except Exception as e:
        r = {"error": f"{type(e).__name__}: {e}"[:400]}
    out.write(json.dumps(r) + "\n")
    out.flush()


def _preset(w, folder, config, name, saved, forbidden):
    """One preset: what it does in plain facts, its rows, and `why` it can't be
    used from the window ([] when it can)."""
    r = {"name": name, "rows": [], "why": [], "said": "", "list": None, "raw": raw(saved), "sum": whole(name, saved)}
    said = io.StringIO()
    try:
        with contextlib.redirect_stdout(said):
            s = w._preset_session(saved)
            _read(w, folder, config, s, r, forbidden)
    except Exception as e:
        r["why"].append("today.why.unread")
        r["said"] = f"{type(e).__name__}: {e}"[:400]
    if name.startswith("-"):                         # the wizard would take it for an option
        r["why"].append("today.why.name")
    return r


def raw(saved):
    """A sum of all that is saved in a preset, but for what changes no photo:
    its date, how many photos at a time, and where they wait."""
    quiet = ("saved_at", "last_workers", "workers", "last_staging", "staging")
    rest = lambda x: {k: rest(v) for k, v in x.items() if k not in quiet} if isinstance(x, dict) else x
    return hashlib.sha256(json.dumps(rest(saved), sort_keys=True).encode()).hexdigest()[:16]


def whole(name, saved):
    """The sum by which jxl-photo itself knows a preset it has made
    (`preset --json`: "sum", and "--was")."""
    return hashlib.sha256(json.dumps([name, saved], sort_keys=True).encode("ascii")).hexdigest()


def _read(w, folder, config, s, r, forbidden):
    from gui import options
    adv = s.get("last_advanced_options") or {}
    extra = s.get("last_extra_options") or {}
    mc = dict(s.get("last_mode_config") or {})
    mc["export_marker"] = mc.get("export_marker") or config.get("export_marker") or w.ToolConfig.export_marker
    origin = s.get("last_origin_format") or "tiff"
    dest = s.get("last_dest_format") or ("jxl" if origin != "jxl" else "jpeg")
    flags = s.get("last_expert_flags") or ""
    number = lambda k: s[k] if isinstance(s.get(k), (int, float)) else None
    r.update(origin=origin, dest=dest, how=s.get("last_conversion_type") or "",
             distance=number("last_distance"), effort=number("last_effort"), quality=number("last_quality"),
             guard=s.get("last_overwrite_guard") is not False and adv.get("overwrite_guard") is not False,
             flags=flags)
    script = w._child_module(origin, dest)           # a direction it does not know: an error here
    # Where its photos are finished before they go to their folders, and where
    # its passing files go: only to be shown.
    place = lambda x: str(x) if x and os.path.isabs(str(x)) else ""
    try:
        script = importlib.import_module(script)
    except Exception:
        script = None
    r["staging"] = place(s.get("last_staging")) or place(getattr(script, "TEMP2_DIR", None))
    r["temp"] = place(getattr(script, "TEMP_DIR", None))

    # -- what the window never starts
    why = r["why"]
    r["guard"] = r["guard"] and getattr(script, "OVERWRITE_GUARD", True) is not False      # (off at the top of the script, no preset turns it on)
    by_hand = [n for n, v in options.BY_HAND.items() if getattr(script, n, None) == v]
    if by_hand:
        why.append("today.why.script")
        r["bad_flags"] = by_hand
    if adv.get("delete_source") or adv.get("delete_skipped") or s.get("last_delete_skipped") or \
            w._flags_request_delete(flags, origin, dest) or w._script_deletes(origin, dest)[0]:
        why.append("today.why.deletes")
    if adv.get("move_originals") or adv.get("on_imperfect") not in (None, "", "list"):
        why.append("today.why.moves")
    typed = list(w._split_expert_flags(flags)) if flags else []
    # Does it keep the older JXL of a JPEG exported again apart, and make a new one?
    last = [b if a == "--new-export" else a.split("=", 1)[1] for a, b in zip(typed, [*typed[1:], ""]) if a.split("=", 1)[0] == "--new-export"]
    r["apart"] = origin == "jpeg" and dest == "jxl" and r["how"] != "convert_lossy" and (last[-1] if last else extra.get("new_export") or getattr(script, "NEW_EXPORT", "")) == "replace"
    # An option by another spelling: argparse takes --delete_source and --del.
    plain = [t.split("=", 1)[0].replace("_", "-").lower() for t in typed if t.startswith("--")]
    bad = [t for t in plain if any(t.startswith(f) or (len(t) > 3 and f.startswith(t)) for f in forbidden)]
    bad += [k for k, v in extra.items() if v and any(
        ("--" + str(k).replace("_", "-").lower()).startswith(f) for f in forbidden)]
    if bad:
        why.append("today.why.flags")
        r["bad_flags"] = r.get("bad_flags", []) + bad

    # -- its folders
    mode = w._session_int(s, "last_output_mode", 0)
    if mode == 99:
        path = s.get("last_manifest_path") or ""
        r["list"] = {"path": path, "name": os.path.basename(path), "at": None, "by": _written_by(folder, path)}
        if not path or not os.path.isfile(path):
            why.append("today.why.list_gone")
            return
        r["list"]["at"] = os.path.getmtime(path)     # before it is read: whoever asks again sees whether it changed meanwhile
        told = []

        class Reader(w.InteractiveMenu):             # only its reader of lists
            def __init__(self):
                pass

            def _print_error(self, text, *a, **k):
                told.append(str(text))
        opts = []
        rows = Reader()._load_manifest_entries(path, origin, dest, row_options=opts)
        if rows is None:
            why.append("today.why.empty" if _no_rows(path) else "today.why.list")
            r["said"] = " ".join(told)[:400]
            return
        if not rows:
            why.append("today.why.empty")
        r["whole"] = [[a, b, m, o] for (a, b, m), o in zip(rows, opts or [{}] * len(rows))]      # as --rows wants it: an empty mode stays empty
        rows = [(a, b, mode if m is None else m, o) for (a, b, m), o in zip(rows, opts or [{}] * len(rows))]
    else:
        a = s.get("last_input_dir") or ""
        rows = [(a, mc.get("output_dir") or a, mode, {})] if a else []
        if not a:
            why.append("today.why.list_gone")
    place = False
    for a, b, m, o in rows:
        own = dict(mc, **{k: v for k, v in o.items() if k.startswith("export_") and v})
        r["rows"].append({"src": a, "dst": b if m in (0, 2) else "", "mode": m,
                          "from": own.get("export_subfolder") or "", "to": own.get("export_jxl_folder") or "",
                          "marker": own.get("export_marker") or "",
                          "icc": o.get("output_icc", adv.get("output_icc")) or "",
                          "size": f"{o['resize_mode']}:{o['resize_value']}" if o.get("resize_mode") and
                          o.get("resize_value") else "",
                          "sharpen": o.get("sharpen") or ""})
        if origin == dest == "jxl":
            place = place or w._recompress_entry_in_place(a, b, m, own, flags)
    if place:
        why.append("today.why.in_place")


def _no_rows(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return sum(bool(x.strip(" ,;\t\r\n")) for x in f) <= 1
    except (OSError, ValueError):
        return False


def _written_by(folder, path):
    """A program of the user's in that folder that names this list, also one of
    Windows' own kinds: it writes it anew, and what it would add today is not in it yet."""
    name = os.path.basename(path).lower()
    from_kit = re.compile(r"jxl_.*\.py$", re.I)
    for f in sorted(os.listdir(folder)):
        if name and f.lower().endswith((".py", ".bat", ".cmd", ".ps1")) and not from_kit.match(f):
            try:
                with open(os.path.join(folder, f), "rb") as t:
                    text = t.read(1 << 20)
            except OSError:
                continue
            for letters in ("utf-16",) if text[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8", "mbcs", "oem"):       # (a .bat is written in the letters of its console)
                if name in text.decode(letters, "replace").lower():
                    return f
    return ""


if __name__ == "__main__":
    main()

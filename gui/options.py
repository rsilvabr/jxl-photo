"""What of jxl-photo's options and settings this window offers, answers for or leaves to the
menu: one class for each option of the four scripts, and for each name their settings file may
hold. Nothing is here by accident: tests/test_gui_options.py is red when one is missing, is
there twice, or is no option any more, so a new one needs a decision before a build.

    page    chosen on a page of the window
    own     the window gives its own answer, or it is a word between programs
    care    of the care of an archive: repairs, renamed folders, the look at packed JPEGs (care.py: a gate of its own)
    menu    stays in the menu; a preset may have it, and its card says so
    never   guards that are switched off, files written over, moved or deleted

From here comes what a command line of the window may hold (SENT: engine.py, check), what a
preset may not (DOOR: presets.py), and what is said of all that the menu has set: `standing`
asks the scripts, `of_plan` what of it touches a conversion, `of_run` what a line of a preset
does besides. The sentences are in web/strings/menu.json, "mn." and the word given here.

Part of the children that ask the scripts too (probe.py, presets.py), so it needs nothing else.
"""
import hashlib
import json
import os

_words = lambda s: s.split()

OPTIONS = {
    "page": _words("""--mode --workers --export-subfolder --export-jxl-folder --export-jpeg-folder --keep-folders --exclude-folders --dry-run --staging
        --sync --distance --effort --verify-roundtrip --scan-distance --compression --depth --format --quality --bit-depth --icc-profile --to-srgb
        --output-icc --resize-long --sharpen --sharpen-sigma --sharpen-gain --sharpen-threshold --jpeg-orientation --no-preview --export-marker
        --delete-source --delete-skipped --on-imperfect"""),
    "own": _words("""--summary-json --no-preflight --jbrd-policy --on-downgrade --on-regeneration --on-unknown --on-scan --no-keep-smaller
        --no-rederive-on-encode-change --no-rederive-on-lower-effort --on-left-out --on-content-out --force-transcode --force-convert --from-jpeg
        --from-jxl --decode --icc-cache-dir --serve --set-aside-look --new-export-step --new-export-yes --links --link --delete-confirm-off --embed-thumbnail --ram --help --version"""),
    "care": _words("--restamp-moved --restamp-then-sync --repair-jbrd --auto-repair-jbrd --refresh-explorer-thumbnails --answer --only --quick"),
    "menu": _words("""--new-export --resize-short
        --multipage-mode --thumbnail-mode --thumbnail-handling --no-reconstruct-multipage --strip --encode-tag --no-md5 --no-verify --compress-metadata
        --matrix --target-icc --basic --none --no-icc-cleanup --depth-policy --allow-upscale --modular
        --scan-scope --eight-bit-distance --resize-percent --rename-from --rename-to --output-name --output-suffix --thumbnail-suffix
        --explorer-thumbnail --warn-thumbnail-discard --icc-png-strategy --d50-patch --buffering --no-ram --rederive-on-encode-change
        --rederive-on-lower-effort --on-failed --clear-icc-cache"""),
    "never": _words("""--overwrite --no-overwrite-guard --provenance --no-adopt-scan --undated-other-scene --move-originals --clean-staging
        --allow-incomplete-groups --exiftool-ignore-minor"""),
}

# The settings file: `asked` the window asks for them by itself, on a page, and says its own answer;
# `left` are those of them that a script goes by where nothing was chosen; `files` change what comes out, or how it is checked;
# `names` are of folders and small files; `speed` changes no file.
SETTINGS = {
    "asked": _words("""CJXL_DISTANCE CJXL_EFFORT JPEG_DEFAULT_QUALITY PNG_DEFAULT_BIT_DEPTH WORKER_MEMORY_FRACTION WORKER_MEMORY_LIMIT TEMP_DIR TEMP2_DIR"""),
    "left": _words("SCAN_DISTANCE DJXL_OUTPUT_DEPTH TIFF_COMPRESSION"),
    "files": _words("""EXPORT_MARKER JPEG_ORIENTATION ADD_JPEG_PREVIEW SCAN_SCOPE SCANNER_SOFTWARE MULTIPAGE_TIFF_MODE THUMBNAIL_MODE THUMBNAIL_DROP_SOFTWARE
        ENCODE_TAG_MODE COMPRESS_METADATA_BOXES CJXL_MODULAR D50_PATCH_MODE ICC_PNG_STRATEGY ICC_PROBLEMATIC_SIZE_THRESHOLD FORCE_CONTAINER_FOR_LOSSY
        RECONSTRUCT_MULTIPAGE THUMBNAIL_HANDLING DEPTH_POLICY CLEANUP_XMP_ICC_MARKER EXPLORER_THUMBNAIL ON_DOWNGRADE ON_SCAN
        REDERIVE_ON_ENCODE_CHANGE REDERIVE_ON_LOWER_EFFORT VERIFY_STAGING_COPY"""),
    "names": _words("""CONVERTED_JXL_FOLDER CONVERTED_TIFF_FOLDER RECOVERED_JPEG_FOLDER CONVERT_OUTPUT_FOLDER CONVERT_OUTPUT_SUFFIX JXL_FOLDER_NAME TIFF_FOLDER_NAME
        JXL_SIBLING_FOLDER JPEG_SIBLING_FOLDER TIFF_SUFFIX_TO_REPLACE JXL_SUFFIX_REPLACE JXL_SUFFIX_TO_REPLACE TIFF_SUFFIX_REPLACE JPEG_SUFFIX_TO_REPLACE
        JPEG_SUFFIX_REPLACE_DEC EXPORT_JXL_FOLDER EXPORT_JPEG_FOLDER EXPORT_TIFF_FOLDER EXPORT_TIFF_SUBFOLDER EXPORT_JXL_SUBFOLDER EXPORT_JPEG_SUBFOLDER
        THUMBNAIL_SUFFIX"""),
    "speed": _words("""CJXL_TIMEOUT DJXL_TIMEOUT CODEC_TIMEOUT EXIFTOOL_TIMEOUT EXIFTOOL_BATCH_TIMEOUT EXIFTOOL_BATCH_STALL EXIFTOOL_STAY_OPEN
        USE_RAM_FOR_PNG CJXL_BUFFERING FAST_COLOR_CONVERSION WARN_DISCARDED_THUMBNAILS EXPLORER_THUMBNAIL_SIZE EXPLORER_THUMBNAIL_MAX_SHARE JPEG_PREVIEW_SIZE"""),
}
CLASS = {n: k for k, l in SETTINGS.items() for n in l}

# --- the two doors ------------------------------------------------------------------------------

# Every word that a command line of the window may hold for a script, and where only one answer
# is the window's, that one. What is not here is refused (engine.py: check), whatever it is called.
SENT = {**dict.fromkeys(_words("""--serve --distance --effort --workers --icc-cache-dir --scan-distance --verify-roundtrip --force-transcode --force-convert
    --decode --format --to-srgb --icc-profile --bit-depth --quality --resize-long --sharpen --sharpen-sigma --sharpen-gain --sharpen-threshold --depth
    --compression --no-preview --summary-json --no-preflight
    --no-rederive-on-encode-change --no-keep-smaller --output-icc""")),
        "--mode": ("0",), "--eight-bit-distance": ("same",), "--thumbnail-mode": ("include",), "--encode-tag": ("history",), "--jbrd-policy": ("convert",), "--on-scan": ("skip", "convert"),
        "--on-downgrade": ("convert",), "--on-regeneration": ("convert",), "--on-unknown": ("convert",),
        "--jpeg-orientation": ("original", "upright"), "--thumbnail-handling": ("ignore",)}

# Every option by which a file can be written over, taken away, or judged less strictly, and what the window does with a
# preset that holds it: (typed as an expert flag, ticked or saved in the menu).
#   door   it does not start, and the reason names the option
#   card   it runs, and its card says it: a sentence (of_run), or the line of the overwrite guard
#   idle   it runs, and nothing comes of it: the wizard hands it on only beside a delete, or asks anew at each run
# A line of a list can hold none of them; its mode 8 is refused by itself (presets.py: in place). The settings file can
# set none of them but what has its sentence in SAYS: the scripts never take a guard from it (_OVERLAY_SAFETY_SETTINGS).
# tests/test_gui_options.py asks each of them at each door, and knows the words "never", "care" and what the menu calls dangerous.
LOOSE = {
    **dict.fromkeys(_words("""--delete-source --delete-skipped --delete-confirm-off --move-originals --on-imperfect --clean-staging --allow-incomplete-groups
        --restamp-moved --restamp-then-sync --repair-jbrd --answer --only --quick --refresh-explorer-thumbnails --clear-icc-cache"""), ("door", "door")),
    **dict.fromkeys(_words("--overwrite --sync --undated-other-scene --no-adopt-scan"), ("door", "idle")),
    **dict.fromkeys(_words("--no-overwrite-guard --provenance --auto-repair-jbrd"), ("door", "card")),
    **dict.fromkeys(_words("""--new-export --exiftool-ignore-minor --strip --no-md5 --no-verify --on-left-out --on-content-out --on-failed
        --on-downgrade --on-regeneration --on-unknown --on-scan --jbrd-policy --no-keep-smaller --rederive-on-lower-effort"""), ("card", "card")),
}
# What a preset the window starts may not hold, by how it begins (presets.py), so that a newer one of the same kind stays out too.
DOOR = (*_words("--delete --restamp --repair --auto-repair --refresh --set-aside"), *(f for f, (typed, _) in LOOSE.items() if typed == "door"))
# The same, set by hand at the top of a script, which is where the scripts take a guard from.
BY_HAND = {"UNDATED_OTHER_SCENE": "replace"}

# --- what is said ---------------------------------------------------------------------------------

ENC, DEC, TRA, REC = SCRIPTS = ("jxl_tiff_encoder", "jxl_tiff_decoder", "jxl_jpeg_transcoder", "jxl_recompressor")

# A setting and its value -> the word of its sentence; "*": any other value than the script's own. A value that
# is not here changes nothing somebody could see ("skip" is what "ask" becomes where nobody is asked).
SAYS = {
    "SCAN_SCOPE": {"raw": "scans.raw"},
    "SCANNER_SOFTWARE": {"*": "scans.list"},
    "MULTIPAGE_TIFF_MODE": {"ignore": "pages.first", "skip": "pages.out", "split_all": "pages.all"},
    "THUMBNAIL_MODE": {"scans": "small.scans", "exclude": "small.out", "include": "small.in"},
    "THUMBNAIL_DROP_SOFTWARE": {"*": "small.list"},
    "VERIFY_STAGING_COPY": {False: "not_compared"},
    "ENCODE_TAG_MODE": {"off": "note.off", "comment": "note.comment", "title": "note.title", "software": "note.software"},
    "COMPRESS_METADATA_BOXES": {True: "packed"},
    "CJXL_MODULAR": {True: "modular"},
    "D50_PATCH_MODE": {"on": "white", "auto": "white"},
    "ICC_PNG_STRATEGY": {"skip": "colour.skip", "always": "colour.always", "heuristic": "colour.rule"},
    "ICC_PROBLEMATIC_SIZE_THRESHOLD": {"*": "colour.rule"},
    "FORCE_CONTAINER_FOR_LOSSY": {False: "bare_form"},
    "RECONSTRUCT_MULTIPAGE": {False: "back.apart"},
    "THUMBNAIL_HANDLING": {"ignore": "back.small", "generate": "back.asked"},
    "DEPTH_POLICY": {"force16": "back.16", "preserve_thumbnails": "back.16_but"},
    "CLEANUP_XMP_ICC_MARKER": {False: "back.twice", True: "old_notes"},
    "ADD_JPEG_PREVIEW": {False: "back.no_preview"},
    "EXPLORER_THUMBNAIL": {"on": "explorer.on", "off": "explorer.off"},
    "ON_DOWNGRADE": {"copy": "gains.copy", "convert": "gains.convert"},
    "ON_SCAN": {"skip": "film.skip", "ask": "film.skip", "convert": "film.convert"},
    "REDERIVE_ON_ENCODE_CHANGE": {False: "redo.no"},
    "REDERIVE_ON_LOWER_EFFORT": {True: "redo.effort"},
    "JPEG_ORIENTATION": {"upright": "upright"},
    "EXPORT_MARKER": {"*": "marker"},
    "THUMBNAIL_SUFFIX": {"*": "small.name"},
}


def word(name, value):
    """The word of the sentence for this value of a setting, "" when there is none."""
    w = SAYS.get(name, {})
    return w.get(value if isinstance(value, (str, bool)) else "*", w.get("*", ""))


def _scans(v):
    """--scan-distance and SCAN_DISTANCE."""
    if v is None or str(v).lower() == "same":
        return ["scans.same"]
    d = float(v)
    return ["scans.d", d] if d else ["scans.0"]


_eight = lambda v: None if v == "auto" else ["eight.0"] if v != "same" and not float(v) else ["eight.same"] if v == "same" else ["eight.d", float(v)]
_only = lambda word, *when: lambda v, ns: [word] if v in when else None

# An option as the script's parser names it -> what a line of a preset does by it. The first ones stand for a
# setting, and win over what the settings file says: (its name, {the option's value: the setting's}, or None: the same).
STANDS_FOR = {
    "scan_scope": ("SCAN_SCOPE", None), "multipage_mode": ("MULTIPAGE_TIFF_MODE", None), "thumbnail_mode": ("THUMBNAIL_MODE", None), "encode_tag": ("ENCODE_TAG_MODE", None),
    "compress_metadata": ("COMPRESS_METADATA_BOXES", None), "modular": ("CJXL_MODULAR", {"on": True, "off": False}), "d50_patch": ("D50_PATCH_MODE", None),
    "icc_png_strategy": ("ICC_PNG_STRATEGY", None), "no_reconstruct_multipage": ("RECONSTRUCT_MULTIPAGE", {True: False}), "thumbnail_handling": ("THUMBNAIL_HANDLING", None),
    "depth_policy": ("DEPTH_POLICY", None), "no_icc_clean": ("CLEANUP_XMP_ICC_MARKER", {True: False}), "no_preview": ("ADD_JPEG_PREVIEW", {True: False}),
    "explorer_thumbnail": ("EXPLORER_THUMBNAIL", None), "on_downgrade": ("ON_DOWNGRADE", None), "on_scan": ("ON_SCAN", None), "jpeg_orientation": ("JPEG_ORIENTATION", None),
    "rederive_on_encode_change": ("REDERIVE_ON_ENCODE_CHANGE", None), "rederive_on_lower_effort": ("REDERIVE_ON_LOWER_EFFORT", None), "thumbnail_suffix": ("THUMBNAIL_SUFFIX", None),
    "scan_distance": ("SCAN_DISTANCE", None), "depth": ("DJXL_OUTPUT_DEPTH", None), "compression": ("TIFF_COMPRESSION", None), "export_marker": ("EXPORT_MARKER", None),
}
ALONE = {
    "strip": _only("bare", True), "no_md5": _only("sums", True), "no_verify": _only("unchecked", True),
    "use_matrix": lambda v, ns: v and ["matrix", os.path.basename(getattr(ns, "target_icc", None) or "")], "force_basic": _only("jxl_profile", True), "force_none": _only("no_profile", True),
    "allow_upscale": _only("larger", True), "eight_bit_distance": lambda v, ns: _eight(v), "resize_short": lambda v, ns: v and ["short", v], "resize_percent": lambda v, ns: v and ["percent", v],
    "rename_from": lambda v, ns: v and (["rename", v, ns.rename_to] if getattr(ns, "rename_to", "") else ["rename.out", v]), "output_name": lambda v, ns: v and ["folder", v], "output_suffix": lambda v, ns: v and ["folder", v],
    "exclude_folders": lambda v, ns: ["without", ", ".join(x.strip() for x in str(v).split(";") if x.strip())] if str(v).strip(" ;") else None, "auto_repair_jbrd": _only("repairs", True),
    "on_failed": _only("sent.failed", "send"), "on_left_out": _only("sent", "send"), "on_content_out": _only("sent", "send"),
    "new_export": _only("exported", "replace"), "exiftool_ignore_minor": _only("minor", True), "no_keep_smaller": _only("kept_larger", True),
    "on_unknown": _only("unknown", "convert"), "on_regeneration": _only("twice", "convert"), "jbrd_policy": _only("unpacked", "convert"),
    "provenance": lambda v, ns: ["same.content"] if v == "content" else ["same.unseen" if getattr(ns, "no_adopt_scan", False) else "same.adopt"] if v == "adopt" else None,
    "sharpen_sigma": lambda v, ns: ["sharp"], "sharpen_gain": lambda v, ns: ["sharp"], "sharpen_threshold": lambda v, ns: ["sharp"],
}
# ... but nothing by these where they do nothing: {the option: when it counts}. how: as in _counts.
ONLY_IF = {
    "new_export": lambda ns, d, how: d == "jpeg2jxl", "on_failed": lambda ns, d, how: d in ("tiff2jxl", "jpeg2jxl"), "on_left_out": lambda ns, d, how: d in ("tiff2jxl", "jpeg2jxl"),
    "on_content_out": lambda ns, d, how: d in ("tiff2jxl", "jpeg2jxl"), "no_md5": lambda ns, d, how: d == "jpeg2jxl" or how["back"], "auto_repair_jbrd": lambda ns, d, how: d == "jxl2jpeg" and not getattr(ns, "force_convert", False),
    "output_name": lambda ns, d, how: ns.mode in (1, 3), "output_suffix": lambda ns, d, how: ns.mode in (1, 2, 3), "allow_upscale": lambda ns, d, how: how["sized"],
    **dict.fromkeys(("sharpen_sigma", "sharpen_gain", "sharpen_threshold"), lambda ns, d, how: getattr(ns, "sharpen", "none") != "none"),
    **dict.fromkeys(("on_unknown", "on_regeneration", "jbrd_policy"), lambda ns, d, how: not how["derived"]),      # (a copy with other colours or another size is made whatever its photo is)
}
# What the card shows as the menu has it saved, and an expert flag typed by hand changes behind it: then the words themselves are shown.
TYPED = _words("""distance resize_long sharpen output_icc icc_profile to_srgb quality bit_depth format force_convert force_transcode from_jpeg from_jxl decode
    export_subfolder export_jxl_folder export_jpeg_folder export_marker keep_folders""")
# Of these nothing is said: the card shows them, they are the window's or the menu's words between programs, they
# change no file, or they do something only beside a delete, and with one nothing starts from here.
QUIET = set(_words("""input output help version mode workers export_subfolder export_jxl_folder export_jpeg_folder keep_folders dry_run staging sync distance effort
    verify_roundtrip format quality bit_depth icc_profile to_srgb output_icc resize_long sharpen delete_source delete_skipped on_imperfect summary_json no_preflight
    force_transcode force_convert from_jpeg from_jxl decode icc_cache_dir serve set_aside_look delete_confirm_off embed_thumbnail ram no_ram buffering warn_thumbnail_discard
    clear_icc_cache restamp_moved restamp_then_sync repair_jbrd answer only refresh_explorer_thumbnails overwrite no_overwrite_guard no_adopt_scan move_originals
    clean_staging target_icc rename_to undated_other_scene allow_incomplete_groups quick new_export_yes new_export_step links link"""))

DIRECTIONS = {"tiff2jxl": ENC, "jxl2tiff": DEC, "jpeg2jxl": TRA, "jxl2jpeg": TRA, "jxl2png": TRA, "jxl2jxl": REC}


def _counts(name, direction, lossy=True, derived=False, back=False):
    """Does this setting decide anything in such a work? derived: the copies have other colours or another size;
    back: a JPEG is only taken out of its JXL, or put into one, as it is."""
    if name == "ICC_PROBLEMATIC_SIZE_THRESHOLD":
        return False                                 # (only by the rule of ICC_PNG_STRATEGY, which has a sentence)
    if name == "SCAN_DISTANCE":
        return direction == "tiff2jxl"
    if name in ("DJXL_OUTPUT_DEPTH", "TIFF_COMPRESSION"):
        return direction == "jxl2tiff"
    if name in ("CJXL_MODULAR", "ICC_PNG_STRATEGY") or name == "SCAN_SCOPE" and direction == "tiff2jxl":
        return lossy
    if name == "COMPRESS_METADATA_BOXES":
        return direction == "jpeg2jxl"
    if name == "FORCE_CONTAINER_FOR_LOSSY":
        return direction == "jpeg2jxl" and not back
    if name == "JPEG_ORIENTATION":
        return direction == "jxl2jpeg" and not back
    if name in ("REDERIVE_ON_ENCODE_CHANGE", "REDERIVE_ON_LOWER_EFFORT"):
        return derived
    if name in ("ON_DOWNGRADE", "ON_SCAN") or direction == "jxl2jxl" and name in ("SCAN_SCOPE", "SCANNER_SOFTWARE"):
        return lossy and not derived
    return True


def _said(name, value, direction):
    """[the word of its sentence, what is named in it], or None."""
    if name == "SCAN_DISTANCE":
        return _scans(value)
    if name == "DJXL_OUTPUT_DEPTH":
        return ["back.8"] if value == 8 else None
    if name == "TIFF_COMPRESSION":
        return None                                  # (Convert shows it as chosen; no pixel hangs on it)
    w = word(name, value)
    if direction == "jxl2jxl" and w in ("scans.raw", "scans.list"):
        w += ".kept"                                 # (there a scan is one that is left as it is)
    if w == "note.software" and direction == "tiff2jxl":
        w += ".scan"                                 # (the encoder's own check takes the note for damage where a scan has a small preview)
    return [w, *([value] if w in ("marker", "small.name") else [])] if w else None


def _by_scans(l, scan):
    """What "only raw scans" means hangs on the distance of film scans: without loss, another distance, or (None: that of
    all the photos) nothing."""
    if scan is None or str(scan).lower() == "same":
        return [x for x in l if x and x[0] != "scans.raw"]
    return [["scans.raw.at", *x[1:]] if x[0] == "scans.raw" and float(scan) else x for x in l if x]


def _once(l):
    return [x for n, x in enumerate(l) if x and x not in l[:n]]


def of_run(child, ns, usual, direction, menu, flags=(), typed=None):
    """What a line of a preset does besides what its card shows. ns: its command as the script reads it, usual: a
    command without any option; menu: `standing` of these scripts; flags: what the wizard calls dangerous;
    typed: a command with nothing in it but what was typed by hand.
    {"own": [[word, ...]], "menu": the same for what the settings file has set and the line leaves as it is,
    "new": options this window does not know, "door": those of them that nothing starts with}."""
    given = {k: v for k, v in vars(ns).items() if v != getattr(usual, k, None)}
    distance = getattr(ns, "distance", None)
    sized = any(given.get(k) for k in ("resize_long", "resize_short", "resize_percent"))
    how = {"lossy": distance is None or distance > 0, "derived": bool(sized or given.get("output_icc") or given.get("sharpen", "none") != "none"), "back": bool(getattr(ns, "force_transcode", False))}
    own, set_, usually = [], set(), {n: v for s, n, _, v in (menu or {}).get("changed", ()) if s == child.__name__}
    for k, v in given.items():
        if k in STANDS_FOR:
            name, as_ = STANDS_FOR[k]
            v = as_[v] if as_ else v
            set_.add(name)
            shipped = usually[name] if name in usually else getattr(child, name, None)
            same = (str(v) == str(shipped) or name == "SCAN_DISTANCE" and _scans(v) == _scans(shipped)) if name != "EXPORT_MARKER" else True      # (its folders show the marker)
            if not same and _counts(name, direction, **how):
                own.append(_said(name, v, direction))
        elif k in ALONE and (k not in ONLY_IF or ONLY_IF[k](ns, direction, {**how, "sized": sized})):
            own.append(ALONE[k](v, ns))
    named = {a.dest: max(a.option_strings, key=len) for a in child.build_parser()._actions if a.option_strings}
    hand = [f"{named[k]} {'' if v is True else v}".strip() for k, v in vars(typed).items() if k in TYPED and v != getattr(usual, k, None)] if typed is not None else []
    if hand:
        own.append(["typed", ", ".join(hand)])
    new = [next(iter(sorted(a.option_strings, key=len, reverse=True)), a.dest) for a in child.build_parser()._actions if a.dest in given and a.dest not in STANDS_FOR and a.dest not in ALONE and a.dest not in QUIET]
    scan = getattr(ns, "scan_distance", None)
    scan = (menu or {}).get("scan", 0) if scan is None else scan
    return {"own": _once(_by_scans(own, scan)), "menu": of_settings(menu, direction, without=set_, scan=scan, **how), "new": _once(new), "door": [f for f in new if f in flags]}


def of_settings(menu, direction, without=(), scan=0, **how):
    """What the settings file has set and counts in a work of this direction. scan: the distance of film scans."""
    return _once(_by_scans([_said(n, v, direction) for s, n, v, _ in (menu or {}).get("changed", ()) if s == DIRECTIONS[direction] and n not in without and n != "EXPORT_MARKER" and _counts(n, direction, **how)], scan))


def union(some):
    """Of the lines of a preset what any of them does."""
    some = [x for x in some if x]
    return {k: _once([y for x in some for y in x[k]]) for k in ("own", "menu", "new", "door")} if some else None


# --- how it stands ----------------------------------------------------------------------------------

def matters(menu):
    """Has the settings file anything in it that a conversion of the window goes by?"""
    return bool(menu) and (menu["damaged"] or any(CLASS.get(n) not in ("asked", "speed") for _, n, _, _ in menu["changed"]))


# By these the encoder decides what a TIFF is and which files it becomes (probe.py: kinds).
READ_BY = _words("SCAN_SCOPE SCANNER_SOFTWARE MULTIPAGE_TIFF_MODE THUMBNAIL_MODE THUMBNAIL_DROP_SOFTWARE THUMBNAIL_SUFFIX")
_plain = lambda v: list(v) if isinstance(v, tuple) else v
_sum = lambda x: hashlib.sha256(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()[:16]


def standing(mods):
    """How the settings of these scripts stand, now that they are loaded. None: of an old jxl-photo.
      file, there   the settings file, and is there one
      damaged       it can't be read, so the scripts go by their own values
      unread        ... because nobody could open it just then, or when the scripts were loaded: it may be whole
      changed       [[script, name, value, the script's own]], only what really is another value
      ignored       [[script, name, why]]: "safety" (asked for each run, never taken from a file), "unknown", "value"
      said          of each of these its class, and its sentence ([word, what is named in it]) or None
      staged        the scripts that finish their files in a folder of their own first (TEMP2_DIR), which may be on another drive
      scan          the distance they give film scans; None: that of all the photos
      works         {direction: what of it counts there} for whoever has no photos yet
      set, reads    sums of all that decides what comes out, and of what decides what a TIFF is. A script
                    that was changed by hand changes them too, and so does a file that can't be read; a value
                    equal to the script's own does not, nor does what only changes the speed."""
    if not all(isinstance(getattr(m, "_SETTINGS_OVERLAY", None), dict) and hasattr(m, "_OVERLAY_SETTINGS") for m in mods):
        return None
    path = mods[0]._settings_overlay_path()
    out = {"file": str(path or ""), "there": bool(path and os.path.isfile(path)), "damaged": False, "unread": False, "changed": [], "ignored": []}
    out["staged"] = [m.__name__ for m in mods if getattr(m, "TEMP2_DIR", None)]
    values = {}
    for m in mods:
        s, own = m.__name__, m._SETTINGS_OVERLAY["script"]
        try:
            found = m._settings_overlay_section(path, s) or {}
        except (OSError, ValueError) as e:
            out["damaged"], found = True, {}
            out["unread"] = out["unread"] or isinstance(e, OSError)
        for n, v in found.items():
            if n in m._OVERLAY_SAFETY_SETTINGS:
                out["ignored"].append([s, n, "safety"])
            elif n not in m._OVERLAY_SETTINGS:
                out["ignored"].append([s, n, "unknown"])
            elif not m._overlay_value(m._OVERLAY_SETTINGS[n], v)[0]:
                out["ignored"].append([s, n, "value"])
            elif n not in m._SETTINGS_OVERLAY["applied"]:
                out["damaged"] = out["unread"] = True         # (it can be read now, and could not when this script was loaded)
        out["changed"] += [[s, n, _plain(getattr(m, n)), _plain(own.get(n))] for n in m._SETTINGS_OVERLAY["applied"] if getattr(m, n) != own.get(n)]
        values[s] = {n: _plain(getattr(m, n)) for n in m._OVERLAY_SETTINGS if CLASS.get(n) not in ("asked", "speed")}
        values[s].update({n: _plain(getattr(m, n)) for n in (*m._OVERLAY_SAFETY_SETTINGS, "EIGHT_BIT_DISTANCE", "EIGHT_BIT_LOSSLESS_UP_TO") if hasattr(m, n)})
    enc = next((m for m in mods if m.__name__ == ENC), None)
    out["scan"] = getattr(enc, "SCAN_DISTANCE", 0)
    out["said"] = [[CLASS.get(n, "files"), next(iter(_by_scans([_said(n, v, next((d for d, x in DIRECTIONS.items() if x == s), ""))], out["scan"])), None)] for s, n, v, _ in out["changed"]]
    out["works"] = {d: of_settings(out, d, scan=out["scan"]) for d in DIRECTIONS}
    mine = values.get(ENC, {})
    return {**out, "set": _sum([values, out["damaged"]]), "reads": _sum([[mine.get(n) for n in READ_BY], mine.get("SCAN_DISTANCE") is None])}


def touched(en, info, real, small, stem, changed):
    """Which of the encoder's settings that were changed make another thing of this TIFF than the script's own
    values would. Its pages were read already; nothing is read again. Two can hide each other: each is taken back by
    itself, and each is set by itself where all others are as usual. None are named where all of them together make
    the usual thing, and never none where they do not."""
    mine = {n: getattr(en, n) for n, _ in changed}
    usual = dict(changed)

    def by(values):
        for n, v in values.items():
            setattr(en, n, v)
        return en._scan_distance_applies(en._scan_kind(info)), en._planned_page_names(stem, real, small, page_info=info)
    try:
        is_, was = by(mine), by(usual)
        if is_ == was:
            return []
        out = [n for n in mine if by({**mine, n: usual[n]}) != is_ or by({**usual, n: mine[n]}) != was]
        some, before = dict(usual), was
        for n in () if out else mine:                # (three of them can hide each other even so: then those by which it becomes what it is, one after another)
            some[n] = mine[n]
            now = by(some)
            if now != before:
                out.append(n)
            before = now
        return out
    finally:
        for n, v in mine.items():
            setattr(en, n, v)


# --- what of it touches a conversion --------------------------------------------------------------------

def of_plan(menu, p, steps, done):
    """What the menu has set and counts for this very plan of Convert (convert.py): [[word, what is named in it, how many
    of the photos, 0 where that can't be counted]]. steps: how the file of a photo is made; done: is it known of all TIFFs what they are?"""
    if not menu or not menu["changed"]:
        return []
    kinds, out = {}, []
    for i, _, _ in p.todo:
        kinds.setdefault(i.kind, i)
    left = [i for i, why in p.notfor if why == SKIPPED]
    works = {}                                       # a script that writes the file itself -> the kinds it makes it of
    for k, i in kinds.items():
        s, words = steps(p.task, p.opts, i)[-1]
        works.setdefault(s[:-3], []).append((k, words))
    d = p.opts.get("d", 0)
    for s, name, value, _ in menu["changed"]:
        if s == ENC and left and name == "MULTIPAGE_TIFF_MODE":
            out.append(["pages.out", "", len(left) + sum(name in i.touch for i, _, _ in p.todo)])
            continue
        if s not in works or name in ("SCAN_DISTANCE", "DJXL_OUTPUT_DEPTH", "TIFF_COMPRESSION", "EXPORT_MARKER"):      # (their own places on the page say them)
            continue
        n, words = 0, works[s][0][1]
        direction = {ENC: "tiff2jxl", DEC: "jxl2tiff", REC: "jxl2jxl"}.get(s) or ("jxl2png" if "png" in words else "jxl2jpeg") if s != TRA or "--decode" in words else "jpeg2jxl"
        if s == ENC and name in READ_BY:
            if name == "SCAN_SCOPE" and (menu["scan"] if p.opts.get("scan") is None else p.opts["scan"]) == d:
                continue
            n = sum(name in i.touch for i, _, _ in p.todo) if done else 0      # (a part of them is no number)
            if not n and done:
                continue
        elif name == "THUMBNAIL_SUFFIX" or not _counts(name, direction, lossy=d > 0, derived=bool(p.opts.get("long") or p.opts.get("sharpen", "none") != "none" or p.opts.get("icc", "srgb") != "own"), back="--force-transcode" in words):
            continue
        elif name in ("REDERIVE_ON_ENCODE_CHANGE", "REDERIVE_ON_LOWER_EFFORT", "ON_SCAN"):
            continue                                 # (nothing that is there is made again, and a scan is always left alone)
        elif name == "VERIFY_STAGING_COPY" and s not in menu["staged"]:
            continue                                 # (nothing is moved from one drive to another then)
        elif name == "JPEG_ORIENTATION" and p.opts.get("turned") or name in ("ADD_JPEG_PREVIEW", "THUMBNAIL_HANDLING") and p.opts.get("preview"):
            continue                                 # (chosen on the page, whatever the menu says)
        elif name == "FORCE_CONTAINER_FOR_LOSSY" and not (d > 0 and any(k == "jpeg" for k, _ in works[s])):
            continue
        elif name == "THUMBNAIL_HANDLING" and not any(len(p.pages.get(i.id, ())) > 1 for i, _, _ in p.todo):
            continue                                 # (of pages that are not joined nobody can say here that they are some: that one is always said)
        scan = p.opts.get("scan")
        x = next(iter(_by_scans([_said(name, value, direction)], menu["scan"] if scan is None else scan)), None)
        if x:
            out.append([x[0], x[1] if len(x) > 1 else "", n])
    return _once(out)


SKIPPED = "why.pages_skipped"

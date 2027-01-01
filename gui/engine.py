"""The scripts and tools as child processes: every command line the window can
start is built here, and nothing here can delete, move or overwrite a file.
One page may have originals set aside, put back, and at last deleted (aside_cmd): its
commands have a gate of their own, and check() refuses them everywhere else. So has the
one that writes the new name of a folder into its masters (renamed_cmd).

The scripts run in their own serve mode where they have one (it refuses every
deleting option by itself); the recompressor, which has none, runs once per
photo and always gets an output folder.
"""
import json
import os
import re
import subprocess
import threading
from pathlib import Path

from . import options, paths, toolkit

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
NORMAL = getattr(subprocess, "NORMAL_PRIORITY_CLASS", 0)
LOW = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
LAST = getattr(subprocess, "IDLE_PRIORITY_CLASS", 0)       # low=LAST: only what nobody else wants of the processor

ENCODER = "jxl_tiff_encoder.py"
DECODER = "jxl_tiff_decoder.py"
TRANSCODER = "jxl_jpeg_transcoder.py"
RECOMPRESSOR = "jxl_recompressor.py"

FORBIDDEN = options.DOOR                             # how the options begin that a preset may not hold (presets.py)


class Refused(Exception):
    pass


def check(cmd):
    """The last gate before a script starts: a word that begins as an option does has to be one of
    those this window has for the scripts, letter by letter, with an answer it gives itself
    (options.py: SENT). Whatever is not there is refused, also what no script knows today."""
    words = [str(a) for a in cmd]
    for n, a in enumerate(words):
        if not a.startswith("-") or n == 1 and a == "--child":       # (the packed program, as a helper of its own: paths.child_command)
            continue
        if a not in options.SENT or options.SENT[a] and words[n + 1:n + 2] not in [[x] for x in options.SENT[a]]:
            raise Refused(f"not allowed from the window: {' '.join(words[n:n + 2])}")
    return cmd


def num(d):
    return f"{float(d):g}"


# The sharpening of a copy is one value everywhere: "none", "screen", "print", or somebody's own numbers,
# "own_RADIUS_AMOUNT_THRESHOLD" in pixels, per cent and levels of 255. So Compare, the run, the command and
# History carry the same, and no number is left behind when another one is chosen. (No colon: it becomes a part of a folder's name.)
SHARPENINGS = ("none", "screen", "print")
SHARP = ((0.3, 10, 2), (1, 300, 0), (0, 50, 0))      # of each number the least, the most, and its decimals: the scripts take a radius of 80, and an amount below 0, which blurs


def sharpening(v):
    """This value as it is written here, its numbers within SHARP; "none" for what is none."""
    if v in SHARPENINGS:
        return v
    m = re.fullmatch("own" + r"_([0-9]{1,6}(?:\.[0-9]{1,6})?)" * 3, v) if isinstance(v, str) else None
    return "own_" + "_".join(f"{min(most, max(least, round(float(x), n))):g}" for x, (least, most, n) in zip(m.groups(), SHARP)) if m else "none"


def sharpen_opts(v):
    """The words of the scripts for it. Their threshold is held against twice the difference of a pixel from its surroundings."""
    v = sharpening(v)
    if not v.startswith("own_"):
        return [] if v == "none" else ["--sharpen", v]
    radius, amount, level = map(float, v.split("_")[1:])
    return ["--sharpen", "screen", "--sharpen-sigma", num(radius), "--sharpen-gain", num(amount / 100), "--sharpen-threshold", num(round(2 * level / 255, 5))]


# --- command lines -------------------------------------------------------------

def start(script, lanes=1):
    """The beginning of a script's command line. lanes: how many like it work
    side by side; it is told so, and its cjxl takes its share of the cores
    (share.py). What follows is the same either way, and so is the file."""
    if lanes < 2:
        return paths.script_command(script)
    return paths.child_command("share") + [str(paths.SCRIPTS_DIR), str(int(lanes)), script]


def encoder_opts(d, e, as_asked=False, verify=False, every_page=False, scans=None):
    """TIFF -> JXL master. as_asked: the distance also for film scans and
    8-bit TIFFs (the comparison); otherwise the script's own protection stays.
    every_page: a missing small page of a scan is made too (probe.py: pages).
    scans: the distance of film scans; None: as the scripts' settings have it."""
    o = ["--mode", "0", "--distance", num(d), "--effort", str(int(e)), "--workers", "1",
         "--icc-cache-dir", str(paths.data_dir() / "icc-cache")]
    if as_asked:
        o += ["--scan-distance", "same", "--eight-bit-distance", "same"]
    elif scans is not None:
        o += ["--scan-distance", num(scans)]
    if verify:
        o += ["--verify-roundtrip"]
    if every_page:
        o += ["--thumbnail-mode", "include"]
    return o


def passing_opts():
    """TIFF -> the JXL in the passing folder that a copy is made from (convert.py: steps; compare.py: lossless). The window
    calls the copy "without loss" by it, and nobody keeps it: what the settings say of film scans, of 8 bits and of a
    note in the caption is about JXLs that stay."""
    return encoder_opts(0, 1, as_asked=True) + ["--encode-tag", "history"]


def jpeg_master_opts(e):
    """JPEG -> JXL, lossless: the same JPEG comes back byte for byte."""
    return ["--force-transcode", "--mode", "0", "--effort", str(int(e)), "--workers", "1"]


def pixels_to_jxl_opts(d, e):
    """JPEG or PNG -> a JXL of its pixels at a distance."""
    return ["--force-convert", "--mode", "0", "--distance", num(d), "--effort", str(int(e)),
            "--workers", "1"]


def copy_opts(quality, long_side=0, sharpen="none", bits=0, icc="sRGB", turned=""):
    """JXL -> JPEG, or a PNG of so many bits. icc: sRGB, AdobeRGB, a profile file
    (profiles.py), or None: the photo's own colours. turned: how the JPEG of a photo that lies on its side
    comes, "original" (as the camera wrote it, with its mark) or "upright"; "": as the scripts' settings have it."""
    o = ["--force-convert", "--decode", "--format", "png" if bits else "jpeg",
         *(["--to-srgb"] if icc == "sRGB" else ["--icc-profile", str(icc)] if icc else []), "--mode", "0",
         *(["--bit-depth", str(int(bits))] if bits else ["--quality", str(int(quality))]), "--workers", "1"]
    if long_side:
        o += ["--resize-long", str(int(long_side))]
    return o + sharpen_opts(sharpen) + (["--jpeg-orientation", turned] if turned and not bits else [])


def jpeg_back_opts():
    """JXL -> the JPEG inside it. Never the script's automatic choice, which
    would make a new, lossy JPEG of a master found on the way."""
    return ["--force-transcode", "--decode", "--mode", "0", "--workers", "1"]


def decoder_opts(bits=0, pack="", preview=""):
    """JXL -> TIFF in the master's own depth, profile and pixels; bits: in this depth.
    pack: zip, lzw or none, else as the scripts' settings have it. preview: "no": without any small
    picture as a page of its own, be it the decoder's or the one that the first TIFF had (Capture One writes one),
    which the decoder makes anew. The other pages of a scan stay. It never
    writes over a TIFF of another origin by itself; the window never gives it a
    folder where the name exists (convert.py)."""
    return ["--mode", "0", "--workers", "1", *(["--depth", str(int(bits))] if bits else []), *(["--compression", pack] if pack else []), *(["--no-preview", "--thumbnail-handling", "ignore"] if preview == "no" else [])]


def preset_cmd(folder, name, dry=True, rows=None):
    """A preset of the toolkit folder the user chose, run by the wizard there
    as at a prompt. Its own builder: what the preset holds is the user's (it
    syncs), and nothing but its name is ever added. dry: only to see what it
    would do. The other way is asked for in one place (routine.py). rows: the
    file that says which lines of its list are on (rows_file)."""
    if toolkit.release(folder)[1]:
        raise Refused("not a whole jxl-photo folder")
    return check_preset([paths.python_exe(), os.path.join(folder, toolkit.WIZARD), "--run-preset", name]
                        + (["--rows", str(rows)] if rows is not None else []) + (["--dry-run"] if dry else []))


ROWS = "rows.json"


def rows_file(folder, preset, run):
    """Written into the step's own folder of logs: the whole list as it was
    read, and the numbers of the lines that are on. The wizard compares it with
    its own reading, checks every line and runs these only, in this order; it refuses the file
    of another preset, and a list that changed since."""
    whole = preset.get("whole") or []
    if not run or len(whole) != len(preset["rows"]) or len(set(run)) != len(run) or not all(type(n) is int and 1 <= n <= len(whole) for n in run):
        raise Refused("these lines are not of this list")
    f = Path(folder) / ROWS
    f.write_text(json.dumps({"schema": 1, "preset": preset["name"], "list": whole, "run": run}), "utf-8")
    return f


def _is_rows(more):
    """The two words more that a preset may get: a file this window wrote."""
    if len(more) != 2 or more[0] != "--rows":
        return False
    f, home = Path(more[1]).resolve(), paths.logs_dir().resolve()
    return f.name == ROWS and home in f.parents and f.is_file()


def check_preset(cmd):
    """The last gate before a preset starts: these four words, with or without
    the lines that are on, with or without --dry-run, and no other.
    "--overwrite" is not among them."""
    more = cmd[4:-1] if cmd[4:] and cmd[-1] == "--dry-run" else cmd[4:]
    if len(cmd) < 4 or cmd[2] != "--run-preset" or more and not _is_rows(more) or \
            os.path.basename(cmd[1]) != toolkit.WIZARD or not isinstance(cmd[3], str) or \
            not cmd[3].strip() or cmd[3].startswith("-"):
        raise Refused("only a preset, by its name")
    return cmd


SETUP = ("add", "download", "prepare", "use", "as-it-comes", "forget")       # (not the PATH: that is about other programs)


def setup_cmd(do="", program="", value=""):
    """jxl-photo's own setup as another program sees it (programs.py): what
    runs, or one change of it. It asks before it does anything."""
    c = paths.script_command(toolkit.WIZARD) + ["setup", "--json"]
    if do:
        if do not in SETUP or program not in ("", "masters", "libjxl", "exiftool", "magick"):
            raise Refused(f"not allowed from the window: {do} {program}")
        c += ["--do", do] + (["--program", program] if program else []) + ([f"--value={value}"] if value else [])
    return c


def folders_cmd(folder, value=""):
    """The user's own jxl-photo: which commands of `preset --json` it knows, or
    its two folders put into another place (folders.py)."""
    if toolkit.release(folder)[1]:
        raise Refused("not a whole jxl-photo folder")
    return [paths.python_exe(), os.path.join(folder, toolkit.WIZARD), "preset", "--json"] + (["--do", "folders", f"--value={value}"] if value else [])


def preset_json_cmd(folder, do, was=""):
    """A preset with its list of one line, made or forgotten by jxl-photo's own
    command, whose words come through stdin (make.py). It has none that deletes
    a photo, moves or overwrites one."""
    if toolkit.release(folder)[1] or do not in ("save", "forget") or (do == "forget") != bool(re.fullmatch(r"[0-9a-f]{64}", str(was))):
        raise Refused(f"not allowed from the window: {do}")
    return [paths.python_exe(), os.path.join(folder, toolkit.WIZARD), "preset", "--json", "--do", do] + (["--was", was] if was else [])


def list_json_cmd(folder):
    """Folder lists read, checked and saved by jxl-photo's own command, whose words come
    through stdin (lists.py). It has none that deletes a photo, moves or overwrites one."""
    if toolkit.release(folder)[1]:
        raise Refused("not a whole jxl-photo folder")
    return [paths.python_exe(), os.path.join(folder, toolkit.WIZARD), "list", "--json"]


# What the page that frees space may start, and gui/aside.py alone asks for it: a
# preset looked at, photos of a look set aside, a folder of them put back.
# Deleting for good has two more: a look at one dated folder, and the photos of that
# look with the number a person typed. The only command of the window that deletes.
ASIDE_WORDS = {"set": "--set-aside", "back": "--set-aside-back"}
ERASE = "--set-aside-delete"


def aside_cmd(folder, do, what, script="", preset="", rows=None, out=None, typed=""):
    """The third builder, with a gate of its own (check_aside). what: the file the
    answer of a look goes to, the list of a press, or the folder to put back.
    script: whose photos they are. What the run does stands in the list. out: the file
    for the answer of a look at such a folder, or the list for a delete; typed: the
    number as the person wrote it, never one the window has counted."""
    if do == "look":
        c = [paths.python_exe(), os.path.join(folder, toolkit.WIZARD), "--run-preset", preset] + \
            (["--rows", str(rows)] if rows is not None else []) + ["--set-aside-look", str(what)]
    elif do == "erase_look":
        c = [paths.python_exe(), os.path.join(folder, script), ERASE, str(what), "--set-aside-look", str(out)]
    elif do == "erase":
        c = [paths.python_exe(), os.path.join(folder, script), ERASE, str(what), "--only", str(out), "--photos", typed]
    elif do in ASIDE_WORDS:
        c = [paths.python_exe(), os.path.join(folder, script), ASIDE_WORDS[do], str(what)]
    else:
        raise Refused(f"not allowed from the window: {do}")
    return check_aside(c)


def check_aside(cmd):
    """The last gate before originals may leave or come back: these shapes and no
    other, with a script of a whole jxl-photo that knows them, and a file this
    window wrote, or a dated folder with its journal."""
    if len(cmd) < 4 or not all(isinstance(a, str) and a.strip() for a in cmd) or cmd[0] != paths.python_exe():
        raise Refused("not a command of this page")
    folder, name = os.path.split(cmd[1])
    word, rest, ok = cmd[2], cmd[3:], False
    if name == toolkit.WIZARD:
        more = rest[1:-2]
        ok = word == "--run-preset" and len(rest) >= 3 and not rest[0].startswith("-") and (not more or _is_rows(more)) and \
            rest[-2] == "--set-aside-look" and _is_aside_file(rest[-1], "look")
    elif name in (ENCODER, TRANSCODER) and len(rest) == 1:
        ok = word == ASIDE_WORDS["set"] and _is_aside_file(rest[0], "press") and os.path.isfile(rest[0]) or \
            word == ASIDE_WORDS["back"] and _is_aside_folder(rest[0])
    elif name in (ENCODER, TRANSCODER) and word == ERASE and _is_aside_folder(rest[0]):
        ok = len(rest) == 3 and rest[1] == "--set-aside-look" and _is_aside_file(rest[2], "look") or \
            len(rest) == 5 and rest[1] == "--only" and _is_aside_file(rest[2], "press") and os.path.isfile(rest[2]) and \
            rest[3] == "--photos" and bool(re.fullmatch(r"[0-9]{1,9}", rest[4]))
    if not ok or toolkit.sets_aside(folder):
        raise Refused("not a command of this page")
    return cmd


def _is_aside_file(f, kind):
    """A file of this page's own, in its own folder, by the name it gives."""
    return os.path.isabs(f) and bool(re.fullmatch(kind + r"-\d{1,17}-\d{1,3}\.json", os.path.basename(f))) and \
        os.path.normcase(os.path.realpath(os.path.dirname(f))) == os.path.normcase(os.path.realpath(paths.aside_dir()))


def _is_aside_folder(f):
    """One dated folder of originals set aside, named whole."""
    return os.path.isabs(f) and os.path.normpath(f) == f and os.path.basename(os.path.dirname(f)).lower() == paths.ASIDE and \
        os.path.isfile(os.path.join(f, paths.ASIDE_JOURNAL))


# The one command that writes a note into masters that are there (renamed.py): the encoder's
# own way to mend the record of a folder that was renamed. It has no word that makes,
# replaces, moves or deletes a photo.
RENAMED = "--restamp-moved"


def renamed_cmd(out, only=None, folder="", preset="", rows=None, src="", dst=""):
    """The fourth builder, with a gate of its own (check_renamed). Of a preset: the wizard
    of its folder passes it on to the encoder, line by line. Without one: this program's
    encoder, for the TIFFs of `src` whose JXLs lie in `dst`. out: the file for the answer;
    only: the list of the photos that were shown."""
    if preset:
        c = [paths.python_exe(), os.path.join(folder, toolkit.WIZARD), "--run-preset", preset] + (["--rows", str(rows)] if rows is not None else []) + \
            [RENAMED, str(out)] + (["--only", str(only)] if only is not None else [])
    else:
        c = paths.script_command(ENCODER) + [str(src), str(dst), "--mode", "0", RENAMED, "--answer", str(out), "--only", str(only)]
    return check_renamed(c)


def check_renamed(cmd):
    """The last gate before a note is written into masters: these two shapes and no other,
    with files of this window's own."""
    ok = len(cmd) >= 6 and all(isinstance(a, str) and a.strip() for a in cmd) and cmd[0] == paths.python_exe()
    if ok and os.path.basename(cmd[1]) == toolkit.WIZARD:
        rest = cmd[4:]
        rest = rest[2:] if _is_rows(rest[:2]) else rest
        ok = cmd[2] == "--run-preset" and not cmd[3].startswith("-") and not toolkit.mends(os.path.dirname(cmd[1])) and len(rest) in (2, 4) and \
            rest[0] == RENAMED and _is_renamed_file(rest[1], "answer", "jsonl") and (len(rest) == 2 or rest[2] == "--only" and _is_renamed_file(rest[3], "only", "json"))
    elif ok:
        ok = cmd[:2] == paths.script_command(ENCODER) and len(cmd) == 11 and all(os.path.isabs(f) and os.path.isdir(f) for f in cmd[2:4]) and \
            cmd[4:8] == ["--mode", "0", RENAMED, "--answer"] and cmd[9] == "--only" and _is_renamed_file(cmd[8], "answer", "jsonl") and _is_renamed_file(cmd[10], "only", "json")
    if not ok:
        raise Refused("not a command that writes a new name down")
    return cmd


def _is_renamed_file(f, kind, ext):
    """A file in the folder of renamed.py, by the name it gives; a list has to be there."""
    return os.path.isabs(f) and bool(re.fullmatch(rf"{kind}-\d{{1,20}}-\d{{1,4}}\.{ext}", os.path.basename(f))) and (kind == "answer" or os.path.isfile(f)) and \
        os.path.normcase(os.path.realpath(os.path.dirname(f))) == os.path.normcase(os.path.realpath(paths.renamed_dir()))


def exported_cmd(folder, src, out, e, lanes, marker, n=None):
    """JPEGs that were exported again (exported.py): the transcoder's own way for one line of a routine, as the wizard would
    start it, with the option that sets the older JXL aside whole. n: a yes to so many, and none when there are
    more; None: only to see which. A gate of its own."""
    from .exported import FAR
    return check_exported([paths.python_exe(), os.path.join(folder, TRANSCODER), str(src), str(out), "--mode", "2", "--workers", str(int(lanes)), "--summary-json", "--export-marker", marker, "--keep-folders", "--sync",
                           "--effort", str(int(e)), "--force-transcode", "--new-export", "replace"] + (["--new-export-yes", "999999999", "--dry-run"] if n is None else ["--new-export-yes", str(int(n) + FAR), "--new-export-step", f"{FAR}:0"]))


def check_exported(cmd):
    """The last gate before older JXLs may be set aside for new ones: these two shapes and no other."""
    from .exported import FAR
    ok = len(cmd) in (21, 22) and all(isinstance(a, str) and a.strip() for a in cmd) and cmd[0] == paths.python_exe() and os.path.basename(cmd[1]) == TRANSCODER and toolkit.new_exports(os.path.dirname(cmd[1])) and \
        all(os.path.isabs(f) and os.path.isdir(f) for f in cmd[2:4]) and cmd[4:7] == ["--mode", "2", "--workers"] and cmd[8:10] == ["--summary-json", "--export-marker"] and not cmd[10].startswith("-") and \
        cmd[11:14] == ["--keep-folders", "--sync", "--effort"] and cmd[15:18] == ["--force-transcode", "--new-export", "replace"] and all(re.fullmatch(r"[1-9][0-9]?", cmd[i]) for i in (7, 14)) and cmd[18] == "--new-export-yes"
    if not ok or not (cmd[19:] == ["999999999", "--dry-run"] or cmd[20:] == ["--new-export-step", f"{FAR}:0"] and re.fullmatch(r"[0-9]{7}", cmd[19]) and int(cmd[19]) > FAR):
        raise Refused("not a command for JPEGs exported again")
    return cmd


def event_cmd(folder, do):
    """An event that got another name (event_name.py): jxl-photo's own command looks for it, or gives
    its JXL folders the new name. All its words come through stdin; it has none that makes, deletes or
    writes over a photo, and it looks at every file anew before it moves one."""
    if do not in ("look", "give") or not toolkit.names_events(folder):
        raise Refused(f"not allowed from the window: {do}")
    return [paths.python_exe(), os.path.join(folder, toolkit.WIZARD), "renamed", "--json", "--do", do]


def care_cmd(folder, out, lanes, quick=False):
    """The looks at the JXLs of a folder (gui/care.py). quick: at the boxes of each, no program asked. Else: each
    packed JPEG made again in memory by the transcoder's audit. That word repairs too, so it stands behind a gate of its own."""
    return check_care(paths.script_command(TRANSCODER) + [str(folder), "--repair-jbrd", "--dry-run", "--answer", str(out), "--workers", str(int(lanes))] + ["--quick"] * quick)


def check_care(cmd):
    """The last gate before those looks: this shape and no other, never without
    --dry-run, and the answer goes into the window's own folder."""
    n = len(paths.script_command(TRANSCODER))
    a = cmd[n:]
    a = a[:-1] if a[7:] == ["--quick"] else a
    if cmd[:n] != paths.script_command(TRANSCODER) or len(a) != 7 or a[1:4] != ["--repair-jbrd", "--dry-run", "--answer"] or a[5] != "--workers" or \
            not re.fullmatch(r"[1-9][0-9]?", a[6]) or not os.path.isabs(a[0]) or not os.path.isdir(a[0]) or os.path.basename(a[4]) not in ("answer.jsonl", "quick.jsonl") or \
            os.path.exists(a[4]) or os.path.normcase(os.path.realpath(os.path.dirname(os.path.dirname(a[4])))) != os.path.normcase(os.path.realpath(paths.data_dir() / "care")):
        raise Refused("not a look at finished JXLs")
    return cmd


def sound_cmd(lanes):
    """Do these JXLs still open, are their pictures what they were (gui/sound.py)? It only reads."""
    return paths.child_command("sound") + [str(paths.SCRIPTS_DIR), str(int(lanes))]


# The one press that writes into finished JXLs (in_order.py): two scripts share the work, each
# for its kind of file, by a list that says of each file what may be done to it.
IN_ORDER = {"packed": (TRANSCODER, "--repair-jbrd"), "other": (RECOMPRESSOR, "--refresh-explorer-thumbnails")}


def order_cmd(kind, folder, press, lanes):
    """The fifth builder, with a gate of its own. press: the folder of this press, where its list lies and its answer will."""
    script, word = IN_ORDER[kind]
    return check_order(paths.script_command(script) + [str(folder), word, "--only", os.path.join(press, f"list-{kind}.json"), "--answer", os.path.join(press, f"answer-{kind}.jsonl"), "--workers", str(int(lanes))])


def check_order(cmd):
    """The last gate before finished JXLs are written: these two shapes and no other, a list of this
    window's own that is there, and an answer beside it that is not."""
    for kind, (script, word) in IN_ORDER.items():
        n = len(paths.script_command(script))
        a = cmd[n:]
        if cmd[:n] == paths.script_command(script) and len(a) == 8 and [a[1], a[2], a[4], a[6]] == [word, "--only", "--answer", "--workers"] and re.fullmatch(r"[1-9][0-9]?", a[7]) and \
                os.path.isabs(a[0]) and os.path.isdir(a[0]) and os.path.dirname(a[3]) == os.path.dirname(a[5]) and os.path.isfile(a[3]) and not os.path.exists(a[5]) and \
                [os.path.basename(a[3]), os.path.basename(a[5])] == [f"list-{kind}.json", f"answer-{kind}.jsonl"] and \
                os.path.normcase(os.path.realpath(os.path.dirname(os.path.dirname(a[3])))) == os.path.normcase(os.path.realpath(paths.in_order_dir())):
            return cmd
    raise Refused("not a command that puts JXLs in order")


def first_cmd(folder, program, word):
    """The user's own program that a step starts before its preset. gui/first.py
    asks everything again in its own process, and runs nothing it is not sure of."""
    if toolkit.first_ready(folder, program, word)[1]:
        raise Refused(f"not allowed: {program}")
    return paths.child_command("first") + [str(folder), program, word]


def recompress_cmd(src, out_dir, d, e, icc=None, long_side=0, sharpen="none", as_asked=False, lanes=1, shrinks=False):
    """JXL -> JXL into out_dir. Without an output folder this script would
    replace the photo, so one that is missing or the photo's own is refused.
    as_asked: the distance that was asked, whatever the photo is (the
    comparison, for what Convert would leave alone). Otherwise the script's own rules decide, and it may leave a
    photo alone; only a JPEG inside the JXL is answered for, because a copy of
    one is wanted here, and that a scan without loss is left out and not copied
    whole. shrinks: the copy has fewer pixels, so that the photo was compressed
    before is no reason to leave it alone."""
    if not out_dir or os.path.normcase(os.path.abspath(out_dir)) == \
            os.path.normcase(os.path.dirname(os.path.abspath(src))):
        raise Refused("the recompressor needs an output folder of its own")
    return check(start(RECOMPRESSOR, lanes) + [str(src), str(out_dir)] + recompress_opts(d, e, icc, long_side, sharpen, as_asked, shrinks))


def recompress_opts(d, e, icc=None, long_side=0, sharpen="none", as_asked=False, shrinks=False):
    """What stands behind the photo and the folder there."""
    c = ["--mode", "0", "--distance", num(d), "--effort", str(int(e)),
         "--workers", "1", "--summary-json", "--no-preflight", "--jbrd-policy", "convert",
         "--no-rederive-on-encode-change"]         # what is there already stays
    if not as_asked:
        c += ["--on-scan", "skip"] + (["--on-downgrade", "convert", "--on-regeneration", "convert"] if shrinks else [])
    if as_asked:
        c += ["--no-keep-smaller", "--on-downgrade", "convert", "--on-regeneration", "convert",
              "--on-unknown", "convert", "--on-scan", "convert"]
    if icc:
        c += ["--output-icc", icc]
    if long_side:
        c += ["--resize-long", str(int(long_side))]
    return c + sharpen_opts(sharpen)


def cjxl_crop_cmd(d, e, threads=0, masters=False, size=False):
    """What the encoder hands to cjxl for a lossy or lossless page, for a part
    of the photo. Lossless pixels are the same at any effort, so it is quick,
    unless its size is what is asked for: 8 bits kept as 16 take three times
    the room at a low effort.
    masters: of a TIFF, which may have a libjxl of its own (programs.py)."""
    c = [paths.tool("cjxl", masters) or "cjxl", "-", "-", "-d", num(d),
         "--effort", str(int(e) if float(d) > 0 or size else min(int(e), 2)), "--quiet"]
    if float(d) > 0:
        c.append("--container=1")
    if threads:
        c += ["--num_threads", str(threads)]
    return c


def butteraugli_cmd(original, result, map_file):
    return [paths.tool("butteraugli_main") or "butteraugli_main", original, result, "--rawdistmap", map_file]


def ssimulacra2_cmd(original, result):
    return [paths.tool("ssimulacra2") or "ssimulacra2", original, result]


# --- children -------------------------------------------------------------------

class _Job:
    """A Windows job object: whatever is in it ends when this process ends,
    however it ends, so no cjxl is ever left behind."""

    def __init__(self):
        self.h, self.lock = None, threading.Lock()
        if os.name != "nt":
            return
        import ctypes
        from ctypes import wintypes as w

        class Basic(ctypes.Structure):
            _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", w.DWORD),
                        ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("e", w.DWORD),
                        ("f", ctypes.c_size_t), ("g", w.DWORD), ("h", w.DWORD)]

        class Ext(ctypes.Structure):
            _fields_ = [("Basic", Basic), ("io", ctypes.c_uint64 * 6), ("m", ctypes.c_size_t * 4)]
        k = self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateJobObjectW.restype = w.HANDLE
        k.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]
        k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
        k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
        k.TerminateJobObject.argtypes = [w.HANDLE, w.UINT]
        k.CloseHandle.argtypes = [w.HANDLE]
        self.h = k.CreateJobObjectW(None, None)
        info = self.info = Ext()
        info.Basic.LimitFlags = 0x2000                       # KILL_ON_JOB_CLOSE
        k.SetInformationJobObject(self.h, 9, ctypes.byref(info), ctypes.sizeof(info))

    def priority(self, which):
        """Another priority class for everything in the job, at once: what runs, what
        that starts later, and what it put into jobs of its own."""
        with self.lock:
            if self.h:
                import ctypes
                self.info.Basic.LimitFlags = 0x2020          # and PRIORITY_CLASS
                self.info.Basic.g = which
                self.k.SetInformationJobObject(self.h, 9, ctypes.byref(self.info),
                                               ctypes.sizeof(self.info))

    def add(self, proc):
        if self.h:
            self.k.AssignProcessToJobObject(self.h, int(proc._handle))

    def running(self):
        """How many processes are alive in it (0 when that can't be told)."""
        if not self.h:
            return 0
        import ctypes
        info = (ctypes.c_uint32 * 12)()        # JOBOBJECT_BASIC_ACCOUNTING_INFORMATION
        ok = self.k.QueryInformationJobObject(ctypes.c_void_p(self.h), 1, info,
                                              ctypes.sizeof(info), None)
        return info[10] if ok else 0           # ActiveProcesses

    def pids(self):
        """The process numbers in it; None when that can't be told."""
        if not self.h:
            return None
        import ctypes
        info = (ctypes.c_size_t * 4097)()      # JOBOBJECT_BASIC_PROCESS_ID_LIST: two numbers, then the list
        ok = self.k.QueryInformationJobObject(ctypes.c_void_p(self.h), 3, info, ctypes.sizeof(info), None)
        return set(info[1:1 + (info[0] >> 32)]) if ok else None

    def end(self):
        with self.lock:                        # stopped and finished at the same moment: closed once
            h, self.h = self.h, None
        if h:
            self.k.TerminateJobObject(h, 1)
            self.k.CloseHandle(h)


class Child:
    """A process and everything it starts, ended together by kill(). crew: those it
    belongs to, which have one priority."""

    def __init__(self, cmd, low=False, env=None, crew=None, **kw):
        self.job = _Job()
        self.killed = False
        self.crew = crew

        def start(low):
            self.p = subprocess.Popen([str(c) for c in cmd], creationflags=NO_WINDOW | (LOW if low is True else low),
                                      env=env or paths.child_env(), **kw)
            self.job.add(self.p)
        crew.start(self, start) if crew else start(low)

    def kill(self):
        self.killed = True
        self.job.end()
        try:
            self.p.kill()
        except OSError:
            pass

    def hurry(self):
        """Work done ahead is wanted now."""
        self.job.priority(NORMAL)

    def pids(self):
        return self.job.pids() or set()

    def done(self):
        self.job.end()
        if self.crew:
            self.crew.all.discard(self)


class Crew:
    """The children of one run, all at one priority: also what they start themselves,
    and those that begin after it was changed."""

    def __init__(self, priority=NORMAL):
        self.priority, self.all, self.lock, self.ended = priority, set(), threading.Lock(), False

    def start(self, child, begin):
        with self.lock:                        # none slips through while it is changed
            if self.ended:
                raise InterruptedError
            begin(self.priority)
            child.job.priority(self.priority)
            self.all.add(child)

    def end(self):
        """All of them at once, and none after it."""
        with self.lock:
            self.ended = True
            for c in list(self.all):
                c.kill()

    def turn(self, priority):
        with self.lock:
            self.priority = priority
            for c in list(self.all):
                c.job.priority(priority)

    def pids(self):
        return set().union(*(c.job.pids() or () for c in list(self.all)))      # (without the lock: a program that is slow to start holds it, and a run asks before each photo)


class _Slot(list):
    """A holder that knows its group: a child that starts while the group is
    being stopped would be missed otherwise."""
    many = None


class Many:
    """The children of one piece of work done side by side, stopped as one."""

    def __init__(self, n):
        self.holders, self.killed = [_Slot([None]) for _ in range(n)], False
        for h in self.holders:
            h.many = self

    def kill(self):
        self.killed = True
        for h in self.holders:
            c = h[0]
            if c:
                c.kill()

    def hurry(self):
        for h in self.holders:
            c = h[0]
            if c:
                c.hurry()

    def pids(self):
        return set().union(*(c.pids() for c in [h[0] for h in self.holders] if c))


class Held:
    """The place of one program at a time, [0], for work that takes several of them, one after
    another. A stop or a hurry counts for the ones that begin after it too: between two there
    is none that could be told."""
    many = None

    def __init__(self):
        self.child, self.killed, self.hurried = None, False, False

    def __getitem__(self, i):
        return self.child

    def __setitem__(self, i, child):
        self.child = child                         # first this, then the look at the marks: kill() does it the other way round
        if child is not None and self.killed:
            child.kill()
        elif child is not None and self.hurried:
            child.hurry()

    def kill(self):
        self.killed = True
        c = self.child
        if c is not None:
            c.kill()

    def hurry(self):
        self.hurried = True
        c = self.child
        if c is not None:
            c.hurry()

    def pids(self):
        c = self.child
        return c.pids() if c is not None else set()


def run_bytes(cmd, data, holder=None, cwd=None, low=False):
    """A tool fed through stdin; its stdout. holder[0] is the Child meanwhile."""
    c = Child(cmd, low=low, stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,
              stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd)
    if holder is not None:
        holder[0] = c
        if getattr(holder, "many", None) and holder.many.killed:
            c.kill()
    try:
        out, err = c.p.communicate(data)
    finally:
        c.done()
        if holder is not None:
            holder[0] = None
    if c.killed:
        raise InterruptedError
    if c.p.returncode:
        raise RuntimeError(err.decode("utf-8", "replace").strip()[-300:]
                           or f"{Path(cmd[0]).stem} failed")
    return out


def _how(p):
    """The exit code of a child that said nothing: 1 is what somebody gives who ends it from outside."""
    try:
        n = p.wait(5) & 0xffffffff
    except subprocess.TimeoutExpired:
        return "no exit code yet"
    return f"exit code {n if n < 1 << 16 else hex(n)}"


class Serve:
    """One script in serve mode: a process that does one job at a time."""
    before, _log = None, ""                    # the logs that were there when it began; its own, once it is found

    def __init__(self, script, opts, low=False, pages=None, lanes=1, programs=None, crew=None, settings=None):
        """pages: a file that lists the JXLs the decoder may take (pages.py).
        lanes: how many work side by side (start()). programs, settings: _with()."""
        self.script, self.opts = script, list(opts)
        begin = start(script, lanes) if pages is None else \
            paths.child_command("pages") + [str(paths.SCRIPTS_DIR), str(pages)]
        cmd = check(begin + ["--serve"] + self.opts)
        paths.logs_dir().mkdir(parents=True, exist_ok=True)
        self.before = _logs(script)
        self.child = Child(cmd, low=low, env=_with(programs, settings), crew=crew, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True, encoding="utf-8")
        self._err = []
        threading.Thread(target=self._drain, daemon=True).start()
        self.n = 0
        self.ready = False

    def _drain(self):
        for line in self.child.p.stderr:
            self._err = (self._err + [line.strip()])[-6:]

    def _line(self):
        s = self.child.p.stdout.readline()
        if not s:
            if self.child.killed:
                raise InterruptedError
            raise RuntimeError(" ".join(self._err)[-400:] or f"{self.script} ended ({_how(self.child.p)})")
        return json.loads(s)

    def job(self, src, out_dir):
        """The script's answer: {"exit", "outputs", "error", "not_perfect"}."""
        if not self.ready:
            self._line()
            self.ready = True
        self.n += 1
        try:
            self.child.p.stdin.write(json.dumps(
                {"id": str(self.n), "input": str(src), "output": str(out_dir)}) + "\n")
            self.child.p.stdin.flush()
        except OSError:
            if self.child.killed:
                raise InterruptedError
        return self._line()

    @property
    def alive(self):
        return self.child.p.poll() is None and not self.child.killed

    def log(self):
        self._log = self._log or find_log(self.script, self.child.p.pid, self.before)
        return self._log

    def said(self):
        """What the log says about the last job: some of the script's proofs
        are only there."""
        try:
            text = Path(self.log()).read_text("utf-8", "replace")
        except OSError:
            return ""
        a, b = text.find(f"serve job {self.n}: "), text.rfind(f"serve job {self.n}: exit")
        return text[a:b] if 0 <= a < b else ""

    def close(self):
        """Let it end by itself (its input is over); a job under way finishes."""
        try:
            self.child.p.stdin.close()
            self.child.p.wait(timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            self.child.kill()
        self.child.done()

    def kill(self):
        self.child.kill()

    def hurry(self):
        self.child.hurry()

    def pids(self):
        return self.child.pids()


def _logs(script):
    """The names of the logs a script has written so far."""
    try:
        return set(os.listdir(paths.logs_dir() / Path(script).stem))
    except OSError:
        return set()


def find_log(script, pid, before=None):
    """The log of one process, "" when there is none. Its name ends with the number of the
    process, and Windows gives a number again: a log that was there before the process began
    (before) is another one's, whatever it says, and so is one that came after its own."""
    own = re.compile(rf"\d{{8}}_\d{{6}}_{pid}(_\d+)?\.log")
    mine = sorted(n for n in _logs(script) if own.fullmatch(n) and n not in (before or ()))
    return str(paths.logs_dir() / Path(script).stem / (mine[-1] if before is None else mine[0])) if mine else ""


def _with(programs, settings=None):
    """The environment of a script. programs: the file of a choice it takes in the
    place of jxl-photo's own ("": none); None: jxl-photo's own, as it is now. settings:
    a file in the place of the user's own for the scripts, with all of it in it (pace.py)."""
    more = {k: v for k, v in (("JXLPHOTO_PROGRAMS", programs), ("JXLPHOTO_SETTINGS", settings)) if v is not None}
    return dict(paths.child_env(), **more) if more else None


def run_recompressor(src, out_dir, d, e, holder=None, low=False, programs=None, crew=None, settings=None, **kw):
    """The same answer a serve job gives, from one run of the recompressor."""
    before = set(os.listdir(out_dir))
    c = Child(recompress_cmd(src, out_dir, d, e, **kw), low=low, env=_with(programs, settings), crew=crew, stdin=subprocess.DEVNULL,
              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
              errors="replace")
    if holder is not None:
        holder[0] = c
        if getattr(holder, "many", None) and holder.many.killed:
            c.kill()
    out, _ = c.p.communicate()
    c.done()
    if holder is not None:
        holder[0] = None
    if c.killed:
        raise InterruptedError
    m = re.search(r"^##JXLSUM## (.*)$", out, re.M)
    s = json.loads(m.group(1)) if m else {}
    errors = [ln.split("ERROR |", 1)[1].strip() for ln in out.splitlines() if "ERROR |" in ln]
    notes = s.get("not_perfect", [])
    if not c.p.returncode and s.get("skipped") and not notes:      # it says why in its own words only
        said = [ln.split("INFO |", 1)[1].strip() for ln in out.splitlines()
                if "INFO |" in ln and "skipped:" in ln]
        notes = [{"reason": (said or ["skipped"])[-1]}]
    return {"exit": c.p.returncode, "outputs": sorted(set(os.listdir(out_dir)) - before),
            "error": " | ".join(errors[:2]) if c.p.returncode else "",
            "copied": any(k.startswith("copied") and v for k, v in (s.get("extras") or {}).items()), "not_perfect": notes, "log": s.get("log", "")}


class Probe:
    """gui/probe.py: questions only the scripts themselves can answer (would
    this profile be embedded, is this TIFF a film scan, are the settings safe).
    only: the one question it is for, so it need not load all the scripts."""

    def __init__(self, only=""):
        self.child, self.lock, self.only, self.ended = None, threading.Lock(), [only] if only else [], False

    def ask(self, **q):
        with self.lock:
            if self.child is None or self.child.p.poll() is not None:
                self.child = Child(paths.child_command("probe") + [str(paths.SCRIPTS_DIR), *self.only],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
            if self.ended:
                self.child.kill()
                raise RuntimeError("the probe was ended")
            self.child.p.stdin.write(json.dumps(q) + "\n")
            self.child.p.stdin.flush()
            s = self.child.p.stdout.readline()
            if not s:
                raise RuntimeError(f"the probe ended ({_how(self.child.p)})")
            r = json.loads(s)
            if "error" in r:
                raise RuntimeError(r["error"])
            return r

    def rest(self):
        """Ends the program after its present answer; the next question starts
        it anew (with the folder for passing files that is used then)."""
        with self.lock:
            if self.child:
                self.child.kill()
            self.child = None

    def end(self):
        """At once and for good, also when its program is just being started."""
        self.ended = True
        self.close()

    def close(self):
        if self.child:
            self.child.kill()


probe = Probe()

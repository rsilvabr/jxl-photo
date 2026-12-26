#!/usr/bin/env python3
"""docs/settings.md against the code: the skeleton, and the check.

    python tools/settings_doc.py --skeleton     the mechanical columns of every
                                                setting and flag, as Markdown
    python tools/settings_doc.py --check        what docs/settings.md and the
                                                "Settings" tables of the four
                                                script pages miss or get wrong
                                                (exit 1 when something does)

Plan AI_tools/261201_Fable_plan_docs-architecture.md, section 8.2. The page is
written by hand (what a setting does and where it is explained do not come out
of the code); this reads what does come out of it:

  * the settings: every UPPERCASE name a backend assigns at the top level
    before `_SETTINGS_OVERLAY_FILE` (its settings block), less the marker
    constants (`*_PREFIX`, `*_FLAG`, `*_MARKER` that the overlay does not take,
    `TOOLKIT_*`) and the few internal names of `NOT_SETTINGS`;
  * each one's default: the value of the module imported with
    JXLPHOTO_SETTINGS="" (no overlay), in a Python process of its own, so a
    test that changed a module's globals cannot change what is compared;
  * "Where": `overlay` (in the script's `_OVERLAY_SETTINGS`), `safety` (in its
    `_OVERLAY_SAFETY_SETTINGS`: never read from the settings file) or `script`
    (only at the top of the script); `flag` for an option with no setting;
  * the flags of each backend's `build_parser()` and of the wizard's
    (`jxl_photo.py`: `_main` and `setup`, read from the source, never run).

tests/test_settings_doc.py uses the same functions. Nothing here writes a file.
"""

import argparse
import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SETTINGS_PAGE = REPO / "docs" / "settings.md"

# (letter, module, script page) — the letters of the page's "Scripts" column.
BACKENDS = [
    ("E", "jxl_tiff_encoder", "docs/README_jxl_tiff_encoder.md"),
    ("D", "jxl_tiff_decoder", "docs/README_jxl_tiff_decoder.md"),
    ("T", "jxl_jpeg_transcoder", "docs/README_jxl_jpeg_transcoder.md"),
    ("R", "jxl_recompressor", "docs/README_jxl_recompressor.md"),
]
WIZARD = ("W", "jxl_photo")
LETTERS = [b[0] for b in BACKENDS] + [WIZARD[0]]
SCRIPT_OF = {b[0]: b[1] + ".py" for b in BACKENDS}
SCRIPT_OF[WIZARD[0]] = WIZARD[1] + ".py"

# Assigned in the settings block but not settings (plan, section 8.2).
NOT_SETTINGS = {"GUARD_DOC_URL", "COPY_DOC_URL", "ERROR_SUFFIX", "MAGICK_AVAILABLE", "REDUCED_CODES"}
_MARKER_NAME = re.compile(r"_(PREFIX|FLAG|MARKER)$")
_UPPER = re.compile(r"[A-Z][A-Z0-9_]*")
# argparse's own option, in every parser.
IGNORED_FLAGS = {"--help"}
WHERE_WORDS = ("overlay", "safety", "script", "flag")
COLUMNS = ("Setting", "Flag", "Scripts", "Default", "What it does", "Where", "More")


# --- What the code says ---------------------------------------------------

def _block_names(tree):
    """UPPERCASE names assigned at the top level before _SETTINGS_OVERLAY_FILE."""
    names = []
    for node in tree.body:
        targets = (node.targets if isinstance(node, ast.Assign)
                   else [node.target] if isinstance(node, ast.AnnAssign) else [])
        if any(isinstance(t, ast.Name) and t.id == "_SETTINGS_OVERLAY_FILE" for t in targets):
            return names
        for t in targets:
            if isinstance(t, ast.Name) and _UPPER.fullmatch(t.id) and t.id not in names:
                names.append(t.id)
    raise ValueError("no _SETTINGS_OVERLAY_FILE at the top level")


def _flag_defaults_in_source(tree):
    """flag -> True when its add_argument() default is a literal (or absent),
    False when it is computed (a setting, a function call)."""
    out = {}
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "add_argument"):
            continue
        flags = [a.value for a in node.args
                 if isinstance(a, ast.Constant) and isinstance(a.value, str)
                 and a.value.startswith("--")]
        literal = True
        for kw in node.keywords:
            if kw.arg == "default":
                try:
                    ast.literal_eval(kw.value)
                except ValueError:
                    literal = False
        for f in flags:
            out[f] = out.get(f, True) and literal
    return out


def _shares_a_word(dest, setting):
    """`if args.dry_run: EXPLORER_THUMBNAIL = ...` is no flag of that setting."""
    words = set(setting.lower().split("_")) - {"no", "on", "off", "to"}
    return bool(words & (set(dest.lower().split("_")) - {"no", "on", "off", "to"}))


def _flag_settings_in_source(tree, settings, dest_of):
    """flag -> setting it sets: `default=SETTING` in its add_argument(), an
    assignment `SETTING = ... args.<dest> ...` with that one `args.` read, or
    `if args.<dest>: SETTING = ...`. A hint for the writer, not checked."""
    flag_of_dest = {}
    for flag, dest in dest_of.items():
        flag_of_dest.setdefault(dest, flag)

    def args_reads(node):
        return {n.attr for n in ast.walk(node)
                if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)
                and n.value.id == "args"}

    out = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.If):
            reads = args_reads(node.test)
            dest = next(iter(reads)) if len(reads) == 1 else None
            flag = flag_of_dest.get(dest)
            if flag:
                for stmt in node.body:
                    if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 \
                            and isinstance(stmt.targets[0], ast.Name) \
                            and stmt.targets[0].id in settings \
                            and _shares_a_word(dest, stmt.targets[0].id):
                        out.setdefault(flag, stmt.targets[0].id)
            continue
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "add_argument"):
            for kw in node.keywords:
                if kw.arg == "default" and isinstance(kw.value, ast.Name) \
                        and kw.value.id in settings:
                    for a in node.args:
                        if isinstance(a, ast.Constant) and str(a.value).startswith("--"):
                            out.setdefault(a.value, kw.value.id)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 \
                and isinstance(node.targets[0], ast.Name) and node.targets[0].id in settings:
            reads = {n.attr for n in ast.walk(node.value)
                     if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)
                     and n.value.id == "args"}
            if len(reads) == 1:
                flag = flag_of_dest.get(reads.pop())
                if flag:
                    out.setdefault(flag, node.targets[0].id)
    return out


def _dump_backend(module):
    """Run in the child process: the facts of one backend, JSON-ready."""
    mod = __import__(module)
    src = (REPO / f"{module}.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    overlay = set(mod._OVERLAY_SETTINGS)
    safety = set(mod._OVERLAY_SAFETY_SETTINGS)
    settings = {}
    for name in _block_names(tree):
        if name.startswith("TOOLKIT_") or name in NOT_SETTINGS:
            continue
        if _MARKER_NAME.search(name) and name not in overlay | safety:
            continue
        value = getattr(mod, name)
        settings[name] = {
            "repr": repr(value),
            "where": ("safety" if name in safety
                      else "overlay" if name in overlay else "script"),
        }
    literal_default = _flag_defaults_in_source(tree)
    flags, dest_of = {}, {}
    for action in mod.build_parser()._actions:
        if action.help == argparse.SUPPRESS:
            continue            # for a program: AGENTS.md has it, not the page
        for opt in action.option_strings:
            if not opt.startswith("--") or opt in IGNORED_FLAGS:
                continue
            dest_of[opt] = action.dest
            flags[opt] = {
                "kind": type(action).__name__,
                # a switch takes no value (store_true/false/const, version)
                "switch": action.nargs == 0,
                "default": (repr(action.default)
                            if literal_default.get(opt, True) else None),
            }
    for flag, setting in _flag_settings_in_source(tree, settings, dest_of).items():
        if flag in flags:
            flags[flag]["setting"] = setting
    return {"settings": settings, "flags": flags,
            "overlay": sorted(overlay), "safety": sorted(safety)}


def _wizard_flags():
    """The wizard's flags, from the source: `_main` and `setup` (`_setup_main`)."""
    tree = ast.parse((REPO / SCRIPT_OF[WIZARD[0]]).read_text(encoding="utf-8"))
    out = {}
    for fn in tree.body:
        if not (isinstance(fn, ast.FunctionDef) and fn.name in ("_main", "_setup_main")):
            continue
        for node in ast.walk(fn):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "add_argument"):
                continue
            kw = {k.arg: k.value for k in node.keywords}
            action = kw.get("action")
            action = action.value if isinstance(action, ast.Constant) else "store"
            if "default" in kw:
                try:
                    default = repr(ast.literal_eval(kw["default"]))
                except ValueError:
                    default = None
            else:
                default = {"store_true": "False", "store_false": "True"}.get(action, "None")
            switch = action in ("store_true", "store_false", "store_const", "version",
                                "help", "count", "append_const")
            for a in node.args:
                if isinstance(a, ast.Constant) and str(a.value).startswith("--") \
                        and a.value not in IGNORED_FLAGS:
                    out[a.value] = {"kind": action, "switch": switch, "default": default,
                                    "setup": fn.name == "_setup_main"}
    return out


_FACTS = None


def facts():
    """{letter: {"settings", "flags", "overlay", "safety"}} for E D T R, plus W
    (flags only). The backends are imported in a Python process of its own,
    with JXLPHOTO_SETTINGS set and empty (no overlay)."""
    global _FACTS
    if _FACTS is None:
        env = dict(os.environ, JXLPHOTO_SETTINGS="", JXLPHOTO_PROGRAMS="",
                   PYTHONDONTWRITEBYTECODE="1",
                   PYTHONIOENCODING="utf-8")
        proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--dump-json"],
                              cwd=str(REPO), env=env, stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=300)
        if proc.returncode != 0:
            raise RuntimeError("settings_doc --dump-json failed:\n"
                               + proc.stderr.decode("utf-8", "replace")[-2000:])
        data = json.loads(proc.stdout.decode("utf-8"))
        for letter in data:
            for info in data[letter]["settings"].values():
                info["value"] = ast.literal_eval(info["repr"])
        data[WIZARD[0]] = {"settings": {}, "flags": _wizard_flags(),
                           "overlay": [], "safety": []}
        _FACTS = data
    return _FACTS


# --- Formatting -------------------------------------------------------------

def fmt(value):
    """A Python literal, strings in double quotes (as the scripts write them)."""
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, tuple):
        inner = ", ".join(fmt(v) for v in value)
        return f"({inner},)" if len(value) == 1 else f"({inner})"
    if isinstance(value, list):
        return "[" + ", ".join(fmt(v) for v in value) + "]"
    return repr(value)


def flag_default_text(info):
    """What the skeleton writes in "Default" for a flag with no setting: `off`
    for a switch (not given unless typed), else argparse's default."""
    if info["switch"]:
        return "off"
    if info["default"] is None:
        return "computed"
    value = ast.literal_eval(info["default"])
    return "—" if value is None else f"`{fmt(value)}`"


def _cell(text):
    return text.replace("|", "\\|")


def skeleton_rows():
    """(setting rows, flag-only rows) as lists of column dicts, merged across
    scripts: one row per (name, default, where, flags)."""
    data = facts()
    groups = {}
    for letter, _m, _p in BACKENDS:
        flags_for = {}
        for flag, info in data[letter]["flags"].items():
            if info.get("setting"):
                flags_for.setdefault(info["setting"], []).append(flag)
        for name, info in data[letter]["settings"].items():
            key = (name, fmt(info["value"]), info["where"],
                   tuple(sorted(flags_for.get(name, []))))
            groups.setdefault(key, []).append(letter)
    settings_rows = []
    for (name, default, where, flags), letters in sorted(groups.items()):
        settings_rows.append({
            "Setting": f"`{name}`",
            "Flag": ", ".join(f"`{f}`" for f in flags) or "—",
            "Scripts": " ".join(letters),
            "Default": f"`{default}`",
            "What it does": "",
            "Where": "**safety**" if where == "safety" else where,
            "More": "",
        })
    flag_groups = {}
    for letter in LETTERS:
        for flag, info in data[letter]["flags"].items():
            if info.get("setting"):
                continue
            shown = f"`{flag}`" + (" (setup)" if info.get("setup") else "")
            key = (flag, shown, flag_default_text(info))
            flag_groups.setdefault(key, []).append(letter)
    flag_rows = []
    for (flag, shown, default), letters in sorted(flag_groups.items()):
        flag_rows.append({"Setting": "—", "Flag": shown, "Scripts": " ".join(letters),
                          "Default": default, "What it does": "", "Where": "flag",
                          "More": ""})
    return settings_rows, flag_rows


def _table(rows):
    lines = ["| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    for r in rows:
        lines.append("| " + " | ".join(_cell(r[c]) for c in COLUMNS) + " |")
    return lines


def _mentions():
    """setting -> the docs pages that name it today (a hint for "More")."""
    pages = sorted((REPO / "docs").glob("*.md"))
    texts = {p.name: p.read_text(encoding="utf-8", errors="replace") for p in pages
             if not p.name.startswith("RELEASE_")}
    out = {}
    for letter, _m, _p in BACKENDS:
        for name in facts()[letter]["settings"]:
            out[name] = [n for n, t in texts.items()
                         if re.search(rf"(?<![A-Z0-9_]){name}(?![A-Z0-9_])", t)]
    return out


def skeleton():
    data = facts()
    settings_rows, flag_rows = skeleton_rows()
    counts = []
    for letter, module, _p in BACKENDS:
        where = [i["where"] for i in data[letter]["settings"].values()]
        counts.append(f"- {module}.py ({letter}): {where.count('overlay')} overlay, "
                      f"{where.count('safety')} safety, {where.count('script')} script only; "
                      f"{len(data[letter]['flags'])} flags")
    counts.append(f"- jxl_photo.py (W): no settings at the top of the file; "
                  f"{len(data['W']['flags'])} flags (`_main` and `setup`)")
    out = [
        "# Settings skeleton (generated by tools/settings_doc.py --skeleton)",
        "",
        "The mechanical columns of every setting and flag, read from the code of",
        "this checkout. Not the page: sort the rows into the themes of the plan",
        "(section 8.1), write \"What it does\" and \"More\", keep the other columns as",
        "they are (tests/test_settings_doc.py compares them with the code).",
        "",
        "- Scripts: E encoder, D decoder, T transcoder, R recompressor, W wizard.",
        "- Default: the module's value with no settings file. A setting whose default",
        "  differs between scripts has one row per default. A setting whose default",
        "  is a tuple may say it in words instead (no backticks in the cell).",
        "- Where: `overlay` = the settings file may change it; **safety** = never read",
        "  from the settings file (flag or script edit only); `script` = only at the",
        "  top of the script; `flag` = an option with no setting. `speed` may be added.",
        "- Flag: the flag that sets the setting, as far as the source shows",
        "  (`default=SETTING` or `SETTING = ... args.x ...`): check it in the code.",
        "  A flag whose default is computed says `computed`: write what it is.",
        "",
        *counts,
        "",
        "## Settings",
        "",
        *_table(settings_rows),
        "",
        "## Flags with no setting",
        "",
        *_table(flag_rows),
        "",
        "## Where each setting is named in docs/ today",
        "",
    ]
    for name, pages in sorted(_mentions().items()):
        out.append(f"- `{name}`: " + (", ".join(pages) if pages else "(nowhere)"))
    return "\n".join(out) + "\n"


# --- The check --------------------------------------------------------------

def _split_row(line):
    cells = re.split(r"(?<!\\)\|", line.strip())
    return [c.strip().replace("\\|", "|") for c in cells[1:-1]]


def _tables(text):
    """[(header cells, [(line number, cells), ...]), ...] outside code fences."""
    tables, header, rows, in_code = [], None, [], False
    lines = text.splitlines()
    for i, line in enumerate(lines, 1):
        if line.lstrip().startswith("```"):
            in_code = not in_code
        s = line.strip()
        if in_code or not s.startswith("|"):
            if header:
                tables.append((header, rows))
            header, rows = None, []
            continue
        cells = _split_row(s)
        if header is None:
            header = cells
        elif all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
            continue
        else:
            rows.append((i, cells))
    if header:
        tables.append((header, rows))
    return tables


def _literal(cell):
    """The value of a cell that is exactly one backticked Python literal."""
    m = re.fullmatch(r"`([^`]+)`", cell.strip())
    if not m:
        return False, None
    try:
        return True, ast.literal_eval(m.group(1))
    except (ValueError, SyntaxError):
        return False, None


def _where_words(cell):
    words = set(re.findall(r"[a-z]+", cell.lower()))
    return {w for w in WHERE_WORDS if w in words}


def _flags_in(cell):
    return re.findall(r"(?<![\w-])--[a-z][\w-]*", cell)


def _setting_in(cell):
    m = re.fullmatch(r"`([A-Z][A-Z0-9_]*)`", cell.strip())
    return m.group(1) if m else None


def _default_problem(name, value, cell, where):
    ok, shown = _literal(cell)
    if ok:
        if shown != value or type(shown) is not type(value):
            return f"{where}: {name} default is `{fmt(value)}`, the page says {cell}"
        return None
    if isinstance(value, (tuple, list, frozenset, set)) and "`" not in cell and cell.strip():
        return None          # a long tuple said in words
    return f"{where}: {name} default must be `{fmt(value)}` (one backticked literal), not {cell!r}"


def check_settings_page(text, label="docs/settings.md"):
    """Every problem of a settings page against the code (empty = in step)."""
    data = facts()
    problems = []
    seen_settings = {}          # name -> set of letters
    seen_flags = set()          # (flag, letter)
    tables = [(h, rows) for h, rows in _tables(text)
              if all(c in h for c in ("Setting", "Flag", "Scripts", "Default", "Where"))]
    if not tables:
        return [f"{label}: no table with the columns {', '.join(COLUMNS)}"]
    for header, rows in tables:
        col = {c: header.index(c) for c in ("Setting", "Flag", "Scripts", "Default", "Where")}
        for lineno, cells in rows:
            if len(cells) != len(header):
                problems.append(f"{label}:{lineno}: {len(cells)} cells, the header has {len(header)}")
                continue
            at = f"{label}:{lineno}"
            letters = cells[col["Scripts"]].split()
            bad = [x for x in letters if x not in LETTERS]
            if bad or not letters:
                problems.append(f"{at}: Scripts must be letters among {' '.join(LETTERS)}, "
                                f"not {cells[col['Scripts']]!r}")
                continue
            flags = _flags_in(cells[col["Flag"]])
            for flag in flags:
                for x in letters:
                    if flag not in data[x]["flags"]:
                        problems.append(f"{at}: {SCRIPT_OF[x]} has no {flag}")
                    else:
                        seen_flags.add((flag, x))
            where = _where_words(cells[col["Where"]])
            name = _setting_in(cells[col["Setting"]])
            if name is None:
                if cells[col["Setting"]].strip() not in ("—", "-", ""):
                    problems.append(f"{at}: Setting must be one backticked NAME or —, "
                                    f"not {cells[col['Setting']]!r}")
                    continue
                if where != {"flag"}:
                    problems.append(f"{at}: a row with no setting is `flag` in Where")
                if not flags:
                    problems.append(f"{at}: a row with no setting and no flag")
                default = cells[col["Default"]].strip()
                for flag in flags:
                    for x in letters:
                        info = data[x]["flags"].get(flag)
                        if not info or info.get("setting"):
                            continue
                        problems.extend(_flag_default_problems(at, flag, x, info, default))
                continue
            for x in letters:
                info = data[x]["settings"].get(name)
                if info is None:
                    problems.append(f"{at}: {name} is not a setting of {SCRIPT_OF[x]}")
                    continue
                seen_settings.setdefault(name, set()).add(x)
                p = _default_problem(name, info["value"], cells[col["Default"]], at)
                if p:
                    problems.append(p + f" ({SCRIPT_OF[x]})")
                want = info["where"]
                if where != {want}:
                    shown = ", ".join(sorted(where)) or "nothing"
                    problems.append(f"{at}: {name} in {SCRIPT_OF[x]} is `{want}` in Where, "
                                    f"the page says {shown}")
    for letter, _m, _p in BACKENDS:
        for name in data[letter]["settings"]:
            if letter not in seen_settings.get(name, ()):
                problems.append(f"{label}: no row for {name} of {SCRIPT_OF[letter]} "
                                f"(Scripts column with {letter})")
        for flag in data[letter]["flags"]:
            if (flag, letter) not in seen_flags:
                problems.append(f"{label}: no row names {flag} for {SCRIPT_OF[letter]} "
                                f"(Flag column, Scripts with {letter})")
    return problems


def _flag_default_problems(at, flag, letter, info, default):
    """A flag-only row: a switch is `off` (it acts only when typed), a
    backticked literal is checked against argparse's default; other words
    (computed, the mode's, —) are free."""
    if info["switch"]:
        if default.strip().lower() != "off":
            return [f"{at}: {flag} of {SCRIPT_OF[letter]} is a switch: its default is "
                    f"off, the page says {default!r}"]
        return []
    ok, shown = _literal(default)
    if ok and info["default"] is not None:
        value = ast.literal_eval(info["default"])
        if shown != value or type(shown) is not type(value):
            return [f"{at}: {flag} of {SCRIPT_OF[letter]} defaults to `{fmt(value)}`, "
                    f"the page says {default}"]
    return []


def _section(text, title):
    """The text of the H2 `## <title>` up to the next H2 (None when absent)."""
    out, inside, in_code = [], False, False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code
        if not in_code and re.match(r"^##\s", line):
            if inside:
                break
            inside = re.match(rf"^##\s+{re.escape(title)}\s*$", line) is not None
            continue
        if inside:
            out.append(line)
    return "\n".join(out) if inside or out else None


def script_page_has_table(text):
    section = _section(text, "Settings")
    return bool(section) and any(_tables(section))


def check_script_page(letter, text, label):
    """The "Settings" table of a script page: every setting of the script has a
    row (first column `NAME`) and its "Default" is the code's."""
    data = facts()
    section = _section(text, "Settings")
    tables = [(h, rows) for h, rows in _tables(section or "")
              if h and h[0] == "Setting" and "Default" in h]
    if not tables:
        return [f"{label}: the H2 \"Settings\" has no table with \"Setting\" first "
                f"and a \"Default\" column"]
    problems, seen = [], set()
    for header, rows in tables:
        d = header.index("Default")
        for _lineno, cells in rows:
            name = _setting_in(cells[0]) if cells else None
            if name is None:
                continue
            info = data[letter]["settings"].get(name)
            if info is None:
                problems.append(f"{label}: {name} is not a setting of {SCRIPT_OF[letter]}")
                continue
            seen.add(name)
            p = _default_problem(name, info["value"], cells[d] if d < len(cells) else "",
                                 label)
            if p:
                problems.append(p)
    for name in data[letter]["settings"]:
        if name not in seen:
            problems.append(f"{label}: no row for {name} in the Settings table")
    return problems


def check_all():
    """(problems, notes): the settings page and the script pages that have
    their table already; notes say what was not checked yet."""
    problems, notes = [], []
    if SETTINGS_PAGE.exists():
        problems += check_settings_page(SETTINGS_PAGE.read_text(encoding="utf-8"))
    else:
        notes.append("docs/settings.md does not exist yet: not checked")
    for letter, _m, page in BACKENDS:
        text = (REPO / page).read_text(encoding="utf-8")
        if script_page_has_table(text):
            problems += check_script_page(letter, text, page)
        else:
            notes.append(f"{page}: no table under \"## Settings\" yet: not checked")
    return problems, notes


# --- Command line -------------------------------------------------------------

def _dump_json():
    sys.path.insert(0, str(REPO))
    os.environ["JXLPHOTO_SETTINGS"] = ""
    out, sys.stdout = sys.stdout, sys.stderr      # nothing an import prints reaches the JSON
    try:
        data = {letter: _dump_backend(module) for letter, module, _p in BACKENDS}
    finally:
        sys.stdout = out
    sys.stdout.write(json.dumps(data, ensure_ascii=False))


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="docs/settings.md against the code (plan 261201, section 8.2).",
        allow_abbrev=False)
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--skeleton", action="store_true",
                      help="print the mechanical columns of every setting and flag")
    what.add_argument("--check", action="store_true",
                      help="say what docs/settings.md and the script pages miss or get wrong")
    what.add_argument("--dump-json", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if args.dump_json:
        _dump_json()
        return 0
    if args.skeleton:
        sys.stdout.write(skeleton())
        return 0
    problems, notes = check_all()
    for n in notes:
        print(f"note: {n}")
    for p in problems:
        print(p)
    print(f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

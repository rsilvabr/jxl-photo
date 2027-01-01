#!/usr/bin/env python3
"""Which tests to run: the blocks of the suite (AGENTS.md, Verification).

    python tests/which.py --git            the test files a change touches: what git sees
                                           changed here, and new files (--git REV: since REV)
    python tests/which.py FILE...          the same for these files
    python tests/which.py --part window    the test files of a part: scripts, window, tagging
    python tests/which.py --make-quick     makes tests/quick.txt from the last whole run

    python -m pytest tests --quick -n 14 --dist loadfile -q
    python -m pytest $(python tests/which.py --git) -n 14 --dist worksteal -q

It prints test files, one per line, and the guards that read all the sources (ALWAYS, below)
when code has changed; `tests` (all of them) when it cannot be sure:
jxl_photo_common.py, conftest.py, a file it does not know; `tests --quick` when nothing it knows
has changed. It goes by what a test file imports, loads, names or runs, itself or through a helper
or another test file. In doubt it names more. Two rules a plain map would miss (the fault of
29 December 2026: found by 2 of 4 599 tests, in a file that never names the place):
- the window runs the scripts: a change in one of them also names every test file of the window
  that lets it work with real scripts;
- the window's helper programs (gui/probe.py, gui/where.py ...) are named by few tests, for the
  window starts them: a change in one counts as one in gui/engine.py too.
For the work of the day. Before a change is accepted: the whole suite.
"""
import re
import subprocess
import sys
from collections import defaultdict, namedtuple
from functools import lru_cache
from pathlib import Path

TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent
BACKENDS = ("jxl_tiff_encoder", "jxl_tiff_decoder", "jxl_recompressor", "jxl_jpeg_transcoder")
WRAPPER = "jxl_photo"
EVERYTHING = ("jxl_photo_common.py", "tests/conftest.py", "tests/_script_host.py",
              "tests/_kept_bytecode.py")
QUICK = "tests/quick.txt"
QUICK_UNDER = 1.0           # seconds of its own, in the last whole run
SHARED_UNDER = 10.0         # ... and those of what it shares with other tests of its file
# Its cases are the photos of this computer, by their names: these stand in no list.
NAMED_BY_PHOTOS = "tests/test_crossfix_r114_transcoder_integrity.py::test_real_jpegs_calibration"
# The guards: always in the quick list, whatever they took, and named with every change of the
# code. They read all the sources and find what a change forgot; one stands before a delete.
# A file, or file::test.
ALWAYS = (
    "tests/test_common_module.py",
    "tests/test_helper_parity.py",
    "tests/test_docs_structure.py",
    "tests/test_docs_consistency.py",
    "tests/test_toolkit_version.py",
    "tests/test_gui_parts.py",
    "tests/test_which.py",
    "tests/test_ctrl_c_console.py::test_every_other_pool_cancels_its_queue_when_its_loop_is_left",
    "tests/test_exiftool_timeouts.py::"
    "test_per_file_exiftool_calls_in_the_common_module_use_the_setting",
    "tests/test_gui_aside.py::test_no_other_search_of_the_window_goes_through_folders",
    "tests/test_gui_aside.py::test_the_name_and_the_journal_are_those_of_the_scripts",
    "tests/test_gui_aside_page.py::test_one_place_asks_for_it",
    "tests/test_gui_command.py::test_every_door_asks_the_one_question",
    "tests/test_gui_command.py::test_scripts_that_are_set_to_delete",
    "tests/test_gui_make.py::test_where_the_presets_are_looked_for",
    "tests/test_gui_menu.py::test_nobodys_console_is_hidden_or_closed",
    "tests/test_gui_menu.py::test_the_words_are_those_of_the_scripts",
    "tests/test_gui_program.py::test_the_version_is_written_in_one_place",
    "tests/test_gui_routine.py::test_all_words_are_there",
    "tests/test_gui_routine.py::test_one_place_asks_for_a_real_run",
    "tests/test_gui_switches_page.py::test_the_words_are_there",
    "tests/test_job_gates.py::test_the_manifest_calls_no_step_directly",
    "tests/test_programs_r131_run.py::test_every_start_of_a_tool_asks_for_the_chosen_file",
    "tests/test_run_reset_coverage.py::test_no_function_assigns_a_setting_without_global",
    "tests/test_settings_doc.py::test_settings_page_matches_the_code",
    "tests/test_ui_layer_everywhere.py::test_no_prompt_outside_the_ui_layer",
    "tests/test_v300_k3_set_aside.py::test_no_delete_can_be_reached",
)
# How a test file reaches scripts without naming them: a list of them all, or a
# program of tools/ (test_settings_doc.py, found by the lines really run).
ANY_SCRIPT = re.compile(r"glob\([^)]*\.py|_CHILD_MODULES|_BACKEND_COMMANDS|[\"']tools[\"'/]")
# ... and how one of the window does: these start them, or copy them.
STARTS_SCRIPTS = {"engine", "convert", "routine", "today", "toolkit", "make", "lists", "compare",
                  "command", "ways", "options"}
# They import nearly every part: "who imports it" says nothing there.
HUBS = {"server", "app", "program"}
FEW = 3                     # a part that so few others import is reached through them


# ------------------------------------------------------------- who imports what
def _gui_parts():
    return {p.stem for p in (REPO / "gui").glob("*.py")} - {"__init__"}


def _imported(text, parts):
    """The parts of gui/ that this source imports, in the text of a child program too."""
    out = set()
    for m in re.finditer(r"from\s+(?:gui|\.)\s+import\s+(\([^)]*\)|[^\n\"';]+)", text):
        out |= set(re.findall(r"\w+", re.sub(r"\sas\s+\w+", "", m[1].split("#")[0]
                                             if "(" not in m[1] else m[1]))) & parts
    out |= set(re.findall(r"\bgui\.(\w+)", text)) & parts
    out |= set(re.findall(r"from\s+\.(\w+)\s+import", text)) & parts
    return out


@lru_cache(maxsize=None)
def _gui():
    """({part of gui/: the parts that import it}, the window's helper programs (what can be
    run as a program) and what only they import)."""
    parts, by = _gui_parts(), defaultdict(set)
    texts = {p: (REPO / "gui" / f"{p}.py").read_text(encoding="utf-8") for p in parts}
    for p, text in texts.items():
        for other in _imported(text, parts) - {p}:
            by[other].add(p)
    helpers = {p for p, text in texts.items() if "__main__" in text} - HUBS
    more = True
    while more:
        more = {p for p in parts - helpers - HUBS if by[p] and by[p] <= helpers | HUBS
                and by[p] & helpers}
        helpers |= more
    return by, helpers


Test = namedtuple("Test", "uses text words parts own own_parts")


@lru_cache(maxsize=None)
def _texts():
    """{test file: Test}. `uses`: itself and every helper and test file it takes something from;
    `text`, `words`, `parts`: their sources joined, the words of it, the parts of gui/ they
    import; `own`, `own_parts`: the same of itself and its helpers alone. The last two make the
    window's map sharp: a test file there takes its window from another one, and through that one
    it would seem to be about everything."""
    parts = _gui_parts()
    own = {p.name: p.read_text(encoding="utf-8", errors="replace") for p in TESTS.glob("*.py")
           if p.name not in ("conftest.py", "which.py")}
    takes = {}
    for name, text in own.items():
        words = set(re.findall(r"\w+", text))
        if name.startswith(("test_gui", "gui_")):       # these speak of one another in comments
            words = set(re.findall(r"(?:from|import)\s+(\w+)", text))
        takes[name] = {o for o in own if o != name and o[:-3] in words}

    def reach(name, seen):
        if name not in seen:
            seen.add(name)
            for other in takes[name]:
                reach(other, seen)
        return seen

    out = {}
    for name in own:
        if name.startswith("test_"):
            seen = reach(name, set())
            text = "\n".join(own[n] for n in sorted(seen))
            mine = "\n".join(own[n] for n in sorted(seen)
                             if n == name or not n.startswith("test_"))
            out[name] = Test(seen, text, set(re.findall(r"\w+", text)), _imported(text, parts),
                             mine, _imported(mine, parts))
    return out


def _window():
    return {n for n in _texts() if "gui" in n}


def _of_gui(path):
    """The test files for one file of gui/. One that nobody can place: the whole window."""
    texts, rel = _texts(), path.as_posix()
    named = {n for n, t in texts.items() if path.name in t.own}
    if len(path.parts) == 2 and path.suffix == ".py" and path.stem in _gui_parts():
        by, helpers = _gui()
        near = by[path.stem] - HUBS
        wanted = {path.stem} | (near if len(near) <= FEW else set())
        if path.stem in helpers:
            wanted.add("engine")
        return named | {n for n, t in texts.items()
                        if t.own_parts & wanted or n.startswith(f"test_gui_{path.stem}")}
    if rel.startswith("gui/web/"):      # every test that opens a page, or reads its files
        return named | {n for n, t in texts.items() if "parts" in t.own_parts
                        or re.search(r"\bgui\.dev\b|[\"'/]web[\"'/]", t.own)}
    if rel.startswith("gui/dev/"):
        return named | {n for n, t in texts.items() if re.search(r"\bgui\.dev\b", t.text)}
    if rel.startswith("gui/package/"):
        return named | {n for n in texts if "package" in n or "program" in n}
    return named if path.suffix == ".md" else named | _window()


# ----------------------------------------------------------------- the question
def which(files):
    """The test files for these changed files (paths from the repo's root),
    or None: all of them."""
    texts, found = _texts(), set()
    for f in files:
        path = Path(f)
        if path.is_absolute():
            try:
                path = path.resolve().relative_to(REPO)
            except ValueError:
                return None
        rel = path.as_posix()
        if rel in EVERYTHING:
            return None
        if rel in ("tests/which.py", "tests/_times.py", QUICK, "tests/.gitignore"):
            found.add("test_which.py")
        elif rel.startswith("tests/fixtures/"):
            hits = {n for n, t in texts.items() if path.name in t.text}
            if not hits:
                return None
            found |= hits
        elif rel.startswith("tests/") and path.suffix == ".py" and "/" not in rel[6:]:
            hits = {n for n, t in texts.items() if path.name in t.uses}
            if not hits and (REPO / rel).exists():
                return None             # a helper nobody names: cannot tell
            found |= hits
        elif path.stem in (*BACKENDS, WRAPPER) and rel == path.name:
            # The wrapper imports the backends: their change reaches its tests.
            stems = (path.stem, WRAPPER) if path.stem in BACKENDS else (WRAPPER,)
            named = re.compile("(?:" + "|".join(stems) + ")(?!_common)")
            found |= {n for n, t in texts.items()
                      if named.search(t.text) or ANY_SCRIPT.search(t.text)
                      or t.parts & STARTS_SCRIPTS}
        elif rel == "jxl_photo_gui.pyw":
            found |= {n for n, t in texts.items() if path.name in t.text or t.parts & HUBS}
        elif rel.startswith("gui/"):
            found |= _of_gui(path)
        elif rel.startswith(("docs/", "tools/")) or rel in ("README.md", "README.ja.md",
                                                            "README.pt-BR.md", "AGENTS.md"):
            folder = rel.split("/")[0]
            found |= {n for n, t in texts.items()
                      if path.name in t.text or path.stem in t.words
                      or re.search(rf"[\"']{re.escape(folder)}[\"'/]", t.text)}
        elif rel in ("LICENSE", ".gitignore", ".gitattributes"):
            continue
        else:
            return None
    return sorted(found)


def guards(files, found):
    """Those of ALWAYS that `found` does not hold already, when code has changed."""
    if all(Path(f).as_posix().startswith(("tests/", "docs/")) or Path(f).suffix == ".md"
           or Path(f).name in ("LICENSE", ".gitignore", ".gitattributes") for f in files):
        return []
    return [a for a in ALWAYS if a.split("::")[0][6:] not in found]


def part(name):
    """The test files of one of the three parts the suite is run in. The tagging tests
    run by themselves, with -n 3: they look at what else is at work on this computer."""
    of = {"tagging": lambda n: "tagging" in n and "gui" in n,
          "window": lambda n: "gui" in n and "tagging" not in n,
          "scripts": lambda n: "gui" not in n}[name]
    return sorted(p.name for p in TESTS.glob("test_*.py") if of(p.name))


# --------------------------------------------------------------- the quick list
def is_quick(own, shared):
    return own < QUICK_UNDER and shared < SHARED_UNDER


def quick(times, always=ALWAYS):
    """The lines of quick.txt for these times (_times.read): a file when all its tests are
    quick, a function when all its cases are, else the case."""
    slow, fast = defaultdict(set), defaultdict(set)
    for test, secs in times.items():
        if test.split("[")[0] == NAMED_BY_PHOTOS:
            secs = (QUICK_UNDER, 0)
        file, _, rest = test.partition("::")
        (fast if is_quick(*secs) else slow)[file].add(rest)
    out = [a for a in always if "::" in a or (REPO / a).is_file()]
    whole = {a for a in out if "::" not in a}
    for file in sorted(fast):
        if file in whole:
            continue
        if not slow[file]:
            out.append(file)
            continue
        slow_functions = {r.split("[")[0] for r in slow[file]}
        lines = {r if r.split("[")[0] in slow_functions else r.split("[")[0] for r in fast[file]}
        out += [f"{file}::{r}" for r in sorted(lines)]
    return list(dict.fromkeys(out))


def make_quick():
    sys.path.insert(0, str(TESTS))
    import _times
    times = _times.read()
    files = {t.split("::")[0] for t in times}
    every = [f"tests/{n}" for p in ("scripts", "window", "tagging") for n in part(p)]
    missing = [f for f in every if f not in files]
    if len(missing) * 10 > len(every):
        print(f"No times of {len(missing)} of {len(every)} test files: run the whole suite first. "
              "Nothing written.", file=sys.stderr)
        return 1
    if missing:
        print("No time is known (all skipped, or never run): " + ", ".join(missing), file=sys.stderr)
    lines = quick(times)
    (REPO / QUICK).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"{QUICK}: {sum(is_quick(*s) for s in times.values())} of {len(times)} tests, "
          f"in {len(lines)} lines")
    return 0


def _changed(since):
    def git(*args):
        r = subprocess.run(["git", "-C", str(REPO), *args], stdout=subprocess.PIPE,
                           stdin=subprocess.DEVNULL, check=True)
        return [x for x in r.stdout.decode("utf-8").split("\0") if x]
    files = [e[3:] for e in git("status", "--porcelain", "-z", "--untracked-files=all",
                                "--no-renames")]
    return files + (git("diff", "--name-only", "--no-renames", "-z", since) if since else [])


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0 if argv else 2
    if argv == ["--make-quick"]:
        return make_quick()
    if argv[0] == "--part":
        print("\n".join(f"tests/{n}" for n in part(argv[1])))
        return 0
    files = _changed(argv[1] if argv[1:] else "") if argv[0] == "--git" else argv
    got = which(files)
    if got is None:
        print("tests")
    else:
        print("\n".join([f"tests/{n}" for n in got] + guards(files, got)) or "tests\n--quick")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(newline="\n")      # Git Bash leaves the CR of a CRLF on each name of $(...)
    sys.exit(main(sys.argv[1:]))

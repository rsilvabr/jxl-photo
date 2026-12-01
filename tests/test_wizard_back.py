"""The wizard's back: the answer '<' goes back one step in a New job.

AGENTS.md, "The wizard's back (`<`)". In a New job (menus 1 and 4) '<' at
the first question of a page goes back to the previous page that asked
something, '<' at a later question runs the same page again; the review is a
hub ('<' at its prompt = the previous page, '<' inside one of its questions
cancels that question). Everywhere else '<' is refused with one line and the
question is asked again; while a job runs it is never a yes. Each page starts
from a deep copy of the job taken when it was entered, so nothing of an
abandoned path (a [D], a mode, an answer) reaches the job that runs.

The proofs: going back and forth at EVERY question of eight paths gives the
same command lines, the same saved config and the same HHMM count as going
straight; an abandoned [D] leaves nothing; every question id is declared on
its page; the pages keep their state in the workflow only.

No child runs (the command lines are recorded). The library folder has
Japanese characters, [ ], a space and % (AGENTS.md).
"""

import ast
import builtins
import csv
import io
import json
import os
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("JXLPHOTO_SCRIPTS_UNDER_TEST") or REPO)
sys.path.insert(0, str(SCRIPTS))
import jxl_photo as wp  # noqa: E402

STATUS = {k: True for k in
          ("cjxl", "djxl", "exiftool", "magick", "tifffile", "pillow", "imagecodecs")}
HOSTILE = "250118_吾妻山公園_菜の花 [FINAL] 100%off %d"
TASK_KEY = {t[0]: str(i) for i, t in enumerate(wp.TASKS, 1)}
QUESTION_METHODS = ("ask_text", "confirm", "choose", "ask_line", "ask_yes")
MAX_QUESTIONS = 300          # a '<' read as an answer can loop: stop the test instead

_CFG = {}                    # the config file of the menu being made
_CALLS = []                  # the child command lines, in order
_HHMM = []                   # one entry per HHMM token asked
_REAL_CONFIRM_HHMM = wp.InteractiveMenu._confirm_hhmm


def _library(tmp_path):
    root = tmp_path / HOSTILE / "01_Z7"
    files = root / "_EXPORT" / "TIFF16"
    files.mkdir(parents=True)
    for name in ("DSC_0001 (2).tif", "DSC_0002 [b].tif", "DSC_0003 5%.tif",
                 "DSC_0001 (2).jxl", "DSC_0002 [b].jxl",
                 "IMG_0001 (2).jpg", "IMG_0002 [b].jpg"):
        (files / name).write_bytes(b"")
    return root


@pytest.fixture
def env(tmp_path, monkeypatch):
    """The library, the config of each menu in tmp_path, no Rich, no child run
    (its command line recorded), the HHMM token counted and answered."""
    monkeypatch.setattr(wp.ConfigManager, "_get_config_path", lambda self: _CFG["path"])
    monkeypatch.setattr(wp, "RICH_AVAILABLE", False)
    monkeypatch.setattr(wp.InteractiveMenu, "_stream_child",
                        lambda self, cmd, *a, **k: (_CALLS.append(tuple(map(str, cmd))), 0)[1])
    monkeypatch.setattr(wp.InteractiveMenu, "_confirm_hhmm",
                        lambda self, headline, body: (_HHMM.append(headline), True)[1])
    del _CALLS[:]
    del _HHMM[:]
    return _library(tmp_path)


def _menu(tmp_path, name, seed=None):
    path = tmp_path / "cfg" / name / ".jxl_tools_config.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    _CFG["path"] = path
    cfg = wp.ConfigManager()
    if seed:
        seed(cfg)
    return wp.InteractiveMenu(cfg, wp.DependencyChecker(cfg)), path


def _back_state():
    return getattr(wp, "_BACK", None)


class _Walker(wp.ScriptedUI):
    """Answers a New job.

    - by id (`answers`: {qid: value or [values]}; the last value of a list
      repeats; a value may be a function of the walker, read when asked; a
      question with no answer is an error — a new question shows up here);
    - or the transcript of a direct path (`script`: [(page, qid, answer)]),
      with '<' put in place of question number `back_at` (1-based, the HHMM
      token not counted). After the '<' the flow asks again from where the
      page it went back to starts: the walker goes on from the latest earlier
      place in the transcript that asked the same (page, question), and every
      question after it must be the transcript's, in its order;
    - with `abandon` (answers by id): from question `back_at` on, '<' to
      every question until 'mode.pick' is asked again, then those answers.
    `log` keeps (page, qid, answer) of every question."""

    def __init__(self, answers=None, script=None, back_at=None, abandon=None):
        super().__init__({})
        self.by_id = self._lists(answers or {})
        self.used = {}
        self.script = script
        self.back_at = back_at
        self.abandon = abandon
        self.phase = "script" if script is not None else "ids"
        self.n = 0
        self.cursor = 0
        self.rewind = False
        self.log = []

    @staticmethod
    def _lists(answers):
        return {k: (list(v) if isinstance(v, list) else [v]) for k, v in answers.items()}

    def _page(self):
        b = _back_state()
        return b.page if (b is not None and b.on) else None

    def _by_id(self, qid):
        if qid not in self.by_id:
            raise AssertionError(f"ScriptedUI: no answer for {qid!r}")
        values = self.by_id[qid]
        i = self.used.get(qid, 0)
        self.used[qid] = i + 1
        value = values[min(i, len(values) - 1)]
        return value(self) if callable(value) else value

    def _next(self, qid):
        self.asked.append(qid)
        if len(self.asked) > MAX_QUESTIONS:
            raise AssertionError(f"more than {MAX_QUESTIONS} questions: {self.asked[-6:]}")
        page = self._page()
        if qid != "gate.hhmm":
            self.n += 1
        value = self._decide(qid, page)
        self.log.append((page, qid, value))
        return value

    def _decide(self, qid, page):
        if self.phase == "ids":
            return self._by_id(qid)
        if self.phase == "abandon":
            if qid != "mode.pick":
                return "<"
            self.phase, self.by_id, self.used = "ids", self._lists(self.abandon), {}
            return self._by_id(qid)
        if self.n == self.back_at:
            if self.abandon is not None:
                self.phase = "abandon"
            else:
                self.rewind = True
            return "<"
        if self.rewind:
            self.rewind = False
            k = self.back_at - 1
            for j in range(k - 1, -1, -1):
                if self.script[j][:2] == (page, qid):
                    self.cursor = j
                    break
            else:
                raise AssertionError(f"after '<' at question {self.back_at}: {(page, qid)} "
                                     f"was never asked before it")
        if self.cursor >= len(self.script):
            raise AssertionError(f"{qid!r} asked after the end of the direct path")
        p, q, value = self.script[self.cursor]
        if (p, q) != (page, qid):
            raise AssertionError(f"question {self.n}: {(page, qid)} asked where the direct "
                                 f"path asked {(p, q)}")
        self.cursor += 1
        return value

    # Keys read off the screen the walker was shown.
    def row(self, label):
        """The review's number of the row `label` (the last table drawn)."""
        for line in reversed(self.output):
            m = re.match(r"\s+(\d+)\s{2,}(.*)$", line)
            if m and m.group(2).startswith(label + " "):
                return m.group(1)
        raise AssertionError(f"no review row {label!r} on screen")

    def option(self, flag):
        """The [a] screen's number of the option whose flag is `flag`."""
        for line in reversed(self.output):
            m = re.match(r"\s+(\d+)\s{2,}.*\s(--\S+)\s*$", line)
            if m and m.group(2) == flag:
                return m.group(1)
        raise AssertionError(f"no option {flag} on screen")


def _run(tmp_path, name, ui, manifest=False, seed=None):
    """One New job; what it ran (command lines, each once, in order), the
    config it saved, how many HHMM tokens it asked."""
    menu, path = _menu(tmp_path, name, seed)
    menu._ui = ui
    del _CALLS[:]
    del _HHMM[:]
    ok = menu.new_job_flow(STATUS, manifest=manifest)
    text = path.read_text(encoding="utf-8") if path.exists() else None
    return {"ok": ok, "argv": list(dict.fromkeys(_CALLS)),
            "config": json.loads(text) if text else None, "hhmm": len(_HHMM)}, menu


# --- the eight paths -------------------------------------------------------

def _s1(tmp_path, lib, monkeypatch):
    """Archive, mode 6 (two mode questions), a quality."""
    return {"job.task": TASK_KEY["archive_tiff"], "job.folder": str(lib),
            "job.exclude": "-", "mode.pick": "6", "mode.cfg.marker": None,
            "mode.cfg.jxl_folder": None, "job.quality": "3", "review.action": "r"}, False


def _s2(tmp_path, lib, monkeypatch):
    """[D] with every question, mode 2, the HHMM."""
    return {"job.task": TASK_KEY["archive_tiff"], "job.folder": str(lib),
            "job.exclude": "-", "mode.pick": "D", "delete.continue": True,
            "delete.layout": "2", "delete.sure": True, "delete.skipped": True,
            "delete.provenance": "adopt", "delete.adopt_scan": True,
            "mode.cfg.output_dir": str(tmp_path / "out [x] 5%"),
            "job.quality": "3", "review.action": "r"}, False


def _s3(tmp_path, lib, monkeypatch):
    """[D] of a lossy direction: its confirmation on the mode page."""
    return {"job.task": TASK_KEY["reencode_jpeg"], "job.folder": str(lib),
            "mode.pick": "D", "delete.continue": True, "delete.layout": "0",
            "delete.sure": True, "delete.skipped": True, "delete.lossy_skipped": True,
            "job.distance": None, "review.action": "r"}, False


def _s4(tmp_path, lib, monkeypatch):
    """Mode 7 (three mode questions), a quality of two questions."""
    return {"job.task": TASK_KEY["derive_jxl"], "job.folder": str(lib),
            "mode.pick": "7", "mode.cfg.marker": None, "mode.cfg.subfolder": "TIFF16",
            "mode.cfg.jxl_folder": None,
            "job.quality": str(len(wp._RECOMPRESS_CHOICES) + 1), "job.distance": "2",
            "review.action": "r"}, False


def _s5(tmp_path, lib, monkeypatch):
    """Pages that ask nothing (mode 1, no quality): '<' on the review falls
    back to the mode list."""
    return {"job.task": TASK_KEY["restore_tiff"], "job.folder": str(lib),
            "job.exclude": "-", "mode.pick": "1", "review.action": "r"}, False


def _s6(tmp_path, lib, monkeypatch):
    """Auto Mode, then the manual list; a dry run, then cancel."""
    return {"job.task": TASK_KEY["archive_tiff"], "job.folder": str(lib),
            "job.exclude": "-", "mode.pick": "A", "auto.what": "N", "mode.manual": "3",
            "job.quality": "3", "review.action": ["d", "q"]}, False


def _s7(tmp_path, lib, monkeypatch):
    """Menu 4: a folder list with a mode-8 and a mode-3 row, and a delete."""
    rows = []
    for name, mode in (("row8 [a] 5%", "8"), ("row3 [b] 5%", "3")):
        folder = lib / name
        folder.mkdir(exist_ok=True)
        (folder / "DSC_0009 (2).tif").write_bytes(b"")
        rows.append((str(folder), str(folder), mode, "tiff2jxl"))
    path = tmp_path / "manifests [x] 5%" / "manifest_20261201_120000.csv"
    path.parent.mkdir(exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Source", "Destination", "Mode", "Direction"])
        w.writerows(rows)
    monkeypatch.setattr(wp.InteractiveMenu, "_pick_manifest", lambda self: str(path))
    return {"job.task": TASK_KEY["archive_tiff"], "manifest.proceed": True,
            "manifest.delete": True, "delete.skipped": True, "job.quality": "3",
            "review.action": ["d", "q"]}, True


def _s8(tmp_path, lib, monkeypatch):
    """[D] with the round-trip question (VERIFY_ROUNDTRIP off in the encoder)."""
    real = wp._child_bool_setting
    monkeypatch.setattr(wp, "_child_bool_setting",
                        lambda module, name, fallback: (False if name == "VERIFY_ROUNDTRIP"
                                                        else real(module, name, fallback)))
    return {"job.task": TASK_KEY["archive_tiff"], "job.folder": str(lib),
            "job.exclude": "-", "mode.pick": "D", "delete.continue": True,
            "delete.layout": "1", "delete.sure": True, "delete.verify": True,
            "delete.skipped": False, "job.quality": "3", "review.action": "r"}, False


SCENARIOS = {"S1": _s1, "S2": _s2, "S3": _s3, "S4": _s4, "S5": _s5, "S6": _s6, "S7": _s7,
             "S8": _s8}
# What each path taken straight runs: a flag in every command line, HHMM tokens.
DIRECT_RUNS = {"S1": ("--mode", 0), "S2": ("--delete-source", 1),
               "S3": ("--delete-source", 1), "S4": ("--mode", 0), "S5": ("--mode", 0),
               "S6": ("--dry-run", 0), "S7": ("--dry-run", 0),
               "S8": ("--delete-source", 1)}


def _direct(tmp_path, monkeypatch, lib, scenario):
    answers, manifest = SCENARIOS[scenario](tmp_path, lib, monkeypatch)
    walker = _Walker(answers)
    result, _menu_ = _run(tmp_path, "direct", walker, manifest=manifest)
    return walker, result, manifest


@pytest.mark.parametrize("scenario", sorted(SCENARIOS))
def test_back_and_forth_is_the_same_job(env, tmp_path, monkeypatch, scenario):
    """A '<' at ANY question of the path (from the second on), then the same
    answers again: the same command lines, the same config, the same number
    of HHMM tokens as the path taken straight."""
    walker, want, manifest = _direct(tmp_path, monkeypatch, env, scenario)
    flag, hhmm = DIRECT_RUNS[scenario]
    assert want["argv"], f"{scenario}: the direct path ran nothing"
    assert all(flag in cmd for cmd in want["argv"]) and want["hhmm"] == hhmm, want
    script = walker.log
    assert len(script) >= 4
    bad = []
    for k in range(2, len(script) + 1):
        back = _Walker(script=script, back_at=k)
        try:
            got, _m = _run(tmp_path, f"back{k}", back, manifest=manifest)
        except AssertionError as e:
            bad.append(f"'<' at question {k} ({script[k - 1][1]}): {e}")
            continue
        if len(back.asked) <= len(script):
            bad.append(f"'<' at question {k} ({script[k - 1][1]}): nothing asked again")
        if got != want:
            diff = [key for key in want if got[key] != want[key]]
            bad.append(f"'<' at question {k} ({script[k - 1][1]}): {diff} differ")
    assert not bad, f"{scenario}:\n" + "\n".join(bad)


def _mode1_answers(task, lib):
    out = {"job.task": TASK_KEY[task], "job.folder": str(lib), "mode.pick": "1",
           "review.action": "r"}
    if task == "archive_tiff":
        out.update({"job.exclude": "-", "job.quality": None})
    else:
        out["job.distance"] = None
    return out


@pytest.mark.parametrize("scenario,task", [("S2", "archive_tiff"), ("S3", "reencode_jpeg")])
def test_an_abandoned_delete_does_not_survive(env, tmp_path, monkeypatch, scenario, task):
    """'<' anywhere from [D]'s first question to the review, repeated until the
    mode list, then mode 1 with Enter everywhere: exactly the job of a mode-1
    path taken straight — no delete flag, no saved delete answer, no HHMM."""
    walker, _want, _m = _direct(tmp_path, monkeypatch, env, scenario)
    script = walker.log
    straight, _m = _run(tmp_path, "mode1", _Walker(_mode1_answers(task, env)))
    assert straight["argv"] and straight["hhmm"] == 0
    start = [q for _p, q, _v in script].index("delete.continue") + 1
    bad = []
    for k in range(start, len(script) + 1):
        try:
            got, menu = _run(tmp_path, f"abandon{k}",
                             _Walker(script=script, back_at=k,
                                     abandon=_mode1_answers(task, env)))
        except AssertionError as e:
            bad.append(f"'<' from question {k} ({script[k - 1][1]}): {e}")
            continue
        flags = {a for cmd in got["argv"] for a in cmd}
        cfg = got["config"] or {}
        if (got != straight or flags & {"--delete-source", "--delete-skipped",
                                        "--provenance", "--delete-confirm-off"}
                or any(cfg.get(f) for f in ("last_delete_skipped", "last_provenance",
                                            "last_verify_roundtrip"))
                or getattr(menu, "_delete_panel_count", None) is not None):
            bad.append(f"'<' from question {k} ({script[k - 1][1]}): the [D] survived")
    assert not bad, "\n".join(bad)


def test_back_inside_delete_lands_on_the_mode_list(env, tmp_path):
    walker = _Walker({"job.task": [TASK_KEY["archive_tiff"], "0"],
                      "job.folder": [str(env), "<"], "job.exclude": "-",
                      "mode.pick": ["D", "<"], "delete.continue": True,
                      "delete.layout": "2", "delete.sure": "<"})
    result, menu = _run(tmp_path, "t3", walker)
    asked = walker.asked
    i = asked.index("delete.sure")
    assert asked[i + 1:] == ["mode.pick", "job.folder", "job.task"], asked
    assert result["ok"] is False and result["argv"] == [] and result["config"] is None
    assert getattr(menu, "_delete_panel_count", None) is None


DELETE_FLAGS = {"--delete-source", "--delete-skipped", "--provenance", "--delete-confirm-off"}


def test_lt_at_the_mode_list_asked_again_is_the_folder(env, tmp_path):
    """The mode list comes back after an 'n' in [D]: it is the page's first
    question again, so '<' there is the previous page (the folder), as at the
    list shown the first time; going on from it, nothing of the [D] is left."""
    walker = _Walker({"job.task": [TASK_KEY["archive_tiff"], "0"],
                      "job.folder": [str(env), "<"], "job.exclude": "-",
                      "mode.pick": ["D", "<"], "delete.continue": False})
    result, _m = _run(tmp_path, "again", walker)
    assert walker.asked == ["job.task", "job.folder", "job.exclude", "mode.pick",
                            "delete.continue", "mode.pick", "job.folder", "job.task"]
    assert result["argv"] == [] and result["config"] is None
    walker = _Walker({"job.task": TASK_KEY["archive_tiff"], "job.folder": str(env),
                      "job.exclude": "-", "mode.pick": ["D", "1"], "delete.continue": True,
                      "delete.layout": "2", "delete.sure": False, "job.quality": None,
                      "review.action": "r"})
    result, _m = _run(tmp_path, "again2", walker)
    assert result["argv"] and result["hhmm"] == 0
    assert not ({a for cmd in result["argv"] for a in cmd} & DELETE_FLAGS)


@pytest.mark.parametrize("scenario,task", [("S2", "archive_tiff"), ("S3", "reencode_jpeg"),
                                           ("S8", "archive_tiff")])
def test_a_delete_abandoned_after_its_dry_run_does_not_survive(env, tmp_path, monkeypatch,
                                                               scenario, task):
    """[D], a dry run on the review (it saves the job, the delete included),
    then '<' until the mode list and mode 1: the run that follows has no
    delete flag, asks no HHMM and saves none of the [D]'s answers as the last
    job."""
    answers, _man = SCENARIOS[scenario](tmp_path, env, monkeypatch)
    answers["review.action"] = ["d", "r"]
    direct = _Walker(answers)
    want, _m = _run(tmp_path, "direct", direct)
    assert "--dry-run" in want["argv"][0] and "--delete-source" in want["argv"][0]
    assert want["hhmm"] == 1
    script = direct.log
    assert [q for _p, q, _v in script[-2:]] == ["review.action", "review.action"]
    got, menu = _run(tmp_path, "abandon",
                     _Walker(script=script, back_at=len(script),
                             abandon=_mode1_answers(task, env)))
    assert "--dry-run" in got["argv"][0] and "--delete-source" in got["argv"][0]
    final = list(got["argv"][-1])
    assert "--dry-run" not in final and final[final.index("--mode") + 1] == "1"
    assert not (set(final) & DELETE_FLAGS), final
    assert got["hhmm"] == 0
    cfg = got["config"]
    assert not any(cfg.get(f) for f in ("last_delete_skipped", "last_provenance",
                                        "last_verify_roundtrip", "last_adopt_scan"))
    assert not (cfg.get("last_advanced_options") or {}).get("delete_source")
    assert getattr(menu, "_delete_panel_count", None) is None


def test_a_preset_saved_after_back_is_the_new_job(env, tmp_path):
    """[D] and mode 2 up to the review, '<' three times (the quality, the
    output folder, the mode list), mode 1, [s]: the preset and the config are
    those of a mode-1 job taken straight."""
    base = {"job.task": TASK_KEY["archive_tiff"], "job.folder": str(env),
            "job.exclude": "-", "review.preset_name": "P [x] 5%"}
    want, _m = _run(tmp_path, "p0", _Walker({**base, "mode.pick": "1", "job.quality": "3",
                                            "review.action": ["s", "q"]}))
    walker = _Walker({**base, "job.quality": ["3", "<", "3"],
                      "mode.pick": ["D", "1"], "delete.continue": True, "delete.layout": "2",
                      "delete.sure": True, "delete.skipped": True,
                      "delete.provenance": "content",
                      "mode.cfg.output_dir": [str(tmp_path / "out [x] 5%"), "<"],
                      "review.action": ["<", "s", "q"]})
    got, _m = _run(tmp_path, "p1", walker)
    assert walker.asked.count("mode.pick") == 2 and walker.asked.count("delete.sure") == 1
    assert got["config"]["presets"]["P [x] 5%"] == want["config"]["presets"]["P [x] 5%"]
    assert got == want


# --- the review: '<' inside one of its questions changes nothing -----------

def _review_run(tmp_path, name, task, mode, review, seed=None):
    answers = {"job.task": TASK_KEY[task], "job.folder": str(review.pop("_lib")),
               "mode.pick": mode, **review}
    if task in ("archive_tiff", "restore_tiff"):
        answers.setdefault("job.exclude", "-")
    return _run(tmp_path, name, _Walker(answers), seed=seed)


def test_back_in_a_review_question_changes_nothing(env, tmp_path):
    # (a) the colour row: sRGB typed, then '<' at its second question.
    want, _m = _review_run(tmp_path, "a0", "derive_jxl", "1",
                           {"_lib": env, "job.quality": None, "review.action": "r"})
    got, _m = _review_run(tmp_path, "a1", "derive_jxl", "1",
                          {"_lib": env, "job.quality": None,
                           "review.action": [lambda w: w.row("Output colour space"), "r"],
                           "review.output_icc": "sRGB", "review.rename_from": "<"})
    assert got == want
    assert not any("--output-icc" in cmd for cmd in got["argv"])
    # (b) the expert flags.
    got, _m = _review_run(tmp_path, "b1", "derive_jxl", "1",
                          {"_lib": env, "job.quality": None,
                           "review.action": ["x", "r"], "review.expert": "<"})
    assert got == want
    # (c) save as a preset: '<' at the name, then at "overwrite?": nothing saved.
    def seed(cfg):
        cfg.save_preset("OLD [x] 5%", cfg.session_snapshot())
    menu, path = _menu(tmp_path, "c0", seed)
    before = path.read_bytes()
    got, menu = _review_run(tmp_path, "c0", "derive_jxl", "1",
                            {"_lib": env, "job.quality": None,
                             "review.action": ["s", "s", "q"],
                             "review.preset_name": ["<", "OLD [x] 5%"],
                             "review.preset_overwrite": "<"})
    assert path.read_bytes() == before and got["argv"] == [] and got["ok"] is False
    # (d) the [a] screen: one option changed, '<' at another's value, '<' at
    # the danger question, '<' at the screen: back on the review, the first
    # option still changed.
    want, _m = _review_run(tmp_path, "d0", "recover_jpeg", "1",
                           {"_lib": env, "review.action": "r"})
    got, _m = _review_run(tmp_path, "d1", "recover_jpeg", "1",
                          {"_lib": env, "review.action": ["a", "r"],
                           "opt.screen": [lambda w: w.option("--auto-repair-jbrd"),
                                          lambda w: w.option("--output-suffix"),
                                          lambda w: w.option("--no-md5"), "<"],
                           "opt.output_suffix": "<", "opt.danger": "<"})
    cmd = got["argv"][-1]
    assert "--auto-repair-jbrd" in cmd
    assert "--output-suffix" not in cmd and "--no-md5" not in cmd
    assert [a for a in cmd if a != "--auto-repair-jbrd"] == list(want["argv"][-1])


# --- while a job runs, '<' is never a yes -------------------------------------

def _typed(monkeypatch, answers, prompts=None):
    """builtins.input answers from a list (an error when it runs out)."""
    left = list(answers)

    def fake(prompt=""):
        if prompts is not None:
            prompts.append(prompt)
        if not left:
            raise AssertionError(f"no answer left (prompt {prompt!r})")
        value = left.pop(0)
        if isinstance(value, BaseException):
            raise value
        return value
    monkeypatch.setattr(builtins, "input", fake)
    return left


def _said(text, out):
    return " ".join(text.split()) in " ".join(out.split())


def test_back_is_off_while_a_job_runs(env, tmp_path, monkeypatch, capsys):
    # (a) The lossy "delete already-converted?" asked by execute_workflow for
    # a --delete-skipped of the expert flags: '<' is refused, the "n" counts,
    # the job is not run.
    menu, _p = _menu(tmp_path, "a")
    menu._ui = wp.PlainUI()
    left = _typed(monkeypatch, [TASK_KEY["reencode_jpeg"], str(env), "1", "",
                                "x", "--delete-source --delete-skipped", "r", "<", "n"])
    assert menu.new_job_flow(STATUS) is False
    assert left == [] and _CALLS == [] and _HHMM == []
    assert _said(wp._BACK_OFF_NOTE, capsys.readouterr().out)
    # (b) The HHMM token: '<' is a wrong token, nothing runs.
    monkeypatch.setattr(wp.InteractiveMenu, "_confirm_hhmm", _REAL_CONFIRM_HHMM)
    answers, _man = _s8(tmp_path, env, monkeypatch)
    answers["gate.hhmm"] = "<"
    walker = _Walker(answers)
    result, _m = _run(tmp_path, "b", walker)
    assert result["argv"] == [] and result["ok"] is False
    assert walker.asked[-2:] == ["review.action", "gate.hhmm"]
    assert any("Confirmation failed" in line for line in walker.output)
    # ... and the plain renderer's ask_raw hands '<' back even with back on.
    _typed(monkeypatch, ["<"])
    with wp._back_scope(True, page="review"):
        assert wp.PlainUI().ask_raw("gate.hhmm") == "<"
    # (c) execute_workflow runs with back off.
    seen = []
    monkeypatch.setattr(wp.InteractiveMenu, "execute_workflow",
                        lambda self, wf, status: (seen.append(wp._BACK.on), True)[1])
    answers, _man = _s1(tmp_path, env, monkeypatch)
    result, _m = _run(tmp_path, "c", _Walker(answers))
    assert result["ok"] is True and seen == [False]


# --- outside a New job, '<' is refused ----------------------------------------

@pytest.fixture(params=["plain", "rich"])
def renderer(request, monkeypatch):
    if request.param == "rich":
        pytest.importorskip("rich")
        from rich.console import Console
        monkeypatch.setattr(wp, "RICH_AVAILABLE", True)
        monkeypatch.setattr(wp, "console", Console(file=io.StringIO(), width=240,
                                                   color_system=None))
        return wp.RichUI()
    return wp.PlainUI()


def test_back_is_refused_outside_a_new_job(env, tmp_path, monkeypatch, capsys, renderer):
    menu, path = _menu(tmp_path, "t6")
    menu._ui = renderer
    note = wp._BACK_OFF_NOTE
    # The main menu.
    _typed(monkeypatch, ["<", "0"])
    assert menu.show_main_menu(False) == "0"
    assert _said(note, capsys.readouterr().out)
    # Settings (menu 9 -> 1): '<' at the workers, then Enter everywhere.
    workers = menu.config.config.default_workers
    _typed(monkeypatch, ["", "<"] + [""] * 8)
    menu.edit_settings()
    assert menu.config.config.default_workers == workers
    assert _said(note, capsys.readouterr().out)
    # A repeat: '<' at "Run this job?", then n: nothing runs.
    session = {"last_input_dir": str(env), "last_origin_format": "tiff",
               "last_dest_format": "jxl", "last_conversion_type": "jxl_tiff_encoder",
               "last_output_mode": "1"}
    _typed(monkeypatch, ["", "", "", "<", "n"])
    assert menu._run_saved_session(session, STATUS) is False and _CALLS == []
    assert _said(note, capsys.readouterr().out)
    # The presets menu.
    _typed(monkeypatch, ["<", "b"])
    menu.presets_menu(STATUS)
    assert _said(note, capsys.readouterr().out)
    # setup's own menu (the layer refuses it there as everywhere).
    _typed(monkeypatch, ["<", "0"])
    assert renderer.choose("setup.main", "Choice", [("1", "a"), ("0", "exit")], "1") == "0"
    assert _said(note, capsys.readouterr().out)


def test_a_refused_lt_is_never_the_default_answer(monkeypatch, renderer):
    """With back off, '<' is not the Enter of a question: a confirmation whose
    default is yes still waits for its answer, a choice for one of its own."""
    _typed(monkeypatch, ["<", " < ", "n"])
    assert renderer.confirm("restamp.run", "Run?", True) is False
    _typed(monkeypatch, ["<", "n"])
    assert renderer.ask_yes("icccache.confirm", "Clear?", "Clear? [Y/n]: ", True) is False
    _typed(monkeypatch, ["<", "y"])
    assert renderer.ask_yes("manifest.run_anyway_cross", "Run?", "Run? [y/N]: ", False) is True
    left = _typed(monkeypatch, ["<", "path"])
    assert renderer.ask_line("session.x", "Match", "Match [adopt]: ", default="adopt",
                             choices=["path", "content", "adopt"]) == "path"
    assert left == []


# --- Ctrl+C is never back ------------------------------------------------------

@pytest.mark.parametrize("where", ["delete", "review", "run"])
def test_ctrl_c_is_never_back(env, tmp_path, monkeypatch, capsys, where):
    """Ctrl+C in the middle of [D], inside a question of the review, or while
    the job runs: it leaves new_job_flow as it is, back is off again, and a
    New job started afterwards in the same menu has its '<' and no delete."""
    menu, path = _menu(tmp_path, f"cc{where}")
    menu._ui = wp.PlainUI()
    if where == "delete":
        typed = [TASK_KEY["archive_tiff"], str(env), "-", "D", "y", "2", KeyboardInterrupt()]
    elif where == "review":
        typed = [TASK_KEY["archive_tiff"], str(env), "-", "1", "", "x", KeyboardInterrupt()]
    else:
        typed = [TASK_KEY["archive_tiff"], str(env), "-", "1", "", "r"]

    def interrupted(self, cmd, *a, **k):
        raise KeyboardInterrupt
    with monkeypatch.context() as m:
        if where == "run":
            m.setattr(wp.InteractiveMenu, "_stream_child", interrupted)
        _typed(m, typed)
        with pytest.raises(KeyboardInterrupt):
            menu.new_job_flow(STATUS)
    assert (wp._BACK.on, wp._BACK.page, wp._BACK.asked) == (False, None, None)
    assert _CALLS == []
    if where != "run":
        assert not path.exists()
    capsys.readouterr()
    _typed(monkeypatch, ["<", "0"])
    assert menu.show_main_menu(False) == "0"
    assert _said(wp._BACK_OFF_NOTE, capsys.readouterr().out)
    left = _typed(monkeypatch, [TASK_KEY["archive_tiff"], str(env), "<", str(env), "-",
                                "1", "", "r"])
    assert menu.new_job_flow(STATUS) is True and left == [] and _HHMM == []
    assert len(_CALLS) == 1 and not (set(_CALLS[0]) & DELETE_FLAGS)


# --- EOF is never back ----------------------------------------------------------

@pytest.mark.parametrize("where", ["exclude", "delete"])
def test_eof_is_never_back(env, tmp_path, monkeypatch, renderer, where):
    menu, path = _menu(tmp_path, f"t7{where}")
    menu._ui = renderer
    if where == "exclude":
        _typed(monkeypatch, [TASK_KEY["archive_tiff"], str(env), EOFError()])
    else:
        _typed(monkeypatch, [TASK_KEY["archive_tiff"], str(env), "-", "D", "y", "1",
                             EOFError()])
    with pytest.raises(EOFError):
        menu.new_job_flow(STATUS)
    assert not path.exists() and _CALLS == []
    assert wp._BACK.on is False and wp._BACK.asked is None


# --- only the bare '<' ------------------------------------------------------------

def test_an_answer_that_starts_with_lt_is_an_answer(env, tmp_path):
    """Control: '<old>;tmp' is a folder exclusion like any other."""
    answers, _m = _s1(tmp_path, env, None)
    answers["job.exclude"] = "<old>;tmp"
    result, _m = _run(tmp_path, "t8a", _Walker(answers))
    cmd = list(result["argv"][-1])
    assert cmd[cmd.index("--exclude-folders") + 1] == "<old>;tmp"


def test_only_a_bare_lt_is_back(env, tmp_path):
    answers, _m = _s1(tmp_path, env, None)
    answers["job.exclude"] = [" < ", "-"]
    walker = _Walker(answers)
    result, _m = _run(tmp_path, "t8b", walker)
    assert walker.asked[:5] == ["job.task", "job.folder", "job.exclude", "job.folder",
                                "job.exclude"]
    assert result["ok"] is True and "--exclude-folders" not in result["argv"][-1]


# --- the declarations ---------------------------------------------------------------

def _source():
    src = (SCRIPTS / "jxl_photo.py").read_text(encoding="utf-8")
    return src, ast.parse(src)


def _qid_of(node):
    """The question id of a call: the literal, an f-string's fixed parts with
    '{}' in its holes, or None."""
    if not node.args:
        return None
    a = node.args[0]
    if isinstance(a, ast.Constant) and isinstance(a.value, str):
        return a.value
    if isinstance(a, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in a.values)
    return None


def _matches(qid, pattern):
    if pattern.endswith(".*"):
        return qid.startswith(pattern[:-1])
    return qid == pattern


def _job_page_patterns():
    return [p for _page, qids in wp._JOB_PAGES for p in qids]


def _declared(qid):
    if any(_matches(qid, p) for p in _job_page_patterns()):
        return True
    return qid in wp._RUN_QUESTIONS or qid.startswith(tuple(wp._BACK_OFF_PREFIXES))


def _question_calls(tree):
    """(call, enclosing function names outermost first) of every question."""
    names = set(QUESTION_METHODS) | {"ask_raw", "_ask_number"}
    out = []

    def walk(node, stack):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                walk(child, stack + [child])
                continue
            if (isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute)
                    and child.func.attr in names):
                out.append((child, stack))
            walk(child, stack)
    walk(tree, [])
    return out


def test_every_question_id_is_declared():
    _src, tree = _source()
    bad = []
    for call, stack in _question_calls(tree):
        qid = _qid_of(call)
        where = stack[-1].name if stack else "?"
        if qid is None:
            if where not in ("_ask_option_value", "_ask_number"):
                bad.append(f"line {call.lineno} ({where}): a question id that is not a literal")
            continue
        if not _declared(qid):
            bad.append(f"line {call.lineno} ({where}): {qid!r}")
    assert not bad, (
        "question ids declared nowhere — put each in _JOB_PAGES (the page of a New job "
        "that asks it), _RUN_QUESTIONS (asked while a job runs) or _BACK_OFF_PREFIXES "
        "(a screen without back); AGENTS.md, \"The wizard's back\":\n" + "\n".join(bad))


@pytest.mark.parametrize("scenario", sorted(SCENARIOS))
def test_each_question_is_asked_on_its_page(env, tmp_path, monkeypatch, scenario):
    monkeypatch.setattr(wp._BACK, "trace", [])
    _direct(tmp_path, monkeypatch, env, scenario)
    pages = dict(wp._JOB_PAGES)
    bad = []
    for page, qid in wp._BACK.trace:
        if page is None:
            if qid not in wp._RUN_QUESTIONS:
                bad.append(f"{qid!r} asked outside the pages of a New job")
        elif not any(_matches(qid, p) for p in pages[page]):
            bad.append(f"{qid!r} asked on page {page!r}, which does not declare it")
    assert wp._BACK.trace and not bad, "\n".join(bad)


def test_job_pages_keep_their_state_in_the_workflow():
    _src, tree = _source()
    patterns = _job_page_patterns()
    owners = {}
    for call, stack in _question_calls(tree):
        qid = _qid_of(call)
        if stack and qid is not None and any(_matches(qid, p) for p in patterns):
            owners[id(stack[0])] = stack[0]
    assert owners
    # ... and every method of the menu those functions call (self.x(...)), as
    # far as it goes: a helper that asks nothing can keep state too. The
    # review screen is left out ([s], [d] and [r] save on purpose), and so is
    # all that only it reaches.
    menu = next(n for n in tree.body
                if isinstance(n, ast.ClassDef) and n.name == "InteractiveMenu")
    methods = {f.name: f for f in menu.body if isinstance(f, ast.FunctionDef)}
    checked = {}
    todo = [fn for fn in owners.values() if fn.name != "_review_screen"]
    while todo:
        fn = todo.pop()
        if id(fn) in checked:
            continue
        checked[id(fn)] = fn
        for c in ast.walk(fn):
            if (isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                    and isinstance(c.func.value, ast.Name) and c.func.value.id == "self"
                    and c.func.attr in methods and c.func.attr != "_review_screen"):
                todo.append(methods[c.func.attr])
    assert len(checked) > len(owners) - 1
    bad = []
    for fn in checked.values():
        for node in ast.walk(fn):
            targets = []
            if isinstance(node, ast.Assign):
                targets = node.targets
            elif isinstance(node, (ast.AugAssign, ast.AnnAssign)):
                targets = [node.target]
            for t in targets:
                for sub in ast.walk(t):
                    if not isinstance(sub, ast.Attribute):
                        continue
                    if (isinstance(sub.value, ast.Name) and sub.value.id == "self"
                            and sub.attr != "_delete_panel_count"):
                        bad.append(f"{fn.name}: self.{sub.attr} = ... (line {sub.lineno})")
                    if (isinstance(sub.value, ast.Attribute) and sub.value.attr == "config"
                            and isinstance(sub.value.value, ast.Attribute)
                            and sub.value.value.attr == "config"):
                        bad.append(f"{fn.name}: config.config.{sub.attr} = ... "
                                   f"(line {sub.lineno})")
            if isinstance(node, ast.Call):
                name = (node.func.attr if isinstance(node.func, ast.Attribute)
                        else getattr(node.func, "id", None))
                if name in ("save_config", "save_last_session", "save_preset", "setattr"):
                    bad.append(f"{fn.name}: {name}() (line {node.lineno})")
    assert not bad, (
        "a page of a New job keeps state outside the workflow, which '<' cannot take "
        "back (AGENTS.md, \"The wizard's back\"):\n" + "\n".join(bad))


# --- the renderers read '<' from the keyboard --------------------------------------

def test_rich_and_plain_take_lt_from_the_keyboard(env, tmp_path, monkeypatch, renderer):
    menu, path = _menu(tmp_path, "t12")
    menu._ui = renderer
    monkeypatch.setattr(wp._BACK, "trace", [])
    left = _typed(monkeypatch, [TASK_KEY["archive_tiff"], str(env), "<", str(env), "-",
                                "1", "3", "<", "3", "q"])
    assert menu.new_job_flow(STATUS) is False
    assert left == [] and _CALLS == [] and not path.exists()
    assert [q for _p, q in wp._BACK.trace] == [
        "job.task", "job.folder", "job.exclude", "job.folder", "job.exclude", "mode.pick",
        "job.quality", "review.action", "job.quality", "review.action"]


# --- what keeps a back from getting lost ----------------------------------------

def test_the_layer_and_the_wizard_cannot_lose_a_back():
    _src, tree = _source()
    classes = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}
    bad = []

    def calls(fn):
        return {(c.func.attr if isinstance(c.func, ast.Attribute) else getattr(c.func, "id", None))
                for c in ast.walk(fn) if isinstance(c, ast.Call)}

    for cls in ("PlainUI", "RichUI", "ScriptedUI"):
        methods = {f.name: f for f in classes[cls].body if isinstance(f, ast.FunctionDef)}
        for name in QUESTION_METHODS:
            if name not in methods:
                bad.append(f"{cls}.{name} is missing")
                continue
            called = calls(methods[name])
            if not ({"_back_asking", "_answer"} & called):
                bad.append(f"{cls}.{name} does not note its question (_back_asking)")
        if "ask_raw" in methods and "_back_typed" in calls(methods["ask_raw"]):
            bad.append(f"{cls}.ask_raw reads '<' (the HHMM token never goes back)")
    if "_back_typed" in calls(next(f for f in classes["UI"].body
                                   if isinstance(f, ast.FunctionDef) and f.name == "ask_raw")):
        bad.append("UI.ask_raw reads '<'")
    for node in ast.walk(classes["InteractiveMenu"]):
        if isinstance(node, ast.ExceptHandler):
            if node.type is None:
                bad.append(f"a bare except: at line {node.lineno}")
            elif isinstance(node.type, ast.Name) and node.type.id == "BaseException":
                bad.append(f"except BaseException at line {node.lineno}")
            elif isinstance(node.type, ast.Tuple) and any(
                    isinstance(e, ast.Name) and e.id == "BaseException" for e in node.type.elts):
                bad.append(f"except (..., BaseException) at line {node.lineno}")
    assert issubclass(wp._GoBack, BaseException) and not issubclass(wp._GoBack, Exception)
    assert not bad, "\n".join(bad)


# --- #933: a save of a job starts from the task's memory as the job found it ----
#
# Every save of a job ([s], [d], [r]) builds its task's entry from the memory
# as the JOB started (workflow['_task_memory_before']), never from what an
# earlier save of the same job wrote: a [D] (or a guard answer) the user left
# after a dry run leaves nothing. A sync between two real [D] jobs still keeps
# their answers (rc5, #704-#709: the owner's call, alternative B).

D_FIELDS = ("last_delete_skipped", "last_provenance", "last_verify_roundtrip",
            "last_adopt_scan")
SESSION_ANSWERS = {"session.folder": None, "session.overwrite": "2",
                   "session.dry_run": False, "session.proceed": True}


def _task_entry(result, task):
    return ((result["config"] or {}).get("task_memory") or {}).get(task) or {}


def _flag_value(cmd, flag):
    cmd = list(cmd)
    return cmd[cmd.index(flag) + 1] if flag in cmd else None


def _abandoned_after_dry_run(tmp_path, monkeypatch, lib, scenario, task, way, name):
    """[D] path of `scenario`, [d] on the review, then back to the mode list
    ('<' at every question, or [b]) and mode 1, [r]. Returns (result, menu)."""
    answers, _man = SCENARIOS[scenario](tmp_path, lib, monkeypatch)
    if way == "lt":
        answers["review.action"] = ["d", "r"]
        direct = _Walker(answers)
        _run(tmp_path, f"{name}-direct", direct)
        walker = _Walker(script=direct.log, back_at=len(direct.log),
                         abandon=_mode1_answers(task, lib))
    else:
        walker = _Walker(dict(answers, **{"mode.pick": ["D", "1"],
                                          "review.action": ["d", "b", "r"]}))
    return _run(tmp_path, name, walker)


@pytest.mark.parametrize("way", ["lt", "b"])
@pytest.mark.parametrize("scenario,task", [("S2", "archive_tiff"), ("S3", "reencode_jpeg"),
                                           ("S8", "archive_tiff")])
def test_t933_an_abandoned_d_leaves_nothing_in_the_task_memory(env, tmp_path, monkeypatch,
                                                                scenario, task, way):
    got, menu = _abandoned_after_dry_run(tmp_path, monkeypatch, env, scenario, task, way, "t1")
    assert "--delete-source" in got["argv"][0] and "--dry-run" in got["argv"][0]
    final = list(got["argv"][-1])
    assert final[final.index("--mode") + 1] == "1" and not (set(final) & DELETE_FLAGS)
    entry = _task_entry(got, task)
    assert entry and not any(entry.get(f) for f in D_FIELDS), entry
    # "Repeat last job" runs that mode-1 job, nothing of the [D].
    menu._ui = wp.ScriptedUI(dict(SESSION_ANSWERS))
    del _CALLS[:]
    menu._run_saved_session(menu.config.session_snapshot(), STATUS)
    assert _CALLS and list(_CALLS[-1])[2:] == final[2:]


@pytest.mark.parametrize("way", ["lt", "b"])
def test_t933_the_next_d_of_the_task_starts_from_the_scripts(env, tmp_path, monkeypatch, way):
    _abandoned_after_dry_run(tmp_path, monkeypatch, env, "S2", "archive_tiff", way, "t2")
    answers, _m = _s2(tmp_path, env, monkeypatch)
    nxt = _Walker(dict(answers, **{"delete.skipped": None, "delete.provenance": None,
                                   "delete.adopt_scan": None, "review.action": ["d", "q"]}))
    got, _m = _run(tmp_path, "t2", nxt)
    cmd = list(got["argv"][-1])
    assert "--delete-source" in cmd and "--delete-skipped" not in cmd, cmd
    assert _flag_value(cmd, "--provenance") in (
        None, wp._child_default("jxl_tiff_encoder", "provenance")), cmd


def test_t933_control_a_d_job_keeps_its_answers(env, tmp_path, monkeypatch):
    answers, _m = _s2(tmp_path, env, monkeypatch)
    answers.update({"delete.provenance": "content", "review.action": ["s", "r"],
                    "review.preset_name": "D [x] 5%"})
    got, menu = _run(tmp_path, "t3", _Walker(answers))
    direct = list(got["argv"][-1])
    assert "--delete-skipped" in direct and _flag_value(direct, "--provenance") == "content"
    entry = _task_entry(got, "archive_tiff")
    assert entry["last_delete_skipped"] is True and entry["last_provenance"] == "content"
    for session in (menu.config.session_snapshot(),
                    wp._preset_session(menu.config.config.presets["D [x] 5%"])):
        menu._ui = wp.ScriptedUI(dict(SESSION_ANSWERS))
        del _CALLS[:]
        menu._run_saved_session(session, STATUS)
        assert _CALLS and list(_CALLS[-1])[2:] == direct[2:]
    nxt = _Walker(dict(answers, **{"delete.skipped": None, "delete.provenance": None,
                                   "review.action": ["d", "q"]}))
    got2, _m = _run(tmp_path, "t3", nxt)
    cmd = list(got2["argv"][-1])
    assert "--delete-skipped" in cmd and _flag_value(cmd, "--provenance") == "content"


def test_t933_a_preset_saved_after_an_abandoned_d(env, tmp_path, monkeypatch):
    answers, _m = _s2(tmp_path, env, monkeypatch)
    walker = _Walker(dict(answers, **{"mode.pick": ["D", "1"],
                                      "review.action": ["d", "b", "s", "q"],
                                      "review.preset_name": "P [x] 5%"}))
    got, _m = _run(tmp_path, "t4", walker)
    preset = got["config"]["presets"]["P [x] 5%"]
    assert not any(preset.get(f) for f in D_FIELDS), preset
    assert not any(preset["job"]["options"].get(f[len("last_"):]) for f in D_FIELDS)
    assert not (preset.get("last_advanced_options") or {}).get("delete_source")
    entry = _task_entry(got, "archive_tiff")
    assert not any(entry.get(f) for f in D_FIELDS), entry


def test_t933_a_left_d_layout_does_not_fill_the_d_run(env, tmp_path):
    """[D] layout 2 + adopt, [d], [b], [D] layout 1 (no provenance question),
    [r]: the provenance the run did not ask is the task's as the job found it."""
    w = _Walker({"job.task": TASK_KEY["archive_tiff"], "job.folder": str(env),
                 "job.exclude": "-", "mode.pick": ["D", "D"], "delete.continue": True,
                 "delete.layout": ["2", "1"], "delete.sure": True,
                 "delete.skipped": [True, False], "delete.provenance": "adopt",
                 "delete.adopt_scan": True, "mode.cfg.output_dir": str(tmp_path / "out [x] 5%"),
                 "job.quality": "3", "review.action": ["d", "b", "r"]})
    got, _m = _run(tmp_path, "t5", w)
    final = list(got["argv"][-1])
    assert "--delete-source" in final and final[final.index("--mode") + 1] == "1"
    entry = _task_entry(got, "archive_tiff")
    assert entry["last_delete_skipped"] is False and entry.get("last_provenance") is None, entry


def test_t933_a_left_guard_answer_does_not_fill_the_d_run(env, tmp_path):
    """Mode 3 with the guard off, [d], [b], [D] layout 1, [r]: the guard the
    [D] run did not offer is the task's as the job found it."""
    w = _Walker({"job.task": TASK_KEY["archive_tiff"], "job.folder": str(env),
                 "job.exclude": "-", "mode.pick": ["3", "D"], "delete.continue": True,
                 "delete.layout": "1", "delete.sure": True, "delete.skipped": False,
                 "job.quality": "3", "review.overwrite_guard": False,
                 "review.action": [lambda w: w.row("Overwrite guard"), "d", "b", "r"]})
    got, _m = _run(tmp_path, "t6", w)
    assert "--no-overwrite-guard" in got["argv"][0]
    assert "--delete-source" in got["argv"][-1]
    assert _task_entry(got, "archive_tiff").get("last_overwrite_guard") is None


def test_t933_control_a_sync_between_two_d_jobs_keeps_the_answers(env, tmp_path, monkeypatch):
    """rc5 (#704-#709), kept by the owner's call: a real [D] run, then a job
    of the same task without [D] (mode 1), then a new [D] — Enter there gives
    the real [D]'s answers."""
    answers, _m = _s2(tmp_path, env, monkeypatch)
    answers["delete.provenance"] = "content"
    first, _m = _run(tmp_path, "t7", _Walker(answers))                         # [D], [r]
    assert "--delete-skipped" in first["argv"][-1]
    got, _m = _run(tmp_path, "t7", _Walker(_mode1_answers("archive_tiff", env)))
    assert not (set(got["argv"][-1]) & DELETE_FLAGS)
    entry = _task_entry(got, "archive_tiff")
    assert entry["last_delete_skipped"] is True and entry["last_provenance"] == "content", entry
    nxt = _Walker(dict(answers, **{"delete.skipped": None, "delete.provenance": None,
                                   "review.action": ["d", "q"]}))
    got2, _m = _run(tmp_path, "t7", nxt)
    cmd = list(got2["argv"][-1])
    assert "--delete-skipped" in cmd and _flag_value(cmd, "--provenance") == "content", cmd


def test_t933_a_folder_list_whose_delete_was_left(env, tmp_path, monkeypatch):
    answers, manifest = _s7(tmp_path, env, monkeypatch)
    answers.update({"manifest.delete": [True, False], "review.action": ["d", "b", "r"]})
    got, _m = _run(tmp_path, "t9", _Walker(answers), manifest=True)
    assert any("--delete-source" in cmd and "--dry-run" in cmd for cmd in got["argv"])
    runs = [cmd for cmd in got["argv"] if "--dry-run" not in cmd]
    assert runs and not any(set(cmd) & DELETE_FLAGS for cmd in runs)
    entry = _task_entry(got, "archive_tiff")
    assert not any(entry.get(f) for f in D_FIELDS), entry

def test_t933_back_to_the_task_after_a_dry_run(env, tmp_path):
    """S2's [D], [d], '<' page by page back to the task, the same task, mode 1,
    [r]: the task page reads the memory as the JOB started, not the [d]'s."""
    w = _Walker({"job.task": TASK_KEY["archive_tiff"],
                 "job.folder": [str(env), "<", str(env)], "job.exclude": "-",
                 "mode.pick": ["D", "<", "1"], "delete.continue": True, "delete.layout": "2",
                 "delete.sure": True, "delete.skipped": True, "delete.provenance": "adopt",
                 "delete.adopt_scan": True,
                 "mode.cfg.output_dir": [str(tmp_path / "out [x] 5%"), "<"],
                 "job.quality": ["3", "<", None], "review.action": ["d", "<", "r"]})
    got, _m = _run(tmp_path, "t10", w)
    assert w.asked.count("job.task") == 2, w.asked
    final = list(got["argv"][-1])
    assert final[final.index("--mode") + 1] == "1" and not (set(final) & DELETE_FLAGS)
    entry = _task_entry(got, "archive_tiff")
    assert entry and not any(entry.get(f) for f in D_FIELDS), entry

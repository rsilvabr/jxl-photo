"""How long each test took in the last whole run: tests/times.txt (not kept by git).

A run that is given whole test files notes there, at its end, how long each test took that
passed (with what was made ready for it and cleared away after it), and names the 20 longest.
What several tests share (a library made once for a whole file) stands in a column of its own, in
the line of each that needs it: alone, any of them would have to make it.
Parts of the suite can be run one after another: each takes the lines of its own files' place.
Not noted: a run of single tests (`::`, `-k`, `-m`, the quick list), one that was ended before its
time, one with JXLPHOTO_TESTS_OWN_PROCESS (slower), and a test that failed or was skipped (its
line of before stays). `python tests/which.py --make-quick` makes tests/quick.txt of it.
"""
import os
import time
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
FILE = _TESTS / "times.txt"
LONGEST = 20


def read(path=None):
    """{test: (its own seconds, those of what it shares)}, {} without a file."""
    try:
        lines = Path(path or FILE).read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    lines = [ln.split("\t", 2) for ln in lines]
    return {x[2]: (float(x[0]), float(x[1])) for x in lines if len(x) == 3}


def write(took, path=None):
    path = Path(path or FILE)
    part = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    part.write_text("".join(f"{own:.3f}\t{shared:.1f}\t{test}\n"
                            for test, (own, shared) in sorted(took.items())),
                    encoding="utf-8", newline="\n")
    os.replace(part, path)


def joined(was, took, seen):
    """The times of before with those of this run in the place of its files' own: a test of
    these files that is no more leaves, one that gave no time (failed, skipped) keeps its line."""
    files = {t.split("::")[0] for t in seen}
    out = {t: s for t, s in was.items() if t.split("::")[0] not in files or t in seen}
    out.update(took)
    return out


class Shared:
    """The plugin of every process that runs tests: how long the fixtures of a whole file (or
    more) took, told with each test that uses them."""

    def __init__(self):
        self.took, self.paid = {}, 0

    @pytest.hookimpl(hookwrapper=True)
    def pytest_fixture_setup(self, fixturedef):
        start = time.perf_counter()
        yield
        if fixturedef.scope != "function":
            self.took[id(fixturedef)] = time.perf_counter() - start
            self.paid += self.took[id(fixturedef)]

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_setup(self, item):
        self.paid = 0
        yield
        defs = getattr(item, "_request", None) and item._request._fixture_defs.values() or ()
        shared = sum(self.took.get(id(d), 0) for d in defs)
        if shared >= 0.05:
            item.user_properties.append(("shared", (round(shared, 2), round(self.paid, 2))))


class Times:
    """The plugin of the main process of a run (tests/conftest.py registers both)."""

    def __init__(self, config):
        o = config.option
        picked = any("::" in str(a) for a in config.args) or o.keyword or o.markexpr \
            or any(getattr(o, x, None) for x in ("deselect", "lf", "quick"))
        self.noted = not picked and not os.environ.get("JXLPHOTO_TESTS_OWN_PROCESS")
        # pytest names a test from the folder it was started in; here always from the repository's.
        root = Path(config.rootpath).resolve()
        self.before = "tests/" if root == _TESTS else ""
        self.noted = self.noted and root in (_TESTS, _TESTS.parent)
        self.took, self.shared = {}, {}
        self.seen, self.no, self.whole = set(), set(), False

    def pytest_runtest_logreport(self, report):
        test = self.before + report.nodeid
        self.seen.add(test)
        self.took[test] = self.took.get(test, 0) + report.duration
        for name, value in getattr(report, "user_properties", ()):
            if name == "shared":
                self.shared[test] = value
        if report.outcome != "passed":
            self.no.add(test)

    def pytest_sessionfinish(self, session, exitstatus):
        # 0: all green, 1: some red. Anything else: ended before its time.
        self.whole = int(exitstatus) in (0, 1) and not session.shouldstop and not session.shouldfail

    def pytest_terminal_summary(self, terminalreporter):
        good = {t: s for t, s in self.took.items() if t not in self.no}
        if not (self.noted and self.whole and good):
            return
        split = {}
        for test, secs in good.items():
            shared, paid = self.shared.get(test, (0, 0))
            split[test] = max(0, secs - paid), shared
        write(joined(read(), split, self.seen))
        terminalreporter.section(f"the {min(LONGEST, len(good))} longest of {len(good)} tests, "
                                 f"{sum(good.values()):.0f} s together (all: tests/{FILE.name})")
        for test, secs in sorted(good.items(), key=lambda x: -x[1])[:LONGEST]:
            terminalreporter.write_line(f"{secs:7.1f} s  {test}")

#!/usr/bin/env python3
"""The short pages stay short (owner's rules: the README must not grow, 2026-11-11;
docs/performance.md is short on purpose, 2026-11-16). Plan
AI_tools/261201_Fable_plan_docs-architecture.md, section 12.

A guide (docs/guide_*.md) not written yet is simply not there to measure.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent

LIMITS = [("README.md", 270), ("docs/performance.md", 240)]
GUIDE_LIMIT = 300


def _lines(path):
    return len(path.read_text(encoding="utf-8").splitlines())


@pytest.mark.parametrize("doc,limit", LIMITS, ids=[d for d, _ in LIMITS])
def test_short_pages_stay_short(doc, limit):
    n = _lines(REPO / doc)
    assert n <= limit, f"{doc} has {n} lines; at most {limit} (move the detail to a page of docs/)"


def test_the_readme_has_one_whats_new():
    heads = [l for l in (REPO / "README.md").read_text(encoding="utf-8").splitlines()
             if re.match(r"^#{1,6}\s.*what'?s new", l, re.IGNORECASE)]
    assert len(heads) == 1, ("README.md keeps the What's new of the current release only "
                             f"(docs/whats_new.md has the others); found {heads}")


def test_guides_stay_short():
    long_ = {p.name: _lines(p) for p in sorted((REPO / "docs").glob("guide_*.md"))}
    long_ = {k: v for k, v in long_.items() if v > GUIDE_LIMIT}
    assert not long_, f"guides over {GUIDE_LIMIT} lines: {long_}"

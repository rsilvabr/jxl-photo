"""What the window says of JPEGs exported again (3.0.0-beta2, VN-0): each code of the
scripts has a sentence in both languages, the numbers are the wizard's own, and a preset that
keeps the older JXLs apart is not said to replace them."""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytest.importorskip("tifffile")

import jxl_jpeg_transcoder as tra
import jxl_photo as wizard
import jxl_photo_common as common
from gui import presets, routine, summary

WORDS = {k: v for f in (ROOT / "gui" / "web" / "strings").glob("*.json") for k, v in json.loads(f.read_text("utf-8")).items()}


def test_every_code_of_the_scripts_has_words():
    assert routine.AGAIN == {"why.again_": tra.NEW_EXPORT_WHY, "why.cut_": tuple(common.ASIDE_CUT_WHY)}
    for k, codes in routine.AGAIN.items():
        for c in codes:
            en, pt = WORDS[k + c]["en"], WORDS[k + c]["pt"]
            assert en and pt and en != pt and not re.search(r"\b(all|tudo)\b", en + " " + pt)
    code = (ROOT / "jxl_jpeg_transcoder.py").read_text("utf-8")
    body = code[code.index("def _other_export_why"):code.index("def _turned(")]
    assert set(re.findall(r'return \(?"(\w+)", ', body)) <= set(tra.NEW_EXPORT_WHY)


def test_the_numbers_are_the_ones_the_wizard_writes():
    labels = {"new_exports": common.SUMMARY_NEW_EXPORT, "new_data": common.SUMMARY_NEW_DATA, "put_back": common.SUMMARY_PUT_BACK, "waiting": common.SUMMARY_WAITING}
    m = wizard.InteractiveMenu.__new__(wizard.InteractiveMenu)
    totals = {k: 0 for k in ("ok", "overwritten", "skipped", "unreadable", "errors")}
    text = "\n".join(t for t, _s in m._build_manifest_summary_lines([], totals, {v: n for n, v in enumerate(labels.values(), 3)}, [], [], [], 0, 0, 0, False, False))
    got = summary.read_summary(text)
    assert {k: got[k] for k in labels} == {k: n for n, k in enumerate(labels, 3)} and set(labels) <= set(summary.COUNTED)


@pytest.mark.parametrize("more, apart", [({}, False), ({"last_extra_options": {"new_export": "replace"}}, True), ({"last_extra_options": {"new_export": "refuse"}}, False),
                                         ({"last_expert_flags": "--new-export replace"}, True), ({"last_expert_flags": "--new-export=replace"}, True),
                                         ({"last_extra_options": {"new_export": "replace"}, "last_expert_flags": "--new-export refuse"}, False),
                                         ({"last_extra_options": {"new_export": "replace"}, "last_conversion_type": "convert_lossy"}, False)])
def test_which_presets_keep_the_older_ones_apart(tmp_path, more, apart):
    s = {"last_input_dir": str(tmp_path), "last_origin_format": "jpeg", "last_dest_format": "jxl", "last_output_mode": 3, "last_conversion_type": "transcode_lossless", **more}
    r = {"why": [], "rows": []}
    presets._read(wizard, ROOT, {}, wizard._preset_session(s), r, ())
    assert r["apart"] is apart

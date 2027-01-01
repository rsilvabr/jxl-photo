"""An event got another name, and its JXLs lie in folders of their own (3.0.0-beta2):
`jxl_photo.py renamed --json --do look|give`, by which jxl-photo's window gives those folders
the new name.

One library a worker, made by the real scripts, and put back for each test at the very same
place, for the masters note their photos by the whole path. After a press the question is
always the same: has every photo a JXL of its very bytes, is every picture that was there
still there, does no step end with an error? The set-aside folder is made in the test's own
folder, never at the top of a real drive (`_aside_base`).
"""
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

tifffile = pytest.importorskip("tifffile")
Image = pytest.importorskip("PIL.Image")

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO), str(REPO / "tests")]

import jxl_jpeg_transcoder as tra  # noqa: E402
import jxl_photo as wp  # noqa: E402
from _kept_bytecode import RUN  # noqa: E402
import jxl_photo_common as common  # noqa: E402
import jxl_tiff_encoder as enc  # noqa: E402
from test_v300_k3_set_aside import _exif_write, _jpg, _old, _pixels, _set_marks, _tif  # noqa: E402

pytestmark = [pytest.mark.skipif(any(shutil.which(t) is None for t in ("cjxl", "djxl", "exiftool")),
                                 reason="needs cjxl, djxl and exiftool"),
              pytest.mark.skipif(os.name != "nt", reason="the window is for Windows")]
OLD, NEW = "2025 Alps", "2025 Alps, 日本 [x] 5%"
ENC, TRA = "jxl_tiff_encoder.py", "jxl_jpeg_transcoder.py"
KEPT = ["--mode", "2", "--keep-folders", "--sync", "--effort", "1", "--workers", "4"]
STEPS = {"masters": ("jxl_tiff_encoder.py", ["--distance", "0.05", "--no-preflight"]),
         "packed": ("jxl_jpeg_transcoder.py", ["--force-transcode"]),
         "copies": ("jxl_recompressor.py", ["--distance", "1", "--resize-long", "60", "--no-preflight", "--on-downgrade", "convert",
                                            "--on-regeneration", "convert", "--on-scan", "convert"])}
# A script as a program, with the set-aside folder of everything below `base` in there. CUT: ended
# hard at that moment, before or after a step that writes. SAVE: this photo is saved once the first folder has its name.
RUNNER = RUN + """
import os, sys
script, base = sys.argv[1:3]
sys.argv[:] = [script, *sys.argv[3:]]
sys.path.insert(0, os.path.dirname(script))
import jxl_photo_common as c
real = c._aside_base
c._aside_base = lambda f: base if c._under(f, base) else real(f)
cut, save = int(os.environ.get("CUT") or 0), os.environ.get("SAVE")
if not (cut or save):
    run_script(script)
    sys.exit(0)
import jxl_photo as w, jxl_jpeg_transcoder as tra
n = [0]
def moment():
    n[0] += 1
    if n[0] == cut:
        os._exit(77)
def wrap(o, name):
    f = getattr(o, name)
    def g(*a, **k):
        moment()
        r = f(*a, **k)
        moment()
        return r
    setattr(o, name, g)
for o, name in ((c._AsideJournal, "write"), (c._HeldFile, "rename_to"), (w, "_rename_folder"), (tra, "_edit_checksum_lines"),
                (w._Renamed, "_heard")):
    wrap(o, name)
if save:
    names = w._rename_folder
    def and_save(a, b):
        names(a, b)
        with open(save, "ab") as f:
            f.write(b"saved again")
    w._rename_folder = and_save
sys.exit(w._renamed_main(sys.argv[2:]))
"""


class Library:
    def __init__(self, home):
        self.home, self.lib = home, home / "lib"
        self.s, self.m, self.p, self.c = (self.lib / x for x in ("Travel", "M", "P", "C"))
        self.steps = [{"id": k[0], "kind": k, "source": str(a), "output": str(b)} for k, a, b in (
            ("masters", self.s, self.m), ("packed", self.s, self.p), ("copies", self.m, self.c))]
        (home / "runner.py").write_text(RUNNER, "utf-8")

    def run(self, script, *args, stdin=b"", code=0, **env):
        (self.home / "tmp").mkdir(exist_ok=True)
        env = dict(os.environ, JXLPHOTO_SETTINGS="", JXLPHOTO_ASIDE_RECEIPTS="", JXLPHOTO_LOG_DIR=str(self.home / "logs"),
                   PYTHONUTF8="1", TEMP=str(self.home / "tmp"), TMP=str(self.home / "tmp"), **env)
        r = subprocess.run([sys.executable, str(self.home / "runner.py"), str(REPO / script), str(self.lib), *map(str, args)],
                           input=stdin, capture_output=True, env=env, timeout=300)
        assert code is None or r.returncode == code, (r.returncode, r.stdout.decode("utf-8", "replace")[-3000:], r.stderr.decode("utf-8", "replace")[-2000:])
        return r

    def sync(self, code=0):
        """{step: how many JXLs it made}"""
        out = {}
        for s in self.steps:
            before = {p: p.stat().st_mtime_ns for p in Path(s["output"]).rglob("*.jxl")}
            script, more = STEPS[s["kind"]]
            self.run(script, s["source"], s["output"], *KEPT, *more, code=code)
            out[s["id"]] = sum(before.get(p) != p.stat().st_mtime_ns for p in Path(s["output"]).rglob("*.jxl"))
        return out

    def ask(self, **more):
        return {"steps": self.steps, "others": [], **more}

    def look(self, **more):
        return wp._Renamed(self.ask(**more)).look()

    def give(self, old=OLD, new=NEW, **more):
        return wp._Renamed(self.ask(**more)).give(str(self.s / old), str(self.s / new))

    def press(self, code=0, old=OLD, new=NEW, **env):
        """As the window does it: (the answer, what was said before it)."""
        r = self.run("jxl_photo.py", "renamed", "--json", "--do", "give", code=code, stdin=json.dumps(
            {"schema": 1, **self.ask(old=str(self.s / old), new=str(self.s / new))}).encode() + b"\n", **env)
        *said, answer = [json.loads(x) for x in r.stdout.splitlines()] or [None]
        return answer, said

    def rename(self, old=OLD, new=NEW):
        (self.s / new).parent.mkdir(parents=True, exist_ok=True)
        os.rename(self.s / old, self.s / new)
        return self.s / new

    def snap(self):
        """Every file but the photos: its bytes and its date."""
        return {str(f.relative_to(self.lib)): (hashlib.sha256(f.read_bytes()).hexdigest(), f.stat().st_mtime_ns)
                for f in self.lib.rglob("*") if f.is_file() and self.s not in f.parents}

    @property
    def aside(self):
        return sorted((self.lib / common.ASIDE_FOLDER).rglob("*.jxl"))

    def pictures(self):
        """The picture (masters, copies) or the JPEG (packed) of every JXL, wherever it lies."""
        out = set()
        for f in self.lib.rglob("*.jxl"):
            out.add(hashlib.md5(tra._jxl_rebuilt_jpeg(f)).hexdigest() if common._jbrd_box_state(f) else common._codesum_token(f))
        return out

    def not_right(self):
        """Photos without a JXL of their very bytes at the place of the step, and masters that name another place."""
        bad = []
        for s, ends in ((self.steps[0], ".tif"), (self.steps[1], ".jpg")):
            for f in Path(s["source"]).rglob("*" + ends):
                at = (Path(s["output"]) / f.relative_to(s["source"])).parent
                mine = [j for j in at.glob("*.jxl") if re.sub(r"_page\d+$", "", j.stem) == f.stem]
                bad += [] if mine else [f"none: {f}"]
                for j in mine:
                    if ends == ".jpg":
                        ok = tra.read_md5_db(j) == hashlib.md5(f.read_bytes()).hexdigest() == hashlib.md5(tra._jxl_rebuilt_jpeg(j)).hexdigest()
                    else:
                        says = common._jxl_says(j)
                        ok = enc._file_content_id(f) in says.sums and common._record_names_kind(says.srcs, f)
                    bad += [] if ok else [f"older: {j}"]
        for f in self.m.rglob("*.jxl"):
            if not re.search(r"_page\d+$", f.stem) and not (self.c / f.relative_to(self.m)).exists():
                bad.append(f"no copy: {f}")
        return bad

    def lines(self, folder):
        db = folder / "checksums.md5"
        return {re.sub(r"\.jxl-md5$", "", x.split(None, 1)[1]) for x in db.read_text("utf-8").splitlines()} if db.exists() else set()


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    x = Library(tmp_path_factory.mktemp("renamed"))
    for n, name in enumerate(("I_1", "I_2", "I_3", "Day 1/D_1", "Day 1/D_2")):
        _tif(x.s / OLD / f"{name}.tif", 10 + n)
    _tif(x.s / OLD / "S_1.tif", 40, pages=2)
    _tif(x.s / "2025 Coast" / "I_1.tif", 60)
    for n, name in enumerate(("phone", "phone2")):
        _jpg(x.s / OLD / f"{name}.jpg", 30 + n)
    x.sync()
    assert not x.not_right()
    shutil.copytree(x.lib, x.home / "kept")
    return x


@pytest.fixture
def lib(made, monkeypatch):
    shutil.rmtree(made.lib)
    shutil.copytree(made.home / "kept", made.lib)
    monkeypatch.setattr(common, "_aside_base", lambda f, real=common._aside_base: str(made.lib) if common._under(f, made.lib) else real(f))
    monkeypatch.setattr(common, "_aside_receipts", lambda: [])
    enc._content_id_cache.clear()
    yield made
    for f in made.lib.rglob("*"):
        if f.is_file():
            subprocess.run(["attrib", "-O", "-R", str(f)], check=False) if f.stat().st_file_attributes & 0x1001 else None


SEEDS = {"I_1": 10, "I_2": 11, "I_3": 12, "D_1": 13, "D_2": 14, "S_1": 40, "phone": 30, "phone2": 31}


def again(f, tone=0.7, date=None):
    """The same photo with other tones: what a person saves again."""
    seed = SEEDS[f.stem]
    if f.suffix == ".tif":
        with tifffile.TiffWriter(f) as t:
            for n in range(2 if f.stem == "S_1" else 1):
                t.write((_pixels(seed + 50 * n) * tone).astype("uint16"), photometric="rgb", metadata=None)
    else:
        Image.fromarray((_pixels(seed, eight=True) * tone).astype("uint8")).save(f, quality=93)
    if date:
        os.utime(f, ns=date)
    return f


def edit(x, folder):
    """One master and one JPEG saved again, one photo deleted, one new."""
    again(folder / "I_1.tif")
    again(folder / "phone.jpg")
    (folder / "I_2.tif").unlink()
    _tif(folder / "I_9.tif", 93, days=0)


# --- what a press does --------------------------------------------------------------

def test_every_folder_gets_the_name_and_nothing_is_made_again(lib):
    lib.rename()
    before = lib.snap()
    pair, = lib.look()["pairs"]
    assert (pair["old"], pair["new"], pair["stop"], pair["photos"]) == (str(lib.s / OLD), str(lib.s / NEW), "", 8)
    assert [(s["id"], s["jxls"], s["named"]) for s in pair["steps"]] == [("m", 7, False), ("p", 2, False), ("c", len(list(lib.c.glob(OLD + "/**/*.jxl"))), False)]
    assert lib.snap() == before                             # a look only reads
    had = lib.pictures()
    r, said = lib.press()
    assert r["done"] and r["changed"] and r["same"] == 8 and r["aside"]["jxls"] == r["lone"] == r["not_told"] == 0 and r["notes"] == {"mended": 7}
    assert {x["at"] for x in said} == {"look", "compare", "names", "notes"}
    assert not any((d / OLD).exists() for d in (lib.m, lib.p, lib.c)) and not (lib.lib / common.ASIDE_FOLDER).exists()
    assert lib.not_right() == [] and lib.pictures() == had
    # Only the notes of masters are other bytes, and every date is as it was.
    after = lib.snap()
    for name, (digest, date) in before.items():
        now = after.pop(name.replace(OLD, NEW))
        assert now[1] == date and (now[0] != digest) == (name.startswith("M\\" + OLD) and name.endswith(".jxl")), name
    assert not after
    assert lib.sync() == {"m": 0, "p": 0, "c": 0}
    # Pressed once more there is nothing to do, and nothing is written.
    now = lib.snap()
    assert lib.look()["pairs"] == [] and lib.give()["changed"] is False and lib.snap() == now


def test_what_was_saved_again_stays_behind_and_what_has_no_photo_goes_along(lib):
    edit(lib, lib.rename())
    had = lib.pictures()
    old = {n: (d / OLD / f"{n}.jxl").read_bytes() for d, n in ((lib.m, "I_1"), (lib.p, "phone"))}
    r = lib.give()
    assert sorted(map(os.path.basename, r["aside"]["photos"])) == ["I_1.tif", "phone.jpg"] and (r["aside"]["n"], r["aside"]["jxls"], r["lone"]) == (2, 3, 1)
    folder, = map(Path, r["aside"]["folders"])
    assert folder.name.endswith(common.ASIDE_OLDER_NAME)
    top = folder.relative_to(lib.lib)
    assert {str(f.relative_to(lib.lib / top)) for f in lib.aside} == {f"M\\{OLD}\\I_1.jxl", f"C\\{OLD}\\I_1.jxl", f"P\\{OLD}\\phone.jxl"}
    assert (folder / "M" / OLD / "I_1.jxl").read_bytes() == old["I_1"] and (folder / "P" / OLD / "phone.jxl").read_bytes() == old["phone"]
    # Its lines went with it, and no other.
    assert lib.lines(folder / "P" / OLD) == {"phone.jxl"} and lib.lines(lib.p / NEW) == {"phone2.jxl"}
    # The scripts read that folder: older JXLs, none of which waits for anything.
    assert common._aside_waiting(str(lib.lib)) == ({}, [])
    assert {e["holds"] for e in common._aside_journal_lines(folder) if e["at"] == "start"} == {common.ASIDE_OLDER}
    assert (lib.m / NEW / "I_2.jxl").exists() and (lib.c / NEW / "I_2.jxl").exists()
    made = lib.sync()
    assert made["m"] == 2 and made["p"] == 1 and lib.not_right() == [] and had <= lib.pictures()
    # Another event takes the old name, with the same file names, one older than any JXL.
    _tif(lib.s / OLD / "I_1.tif", 71)
    _jpg(lib.s / OLD / "phone.jpg", 72)
    _tif(lib.s / OLD / "I_2.tif", 73, days=900)
    lib.sync()
    assert lib.not_right() == [] and had <= lib.pictures() and len(lib.aside) == 3


def test_all_pages_of_a_scan_stay_behind_together(lib):
    again(lib.rename() / "S_1.tif")
    lib.give()
    assert len([f for f in lib.aside if "M" in f.parts]) == 2 and not list((lib.m / NEW).glob("S_1*"))
    lib.sync()
    assert lib.not_right() == []


@pytest.mark.parametrize("old, new", [(OLD, r"2026\Alps"), (OLD + r"\Day 1", OLD + r"\Hike"), (r"2024\Alps", r"2026\Alps")])
def test_a_folder_that_moved_and_one_that_lies_deeper(lib, old, new):
    if old.startswith("2024"):
        lib.steps, was = lib.steps[:1], lib.steps
        try:
            _tif(lib.s / old / "x.tif", 11)
            _tif(lib.s / "2024" / "Sea" / "x.tif", 12)
            lib.sync()
            lib.rename(old, new)
            assert [(p["old"], p["new"], p["stop"]) for p in lib.look()["pairs"]] == [(str(lib.s / old), str(lib.s / new), "")]
            lib.give(old, new)
            assert lib.sync() == {"m": 0} and (lib.m / new / "x.jxl").exists()
        finally:
            lib.steps = was
        return
    lib.rename(old, new)
    assert [(p["old"], p["new"], p["stop"]) for p in lib.look()["pairs"]] == [(str(lib.s / old), str(lib.s / new), "")]
    lib.give(old, new)
    assert lib.not_right() == [] and lib.sync() == {"m": 0, "p": 0, "c": 0}


def test_the_way_back_is_the_same_offer(lib):
    lib.rename()
    lib.give()
    lib.rename(NEW, OLD)
    pair, = lib.look()["pairs"]
    assert pair["stop"] == "" and lib.give(NEW, OLD)["changed"]
    assert lib.not_right() == [] and lib.sync() == {"m": 0, "p": 0, "c": 0}


def test_a_step_that_is_off_is_left_alone_and_found_when_it_is_on_again(lib):
    lib.rename()
    steps = [{**s, "on": s["id"] != "p"} for s in lib.steps]
    pair, = lib.look(steps=steps)["pairs"]
    assert pair["off"] == ["p"] and [s["id"] for s in pair["steps"]] == ["m", "c"]
    assert lib.give(steps=steps)["off"] == ["p"] and (lib.p / OLD).exists() and not (lib.p / NEW).exists()
    pair, = lib.look()["pairs"]
    assert pair["stop"] == "" and [(s["id"], s["named"]) for s in pair["steps"]] == [("m", True), ("p", False), ("c", True)]
    lib.give()
    assert lib.not_right() == []


def test_a_packed_jpeg_without_its_line_is_made_again_and_compared(lib):
    again(lib.rename() / "phone.jpg")
    (lib.p / OLD / "checksums.md5").unlink()
    r = lib.give()
    assert [f.name for f in lib.aside] == ["phone.jxl"] and r["aside"]["jxls"] == 1 and (lib.p / NEW / "phone2.jxl").exists()


# --- what is no offer ------------------------------------------------------------------

def _refused(lib, why, old=OLD, new=NEW, listed=True, **more):
    before = lib.snap()
    pairs = lib.look(**more)["pairs"]
    doubts = lib.look(**more)["doubts"]
    assert [x["stop"] for x in pairs if x["old"] == str(lib.s / old)][:1] == [why] if listed is True else (
        [d["why"] for d in doubts] == [why] and not pairs) if listed == "doubt" else pairs if listed == "press" else not [x for x in pairs if not x["stop"]]
    with pytest.raises(wp._RenameStop) as e:
        lib.give(old, new, **more)
    assert e.value.why == why and why in wp.RENAMED_WHY
    assert lib.snap() == before
    return e.value


def test_all_saved_again_or_another_event_with_these_names(lib):
    new = lib.rename()
    for f in [*new.rglob("*.tif"), *new.glob("*.jpg")]:
        again(f)
    _refused(lib, "not_proven", listed=False)


def test_two_events_with_one_photo_in_common(lib):
    """The best photo was copied into a new event, whose other photos have the old one's names, and
    the old event was deleted: its JXLs are the only copies, not older ones."""
    steps, event, other = lib.steps[:1], lib.s / "Rome", lib.s / "Best of"
    was, lib.steps = lib.steps, steps
    try:
        for n, name in enumerate("ab"):
            _tif(event / f"{name}.tif", 21 + n)
            _tif(other / f"{name}.tif", 21 + 5 * n)
            for at, when in ((event, f"2024:05:0{n + 1} 10:00:00"), (other, f"2024:05:0{1 + 6 * n} 10:00:00")):
                _exif_write(f"-DateTimeOriginal={when}", "-ExposureTime=1/100", at / f"{name}.tif")
        shutil.copy2(event / "a.tif", other / "a.tif")
        for f in (event / "a.tif", event / "b.tif", other / "b.tif"):
            _old(f)
        os.rename(other, lib.home / "later")
        lib.sync()
        shutil.rmtree(event)
        os.rename(lib.home / "later", other)
        _refused(lib, "other_photo", old="Rome", new="Best of")
        # The same photo, saved again: its time is the same.
        _tif(other / "b.tif", 99, days=0)
        _exif_write("-DateTimeOriginal=2024:05:02 10:00:00", "-ExposureTime=1/100", other / "b.tif")
        assert lib.look()["pairs"][0]["stop"] == "" and lib.give("Rome", "Best of")["aside"]["jxls"] == 1
    finally:
        lib.steps = was
        shutil.rmtree(lib.home / "later", ignore_errors=True)


def test_the_old_name_is_there_again(lib):
    lib.rename()
    (lib.s / OLD).mkdir()
    # (A folder below it that is gone is a folder with a new place of its own.)
    assert [p["old"] for p in lib.look()["pairs"]] == [str(lib.s / OLD / "Day 1")]
    shutil.rmtree(lib.m / OLD / "Day 1")
    shutil.rmtree(lib.c / OLD / "Day 1")
    _refused(lib, "old_exists", listed=False)


def test_the_new_name_is_there_in_one_step(lib):
    lib.rename()
    (lib.p / NEW).mkdir()
    _refused(lib, "new_exists")


def test_twice_split_or_two_made_one(lib):
    new = lib.rename()
    shutil.copytree(new, lib.s / "Alps too")
    _refused(lib, "two")
    shutil.rmtree(lib.s / "Alps too")
    (lib.s / "Two").mkdir()
    os.rename(new / "I_3.tif", lib.s / "Two" / "I_3.tif")
    _refused(lib, "two")
    os.rename(lib.s / "Two" / "I_3.tif", new / "I_3.tif")
    os.rename(lib.s / "2025 Coast" / "I_1.tif", new / "Coast.tif")
    os.rename(lib.m / "2025 Coast" / "I_1.jxl", lib.m / "2025 Coast" / "Coast.jxl")
    (lib.s / "2025 Coast").rmdir()
    _refused(lib, "two")


def test_a_folder_with_doubles_of_its_own_is_no_second_event(lib):
    (lib.s / OLD / "Selects").mkdir()
    shutil.copy2(lib.s / OLD / "I_1.tif", lib.s / OLD / "Selects" / "I_1.tif")
    lib.rename()
    pair, = lib.look()["pairs"]
    assert (pair["new"], pair["stop"]) == (str(lib.s / NEW), "")


# --- a JXL without its photo ---------------------------------------------------------------

def _third(lib):
    """Two JPEGs and one of them deleted is no majority."""
    _jpg(lib.s / OLD / "phone3.jpg", 32)
    lib.sync()


def _lone(lib, old=OLD, new=NEW):
    """What a look says of them, and then a press, the same."""
    pair, = [p for p in lib.look()["pairs"] if p["old"] == str(lib.s / old)]
    r = lib.give(old, new)
    assert pair["stop"] == "" and (pair["lone"], pair["lone_silent"]) == (r["lone"], r["lone_silent"])
    return r["lone"], r["lone_silent"]


def test_the_packed_jpeg_of_a_deleted_photo_goes_along_beside_a_proven_one(lib):
    _third(lib)
    (lib.rename() / "phone.jpg").unlink()           # its packed JXL names nobody
    had = lib.pictures()
    assert _lone(lib) == (1, 1)
    assert (lib.p / NEW / "phone.jxl").exists() and lib.lines(lib.p / NEW) == {"phone.jxl", "phone2.jxl", "phone3.jxl"} and not lib.aside
    assert lib.sync() == {"m": 0, "p": 0, "c": 0} and lib.not_right() == [] and lib.pictures() == had


@pytest.mark.parametrize("case", ["none there", "all saved again", "in another folder"])
def test_a_packed_jpeg_that_nothing_there_speaks_for(lib, case):
    if case == "in another folder":                 # proven above it, but not beside it
        _jpg(lib.s / OLD / "Phone" / "p.jpg", 33)
        lib.sync()
    new = lib.rename()
    (new / {"in another folder": "Phone/p.jpg"}.get(case, "phone.jpg")).unlink()
    if case == "none there":
        (new / "phone2.jpg").unlink()
    elif case == "all saved again":
        again(new / "phone2.jpg")
    assert _refused(lib, "no_record").path.endswith(("phone.jxl", "phone2.jxl", "p.jxl"))


def test_a_packed_jpeg_of_an_old_version_that_has_a_record(lib):
    """2.0.0 to 2.0.3 wrote one into them: then it counts."""
    _third(lib)
    (lib.rename() / "phone.jpg").unlink()
    j = lib.p / OLD / "phone.jxl"
    _set_marks(j, ["jxlphoto-src:" + common._source_path_id(lib.lib / "Second" / OLD / "phone.jpg")])
    assert _refused(lib, "other_source").path == str(j)
    _set_marks(j, ["jxlphoto-src:" + common._source_path_id(lib.s / OLD / "phone.jpg")])
    assert _lone(lib) == (1, 0)


def test_a_copy_whose_master_is_gone_goes_along_beside_a_proven_one(lib):
    new = lib.rename()
    (new / "I_2.tif").unlink()
    (lib.m / OLD / "I_2.jxl").unlink()
    assert _lone(lib) == (1, 1) and (lib.c / NEW / "I_2.jxl").exists()
    # In "Day 1" none is proven any more.
    lib.rename(NEW, OLD)
    for n in "12":
        (lib.s / OLD / "Day 1" / f"D_{n}.tif").unlink()
        (lib.m / NEW / "Day 1" / f"D_{n}.jxl").unlink()
    assert "Day 1" in _refused(lib, "no_record", NEW, OLD).path


def test_a_copy_without_a_master_that_is_alone_in_its_folder(lib):
    """The masters are proven, but no copy lies there that belongs to one of them."""
    (lib.rename() / "I_2.tif").unlink()
    (lib.m / OLD / "I_2.jxl").unlink()
    for f in (lib.c / OLD).glob("*.jxl"):
        if f.name != "I_2.jxl":
            f.unlink()
    assert _refused(lib, "no_record").path == str(lib.c / OLD / "I_2.jxl")


def test_a_master_without_a_record_whose_photo_is_gone(lib):
    new = lib.rename()
    (new / "I_2.tif").unlink()
    _exif_write("-XMP-dc:Relation=", lib.m / OLD / "I_2.jxl")
    assert _refused(lib, "no_record").path.endswith("I_2.jxl")


def test_the_way_back_with_a_deleted_photo(lib):
    _third(lib)
    (lib.rename() / "I_2.tif").unlink()
    (lib.s / NEW / "phone.jpg").unlink()
    had = lib.pictures()
    assert _lone(lib) == (2, 1)
    lib.rename(NEW, OLD)
    assert _lone(lib, NEW, OLD) == (2, 1) and not lib.aside
    assert common._record_names_kind(common._jxl_says(lib.m / OLD / "I_2.jxl").srcs, lib.s / OLD / "I_2.tif")
    assert lib.sync() == {"m": 0, "p": 0, "c": 0} and lib.not_right() == [] and lib.pictures() == had


def test_a_second_new_name_with_a_deleted_photo(lib):
    """Its record is a sum of a path: nobody can read out of it which folder it names, or whether that one is gone."""
    _third(lib)
    (lib.rename() / "I_2.tif").unlink()
    lib.give()
    lib.rename(NEW, "Third")
    assert _refused(lib, "other_source", NEW, "Third").path.endswith("I_2.jxl")
    # Without one it goes on and on.
    (lib.m / NEW / "I_2.jxl").unlink()
    (lib.c / NEW / "I_2.jxl").unlink()
    (lib.s / "Third" / "phone.jpg").unlink()
    assert _lone(lib, NEW, "Third") == (1, 1) and lib.not_right() == []


@pytest.mark.parametrize("other", ["there", "empty", "deleted", "renamed too"])
def test_two_sources_in_one_folder_and_nobody_names_the_second(lib, other):
    """A second body fed the same folders, by a line that was taken out of the list since."""
    two = lib.lib / "Second"
    _tif(two / OLD / "T_1.tif", 55)
    _jpg(two / OLD / "q.jpg", 56)
    was = lib.steps
    lib.steps = [{**was[0], "source": str(two)}, {**was[1], "source": str(two)}, was[2]]
    lib.sync()
    lib.steps = was
    lib.rename()
    if other == "empty":
        shutil.rmtree(two / OLD)
        (two / OLD).mkdir()
    elif other == "deleted":
        shutil.rmtree(two)
    elif other == "renamed too":
        os.rename(two / OLD, two / NEW)
    assert _refused(lib, "other_source").path.endswith("T_1.jxl")
    # The packed one says nothing: it goes along, and the other source would make its own again.
    (lib.m / OLD / "T_1.jxl").unlink()
    (lib.c / OLD / "T_1.jxl").unlink()
    had = lib.pictures()
    assert _lone(lib) == (1, 1) and (lib.p / NEW / "q.jxl").exists() and lib.pictures() == had
    # Its line is known: no offer at all.
    lib.rename(NEW, OLD)
    _refused(lib, "other_line", NEW, OLD, others=[{"source": str(two), "output": str(lib.p)}])


def test_the_only_proven_one_was_saved_again_after_a_cut(lib):
    """The masters have the new name, the packed JPEGs not yet, and nothing beside the lone one is proven now."""
    new = lib.rename()
    (new / "phone.jpg").unlink()
    os.rename(lib.m / OLD, lib.m / NEW)
    had = lib.pictures()
    again(new / "phone2.jpg")
    with pytest.raises(wp._RenameStop) as e:
        lib.give()
    assert e.value.why == "no_record" and not lib.aside
    lib.sync()                                      # made again under the new name, the old one stays
    assert lib.not_right() == [] or all("older" in x for x in lib.not_right())
    assert had <= lib.pictures() and (lib.p / OLD / "phone.jxl").exists()


def test_a_jxl_of_another_source_does_not_travel(lib):
    """Two bodies feed one folder of JXLs: this one names a photo of the other."""
    lib.rename()
    j = lib.m / OLD / "other.jxl"
    shutil.copy2(lib.m / "2025 Coast" / "I_1.jxl", j)
    assert _refused(lib, "other_source").path == str(j)


def test_another_line_or_step_works_there(lib):
    lib.rename()
    for o in ({"source": str(lib.lib / "Else"), "output": str(lib.m)}, {"source": str(lib.lib / "Else"), "output": str(lib.c / OLD / "x")},
              {"source": str(lib.m / OLD), "output": ""}, {"source": str(lib.lib / "Else"), "output": str(lib.p / NEW)}):
        _refused(lib, "other_line", others=[o])
    assert lib.look(others=[{"source": str(lib.lib / "Else"), "output": str(lib.lib / "Else2")}])["pairs"][0]["stop"] == ""
    two = [*lib.steps, {"id": "x", "kind": "packed", "source": str(lib.lib / "Phone"), "output": str(lib.p)}]
    assert {d["why"] for d in lib.look(steps=two)["doubts"]} == {"shared_output", "away"}
    with pytest.raises(wp._RenameStop, match="two steps write"):
        lib.give(steps=two)
    inside = [{**lib.steps[0], "output": str(lib.s / "M")}]
    assert [d["why"] for d in lib.look(steps=inside)["doubts"]] == ["inside"]


def test_originals_of_the_event_are_set_aside(lib):
    lib.rename()
    f = lib.lib / common.ASIDE_FOLDER / "2025-01-01 10-00" / "Travel" / OLD / "I_7.tif"
    f.parent.mkdir(parents=True)
    f.write_bytes(b"x")
    _refused(lib, "originals_aside")


def test_the_place_for_older_jxls_cannot_be_used(lib, monkeypatch):
    lib.rename()
    monkeypatch.setattr(common, "_aside_base", lambda f: str(lib.m))        # as a library at the top of its drive
    assert _refused(lib, "place").more["aside"] == "inside_run"
    monkeypatch.setattr(common, "_aside_base", lambda f: str(lib.lib))
    monkeypatch.setattr(common, "_in_cloud", lambda *a: True)
    assert _refused(lib, "place").more["aside"] == "cloud"


def test_what_cannot_be_read_is_a_doubt(lib):
    new = lib.rename()
    with common._HeldFile(str(new / "I_3.tif")) as _h:      # (reading is shared: this is the control)
        assert lib.look()["pairs"][0]["stop"] == ""
    import ctypes
    k = ctypes.WinDLL("kernel32")
    k.CreateFileW.restype = ctypes.c_void_p
    for f in (new / "I_3.tif", lib.m / OLD / "I_3.jxl"):
        enc._content_id_cache.clear()
        h = k.CreateFileW(str(f), 0x80000000, 0, None, 3, 0, None)      # shares nothing
        try:
            with pytest.raises(wp._RenameStop) as e:
                lib.give()
            assert e.value.why == "unread" and (lib.m / OLD).exists() and not lib.aside
        finally:
            k.CloseHandle(ctypes.c_void_p(h))
    (lib.p / OLD / "checksums.md5").unlink()
    (lib.p / OLD / "phone.jxl").write_bytes((lib.p / OLD / "phone.jxl").read_bytes()[:300])
    with pytest.raises(wp._RenameStop) as e:
        lib.give()
    assert e.value.why == "unread" and not lib.aside


def test_what_waits_in_the_cloud_is_not_opened(lib, monkeypatch):
    new = lib.rename()
    opened = []
    for f in (new / "I_3.tif", lib.m / OLD / "I_3.jxl", lib.p / OLD / "phone.jxl"):
        subprocess.run(["attrib", "+O", str(f)], check=True)
        monkeypatch.setattr("builtins.open", lambda p, *a, real=open, f=f, **k: (opened.append(p) if str(p).endswith(f.name) and f.parent.name in str(p) else None,
                                                                                real(p, *a, **k))[1])
        assert _refused(lib, "cloud").path == str(f) and not opened
        monkeypatch.undo()
        monkeypatch.setattr(common, "_aside_base", lambda f, real=common._aside_base: str(lib.lib) if common._under(f, lib.lib) else real(f))
        monkeypatch.setattr(common, "_aside_receipts", lambda: [])
        subprocess.run(["attrib", "-O", str(f)], check=True)


def test_drives_that_are_away_and_the_network(lib, monkeypatch):
    lib.rename()
    free = next(c for c in "QRSTUVWXY" if not os.path.exists(c + ":\\"))
    _refused(lib, "away", listed="doubt", steps=[*lib.steps[:1], {**lib.steps[1], "output": free + ":\\P"}, lib.steps[2]])
    monkeypatch.setattr(common, "_aside_on_network", lambda p: str(p).startswith(str(lib.c)))
    _refused(lib, "network", listed="doubt")


def test_links_long_paths_and_other_pictures(lib):
    new = lib.rename()
    (lib.c / OLD / "mine.jpg").write_bytes(b"x")
    _refused(lib, "other_files")
    (lib.c / OLD / "mine.jpg").unlink()
    subprocess.run(["cmd", "/c", "mklink", "/J", str(lib.m / OLD / "link"), str(lib.lib / "M" / "2025 Coast")], check=True, capture_output=True)
    _refused(lib, "link")
    os.rmdir(lib.m / OLD / "link")
    long = "L" * (250 - len(str(lib.s)))
    os.rename(common._long_path(new), common._long_path(lib.s / long))
    _refused(lib, "name_too_long", new=long)


def test_a_tiff_that_came_out_of_its_jxl(lib):
    """The photo was deleted and made again from the JXL: the JXL is the better one, and stays its master."""
    new = lib.rename()
    (new / "I_1.tif").unlink()
    lib.run("jxl_tiff_decoder.py", lib.m / OLD / "I_1.jxl", new, "--mode", "0")
    before = lib.snap()
    with pytest.raises(wp._RenameStop) as e:
        lib.give()
    assert e.value.why == "from_jxl" and lib.snap() == before


def test_renamed_again_before_the_press(lib):
    lib.rename()
    lib.rename(NEW, "Third")
    before = lib.snap()
    with pytest.raises(wp._RenameStop) as e:
        lib.give()
    assert e.value.why == "gone" and lib.snap() == before


# --- only copies: another photo has the name ------------------------------------------------

def _freed(lib, folder, *names):
    """Free up space, and the dated folder deleted by hand later: only the journal knows."""
    for script, step, end, more in ((ENC, 0, ".tif", ["--distance", "0.05"]), (TRA, 1, ".jpg", [])):
        mine = [n for n in names if n.endswith(end)]
        if mine:
            out, s = lib.home / f"look{end}.json", lib.steps[step]
            out.unlink(missing_ok=True)
            lib.run(script, s["source"], s["output"], "--mode", "2", "--keep-folders", "--sync", *more, "--set-aside-look", out)
            d = json.loads(out.read_text("utf-8"))
            for x in d["runs"]:
                x["photos"] = [p for p in x["photos"] if Path(p["source"]).name in mine and Path(p["source"]).parent == folder]
            out.write_text(json.dumps(d), "utf-8")
            lib.run(script, "--set-aside", out)
    assert not [n for n in names if (folder / n).exists()]
    for f in (lib.lib / common.ASIDE_FOLDER).rglob("*"):
        if f.suffix in (".tif", ".jpg"):
            f.unlink()


@pytest.mark.parametrize("name", ["I_1.tif", "phone.jpg"])
@pytest.mark.parametrize("how", ["freed", "freed under a name before", "by a job", "by hand"])
def test_the_only_copy_of_a_photo_is_no_older_one(lib, name, how):
    """The original is gone, and a scanner that counts from 0001 again gave its name to another photo."""
    folder, old = lib.s / OLD, OLD
    if how == "freed under a name before":
        _freed(lib, folder, name)
        for d in (lib.s, lib.m, lib.p, lib.c):              # (by hand, all of them)
            os.rename(d / OLD, d / "Middle")
        lib.run("jxl_tiff_encoder.py", lib.s, lib.m, *KEPT[:3], "--restamp-moved")
        folder, old = lib.s / "Middle", "Middle"
    elif how == "freed":
        _freed(lib, folder, name)
    else:
        (folder / name).unlink()
    if how == "by a job":
        if name.endswith(".jpg"):
            pytest.skip("a packed JPEG gets no such mark")
        j = lib.m / OLD / "I_1.jxl"
        _set_marks(j, [*re.findall(r"jxlphoto-[^<]*", (common._jxl_plain_boxes(j)[1] or b"").decode("utf-8")), common.ONLY_MARK])
    new = lib.rename(old)
    (_tif if name.endswith(".tif") else _jpg)(new / name, 77, days=0)
    # (By hand there is no trace of it: the pictures tell, and only a press reads them.)
    e = _refused(lib, "other_photo", old=old, listed="press" if how == "by hand" or how != "freed" and name == "phone.jpg" else True)
    assert e.path.endswith(name) and not lib.aside


@pytest.mark.parametrize("before", [False, True])
@pytest.mark.parametrize("name", ["I_1.tif", "phone.jpg"])
def test_a_second_scan_of_the_same_frame_whose_first_was_freed(lib, name, before):
    """The pictures are alike: only the journal tells, by the place or by the bytes."""
    _freed(lib, lib.s / OLD, name)
    old = OLD
    if before:
        old = "Middle"
        for d in (lib.s, lib.m, lib.p, lib.c):
            os.rename(d / OLD, d / old)
        lib.run(ENC, lib.s, lib.m, *KEPT[:3], "--restamp-moved")
    again(lib.rename(old) / name)
    _refused(lib, "other_photo", old=old, listed="press" if before and name == "phone.jpg" else True)


def test_a_silent_one_in_an_event_of_which_another_was_freed(lib):
    """Its own original was deleted by hand; the journal names a TIFF of this event."""
    _third(lib)
    _freed(lib, lib.s / OLD, "I_3.tif")
    (lib.rename() / "phone.jpg").unlink()
    _refused(lib, "originals_aside")


def test_a_copy_that_is_all_that_is_left(lib):
    """Its original and its master are gone, and another photo has the name."""
    (lib.s / OLD / "I_2.tif").unlink()
    (lib.m / OLD / "I_2.jxl").unlink()
    _tif(lib.rename() / "I_2.tif", 77, days=0)
    _refused(lib, "other_photo", listed="press")


def test_an_original_that_was_put_back_by_hand_and_one_saved_again(lib):
    """The control: the journal says that both left, and their own bytes, or a camera's time, say that they are the same."""
    kept = (lib.s / OLD / "I_1.tif").read_bytes()
    _freed(lib, lib.s / OLD, "I_1.tif")
    (lib.s / OLD / "I_1.tif").write_bytes(kept)
    lib.rename()
    assert lib.give()["same"] == 8 and lib.not_right() == []


def test_a_photo_saved_again_that_nothing_can_compare(lib):
    """Cropped, and no camera wrote a time: is it the same? In doubt no offer."""
    new = lib.rename()
    _tif(new / "I_1.tif", 0, pixels=_pixels(10)[:40, :], days=0)
    _refused(lib, "other_photo", listed="press")
    # With a camera's time in both it is.
    lib.rename(NEW, OLD)
    for f in (new.parent / OLD / "I_1.tif", new.parent / OLD / "I_3.tif"):
        _tif(f, SEEDS[f.stem])
        _exif_write("-DateTimeOriginal=2024:05:02 10:00:00", "-ExposureTime=1/100", f)
        _old(f, -1)
    lib.sync()
    lib.rename()
    _tif(new / "I_1.tif", 0, pixels=_pixels(10)[:40, :], days=-2)
    _exif_write("-DateTimeOriginal=2024:05:02 10:00:00", "-ExposureTime=1/100", new / "I_1.tif")
    assert [os.path.basename(p) for p in lib.give()["aside"]["photos"]] == ["I_1.tif"]


# --- more without their photo than with it ------------------------------------------------------

def _twelve(lib, end):
    """An event of twelve whose originals are gone, and one of them, copied, in a new event."""
    make = _tif if end == ".tif" else _jpg
    for i in range(12):
        make(lib.s / "Phone 2024" / f"p_{i:02}{end}", 200 + i)
    lib.sync()
    (lib.s / "Prints").mkdir()
    shutil.copy2(lib.s / "Phone 2024" / f"p_05{end}", lib.s / "Prints")
    make(lib.s / "Prints" / f"z{end}", 250)


@pytest.mark.parametrize("end", [".jpg", ".tif"])
def test_one_copied_photo_does_not_take_an_archive_along(lib, end):
    _twelve(lib, end)
    shutil.rmtree(lib.s / "Phone 2024")
    _refused(lib, "too_few", old="Phone 2024", new="Prints")


@pytest.mark.parametrize("end", [".jpg", ".tif"])
@pytest.mark.parametrize("gone, goes", [(5, True), (6, False)])
def test_the_proven_ones_have_to_be_more(lib, end, gone, goes):
    make = _tif if end == ".tif" else _jpg
    for i in range(11 if goes else 12):
        make(lib.s / "Trip" / f"p_{i:02}{end}", 200 + i)
    lib.sync()
    lib.rename("Trip", "Trip Z")
    for i in range(gone):
        (lib.s / "Trip Z" / f"p_{i:02}{end}").unlink()
    if not goes:
        _refused(lib, "too_few", old="Trip", new="Trip Z")
        return
    pair, = lib.look()["pairs"]
    assert pair["stop"] == "" and {s["id"]: s["lone"] for s in pair["steps"]} == ({"p": 5} if end == ".jpg" else {"m": 5, "c": 5})
    r = lib.give("Trip", "Trip Z")
    assert (r["lone"], r["lone_silent"]) == (pair["lone"], pair["lone_silent"]) == (5, 5 if end == ".jpg" else 0)


@pytest.mark.parametrize("before", [False, True])
def test_a_silent_one_whose_original_was_freed(lib, before):
    """The journal says why its photo is gone: under this name, or by its bytes under one before."""
    _jpg(lib.s / OLD / "phone3.jpg", 32)
    lib.sync()
    _freed(lib, lib.s / OLD, "phone.jpg")
    if before:
        for d in (lib.s, lib.m, lib.p, lib.c):
            os.rename(d / OLD, d / "Middle")
        lib.run("jxl_tiff_encoder.py", lib.s, lib.m, *KEPT[:3], "--restamp-moved")
    lib.rename("Middle" if before else OLD)
    _refused(lib, "originals_aside", old="Middle" if before else OLD)


# --- refused by Windows, cut, disturbed ----------------------------------------------------

@pytest.mark.parametrize("held", ["I_3.jxl", "I_1.jxl"])
def test_in_use_and_everything_is_as_it_was(lib, held):
    """A copy is open: the last folder is refused, or the first JXL that should leave."""
    edit(lib, lib.rename())
    before, lines = lib.snap(), sorted((lib.p / OLD / "checksums.md5").read_text("utf-8").splitlines())
    with open(lib.c / OLD / held, "rb"):
        with pytest.raises(wp._RenameStop) as e:
            lib.give()
    assert e.value.why == "in_use" and str(lib.c / OLD) in e.value.path
    # (The lines of phone.jxl may have left checksums.md5 and come back: their order and its date are new then.)
    after, sums = lib.snap(), f"P\\{OLD}\\checksums.md5"
    assert after.pop(sums) and before.pop(sums) and after == before and not (lib.lib / common.ASIDE_FOLDER).exists()
    assert sorted((lib.p / OLD / "checksums.md5").read_text("utf-8").splitlines()) == lines
    lib.give()
    lib.sync()
    assert lib.not_right() == []


def test_a_photo_saved_between_the_pages_of_a_scan_or_two_steps(lib, monkeypatch):
    """One photo is read more than once: what it was at the first time counts. (Without notes: the encoder would find it too.)"""
    was, lib.steps = lib.steps, [{"id": "m2", "kind": "masters", "source": str(lib.s), "output": str(lib.lib / "M2")}]
    lib.sync()
    lib.steps = [*was, *lib.steps]
    try:
        new, kept, read, real = lib.rename(), lib.home / "kept2", [], wp._Renamed._made_of
        shutil.rmtree(kept, ignore_errors=True)
        shutil.copytree(lib.lib, kept)
        at = 0

        def made_of(self, step, jxl, photo):
            out = real(self, step, jxl, photo)
            read.append(os.path.basename(photo))
            if len(read) == at:
                again(Path(photo))
            return out
        monkeypatch.setattr(wp._Renamed, "_made_of", made_of)
        monkeypatch.setattr(wp._Renamed, "_restamp", lambda *a: None)
        lib.give()
        order = list(read)
        # Every reading that another one of the same photo follows; the last ones are the press's own.
        moments = [n for n, p in enumerate(order, 1) if p in order[n:]][-5:]
        assert {order[n - 1] for n in moments} >= {"S_1.tif"} and len({order[n - 1] for n in moments}) > 1
        for at in moments:
            shutil.rmtree(lib.lib)
            shutil.copytree(kept, lib.lib)
            read.clear()
            r = lib.give()
            stem, now = Path(order[at - 1]).stem, enc._file_content_id(next(new.rglob(order[at - 1])))
            left = [j for m in ("M", "M2") for j in (lib.lib / m / NEW).rglob(stem + "*.jxl") if now not in common._jxl_says(j).sums]
            assert not left and [Path(p).stem for p in r["aside"]["photos"]] == [stem], (at, order[at - 1], left)
    finally:
        lib.steps = was


def test_a_save_that_keeps_size_and_date_is_asked_by_its_bytes(lib, monkeypatch):
    new = lib.rename()
    f, st = new / "I_3.tif", os.stat(new / "I_3.tif")
    real = wp._Renamed._write_notes

    def saved(self, *a):
        again(f, date=(st.st_atime_ns, st.st_mtime_ns))
        assert os.stat(f).st_size == st.st_size
        real(self, *a)
    monkeypatch.setattr(wp._Renamed, "_write_notes", saved)
    r = lib.give()
    assert [os.path.basename(p) for p in r["aside"]["photos"]] == ["I_3.tif"] and r["not_told"] == 0 and "other_bytes" not in r["notes"]
    assert not (lib.m / NEW / "I_3.jxl").exists() and not (lib.c / NEW / "I_3.jxl").exists()


def test_what_stays_in_doubt_is_named(lib, monkeypatch):
    """Another photo came under the name during the press: its JXL is no older one, and stays."""
    new = lib.rename()
    real = wp._Renamed._write_notes
    monkeypatch.setattr(wp._Renamed, "_write_notes", lambda self, *a: (_tif(new / "I_3.tif", 88, days=0), real(self, *a)))
    r = lib.give()
    assert (r["not_told"], r["not_told_photos"]) == (1, [str(new / "I_3.tif")]) and not lib.aside and (lib.m / NEW / "I_3.jxl").exists()


def test_steps_whose_sources_lie_in_each_other(lib):
    lib.rename()
    two = [*lib.steps, {"id": "x", "kind": "masters", "source": str(lib.s / NEW), "output": str(lib.lib / "M2")}]
    d = lib.look(steps=two)
    assert not d["pairs"] and {x["why"] for x in d["doubts"]} == {"inside"}
    with pytest.raises(wp._RenameStop) as e:
        lib.give(steps=two)
    assert e.value.why == "inside"
    assert lib.look(steps=[*two[:-1], {**two[-1], "on": False}])["pairs"][0]["stop"] == ""


def test_the_event_and_a_folder_below_it_with_one_photo_saved_again(lib):
    new = lib.rename()
    os.rename(new / "Day 1", new / "Hike")
    again(new / "Hike" / "D_1.tif")
    had = lib.pictures()
    pair, = lib.look()["pairs"]
    assert (pair["new"], pair["stop"], pair["lone"], pair["photos"]) == (str(new), "", 0, 8)
    r = lib.give()
    assert [os.path.basename(p) for p in r["aside"]["photos"]] == ["D_1.tif"] and r["aside"]["jxls"] == 2
    pair, = lib.look()["pairs"]
    assert (pair["old"], pair["new"], pair["stop"]) == (str(new / "Day 1"), str(new / "Hike"), "")
    lib.give(NEW + r"\Day 1", NEW + r"\Hike")
    assert not lib.look()["pairs"] and lib.sync()["m"] == 1 and lib.not_right() == [] and had <= lib.pictures()


def test_the_event_and_a_folder_below_it_with_a_deleted_photo(lib):
    """The second press could not tell whose that JXL is: so the first is not offered."""
    _tif(lib.s / OLD / "Day 1" / "D_3.tif", 15)
    lib.sync()
    new = lib.rename()
    os.rename(new / "Day 1", new / "Hike")
    (new / "Hike" / "D_1.tif").unlink()
    _refused(lib, "below_too")


def test_a_folder_below_it_that_was_deleted_whole(lib):
    """None of its masters has a photo any more: they say whose they are, and still nothing there is proven."""
    shutil.rmtree(lib.rename() / "Day 1")
    assert "Day 1" in _refused(lib, "too_few").path


# --- folders with copies of each other -------------------------------------------------------------

def _doubles(lib, names):
    """"Selects" beside "Day 1", with copies of these photos of it."""
    (lib.s / OLD / "Selects").mkdir()
    for n in names:
        shutil.copy2(lib.s / OLD / "Day 1" / n, lib.s / OLD / "Selects" / n)
    lib.sync()


@pytest.mark.parametrize("names", [("D_1.tif", "D_2.tif"), ("D_1.tif",)])
@pytest.mark.parametrize("edited", ["Day 1", "Selects", ""])
def test_a_folder_of_copies_is_no_folder_with_a_new_name(lib, names, edited):
    _doubles(lib, names)
    new = lib.rename()
    if edited:
        again(new / edited / "D_1.tif")
    had = lib.pictures()
    pair, = lib.look()["pairs"]
    assert (pair["old"], pair["new"], pair["stop"], pair["lone"]) == (str(lib.s / OLD), str(new), "", 0)
    r = lib.give()
    assert {str(Path(f).relative_to(lib.lib).parent.name) for f in lib.aside} == ({edited} if edited else set()) and r["not_told"] == 0
    assert not lib.look()["pairs"] and lib.sync()["m"] == bool(edited) and lib.not_right() == [] and had <= lib.pictures()


def test_a_new_folder_of_copies_beside_the_one_that_is_still_there(lib):
    """"Best" has no JXLs yet; "Day 1" is itself, and one photo of it was saved again."""
    new = lib.rename()
    shutil.copytree(new / "Day 1", new / "Best")
    again(new / "Day 1" / "D_1.tif")
    r = lib.give()
    assert {f.parent.name for f in lib.aside} == {"Day 1"} and r["aside"]["jxls"] == 2 and r["not_told"] == 0
    assert lib.sync()["m"] == 3 and lib.not_right() == []


def test_one_photo_in_two_days(lib):
    _tif(lib.s / OLD / "Day 2" / "E_1.tif", 25)
    _tif(lib.s / OLD / "Day 2" / "E_2.tif", 26)
    shutil.copy2(lib.s / OLD / "Day 1" / "D_1.tif", lib.s / OLD / "Day 2" / "D_1.tif")
    lib.sync()
    again(lib.rename() / "Day 2" / "D_1.tif")
    r = lib.give()
    assert r["aside"]["jxls"] == 2 and {f.parent.name for f in lib.aside} == {"Day 2"}
    lib.sync()
    assert lib.not_right() == []


@pytest.mark.parametrize("best", [False, True])
def test_copies_beside_a_folder_that_has_a_new_name(lib, best):
    """"Day 1" is "Hike" now. "Selects" is still itself; a new "Best" could be the renamed one as well."""
    _doubles(lib, ("D_1.tif", "D_2.tif"))
    new = lib.rename()
    os.rename(new / "Day 1", new / "Hike")
    again(new / "Hike" / "D_1.tif")
    if best:
        shutil.copytree(new / "Selects", new / "Best")
        _refused(lib, "two")
        return
    lib.give()
    assert {f.parent.name for f in lib.aside} == {"Day 1"}
    pair, = lib.look()["pairs"]
    assert (pair["new"], pair["stop"]) == (str(new / "Hike"), "")
    lib.give(NEW + r"\Day 1", NEW + r"\Hike")
    lib.sync()
    assert lib.not_right() == [] and not lib.look()["pairs"]


@pytest.mark.parametrize("middle", [False, True])
def test_three_levels_with_new_names(lib, middle):
    for n, at in enumerate(("Deep/B/C", "Deep/B", "Deep")):
        for i in (1, 2, 3):
            if at != "Deep/B" or middle:
                _tif(lib.s / at / f"{at[-1]}_{i}.tif", 100 + 10 * n + i)
    lib.sync()
    os.rename(lib.s / "Deep/B/C", lib.s / "Deep/B/C2")
    os.rename(lib.s / "Deep/B", lib.s / "Deep/B2")
    os.rename(lib.s / "Deep", lib.s / "Deep2")
    f = lib.s / "Deep2/B2/C2/C_1.tif"
    SEEDS["C_1"] = 101
    again(f)
    had, presses = lib.pictures(), 0
    while pairs := lib.look()["pairs"]:
        presses += 1
        assert [p["stop"] for p in pairs] == [""] and presses < 5
        wp._Renamed(lib.ask()).give(pairs[0]["old"], pairs[0]["new"])
    assert presses in (2, 3) and len(lib.aside) == 2 and lib.sync()["m"] == 1 and lib.not_right() == [] and had <= lib.pictures()


# --- many at once ----------------------------------------------------------------------------------

def _read(monkeypatch):
    """The photos whose bytes are read whole."""
    read, real, real_md5 = [], common._file_digest_cached, tra.md5_of_file
    monkeypatch.setattr(common, "_file_digest_cached", lambda g, p, *a: (read.append(str(p)), real(g, p, *a))[1])
    monkeypatch.setattr(tra, "md5_of_file", lambda p, *a: (read.append(str(p)), real_md5(p, *a))[1])
    return read


def test_a_library_that_was_moved_is_not_read(lib, monkeypatch):
    for e in range(22):
        _tif(lib.s / f"E{e:02}" / "x.tif", 100 + e)
    lib.sync()
    moved = lib.lib / "Photos"
    os.rename(lib.s, moved)
    steps = [{**s, "source": s["source"].replace("Travel", "Photos")} for s in lib.steps]
    read = _read(monkeypatch)
    d = lib.look(steps=steps)
    assert not d["pairs"] and not d["unfinished"] and [x["why"] for x in d["doubts"]] == ["many"] and not read
    # Fewer: one photo a folder is read, not each.
    for e in range(4, 22):
        shutil.rmtree(moved / f"E{e:02}")
    d = lib.look(steps=steps)
    assert len(d["unfinished"]) == 6 and not d["doubts"] and len(read) <= 6


def test_a_whole_library_with_new_names_is_not_read(lib, monkeypatch):
    for e in range(22):
        _tif(lib.s / f"E{e:02}" / "x.tif", 100 + e)
    lib.sync()
    for e in range(22):
        os.rename(lib.s / f"E{e:02}", lib.s / f"2024 E{e:02}")
    read = _read(monkeypatch)
    d = lib.look()
    assert not d["pairs"] and [x["why"] for x in d["doubts"]] == ["many"] and not read
    with pytest.raises(wp._RenameStop) as e:
        lib.give("E01", "2024 E01")
    assert e.value.why == "many"


def test_many_old_archives_do_not_hide_one_new_name(lib):
    """The originals of 22 rolls are gone, folders and all, and the names are the same in each: still one event has a new name."""
    for e in range(22):
        _tif(lib.s / f"Roll {e:02}" / "I_1.tif", 100 + e)
    for d in range(25):                             # and an event of many days is one event
        _tif(lib.s / OLD / f"D{d:02}" / "I_1.tif", 200 + d)
    lib.sync()
    for e in range(22):
        shutil.rmtree(lib.s / f"Roll {e:02}")
    lib.rename()
    pair, = lib.look()["pairs"]
    assert (pair["new"], pair["stop"]) == (str(lib.s / NEW), "")


def test_the_notes_never_take_a_master_of_a_second_source(lib):
    """The same photos lie in two sources that are both there, and the masters are the second one's."""
    second = lib.lib / "Second" / "B"
    for i in (1, 2, 3):
        _tif(second / f"x_{i}.tif", 60 + i)
    was = lib.steps
    lib.steps = [{**was[0], "source": str(second.parent)}]
    lib.sync()
    lib.steps = was
    shutil.copytree(second, lib.s / "B")
    others = [{"source": str(second.parent), "output": str(lib.m)}]
    before = lib.snap()
    assert lib.look(others=others)["unfinished"] == []
    with pytest.raises(wp._RenameStop) as e:
        wp._Renamed(lib.ask(others=others)).give("", str(lib.s / "B"))
    assert e.value.why == "other_line" and lib.snap() == before
    # A line that only reads there is no other source.
    reads = [{"source": str(lib.m), "output": str(lib.lib / "Else")}]
    assert [x["new"] for x in lib.look(others=reads)["unfinished"]] == [str(lib.s / "B")]


def test_a_press_that_did_not_end_can_be_asked_for(lib, monkeypatch):
    new = lib.rename()
    again(new / "I_1.tif")
    assert lib.look()["unfinished"] == []
    monkeypatch.setattr(wp._Renamed, "_restamp", lambda *a: 1 / 0)
    lib.give()
    monkeypatch.undo()
    monkeypatch.setattr(common, "_aside_base", lambda f: str(lib.lib))
    d = lib.look()
    x, = d["unfinished"]                            # the journal of the older JXLs names the old folder
    assert not d["pairs"] and (x["old"], x["new"], x["steps"]) == (str(lib.s / OLD), str(new), ["m"])
    shutil.rmtree(lib.lib / common.ASIDE_FOLDER)    # without it nobody knows the old name, and it is not needed
    x, = lib.look()["unfinished"]
    assert (x["old"], x["new"]) == ("", str(new))
    r = wp._Renamed(lib.ask()).give("", str(new))
    assert r["changed"] and r["notes"] == {"mended": 6} and r["not_told"] == 0 and lib.look()["unfinished"] == []
    # Some folders have the name and some do not: that is said too.
    lib.rename(NEW, "Third")
    os.rename(lib.m / NEW, lib.m / "Third")
    assert [p["unfinished"] for p in lib.look()["pairs"]] == [True]
    lib.give(NEW, "Third")
    r = lib.give(NEW, "Third")
    assert r["already"] is True and r["changed"] is False


def test_a_folder_that_could_not_go_back(lib, monkeypatch):
    """Opened between the two renames: nothing is made anew beside it, and the next press goes on."""
    edit(lib, lib.rename())
    had, real = lib.pictures(), wp._rename_folder

    def refuse(a, b):
        if a.startswith(str(lib.c)) or b == str(lib.m / OLD):
            raise wp._RenameStop("in_use", a)
        real(a, b)
    monkeypatch.setattr(wp, "_rename_folder", refuse)
    with pytest.raises(wp._RenameStop) as e:
        lib.give()
    assert e.value.why == "half" and e.value.more["first"] == "in_use" and len(lib.aside) == 3
    assert (lib.m / NEW).exists() and not (lib.m / OLD).exists() and (lib.p / OLD).exists() and not (lib.p / NEW).exists()
    monkeypatch.setattr(wp, "_rename_folder", real)
    lib.give()
    lib.sync()
    assert lib.not_right() == [] and had <= lib.pictures()


@pytest.mark.parametrize("cut", [1, 3, 5, 6, 9, 13, 16, 17, 21, 22, 24, 25, 27, 29, 30, 31])
def test_cut_at_any_moment_and_pressed_again(lib, cut):
    edit(lib, lib.rename())
    had = lib.pictures()
    lib.press(code=77, CUT=str(cut))
    assert had <= lib.pictures()                    # nothing is lost, and each step's folder has one of its two names
    for d in (lib.m, lib.p, lib.c):
        assert (d / OLD).exists() != (d / NEW).exists()
    r, _ = lib.press()
    assert r["done"], r
    assert lib.lines(lib.p / NEW) == {"phone2.jxl"} and not list(lib.lib.rglob("checksums.md5.lock"))
    lib.sync()
    assert lib.not_right() == [] and had <= lib.pictures()


def test_deleted_between_a_cut_and_the_next_press(lib):
    """Cut when the copy had left and its master had not. The other way round nothing could say whose the copy is."""
    new = lib.rename()
    again(new / "I_1.tif")
    lib.press(code=77, CUT="10")
    assert [f.name for f in lib.aside] == ["I_1.jxl"]
    (new / "I_1.tif").unlink()
    r, _ = lib.press()
    assert r["done"] and r["lone"] == 1 and (lib.m / NEW / "I_1.jxl").exists()


def test_saved_again_between_a_cut_and_the_next_press(lib):
    """The masters have the new name already: the JXL leaves from there, its copy from the old one."""
    new = lib.rename()
    os.rename(lib.m / OLD, lib.m / NEW)
    pair, = lib.look()["pairs"]                     # (found by the packed JPEGs)
    assert pair["stop"] == "" and [s["named"] for s in pair["steps"]] == [True, False, False]
    os.rename(lib.p / OLD, lib.p / NEW)
    pair, = lib.look()["pairs"]                     # (and by what the masters still say)
    assert pair["stop"] == "" and [s["named"] for s in pair["steps"]] == [True, True, False]
    again(new / "I_1.tif")
    r = lib.give()
    assert r["aside"]["jxls"] == 2 and r["notes"] == {"mended": 6} and not list(lib.lib.glob(f"[MC]/{glob.escape(NEW)}/I_1.jxl"))
    lib.sync()
    assert lib.not_right() == []


def test_a_photo_that_is_saved_during_the_press(lib):
    new = lib.rename()
    r, _ = lib.press(SAVE=str(new / "I_1.tif"))
    assert [os.path.basename(p) for p in r["aside"]["photos"]] == ["I_1.tif"] and r["notes"] == {"mended": 6}
    assert not (lib.m / NEW / "I_1.jxl").exists() and not (lib.c / NEW / "I_1.jxl").exists() and len(lib.aside) == 2


def test_the_notes_are_cut_and_pressed_again(lib, monkeypatch):
    lib.rename()
    monkeypatch.setattr(wp._Renamed, "_restamp", lambda *a: 1 / 0)
    r = lib.give()
    assert r["changed"] and "ZeroDivisionError" in r["unfinished"] and r["notes"] == {}
    monkeypatch.undo()
    monkeypatch.setattr(common, "_aside_base", lambda f: str(lib.lib))
    r = lib.give()
    assert r["changed"] and not r["unfinished"] and r["notes"] == {"mended": 7} and lib.not_right() == []


def test_what_the_encoder_of_a_cut_press_still_writes_is_no_failure(lib, monkeypatch):
    lib.rename()
    real, turns = wp._Renamed._restamp, []

    def first_fails(self, step, new, photos, out):
        turns.append(len(photos))
        real(self, step, new, photos[:-1] if len(turns) == 1 else photos, out)
        if len(turns) == 1:
            out["notes"]["failed"] = 1
    monkeypatch.setattr(wp._Renamed, "_restamp", first_fails)
    r = lib.give()
    assert turns == [6, 1] and "failed" not in r["notes"] and lib.not_right() == []


def test_an_empty_journal_of_a_killed_press_goes_and_nothing_else(lib):
    lib.rename()
    top = lib.lib / common.ASIDE_FOLDER
    empty, theirs, full = (top / f"2026-01-0{n} 10-00{common.ASIDE_OLDER_NAME if n != 2 else ''}" for n in (1, 2, 3))
    for d in (empty, theirs, full):
        d.mkdir(parents=True)
        (d / common.ASIDE_JOURNAL).write_bytes(b"")
    (full / "a.jxl").write_bytes(b"x")
    lib.give()
    assert sorted(p.name for p in top.iterdir()) == [theirs.name, full.name]


def test_only_one_press_at_a_time(lib):
    lib.rename()
    before = lib.snap()
    lock = lib.home / "tmp" / "jxlphoto_renamed.lock"
    lock.parent.mkdir(exist_ok=True)
    fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_BINARY)
    try:
        assert common._ledger_lock_taken(fd)
        r, _ = lib.press(code=2)
        assert (r["why"], r["done"], r["changed"]) == ("busy", False, False) and lib.snap() == before
    finally:
        os.close(fd)


# --- the words --------------------------------------------------------------------------

def _say(raw, *args):
    r = subprocess.run([sys.executable, str(REPO / "jxl_photo.py"), "renamed", *args], input=raw, capture_output=True, timeout=120)
    line, = r.stdout.splitlines()
    return r.returncode, json.loads(line)


def test_a_question_that_is_not_whole_is_refused(tmp_path):
    step = {"id": "m", "kind": "masters", "source": str(tmp_path / "S"), "output": str(tmp_path / "M")}
    good = {"schema": 1, "steps": [step], "others": []}
    code, d = _say(b"", "--json")
    assert code == 0 and d["do"] == ["look", "give"] and set(d["why"]) == set(wp.RENAMED_WHY)
    for change, why in (({"steps": []}, "value"), ({"others": None}, "value"), ({"more": 1}, "word"), ({"old": str(tmp_path)}, "word"),
                        ({"steps": [{**step, "source": "S"}]}, "value"), ({"steps": [{**step, "x": 1}]}, "value"), ({"steps": [step, step]}, "value"),
                        ({"steps": [{**step, "kind": "copies"}]}, "value")):
        try:
            d = wp._renamed_request(json.dumps({**good, **change}).encode(), "look")
            wp._Renamed(d)
        except wp._PresetRefused as e:
            assert e.key == why, change
        else:
            raise AssertionError(change)
    for word in good:
        with pytest.raises(wp._PresetRefused) as e:
            wp._renamed_request(json.dumps({k: v for k, v in good.items() if k != word}).encode(), "look")
        assert e.value.key == "missing"
    code, d = _say(b"no", "--json", "--do", "look")
    assert (code, d["done"], d["why"]) == (2, False, "request")
    code, d = _say(b"", "--json", "--do", "back")
    assert (code, d["why"]) == (2, "command")


def test_the_help_does_not_name_it():
    r = subprocess.run([sys.executable, str(REPO / "jxl_photo.py"), "--help"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert "renamed --json" not in r.stdout and "renamed --json" in (REPO / "AGENTS.md").read_text("utf-8")

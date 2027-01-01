"""Makes TIFFs again from the JPEG XL masters of JXL Photo, without using JXL Photo.

    python get_tiffs_back.py FOLDER_WITH_JXLS NEW_FOLDER

It needs Python with numpy and tifffile (pip install numpy tifffile), and two free
programs: djxl, which comes with libjxl, and ExifTool. A few files also need ImageMagick;
the script says which. The JXLs are only read. Everything goes into NEW_FOLDER.

A master is an ordinary JPEG XL file. What a TIFF has and a JPEG XL file has no place for
stands in its XMP, in dc:Relation, as short notes: "jxlphoto-depth:16". They are explained
in docs/without_jxl_photo.md.
"""
import base64
import collections
import hashlib
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import numpy as np
    import tifffile
except ImportError as e:
    sys.exit(f"Python has no {e.name}. Get it with: pip install numpy tifffile")

WHERE = {"djxl": "github.com/libjxl/libjxl", "exiftool": "exiftool.org", "magick": "imagemagick.org"}


def run(program, *args, folder, lines=()):
    """Runs a program in a folder. `lines` are more arguments, for ExifTool, one on each line."""
    if not shutil.which(program):
        raise RuntimeError(f"it needs the program {program} ({WHERE[program]}), which is not on the PATH")
    r = subprocess.run([program, *args], cwd=folder, input="\n".join(lines).encode(),
                       capture_output=True, check=False)
    if r.returncode:
        raise RuntimeError(f"{program}: {(r.stderr or r.stdout).decode(errors='replace').strip()[-300:]}")
    return r.stdout


def boxes(data):
    """The parts of a JPEG XL file: (name, bytes)."""
    if data[:2] == b"\xff\x0a":                         # only the picture, without parts
        return [(b"jxlc", data)]
    parts, at = [], 0
    while at + 8 <= len(data):
        size, name = struct.unpack_from(">I4s", data, at)
        head = 8
        if size == 1:
            size, head = struct.unpack_from(">Q", data, at + 8)[0], 16
        size = size or len(data) - at
        if size < head:
            break
        parts.append((name, data[at + head:at + size]))
        at += size
    return parts


class Master:
    """One JXL: its notes and its parts."""

    def __init__(self, path, folder):
        self.path, self.roughly = path, False
        shutil.copyfile(path, folder / "look.jxl")      # a plain name: no program stumbles over it
        said = json.loads(run("exiftool", "-j", "-XMP-dc:Relation", "-XMP-xmp:CreatorTool", "look.jxl", folder=folder))[0]
        relation = said.get("Relation", [])
        relation = [str(x) for x in (relation if isinstance(relation, list) else [relation])]
        self.lines = [x for x in relation if x.startswith("jxlphoto-")]
        self.notes = dict(x[9:].partition(":")[::2] for x in self.lines)
        self.creator = str(said.get("CreatorTool", ""))
        old = re.search(r"\s*\|?\s*ICC:([A-Za-z0-9+/=]+)", self.creator)      # where files up to version 2.18 keep the profile
        profile = self.notes.get("iccprofile") or (old and old[1])
        self.profile = base64.b64decode(profile) if profile else None
        self.creator_alone = self.creator.replace(old[0], "") if old else None
        parts = boxes(path.read_bytes())
        self.is_jpeg = any(name == b"jbrd" for name, _ in parts)
        picture = b"".join(d if name == b"jxlc" else d[4:] for name, d in parts if name in (b"jxlc", b"jxlp"))
        self.damaged = "codesum" in self.notes and hashlib.sha256(picture).hexdigest()[:32] != self.notes["codesum"]
        self.box = next((d[16:] for name, d in parts if name == b"uuid" and d[16:].startswith(b"jxlphoto-tifftags:v1:")), b"")
        in_name = re.search(r"_page(\d+)(_thumbnail)?$", path.stem)      # before version 1.8.1 the page stands only there
        self.page = int(self.notes.get("page", in_name[1] if in_name and "mpg" in self.notes else 0))

    def tiff_name(self):
        """scan_page2.jxl is page 2 of scan.tif."""
        name = self.path.stem
        if "mpg" in self.notes:
            name = re.sub(rf"(_page{self.page})?(_thumbnail)?$" if self.page else "_thumbnail$", "", name)
        return name

    def private_tags(self):
        """Tags of scanner programs and Photoshop, and the IPTC: (code, type, count, value, True)."""
        found = []
        for line in self.lines:
            if line.startswith("jxlphoto-tifftag:"):
                code, kind, value, *order = line.split(":")[1:]
                found.append((int(code), int(kind), bytes.fromhex(value), order[0] if order else "II"))
        data, at = self.box, self.box.find(b"\n") + 1      # the large ones are in a part of the file of their own
        while at and at < len(data):
            code, kind, order, size = struct.unpack_from(">HH2sI", data, at)
            found.append((code, kind, data[at + 10:at + 10 + size], order.decode()))
            at += 10 + size
        numbers = {3: "H", 4: "I", 5: "I", 8: "h", 9: "i", 10: "i", 11: "f", 12: "d"}
        tags = []
        for code, kind, value, order in found:
            if kind in numbers:
                n = len(value) // struct.calcsize(numbers[kind])
                value = struct.unpack(f"{'<' if order == 'II' else '>'}{n}{numbers[kind]}", value)
                tags.append((code, kind, n // 2 if kind in (5, 10) else n, value, True))
            else:
                tags.append((code, kind, len(value), value, True))
        return tags


def read_pam(file):
    """The numbers of a PAM picture: a few lines of text, then the plain numbers."""
    head, _, data = file.read_bytes().partition(b"ENDHDR\n")
    said = dict(x.split(None, 1) for x in head.decode().splitlines() if " " in x)
    kind = {"255": "u1", "65535": ">u2"}[said["MAXVAL"].strip()]
    a = np.frombuffer(data, kind).reshape(int(said["HEIGHT"]), int(said["WIDTH"]), int(said["DEPTH"]))
    return a.astype("u1" if kind == "u1" else "u2")


def picture(master, name, folder):
    """The numbers of the picture, in the colours of its own profile."""
    run("djxl", name, "x.pam", "--icc_out=is.icc", "--orig_icc_out=was.icc", folder=folder)
    a = read_pam(folder / "x.pam")
    now, was = (folder / "is.icc").read_bytes(), (folder / "was.icc").read_bytes()
    if now != was:
        # A lossy file whose profile holds a curve as a table: djxl gives other colours
        # (linear sRGB) than the profile says. They have to be converted, not only named.
        to = master.profile or was
        (folder / "to.icc").write_bytes(to)
        if b"A2B0" in to[:1000] and b"B2A0" not in to[:1000]:
            master.roughly = True
            print(f"{master.path}: its colours come back only roughly: this scanner profile leads one way only")
        run("djxl", name, "x.pfm", "--icc_out=is.icc", folder=folder)
        run("magick", "x.pfm", "-profile", "is.icc", "-intent", "Relative", "-profile", "to.icc",
            "-depth", "16", "y.pam", folder=folder)
        colours, more = read_pam(folder / "y.pam"), a[..., 3 if a.shape[2] > 2 else 1:]
        colours = colours[..., :3 if a.shape[2] > 2 else 1]
        a = np.dstack([colours, more.astype("u2") * (257 if a.dtype == "u1" else 1)])
    if master.notes.get("depth", "").startswith("8") and a.dtype != "u1":
        a = np.rint(a / 257).astype("u1")
    return a


def write_tiff(pages, out, folder):
    """One TIFF of all its pages."""
    pixels = hashlib.md5()
    with tifffile.TiffWriter(folder / "new.tif") as tif:
        for n, m in enumerate(pages):
            shutil.copyfile(m.path, folder / f"{n}.jxl")
            a = picture(m, f"{n}.jxl", folder)
            grey, extra = a.shape[2] < 3, a.shape[2] in (2, 4)
            role = int(m.notes.get("subfiletype", 1 if "thumb" in m.notes else 0))      # 1 a small copy, 4 a scanner's infrared
            a = np.ascontiguousarray(a[..., 0] if a.shape[2] == 1 else a)
            pixels.update(f"{a.shape}|{a.dtype.str}|".encode() + a.tobytes())
            tif.write(a, photometric="minisblack" if grey else "rgb",
                      extrasamples=[int(m.notes.get("extrasamples", 2))] if extra else None,
                      iccprofile=None if "icc" in m.notes else m.profile,
                      compression="zlib", metadata=None, software="",
                      extratags=m.private_tags() + ([(254, 4, 1, role, True)] if role else []))
    # The camera's data, keywords and captions; of the later pages what stands in the page itself.
    write = ["exiftool", "-q", "-q", "-m", "-overwrite_original", "-api", "NoMandatory=1"]
    for n in range(len(pages)):
        what = [f"-IFD{n}:all#<IFD0:all#"] if n else ["-EXIF:all#", "-unsafe#", "-XMP"]
        run(*write, "-tagsFromFile", f"{n}.jxl", *what, "new.tif", folder=folder)
    # The notes describe the JXL, not this TIFF: they stay behind.
    clean = [f"-XMP-dc:Relation-={x}" for x in pages[0].lines if not x.startswith("jxlphoto-origin:")]
    if pages[0].creator_alone is not None:
        clean += [f"-XMP-xmp:CreatorTool={pages[0].creator_alone}"]
    # And what JXL Photo's own decoder notes: which file this came from, and its picture. A sync
    # that finds it beside its master then knows it, and does not make the master again. Only
    # where nothing is left out: by this note a run that deletes can let the JXL go.
    if "mpg" not in pages[0].notes and not pages[0].roughly:
        came = hashlib.sha256(hashlib.sha256(pages[0].path.read_bytes()).digest()).hexdigest()[:16]
        clean += [f"-XMP-dc:Relation+=jxlphoto-srcsum:{came}",
                  f"-XMP-dc:Relation+=jxlphoto-pixsum:1:{pixels.hexdigest()}"]
    if clean:
        run(*write, "-@", "-", "new.tif", folder=folder, lines=clean)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        raise RuntimeError("a file of this name is there already; nothing is written over")
    shutil.move(folder / "new.tif", out)


def main(source, target):
    for program in ("djxl", "exiftool"):
        if not shutil.which(program):
            sys.exit(f"The program {program} is missing. Get it from {WHERE[program]} and put its folder on the PATH.")
    if target.exists() and any(target.iterdir()):
        sys.exit(f"{target} is not empty. Name a new folder: nothing is written over.")
    sys.stdout.reconfigure(errors="replace")            # a name the console cannot show stops nothing
    wrong = 0
    photos = collections.defaultdict(list)
    found = sorted(p for p in source.rglob("*") if p.suffix.lower() == ".jxl")
    if not found:
        sys.exit(f"No JXL file in {source}")
    for path in found:
        try:
            with tempfile.TemporaryDirectory() as t:
                m = Master(path, Path(t))
            if m.is_jpeg:
                print(f"{path}: a packed JPEG, no TIFF. This gives it back: djxl IN.jxl OUT.jpg")
            elif not m.lines and not m.profile:
                print(f"{path}: has no note of JXL Photo, no TIFF. This gives its picture: djxl IN.jxl OUT.png")
            elif path.stem.endswith("_jxlphoto-error"):
                raise RuntimeError("it failed JXL Photo's check when it was made")
            elif m.damaged:
                raise RuntimeError("its picture is not the one its note names: damaged, or changed by another "
                                   "program. Take it from a backup, or look at it: djxl IN.jxl OUT.png")
            else:                                       # the pages of one TIFF: the same folder, number and source
                key = (path.parent, m.notes["mpg"], m.notes.get("srcsum")) if "mpg" in m.notes else path
                photos[key].append(m)
        except Exception as e:                          # noqa: BLE001 (said, and on to the next photo)
            wrong += 1
            print(f"NOT READ: {path}: {e}")
    for pages in photos.values():
        pages.sort(key=lambda m: m.page)
        first, name, numbers = pages[0], pages[0].tiff_name(), [m.page for m in pages]
        count = int(first.notes.get("pages", 0))        # files made before version 2.0 do not say it
        try:
            if len(set(numbers)) < len(numbers) or len(pages) > count > 0:
                raise RuntimeError("the same page is there twice: " + ", ".join(m.path.name for m in pages))
            if len(pages) < count or (first.page and not count):
                wrong += 1
                name += "_INCOMPLETE"
                print(f"PAGES ARE MISSING: {first.path}: only {', '.join(map(str, numbers))} "
                      f"(the first page is 0) of {count or 'an unknown number'}")
            out = target / first.path.parent.relative_to(source) / (name + ".tif")
            with tempfile.TemporaryDirectory() as t:
                write_tiff(pages, out, Path(t))
            print(f"{out}: {len(pages)} page(s)" + ("" if count or "mpg" not in first.notes else
                  ", as many as are here: files made before version 2.0 do not say how many there were"))
        except Exception as e:                          # noqa: BLE001 (said, and on to the next photo)
            wrong += 1
            print(f"NOT WRITTEN: {first.path}: {e}")
    sys.exit(f"\n{wrong} file(s) or photo(s) need a look, see above." if wrong else None)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(Path(sys.argv[1]), Path(sys.argv[2]))

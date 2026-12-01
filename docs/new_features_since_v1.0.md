# New Features Since v1.0

## Next release (not released yet)

### `python jxl_photo.py setup`: the tools on PATH and the Python packages (wrapper)

Shows which libjxl, ExifTool and ImageMagick a new program runs (folder,
version, user or system PATH) and the Python packages, finds what is wrong
(missing, not running, a libjxl split across folders or versions, old or Q8
builds, conflicting copies, stale or repeated PATH entries, an ExifTool in a
folder the code page cannot hold) and fixes it: the user PATH only, each change
shown, asked and backed up (`[z]` undoes it), a system-PATH entry through one
administrator prompt. It also switches a tool to another folder on request,
installs the packages with pip and downloads the tested tool versions with a
SHA-256 check. `--check` only reports. Menu `D` offers it after its check. See
[install.md](install.md#the-easy-way-python-jxl_photopy-setup).

### `<` goes back one step in a New job (wrapper)

Typing `<` alone at any question of a New job (menus 1 and 4) goes back one
step, so a wrong answer is corrected without cancelling the job. Nothing of the
abandoned path is kept: a `<` inside `[D]` goes back to the mode list with no
delete left. The review's `[<]` is the previous step, `[b]` still the mode
step. Outside a New job, and while a job runs, `<` is refused. See
[README_jxl_tools.md](README_jxl_tools.md#going-back-one-step-).

## v2.25.0 (2026-11-06)

### The TIFF's byte order is kept (encoder, recompressor, transcoder, decoder)

A big-endian (MM) TIFF gives a big-endian master, its copies keep their
master's order, and the decoder writes the TIFF back in it; until v2.24.x the
master was always little-endian and the copies always big-endian.

### A JPEG copy records its quality (transcoder)

`jxlphoto-derived:<recipe>/q<N>`: a new `--quality` re-derives a resized or
sharpened JPEG on the next sync. Recipes written before (no quality) are kept.

## v2.24.0 (2026-11-06)

### The encode record lives in xmpMM:History (encoder, recompressor)

The `gen=N | cjxl d= e=` record ends the parameters of each write's
`xmpMM:History` entry instead of `dc:description` (Explorer's Title);
`--encode-tag history|comment|title|software|off` only chooses a visible
copy (`xmp` = `history`). Older files are still read. See
[metadata_written.md](metadata_written.md#the-encode-record).

## v2.24.0_beta1 (2026-11-06, pre-release)

### 8-bit TIFFs are archived lossless at low distances (encoder)

`EIGHT_BIT_DISTANCE = "auto"` / `--eight-bit-distance` encodes an 8-bit TIFF
that is not a film scan lossless when the run's distance is
`EIGHT_BIT_LOSSLESS_UP_TO` (0.1) or less; `same` follows the run, a number
gives them their own distance. See the
[encoder README](README_jxl_tiff_encoder.md#8-bit-tiffs-are-archived-lossless-at-low-distances-eight_bit_distance).

## v2.17.0 (2026-10-24)

### Film scans are archived lossless (encoder, recompressor)

`SCAN_DISTANCE = 0` / `--scan-distance` gives film scans their own distance in
the same run, `--scan-scope raw` narrows it to raw scans, and the
recompressor's `--on-scan` (default `copy`) never re-encodes a scan lossy
unless asked. Scans are marked `jxlphoto-scan:raw|final`. See the
[encoder README](README_jxl_tiff_encoder.md#film-scans-are-archived-lossless-scan_distance).

## v2.17.0_beta1 (2026-10-23, pre-release)

### `--thumbnail-mode auto` (new default) and `scans` (encoder)

Thumbnail pages of multi-page TIFFs are archived by default, except those of
the programs in `THUMBNAIL_DROP_SOFTWARE` (Capture One). `scans` keeps them
only for the programs in `SCANNER_SOFTWARE` or a TIFF with an IR page. Both
lists are settings at the top of the encoder. See the
[encoder README](README_jxl_tiff_encoder.md#thumbnail-pages---thumbnail-mode).

## v2.15.0 (unreleased)

### The D50 patch's `auto` reads the profile, not the Software tag (encoder)

`--d50-patch auto` decides from the ICC profile itself: it patches a
near-miss illuminant (Kodak's ProPhoto.icm) and leaves every other profile
alone, with no exiftool call per TIFF. See the
[encoder README](README_jxl_tiff_encoder.md#d50-illuminant-patch).

### `--restamp-then-sync`: fix moved records and sync in one run (encoder)

`--restamp-then-sync` runs the `--restamp-moved` rewrite of renamed or moved
folders, then continues as `--sync` in the same pass, so a scheduled sync needs
one command. Opt-in; see the
[encoder README](README_jxl_tiff_encoder.md).

### The space preflight counts only what the run writes (encoder, recompressor)

In a sync, up-to-date outputs no longer count toward the free-space estimate:
a quiet nightly run skips the estimate (and the encoder's sample encodes), and
a busy one estimates the space of the files it really writes.

## v2.11.0 (2026-10-11)

### The regeneration guard counts the loss before the toolkit (recompressor)

The `gen=` count only covers the encodes this toolkit recorded. A first master
made from a JPEG (`jxlphoto-origin:jpeg`) or from a lossy JXL of another
program (`jxl-lossy`, or plain `jxl` from v2.10.0, treated as lossy) now counts
one hidden generation for `--on-regeneration`: such a file at `gen=1` meets the
guard, so a third lossy generation is asked about (skipped on an unattended
run) instead of happening silently. The stored `gen=` never changes. See the
`--on-regeneration` section of the
[recompressor README](README_jxl_recompressor.md).

### `jxl-lossy` / `jxl-lossless` origins (recompressor)

A JXL no toolkit script wrote now gets `jxlphoto-origin:jxl-lossy` or
`jxl-lossless`, as `jxlinfo` reads its header (XYB means certain loss; no XYB
means the last encode was lossless). Plain `jxl` remains for when `jxlinfo`
cannot tell.

## v2.10.0 (2026-10-10)

### Where the first master came from (`jxlphoto-origin`)

Every new JXL records in `XMP-dc:Relation` what the first master of the photo
was made from: `tiff16`/`tiff8` (encoder), `jpeg`/`png16`/`png8` (transcoder,
pixel re-encode), `jxl` for a JXL no toolkit script wrote and `jpeg` for a
converted `jbrd` JXL (recompressor). It is written once and then carried
forward — through the decoder's TIFF, derivatives and JPEG/PNG decodes — so a
master re-encoded from its own decode keeps the original value. A file an
older version wrote stays unknown (never guessed), and a `jbrd` container never
gets it. Nothing decides from it yet. See
[the encoder README](README_jxl_tiff_encoder.md#where-the-first-master-came-from-jxlphoto-origin).

## v2.9.0 (2026-10-10)

### cjxl slots apart from the workers (recompressor)

The memory cap now limits the full-size cjxl encodes, not the workers: at most
as many encodes as fit run at once, and the memory left over pays for extra
workers that decode and convert the next files meanwhile. On a whole-image
setting (45 MP at d=3 e=9, ~53 GB free) a run goes from 3 workers to 3 encodes
+ 3 workers preparing. `WORKER_MEMORY_FRACTION` in the recompressor is now 1.0
(the encoder keeps 0.8). The `Memory:` line reads `workers W, cjxl at a time
S`. See [Memory and --workers](README_jxl_recompressor.md#memory-and---workers).

## v2.8.0 (2026-10-08)

### Every overwrite checks provenance (all four scripts)

Before overwriting an existing output, every run — any mode, with or without
`--delete-source`, `--overwrite` included — reads its provenance marker and
refuses (exit 1) when it names a different source. Until v2.7.0 only a
deleting run in a folder-collapsing mode checked, and a plain sync could
overwrite the only file of a photo an earlier run had deleted (#496–#500).

### Recompressing a scanner-profile master keeps its colours (recompressor)

A profile with no native JPEG XL form is re-encoded tagged sRGB with the
profile in XMP CreatorTool (the encoder's "skip"); a lossy-ICC-blob source is
copied verbatim; a profile with A2B tables and no B2A is never a conversion
target (#501–#503). `jxlinfo` is used, when present, to skip the extra decode
for files whose colour space is native.


### Worker cap: the smaller of commit and physical RAM (encoder, recompressor)

The `--workers` cap budgeted only from the memory the system can still commit
(RAM + pagefile). With a small pagefile that is the right limit (past it cjxl
fails with WinError 1455), but with a large one it allowed more workers than
the physical RAM holds, and the run paged to disk. `WORKER_MEMORY_LIMIT`
(default `"both"`) now budgets from the smaller of the two readings; `"commit"`
restores the old behaviour and `"physical"` uses only the RAM. The `Memory:`
line says which one decided. Measured on the 64 GB machine: one cjxl at d=3
e=9 on 45 MP peaks at 11.8 GiB of commit (the cap estimates 13.4).

### Derivatives: a lower effort no longer re-derives (recompressor)

With `REDERIVE_ON_ENCODE_CHANGE` on, v2.7.0 re-derived a derivative on ANY
distance/effort change. At one distance cjxl aims at the same quality and a
higher effort only buys a smaller file, so lowering the effort (e.g. MOBILE
e9 → e7 to run faster) re-encoded every derivative into a LARGER file. Now, at
the same distance, only a better-ranked encode re-derives; a worse one keeps
the existing file and the run logs how many it kept. A distance change still
re-derives in either direction.

- The encode record marks a streamed encode with an `s` (`sRGB/d3e9s`). A
  streamed effort 8-9 encode is effort 7's file (cjxl 0.12, measured), so the
  ranking is e7s = e8s = e9s < e7 < e8 < e9: a whole-image e9 run re-derives
  the derivatives made with `--buffering 1`. Records without the `s` read as
  whole-image, including those written before the mark existed.
- `REDERIVE_ON_LOWER_EFFORT` (default False) or
  `--rederive-on-lower-effort` / `--no-rederive-on-lower-effort` per run
  restores the any-change behaviour.
- **Wrapper**: when Step 6A's re-derive answer is yes, it asks
  "...also when only the effort goes DOWN?" (default: the recompressor's
  setting); presets carry the answer and both command builders pass the flag
  on derivative runs only.

## v2.7.0 (2026-10-06)

### Derivatives re-derived when distance/effort change (recompressor)

A derivative (`--output-icc`, `--resize-*`, `--sharpen`) already records its
recipe in `XMP-dc:Relation` as `jxlphoto-derived:<recipe>` (`sRGB`, `keep@long2048+screen`, …).
It now records the encode too: the label ends in `/d<distance>e<effort>`
(e.g. `sRGB/d4e9`). With `REDERIVE_ON_ENCODE_CHANGE` (default True) a `--sync`
run re-derives an existing derivative whose recorded distance/effort differ
from this run's — exactly as it already does when the colour/size/sharpening
recipe changes. Before, changing the preset's `--distance`/`--effort` (e.g.
MOBILE d=3 e=7 → d=4 e=9) made every sync SKIP the derivatives, which kept the
old encode settings forever.

- A distance below this cjxl's floor is recorded AS the floor: cjxl clamps it
  to the same output, so 0.01 and 0.05 are not "a change".
- Labels written before v2.7.0 carry no encode record and are never re-derived
  for distance/effort; the run logs how many it saw and suggests one
  `--overwrite` pass to refresh them.
- `--rederive-on-encode-change` / `--no-rederive-on-encode-change` override the
  setting per run (mutually exclusive; on a plain recompression they are
  ignored with a warning).
- **Wrapper**: the recompression branch of Step 6A asks "Re-derive existing
  derivatives when distance/effort change?" (default: the recompressor's
  setting), the answer is carried through the wizard/preset like the other
  recompressor policies, and on a derivative run both command builders pass the
  matching flag and the pre-YES summary shows it (a plain recompression gets
  neither). There is no manifest column — the answer applies to
  every derivative row of a run.

## v2.5.0 (2026-10-02)

### `--exclude-folders`: leave folder trees out of discovery (encoder, decoder, wrapper)

`--exclude-folders "_EXPORT;temp"` skips every file below a folder with one of
those names. Folder NAMES, `;`-separated, matched as whole path segments,
case-insensitive, and only below the input folder — the input's own name and
its ancestors never exclude, so pointing a run AT `_EXPORT` still works; an
entry with `\` or `/` is refused at startup. Accepted in every mode; it bites in
the recursive ones. The run logs how many files each exclusion removed.

- **Wizard**: asked at the end of Step 3 in the TIFF ↔ JXL directions (Enter
  reuses the last answer, `-` clears it), before the delete panel counts the
  sources — the count matches what the script will process.
- **Manifests**: an `ExcludeFolders` column; empty keeps the run's value, `-`
  / `none` removes it for that row, a value replaces it.
- **Other directions**: the recompressor and the transcoder have no such flag;
  the wrapper says the setting is ignored there instead of passing it.

## v2.4.0 (2026-09-27)

### Per-row export marker, subfolder and output folder in manifests (wrapper)

Manifests gain three more optional columns after `Direction`: `ExportMarker`
(all six directions), `ExportSubfolder` (all six, only mode 7 uses it) and
`ExportJxlFolder` (`tiff2jxl`/`jxl2jxl` only). A filled cell overrides the
run's marker/subfolder/output folder for that row; unlike the five derivative
columns, **an empty cell keeps the run's value**, so filling one row never
resets the others. Two folders under the same `_EXPORT` can write to different
output folders in one run:

```csv
Source,Destination,Mode,Direction,ExportMarker,ExportSubfolder,ExportJxlFolder
G:\fotos\_EXPORT\A,,6,tiff2jxl,,,PRINT_JXL
G:\fotos\_EXPORT\B,,6,tiff2jxl,,,SCREEN_JXL
```

The generator writes the three columns empty whenever the manifest has a
mode-6/7 row (`ExportJxlFolder` only in the directions whose child has the
flag); a hand-written manifest can always add them. Each value must be one
plain folder name, and the wrapper validates the effective name — against the
row's own marker and input subfolder, with the child's default included —
before any child starts.

`ExportSubfolder` reaches the children as `--export-subfolder`, which only
mode 7 honors (mode 6 processes every subfolder by design), so a filled cell
on any other explicit `Mode` refuses the manifest with the row named; a legacy
row without a `Mode` cell is still accepted. The mode-7 warning for a Source
above the marker (and the unattended refusal) now names the column as a fix.

The collision skip-check reasons per row: each entry is anchored on its own
marker, so disjoint trees under different markers still skip the expensive
full scan, while two marker folders that nest (`_EXPORT` and `_EXPORT/SITE`
in different rows) force it — the exact-marker comparison is blind to nesting,
and both children then write their output folders into the shared tree.

Verified against real TIFFs through the real wrapper and children: four rows
(two mode-6 under one marker with different output folders, one mode-7 row
with `ExportSubfolder`, one mode-7 row whose Source sits above a second
marker) each wrote only its own folder, the subfolder filter excluded the
sibling subfolder, no JXL landed anywhere else, and a same-named collision in
one shared output folder was refused before any child started.

## v2.3.0 (2026-09-26)

### Per-row output options in manifests (wrapper)

Manifests for `jxl2jxl`, `jxl2jpeg` and `jxl2png` carry five optional columns
after `Direction` — `OutputICC, Resize, Sharpen, RenameFrom, RenameTo` — so one
manifest can mix recipes: the sports folder at `long:2048` + `screen` sharpen
converted to sRGB, the archive folder plain. A filled cell overrides the
wizard's answer for that option on that row only; an empty cell means "not
applied". The generated CSV already includes the columns (empty); manifests
without them load unchanged.

Any invalid value refuses the whole manifest before anything runs, with the
row and column named. The confirmation preview lists each row's recipe. The
safety rules apply per row: a resize/sharpening row never runs in place and
never deletes its sources (combined with a delete answer the manifest is
refused up front), an `OutputICC`-only row keeps its conversion but receives
no `--delete-source`, and the duplicate-output guard sees the renamed names,
so a rename that would land two rows on the same file aborts first.

### Resize and output sharpening: derivatives on the transcoder and the recompressor

`--resize-long PX`, `--resize-short PX` and `--resize-percent P` (mutually
exclusive) deliver an output at another size, aspect ratio always kept, and
`--sharpen none|screen|print` applies output sharpening after the resize.
They work in two places:

- **jxl_jpeg_transcoder.py**, JXL → JPEG/PNG: a delivery JPEG at any size from
  the master (`--resize-long 2048 --sharpen screen --quality 92`);
- **jxl_recompressor.py**, JXL → JXL: `--output-icc` **or** resize **or**
  sharpen make the run a derivative (the recipes combine).

Without `--allow-upscale` an image already smaller than the target is never
enlarged — it keeps its size and the run says so; `--resize-percent` above 100
is an error without the flag. Sharpening works on the Lab **L** channel only
(no colour fringes) and the output profile is re-assigned after it, because
the `-colorspace Lab … -colorspace sRGB` pass drops the ICC profile. The
Lanczos resize runs in the image's gamma-encoded space (the ImageMagick
default), not in linear light.

A resized/sharpened file is a **derivative**, with the same fail-closed
guarantees the `--output-icc` round introduced: it never deletes its source
(the delete flags are refused), never has an in-place form (the recompressor's
modes 0/8 are refused), never overwrites a file that is not one of its own
derivatives, and never carries `jxlphoto-src`/`jxlphoto-srcsum` — the markers
are replaced by `jxlphoto-derived:<recipe>` (`sRGB@long2048+screen`,
`keep@long320`, `icc-<md5[:12]>@short1080+up+print`, …), so changing the recipe
re-derives on the next sync. EXIF/XMP pixel dimensions are corrected to the
output's own after a resize.

The sharpening numbers live in one table (`SHARPEN_PRESETS`) in **output
pixels**, fitted to Capture One's default presets on the same Nikon Z7 photos
exported with sharpening off/screen/print at 1000, 2000, 3000 px and full size
(`screen`: sigma 0.8/gain 0.6/threshold 0; `print`: 3.24/0.77/0). `print` is
within 0.1 dB of the per-size best everywhere; `screen` is the best single
value (≤ 1.6 dB from the per-size best). The expert overrides
(`--sharpen-sigma`, `--sharpen-gain`, `--sharpen-threshold`) are deliberately
**outside** the recipe label: after changing one, re-derive with
`--overwrite`. In auto mode a JXL with a `jbrd` box is decoded and re-encoded
when shaping is requested (the bit-exact recovery cannot take pixels), with a
single log line naming how many files that affected.

The wizard asks for the recipe in Step 6 wherever it applies and shows
`Resize:`/`Sharpening:` lines in the Step 7 summary.

### Transcoder: built-in `AdobeRGB` for `--icc-profile`

`--icc-profile AdobeRGB` (also `adobe`/`adobergb1998`, any case) uses the same
Adobe RGB (1998)-compatible profile the recompressor's `--output-icc` has
built in, so a JXL → JPEG/PNG delivery in Adobe RGB needs no `.icc` file.
Built-in names are case-insensitive now (`srgb` used to reach ImageMagick as a
file name and fail per file), and a missing `.icc` path is refused up front
(exit 2) instead of failing on every file.

### Bug fix: lossy JXLs with a table-curve ICC profile decoded with wrong colours

A profile whose tone curve is a table (ROMM with its linear toe, eciRGB v2,
scanner LUTs, "Dot Gain" grey) has no native JPEG XL form; a lossy JXL then
stores the whole ICC and djxl returns linear sRGB (linear grey). The decoder
and the derivative paths pasted the original ICC on those pixels (15.4 dB).
They now detect the case and decode to float, converting to the original
profile (51.9 dB). Bugs #437–#438; the plain explanation is in
`jxl_color_internals.md`, "Why the fix goes through a float decode".

### Bug fix: a colour conversion could silently re-tag instead of converting (B1)

For a JXL encoded as sRGB, `djxl` writes a PNG with an `sRGB` chunk and no
`iCCP`; `magick -profile <target>` then **assigns** the target to pixels that
are already sRGB instead of converting from sRGB. The output matched a plain
re-tag (PSNR 120) and sat 35.7 dB from the correct conversion — every
`--to-srgb`/`--icc-profile` delivery of an sRGB-encoded master was wrong in
silence. The transcoder now assigns the source profile explicitly (XMP
CreatorTool ICC > the decoded PNG's `iCCP` > its `sRGB` chunk > refuse to
guess) before the target, and fails the file if the output loses its profile.
Bug #436 in `bug_tracking_since_v1.0.md`.

## v2.2.0 (2026-09-24)

### `--export-jxl-folder`: choose the modes 6/7 output folder

The folder created under the export marker was a fixed script setting
(`16B_JXL` for the encoder, `16B_JXL_small` for the recompressor). The new flag
overrides it per run, so different presets can write to different folders — the
case it exists for is a separate "Print" TIFF export encoded at another
distance into its own `PRINT_JXL` folder. The name is validated up front: it
must be one plain path component, must not match the export marker (it would
become a second anchor for later scans) and must not equal the input subfolder
(outputs among the sources). The recompressor also treats its configured folder
as one of its own outputs, so a later recursive scan never re-processes the
derivatives it wrote.

### Colour-converted derivatives: `--output-icc` on the recompressor

`--output-icc sRGB|AdobeRGB|<path.icc>` writes a light **derivative** from a
master JXL instead of a plain recompression: decoded at 16 bits, converted with
ImageMagick (relative colorimetric + black point compensation) and re-encoded
at the requested distance — still 16 bits, because 8-bit lossy JXL measured no
smaller. Measured on a 16 MP ProPhoto photo, a sRGB derivative at d=1.0 from a
d=0.05 master lands 0.017 dB from a direct encode of the TIFF, at the same
size. The source profile is always assigned explicitly (a JXL decoded with an
`sRGB` chunk and no `iCCP` would otherwise make magick *assign* the target
instead of converting), and the converted PNG must still carry its `iCCP` when
cjxl sees it — a missing profile refuses the encode instead of writing the
wrong colour space.

A derivative is disposable by construction: never in place (modes 0/8 are
refused), never with `--delete-source`/`--delete-skipped`, and it refuses to
overwrite any existing file that is not one of its own derivatives — pointing
`--export-jxl-folder` at the master folder cannot destroy the masters. Each
output records its target as `jxlphoto-derived:<label>`; a run with another
target re-derives instead of trusting the old file, while an identical `--sync`
re-run skips normally. The archive markers are rewritten: `jxlphoto-src`/
`jxlphoto-srcsum` are removed (a derivative must never prove the original TIFF
is archived) and the `ICC:<base64>` in CreatorTool is replaced by the target
profile, so decoding it to TIFF labels the pixels with the colour space they
are really in.

`--rename-from`/`--rename-to` (same semantics as the transcoder: literal,
case-sensitive, first occurrence, stem only) swap the profile token in the
output names at planning time, so the sync, the non-derivative refusal and the
duplicate-output guard all see the final name.

## v1.10.0

Date: 2026-08-06

### Archive and replace: delete the originals from any mode

`--delete-source` used to work in mode 8 only, which meant "delete the master"
was locked to "keep the JXL next to it". The usual archival workflow — convert
into a separate tree and drop the originals — was impossible.

Deleting is now available in **every** mode (0-8) in all three scripts. Nothing
in the delete gates was ever mode-specific: they certify THIS run's output at
its FINAL path, which for modes 1-7 is the destination folder. A source is
removed only when

* every page of it encoded `ok`/`overwrite` **this run** (a skipped file blocks
  the delete — it cannot be certified);
* no page was dropped by the multi-page policy;
* the output exists at its final destination, and if staging was used, the move
  there actually succeeded (a stale file already sitting at that path does not
  count);
* it passes the integrity check **there**;
* and, with `--verify-roundtrip`, it decodes back to the source pixels.

In the modes that COLLAPSE folders — 2 flattens a tree, 5 merges siblings, 6/7
drop one level under the marker — what makes this safe is
`_abort_on_duplicate_outputs`, which runs in every mode before the first byte is
written: two inputs mapping to one output abort the run rather than costing two
originals.

```powershell
# archive a shoot into a sibling folder and drop the masters
py jxl_tiff_encoder.py "E:\shoot" --mode 5 --distance 0 --delete-source --verify-roundtrip
```

### `--verify-roundtrip`: the only gate that looks at pixels

The integrity check that always runs proves the file is a well-formed,
untruncated JXL container with a codestream. It does not prove the image came
back. This does, and it is opt-in because it costs one full decode per output.

* `--distance 0` → the decoded pixels must be **identical**, or the source stays.
* `--distance > 0` → a **sanity** check, not a quality check: mean brightness
  within a factor and PSNR above a permissive floor. Real photos land at 40-50 dB
  at d=1 and still 25-30 dB at d=15; a different image or a decode that turned to
  noise sits at 5-15 dB, so the gap is wide enough to reject catastrophes without
  ever second-guessing a legitimate lossy encode.

That lossy case is not hypothetical. Some large scanner ICC profiles make cjxl
emit near-black images (see `ICC_PNG_STRATEGY`), and such a file passes every
structural check there is. Measured on a real encode: the correct image scores
58.4 dB, a different image 8.5 dB, a black frame fails on brightness alone.

### `--delete-skipped`: finishing an interrupted archive

A source whose output already exists is reported as SKIP, and a skip blocks the
delete. That is the right default, but it means an archive interrupted between
the encode and the unlink — a locked file, antivirus, Ctrl+C — can never be
finished: the leftover is skipped on every later run, and the only way out was
`--overwrite`, i.e. re-encoding the whole library to delete a handful of files.

`--delete-skipped` covers those too. It is opt-in and gated harder than a normal
delete, because a SKIP proves much less than a conversion:

| | what the gate proves |
|---|---|
| converted | this run wrote the file **and** it passed the integrity check |
| SKIP | a file with that **name** exists and its mtime is not older than the source |

mtime is not content. It reads "newer" after a copy, a backup restore, a cloud
sync or a `touch`, and it says nothing about whether that JXL came from *this*
photo. So a skipped source is never deleted on the timestamp: the output must
still exist and pass `_verify_jxl_integrity` — the same structural floor a fresh
conversion gets — and with `--verify-roundtrip` it must decode back to the source
pixels. There is deliberately **no** "just delete it" mode.

Pair it with `--verify-roundtrip`. It matters *more* here than for a fresh
conversion: there is no "this run wrote it" to lean on, so the pixel comparison
is the only thing tying that JXL to that photo. Proven against the real files —
a JXL from a different photo placed under the right name with a newer timestamp,
and a re-edited version of the same photo at identical dimensions, are both
caught and the master is kept.

The cost is self-limiting: the check only runs for sources that still exist,
which is exactly the set pending deletion. After one clean pass that is empty.

`--dry-run` previews it (`would DELETE N already-archived source(s)`, with the
paths), using the cheap checks and saying so — a destructive option that could
not be previewed would be the wrong kind of opt-in.

### `--delete-skipped` in the decoder and the transcoder too

Same flag, same rule — never on the timestamp, the output must exist and pass
the integrity check — but the guarantee behind it differs by direction, and the
scripts, the docs and the wizard all now say which one you are in:

| Direction | What backs the delete |
|---|---|
| JPEG ↔ JXL (lossless transcode) | **Provenance PROVEN.** `checksums.md5` already stores the SOURCE's md5 keyed by the OUTPUT's name, so the source is re-hashed and compared. Stronger than any pixel comparison, and cheaper — no decode |
| TIFF → JXL | Structural check + the optional `--verify-roundtrip` pixel comparison |
| JXL → TIFF | Structural check only. The decoder deliberately has no round-trip verify: its output depends on `--depth`, `--depth-policy`, `--matrix/--basic/--none`, `--target-icc` and the appended preview page, so re-deriving it would reject good archives whenever the settings differ from the run that made them |
| Lossy (JXL → JPEG/PNG, lossy encodes) | ⚠️ Structural check only, and **nothing better is possible** — no checksum is stored and the output cannot reproduce the source |

The lossless directions refuse by default when no checksum exists
(`DELETE_SOURCE_REQUIRE_MD5`), rather than silently falling back to the weaker
check.

For the lossy directions the wizard's `[D]` charges a **separate confirmation**
(default No) before arming it, and both the run and the docs state plainly that
an unrelated file with the same name would pass.

Proven on real files: a JPEG archived to JXL, then swapped for a different photo
under the same name, is rejected on checksum mismatch; restored to the correct
source it is deleted and logged as already archived.

### `--provenance`: which source does this archive belong to?

The modes that **collapse folder structure** — 2 flattens a tree, 4 renames the
parent, 5 merges siblings, 6/7 drop one level under the marker — can send two
files with the same name, from different folders, to the same output.
`_abort_on_duplicate_outputs` catches that inside one run. Across runs it was
blind, and with `--delete-source` that destroyed photos:

```
run 1   root/A/foto.tif  →  root/JXL_16bits/foto.jxl   [source deleted]
        (later, root/B/foto.tif appears — a different photo, same name)
run 2   B is newer than the archive → reconverted OVER it → B deleted too
        "Done: 1 OK | 1 overwrites"
        → A's photo now exists nowhere.
```

Every encode now records **which source made it** — `jxlphoto-src:` (location)
and `jxlphoto-srcsum:` (image) — in the same `dc:Relation` bag as the multi-page
markers. Both are always written: the content id is hashed from the pixel array
already in memory, so recording it costs almost nothing and lets you change the
matching mode later without re-encoding the archive.

With `--delete-source` in a collapsing mode, an existing output whose marker
does not match the source about to replace it is **refused**: not converted, not
overwritten, nothing deleted.

| `--provenance` | Matches on | Re-export in place | Moved folder | Cost |
|---|---|---|---|---|
| `path` (default) | recorded location | ✅ allowed | ❌ refused (safely) | free |
| `content` | location **or** image | ✅ allowed | ✅ allowed | reads every source |

`content` is deliberately a **superset** of `path`: matching on content alone
would refuse a legitimately re-edited file and break the ordinary sync workflow.
The wizard asks for this right after you arm `[D]`, but only for the modes where
it means something, and pressing Enter gives the cheap, safe default. When
`path` refuses, the message names `--provenance content` as the way out.

All three scripts record and check it. The one exception is the **lossless
JXL → JPEG** path, whose output must stay byte-identical to the original and
therefore cannot carry a marker — there `checksums.md5` already holds the
original JPEG's hash keyed by the JXL, which is a stronger proof anyway.

### Deletions are now reported

The delete gates were correct but silent. `deleted` and `kept` were locals, so
the run summary had no count and the wrapper's manifest recap could not say a
word about the only irreversible thing the toolkit does — a 20-entry manifest
could remove 50 000 masters and look identical to one that removed none.

Every script now reports **sources deleted**, how many of those were *already
archived*, and — just as important — **sources KEPT by a refusing gate**. That
last number is the one that says something needs looking at: an integrity
failure, a failed round-trip, a checksum mismatch. The wrapper gives them their
own line, above the rest and not dimmed.

A **dry run** with `--delete-source` armed now says so, with the count and the
gates standing in front of it. Previously the flag that destroys originals was
the one thing the simulation never mentioned.

And the `[D]` confirmation counts with the **child's own finder** instead of by
file extension, so mode 6 no longer announces 23 files for a run that touches 3.
That count is what makes a wrong folder visible before the token is charged.

### `[D]` in the wizard

Deleting is not a layout, so it is not a mode. `[D]` charges a confirmation,
asks which layout (`0`-`8`), then shows **how many files, from which folder, to
where** before charging the HHMM token at execution. Three gates, each more
specific than the last — a repeated yes/no just trains you to answer it twice.

Mode 8 no longer implies deletion anywhere: it is "in-place recursive", and it
keeps your files.

**Safety note:** the wrapper's HHMM gates and the unattended `--run-preset`
refusal now key on `delete_source` rather than on mode 8, so a mode-3 delete is
confirmed (and, scheduled, refused) exactly like mode 8 always was.

## v1.8.4

Date: 2026-07-28

### `--run-preset`: presets without the menu

The companion to presets (v1.8.3): the same saved workflow, runnable from a
scheduled task.

```powershell
py jxl_photo.py --list-presets
py jxl_photo.py --run-preset nightly-sync
py jxl_photo.py --run-preset nightly-sync --dry-run
py jxl_photo.py --run-preset nightly-sync --overwrite
```

It runs once and exits, never touching stdin, so Task Scheduler (or cron) can
drive it. Exit codes: `0` ran, `1` failed or refused, `2` no such preset — with
the available names printed.

The two decisions that the interactive path always asks about are **flags, not
inheritance**: sync is the default (`--overwrite` to redo everything), and
dry-run is off unless requested. A stored simulation never makes the scheduled
job a simulation, and a stored real run never forces one. Passing either flag
without `--run-preset` is an error rather than a silent no-op, because a
`--dry-run` that quietly did nothing would mean a real conversion for someone
who believed they asked for a simulation.

A preset that deletes sources (mode 8 + `delete_source`) is **refused**
unattended: that confirmation is a typed token, and honouring it automatically
would let a scheduled task delete originals on its own. `--dry-run` still
simulates it.

## v1.8.3

Date: 2026-07-28

### Your own distance as a menu entry

Step 2 (TIFF → JXL) offered `d=0` / `d=0.1` / `d=1.0` / Custom. Anyone working at
another distance — 0.05 is a common choice for 45 MP masters — had to open
`[4] Custom` and retype the number on every run.

Option 4 (Edit default settings) now carries a **Distance (TIFF→JXL)** setting,
and entry `[2]` is built from it:

```
[1] d=0    - Lossless (exact replica)
[2] d=0.05 - Your default (change in Settings)
[3] d=1.0  - Visually lossless
[4] Custom - Enter any value 0-15
```

It ships as `0.1` and reads exactly as before until you change it. Two details
worth knowing:

- Setting it to **0** makes entry `[2]` run the *lossless* encoder — the same
  code path as entry `[1]`, not a `d=0` lossy run.
- `[4] Custom` now starts from the last distance you actually used, so repeating
  an experiment is two keystrokes.

### Repeatable manifest runs

A manifest run (mode 99) was never saved, so `Repeat last workflow` showed it
greyed out and a recurring "keep the library in sync" pass meant walking through
the whole wizard again.

The menu entry now reads `Repeat last workflow (manifest: manifest_2026.csv)`
and:

- **re-reads the CSV** instead of replaying a stored copy of its rows, so folders
  you added or removed in Excel between runs are honoured;
- skips the input-folder question (a manifest carries its own source and
  destination per row);
- still asks overwrite/sync (default: sync) and dry-run every time;
- applies the same `Direction` and path-traversal guards the wizard applies — a
  `tiff2jxl` manifest can never be replayed by a `jxl2tiff` session;
- is disabled only while the CSV itself is missing, and says so.

### Presets (main menu option 7)

`Repeat last workflow` remembers exactly one run. Presets are named snapshots of
the same thing, so several recurring jobs can coexist:

```
--- Presets ---
  1. nightly-sync
     TIFF->JXL | manifest: manifest_2026.csv | workers 12 | d=0.05
  2. shoot-inplace
     TIFF->JXL | mode 6 | G:\2026 | workers 8 | d=0.05
[number] run | [S] save last workflow as preset | [D] delete | [B] back
```

`[S]` snapshots whatever ran last — including a manifest run — under a name you
choose, and later runs no longer disturb it. Running a preset goes through the
*same* code as `Repeat last workflow`, so the two cannot drift apart: overwrite/
sync and dry-run are always asked, never inherited.

### Settings that reach the next run

Option 4 wrote `default_workers`/`default_quality`/`default_effort` while every
run read the `last_*` values saved by the previous session. Once you had run
anything, editing those settings had no visible effect — which read as "the
repeat resets my workers".

Now changing a value in option 4 also adopts it for the next run, repeats
included. Values you leave untouched still keep whatever the last run used, and
the screen tells you when that is happening:

```
Workers: 4  (last run used 12 — editing this adopts the new value)
```

### End-of-manifest summary
A manifest run now closes with a block covering the **whole** run instead of the
last entry's numbers:

```
===========================================================================
Manifest complete: 3 entries - 2 ok, 1 with failures, 0 cancelled
---------------------------------------------------------------------------
  #  mode folder                           OK    ovw   skip corrupt    err
  1  6    D:\2026\260318_Rio             2003      0      0       0      2
  2  6    E:\2026\260425_Nara            3001      2      4       0      0
  3  6    G:\2026\260512_Recife           758      0      0       1      0
---------------------------------------------------------------------------
  TOTAL files                            5762      2      4       1      2
---------------------------------------------------------------------------
  D50 patched: 12  |  Thumbnails excluded: 5762
---------------------------------------------------------------------------
  FAILURES (2):
    [1] D:\2026\260318_Rio\_EXPORT\IMG_0412.tif
        -> cjxl exit 1
---------------------------------------------------------------------------
  CORRUPT / UNREADABLE (1):
  These were NOT converted. The source files are damaged.
    [3] G:\2026\260512_Recife\_EXPORT\scan_099.tif
        -> no readable pages (corrupt or truncated TIFF)
===========================================================================
```

The header counts **entries**; the table counts **files**. Failed files are listed
with their paths — a count alone still leaves you hunting through per-entry logs
for which photo broke.

Entries that produced no summary (child crashed, killed, or cancelled) are shown
as `(no summary - failed)` rather than as zeros, so a dead child never reads as a
clean run.

### Combined wrapper log — `Logs/jxl_photo/<timestamp>.log`
Each manifest entry is a separate child process with its own log file, so nothing
on disk held the totals. The wrapper now writes its own: the block above, the
untruncated source paths (the on-screen table shortens them to fit 80 columns),
and the complete failure lists (the screen caps them at 15). This is what you open
hours later, once the scrollback is gone.

### `--summary-json` (all 3 scripts, internal)
Hidden from `--help`; the wrapper passes it to every manifest child. The child
prints one `##JXLSUM## {...}` line at the end — counts, per-script extras
(thumbnails excluded, D50 patched, MD5 failures), failed file paths, and its own
log path. The wrapper consumes the line and never displays it, so a direct human
run sees nothing new. Emitted *before* the non-zero exit, since a run with
failures is exactly the one the summary matters for.

Parsing the human-readable `Done:` line was the alternative and was rejected:
there are already three different final-line formats across the scripts (normal,
`SYNC done:`, and the transcoder's `reconverted`/`up to date` variants), so a
regex would have started with three cases and broken silently on the next wording
change.

### Corrupt files are counted apart from skipped files
`skipped` now means only what you asked to skip. A TIFF with no readable pages
gets its own `corrupt` count, its own summary section, and — on a direct run — its
own warning:

```
Done: 1 OK | 0 overwrites | 0 skipped | 0 errors
WARNING | Corrupt: 1 file(s) had no readable pages and were NOT converted:
WARNING |   -> G:\2026\260512_Recife\_EXPORT\scan_099.tif
```

Exit codes are unchanged: a damaged input is not a failed run.

## v1.8.1

Date: 2026-07 (the audit release)

### Output integrity verification on every conversion
Every successful output is validated before being reported OK — JXL: full box-chain walk to EOF requiring a codestream box (bare codestream refused); JPEG: SOI+EOI; PNG: signature+IEND; TIFF: tifffile open + forced last-pixel read. Previously only mode-8 delete gates checked anything, and only signatures.

### Direction-restriction flags
- `--from-jxl` (transcoder auto mode): only `.jxl` files are processed — used by the wrapper's "JXL → JPEG Auto" so folder JPEGs/PNGs are never transcoded into JXL.
- `--from-jpeg` (transcoder convert): only JPEGs are converted to JXL — used by "JPEG → JXL lossy" so folder PNGs are never converted or deleted.

### `--delete-confirm-off`
Skips the interactive delete confirmation for wrappers/automation that already asked the user (the wrapper passes it after its own HHMM gate). The wizard never leaves a hidden child prompt again.

### `--export-subfolder` (mode 7, all 3 scripts)
Mode 7 can finally filter a specific subfolder of the export marker from the CLI; the wizard asks for it (default from Auto Mode detection).

### Authoritative multipage page markers
New `jxlphoto-page:<N>` and `jxlphoto-thumb` XMP markers on split pages make reconstruction independent of filenames (sources named `*_page<N>` / `*_thumbnail` are now safe). Older JXLs keep the filename fallback.

### Manifest `Direction` column + picker
Manifests are bound to the workflow that generated them (`tiff2jxl`, `jxl2tiff`, ...) — replaying one from the wrong direction is refused. Multiple manifests get a file picker. Excel's `7.0` mode cells parse correctly.

### Idle-timeout subprocess runner (wrapper)
Healthy long batches are never killed by a wall-clock limit; a child stuck on a hidden prompt is detected via output silence and killed. Ctrl+C kills the child.

### Real sRGB conversion for delivery
`--to-srgb` converts via `magick -profile` with a Pillow-generated sRGB ICC (proper gamut mapping), replacing `-colorspace` reinterpretation.

### Gray+alpha (LA) end-to-end
Gray+alpha JXLs decode to single-channel TIFF pages with an alpha extrasample — with or without the encoder's markers — and the JPEG preview degrades to L instead of failing.

### `--output-suffix` (revived)
Convert mode 2: with an explicit output dir → flat into it; without → `<parent><suffix>/` sibling folder. Was dead code since v1.5.

---

## v1.8.0

Date: 2026-07-18

### libjxl v0.12 Support with Automatic Version Detection

The scripts query `cjxl`/`djxl --version` once per process (cached) and only pass v0.12-only flags when the binary supports them. Older libjxl (or undetectable versions) behave exactly as before — no v0.12 flag is ever appended.

- **`djxl --reconstruct_jpeg` on lossless recovery** — transcode decode (JXL → JPEG) now asks djxl ≥ 0.12 for an authoritative lossless reconstruction that fails cleanly if impossible. Second guard alongside the `jbrd` box check; failures become per-file errors and the batch continues.
- **`--buffering` option (opt-in)** — new `CJXL_BUFFERING` setting in the TIFF encoder and JPEG transcoder, plus a `--buffering 0|1|2|3` CLI flag on the encoder. Default `None` (flag not passed; cjxl uses its fast default). `0` restores pre-0.12 maximum compression, but measured on real 45 MP lossless TIFFs it is only ~1.2% smaller for ~6× slower encodes — see the [v1.8.0 benchmark](https://github.com/rsilvabr/jxl-photo/releases/tag/v1.8.0).

---

## v1.5.1

Date: 2026-04-13

### Critical Bug Fix — 8-bit TIFF Conversion

**Location:** `jxl_tiff_encoder.py`

**The Bug:** When converting 8-bit TIFF files to JXL, images appeared completely black (~25 KB instead of ~25 MB). This was a critical data corruption bug affecting all 8-bit TIFF sources (NX Studio, GIMP, Lightroom 8-bit exports).

**Root Cause:** When converting 8→16 bit, pixel values were not scaled. Value 255 (white) became 255 in 0-65535 range = 0.39% brightness.

**Fix:** Proper scaling (multiply by 257 = 65535/255):
```python
if img.dtype == np.uint8:
    img = img.astype(np.uint16) * 257  # 0-255 → 0-65535
```

**Reported by:** WiseTomCat (NX Studio 8-bit LZW TIFFs)

---

## v1.5

Date: 2026-04-12

### Feature #8 — JXL→JPEG Auto Mode for Directories

**Location:** `jxl_jpeg_transcoder.py`, `jxl_photo.py`

**What changed:** The transcoder can now auto-detect per-file in batch mode:
- Files WITH jbrd box → lossless transcoding
- Files WITHOUT jbrd → lossy conversion

**CLI:**
```bash
python jxl_jpeg_transcoder.py folder/ --mode 8  # auto-detect per file
```

**Wizard:** Option [1] "JPEG Auto-Detect" now works for directories

---

### Feature #9 — Configurable JXL→TIFF Preview

**Location:** `jxl_tiff_decoder.py`

**What changed:** Users can now disable the embedded JPEG preview in output TIFF files.

**CLI:**
```bash
# With preview (default)
python jxl_tiff_decoder.py folder/ --mode 1

# Without preview (smaller files)
python jxl_tiff_decoder.py folder/ --mode 1 --no-preview
```

**Wizard:** Step 6 asks "Add JPEG preview?"

---

### Feature #10 — Complete Manifest System

**Location:** `jxl_photo.py`

**What changed:** Full workflow support via manifest CSV files:
- All flags supported (--staging, --embed-thumbnail, --delete-source, --no-preview, --encode-tag, --d50-patch)
- Consistent behavior between interactive and manifest modes
- Edit in Excel, comment lines with `#`

**Evolution from v1.3:** The manifest system in v1.3 was functional but missing many flags that existed in interactive mode. In v1.5, all missing flags were added, achieving full parity between interactive and manifest workflows. Previously, using a manifest would result in different behavior (missing thumbnails, different staging, etc.) — now both modes produce identical results.

---

### Feature #11 — D50 Patch Tracking in OFF Mode

**Location:** `jxl_tiff_encoder.py`

**What changed:** When D50 patch is disabled, the script now tracks statistics showing how many files were already correct vs would have needed patching.

---

## v1.4

Date: 2026-04-11

### Feature #7 — Embedded JPEG Thumbnail in JXL (Optional)

> **Removed in v2.12.0** — no viewer tested in 2026-10 (Windows Explorer, XnView MP 1.10.5, IrfanView 4.75) reads an EXIF thumbnail in a JXL.

**Location:** `jxl_tiff_encoder.py`

**What changed:** Optional embedded JPEG thumbnail (256px, sRGB) in JXL files for fast preview in image viewers.

**CLI:**
```bash
python jxl_tiff_encoder.py folder/ --embed-thumbnail
```

---

### Improvements

- **Auto Mode improvements** — Better folder structure detection
- **Repeat workflow** — Now saves destination format correctly
- **Step 2 renumbering** — Fixed TIFF option numbering

---

## v1.3 (Legacy)

Date: 2026-04-11
Scripts: `jxl_photo.py` (formerly v2), `jxl_tiff_decoder.py`, `jxl_tiff_encoder.py`, `jxl_jpeg_transcoder.py`

---

### Feature #5 — Auto Mode + Manifest System (Beta)

**Location:** `jxl_photo.py`

> **Status:** Auto Mode is functional and works well for common folder structures, but is still being tested. For critical workflows, manual mode selection (0-8) remains the stable option.

**What changed:** Complete rebuild of the interactive wrapper with intelligent folder analysis.

**New Auto Mode:**
- Press `[A]` in Step 4 to analyze folder structure automatically
- Detects `_EXPORT`, `Export_*` folders (case-insensitive)
- Recommends best mode with confidence level (high/medium/low)
- Shows folder mapping preview (source → destination)

**New Manifest System:**
```
[A] Auto Mode → [P] Generate manifest → Edit in Excel → [M] Run from manifest
```
- Generate CSV manifest from folder analysis
- Edit paths, delete rows, reorder before running
- Comment out lines with `#` to skip temporarily
- Manifests saved in `manifests/` folder — rerun anytime
- Use with `--sync` to re-process only changed files

**Benefits:**
- No need to memorize modes 0-8
- Visual preview before execution
- Full control via Excel editing
- Safe workflow with manifest review

---

### Feature #6 — Capture One-Compatible TIFF Preview

**Location:** `jxl_tiff_decoder.py`

**What changed:** TIFF preview structure rebuilt to match Capture One behavior.

**Before (v1.0 - v1.2):**
- Page 0: Preview (1024px, ICC embedded)
- Page 1: Main 16-bit image
- Preview kept original color space (not sRGB)

**After (v1.3):**
- Page 0: Main 16-bit image (ICC embedded)
- Page 1: Preview (256px, sRGB, no ICC, thumbnail flag)
- Preview automatically converted to sRGB via LittleCMS

**Benefits:**
- Correct thumbnail colors in Windows Explorer
- Matches Capture One TIFF structure
- Smaller preview size (256px vs 1024px)
- ICC profile only on main image (standard behavior)

---

### Feature #7 — Embedded JPEG Thumbnail in JXL (Optional)

> **Removed in v2.12.0** — no viewer tested in 2026-10 (Windows Explorer, XnView MP 1.10.5, IrfanView 4.75) reads an EXIF thumbnail in a JXL.

**Location:** `jxl_tiff_encoder.py`

**What changed:** Optional embedded JPEG thumbnail (256px, sRGB) in JXL files for fast preview in image viewers.

**How it works:**
- Generate 256px preview from source TIFF
- Convert to sRGB using LittleCMS (correct colors)
- Embed as EXIF ThumbnailImage via exiftool
- Adds ~15-30KB per file

**Enable:**
```python
# In jxl_tiff_encoder.py settings
EMBED_JPEG_THUMBNAIL = True
```

Or via CLI:
```bash
python jxl_tiff_encoder.py folder/ --embed-thumbnail
```

**Supported viewers:**
- ❌ Windows Explorer — current WIC codec ignores embedded thumbnail and generates its own without color management

**Important — Windows Limitation:**
The Windows JXL WIC codec (from Microsoft Store) has two problems:
1. **Ignores the embedded EXIF thumbnail** — generates its own from scratch
2. **No color management** — converts ProPhoto/Adobe RGB to thumbnail without ICC profile, resulting in wrong/washed-out colors

This is a **Windows codec limitation**, not a bug in this software. The embedded thumbnail is correct (sRGB, properly converted), but Windows doesn't use it. XnView MP and IrfanView ignore it as well (checked 2026-10).

**Note on EXIF in IrfanView:** While thumbnails display correctly with the latest plugin, EXIF visibility depends on JXL source:
- **TIFF → JXL:** EXIF visible ✅ (boxes reordered)
- **JPEG → JXL:** EXIF not visible ❌ (Brotli compression)

---

## v1.2

Date: 2026-04-05
Scripts: `jxl_tiff_decoder.py`, `jxl_photo.py`

---

### Feature #4 — Improved Basic Mode (ICC Preservation)

**Location:** `jxl_tiff_decoder.py`

**What changed:** The "Basic" decode mode now preserves the ICC profile generated by djxl, instead of discarding it entirely.

**Before (v1.0 - v1.1):**
- Basic mode decoded to PPM format (no ICC support)
- Output TIFF had no ICC profile attached
- Only useful for web/sRGB workflows

**After (v1.2):**
- Basic mode decodes to PNG format to capture ICC from djxl
- ICC profile generated by djxl is extracted and attached to output TIFF
- Makes more sense for most workflows where color accuracy matters

**New None Mode:**
The old "discard ICC" behavior is still available via `--none` flag (or `FORCE_NONE_MODE = True` in settings). Use this only if you specifically want no ICC profile.

**CLI Usage:**
```bash
# New Basic mode (preserves djxl ICC) — default when no XMP ICC
python jxl_tiff_decoder.py photo.jxl

# Force None mode (no ICC) — old behavior
python jxl_tiff_decoder.py photo.jxl --none

# All modes can be forced via flags
python jxl_tiff_decoder.py photo.jxl --basic   # Force Basic (djxl ICC)
python jxl_tiff_decoder.py photo.jxl --none    # Force None (no ICC)
python jxl_tiff_decoder.py photo.jxl --matrix  # Force Matrix (LittleCMS)
```

---

## v1.1

Date: 2026-04-04
Scripts: `jxl_photo.py`, `jxl_tiff_encoder.py`, `jxl_tiff_decoder.py`, `jxl_jpeg_transcoder.py`

---

### Summary Table

| # | Feature | Scripts | Note |
|---|---------|---------|------|
| 1 | D50 Illuminant Patch (with modes) | encoder | v1.0 had basic patch; modes (auto/on/off) are new |
| 2 | Metadata Strip Mode | encoder | Did not exist in v1.0 |
| 3 | D50 Count in OFF Mode | encoder | New tracking when patch is disabled |

**All bug fixes from v1.0 are documented in `bug_tracking_since_v1.0.md`.**

---

### Feature #1 — D50 Illuminant Patch (with modes)

**Location:** `jxl_tiff_encoder.py`

**What changed since v1.0:** In v1.0, the D50 patch was always applied unconditionally to all files.

**New behavior:**
- `auto` (default): Detects Capture One exports via EXIF Software field and applies patch only when needed
- `on`: Always apply D50 patch
- `off`: Never apply D50 patch (but tracks correctness — see Feature #3)

**CLI Usage:**
```bash
python jxl_tiff_encoder.py folder/ --d50-patch auto
python jxl_tiff_encoder.py folder/ --d50-patch on
python jxl_tiff_encoder.py folder/ --d50-patch off
```

**Wizard:** Step 6 (Basic Parameters) asks for D50 patch mode when TIFF→JXL.

**Bug fixed:** D50 patch was unconditional in v1.0 — now respects modes and D50_PATCH_SOFTWARE_LIST.

---

### Feature #2 — Metadata Strip Mode

**Location:** `jxl_tiff_encoder.py`

**What changed since v1.0:** This feature did NOT exist in v1.0.

**Description:** Option to strip all metadata (EXIF, XMP) from output JXL files. Only encoding parameters are preserved in `dc:Description`.

**Use Cases:**
- Privacy: Remove GPS, camera info, timestamps
- Minimal file size: Strip all metadata for smallest possible JXL
- Clean archives: Only keep essential encoding info

**CLI Usage:**
```bash
python jxl_tiff_encoder.py folder/ --strip
```

**Wizard:** Step 6A (Advanced Options) → "Strip metadata?"

---

### Feature #3 — D50 Count in OFF Mode

**Location:** `jxl_tiff_encoder.py`

**What changed since v1.0:** When D50_PATCH_MODE="off", the script now tracks correctness even though no patching is applied.

**Description:** Users can see how many files were already correct vs would have needed patching, helping them decide if they should enable patching.

**Summary Output:**
```
# mode: off — shows what would have happened
D50 patch: 2 already correct | 8 would have needed (mode: off)
```

---

## Bug Fixes Summary

**All bug fixes since v1.0 are documented in `bug_tracking_since_v1.0.md`.**

**Code quality and compatibility notes are in `code_quality_refactoring.md`.**

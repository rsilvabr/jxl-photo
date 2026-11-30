# jxl_jpeg_transcoder.py

Unified JPEG XL toolkit combining **lossless JPEG↔JXL transcoding** with **lossy conversion and ICC color management**.

Intelligently auto-detects the operation needed based on file type:

- **JPEG input** → Lossless transcoding to JXL (~20% smaller, fully reversible)
- **JXL with jbrd box** → Lossless recovery of original JPEG (bit-perfect)
- **JXL without jbrd** → Lossy decode to JPEG/PNG with optional ICC conversion
- **PNG input** → Convert to JXL (lossy or modular lossless)

This eliminates the need to remember multiple scripts or command structures — one tool handles archival transcoding, delivery conversion, and round-trip workflows.

* * *

## Requirements

```
Python 3.9+, pip install pillow
cjxl, djxl   →  https://github.com/libjxl/libjxl/releases (the -static zip)
exiftool     →  https://exiftool.org
magick       →  https://imagemagick.org (colour conversion, resize, sharpening)
```

ImageMagick is needed for colour conversion (`--icc-profile`/`--to-srgb`) and
for `--resize-long/-short/-percent`/`--sharpen`; the lossless JPEG ↔ JXL path
works without it.

Download, PATH and the checks: [install.md](install.md) — the same tools serve all four scripts.

* * *

## Quick start

```powershell
# ── Auto-detection — no flags needed for basic operations ────────

# JPEG → JXL (lossless transcoding, in-place)
py jxl_jpeg_transcoder.py "F:\Photos\photo.jpg"

# JXL → JPEG (auto-detects: lossless recovery if jbrd present, else lossy)
py jxl_jpeg_transcoder.py "F:\Photos\photo.jxl"

# JXL → PNG 16-bit (preserves full bit depth, archival quality)
py jxl_jpeg_transcoder.py "F:\Photos\photo.jxl" --format png

# JXL → sRGB JPEG (ICC-managed conversion from the source's own profile)
py jxl_jpeg_transcoder.py "F:\Photos\photo.jxl" --to-srgb --quality 95

# JXL master → 2048 px sRGB JPEG with output sharpening (a DERIVATIVE:
# it never deletes the source and never claims the master is archived)
py jxl_jpeg_transcoder.py "F:\Photos\photo.jxl" --force-convert --to-srgb `
     --resize-long 2048 --sharpen screen --quality 92

# PNG → JXL (convert to JXL format)
py jxl_jpeg_transcoder.py "F:\Photos\photo.png"

# ── Smart sync — only process if source is newer ─────────────────
py jxl_jpeg_transcoder.py "F:\Photos" --mode 8 --sync

# ── Batch operations with modes ───────────────────────────────────

# Mode 8: Recursive in-place transcoding (JPEG ↔ JXL)
py jxl_jpeg_transcoder.py "F:\2024\Export_JPEG" --mode 8

# Mode 1: Output to subfolder (converted_jxl/ or recovered_jpeg/)
py jxl_jpeg_transcoder.py "F:\2024\Export_JPEG" --mode 1

# Force convert even if jbrd present (e.g., for web delivery with ICC change)
py jxl_jpeg_transcoder.py "F:\2024\JXL_ProPhoto" --force-convert --to-srgb

# Convert to Adobe RGB (built-in profile, no .icc file needed)
py jxl_jpeg_transcoder.py "F:\2024\JXL_Archive" --force-convert --icc-profile AdobeRGB

# Convert with an external ICC profile (any RGB profile)
py jxl_jpeg_transcoder.py "F:\2024\JXL_Archive" --icc-profile "C:\ICC\AdobeRGB1998.icc"

# 16 parallel workers for batch processing
py jxl_jpeg_transcoder.py "F:\2024" --mode 8 --workers 16
```

* * *

## Key settings

Edit at the top of the script:

```python
# ── Transcode settings (lossless JPEG ↔ JXL) ─────────────────────
CJXL_EFFORT = 7
# Compression effort (1-10). Controls file size, NOT quality.
# 7 is the sweet spot for camera photos. Effort 9-10 is much slower
# for marginal gains on JPEG transcoding.

STORE_MD5 = True
# True → after encoding, append source JPEG MD5 to checksums.md5
# database. Used for bit-perfect verification on decode.
# False → no MD5 stored; decode cannot verify integrity.

DELETE_SOURCE = False
# [Any mode] Delete source JPEG after successful encode.
# WARNING: irreversible. Only enable after testing on a small batch.
# Requires confirmation (DELETE_CONFIRM = True) unless disabled.
# 
# SAFETY: Lossy operations require HHMM confirmation (see below).

# ── Convert settings (lossy JXL → JPEG/PNG) ───────────────────────
JPEG_DEFAULT_QUALITY = 95
# 1-100. 95 = high quality archival. Ignored for PNG output.

PNG_DEFAULT_BIT_DEPTH = 16
# 8 or 16. Without --bit-depth a PNG follows its master's depth (since
# 2.31.1-dev10): 8 bits for an 8-bit master, this value for the others.
# Automatically switches to PNG if 16-bit requested with JPEG format.

FORCE_CONTAINER_FOR_LOSSY = True
# True  → adds --container=1 for lossy JXL encoding (required for EXIF injection)
# False → skip container flag (may break EXIF visibility in some viewers)
# Required for lossy (d>0) to allow exiftool to inject metadata

CJXL_BUFFERING = None
# [libjxl >= 0.12 only] Encoder buffering level passed to cjxl on pixel-encode
# paths (lossy convert). None = use cjxl's own default (2) — the fast path
# (default). 0 = best compression, but ~6x slower on large images for only
# ~1.2% smaller files (see the v1.8.0 release notes benchmark on GitHub).
# Ignored automatically when cjxl is < 0.12 (flag doesn't exist there).

COMPRESS_METADATA_BOXES = False
# False (default) → the EXIF/XMP copied from the JPEG go in PLAIN boxes:
#   IrfanView shows the EXIF (it cannot read Brotli-compressed boxes).
# True → Brotli-compressed (brob), cjxl's own default: a median 2.3 KB
#   smaller per photo (0.19 % over 23 varied JPEGs), but no EXIF in
#   IrfanView. The rebuilt JPEG is byte-identical either way.
# Also: --compress-metadata.

JPEG_ORIENTATION = "original"
# [JXL -> JPEG] A JXL whose photo was a rotated JPEG (EXIF Orientation 2-8):
# "original" (default) → the JPEG comes back as the camera wrote it: the
#   stored pixel order and the original EXIF Orientation. Needs ImageMagick.
# "upright" → turned pixels and Orientation 1 (what v2.25.3 wrote).
# PNG outputs are always upright. Also: --jpeg-orientation.

CODEC_TIMEOUT = 900
# Timeout (seconds) for each cjxl/djxl/magick invocation; a timeout is a
# per-file error.

EXIFTOOL_TIMEOUT = CODEC_TIMEOUT
# Timeout for each per-file exiftool call (metadata copy, markers). Same
# patience as the codec: many workers on a busy hard disk can stall a metadata
# rewrite for minutes. The planning-time batch reads use the two settings below.

EXIFTOOL_STAY_OPEN = True
# Windows: keep ExifTool open (-stay_open) and send it the per-file commands
# instead of starting it for each one (~0.2 s per start; a command that copies
# XMP fields from a file, such as the convert path's metadata copy, still gets
# a process of its own). Same commands, same answers; the processes end with
# the script (a Windows Job Object).
# False = one ExifTool per command, as before v2.31.0.

EXIFTOOL_BATCH_STALL = 180
# A planning-time batch read (up to 400 files per exiftool call) is stopped only
# after this many seconds with no output from exiftool (a hang).
EXIFTOOL_BATCH_TIMEOUT = 1800
# … or after this many seconds in all. A slow disk that keeps printing is left
# to finish (#537).

# ── Paths ─────────────────────────────────────────────────────────
TEMP2_DIR = None
# Staging directory for output files during conversion.
# Example: r"E:\staging_jxl"
# None → write directly to final destination.

VERIFY_STAGING_COPY = True
# A move out of staging to ANOTHER drive is a copy: True (default) -> the copy
# is read back and compared with the staged file (size + MD5) before it takes
# the final name, in every run. False -> only in a run that deletes its
# sources (there it always runs). One drive: a rename, nothing to compare.
# In the overlay (menu 9 -> the scripts' settings). Since 2.31.1-dev6.
# Useful to separate read I/O (HDD with source) from write I/O.

# ── Behavior ─────────────────────────────────────────────────────
# There is no OVERWRITE setting in this script: existing outputs are
# skipped by default; use --overwrite (always) or --sync (source newer)
# to change that per run.
```

#### Safety confirmation (DELETE_SOURCE)

> **Changed in v2.0.0 — read this if you have a saved command.** `--delete-source`
> used to be honoured **in mode 8 only**: outside it the flag was accepted and
> silently ignored. It now works in **every** mode, so a stored command or
> scheduled task using it with any other mode deleted nothing before and deletes
> the originals now. Deleting is a separate opt-in from the output layout, which
> is what makes "convert into a separate tree and drop the masters" possible at
> all — but it means the flag has to be read as written.

**Lossless transcoding (JPEG ↔ JXL):**
```
WARNING — DELETE_SOURCE is enabled
Source files will be deleted after successful operation.
This is IRREVERSIBLE. Type 'yes' to confirm.

> yes
Confirmed.
```

**Lossy conversion (JXL → JPEG/PNG, or PNG → JXL):**
```
WARNING — DELETE_SOURCE is enabled for LOSSY conversion
Source files will be PERMANENTLY DELETED after conversion.
This operation involves LOSSY compression and is IRREVERSIBLE.

Type the current time (HHMM) to confirm you understand the risks.
(Any other input will cancel)

> HHMM
Confirmed.
```

* * *

## How auto-detection works

The script analyzes the input file extension and content to determine the optimal operation:

| Input | Detection | Operation | Output |
| --- | --- | --- | --- |
| `.jpg` / `.jpeg` | File extension | **TRANSCODE** encode | JXL (lossless, ~20% smaller) |
| `.jxl` with `jbrd` box | Full box-chain scan | **TRANSCODE** decode | Original JPEG (bit-perfect recovery) |
| `.jxl` without `jbrd` | Box scan | **CONVERT** decode | New JPEG/PNG (lossy recompression) |
| `.png` | File extension | **CONVERT** encode | JXL (modular or VarDCT) |

### Batch processing (directories)

When processing a folder with JXL files, the transcoder automatically:
1. Scans all `.jxl` files in the directory
2. Checks each file for the `jbrd` box
3. Routes files **with jbrd** → lossless transcoding
4. Routes files **without jbrd** → lossy conversion

This allows mixed archives (some lossless-transcodable, some not) to be processed optimally in one pass.

**A deleting run works in one direction (since v2.15.2).** With
`--delete-source`, a folder run in auto mode converts only the JPEGs and PNGs
and leaves every JXL untouched, saying how many it left. To decode JXLs and
delete them, add `--from-jxl` (every JXL, lossy ones converted) or `--decode`
(lossless recovery of `jbrd` JXLs only). Without this rule, a folder of
camera JPEGs next to masters from the TIFF encoder had each lossy 16-bit
master decoded to an 8-bit JPEG and deleted, and the next run of the same
command turned the JXLs it had archived back into JPEGs (bug #542).

**Override flags** (when auto-detect isn't what you need):

- `--force-transcode` → Force lossless transcoding (will fail if jbrd missing on decode). On a **directory** it only *encodes* (JPEG → JXL); to force *decode* of a JXL folder, combine with `--decode`
- `--force-convert` → Force lossy conversion (e.g., to apply ICC profile to lossless JXL)
- `--decode` → Force decode direction for JXL files

> **Note:** `--quality` has no effect when the input JXL contains a `jbrd` box — djxl reconstructs the original JPEG bit-exactly instead of re-encoding, so no `--jpeg_quality` flag is forwarded on that path (it is only passed in the convert path, for files without jbrd). Use files without jbrd (e.g. from the TIFF encoder) for quality-driven conversions.

* * *

## Modes 6 and 7 — ONLY files inside `_EXPORT`

**Modes 6 and 7 ONLY process files inside folders whose names start with or end with `_EXPORT` (case-insensitive). Everything outside is IGNORED.**

```
E:\sessao\
├── foto1.jpg          ← NOT processed (outside _EXPORT)
├── foto2.jpg          ← NOT processed (outside _EXPORT)
└── _EXPORT\
    ├── folder1\
    │   └── img.jpg    ← PROCESSED ✓
    ├── folder2\
    │   └── img.jpg    ← PROCESSED ✓
    └── folder3\sub\
        └── img.jpg    ← PROCESSED ✓
```

**Mode 6** — processes ALL files under ALL `_EXPORT` folders found recursively.

**Mode 7** — like mode 6, but only files inside a SPECIFIC subfolder of `_EXPORT` (configurable via `EXPORT_JPEG_SUBFOLDER`; default is `""`, which processes all subfolders inside `_EXPORT`).

```
Mode 7 example (encode) with EXPORT_JPEG_SUBFOLDER = "JPEG_recovered":
session/_EXPORT/JPEG_recovered/photo.jpg → session/_EXPORT/JXL_jpeg/photo.jxl  ✓
session/_EXPORT/sRGB/photo.jpg          → ignored (doesn't match subfolder)

Mode 7 example (decode) with EXPORT_JPEG_SUBFOLDER = "JXL":
session/_EXPORT/JXL/photo.jxl      → session/_EXPORT/JPEG_recovered/photo.jpg  ✓
session/_EXPORT/AdobeRGB/photo.jxl → ignored
```

**Which `_EXPORT` counts.** The first folder matching the marker **at or
below the input folder**; only when there is none below it, the closest one
above (a run pointed at a folder inside `_EXPORT`). A library stored under a
folder whose name also matches the marker (`Lightroom_Export`, `C1_Export`)
no longer anchors there instead of on the real `_EXPORT` below. A run
pointed AT such a folder still anchors on it (the input folder counts):
point it at the year or event folder inside.

**When decoding (JXL → JPEG/PNG), derivatives are left out** in mode 6, and in mode 7 without an explicit
subfolder: a file carrying `jxlphoto-derived` (a colour-converted, resized or
sharpened copy written by the recompressor or the transcoder) sits next to
its master with the same name and would land on the same output, so the run
used to stop on the duplicate — even when its folder was named only on a
command line (`--export-jxl-folder 16B_JXL_sRGB`). A file whose marker
cannot be read is kept. To process a derivative folder on purpose, use mode
7 with that folder as the subfolder.
This changes nothing for the bit-exact JPEG recovery: a lossless JPEG archive
never carries a marker, and a derivative holds no JPEG to recover.

**When encoding (JPEG/PNG → JXL), the same rule leaves out the exports**
(since v2.31.0-rc7), in mode 6 and in mode 7 without an explicit subfolder: a
JPEG or PNG carrying `jxlphoto-derived` (a resized or colour-converted copy
of a master, e.g. in `_EXPORT\JPG_web`) is a copy made from a master, not a
photo to archive — a deleting run used to archive it next to the real
archives and empty the export folder. The mark is read from the file's own
XMP segment (no ExifTool run), only for a file the run would write or when
`--delete-source` is on, `--overwrite` is given, or another file lands on the
same output. The recursive JPEG/PNG search also skips this tool's own output
folders where the run writes them: `recovered_jpeg`, `JPEG_recovered` and
`converted` always (as before), a renamed `RECOVERED_JPEG_FOLDER`,
`CONVERT_OUTPUT_FOLDER` or `--output-name` in modes 1/3, the run's
`--export-jpeg-folder` in modes 6/7, and mode 4's `JPEG_SUFFIX_REPLACE_DEC` as a token (`shoot
JPEG_recovered`, `JPEG_recovered_shoot`) — with a renamed folder, every auto
run used to archive the last run's recovered JPEGs again, one folder deeper.
A name from the settings never hides folders in the other modes, and mode 4's
token is not skipped when it is the token the encode direction reads
(`JPEG_SUFFIX_TO_REPLACE`): with a symmetric setup the JPEG folders are yours.
In modes 6/7, `EXPORT_JPEG_FOLDER` renamed in the script or the settings file
is never skipped as a whole folder either (it may be your own JPEG folder,
when a recovery lands back on the originals): only the files in it that are
this tool's recovered copies are left out — those which used to end every
auto run from the third on with exit 2 ("Duplicate output destination").
Since v2.31.1-dev13 such a copy is proven by its content, never by its name:
a file there whose JXL another file of the run also makes is left out only
when it has the very bytes of that other file, or its MD5 is that JXL's line
in `checksums.md5` (the archive it was recovered from: an original exported
again since then). Another photo of the same name stays a source, and the
run stops on the duplicate output (exit 2) so you can rename one of them; so
does a file the run cannot read. Only the files that share an output are
read — in a folder of recovered copies that is every copy and its original,
on every run (a line every ten seconds says how far it is). A file there
with no such twin is archived like any other.

## Output modes

Modes 0-8 mirror the original [`jxl_jpg_lossless_transcoder.py`](https://github.com/rsilvabr/jxl_jpg_lossless_transcoder) structure:

### Encode modes (JPEG → JXL)

| Mode | Input | How it finds files | Output location | Example |
| --- | --- | --- | --- | --- |
| `0` | File or folder | Flat (non-recursive) — only files in the given folder | In-place (flat, non-recursive) | `photo.jxl` (same folder) |
| `1` | File or folder | Flat (non-recursive) — only files in the given folder | `converted_jxl/` subfolder | `.../converted_jxl/photo.jxl` |
| `2` | Directory | Recursive — all subfolders | Recursive to output_root | `output_root/photo.jxl` |
| `3` | Directory | Recursive — all subfolders | `converted_jxl/` inside each folder | `.../JPEG/converted_jxl/photo.jxl` |
| `4` | Directory | Recursive — all subfolders | Rename folder (JPEG→JXL) | `.../Export_JXL/photo.jxl` |
| `5` | Directory | Recursive — all subfolders | Sibling folder `JXL_jpeg/` | `.../JXL_jpeg/photo.jxl` |
| `6` | Directory | Recursive, **only inside `EXPORT_MARKER`** (default: `_EXPORT`) | ONLY files INSIDE `EXPORT_MARKER` — ignores everything outside. Marker name configurable. | `.../session/_EXPORT/JXL_jpeg/...` |
| `7` | Directory | Recursive, **only inside specific `EXPORT_MARKER` subfolder** (configurable) | Like mode 6 but only specific `EXPORT_MARKER` subfolder. Both marker and subfolder are configurable. | `.../session/_EXPORT/JXL_jpeg/...` |
| `8` | File or folder | Recursive — walks all subfolders | In-place **recursive** | `.../session/photo.jxl` (next to each JPEG) |

### Decode modes (JXL → JPEG)

| Mode | Input | How it finds files | Output location | Example |
| --- | --- | --- | --- | --- |
| `0` | File or folder | Flat (non-recursive) — only files in the given folder | In-place (flat, non-recursive) | `photo.jpg` (same folder) |
| `1` | File or folder | Flat (non-recursive) — only files in the given folder | `recovered_jpeg/` subfolder | `.../recovered_jpeg/photo.jpg` |
| `2` | Directory | Recursive — all subfolders | Recursive to output_root | `output_root/photo.jpg` |
| `3` | Directory | Recursive — all subfolders | `recovered_jpeg/` inside each folder | `.../JXL/recovered_jpeg/photo.jpg` |
| `4` | Directory | Recursive — all subfolders | Rename folder (JXL→JPEG_recovered) | `.../Export_JPEG_recovered/photo.jpg` |
| `5` | Directory | Recursive — all subfolders | Sibling folder `JPEG_recovered/` | `.../JPEG_recovered/photo.jpg` |
| `6` | Directory | Recursive, **only inside `EXPORT_MARKER`** (default: `_EXPORT`) | ONLY files INSIDE `EXPORT_MARKER` — ignores everything outside. Marker name configurable. | `.../_EXPORT/JPEG_recovered/...` |
| `7` | Directory | Recursive, **only inside specific `EXPORT_MARKER` subfolder** (configurable) | Like mode 6 but only specific `EXPORT_MARKER` subfolder. Both marker and subfolder are configurable. | `.../_EXPORT/JPEG_recovered/...` |
| `8` | File or folder | Recursive — walks all subfolders | In-place **recursive** | `.../session/photo.jpg` (next to each JXL) |

**Note:** `--delete-source` is the "archive and replace" workflow and works in any mode (mode 8 keeps the output next to the source; modes 1-7 put it elsewhere and still delete the original) — verify your setup with a small batch first. Remember: **lossy operations require HHMM confirmation**, while lossless only requires "yes".

* * *

## CLI reference

```
py jxl_jpeg_transcoder.py <input> [output] [options]

Arguments:
  input              Input file or folder (JXL, JPEG, or PNG)
  output             Output folder (optional, for mode 0)

Options:
  --version          Print the toolkit version and exit
  --mode 0-8         Output folder mode (default: 0 for in-place)
  --workers N        Parallel threads (tested up to 32 on a Ryzen 9 5950X); 0 or
                     less is a usage error, exit 2 (it was 1 before v2.31.1-dev12)
  --overwrite        Always overwrite existing files
  --sync             Smart mode: only process if source is newer than destination
                     (wins over --overwrite if both are given)
                     (checks file modification time: src.stat().st_mtime > dst.stat().st_mtime)

  --format jpeg|png  Output format for JXL decode (default: jpeg)
                     PNG defaults to 16-bit depth
  --quality 1-100    JPEG quality (default: 95)
  --bit-depth 8|16   Output bit depth (PNG only; default: the master's, 8 for
                     an 8-bit master, else PNG_DEFAULT_BIT_DEPTH)

  --icc-profile PATH Path to ICC profile for color conversion.
                     Can be a file path (e.g., "C:\icc\AdobeRGB.icc") or a
                     built-in name, any case: "sRGB", or "AdobeRGB" (also
                     "adobe", "adobergb1998") - an Adobe RGB (1998)-compatible
                     profile, byte-identical to the recompressor's (0 difference
                     from Adobe's own in 8 bits). A path that does not exist is
                     refused up front (exit 2), and so is an input/scanner
                     profile with A2B tables but no B2A (e.g. SilverFast's
                     SFprofT): nothing converts INTO it faithfully (v2.8.1).
                     GRAYSCALE images are left alone: a single-channel file has
                     no gamut to map, and an RGB profile on one is invalid (PNG
                     rejects a mismatched iCCP, and a 1-component JPEG carrying
                     sRGB is wrong the same way). Each one is named in the log.
  --to-srgb          Shortcut for --icc-profile sRGB (see the note under
                     "ICC Color Management")

  --resize-long PX   Output long edge in pixels (JPEG/PNG decode only).
  --resize-short PX  Output short edge in pixels. Aspect ratio is always kept;
  --resize-percent P Output size as a percentage of the source. The three are
                     mutually exclusive. Without --allow-upscale the image is
                     never enlarged (an image already smaller than the target is
                     kept as is, with a log line)
  --allow-upscale    Let --resize-long/-short/-percent enlarge an image smaller than the target
  --sharpen MODE     Output sharpening after the resize: none (default),
                     screen, print. Colour images are sharpened on the Lab L
                     channel only; a greyscale image is sharpened directly
  --sharpen-sigma N  Expert overrides of the preset (px, gain, 0-1 threshold).
  --sharpen-gain N   They apply only with --sharpen screen|print and are NOT
  --sharpen-threshold N  part of the output's recipe label: when you change one,
                     re-derive with --overwrite (see "Resized and sharpened
                     derivatives")

  --force-transcode  Override auto-detect, force lossless transcoding
  --force-convert    Override auto-detect, force lossy conversion
  --decode           Force decode direction for JXL files
  --repair-jbrd      AUDIT/REPAIR mode (no conversion): test every JXL under
                     the input for broken JPEG reconstruction (v2.0.0-v2.0.3 wrote
                     XMP markers into jbrd containers, which breaks
                     djxl --reconstruct_jpeg for sources that had XMP), strip
                     those markers where found, retest, and report. --dry-run
                     reports without writing. Exit 1 while any file is still
                     broken. Also rewrites the EXIF/XMP of jbrd JXLs so
                     IrfanView shows it (v2.19.2; codestream untouched, same
                     JPEG proven). See "Repairing broken JPEG reconstruction".
  --compress-metadata [JPEG -> JXL] store the copied EXIF/XMP Brotli-compressed
                     (a few KB smaller per photo) instead of plain; IrfanView
                     then shows no EXIF and --repair-jbrd leaves the layout
                     alone. Same as COMPRESS_METADATA_BOXES = True.
  --jpeg-orientation {original,upright}
                     [JXL -> JPEG] a JXL whose photo was a rotated JPEG comes
                     back as the camera wrote it (original: the stored pixel
                     order and the original EXIF Orientation; needs
                     ImageMagick) or turned upright with Orientation 1
                     (upright). Default: JPEG_ORIENTATION. PNG and TIFF
                     outputs are always upright.
  --auto-repair-jbrd [JXL -> JPEG lossless decode, djxl >= 0.12] when the
                     reconstruction fails, repair a COPY of the JXL and decode
                     from it — the JXL itself is never modified (heal the
                     archive with --repair-jbrd). The recovered JPEG has
                     identical image data but re-serialized XMP, so it is not
                     bit-identical to the original and the delete gate never
                     deletes that JXL in the same run.

  --no-md5           Skip MD5 storage (encode only)
  --no-verify        Skip MD5 verification (decode only)
  --delete-source    Delete source after a verified encode, in any mode
                     (requires confirmation). On the lossy paths a source
                     changed on disk since this run read it is KEPT
  --provenance path|content
                     [strict check: with --delete-source, modes 2/4/5/6/7] Those
                     modes DROP folder structure, so two sources with the same name
                     in different folders land on the same output. Before overwriting an output
                     that already exists -- and deleting the file that made it -- the
                     run checks it really came from this source, using the markers a
                     conversion writes (jxlphoto-src = location, jxlphoto-srcsum =
                     image).
                     path (default): compares the LOCATION. Free. A MOVED folder
                     reads as a different file.
                     content: also accepts matching source BYTES, so it survives
                     moved folders -- slower, it reads and hashes every source.
                     The lossless JXL->JPEG path uses checksums.md5 instead: its
                     output must stay byte-identical and cannot carry a marker.
                     A mismatch always fails closed: not converted, nothing
                     overwritten or deleted.
                     EVERY --sync/--overwrite run (any mode, with or without
                     --delete-source) also refuses to OVERWRITE an output that is
                     provably another source's: a marker naming a different file,
                     a lossless JPEG archive (jbrd) whose recorded checksum is not
                     this JPEG's, or -- on the JXL->JPEG recovery -- an existing
                     JPEG that is not the one this JXL recorded. A lossless
                     archive with NO recorded checksum is its own record:
                     djxl --reconstruct_jpeg must give that JPEG back, or it is
                     refused too — also when the reconstruction cannot run or
                     fails (since 2.31.1-dev7; a dry run does not reconstruct;
                     it says how many a real run will check). The overwrite is
                     the loss when an earlier run already deleted that other
                     source. The refusal is an error (exit 1). Since
                     2.31.1-dev7 an existing .jxl is asked for its jbrd box
                     FIRST: an archive is judged by its checksum line, never by
                     a marker its JPEG's XMP may carry; a box that cannot be read
                     is refused. The lossless transcode never writes over a .jxl
                     WITHOUT a jbrd box (another program's JXL, a derivative, an
                     older master). A JPEG/PNG -> JXL re-encode (--force-convert,
                     auto's PNGs) replaces a .jxl without the toolkit's marker
                     only with --overwrite typed (--sync alone refuses it), and
                     never — even with --overwrite — when the SOURCE's own
                     jxlphoto-src names that .jxl (an export of a master coming
                     back over it). In auto mode the JXLs a deleting run leaves
                     untouched still count for the "output would overwrite
                     another input" abort (exit 2). A JPEG edited in
                     place since it was archived reads as "another source": delete
                     the old .jxl first to re-archive it.
                     There is NO `adopt` here (the encoder has one): an output
                     written before these markers existed carries no record, and the
                     lossy directions have no way to prove after the fact which
                     source produced it. Such outputs are refused in those modes --
                     use a structure-preserving mode (0/1/3/8) for them.
  --no-overwrite-guard
                     Turn OFF the "marker names another source" refusal: overwrite
                     the output anyway, with a log line per file. For libraries
                     whose sources are never deleted and whose folders get renamed
                     (the marker records the source's full PATH, so a renamed folder
                     reads as "a different source"). Refused together with
                     --delete-source (exit 2). Still refused: a lossless JPEG
                     archive (jbrd) of a different JPEG (by its checksum, or by
                     djxl --reconstruct_jpeg when it has none), and a recovered
                     JPEG whose checksum or reconstruction does not match. Same
                     as OVERWRITE_GUARD = False.
                     Details: behavior_and_limitations.md, "Renamed folders and the
                     overwrite guard" (#renamed-folders-and-the-overwrite-guard)
  --delete-skipped   [with --delete-source] Also delete sources whose output ALREADY
                     EXISTS (reported as SKIP), so an archive interrupted between
                     the conversion and the unlink can be finished. What backs it up
                     depends entirely on the direction -- see the table below
  --delete-confirm-off Skip the interactive delete confirmation (for
                      wrappers/automation that already asked the user)
  --from-jxl         [Auto mode] Restrict processing to .jxl files only;
                      JPEG/PNG files in the folder are left untouched
  --from-jpeg        [Convert/Auto mode] Restrict JPEG->JXL conversion to JPEG
                      files only (PNGs in the folder are left untouched)
  --export-subfolder NAME  [Mode 7] Only process files inside this subfolder
                      of the export marker (default: empty = all subfolders)

  --staging PATH     Staging directory for output files (refused, exit 2, when
                     it or TEMP_DIR is inside the input folder)
  --clean-staging Before converting, delete staging leftovers from EARLIER runs
                  (failed outputs kept for inspection). Only files this tool
                  wrote (a uuid4 name prefix), never subfolders, and nothing
                  younger than an hour by its newest date, creation included
                  (a concurrent run may still own it). Sweeps the EFFECTIVE
                  staging dir, so it works with TEMP2_DIR set in the script and
                  no --staging flag. Never runs under --dry-run. Sweeps nothing
                  while another run is using the same staging folder (its
                  finished outputs may be waiting there for their folder)
  --effort 1-10      cjxl effort (default: 7)
  --distance 0-25    JXL butteraugli distance for lossy encoding (default: 1.0)
  --ram              Accepted for compatibility; no effect (the transcoder
                  picks the route itself: see Performance below)
  --no-ram           Accepted for compatibility; no effect
  --output-name NAME Output folder name for convert mode (default: "converted")
  --output-suffix SFX Suffix for converted files (default: none — flat output)
   --rename-from PAT  Literal substring to replace in filenames (not regex).
                      Applied on the lossy convert path only — the lossless
                      transcode path warns and ignores it
   --rename-to REP    Replacement string for renamed files (convert path only)
  --dry-run          Preview operations without converting. With --delete-source
                     armed, every entry point (transcode, convert, auto) says so:
                     `Dry run: --delete-source is ARMED. Up to N source(s) would
                     be deleted`, with the gates that stand in front of it. A dry
                     run spawns no subprocess at all: the distance-floor probe
                     (`cjxl --version`) that a real run performs before warning
                     about clamped distances is skipped with it
  --summary-json     Emit ONE machine-readable line per run:
                     `##JXLSUM## {"ok": N, "errors": N, "failures": [...], ...}`
                     on stdout, in addition to the normal log. jxl_photo.py
                     passes this to every manifest child and consumes the line
                     to total a multi-entry run; it is never printed to the
                     user. Safe to use in your own scripts -- the prefix is
                     stable and the payload is JSON.
  --serve            Serve mode, for a program that converts many files one at
                     a time: one job per line on stdin, one answer per line on
                     stdout. Never deletes. See "Serve mode" below
  --export-marker M  Folder name marker for modes 6/7 (default: the EXPORT_MARKER
                     setting in the script). Matched case-insensitively on
                     folder names that START or END with it.
  --export-jpeg-folder NAME
                     [Modes 6/7, JXL -> JPEG/PNG] The folder created under the
                     export marker (default: the EXPORT_JPEG_FOLDER setting,
                     'JPEG_recovered'). One plain folder name: not the marker,
                     not the input subfolder. Manifests: the ExportJxlFolder
                     column of a jxl2jpeg/jxl2png row. Since v2.23.0.
```

### Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Success (all files processed or legitimately skipped) |
| `1` | One or more files failed, or invalid input |
| `2` | Aborted (e.g. duplicate output destinations, a staging folder or `TEMP_DIR` inside the input folder) |
| `3` | User declined the delete-source confirmation |
| `130` | Interrupted with Ctrl+C: no file started after it, the files in progress finished, the summary printed (a second Ctrl+C stops at once). Since 2.31.1-dev2 the codecs do not receive the Ctrl+C: the files in progress really finish. Ctrl+Break, or closing the window, still stops everything at once. |

A run that had errors names the failed files once more at its end
(`Errors (N):`, WARNING lines, the first ten), for whoever reads only the last
lines of a console or a log. Not with `--summary-json`: the wizard prints its
own list.

### Serve mode (`--serve`)

For a program that converts many files one call at a time (photo-backup keeps
each JPEG as a lossless JXL and rebuilds it on restore): each call pays
Python's start, the imports, the tool checks and a log of its own — more than
the work on a JPEG. A serve process is started once, with the options every
file shares, and reads one job per line:

```
python jxl_jpeg_transcoder.py --serve --mode 0 --workers 1 --effort 7 --force-transcode
{"id": "1", "input": "D:\\Photos\\IMG_0001.jpg", "output": "D:\\Backup\\0001"}
```

- Its first line on stdout presents it:
  `{"serve": 1, "version": "2.31.0", "script": "jxl_jpeg_transcoder.py"}`.
- Each job runs exactly like `python jxl_jpeg_transcoder.py <input> <output>
  <options>` and gets one answer line: `{"id": "1", "exit": 0, "outputs":
  ["IMG_0001.jxl"], "error": ""}` — `exit` is that call's exit code,
  `outputs` the names that were not in the folder before the job, `error`
  the first errors it logged — else the first lines it printed that start
  with `ERROR` (a refusal of the command line, such as `--force-transcode
  requires a JPEG input`; since 2.31.1-dev11 they are in the log too), else
  the last line it printed on stderr.
- Input and output are absolute paths, the output folder must exist (a
  single call in mode 2 would create it), and a missing input is answered
  `exit` 2 without running the job. `outputs` names only what is new at the
  top of the folder: an output rewritten in place (`--overwrite`, a sync)
  is not listed, and two serve processes sharing a folder see each other's
  files.
- A malformed line is answered with `exit` 2 and the next job runs. When
  stdin closes, the last line is `{"end": true, "jobs": N, "failed": M}` and
  the process exits 0. Lines are JSON in ASCII (`\uXXXX` for the rest).
- All its jobs write to one log; stdout carries only the answers, and nothing
  else is printed (stderr only if Python itself dies).
- It never deletes and never asks: `--delete-source`, `--delete-skipped`,
  `--delete-confirm-off`, `--clean-staging`, `--repair-jbrd`,
  `--auto-repair-jbrd`, `-h`, `--version` — or `DELETE_SOURCE` /
  `DELETE_SKIPPED` / `AUTO_REPAIR_JBRD` set to True in the script (the last
  since 2.31.1-dev11) — make it exit 2 before the first job. So does a temp folder with
  `%` in its path, as it stops a single run (`--serve cannot start: the temp
  folder has a '%' ...` on stderr).
- A job that raises an unexpected error is answered (`exit` 2) and the
  process ends, so nothing half done reaches the next job. On Windows it and
  everything it started (cjxl, djxl, magick, ExifTool) end together, however
  it ends.
- `jxl_photo.py transcode --serve ...` works the same; the wizard itself
  never uses it (refused in the expert flags).

* * *

## A JXL → JPEG or 8-bit PNG conversion never deletes the JXL

A JPEG decoded from a JXL (`--force-convert --decode`, or auto mode decoding
a JXL that has no JPEG inside) or an 8-bit PNG is not a copy of the master:
fewer bits, often a lossy JPEG of a lossless 16-bit master. Like the
decoder's `--depth 8` and the recompressor's derivatives, it never deletes
its source:

- `--force-convert --decode --format jpeg` (or `--format png --bit-depth 8`)
  with `--delete-source` is refused at startup (exit 2);
- auto mode and the 16-bit PNG check the result per file: a JXL whose output
  is a JPEG or an 8-bit PNG is kept (`KEEP`, with the reason), the rest of
  the run goes on.

What still deletes, behind its gates: the bit-exact JPEG recovery of a
lossless JPEG → JXL archive — only when the recovered JPEG matches the
archive's `checksums.md5` line in that run (since v2.31.0-rc7; an archive
without its line, or a run with `--no-verify`, is kept, because djxl 0.11 and
0.12 rebuild another JPEG, with exit 0, from some archives cjxl 0.13 writes:
see the note on libjxl 0.13 below) — and a 16-bit PNG, except for a JXL with
floating-point or deeper-than-16-bit samples or extra channels, which no
16-bit PNG copies (`jxlinfo` says so, and the JXL's header is read in Python
too; when neither can tell — no `jxlinfo` and a header that cannot be read —
the JXL is kept, since v2.31.1-dev4), and a master that carries TIFF tags (`jxlphoto-tifftag`:
an IPTC block, Photoshop resources, a scanner's private tags), which a PNG
cannot hold (since v2.31.0-rc7): those JXLs are kept. So are, since
2.31.1-dev7, a master that is one page of a split multi-page TIFF
(`jxlphoto-mpg`, or `jxlphoto-pages` above 1) and a master whose extra
channel is a scanner's infrared (`jxlphoto-extrasamples:0`, which a PNG
calls alpha): only the decoder puts those back as they were. The keep
reasons of a JPEG source (an HDR gain map, a Motion Photo, data after the
picture) read the file's content, not its name: a JPEG named `.png` is
judged as a JPEG, and a source that cannot be read is kept.

In auto mode (since 2.31.1-dev7) a JXL this tool converted from a PNG/JPEG
of the same run (its `jxlphoto-src` names that file) is left as it is, not
decoded back into a JPEG; mode 3 does not decode the archives in its own
`converted_jxl` folders (`CONVERTED_JXL_FOLDER`, below the input folder, while
the run encodes too); and `photo.jpeg` next to its archive is up to date both
ways — the recovery is never written again as `photo.jpg`.

### A JXL made from a rotated JPEG

Such a JXL keeps the pixels as the JPEG stored them, plus the orientation in
its codestream, and `djxl` turns them upright on every decode (`jxlinfo`
tells which files these are; without it the scripts read the JXL's header
themselves).

- **To JPEG** (`JPEG_ORIENTATION = "original"`, the default): the JPEG comes
  back as the camera wrote it — the stored pixel order and the original EXIF
  Orientation (6, 8, …), also for a resized or sharpened derivative. The
  turn back is an exact reordering of the decoded pixels, done by ImageMagick
  before the one JPEG encode, so it adds no loss (measured at quality 95: the
  same pixels as djxl's own JPEG; 4:4:4 is kept at every quality, as djxl
  does).
  `--jpeg-orientation upright` (or the setting) gives the turned pixels with
  Orientation 1 instead, which is also what a PC without ImageMagick writes
  (one warning per run). Since 2.31.1-dev10 such an upright output (and every
  PNG) drops the EXIF thumbnail, which shows the stored, lying order, and
  swaps ExifImageWidth/Height for a quarter turn.
- **To PNG**: always upright, with Orientation 1 — many viewers ignore a
  PNG's orientation.
- A copy the recompressor re-encoded has lost the codestream orientation; it
  carries `jxlphoto-orientation:<n>` instead and decodes to JPEG the same
  way. The token is not left in the JPEG or PNG.
- XMP `tiff:Orientation`, the mirror some programs write, is removed
  wherever the EXIF Orientation is rewritten.

The bit-exact recovery returns the original JPEG, Orientation included. A
master made from a TIFF is not affected: its pixels and its Orientation tag
go through as they are.

A decoded PNG carries one EXIF block (`eXIf`) and one XMP block, both written
from the JXL: the non-standard `Raw profile type` chunks `djxl` writes are
removed first (exiftool failed on them for a JPEG with EXIF and no XMP). A
JPEG whose EXIF is malformed is decoded too: when the metadata copy fails,
the EXIF/XMP the codec carried into the output is dropped and the copy runs
once more from the JXL.

---

## Script settings overlay

The settings at the top of this script can also be changed without editing
it, in the JSON file the wrapper's script settings write (Settings, menu 9 → 2;
[details](README_jxl_tools.md#script-settings-menu-9-option-2)):

```json
{"jxl_jpeg_transcoder": {"JPEG_DEFAULT_QUALITY": 92, "EXPORT_JXL_FOLDER": "JXL_jpeg"}}
```

Read when the script starts, from the path in `JXLPHOTO_SETTINGS` (set but
empty = off), else `.jxl_script_settings.json` next to the scripts, else the
same name in the user profile. Only the settings this script lists in
`_OVERLAY_SETTINGS` are taken, each checked against its type, range or
choices; the safety settings (deletion, confirmations, guards, verification
thresholds, `OVERWRITE`, `STRIP_METADATA`, `EMBED_ICC_IN_JXL`) never are. The log names the file
and every setting it changed (`Script settings overlay: <file>: N value(s):
...`) and every entry it refused. A flag on the command line still wins over
both.

---

## Deleting already-converted sources (`--delete-skipped`)

A source whose output already exists is reported as SKIP, and a skip normally
**blocks** the delete. That is the right default, but it means an archive
interrupted between the conversion and the unlink can never be finished: the
leftover is skipped on every later run, and the only way out was `--overwrite`,
i.e. redoing everything to delete a handful of files.

`--delete-skipped` covers those. It never acts on the timestamp — the output
must exist and pass the integrity check — but **what stands behind it depends
entirely on the direction, and the difference is large**:

| Direction | Flags | What backs the delete |
|---|---|---|
| JPEG → JXL (lossless) | `--force-transcode` | **Provenance PROVEN.** `checksums.md5` holds the source's MD5 keyed by the output's name, so the source is re-hashed and must match. A different file with the same name is rejected. A JXL without its line (a run stopped midway, or `--no-md5`) is accepted only when `djxl --reconstruct_jpeg` gives this JPEG back byte for byte; the line is written then |
| JXL → JPEG (lossless) | `--force-transcode --decode` | **Provenance PROVEN, bound to the JXL's content.** The stored hash is the original JPEG's; the recovered JPEG on disk must match it — **and** the JXL itself must be the file that was archived: its own MD5 is stored beside the original's (a `<name>.jxl-md5` line), and databases written before that fall back to `djxl --reconstruct_jpeg` (djxl ≥ 0.12). A same-named JXL that was never archived fails both, and when no proof can run the source is KEPT |
| JXL → JPEG/PNG (lossy) | `--force-convert --decode` | ⚠️ **Provenance marker** naming this source + structural check |
| JPEG/PNG → JXL (lossy) | `--force-convert` | ⚠️ **Provenance marker** naming this source + structural check. A JPEG with an HDR gain map (Ultra HDR, ISO 21496-1, Apple) is always kept: the lossy JXL holds the standard picture only ([details](behavior_and_limitations.md#a-jpeg-with-an-hdr-gain-map-converted-lossy-to-jxl)) |

> ### ⚠️ The lossy directions prove the FILE, not the pixels
>
> Nothing is stored for a lossy (`d>0`) conversion, and a lossy output cannot
> reproduce its source. What ties the existing output to the source you are
> about to delete is the `jxlphoto-src`/`jxlphoto-srcsum` provenance marker
> every lossy output of this script carries: it must name THIS source
> (`--provenance content` also accepts the same source bytes), so an
> unrelated file with the same name — the camera's own JPEG next to an
> archived master, say — keeps the source (until the 2026-10-08 audit it was
> enough to delete it). The source's bytes must also still match the
> `jxlphoto-srcsum` the output recorded: a source replaced since that
> conversion keeps itself (re-convert it with `--overwrite`). Outputs written
> before the markers, or by another tool, keep their source too.
>
> The one exception: a JPEG archived with `--force-convert --distance 0` produces
> a `jbrd` container (XMP provenance markers must never go there), and that encode
> now records the source's MD5 and the JXL's self-hash in `checksums.md5` exactly
> like a lossless transcode. A later re-run in a folder-collapsing mode can
> therefore prove the pairing instead of failing closed with "no checksum to
> prove it (was it written with --no-md5?)" — earlier releases stored nothing for
> that combination and blocked the workflow.
>
> Use it there only when you know the archive's provenance yourself. The run
> prints this warning at startup, and `jxl_photo.py` charges a separate
> confirmation (default **No**) before arming it on a lossy direction.

Without a stored checksum, the lossless directions refuse by default
(`DELETE_SOURCE_REQUIRE_MD5 = True`) rather than fall back to the structural
check — except a JPEG → JXL archive that `djxl --reconstruct_jpeg` proves, as
above. Setting it to `False` allows the delete and logs the missing provenance
per file — except a JXL → JPEG recovery, which still needs
`djxl --reconstruct_jpeg` to reproduce the JPEG on disk before the JXL goes.

A lossy conversion whose metadata copy or marker write fails (exiftool exits
with an error) is an ERROR for that file: the output is removed and the
source kept, as the encoder and the decoder do. A source with nothing to copy
("No writable tags") is not a failure.

A lossy JPEG → JXL (since 2.31.1-dev10) copies the JPEG's **IPTC fields** the
XMP does not hold yet (caption, keywords, author, title, copyright, place,
credit…) into the JXL's XMP — the encoder's rule for a TIFF: a JXL has no
IPTC box, and with `--delete-source` they used to go with the JPEG. The XMP
already there always wins; only a JPEG with an IPTC record costs the extra
exiftool command. Its History entry also ends with the **encode record**
(`gen=1 | cjxl d=1.0 e=7`), which the recompressor's guards read; the
lossless archive (`jbrd`) still gets no metadata at all.

> ### Bit-exact recovery is proven, not assumed
>
> The delete gate on the encode direction also runs a **real**
> `djxl --reconstruct_jpeg` against the source before the JPEG is unlinked: a
> JXL can carry a `jbrd` box and pass every structural check and still fail
> to reconstruct (see `--repair-jbrd` below). If the reconstruction does not
> reproduce the source bytes, the JPEG is kept. With `djxl < 0.12` (no
> `--reconstruct_jpeg`) the source is always kept on the encode direction.

* * *

## Repairing broken JPEG reconstruction (`--repair-jbrd`)

v2.0.0–v2.0.3 wrote XMP provenance markers (`jxlphoto-src:`/`jxlphoto-srcsum:`)
into **every** JXL, including `jbrd` containers. For a source JPEG that
already had XMP (typical of Lightroom / Capture One exports), that appended
XMP makes `djxl --reconstruct_jpeg` **fail** — the original JPEG stops being
recoverable bit-exactly, while every other check still passes. JPEGs without
XMP were unaffected.

Current versions never write markers into a `jbrd` container (provenance for
that path is `checksums.md5` instead). For archives written by the affected
versions:

```powershell
# Audit only — reports OK / WOULD REPAIR / STILL BROKEN per file:
py jxl_jpeg_transcoder.py "F:\Photos\2024" --repair-jbrd --dry-run

# Fix: strips the markers from the files that fail reconstruction and
# retests each one:
py jxl_jpeg_transcoder.py "F:\Photos\2024" --repair-jbrd
```

- Files whose reconstruction already works are left untouched.
- The repair runs on a **copy** next to the file: the markers are removed
  there and the reconstruction is retested, and only a copy that
  reconstructs replaces the original. A file that cannot be repaired is left
  **byte-for-byte as it was** and reported `STILL BROKEN` with the reason
  (for example, exiftool refusing to edit the file).
- `--dry-run` performs the same test on the copy and throws it away, so
  `WOULD REPAIR` is a tested prediction, not a guess.
- A repaired file reconstructs again; the recovered JPEG may differ in
  **metadata bytes** (the XMP is rewritten) while the image data is
  identical — so its MD5 is not the original JPEG's.
- `checksums.md5` is refreshed for every repaired file that had an entry:
  the reconstructed JPEG's MD5 and the JXL's new self-hash are appended, so
  later lossless decodes verify against what the file really rebuilds. The
  lines are written BEFORE the file is replaced (since 2.31.1-dev6): when
  `checksums.md5` cannot be written (held by another program), the file is
  left as it was and reported `STILL BROKEN` — the next run repairs it. (Up
  to v2.31.1-dev5 the file was replaced first, and a line that could not be
  written left it `REBUILDS ANOTHER JPEG` for good: see
  [known issues](known_issues.md).) The EXIF-layout fix appends only the
  JXL's new self-hash, before its swap too.
  Consequence: if you still have the ORIGINAL JPEG, its MD5 no longer
  matches the database, and an encode-direction `--delete-source` keeps it
  (correctly — it is not bit-exact recoverable).
- An archive with its `checksums.md5` line is `OK` only when the JPEG
  rebuilt now is the one the line names (since v2.31.0-rc7). Otherwise it is
  reported `REBUILDS ANOTHER JPEG`: with djxl 0.11 or 0.12 the likely cause
  is an archive cjxl 0.13 wrote with its defaults (check it with djxl 0.13 or
  later); with djxl 0.13, a JXL that is not the file the line was written
  for, or a damaged one. Nothing is changed in such a file.
- A file that cannot be read (held by another program, gone meanwhile) is
  reported `COULD NOT BE READ` — never "without jbrd (not applicable)".
- Exit code is 1 while any file is still broken, rebuilds another JPEG or
  could not be read, 0 otherwise.

**Every JPEG→JXL archive made with v2.0.0+ should pass through this check
once** before the source JPEGs are discarded.

### EXIF for IrfanView

The same run also rewrites the metadata layout of every `jbrd` JXL that
IrfanView cannot read the EXIF from (see *IrfanView and the EXIF* under
Troubleshooting): compressed EXIF/XMP (`brob`, what the transcoder wrote
before v2.19.2), or an Exif box after the XMP or the image data. It logs
`EXIF MADE READABLE (<reason>)`, or `WOULD MAKE EXIF READABLE` on a dry run.

- The JPEG is rebuilt (`djxl --reconstruct_jpeg`) and given to cjxl again
  with plain boxes; only its Exif/XMP boxes are taken, one for one in place
  of the compressed ones. The codestream and the `jbrd` box keep their
  bytes, checked byte for byte.
- The copy must rebuild the **very same JPEG** (MD5) before it replaces the
  file; otherwise the file is left as it was and the run logs
  `EXIF LAYOUT LEFT AS IS (<reason>)` (a warning: the archive itself is
  fine, the exit code stays 0).
- The file keeps its modified date. When `checksums.md5` has lines for it,
  the JXL's new self-hash is appended; the JPEG's own line stays valid
  (same JPEG).
- With `COMPRESS_METADATA_BOXES = True` (or `--compress-metadata`) the EXIF
  layout is left alone: you chose the smaller file.
- Uses cjxl: without it on `PATH` the run still repairs the reconstruction
  and says, once, that the EXIF layout was not checked.

### Decode-side remedies

When a JXL→JPEG lossless decode hits the damage, the error now names both
remedies instead of a bare djxl failure:

- **`--repair-jbrd`** heals the archive (above). Safest route: run it on a
  **copy** of the files first — the repair only replaces a file when the
  repaired copy provably reconstructs, but a copy costs nothing.
- **`--auto-repair-jbrd`** is the "I just want my JPEGs" path: on a failed
  reconstruction it repairs a **copy in the system temp**, decodes from it,
  and leaves the JXL byte-for-byte untouched. The recovered JPEG has
  identical image data but re-serialized XMP bytes, so it is not
  bit-identical to the original JPEG — which is why the delete gate refuses
  to delete that JXL in the same run, and why the archive itself still needs
  `--repair-jbrd` afterwards.

Also available in the wrapper: the auto-repair is a Step 6A (advanced
options) question on the JXL→JPEG direction, and `--repair-jbrd` is main
menu 7 (JPEG archives).

* * *

## Smart Sync Mode (`--sync`)

The `--sync` flag enables "smart" overwrite behavior that only re-processes files when the source is newer than the existing output:

```powershell
py jxl_jpeg_transcoder.py "F:\Photos" --mode 8 --sync
```

**Logic:**
- If output doesn't exist → process normally
- If output exists and source is newer (by modification time) → overwrite
- If output exists and source is older or same age → skip

**Use cases:**
- Resuming interrupted batch operations without re-processing completed files
- Update archives when source files are modified
- Incremental backups

In auto mode a JPEG and its own archive in one folder (an in-place run,
`--mode 8`) are each the other's output, so one of the two is always "newer".
Since v2.31.0-rc7 such a pair is up to date when the archive (a lossless one,
with its jbrd box, bound to its line by its own content) has a
`checksums.md5` line that is that JPEG's MD5:
neither file is written, and the run goes on with the rest (it used to stop
with "Output would overwrite another input", exit 2). Only a pair the run
would otherwise write is checked, so a plain run reads none of those JPEGs.
Without the line, or with another MD5 (a re-exported JPEG), the run stops as
before — and so does `--overwrite`, which asks for every output again,
including each of the two over the other.

**Comparison with `--overwrite`:**

| Flag | Behavior |
| --- | --- |
| (none) | Skip existing files (safest for initial runs) |
| `--overwrite` | Always overwrite existing files |
| `--sync` | Only overwrite if source is newer than destination |

### An export you edited is not written over

Since 2.31.1-dev2 every JPEG/PNG this script exports from a JXL (a faithful
export or a derivative) records its image data in its XMP
(`jxlphoto-pixsum:c1:<md5>`; see [metadata_written.md](metadata_written.md)).
An editor keeps that mark when you retouch the file, but the image data no
longer matches it: a later `--sync` with a newer master, or a run whose
derivative recipe changed, then **refuses** that file instead of writing over
your edit — an error for that file (exit 1), until you move or rename it. A
dry run says `would REFUSE` for it. `--overwrite` replaces it anyway, as the
decoder does for an edited TIFF, and says so: a WARNING line for each one
(`replaced an edited export: ...`) and the list again at the end of the run;
`--overwrite --dry-run` names each one (`DRY | would REPLACE an edited
export | ...`). A dry run starts no ExifTool: an export whose XMP is in
extended segments (a long Photoshop history) is listed as `not checked for an
edit`; the real run checks it.
A **damaged** export — one that carries the record but fails the integrity
check, cut by a crash, a full disk or a copy that stopped — is not called
edited: it is refused as `is DAMAGED (it fails the integrity check ...)`, the
same way (delete it, or pass `--overwrite`), and `--overwrite` replaces it with
a WARNING of its own (`replaced a damaged export: ...`), not in the list of
edited exports. An export whose record cannot be read or compared otherwise
is refused too; `--overwrite` replaces it with
`replaced an export whose pixel record could not be checked: ...`.
A metadata-only edit (a caption, keywords, a rating) is not an edit. Exports
made by 2.31.1-dev1 or older carry no record and are judged as before.

* * *

## ICC Color Management

### Two approaches for JXL → JPEG/PNG

**1. Preserving original ICC (default)**

```powershell
py jxl_jpeg_transcoder.py photo.jxl
# ICC: preserving embedded from JXL
# Output has same color space as input (ProPhoto, AdobeRGB, etc.)
```

The profile is the master's own. When a lossy master keeps its real profile
only in XMP (the `jxlphoto-iccprofile` copy; the encoder's cautious ICC
strategy does this for scanner and table-curve profiles), that profile becomes
the JPEG/PNG's ICC, and the pixels stay as djxl decoded them. A lossy master
that stores its whole profile as an ICC blob is decoded by djxl in linear
sRGB: it is converted back to its own profile through ImageMagick, which is
then required.

**2. Converting to sRGB (web/standard delivery)**

```powershell
# Built-in sRGB profile (no file needed; same as --icc-profile sRGB):
py jxl_jpeg_transcoder.py photo.jxl --to-srgb

# Using a specific ICC file of your own:
py jxl_jpeg_transcoder.py photo.jxl --icc-profile "C:\ICC\sRGB.icc"
```

### When to use which

| Scenario | Command | ICC handling |
| --- | --- | --- |
| Archival recovery | `--force-transcode` (if jbrd) | Original preserved |
| Web delivery | `--to-srgb` | Convert to sRGB |
| Print workflow | `--icc-profile AdobeRGB` (built-in) or a lab's `.icc` | Convert to target profile |
| Client delivery (generic) | No ICC flags | Preserve original |

**8-bit exports are converted from 16 bits** (since 2.31.1-dev10): the master is decoded at 16 bits, converted, and rounded to 8 bits at the end — converting an 8-bit decode in the master's own space (ProPhoto) put some colours up to 23 levels off (three real masters measured). JPEGs and 8-bit PNGs made before are not remade by a sync.

**Note:** `--to-srgb` and `--icc-profile sRGB` convert through a real sRGB ICC profile (LittleCMS via Pillow), relative colorimetric, from the source's own profile — not ImageMagick's mathematical `-colorspace sRGB` (that is only the fallback when Pillow is missing). `AdobeRGB` works the same way with the built-in profile.

* * *

## Resized and sharpened derivatives (`--resize-long/-short/-percent`, `--sharpen`)

Every resized or sharpened JPEG/PNG records its recipe, `jxlphoto-derived:sRGB@long2048+screen/q70`
(colour, size, sharpening and, for a JPEG, its quality): a sync run redoes
it when the recipe asked for differs, so a new size, sharpening or quality
needs no `--overwrite`. A JPEG written before v2.25.0 has no quality in its
recipe and is kept when the quality changes. Since 2.31.1-dev10 a PNG's recipe
records its depth (`/b8`, `/b16`) and an upright JPEG's `/upright`; each part is
compared only when both recipes carry it (a typed `--bit-depth` over a PNG of
another depth redoes it; an older recipe never). A grey master is never
colour-converted: its derivative's recipe says `grey` instead of the target,
it keeps the master's grey profile, and a later run with any colour target
leaves it alone. ImageMagick's PNGs carry no date chunks (`tIME`, `date:*`).
A derivative of an **animated** JXL is refused (it would keep one frame).

A JPEG made through ImageMagick (a colour conversion, a resize or sharpening) uses 4:2:0 chroma subsampling below quality 90 and 4:4:4 from 90 up; a JPEG written directly by djxl is 4:4:4 at any quality.

On the JXL → JPEG/PNG direction the transcoder can deliver a master at any
size, with output sharpening tuned for the destination:

```powershell
# JPEG of 2048 px for WhatsApp, from the master, with screen sharpening
py jxl_jpeg_transcoder.py "<16B_JXL>" --decode --force-convert --to-srgb --resize-long 2048 --sharpen screen --quality 92

# 3840 px for a TV
py jxl_jpeg_transcoder.py "<16B_JXL>" --decode --force-convert --to-srgb --resize-long 3840 --sharpen screen
```

The JPEG size is controlled by `--quality` alone (ImageMagick's
`-define jpeg:extent=` was measured to fall back to q=2 on large JPEGs and is
never used). Note that ImageMagick's "q92" is not Capture One's: at the same
file size IM needs q≈82–83, and at the same q its file comes out ~50% larger
(and better).

### A resized/sharpened file is a DERIVATIVE

Any run with `--resize-long/-short/-percent` and/or `--sharpen` writes a **derivative**. It is
disposable by construction:

- **It is made of the photo, never of a thumbnail page.** The thumbnail page
  a split TIFF carried (`<name>_page1_thumbnail.jxl`, marked `jxlphoto-thumb`)
  is skipped, and so it is with `--icc-profile`/`--to-srgb` alone (since
  v2.18.0; v2.17.0 wrote a 160×120 JPEG of each). A plain decode still
  converts every file; a dry run still lists them (it reads no marker). The
  160 px thumbnail a camera or its software writes into its own TIFF without
  flagging it (NX Studio, Fuji Hyper Utility; archived as
  `<name>_page1.jxl`) is skipped the same way (v2.28.0).

- **It never deletes its source.** `--delete-source`/`--delete-skipped` are
  refused (exit 2).
- **It never replaces its source.** The bit-exact JPEG recovery
  (`--force-transcode`, `--decode` in auto mode) reproduces the original bytes
  and cannot shape pixels; combining it with the shaping flags is refused
  (exit 2). In auto mode every JXL is instead decoded and re-encoded, and a
  single log line says how many carried a JPEG reconstruction. The same goes
  for a colour conversion alone (`--to-srgb`, `--icc-profile`) since
  v2.31.0-rc7: an auto run used to recover such archives bit for bit, in
  their own profile, without a word.
- **It never proves the master is archived.** The `jxlphoto-src:`/
  `jxlphoto-srcsum:` markers are removed from the copied metadata and replaced
  by `jxlphoto-derived:<recipe>` (e.g. `sRGB@long2048+screen`). A 2048 px JPEG
  can never make a later `--delete-source --delete-skipped` run unlink the JXL
  master.
- **It refuses to overwrite what is not its own derivative** (even with
  `--overwrite`): an existing file without a `jxlphoto-derived:` marker may be
  a JPEG you exported yourself, so it is left untouched and reported
  `REFUSED`. Only the decode direction is concerned: on a JPEG/PNG → JXL run,
  which ignores the shaping flags (said once), an existing JXL is judged as
  without them (since 2.31.1-dev11: every file already archived was an error
  "not a derivative"). An existing derivative whose recorded recipe differs is
  re-derived; an identical recipe is left to the normal SKIP logic.
- **EXIF/XMP pixel dimensions are corrected** to the output's own size after a
  resize.

### The no-upscale rule

Without `--allow-upscale` an image smaller than the target is **never
enlarged** — it keeps its size and the run logs
`Already smaller than the target — kept at W×H`. `--resize-percent` above 100
is an error without `--allow-upscale`; when the upscale is allowed the recipe
label records it (`+up`, e.g. `keep@pct150+up`), so changing the flag
re-derives on the next run.

### Sharpening presets

The presets keep their numbers in one table (`SHARPEN_PRESETS`) calibrated
against Capture One's own output sharpening:

| Preset | sigma (px) | gain | threshold |
|---|---|---|---|
| `screen` | 0.80 | 0.60 | 0 |
| `print` | 3.24 | 0.77 | 0 |

The units are **output pixels**, so one preset works at any output size.
`sigma` is the gaussian sigma, `gain` the unsharp amount (1.0 = 100%) and
`threshold` leaves small differences alone (protects sky, skin and noise).
Calibrated 2026-09-25/26 against Capture One's **default** "screen" and "print"
output-sharpening presets: the same 4 photos (Nikon Z7, 16-bit) exported with
sharpening off, screen and print at 1000, 2000 and 3000 px long edge and at full
resolution (8256 px), and a grid search of this operation on the "off" export.
Capture One keeps the **radius** nearly constant in output pixels (print ≈ 3 px
at every size); only the screen **amount** falls as the image grows. So:

| Preset | Distance from Capture One's per-size best (1000 / 2000 / 3000 / 8256 px) |
|---|---|
| `print` 3.24 · 0.77 | ≤ 0.1 dB at every size (visually the same halos) |
| `screen` 0.80 · 0.60 | −1.3 / −0.7 / −0.2 / −1.6 dB — the best single value |

The `--sharpen-sigma`/`--sharpen-gain`/`--sharpen-threshold` overrides are for
expert use. They are deliberately **outside** the recipe label, so after
changing one the output does not look stale to the sync: re-derive with
`--overwrite`. Without `--sharpen screen|print` they print an inert-flag
warning and do nothing.

### Resize is done in the image's gamma space

The Lanczos resize runs in the image's own (gamma-encoded) space — the
ImageMagick default — not in linear light. This matches what the eye expects
from a downscale and what the 58 dB pipeline measurement used (master ProPhoto
16-bit → sRGB 2048 px, no sharpening, versus the TIFF resized with the same
toolchain). Sharpening is applied to the Lab **L** channel only: no colour
fringes, and the ICC profile is re-assigned right after (the `-colorspace Lab
… -colorspace sRGB` pass drops it, and a derivative labelled with the wrong
profile is rejected before the write).

* * *

## MD5 Verification (Transcode only)

For lossless transcoding (JPEG → JXL → JPEG), the script maintains a `checksums.md5` database in each output folder:

```
53b75f86f7c1042a38776eda47654fce  _DSC4550.jxl
7f3a91c2e58b40d6a12c9f04b6e28d51  _DSC4550.jxl.jxl-md5
a3f1c2d8e9b047f6123456789abcdef0  _DSC4551.jxl
```

**During encode:** MD5 of source JPEG is appended to database, keyed by the
output's name — and, on the second line, the JXL's **own** MD5 under the
`<name>.jxl-md5` companion key. The companion line is backward-compatible:
plain-name lookups match names exactly, so it never shadows them, and
databases written before it existed simply have no self-hash line.

**When the lines are written:** as each JXL lands in its folder — with
staging, when its folder leaves staging; without, right after the JXL
replaces its temp file, never before. A run stopped in between leaves a JXL
without its line. The next run that needs it (a deleting run) accepts that
JXL only when `djxl --reconstruct_jpeg` gives the JPEG back byte for byte,
writes the line and logs `ADOPTED`; otherwise the JPEG is kept, as before. A
dry run does not reconstruct and says so.

**During decode:** Recovered JPEG MD5 is compared against stored hash.

**During a delete run (decode direction):** the gates also prove the JXL on
disk is the file that was archived, not a same-named replacement. The
self-hash line is compared directly when present; legacy databases fall back
to `djxl --reconstruct_jpeg` into a temp file (djxl ≥ 0.12), compared against
the archived JPEG. A mismatch — or the proof being unavailable — fails
**closed**: the source JXL is kept.

Log output:

```
[14:23:01] | INFO | [42/90] OK ✓ MD5 PASS | DSC_0042.jxl
[14:23:01] | ERROR | [43/90] MD5 FAIL | DSC_0043.jxl
[14:23:01] | WARNING | [44/90] OK (no MD5 stored) | DSC_0044.jxl
```

**A `checksums.md5` made by another program** (`md5sum *` in the folder,
since 2.31.1-dev11): such a file names every file by its own bytes, so the line
for `photo.jxl` is the MD5 of the `.jxl` itself, never of a JPEG. When a line
fails its comparison and is the `.jxl`'s own MD5, it is read as no line, with a
WARNING per file (`the checksums.md5 line for this name is the MD5 of the .jxl
itself: a file made by md5sum, not by jxl-photo`): the recovery is `OK (no MD5
stored)` and the archive is kept by `--delete-source` (nothing proves the JPEG
is the original); a skipped encode goes through the adoption by
reconstruction (`ADOPTED`, which appends the toolkit's lines to that file);
`--repair-jbrd` judges the archive as one without a line. It used to make every
good recovery `MD5 FAIL (output deleted)`.

**Note:** MD5 verification only applies to lossless transcoding. Lossy conversion (`--force-convert`) intentionally changes pixel data, so MD5 verification is skipped.

**Note (libjxl ≥ 0.12):** on decode, `djxl` is invoked with `--reconstruct_jpeg`, which fails cleanly if the original JPEG cannot be reconstructed at all (a failure becomes a per-file error; the batch continues). On older `djxl` the flag is not passed (its output format option is, as
`output_format=jpeg`, since 2.31.1-dev11: djxl 0.11.2 has it, and without it every recovery without
staging failed on the temp's `.tmp` name). Its exit 0 does **not** prove the rebuilt JPEG is the original: djxl 0.12 and 0.11 rebuild another JPEG, with exit 0, from an archive cjxl 0.13 wrote with its defaults ([below](#an-archive-every-libjxl-rebuilds-bit-for-bit)). Only the MD5 comparison with the archive's `checksums.md5` line proves it — which is why, since v2.31.0-rc7, `--delete-source` deletes an archive only after that comparison passed in the same run (`OK [MD5 PASS]`), and `--repair-jbrd` reports an archive whose rebuilt JPEG is not the one its line names (`REBUILDS ANOTHER JPEG`) instead of calling it OK.

* * *

## Technical Details

### jbrd Detection (JPEG Bitstream Reconstruction Data)

The script walks the full ISOBMFF box chain of JXL files (to EOF) to detect the `jbrd` box, which indicates the file can be losslessly transcoded back to the original JPEG.

- **Full coverage**: boxes are found regardless of position or metadata header size
- **False negatives**: only if the file is not a valid container-format JXL
- **False positives**: impossible (exact byte signature matching)

### An archive every libjxl rebuilds bit for bit

libjxl 0.13 marks the archive of a **4:4:4 or gray** JPEG for LF smoothing by
default: a viewer smooths the 8×8 block averages a little (at most 2 levels of
255, measured) when it shows the JXL. djxl 0.12 and 0.11 apply that smoothing
when they **rebuild the JPEG** too (libjxl #4931, fixed in 0.13) and write a
different file: pixels 1–3 levels off in a few percent of the samples, other
bytes, and one progressive 4:4:4 JPEG of the fixtures not at all — 15 of the 76
JPEG fixtures. Nothing is missing from the archive (djxl 0.13 rebuilds all 76
bit for bit); an older reader just reads the new mark wrong.

So the transcoder passes `--jpeg_reconstruction_lfs=0` to cjxl 0.13 and newer
(the flag does not exist before) on both paths that write a jbrd archive: the
lossless transcode and `--force-convert` at `--distance 0` on a JPEG. Measured on
the 76 fixtures: same size; rebuilt bit for bit by djxl 0.11.2, 0.12.0 and
0.13.0; shown exactly as the archives made by cjxl 0.12 always were. Archives
made before (by cjxl 0.12 or older) were never marked and need nothing (#669).

### Where the first master came from (`jxlphoto-origin`)

A pixel re-encode (`--force-convert`) of a JPEG or PNG whose metadata carries
no origin records `jxlphoto-origin:jpeg` / `png8` / `png16` (`png` when the
PNG bit depth cannot be read) in `XMP-dc:Relation`; the lossless `jbrd`
direction never writes it — XMP in a `jbrd` container would break
`--reconstruct_jpeg`. The JXL → JPEG/PNG direction copies the marker it finds,
so a JPEG decoded from a master and later re-encoded as JXL keeps the master's
origin. Every output carries exactly ONE `jxlphoto-src`/`jxlphoto-srcsum`
pair — its own: the source's pair, copied along with the metadata, is removed
in the same exiftool write that adds this output's pair.

The `--force-convert` encode and the JXL → JPEG/PNG decode each append one
`xmpMM:History` entry naming this toolkit's version (`derived` when resized or
sharpened), while the lossless `jbrd` directions write no XMP and gain none. The
exact format is in [Processing history (`xmpMM:History`)](README_jxl_tiff_encoder.md#processing-history-xmpmmhistory).

* * *

## Round-trip workflow examples

### Scenario 1: Archive JPEGs with future recovery

```powershell
# Encode: JPEG → JXL (lossless, smaller, with MD5)
py jxl_jpeg_transcoder.py "F:\Photos\2024" --mode 8

# [Future] Decode: JXL → JPEG (bit-perfect recovery)
py jxl_jpeg_transcoder.py "F:\Photos\2024" --decode --mode 8
```

### Scenario 2: Mixed archive (JPEGs + downloaded JXLs)

```powershell
# Folder has camera JPEGs and downloaded JXLs (no jbrd)
# Auto-detect handles each correctly:
py jxl_jpeg_transcoder.py "F:\Mixed" --mode 0
# JPEGs → transcoded to JXL
# JXLs without jbrd → converted to JPEG (lossy, preserved ICC)
```

### Scenario 3: Web delivery from JXL masters

```powershell
# Master JXLs in ProPhoto RGB
# Deliver sRGB JPEGs for web:
py jxl_jpeg_transcoder.py "F:\Masters\JXL" --force-convert --to-srgb --quality 95 --mode 1
# Output: converted/ folder with sRGB JPEGs
```

* * *

## Performance

| Setting | Recommendation |
| --- | --- |
| Workers | Match CPU thread count (tested up to 32 on a Ryzen 9 5950X) |
| Staging | Set `TEMP2_DIR` to SSD when source is on HDD — avoids I/O contention; a move to another drive is read back (`VERIFY_STAGING_COPY`, always when deleting) |
| RAM mode | Nothing to set. Colour-converted and resized copies decode in memory where they can (since v2.30.2), otherwise through a temporary PNG; a plain decode has djxl write the file itself ([how](performance_details.md#decodes-that-stay-in-memory)). `--ram`/`--no-ram` are accepted and have no effect |
| Effort | Keep at 7 for JPEG transcoding; higher efforts yield marginal gains |

* * *

## Logs

```
/Logs/jxl_jpeg_transcoder/YYYYMMDD_HHMMSS_<pid>.log
```

Opening line shows detected operation and active settings:

```
[14:23:01] | INFO | TRANSCODE lossless | Mode: 8 | Effort: 7 | Store MD5: True | delete_source=False | reconvert=ON | Staging: disabled | Workers: 16
[14:23:01] | INFO | TRANSCODE lossless | Mode: 8 | Effort: 7 | Store MD5: True | delete_source=False | smart (source newer → overwrite) | Staging: disabled | Workers: 16
[14:23:01] | INFO | CONVERT lossy | Mode: 0 | Format: jpeg | ICC: converting to ImageMagick sRGB (built-in) | reconvert=OFF (skip existing)
```

File progress examples:

```
[14:23:01] | INFO | [1/100] OK | photo.jpg → photo.jxl
[14:23:01] | INFO | [2/100] OVERWRITE | photo.jpg → photo.jxl
[14:23:01] | INFO | [3/100] SKIP (exists) | photo.jpg
[14:23:01] | INFO | [4/100] SKIP (up to date) | photo.jpg  # --sync mode only
[14:23:01] | INFO | [5/100] OK ✓ MD5 PASS | photo.jxl
[14:23:01] | INFO | [6/100] DERIVE (sRGB@long2048+screen) | photo.jxl -> photo.jpg
```

* * *

## Troubleshooting

### "SKIP (exists)" when I want to overwrite

Use `--overwrite` to force overwriting existing files, or `--sync` to only overwrite if source is newer.

### "SKIP (up to date)" in --sync mode

This means the existing output file has a more recent modification time than the source. The script assumes the output is up-to-date and skips processing. Use `--overwrite` to force processing regardless of timestamps.

### "cjxl did not transcode it losslessly" on a .jpg

The file is not a JPEG that cjxl can rebuild bit for bit — usually another
format with a `.jpg` name (a PNG saved as `.jpg` by some apps). cjxl then
encodes its pixels at its own default distance, which is lossy, so the
lossless transcode refuses the result: no JXL is written and the file is
kept (since v2.30.0; before, such a file came out as a lossy JXL logged as
`OK`). Rename it to its real extension, or use `--force-convert` to encode
its pixels at the distance you choose. A real JPEG that cjxl cannot
transcode (CMYK, arithmetic coding) fails in cjxl itself, as before.

### "MD5 FAIL" on decode

The JXL was modified after encoding, or was not encoded with `--lossless_jpeg=1`. Files encoded by other tools (Lightroom, etc.) won't pass MD5 verification.

### "No EXIF found in output" warning

Some JPEGs lack EXIF or use non-standard formats. EXIF is optional for viewing but may affect metadata workflows.

### IrfanView and the EXIF

IrfanView reads a JXL's EXIF only from a **plain** `Exif` box placed **before
the XMP and before the image data**. cjxl's own default is to
Brotli-compress the EXIF and XMP it copies from a JPEG (`brob` boxes), which
IrfanView cannot read: it then shows only the file name.

| File | EXIF in IrfanView |
|------|-------------------|
| JPEG → JXL, v2.19.2 or later (default) | ✅ plain boxes, Exif first |
| JPEG → JXL with `--compress-metadata` | ❌ compressed (`brob`), by choice |
| JPEG → JXL written before v2.19.2 | ❌ until `--repair-jbrd` (below) rewrites it |
| TIFF → JXL | ✅ (v2.17.0–v2.19.0 masters: after the refresh, see the recompressor) |

The EXIF is in the file in every case: exiftool, XnView MP and digiKam read
the compressed boxes too, and the JPEG rebuilt from the JXL is byte-identical
either way. Compressing saves a few KB per photo; measured on 23 varied
JPEGs (libjxl 0.12.0, effort 7): a median of 2.3 KB, 30 KB at most, 0.19 %
of the total — 0.03 %–0.6 % on camera JPEGs of several MB.

### IrfanView shows wrong colors (reported & fixed)

**Update:** This issue was reported to the IrfanView developer and an updated plugin DLL with proper ICC profile support was received. It is recommended to download the latest JXL plugin from the IrfanView website to test if the fix has been publicly released.

*Previous behavior (old plugin):* IrfanView's JXL color display depended on system display profile. The files are correct — use XnView MP, GIMP, or browsers for verification.

* * *

## Relationship with other scripts

| Script | Purpose | This script replaces... |
| --- | --- | --- |
| `jxl_jpeg_transcoder.py` | **This tool** — Unified JPEG/JXL/PNG with auto-detect | [`jxl_jpg_lossless_transcoder.py`](https://github.com/rsilvabr/jxl_jpg_lossless_transcoder) + `jxl_to_jpg_png.py` |
| `jxl_tiff_encoder.py` | 16-bit TIFF → JXL | Not replaced — use for Capture One 16-bit TIFFs |
| `jxl_tiff_decoder.py` | JXL → 16-bit TIFF with ICC embedding | Not replaced — companion to jxl_tiff_encoder |

**Migration from [`jxl_jpg_lossless_transcoder.py`](https://github.com/rsilvabr/jxl_jpg_lossless_transcoder):**

- All modes (0-8) work identically
- MD5 database format is the same (checksums.md5)
- Additional: Auto-detect, PNG input, ICC conversion, lossy decode, `--sync` support
- Safety: Different confirmation levels for lossy vs lossless delete

* * *

## Disclaimer

These tools were made for my personal workflow. Use at your own risk — I am not responsible for any issues you may encounter.

However, if you find any bugs, feel free to report to me — I will gladly try my best to improve this project.

Always test with a small batch before processing important archives.

* * *

## Version history

Feature and fix history: [version_history.md](./version_history.md) · [bug_tracking_since_v1.0.md](./bug_tracking_since_v1.0.md) · [new_features_since_v1.0.md](./new_features_since_v1.0.md)

* * *

## License

MIT License — feel free to use, modify, and distribute.

* * *

## Acknowledgments

- [libjxl](https://github.com/libjxl/libjxl) team for JPEG XL implementation
- [ExifTool](https://exiftool.org) by Phil Harvey for metadata handling
- [Claude](https://www.anthropic.com/claude) (Anthropic) and [DeepSeek](https://www.deepseek.com), among other AI tools, for code assistance, reviews and technical discussion
